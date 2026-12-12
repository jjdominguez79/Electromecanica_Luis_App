"""Reglas de Verifactu en la aplicación: generar y encadenar registros, enviarlos a
la AEAT con control de flujo y subsanar los rechazados.

Decisiones de diseño:
- La aplicación funciona solo en modalidad VERI*FACTU (remisión a la AEAT). No
  implementa la modalidad «No VERI*FACTU» (firma XAdES de cada registro y registro
  de eventos), por lo que, cuando la obligación entre en vigor, Verifactu debe
  estar activado.
- Mientras Verifactu está desactivado no se generan registros: las facturas se
  emiten como hasta ahora. Al activarlo, la cadena empieza con «PrimerRegistro».
- El registro se genera en la misma transacción que la factura. Si el XML no
  cumple el esquema de la AEAT la factura no llega a emitirse.
- Una vez enviado algún registro en un año natural, la baja voluntaria no surte
  efecto hasta el 31 de diciembre de ese año.
"""

import logging
import threading
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ConfiguracionTaller, EnvioVerifactu, Factura, RegistroFacturacion
from app.models.enums import EstadoRegistro, TipoFactura
from app.services import nif as nifs
from app.services.importes import desglose_iva
from app.verifactu import ID_SISTEMA, NOMBRE_SISTEMA, VERSION_SISTEMA, certificado, cliente, huella, qr, xml

log = logging.getLogger(__name__)
ZONA = ZoneInfo("Europe/Madrid")
LOCK_CADENA = 731001  # pg_advisory_xact_lock: un solo registro nuevo a la vez
LOCK_ENVIO = 731002  # un solo envío a la vez
CODIGO_DUPLICADO = 3000  # la AEAT ya tenía ese registro: se da por bueno
DESCRIPCION_POR_DEFECTO = "Reparación y mantenimiento de vehículos"


class VerifactuNoDisponible(Exception):
    pass


def vigente(conf: ConfiguracionTaller, hoy: date | None = None) -> bool:
    hoy = hoy or date.today()
    return bool(conf.verifactu_activo) and (conf.verifactu_fin is None or hoy <= conf.verifactu_fin)


def obligado(conf: ConfiguracionTaller) -> xml.Persona:
    return xml.Persona(conf.razon_social, conf.nif)


def representante(conf: ConfiguracionTaller) -> xml.Persona | None:
    """Si el certificado es de otra persona o entidad, actúa como representante."""
    if conf.verifactu_certificado_nif and conf.verifactu_certificado_nif != conf.nif:
        return xml.Persona(conf.verifactu_certificado_titular or "", conf.verifactu_certificado_nif)
    return None


def sistema(conf: ConfiguracionTaller) -> dict[str, str]:
    return {
        "NombreRazon": conf.sif_productor_nombre or "",
        "NIF": conf.sif_productor_nif or "",
        "NombreSistemaInformatico": NOMBRE_SISTEMA,
        "IdSistemaInformatico": ID_SISTEMA,
        "Version": VERSION_SISTEMA,
        "NumeroInstalacion": conf.sif_numero_instalacion or "1",
        "TipoUsoPosibleSoloVerifactu": "S",
        "TipoUsoPosibleMultiOT": "N",
        "IndicadorMultiplesOT": "N",
    }


def requisitos_activacion(conf: ConfiguracionTaller) -> list[str]:
    errores = []
    if not (conf.razon_social and nifs.es_valido(conf.nif)):
        errores.append("Para activar Verifactu hacen falta la razón social y el NIF del titular")
    if not conf.verifactu_certificado:
        errores.append("Falta el certificado electrónico para remitir a la AEAT")
    elif conf.verifactu_certificado_caduca and conf.verifactu_certificado_caduca < date.today():
        errores.append("El certificado electrónico está caducado")
    if not (conf.sif_productor_nombre and nifs.es_valido(conf.sif_productor_nif)):
        errores.append("Faltan el nombre y el NIF del productor del sistema informático (declaración responsable)")
    return errores


def tipo_factura(f: Factura) -> str:
    if f.tipo == TipoFactura.RECTIFICATIVA:
        return f.causa_rectificacion or "R4"
    return "F2" if f.tipo == TipoFactura.SIMPLIFICADA else "F1"


def _destinatario(f: Factura) -> xml.Persona | None:
    nif = nifs.normalizar(f.nif_cliente)
    if nif and nifs.es_valido(nif):
        return xml.Persona(f.nombre_cliente, nif)
    return None


def generar_alta(
    db: Session,
    f: Factura,
    conf: ConfiguracionTaller,
    *,
    subsanacion: bool = False,
    rechazo_previo: bool = False,
) -> RegistroFacturacion:
    db.execute(select(func.pg_advisory_xact_lock(LOCK_CADENA)))
    # Una cadena por entorno: lo enviado a pruebas no se encadena con producción
    anterior = db.scalars(
        select(RegistroFacturacion)
        .where(RegistroFacturacion.entorno == conf.verifactu_entorno)
        .order_by(RegistroFacturacion.id.desc())
        .limit(1)
    ).first()
    tf = tipo_factura(f)
    cuota, total = huella.importe(f.cuota_iva), huella.importe(f.total)
    fecha_exp = huella.fecha(f.fecha)
    momento = huella.fecha_hora_huso(datetime.now(ZONA))
    huella_anterior = anterior.huella if anterior else None
    valor = huella.sha256(
        huella.cadena_alta(conf.nif, f.codigo, fecha_exp, tf, cuota, total, huella_anterior, momento)
    )
    rectificadas = []
    if f.factura_rectificada is not None:
        o = f.factura_rectificada
        rectificadas.append(xml.IdFactura(conf.nif, o.codigo, huella.fecha(o.fecha)))
    datos = xml.DatosAlta(
        emisor=obligado(conf),
        num_serie=f.codigo,
        fecha_expedicion=fecha_exp,
        tipo_factura=tf,
        descripcion=f.descripcion_operacion or DESCRIPCION_POR_DEFECTO,
        desglose=[
            xml.Linea(d["tipo_iva"], huella.importe(d["base"]), huella.importe(d["cuota"]))
            for d in desglose_iva(f.lineas)
        ],
        cuota_total=cuota,
        importe_total=total,
        fecha_hora=momento,
        huella=valor,
        sistema=sistema(conf),
        anterior=(
            (xml.IdFactura(anterior.id_emisor, anterior.num_serie, huella.fecha(anterior.fecha_expedicion)), anterior.huella)
            if anterior
            else None
        ),
        destinatario=_destinatario(f),
        tipo_rectificativa=f.tipo_rectificativa,
        rectificadas=rectificadas,
        fecha_operacion=huella.fecha(f.fecha_operacion) if f.fecha_operacion and f.fecha_operacion != f.fecha else None,
        subsanacion=subsanacion,
        rechazo_previo=rechazo_previo,
    )
    texto = xml.a_texto(xml.registro_alta(datos))
    xml.validar_registro(texto, obligado(conf))
    registro = RegistroFacturacion(
        factura_id=f.id,
        tipo="alta",
        subsanacion=subsanacion,
        rechazo_previo=rechazo_previo,
        id_emisor=conf.nif,
        num_serie=f.codigo,
        fecha_expedicion=f.fecha,
        tipo_factura=tf,
        cuota_total=f.cuota_iva,
        importe_total=f.total,
        fecha_hora_huso=momento,
        anterior_id=anterior.id if anterior else None,
        huella_anterior=huella_anterior,
        huella=valor,
        xml=texto,
        entorno=conf.verifactu_entorno,
        estado=EstadoRegistro.PENDIENTE.value,
    )
    db.add(registro)
    db.flush()
    return registro


def url_qr(f: Factura, conf: ConfiguracionTaller) -> str | None:
    r = f.registro_vigente
    if r is None:
        return None
    return qr.url_cotejo(r.id_emisor, r.num_serie, r.fecha_expedicion, r.importe_total, r.entorno)


# --- Envío ---


@dataclass
class Turno:
    puede: bool
    segundos: int
    pendientes: int


def turno(db: Session) -> Turno:
    """Control de flujo (Orden HAC/1177/2024, art. 16): tras un envío hay que esperar
    el TiempoEsperaEnvio que indica la AEAT, salvo que se acumulen 1.000 registros."""
    pendientes = db.scalar(
        select(func.count()).select_from(RegistroFacturacion).where(RegistroFacturacion.estado == EstadoRegistro.PENDIENTE)
    ) or 0
    ultimo = db.scalars(select(EnvioVerifactu).order_by(EnvioVerifactu.id.desc()).limit(1)).first()
    if ultimo is None or pendientes >= xml.MAX_REGISTROS:
        return Turno(pendientes > 0, 0, pendientes)
    siguiente = ultimo.fecha + timedelta(seconds=ultimo.tiempo_espera or 60)
    falta = max(0, int((siguiente - datetime.now(UTC)).total_seconds()))
    return Turno(pendientes > 0 and falta == 0, falta, pendientes)


def enviar_pendientes(db: Session) -> EnvioVerifactu | None:
    """Envía hasta 1.000 registros pendientes si toca. Devuelve el envío o None si no
    había nada que enviar o hay que esperar. El llamante hace commit."""
    conf = db.get(ConfiguracionTaller, 1)
    if conf is None or not conf.verifactu_certificado:
        raise VerifactuNoDisponible("Falta el certificado electrónico")
    if not db.scalar(select(func.pg_try_advisory_xact_lock(LOCK_ENVIO))):
        return None
    t = turno(db)
    if not t.puede:
        return None
    registros = db.scalars(
        select(RegistroFacturacion)
        .where(RegistroFacturacion.estado == EstadoRegistro.PENDIENTE)
        .order_by(RegistroFacturacion.id)
        .limit(xml.MAX_REGISTROS)
    ).all()
    entorno = registros[0].entorno
    registros = [r for r in registros if r.entorno == entorno]
    fin = conf.verifactu_fin if conf.verifactu_fin else None
    envio = EnvioVerifactu(entorno=entorno, num_registros=len(registros), estado="error", tiempo_espera=60)
    db.add(envio)
    try:
        p12 = certificado.descifrar(conf.verifactu_certificado)
        clave = certificado.descifrar(conf.verifactu_certificado_clave).decode() if conf.verifactu_certificado_clave else ""
        peticion = xml.peticion(obligado(conf), representante(conf), [r.xml for r in registros], fin)
        xml.validar(peticion)
        contenido = cliente.enviar(entorno, xml.sobre_soap(peticion), certificado.contexto_ssl(p12, clave))
        envio.respuesta = contenido.decode("utf-8", errors="replace")
        respuesta = xml.leer_respuesta(contenido)
    except (cliente.ErrorConexion, xml.FalloSOAP, certificado.CertificadoNoValido, xml.XMLNoValido) as e:
        envio.error = str(e)
        log.warning("Envío Verifactu fallido: %s", e)
        db.flush()
        return envio
    envio.estado = respuesta.estado
    envio.csv = respuesta.csv
    envio.tiempo_espera = respuesta.tiempo_espera
    db.flush()
    por_clave: dict[tuple[str, str], list[xml.LineaRespuesta]] = {}
    for ln in respuesta.lineas:
        por_clave.setdefault((ln.num_serie, ln.tipo_operacion), []).append(ln)
    for r in registros:
        r.envio_id = envio.id
        lineas = por_clave.get((r.num_serie, "Alta" if r.tipo == "alta" else "Anulacion"), [])
        ln = lineas.pop(0) if lineas else None
        if ln is None:
            if respuesta.estado == "Correcto":
                r.estado = EstadoRegistro.CORRECTO.value
            continue
        r.codigo_error, r.descripcion_error = ln.codigo_error, ln.descripcion_error
        if ln.estado == "Correcto" or ln.codigo_error == CODIGO_DUPLICADO:
            r.estado = EstadoRegistro.CORRECTO.value
        elif ln.estado == "AceptadoConErrores":
            r.estado = EstadoRegistro.ACEPTADO_CON_ERRORES.value
        else:
            r.estado = EstadoRegistro.INCORRECTO.value
    db.flush()
    return envio


def subsanar(db: Session, registro: RegistroFacturacion) -> RegistroFacturacion:
    """Nuevo registro de alta para una factura rechazada (RechazoPrevio=X) o aceptada
    con errores (Subsanacion=S), con los datos de empresa vigentes."""
    if registro.tipo != "alta" or registro.estado not in (
        EstadoRegistro.INCORRECTO,
        EstadoRegistro.ACEPTADO_CON_ERRORES,
    ):
        raise ValueError("Solo se subsanan registros rechazados o aceptados con errores")
    conf = db.get(ConfiguracionTaller, 1)
    rechazado = registro.estado == EstadoRegistro.INCORRECTO
    registro.estado = EstadoRegistro.SUBSANADO.value
    return generar_alta(db, registro.factura, conf, subsanacion=True, rechazo_previo=rechazado)


def enviado_en_el_anio(db: Session, anio: int) -> bool:
    return bool(
        db.scalar(
            select(func.count())
            .select_from(EnvioVerifactu)
            .where(EnvioVerifactu.estado != "error", func.extract("year", EnvioVerifactu.fecha) == anio)
        )
    )


# --- Envío automático en segundo plano ---


class Trabajador:
    """Hilo que envía los registros pendientes respetando el control de flujo."""

    def __init__(self, sesiones, intervalo: float = 20):
        self._sesiones = sesiones
        self._intervalo = intervalo
        self._parar = threading.Event()
        self._hilo: threading.Thread | None = None

    def iniciar(self) -> None:
        self._hilo = threading.Thread(target=self._bucle, name="verifactu", daemon=True)
        self._hilo.start()

    def parar(self) -> None:
        self._parar.set()
        if self._hilo:
            self._hilo.join(timeout=5)

    def _bucle(self) -> None:
        while not self._parar.wait(self._intervalo):
            try:
                self.ciclo()
            except Exception:  # el hilo no debe morir por un error puntual
                log.exception("Error en el envío automático a Verifactu")

    def ciclo(self) -> None:
        with self._sesiones() as db:
            conf = db.get(ConfiguracionTaller, 1)
            if conf is None or not conf.verifactu_certificado:
                return
            # aunque la baja haya surtido efecto, lo pendiente se sigue enviando
            if turno(db).puede:
                enviar_pendientes(db)
                db.commit()
