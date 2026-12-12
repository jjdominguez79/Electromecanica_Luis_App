"""Carga de datos ya mapeados al formato canónico de la aplicación.

El formato canónico es un diccionario con cuatro listas de filas (todas opcionales):

    clientes:  nombre*, nif, tipo, direccion, codigo_postal, poblacion, provincia,
               telefono, email, notas
    vehiculos: matricula*, marca, modelo, version, motor, combustible, bastidor, anio,
               fecha_matriculacion, proxima_itv, km_actuales, cliente_nif, cliente_nombre
    facturas:  numero*, fecha*, serie, cliente_nombre, cliente_nif, direccion_cliente,
               matricula, base, iva, total
    lineas:    factura_numero*, factura_serie, codigo, descripcion, cantidad, precio,
               descuento, tipo_iva

Criterios profesionales que aplica:
- Las facturas importadas se marcan con origen 'legacy': no se renumeran, no se
  envían a la AEAT y no consumen la numeración de las series de la aplicación.
- La carga es repetible: antes de cargar se borran las facturas 'legacy' de las
  series afectadas; clientes y vehículos se reutilizan (por NIF, nombre o matrícula)
  y solo se completan los campos vacíos, nunca se pisan datos ya existentes.
- Nunca se sobrescribe una factura emitida en la aplicación: si coincide serie y
  número, la importada se omite y se anota la incidencia.
- Todo queda en un informe con contadores, cuadre por ejercicio e incidencias.
"""

import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Cliente, Factura, LineaFactura, Vehiculo, VehiculoTitular
from app.models.enums import TipoCliente, TipoLinea
from app.schemas.vehiculo import normalizar_matricula
from app.services import nif as nifs
from app.services.importes import redondear

SERIE_HISTORICA = "HIST"
TOLERANCIA = Decimal("0.02")
RE_MATRICULA = re.compile(r"^(\d{4}[BCDFGHJKLMNPRSTVWXYZ]{3}|[A-Z]{1,2}\d{4}[A-Z]{0,2}|[A-Z]\d{4}[A-Z]{3})$")
RE_MANO_OBRA = re.compile(r"\b(MANO\s+DE\s+OBRA|M\.?\s?O\.?|MO|HORAS?|DIAGNOSIS)\b", re.IGNORECASE)
RE_NUMERO_CON_SERIE = re.compile(r"^(.*?)[\s\-/]*(\d+)$")
TIPOS_IVA = (Decimal(0), Decimal(4), Decimal(5), Decimal(7), Decimal(8), Decimal(10), Decimal(16), Decimal(18), Decimal(21))


# --- Conversión de valores ---


def texto(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def decimal(v) -> Decimal | None:
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v))
    s = str(v).strip().replace("€", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def entero(v) -> int | None:
    d = decimal(v)
    if d is None:
        return None
    try:
        return int(d)
    except (InvalidOperation, ValueError, OverflowError):
        return None


def fecha(v) -> date | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip().split(" ")[0].split("T")[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%y", "%d/%m/%y", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def clave_nombre(nombre: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", nombre.upper())


def clasificar_linea(codigo: str | None, descripcion: str | None) -> TipoLinea:
    if RE_MANO_OBRA.search(f"{codigo or ''} {descripcion or ''}"):
        return TipoLinea.MANO_OBRA
    if codigo:
        return TipoLinea.RECAMBIO
    return TipoLinea.OTROS


def _corta(v: str | None, n: int) -> str | None:
    return v[:n] if v else v


# --- Informe ---


@dataclass
class Informe:
    incidencias: list[tuple[str, str, str]] = field(default_factory=list)  # (tipo, referencia, detalle)
    contadores: Counter = field(default_factory=Counter)
    cuadre: dict[int, dict[str, Decimal]] = field(
        default_factory=lambda: defaultdict(lambda: defaultdict(Decimal))
    )

    def add(self, tipo: str, referencia, detalle: str) -> None:
        self.incidencias.append((tipo, str(referencia), detalle))
        self.contadores[f"incidencia: {tipo}"] += 1

    def como_dict(self, max_incidencias: int = 500) -> dict:
        return {
            "contadores": dict(sorted(self.contadores.items())),
            "cuadre": [
                {
                    "ejercicio": anio,
                    "facturas": int(c["n"]),
                    "base": str(redondear(c["base"])),
                    "iva": str(redondear(c["iva"])),
                    "total": str(redondear(c["total"])),
                }
                for anio, c in sorted(self.cuadre.items())
            ],
            "total_incidencias": len(self.incidencias),
            "incidencias": [
                {"tipo": t, "referencia": r, "detalle": d} for t, r, d in self.incidencias[:max_incidencias]
            ],
        }

    def escribir(self, destino: Path) -> tuple[Path, Path]:
        destino.parent.mkdir(parents=True, exist_ok=True)
        md = destino.with_suffix(".md")
        csv_path = destino.with_suffix(".csv")
        lineas = ["# Informe de importación de datos", "", f"Generado: {datetime.now():%d/%m/%Y %H:%M}", ""]
        lineas += ["## Resumen", "", "| Concepto | Cantidad |", "| --- | ---: |"]
        lineas += [f"| {k} | {v} |" for k, v in sorted(self.contadores.items())]
        lineas += ["", "## Cuadre de facturas por ejercicio", ""]
        lineas += ["| Ejercicio | Facturas | Base | IVA | Total |", "| --- | ---: | ---: | ---: | ---: |"]
        for anio in sorted(self.cuadre):
            c = self.cuadre[anio]
            lineas.append(f"| {anio} | {int(c['n'])} | {c['base']:.2f} | {c['iva']:.2f} | {c['total']:.2f} |")
        lineas += ["", f"Detalle de incidencias en `{csv_path.name}`."]
        md.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["tipo", "referencia", "detalle"])
            w.writerows(self.incidencias)
        return md, csv_path


# --- Carga ---


CAMPOS_CLIENTE = ("direccion", "codigo_postal", "poblacion", "provincia", "telefono", "email", "notas")
LARGOS_CLIENTE = {"direccion": 250, "codigo_postal": 10, "poblacion": 100, "provincia": 100, "telefono": 30, "email": 150}
CAMPOS_VEHICULO = {"marca": 60, "modelo": 80, "version": 80, "motor": 40, "combustible": 20}


class _Clientes:
    """Localiza o crea clientes evitando duplicados (por NIF y por nombre normalizado)."""

    def __init__(self, db: Session, informe: Informe, nota: str):
        self.db, self.informe, self.nota = db, informe, nota
        self.por_nif: dict[str, Cliente] = {}
        self.por_nombre: dict[str, Cliente] = {}
        self.nif_revisados: set[str] = set()
        for c in db.scalars(select(Cliente)):
            if c.nif:
                self.por_nif.setdefault(c.nif, c)
            self.por_nombre.setdefault(clave_nombre(c.nombre), c)

    def buscar(self, nombre: str | None, nif: str | None) -> Cliente | None:
        if nif and nif in self.por_nif:
            return self.por_nif[nif]
        if nombre and clave_nombre(nombre) in self.por_nombre:
            existente = self.por_nombre[clave_nombre(nombre)]
            if nif and existente.nif and existente.nif != nif:
                return None
            return existente
        return None

    def obtener(self, datos: dict, ref: str, crear: bool = True) -> Cliente | None:
        nombre = texto(datos.get("nombre"))
        nif_n = nifs.normalizar(texto(datos.get("nif")))
        if nif_n and nif_n not in self.nif_revisados:
            self.nif_revisados.add(nif_n)
            if not nifs.es_valido(nif_n):
                self.informe.add("NIF no válido", ref, f"{nombre}: {nif_n}")
        if nif_n and len(nif_n) > 20:
            self.informe.add("NIF demasiado largo", ref, f"{nif_n}; se descarta")
            nif_n = None
        c = self.buscar(nombre, nif_n)
        if c is None and nombre and nif_n and clave_nombre(nombre) in self.por_nombre:
            otro = self.por_nombre[clave_nombre(nombre)]
            self.informe.add("mismo nombre, distinto NIF", ref, f"{nombre}: {otro.nif} / {nif_n}")
        if c is not None:
            self._completar(c, datos, nif_n)
            return c
        if not nombre or not crear:
            return None
        tipo = texto(datos.get("tipo"))
        if tipo and tipo.lower() not in {t.value for t in TipoCliente}:
            self.informe.add("tipo de cliente desconocido", ref, f"{tipo}; se usa 'particular'")
            tipo = None
        c = Cliente(
            nombre=nombre[:200],
            nif=nif_n,
            tipo=(tipo or self._tipo_por_nif(nif_n)).lower(),
            notas=texto(datos.get("notas")) or self.nota,
        )
        for campo, largo in LARGOS_CLIENTE.items():
            setattr(c, campo, _corta(texto(datos.get(campo)), largo))
        self.db.add(c)
        self.informe.contadores["clientes creados"] += 1
        if nif_n:
            self.por_nif[nif_n] = c
        self.por_nombre[clave_nombre(nombre)] = c
        return c

    @staticmethod
    def _tipo_por_nif(nif_n: str | None) -> str:
        if nif_n and nif_n[0] in "ABCDEFGHJNPQRSUVW":
            return TipoCliente.EMPRESA.value
        return TipoCliente.PARTICULAR.value

    def _completar(self, c: Cliente, datos: dict, nif_n: str | None) -> None:
        cambiado = False
        if nif_n and not c.nif:
            c.nif = nif_n
            self.por_nif[nif_n] = c
            cambiado = True
        for campo, largo in LARGOS_CLIENTE.items():
            valor = _corta(texto(datos.get(campo)), largo)
            if valor and not getattr(c, campo):
                setattr(c, campo, valor)
                cambiado = True
        if cambiado and c.id is not None:
            self.informe.contadores["clientes completados"] += 1


class _Vehiculos:
    def __init__(self, db: Session, informe: Informe, nota: str):
        self.db, self.informe, self.nota = db, informe, nota
        self.por_matricula = {v.matricula: v for v in db.scalars(select(Vehiculo))}

    def obtener(self, matricula: str | None, cliente: Cliente | None, desde: date | None, ref: str,
                datos: dict | None = None) -> Vehiculo | None:
        if not matricula:
            return None
        matricula = normalizar_matricula(matricula)
        if not RE_MATRICULA.match(matricula):
            self.informe.add("matrícula con formato no reconocido", ref, matricula)
        if len(matricula) > 15:
            self.informe.add("matrícula demasiado larga", ref, f"{matricula}; no se crea el vehículo")
            return None
        v = self.por_matricula.get(matricula)
        datos = datos or {}
        if v is None:
            v = Vehiculo(matricula=matricula, cliente=cliente, notas=texto(datos.get("notas")) or self.nota)
            self.db.add(v)
            self.por_matricula[matricula] = v
            self.informe.contadores["vehículos creados"] += 1
            if cliente is not None:
                self.db.add(VehiculoTitular(vehiculo=v, cliente=cliente, desde=desde or date.today()))
        elif v.cliente is None and cliente is not None:
            v.cliente = cliente
            self.db.add(VehiculoTitular(vehiculo=v, cliente=cliente, desde=desde or date.today()))
        self._completar(v, datos, ref)
        return v

    def _completar(self, v: Vehiculo, datos: dict, ref: str) -> None:
        for campo, largo in CAMPOS_VEHICULO.items():
            valor = _corta(texto(datos.get(campo)), largo)
            if valor and not getattr(v, campo):
                setattr(v, campo, valor)
        bastidor = texto(datos.get("bastidor"))
        if bastidor and not v.bastidor:
            bastidor = bastidor.replace(" ", "").upper()
            if len(bastidor) != 17:
                self.informe.add("bastidor (VIN) sin 17 caracteres", ref, bastidor)
            v.bastidor = bastidor[:17]
        anio = entero(datos.get("anio"))
        if anio and not v.anio:
            if 1900 < anio <= date.today().year + 1:
                v.anio = anio
            else:
                self.informe.add("año de vehículo no válido", ref, str(anio))
        for campo in ("fecha_matriculacion", "proxima_itv"):
            f = fecha(datos.get(campo))
            if f and not getattr(v, campo):
                setattr(v, campo, f)
        km = entero(datos.get("km_actuales"))
        if km is not None and km >= 0 and (v.km_actuales is None or km > v.km_actuales):
            v.km_actuales = km


def _separar_numero(serie: str | None, valor) -> tuple[str | None, int | None]:
    """'1234' -> (serie, 1234); 'A-2023/0012' -> ('A2023', 12)."""
    s = texto(valor)
    if s is None:
        return serie, None
    n = entero(s)
    if n is not None and re.fullmatch(r"[\d.,]+", s):
        return serie, n
    m = RE_NUMERO_CON_SERIE.match(s)
    if not m:
        return serie, None
    prefijo = re.sub(r"[^A-Za-z0-9]", "", m.group(1)).upper()
    return (serie or "") + prefijo or serie, int(m.group(2))


def cargar(
    db: Session,
    datos: dict[str, list[dict]],
    informe: Informe,
    serie_por_defecto: str = SERIE_HISTORICA,
    nota: str = "Importado de otra base de datos",
) -> None:
    clientes = _Clientes(db, informe, nota)
    vehiculos = _Vehiculos(db, informe, nota)

    # 1) Clientes
    filas = datos.get("clientes") or []
    for i, fila in enumerate(filas, start=1):
        if not texto(fila.get("nombre")):
            informe.add("cliente sin nombre", texto(fila.get("nif")) or f"fila {i}", "se omite")
            continue
        clientes.obtener(fila, f"cliente {texto(fila.get('nombre'))}")
    if filas:
        informe.contadores["clientes leídos"] += len(filas)

    # 2) Vehículos
    filas = datos.get("vehiculos") or []
    for i, fila in enumerate(filas, start=1):
        matricula = texto(fila.get("matricula"))
        if not matricula:
            informe.add("vehículo sin matrícula", f"fila {i}", "se omite")
            continue
        cliente = None
        if texto(fila.get("cliente_nombre")) or texto(fila.get("cliente_nif")):
            cliente = clientes.obtener(
                {"nombre": fila.get("cliente_nombre"), "nif": fila.get("cliente_nif")}, f"vehículo {matricula}"
            )
            if cliente is None:
                informe.add("vehículo con titular no localizado", matricula, str(fila.get("cliente_nombre")))
        vehiculos.obtener(matricula, cliente, None, f"vehículo {matricula}", fila)
    if filas:
        informe.contadores["vehículos leídos"] += len(filas)

    # 3) Facturas y líneas
    facturas = datos.get("facturas") or []
    if not facturas:
        db.flush()
        return

    lineas_por_factura: dict[tuple[str | None, str], list[dict]] = defaultdict(list)
    for li in datos.get("lineas") or []:
        serie_li, num_li = _separar_numero(texto(li.get("factura_serie")), li.get("factura_numero"))
        if num_li is None:
            informe.add("línea sin número de factura", texto(li.get("descripcion")) or "?", "se omite")
            continue
        lineas_por_factura[(serie_li or None, str(num_li))].append(li)

    normalizadas = []
    for fila in facturas:
        serie, numero = _separar_numero(texto(fila.get("serie")), fila.get("numero"))
        normalizadas.append((serie, numero, fila))
    series = {(s or serie_por_defecto)[:10] for s, _, _ in normalizadas}

    # Repetible: fuera la carga anterior de esas series
    db.execute(delete(Factura).where(Factura.origen == "legacy", Factura.serie.in_(series)))
    db.flush()
    ocupadas = {
        (s, n)
        for s, n in db.execute(select(Factura.serie, Factura.numero).where(Factura.serie.in_(series)))
    }

    vistas: set[tuple[str, int]] = set()
    for serie_origen, numero, fila in normalizadas:
        serie = (serie_origen or serie_por_defecto)[:10]
        ref = f"{serie}/{numero}" if numero is not None else (texto(fila.get("numero")) or "?")
        if numero is None:
            informe.add("número de factura no válido", ref, "se omite")
            continue
        if (serie, numero) in vistas:
            informe.add("número de factura duplicado", ref, "se omite la repetida")
            continue
        vistas.add((serie, numero))
        if (serie, numero) in ocupadas:
            informe.add("factura ya existente en la aplicación", ref, "no se sobrescribe; se omite")
            continue
        f_fecha = fecha(fila.get("fecha"))
        if f_fecha is None:
            informe.add("factura sin fecha válida", ref, f"fecha = {fila.get('fecha')!r}; se omite")
            continue

        nombre = texto(fila.get("cliente_nombre"))
        nif_n = nifs.normalizar(texto(fila.get("cliente_nif")))
        cliente = clientes.obtener(
            {"nombre": nombre, "nif": nif_n, "direccion": fila.get("direccion_cliente")}, f"factura {ref}"
        )
        if cliente is None:
            informe.add("factura sin cliente", ref, "se carga sin vincular")

        matricula = texto(fila.get("matricula"))
        vehiculo = vehiculos.obtener(matricula, cliente, f_fecha, ref) if matricula else None
        if matricula:
            matricula = normalizar_matricula(matricula)[:15]

        crudas = lineas_por_factura.get((serie_origen, str(numero))) or lineas_por_factura.get(
            (None, str(numero)), []
        )
        lineas: list[LineaFactura] = []
        suma = Decimal("0.00")
        tipos_linea: set[Decimal] = set()
        for i, li in enumerate(crudas, start=1):
            cantidad = decimal(li.get("cantidad"))
            if cantidad is None:
                cantidad = Decimal(1)
            precio = decimal(li.get("precio")) or Decimal(0)
            descuento = decimal(li.get("descuento")) or Decimal(0)
            codigo = texto(li.get("codigo"))
            descripcion = texto(li.get("descripcion")) or "(sin descripción)"
            importe = redondear(cantidad * precio * (Decimal(100) - descuento) / Decimal(100))
            suma += importe
            linea = LineaFactura(
                orden=i,
                codigo=_corta(codigo, 50),
                descripcion=descripcion[:500],
                cantidad=cantidad,
                precio_unitario=precio,
                descuento=descuento,
                importe=importe,
                tipo_linea=clasificar_linea(codigo, descripcion).value,
            )
            tipo_li = decimal(li.get("tipo_iva"))
            if tipo_li is not None:
                linea.tipo_iva = tipo_li
                tipos_linea.add(tipo_li)
            lineas.append(linea)
        if not lineas:
            informe.add("factura sin líneas", ref, "se carga solo la cabecera")

        base = decimal(fila.get("base"))
        total = decimal(fila.get("total"))
        iva_bruto = decimal(fila.get("iva"))
        if base is None:
            base = suma
            informe.add("factura sin base", ref, f"se usa la suma de líneas {suma}")
        cuota, interpretacion = interpretar_iva(base, iva_bruto, total)
        if interpretacion is not None:
            informe.contadores[f"IVA interpretado como {interpretacion}"] += 1
        if not tipos_linea:
            tipo_efectivo = tipo_iva_efectivo(base, cuota)
            if tipo_efectivo is None:
                if base:
                    informe.add("tipo de IVA no estándar", ref, f"base {base}, IVA {cuota}")
            else:
                for li in lineas:
                    li.tipo_iva = tipo_efectivo
        if total is None:
            total = base + cuota
            informe.add("factura sin total", ref, f"se calcula {total}")
        if lineas and abs(suma - base) > TOLERANCIA:
            informe.add("líneas no cuadran con la base", ref, f"líneas {suma} / base {base}")
        if abs(base + cuota - total) > TOLERANCIA:
            informe.add("base + IVA no cuadra con total", ref, f"{base} + {cuota} ≠ {total}")

        db.add(
            Factura(
                serie=serie,
                numero=numero,
                fecha=f_fecha,
                cliente=cliente,
                vehiculo=vehiculo,
                nombre_cliente=(nombre or (cliente.nombre if cliente else None) or "(sin nombre)")[:200],
                nif_cliente=_corta(nif_n, 20),
                direccion_cliente=_corta(texto(fila.get("direccion_cliente")), 250),
                matricula=matricula,
                base_imponible=redondear(base),
                cuota_iva=redondear(cuota),
                total=redondear(total),
                origen="legacy",
                tipo="ordinaria",
                estado="emitida",
                lineas=lineas,
            )
        )
        c = informe.cuadre[f_fecha.year]
        c["n"] += 1
        c["base"] += redondear(base)
        c["iva"] += redondear(cuota)
        c["total"] += redondear(total)
        informe.contadores["facturas cargadas"] += 1
        informe.contadores["líneas cargadas"] += len(lineas)
    informe.contadores["facturas leídas"] += len(facturas)
    db.flush()


def tipo_iva_efectivo(base: Decimal, cuota: Decimal) -> Decimal | None:
    if not base:
        return None
    for tipo in TIPOS_IVA:
        if abs(redondear(base * tipo / 100) - cuota) <= TOLERANCIA:
            return tipo
    return None


def interpretar_iva(base: Decimal, iva: Decimal | None, total: Decimal | None) -> tuple[Decimal, str | None]:
    """El IVA de origen puede ser la cuota o el porcentaje: se elige lo que cuadra con el total."""
    if iva is None:
        if total is not None:
            return total - base, "diferencia total - base"
        return Decimal(0), None
    if total is not None and abs(base + iva - total) <= TOLERANCIA:
        return iva, "cuota"
    if iva in TIPOS_IVA[1:]:
        cuota = redondear(base * iva / 100)
        if total is None or abs(base + cuota - total) <= TOLERANCIA:
            return cuota, f"{iva.normalize()} %"
    return iva, "cuota"
