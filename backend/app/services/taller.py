"""Reglas de negocio del ciclo recepción → presupuesto → orden de reparación.

Referencias al RD 1457/1986, que regula la actividad de los talleres de
reparación de vehículos automóviles.
"""

from collections.abc import Collection
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Cliente,
    ConfiguracionTaller,
    LecturaKm,
    LineaOrden,
    LineaPresupuesto,
    OrdenReparacion,
    Presupuesto,
    Recepcion,
    TareaOrden,
    Vehiculo,
    VehiculoTitular,
)
from app.models.enums import (
    EstadoOrden,
    EstadoPresupuesto,
    EstadoRecepcion,
    TipoLinea,
    TipoPresupuesto,
)
from app.schemas.taller import LineaIn
from app.services.calendario import SIN_FESTIVOS, a_fecha, dias_habiles_entre, sumar_dias_habiles
from app.services.importes import importe_linea, totales

PLAZO_AVERIA_OCULTA = timedelta(hours=48)
DIAS_SIN_ESTANCIA = 3

# Transiciones permitidas de la orden de reparación
TRANSICIONES: dict[EstadoOrden, set[EstadoOrden]] = {
    EstadoOrden.ABIERTA: {EstadoOrden.ESPERA_PIEZAS, EstadoOrden.EN_CURSO, EstadoOrden.ANULADA},
    EstadoOrden.ESPERA_PIEZAS: {EstadoOrden.ABIERTA, EstadoOrden.EN_CURSO, EstadoOrden.ANULADA},
    EstadoOrden.EN_CURSO: {EstadoOrden.ESPERA_PIEZAS, EstadoOrden.TERMINADA},
    EstadoOrden.TERMINADA: {EstadoOrden.EN_CURSO, EstadoOrden.ENTREGADA},
    EstadoOrden.ENTREGADA: {EstadoOrden.FACTURADA},
    EstadoOrden.FACTURADA: set(),
    EstadoOrden.ANULADA: set(),
}
ESTADOS_EDITABLES = {EstadoOrden.ABIERTA, EstadoOrden.ESPERA_PIEZAS, EstadoOrden.EN_CURSO}
ESTADOS_CERRADOS = {EstadoOrden.ENTREGADA, EstadoOrden.FACTURADA, EstadoOrden.ANULADA}


def conflicto(msg: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, msg)


def ahora() -> datetime:
    return datetime.now(UTC)


def get_or_404[T](db: Session, modelo: type[T], id_: int, nombre: str) -> T:
    obj = db.get(modelo, id_)
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"{nombre} no encontrado")
    return obj


def describir_vehiculo(v: Vehiculo) -> str | None:
    partes = [p for p in (v.marca, v.modelo, v.version) if p]
    return " ".join(partes) or None


def copiar_destinatario(doc, cliente: Cliente, vehiculo: Vehiculo) -> None:
    direccion = ", ".join(p for p in (cliente.direccion, cliente.codigo_postal, cliente.poblacion) if p)
    doc.nombre_cliente = cliente.nombre
    doc.nif_cliente = cliente.nif
    doc.direccion_cliente = direccion or None
    doc.telefono_cliente = cliente.telefono
    doc.matricula = vehiculo.matricula
    doc.descripcion_vehiculo = describir_vehiculo(vehiculo)


# --- Vehículo: titulares y kilómetros ---


def cambiar_titular(db: Session, vehiculo: Vehiculo, cliente_id: int | None, fecha: date) -> None:
    """Cierra la titularidad vigente y abre una nueva si cambia el cliente."""
    if vehiculo.cliente_id == cliente_id and (cliente_id is None or vehiculo.titulares):
        return
    vigente = db.scalar(
        select(VehiculoTitular).where(
            VehiculoTitular.vehiculo_id == vehiculo.id, VehiculoTitular.hasta.is_(None)
        )
    )
    if vigente is not None and vigente.cliente_id != cliente_id:
        vigente.hasta = fecha
    if cliente_id is not None and (vigente is None or vigente.cliente_id != cliente_id):
        db.add(VehiculoTitular(vehiculo_id=vehiculo.id, cliente_id=cliente_id, desde=fecha))
    vehiculo.cliente_id = cliente_id


def registrar_km(db: Session, vehiculo: Vehiculo, km: int | None, fecha: date, origen: str) -> None:
    if km is None:
        return
    db.add(LecturaKm(vehiculo_id=vehiculo.id, fecha=fecha, km=km, origen=origen))
    if vehiculo.km_actuales is None or km > vehiculo.km_actuales:
        vehiculo.km_actuales = km


# --- Líneas e importes ---


def construir_lineas(conf: ConfiguracionTaller, entrada: list[LineaIn], clase):
    lineas = []
    for i, li in enumerate(entrada, start=1):
        precio = li.precio_unitario
        if precio is None:
            if li.tipo_linea != TipoLinea.MANO_OBRA:
                raise HTTPException(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    f"Línea {i}: falta el precio unitario",
                )
            precio = conf.precio_hora
        tipo_iva = li.tipo_iva if li.tipo_iva is not None else conf.tipo_iva
        lineas.append(
            clase(
                orden=i,
                tipo_linea=li.tipo_linea.value,
                codigo=li.codigo,
                descripcion=li.descripcion,
                cantidad=li.cantidad,
                precio_unitario=precio,
                descuento=li.descuento,
                tipo_iva=tipo_iva,
                importe=importe_linea(li.cantidad, Decimal(precio), li.descuento),
            )
        )
    return lineas


def recalcular(doc) -> None:
    doc.base_imponible, doc.cuota_iva, doc.total = totales(doc.lineas)


# --- Recepción ---


def recepcion_abierta(rec: Recepcion) -> None:
    if rec.estado != EstadoRecepcion.ABIERTA:
        raise conflicto("La recepción está cerrada: el vehículo ya salió del taller")


# --- Presupuesto ---


def caducar_si_procede(p: Presupuesto, hoy: date) -> None:
    if p.estado in (EstadoPresupuesto.BORRADOR, EstadoPresupuesto.ENVIADO) and hoy > p.valido_hasta:
        p.estado = EstadoPresupuesto.CADUCADO.value


def nuevo_presupuesto(
    conf: ConfiguracionTaller,
    cliente: Cliente,
    vehiculo: Vehiculo,
    hoy: date,
    tipo: TipoPresupuesto,
    festivos: Collection[date] = SIN_FESTIVOS,
) -> Presupuesto:
    p = Presupuesto(
        tipo=tipo.value,
        estado=EstadoPresupuesto.BORRADOR.value,
        fecha=hoy,
        valido_hasta=sumar_dias_habiles(hoy, conf.validez_presupuesto_dias, festivos),
        cliente_id=cliente.id,
        vehiculo_id=vehiculo.id,
    )
    copiar_destinatario(p, cliente, vehiculo)
    return p


def comunicado_fuera_de_plazo(p: Presupuesto) -> bool:
    if p.tipo != TipoPresupuesto.AMPLIACION or p.creado_en is None:
        return False
    referencia = p.comunicado_en or ahora()
    return referencia - p.creado_en > PLAZO_AVERIA_OCULTA


def aceptar_presupuesto(db: Session, p: Presupuesto, hoy: date) -> None:
    caducar_si_procede(p, hoy)
    if p.estado == EstadoPresupuesto.CADUCADO:
        raise conflicto(f"El presupuesto caducó el {p.valido_hasta:%d/%m/%Y}; hay que emitir uno nuevo")
    if p.estado not in (EstadoPresupuesto.BORRADOR, EstadoPresupuesto.ENVIADO):
        raise conflicto(f"No se puede aceptar un presupuesto {p.estado}")
    p.estado = EstadoPresupuesto.ACEPTADO.value
    p.respondido_en = ahora()
    if p.tipo == TipoPresupuesto.AMPLIACION and p.orden_id is not None:
        orden = db.get(OrdenReparacion, p.orden_id)
        if orden is not None:
            incorporar_lineas(orden, p)


def incorporar_lineas(orden: OrdenReparacion, p: Presupuesto) -> None:
    """Copia las líneas del presupuesto a la orden y crea una tarea por cada línea
    de mano de obra."""
    base = len(orden.lineas)
    for i, lp in enumerate(p.lineas, start=1):
        orden.lineas.append(
            LineaOrden(
                orden=base + i,
                tipo_linea=lp.tipo_linea,
                codigo=lp.codigo,
                descripcion=lp.descripcion,
                cantidad=lp.cantidad,
                precio_unitario=lp.precio_unitario,
                descuento=lp.descuento,
                tipo_iva=lp.tipo_iva,
                importe=lp.importe,
                presupuesto_id=p.id,
            )
        )
        if lp.tipo_linea == TipoLinea.MANO_OBRA:
            orden.tareas.append(TareaOrden(descripcion=lp.descripcion, horas_previstas=lp.cantidad))
    recalcular(orden)


# --- Orden de reparación ---


def puede_iniciar(orden: OrdenReparacion) -> bool:
    """Art. 14.2: sin presupuesto aceptado ni renuncia expresa no se puede reparar."""
    if orden.presupuesto is not None and orden.presupuesto.estado == EstadoPresupuesto.ACEPTADO:
        return True
    return bool(orden.recepcion and orden.recepcion.renuncia_presupuesto)


def ampliaciones_pendientes(orden: OrdenReparacion) -> list[Presupuesto]:
    return [
        a
        for a in orden.ampliaciones
        if a.estado in (EstadoPresupuesto.BORRADOR, EstadoPresupuesto.ENVIADO)
    ]


def cambiar_estado(orden: OrdenReparacion, nuevo: EstadoOrden) -> None:
    actual = EstadoOrden(orden.estado)
    if nuevo == EstadoOrden.FACTURADA:
        raise conflicto("La orden pasa a facturada al emitir su factura")
    if nuevo not in TRANSICIONES[actual]:
        raise conflicto(f"No se puede pasar de '{actual}' a '{nuevo}'")
    if nuevo == EstadoOrden.EN_CURSO and not puede_iniciar(orden):
        raise conflicto(
            "No se puede iniciar la reparación sin presupuesto aceptado o renuncia "
            "expresa del cliente (RD 1457/1986, art. 14)"
        )
    if nuevo == EstadoOrden.TERMINADA:
        if ampliaciones_pendientes(orden):
            raise conflicto("Hay ampliaciones de presupuesto pendientes de respuesta del cliente")
        orden.fecha_terminacion = ahora()
    if nuevo == EstadoOrden.EN_CURSO:
        orden.fecha_terminacion = None
        orden.fecha_aviso_recogida = None
    orden.estado = nuevo.value


def editable(orden: OrdenReparacion) -> None:
    if orden.estado not in ESTADOS_EDITABLES:
        raise conflicto(f"La orden está {orden.estado} y ya no admite cambios")


def dias_estancia_cobrables(
    orden: OrdenReparacion, hoy: date, festivos: Collection[date] = SIN_FESTIVOS
) -> int:
    """Art. 15.2: solo se cobra estancia si el cliente no recoge en 3 días hábiles
    desde el aviso, y solo por los días que exceden ese plazo."""
    if orden.fecha_aviso_recogida is None:
        return 0
    fin = a_fecha(orden.fecha_entrega) if orden.fecha_entrega else hoy
    return max(0, dias_habiles_entre(a_fecha(orden.fecha_aviso_recogida), fin, festivos) - DIAS_SIN_ESTANCIA)


def vehiculo_fuera(o: OrdenReparacion) -> bool:
    """La orden ya no retiene el vehículo: entregada, anulada, o facturada y entregada."""
    if o.estado == EstadoOrden.FACTURADA:
        return o.fecha_entrega is not None
    return o.estado in (EstadoOrden.ENTREGADA, EstadoOrden.ANULADA)


def cerrar_recepcion_si_procede(db: Session, recepcion: Recepcion | None) -> None:
    if recepcion is None:
        return
    pendientes = [o for o in recepcion.ordenes if not vehiculo_fuera(o)]
    if not pendientes:
        recepcion.estado = EstadoRecepcion.CERRADA.value
        recepcion.fecha_salida = ahora()


def lineas_presupuesto(conf, entrada) -> list[LineaPresupuesto]:
    return construir_lineas(conf, entrada, LineaPresupuesto)


def lineas_orden(conf, entrada) -> list[LineaOrden]:
    return construir_lineas(conf, entrada, LineaOrden)
