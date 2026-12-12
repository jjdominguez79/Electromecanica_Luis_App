"""Generación de una base de datos de ejemplo de un taller.

El resultado es determinista para una misma semilla y fecha de referencia:
- configuración del taller, usuarios y empleados;
- clientes (particulares, empresas y una pequeña flota) de Cantabria con NIF válidos;
- vehículos con matrícula, bastidor, kilómetros, ITV e histórico de titulares;
- histórico de facturas de la «aplicación anterior» (tablas Clientes, Facting y
  Contenid, como en Access), que se carga con el mismo importador que usará el
  taller con sus datos reales;
- trabajo en curso: recepciones, presupuestos en todos sus estados, órdenes de
  reparación con tareas, partes de trabajo, ampliaciones por avería oculta y entregas.
"""

import csv
import random
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.datos_ejemplo import catalogo as cat
from app.importacion.motor import Informe
from app.migracion.access import migrar
from app.models import (
    Cliente,
    ConfiguracionTaller,
    Consentimiento,
    Empleado,
    LecturaKm,
    LineaOrden,
    OrdenReparacion,
    ParteTrabajo,
    Recepcion,
    TareaOrden,
    Usuario,
    Vehiculo,
    VehiculoTitular,
)
from app.models.enums import (
    EstadoOrden,
    EstadoPresupuesto,
    EstadoRecepcion,
    EstadoTarea,
    FinalidadDeposito,
    TipoDocumento,
    TipoLinea,
    TipoPresupuesto,
)
from app.models.taller import LineaPresupuesto
from app.schemas.taller import LineaIn
from app.services import taller as svc
from app.services.calendario import es_habil
from app.services.importes import redondear
from app.services.numeracion import siguiente_numero

MADRID = ZoneInfo("Europe/Madrid")
TABLAS_NEGOCIO = (
    "partes_trabajo", "tareas_orden", "lineas_orden", "lineas_presupuesto", "ordenes_reparacion",
    "presupuestos", "recepciones", "lecturas_km", "vehiculo_titulares", "consentimientos",
    "caja_movimientos", "cobros", "caja_sesiones", "verifactu_registros", "verifactu_envios",
    "lineas_factura", "facturas", "vehiculos", "clientes", "empleados", "auditoria", "usuarios", "series",
)

# --- Generadores de identificadores ---


def dni(rnd: random.Random) -> str:
    n = rnd.randint(10_000_000, 79_999_999)
    return f"{n:08d}{'TRWAGMYFPDXBNJZSQVHLCKE'[n % 23]}"


def nie(rnd: random.Random) -> str:
    letra = rnd.choice("XY")
    n = rnd.randint(1_000_000, 9_999_999)
    return f"{letra}{n:07d}{'TRWAGMYFPDXBNJZSQVHLCKE'[int(str('XYZ'.index(letra)) + f'{n:07d}') % 23]}"


def cif(rnd: random.Random, letra: str = "B") -> str:
    digitos = f"{rnd.randint(0, 9_999_999):07d}"
    pares = sum(int(d) for d in digitos[1::2])
    impares = sum(sum(divmod(int(d) * 2, 10)) for d in digitos[0::2])
    control = (10 - (pares + impares) % 10) % 10
    if letra in "PQRSNW":
        return f"{letra}{digitos}{'JABCDEFGHI'[control]}"
    return f"{letra}{digitos}{control}"


def matricula(rnd: random.Random, anio: int, usadas: set[str]) -> str:
    primera = cat.LETRA_MATRICULA.get(anio, "L")
    while True:
        m = f"{rnd.randint(0, 9999):04d}{primera}{rnd.choice(cat.CONSONANTES)}{rnd.choice(cat.CONSONANTES)}"
        if m not in usadas:
            usadas.add(m)
            return m


def bastidor(rnd: random.Random, prefijo: str, anio: int) -> str:
    validos = "ABCDEFGHJKLMNPRSTUVWXYZ0123456789"
    letras_anio = "ABCDEFGHJKLMNPRSTVWXY123456789"  # posición 10 del VIN (año modelo)
    resto = "".join(rnd.choice(validos) for _ in range(6))
    codigo_anio = letras_anio[(anio - 2010) % 30]
    return f"{prefijo}{resto}Z{codigo_anio}{rnd.randint(0, 9999999):07d}"[:17]


def telefono(rnd: random.Random, movil: bool = True) -> str:
    if movil:
        return f"6{rnd.randint(0, 99):02d} {rnd.randint(0, 999):03d} {rnd.randint(0, 999):03d}"
    return f"942 {rnd.randint(0, 999):03d} {rnd.randint(0, 999):03d}"


def sin_tildes(s: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


# --- Mundo de ejemplo ---


@dataclass
class ClienteEj:
    nombre: str
    nif: str | None
    tipo: str
    direccion: str
    codigo_postal: str
    poblacion: str
    provincia: str
    telefono: str | None
    email: str | None
    activo: bool = True  # False: solo aparece en el histórico de la aplicación anterior
    nif_historico: str | None = None  # cómo figuraba en Access (puede tener errores)
    obj: Cliente | None = None


@dataclass
class VehiculoEj:
    matricula: str
    modelo: tuple
    anio: int
    fecha_matriculacion: date
    bastidor: str
    km_anuales: int
    titulares: list[tuple[int, date, date | None]] = field(default_factory=list)  # (cliente, desde, hasta)
    activo: bool = True
    obj: Vehiculo | None = None

    def km_en(self, d: date) -> int:
        return max(5, int((d - self.fecha_matriculacion).days / 365 * self.km_anuales))

    def titular_en(self, d: date) -> int | None:
        for idx, desde, hasta in self.titulares:
            if desde <= d and (hasta is None or d < hasta):
                return idx
        return None


@dataclass
class Mundo:
    hoy: date
    clientes: list[ClienteEj]
    vehiculos: list[VehiculoEj]


def _direccion(rnd: random.Random) -> tuple[str, str, str, str]:
    poblacion, cp, provincia = rnd.choice(cat.POBLACIONES)
    via = f"{rnd.choice(cat.VIAS)} {rnd.choice(cat.CALLES)}, {rnd.randint(1, 120)}"
    if rnd.random() < 0.3:
        via += f", {rnd.randint(1, 6)}º {rnd.choice('ABCD')}"
    return via, cp, poblacion, provincia


def generar_mundo(rnd: random.Random, hoy: date, particulares: int = 70, antiguos: int = 18) -> Mundo:
    clientes: list[ClienteEj] = []
    nombres_usados: set[str] = set()

    def persona(activo: bool) -> ClienteEj:
        while True:
            nombre = rnd.choice(cat.NOMBRES_H if rnd.random() < 0.55 else cat.NOMBRES_M)
            completo = f"{nombre} {rnd.choice(cat.APELLIDOS)} {rnd.choice(cat.APELLIDOS)}"
            if completo not in nombres_usados:
                nombres_usados.add(completo)
                break
        via, cp, poblacion, provincia = _direccion(rnd)
        email = None
        if rnd.random() < 0.7:
            partes = completo.split()
            email = f"{sin_tildes(partes[0])}.{sin_tildes(partes[1])}{rnd.randint(1, 99)}@correo.example"
        return ClienteEj(
            nombre=completo,
            nif=nie(rnd) if rnd.random() < 0.08 else dni(rnd),
            tipo="particular", direccion=via, codigo_postal=cp, poblacion=poblacion, provincia=provincia,
            telefono=telefono(rnd), email=email, activo=activo,
        )

    for _ in range(particulares):
        clientes.append(persona(True))
    for nombre, tipo in cat.EMPRESAS:
        via, cp, poblacion, provincia = _direccion(rnd)
        letra = "A" if nombre.endswith("S.A.") else ("F" if "Coop" in nombre else ("V" if tipo == "aseguradora" else "B"))
        clientes.append(
            ClienteEj(
                nombre=nombre, nif=cif(rnd, letra), tipo=tipo,
                direccion=via, codigo_postal=cp, poblacion=poblacion, provincia=provincia,
                telefono=telefono(rnd, movil=False),
                email=f"administracion@{sin_tildes(nombre.split(',')[0]).replace(' ', '')[:20]}.example",
            )
        )
    for _ in range(antiguos):
        clientes.append(persona(False))
    for c in clientes:
        c.nif_historico = c.nif

    # Calidad de datos típica de una aplicación antigua (solo en clientes antiguos)
    antiguos_idx = [i for i, c in enumerate(clientes) if not c.activo]
    errata, sin_nif1, sin_nif2, con_guion = antiguos_idx[:4]
    n = clientes[errata].nif
    clientes[errata].nif_historico = n[:-1] + ("A" if n[-1] != "A" else "B")  # letra mal tecleada
    clientes[sin_nif1].nif_historico = None
    clientes[sin_nif2].nif_historico = None
    nh = clientes[con_guion].nif
    clientes[con_guion].nif_historico = f"{nh[:-1]}-{nh[-1].lower()}"

    # Vehículos
    vehiculos: list[VehiculoEj] = []
    usadas: set[str] = set()

    def vehiculo(idx_cliente: int, tipo: str | None = None, activo: bool = True) -> VehiculoEj:
        candidatos = [m for m in cat.MODELOS if tipo is None or m[7] == tipo]
        modelo = rnd.choice(candidatos)
        anio = rnd.randint(*modelo[5])
        anio = min(anio, hoy.year)
        fmat = date(anio, rnd.randint(1, 12), rnd.randint(1, 28))
        if fmat > hoy - timedelta(days=60):
            fmat = hoy - timedelta(days=rnd.randint(60, 400))
            anio = fmat.year
        km_anuales = rnd.randint(9_000, 18_000) if modelo[7] == "turismo" else rnd.randint(20_000, 45_000)
        v = VehiculoEj(
            matricula=matricula(rnd, anio, usadas), modelo=modelo, anio=anio, fecha_matriculacion=fmat,
            bastidor=bastidor(rnd, modelo[6], anio), km_anuales=km_anuales, activo=activo,
        )
        v.titulares.append((idx_cliente, fmat, None))
        vehiculos.append(v)
        return v

    for i, c in enumerate(clientes):
        if c.tipo == "particular" and c.activo:
            vehiculo(i)
            if rnd.random() < 0.15:
                vehiculo(i)
        elif c.tipo == "empresa":
            for _ in range(rnd.randint(1, 3)):
                vehiculo(i, rnd.choice(("turismo", "furgoneta")))
        elif c.tipo == "flota":
            for _ in range(3):
                vehiculo(i, "furgoneta")
        elif c.tipo == "renting":
            for _ in range(3):
                vehiculo(i, "turismo")
        elif not c.activo:
            vehiculo(i, activo=False)  # vehículo que ya no viene al taller

    # Cambios de titular: un vehículo de un cliente antiguo pasa a uno actual
    activos_part = [i for i, c in enumerate(clientes) if c.activo and c.tipo == "particular"]
    peculiares = {errata, sin_nif1, sin_nif2, con_guion}
    for v in [v for v in vehiculos if not v.activo and v.titulares[0][0] not in peculiares][:5]:
        if v.fecha_matriculacion.year > hoy.year - 3:
            continue
        cambio = date(hoy.year - rnd.randint(1, 2), rnd.randint(1, 12), rnd.randint(1, 28))
        antiguo, desde, _ = v.titulares[0]
        v.titulares[0] = (antiguo, desde, cambio)
        v.titulares.append((rnd.choice(activos_part), cambio, None))
        v.activo = True

    return Mundo(hoy=hoy, clientes=clientes, vehiculos=vehiculos)


# --- Trabajos y líneas ---


def elegir_trabajos(rnd: random.Random, combustible: str, n: int) -> list[dict]:
    posibles = [
        t for t in cat.TRABAJOS
        if (not t.get("solo") or combustible in t["solo"]) and combustible not in t.get("no", ())
    ]
    elegidos: list[dict] = []
    while len(elegidos) < n:
        t = rnd.choices(posibles, weights=[t["peso"] for t in posibles])[0]
        if t not in elegidos:
            elegidos.append(t)
    return elegidos


def lineas_de(trabajos: list[dict], combustible: str, precio_hora: Decimal, factor: Decimal = Decimal(1)):
    """[(tipo_linea, código, descripción, cantidad, precio)]"""
    lineas = []
    for t in trabajos:
        lineas.append((TipoLinea.MANO_OBRA, "MO", f"Mano de obra: {t['nombre'].lower()}", t["horas"], precio_hora))
        piezas = list(t["piezas"])
        if combustible == "diesel":
            piezas += t.get("extra_diesel", [])
        if combustible == "electrico":
            piezas = [p for p in piezas if not p[0].startswith(("ACE", "FIL-ACE", "FIL-GAS"))]
        for codigo, desc, cant, precio in piezas:
            lineas.append((TipoLinea.RECAMBIO, codigo, desc, cant, redondear(precio * factor)))
        for codigo, desc, cant, precio in t.get("otros", []):
            lineas.append((TipoLinea.OTROS, codigo, desc, cant, precio))
    return lineas


# --- Histórico (aplicación anterior) ---


def generar_historico(mundo: Mundo, rnd: random.Random, desde: date, hasta: date) -> dict[str, list[dict]]:
    """Tablas como las de la aplicación Access: Clientes, Facting y Contenid."""
    clientes = [
        {
            "NOMBRE": c.nombre.upper() if not c.activo and rnd.random() < 0.5 else c.nombre,
            "CIF": c.nif_historico,
            "DIRECCION": f"{c.direccion}, {c.codigo_postal} {c.poblacion}",
        }
        for c in mundo.clientes
    ]
    facting: list[dict] = []
    contenid: list[dict] = []
    numero = 0
    d = desde
    while d <= hasta:
        if es_habil(d):
            for _ in range(rnd.choice((0, 1, 1, 2, 2, 2, 3, 3, 4))):
                candidatos = [
                    v for v in mundo.vehiculos
                    if v.fecha_matriculacion < d and v.titular_en(d) is not None
                    and (v.activo or d.year < hasta.year - 1)  # los antiguos dejaron de venir
                ]
                v = rnd.choice(candidatos)
                c = mundo.clientes[v.titular_en(d)]
                antig = hasta.year - d.year
                factor = Decimal(1) - Decimal("0.035") * antig
                precio_hora = Decimal(42) + Decimal(min(6, max(0, d.year - 2021) * 1.5)).quantize(Decimal("0.01"))
                trabajos = elegir_trabajos(rnd, v.modelo[4], rnd.choices((1, 2, 3), weights=(60, 30, 10))[0])
                numero += 1
                base = Decimal("0.00")
                for tipo, codigo, desc, cant, precio in lineas_de(trabajos, v.modelo[4], precio_hora, factor):
                    contenid.append({
                        "REFERENCIA": numero, "Codigo": "" if tipo == TipoLinea.MANO_OBRA and rnd.random() < 0.5 else codigo,
                        "Datos": desc.upper() if rnd.random() < 0.3 else desc, "CANTIDAD": cant, "PRECIO": precio,
                    })
                    base += redondear(cant * precio)
                iva = redondear(base * Decimal(21) / 100)
                m = v.matricula
                r = rnd.random()
                if r < 0.10:
                    m = f"{m[:4]} {m[4:]}"
                elif r < 0.15:
                    m = f"{m[:4]}-{m[4:].lower()}"
                facting.append({
                    "NUMERO": numero, "FECHA": d, "CLIENTE": c.nombre, "CIF": c.nif_historico or "",
                    "TOTAL": base + iva, "BASE1": base, "IVA1": iva, "MATRICULA": m,
                })
        d += timedelta(days=1)
    return {"Clientes": clientes, "Facting": facting, "Contenid": contenid}


def exportar_sqlite(datos: dict[str, list[dict]], ruta: Path) -> Path:
    """Guarda el histórico como base SQLite con la misma estructura que Access."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if ruta.exists():
        ruta.unlink()
    con = sqlite3.connect(ruta)
    con.executescript(
        """
        CREATE TABLE Clientes (NOMBRE TEXT, CIF TEXT, DIRECCION TEXT);
        CREATE TABLE Facting (NUMERO INTEGER PRIMARY KEY, FECHA DATE, CLIENTE TEXT, CIF TEXT,
                              TOTAL NUMERIC, BASE1 NUMERIC, IVA1 NUMERIC, MATRICULA TEXT);
        CREATE TABLE Contenid (REFERENCIA INTEGER, Codigo TEXT, Datos TEXT, CANTIDAD NUMERIC, PRECIO NUMERIC);
        """
    )
    for tabla, filas in datos.items():
        if not filas:
            continue
        columnas = list(filas[0].keys())
        con.executemany(
            f"INSERT INTO {tabla} ({', '.join(columnas)}) VALUES ({', '.join('?' * len(columnas))})",
            [tuple(_sqlite(f[c]) for c in columnas) for f in filas],
        )
    con.commit()
    con.close()
    return ruta


def _sqlite(v):
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, date):
        return v.isoformat()
    return v


def exportar_csv(datos: dict[str, list[dict]], carpeta: Path) -> Path:
    """CSV con separador ';' y fechas dd/mm/aaaa, como los exporta Access en español."""
    carpeta.mkdir(parents=True, exist_ok=True)
    for tabla, filas in datos.items():
        with (carpeta / f"{tabla}.csv").open("w", newline="", encoding="cp1252") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()), delimiter=";")
            w.writeheader()
            for fila in filas:
                w.writerow({
                    k: (v.strftime("%d/%m/%Y") if isinstance(v, date) else str(v).replace(".", ",") if isinstance(v, Decimal) else v)
                    for k, v in fila.items()
                })
    return carpeta


# --- Carga en la base de datos ---


@dataclass
class Contexto:
    db: Session
    rnd: random.Random
    hoy: date
    conf: ConfiguracionTaller
    usuarios: dict[str, Usuario]
    empleados: dict[str, Empleado]


def base_vacia(db: Session) -> bool:
    return not any(
        db.scalar(select(func.count()).select_from(m)) for m in (Cliente, Vehiculo, Usuario, Recepcion)
    )


def vaciar(db: Session) -> None:
    # Con registros ya remitidos a la AEAT real, la base ya no es de ejemplo: no se vacía
    if db.scalar(text("SELECT count(*) FROM verifactu_registros WHERE entorno = 'produccion'")):
        raise RuntimeError(
            "Hay registros Verifactu enviados a producción: esta base tiene facturación real y no se vacía"
        )
    db.execute(text(f"TRUNCATE {', '.join(TABLAS_NEGOCIO)} RESTART IDENTITY CASCADE"))


def cargar_configuracion(db: Session, nif: str) -> ConfiguracionTaller:
    conf = db.get(ConfiguracionTaller, 1)
    if conf is None:
        conf = ConfiguracionTaller(id=1)
        db.add(conf)
    for k, v in cat.TALLER.items():
        setattr(conf, k, v)
    conf.nif = nif
    db.flush()
    return conf


def cargar_plantilla(db: Session) -> tuple[dict[str, Usuario], dict[str, Empleado]]:
    usuarios, empleados = {}, {}
    clave = hash_password(cat.CLAVE_DEMO)
    for username, nombre, rol, categoria, coste in cat.PLANTILLA:
        u = Usuario(username=username, nombre=nombre, rol=rol, password_hash=clave)
        db.add(u)
        usuarios[username] = u
        if coste is not None:
            e = Empleado(nombre=nombre, categoria=categoria, coste_hora=coste, usuario=u)
            db.add(e)
            empleados[username] = e
    db.flush()
    return usuarios, empleados


def cargar_maestros(db: Session, mundo: Mundo, rnd: random.Random) -> None:
    """Clientes y vehículos actuales con su ficha completa."""
    for c in mundo.clientes:
        if not c.activo:
            continue
        c.obj = Cliente(
            nombre=c.nombre, nif=c.nif, tipo=c.tipo, direccion=c.direccion, codigo_postal=c.codigo_postal,
            poblacion=c.poblacion, provincia=c.provincia, telefono=c.telefono, email=c.email,
            forma_pago="transferencia" if c.tipo != "particular" else rnd.choice(("tarjeta", "efectivo", "bizum")),
            dias_pago=30 if c.tipo in ("flota", "renting", "aseguradora") else 0,
        )
        db.add(c.obj)
        if c.tipo == "particular":
            c.obj.consentimientos.append(
                Consentimiento(
                    finalidad="comunicaciones_comerciales", otorgado=rnd.random() < 0.6, canal="papel",
                    texto="Acepto recibir avisos de mantenimiento e ITV y ofertas del taller.",
                )
            )
    db.flush()
    for v in mundo.vehiculos:
        if not v.activo:
            continue
        marca, modelo, version, motor, combustible, *_ = v.modelo
        actual = v.titulares[-1][0]
        km = v.km_en(mundo.hoy - timedelta(days=rnd.randint(20, 200)))
        edad = mundo.hoy.year - v.anio
        if edad >= 4:
            itv = mundo.hoy + timedelta(days=rnd.randint(-20, 365 if edad > 10 else 700))
        else:
            itv = date(v.fecha_matriculacion.year + 4, v.fecha_matriculacion.month, v.fecha_matriculacion.day)
        v.obj = Vehiculo(
            matricula=v.matricula, marca=marca, modelo=modelo, version=version, motor=motor,
            combustible=combustible, bastidor=v.bastidor, anio=v.anio, fecha_matriculacion=v.fecha_matriculacion,
            proxima_itv=itv, km_actuales=km, cliente=mundo.clientes[actual].obj,
        )
        db.add(v.obj)
        for idx, desde, hasta in v.titulares:
            titular = mundo.clientes[idx]
            if titular.obj is None:  # titular antiguo: se da de alta como cliente inactivo
                titular.obj = Cliente(
                    nombre=titular.nombre, nif=titular.nif, tipo=titular.tipo, direccion=titular.direccion,
                    codigo_postal=titular.codigo_postal, poblacion=titular.poblacion,
                    provincia=titular.provincia, telefono=titular.telefono, activo=False,
                    notas="Antiguo titular de un vehículo",
                )
                db.add(titular.obj)
            v.obj.titulares.append(VehiculoTitular(cliente=titular.obj, desde=desde, hasta=hasta))
        v.obj.lecturas_km.append(LecturaKm(fecha=mundo.hoy - timedelta(days=200), km=km, origen="manual"))
    db.flush()


def _momento(ctx: Contexto, dias_habiles_atras: int, hora: int, minuto: int = 0) -> datetime:
    d = ctx.hoy
    n = dias_habiles_atras
    while n > 0:
        d -= timedelta(days=1)
        if es_habil(d):
            n -= 1
    while not es_habil(d):
        d -= timedelta(days=1)
    return datetime.combine(d, time(hora, minuto), MADRID).astimezone(UTC)


def _lineas_in(lineas) -> list[LineaIn]:
    return [
        LineaIn(tipo_linea=t, codigo=c, descripcion=d, cantidad=q, precio_unitario=p)
        for t, c, d, q, p in lineas
    ]


def _recepcion(ctx: Contexto, v: VehiculoEj, cuando: datetime, trabajos: list[dict], *, renuncia: bool = False,
               finalidad: FinalidadDeposito = FinalidadDeposito.REPARACION) -> Recepcion:
    db, rnd = ctx.db, ctx.rnd
    veh = v.obj
    cliente = veh.cliente
    serie, numero = siguiente_numero(db, TipoDocumento.RESGUARDO, cuando.date())
    km = v.km_en(cuando.date())
    rec = Recepcion(
        serie=serie, numero=numero, fecha_entrada=cuando, cliente_id=cliente.id, vehiculo_id=veh.id,
        estado=EstadoRecepcion.ABIERTA.value, km=km, nivel_combustible=rnd.choice(cat.COMBUSTIBLE_NIVEL),
        danos_observados=rnd.choice(cat.DANOS), objetos_en_vehiculo=rnd.choice(cat.OBJETOS),
        solicitud_cliente=". ".join(t["solicitud"] for t in trabajos),
        finalidad=finalidad.value, fecha_prevista_entrega=(cuando + timedelta(days=rnd.randint(1, 4))).date(),
        renuncia_piezas=rnd.random() < 0.5, renuncia_presupuesto=renuncia, autoriza_prueba=True,
        firmado_en=cuando + timedelta(minutes=6), usuario_id=ctx.usuarios["marta"].id,
    )
    svc.copiar_destinatario(rec, cliente, veh)
    db.add(rec)
    svc.registrar_km(db, veh, km, cuando.date(), "recepcion")
    db.flush()
    return rec


def _presupuesto(ctx: Contexto, rec: Recepcion, v: VehiculoEj, lineas, cuando: datetime, estado: EstadoPresupuesto,
                 tipo: TipoPresupuesto = TipoPresupuesto.INICIAL, orden: OrdenReparacion | None = None,
                 observaciones: str | None = None):
    db = ctx.db
    p = svc.nuevo_presupuesto(ctx.conf, rec.cliente, rec.vehiculo, cuando.date(), tipo)
    p.serie, p.numero = siguiente_numero(db, TipoDocumento.PRESUPUESTO, cuando.date())
    p.recepcion_id = rec.id
    p.orden_id = orden.id if orden else None
    p.km = rec.km
    p.fecha_prevista_entrega = rec.fecha_prevista_entrega
    p.observaciones = observaciones
    p.usuario_id = ctx.usuarios["marta"].id
    p.creado_en = cuando
    p.lineas = svc.construir_lineas(ctx.conf, _lineas_in(lineas), LineaPresupuesto)
    svc.recalcular(p)
    p.estado = estado.value
    if estado != EstadoPresupuesto.BORRADOR:
        p.comunicado_en = cuando + timedelta(minutes=40)
        p.canal_comunicacion = ctx.rnd.choice(("email", "teléfono", "WhatsApp", "en persona"))
    if estado in (EstadoPresupuesto.ACEPTADO, EstadoPresupuesto.RECHAZADO):
        p.respondido_en = cuando + timedelta(hours=2)
    db.add(p)
    db.flush()
    return p


def _orden(ctx: Contexto, rec: Recepcion, presupuesto, cuando: datetime, diagnostico: str | None = None):
    orden = OrdenReparacion(
        estado=EstadoOrden.ABIERTA.value, cliente_id=rec.cliente_id, vehiculo_id=rec.vehiculo_id,
        recepcion_id=rec.id, presupuesto_id=presupuesto.id if presupuesto else None,
        jefe_taller_id=ctx.empleados["antonio"].id, km_entrada=rec.km, trabajo_solicitado=rec.solicitud_cliente,
        fecha_prevista=rec.fecha_prevista_entrega, diagnostico=diagnostico, fecha_apertura=cuando,
        usuario_id=ctx.usuarios["antonio"].id, lineas=[], tareas=[],
    )
    orden.serie, orden.numero = siguiente_numero(ctx.db, TipoDocumento.ORDEN, cuando.date())
    svc.copiar_destinatario(orden, rec.cliente, rec.vehiculo)
    if presupuesto is not None:
        svc.incorporar_lineas(orden, presupuesto)
    ctx.db.add(orden)
    ctx.db.flush()
    return orden


def _asignar(ctx: Contexto, orden: OrdenReparacion, mecanicos: list[str], inicio: datetime,
             terminadas: int, en_curso: int = 0) -> None:
    """Asigna las tareas y crea los partes: las primeras `terminadas` con parte cerrado,
    las siguientes `en_curso` con un parte abierto (mecánico fichado ahora)."""
    momento = inicio + timedelta(minutes=30)
    for i, tarea in enumerate(orden.tareas):
        quien = ctx.empleados[mecanicos[i % len(mecanicos)]]
        tarea.empleado_id = quien.id
        horas = float(tarea.horas_previstas or Decimal("1")) * ctx.rnd.uniform(0.8, 1.25)
        if i < terminadas:
            tarea.estado = EstadoTarea.TERMINADA.value
            fin = momento + timedelta(hours=horas)
            tarea.partes.append(ParteTrabajo(empleado_id=quien.id, inicio=momento, fin=fin))
            momento = fin + timedelta(minutes=15)
        elif i < terminadas + en_curso:
            tarea.estado = EstadoTarea.EN_CURSO.value
            abierto = min(momento, datetime.now(UTC) - timedelta(minutes=40))
            tarea.partes.append(ParteTrabajo(empleado_id=quien.id, inicio=abierto, notas="En curso"))
    ctx.db.flush()


def cargar_taller(ctx: Contexto, mundo: Mundo) -> dict[str, int]:
    """Trabajo en curso del taller: un escenario por cada situación habitual."""
    rnd = ctx.rnd
    disponibles = [v for v in mundo.vehiculos if v.activo and v.obj is not None]
    rnd.shuffle(disponibles)
    pila = iter(disponibles)
    ph = ctx.conf.precio_hora
    resumen: dict[str, int] = {}

    def nuevo(n_trabajos: int = 1):
        v = next(pila)
        trabajos = elegir_trabajos(rnd, v.modelo[4], n_trabajos)
        return v, trabajos, lineas_de(trabajos, v.modelo[4], ph)

    def cuenta(clave: str) -> None:
        resumen[clave] = resumen.get(clave, 0) + 1

    # 1-3) Presupuestos pendientes: borrador de hoy y dos enviados sin respuesta
    for dias, estado in ((0, EstadoPresupuesto.BORRADOR), (1, EstadoPresupuesto.ENVIADO), (2, EstadoPresupuesto.ENVIADO)):
        v, trabajos, lineas = nuevo(rnd.choice((1, 2)))
        cuando = _momento(ctx, dias, 9, 10 + dias * 5)
        rec = _recepcion(ctx, v, cuando, trabajos, finalidad=FinalidadDeposito.PRESUPUESTO)
        _presupuesto(ctx, rec, v, lineas, cuando + timedelta(hours=1), estado)
        cuenta(f"presupuestos {estado.value}")

    # 4) Presupuesto rechazado: el cliente retira el vehículo sin reparar
    v, trabajos, lineas = nuevo(2)
    cuando = _momento(ctx, 4, 10)
    rec = _recepcion(ctx, v, cuando, trabajos, finalidad=FinalidadDeposito.PRESUPUESTO)
    _presupuesto(ctx, rec, v, lineas, cuando + timedelta(hours=1), EstadoPresupuesto.RECHAZADO,
                 observaciones="El cliente prefiere esperar")
    rec.estado = EstadoRecepcion.CERRADA.value
    rec.fecha_salida = _momento(ctx, 3, 18)
    cuenta("presupuestos rechazado")

    # 5) Renuncia expresa al presupuesto: orden abierta para diagnosis
    v = next(pila)
    diag = [t for t in cat.TRABAJOS if t["nombre"].startswith("Diagnosis")]
    cuando = _momento(ctx, 1, 8, 45)
    rec = _recepcion(ctx, v, cuando, diag, renuncia=True)
    orden = _orden(ctx, rec, None, cuando + timedelta(minutes=20))
    orden.tareas.append(TareaOrden(descripcion="Diagnosis electrónica y prueba en carretera",
                                   horas_previstas=Decimal("0.5"), empleado_id=ctx.empleados["david"].id))
    ctx.db.flush()
    cuenta("órdenes abierta")

    def con_presupuesto(dias: int, n: int = 1):
        v, trabajos, lineas = nuevo(n)
        cuando = _momento(ctx, dias, 8, 30)
        rec = _recepcion(ctx, v, cuando, trabajos)
        p = _presupuesto(ctx, rec, v, lineas, cuando + timedelta(minutes=50), EstadoPresupuesto.ACEPTADO)
        orden = _orden(ctx, rec, p, cuando + timedelta(hours=3))
        return v, rec, orden

    # 6-7) Órdenes en curso: un mecánico fichado ahora mismo y otra a medias
    v, rec, orden = con_presupuesto(3, 2)
    orden.estado = EstadoOrden.EN_CURSO.value
    _asignar(ctx, orden, ["jose", "raul"], orden.fecha_apertura, terminadas=1, en_curso=1)
    cuenta("órdenes en_curso")
    v, rec, orden = con_presupuesto(2, 2)
    orden.estado = EstadoOrden.EN_CURSO.value
    _asignar(ctx, orden, ["david"], orden.fecha_apertura, terminadas=1, en_curso=0)
    cuenta("órdenes en_curso")

    # 8) Esperando piezas
    v, rec, orden = con_presupuesto(5)
    orden.estado = EstadoOrden.ESPERA_PIEZAS.value
    orden.observaciones = "Pendiente de recibir recambio del proveedor"
    _asignar(ctx, orden, ["raul"], orden.fecha_apertura, terminadas=0)
    cuenta("órdenes espera_piezas")

    # 9) Avería oculta: ampliación comunicada al cliente y pendiente de respuesta (art. 14.6)
    v, rec, orden = con_presupuesto(3)
    orden.estado = EstadoOrden.EN_CURSO.value
    _asignar(ctx, orden, ["jose"], orden.fecha_apertura, terminadas=1)
    averia, piezas, horas = rnd.choice(cat.AVERIAS_OCULTAS)
    lineas = [(TipoLinea.MANO_OBRA, "MO", f"Mano de obra: {averia.lower()}", horas, ctx.conf.precio_hora)]
    lineas += [(TipoLinea.RECAMBIO, c, d, q, p) for c, d, q, p in piezas]
    _presupuesto(ctx, rec, v, lineas, _momento(ctx, 1, 11), EstadoPresupuesto.ENVIADO,
                 TipoPresupuesto.AMPLIACION, orden, observaciones=averia)
    cuenta("ampliaciones pendientes")
    cuenta("órdenes en_curso")

    # 10-11) Terminadas con aviso de recogida; una ya genera estancia (art. 15.2)
    for dias_aviso in (1, 6):
        v, rec, orden = con_presupuesto(dias_aviso + 3)
        _asignar(ctx, orden, ["jose", "david"], orden.fecha_apertura, terminadas=len(orden.tareas))
        orden.estado = EstadoOrden.TERMINADA.value
        orden.fecha_terminacion = _momento(ctx, dias_aviso, 17)
        orden.fecha_aviso_recogida = _momento(ctx, dias_aviso, 17, 30)
        cuenta("órdenes terminada")

    # 12-13) Entregadas (pendientes de facturar); una con ampliación aceptada
    for dias_entrega, con_ampliacion in ((2, True), (4, False)):
        v, rec, orden = con_presupuesto(dias_entrega + 5, 2)
        if con_ampliacion:
            averia, piezas, horas = rnd.choice(cat.AVERIAS_OCULTAS)
            lineas = [(TipoLinea.MANO_OBRA, "MO", f"Mano de obra: {averia.lower()}", horas, ctx.conf.precio_hora)]
            lineas += [(TipoLinea.RECAMBIO, c, d, q, p) for c, d, q, p in piezas]
            amp = _presupuesto(ctx, rec, v, lineas, orden.fecha_apertura + timedelta(hours=5),
                               EstadoPresupuesto.ACEPTADO, TipoPresupuesto.AMPLIACION, orden, observaciones=averia)
            svc.incorporar_lineas(orden, amp)
            ctx.db.flush()
        _asignar(ctx, orden, ["raul", "jose"], orden.fecha_apertura, terminadas=len(orden.tareas))
        orden.estado = EstadoOrden.ENTREGADA.value
        orden.fecha_terminacion = _momento(ctx, dias_entrega + 1, 16)
        orden.fecha_aviso_recogida = _momento(ctx, dias_entrega + 1, 16, 30)
        orden.fecha_entrega = _momento(ctx, dias_entrega, 12)
        orden.km_salida = (orden.km_entrada or 0) + rnd.randint(3, 15)
        orden.piezas_entregadas = not rec.renuncia_piezas
        rec.estado = EstadoRecepcion.CERRADA.value
        rec.fecha_salida = orden.fecha_entrega
        cuenta("órdenes entregada")

    # 14) Furgoneta de flota con renuncia a presupuesto (contrato de mantenimiento)
    flota = [v for v in disponibles if v.obj.cliente is not None and v.obj.cliente.tipo == "flota"]
    usados = {r for r in ctx.db.scalars(select(Recepcion.vehiculo_id))}
    flota = [v for v in flota if v.obj.id not in usados]
    if flota:
        v = flota[0]
        trabajos = [cat.TRABAJOS[0]]
        cuando = _momento(ctx, 0, 8, 15)
        rec = _recepcion(ctx, v, cuando, trabajos, renuncia=True)
        orden = _orden(ctx, rec, None, cuando + timedelta(minutes=10),
                       diagnostico="Mantenimiento periódico según contrato de flota")
        ctx.db.flush()
        orden.lineas.extend(
            svc.construir_lineas(ctx.conf, _lineas_in(lineas_de(trabajos, v.modelo[4], ph)),
                                 LineaOrden)
        )
        orden.tareas.append(TareaOrden(descripcion=trabajos[0]["nombre"], horas_previstas=trabajos[0]["horas"]))
        svc.recalcular(orden)
        _asignar(ctx, orden, ["raul"], cuando, terminadas=0, en_curso=1)
        orden.estado = EstadoOrden.EN_CURSO.value
        cuenta("órdenes en_curso")
    ctx.db.flush()
    return resumen


def periodo_historico(hoy: date, anios: int) -> tuple[date, date]:
    """La aplicación anterior se usó hasta tres semanas antes de la fecha de referencia."""
    return date(hoy.year - anios, 1, 2), hoy - timedelta(days=21)


def cargar_todo(db: Session, semilla: int = 2026, hoy: date | None = None, historico: bool = True,
                anios_historico: int = 5) -> dict:
    """Genera y carga toda la base de ejemplo. No hace commit."""
    hoy = hoy or datetime.now(MADRID).date()
    rnd = random.Random(semilla)
    mundo = generar_mundo(rnd, hoy)
    conf = cargar_configuracion(db, dni(rnd))  # autónomo: NIF de persona física
    usuarios, empleados = cargar_plantilla(db)
    cargar_maestros(db, mundo, rnd)

    datos_hist = generar_historico(mundo, random.Random(semilla + 1), *periodo_historico(hoy, anios_historico))
    informe = None
    if historico:
        informe = Informe()
        migrar(db, datos_hist, informe)

    ctx = Contexto(db=db, rnd=rnd, hoy=hoy, conf=conf, usuarios=usuarios, empleados=empleados)
    taller = cargar_taller(ctx, mundo)
    return {"mundo": mundo, "historico": datos_hist, "informe": informe, "taller": taller}
