"""Migración del histórico de la aplicación Access a PostgreSQL.

Uso (desde backend/):

    # Directamente del .mdb (Windows con el driver de Access, o Linux con mdbtools)
    python -m app.migracion.access --mdb "C:\\ruta\\datos.mdb" --informe informe_migracion

    # O desde CSV exportados (Clientes.csv, Facting.csv, Contenid.csv)
    python -m app.migracion.access --csv carpeta_csv --informe informe_migracion

    # Añade --simular para revisar el informe sin grabar nada.

Criterios:
- Las facturas se cargan en la serie HIST con su número y fecha originales,
  marcadas con origen 'legacy'. No se renumeran ni se envían a la AEAT.
- Es repetible: antes de cargar se borran las facturas 'legacy' anteriores;
  clientes y vehículos se reutilizan si ya existen (por NIF, nombre o matrícula).
- El informe lista las incidencias para revisarlas antes de la carga definitiva.
"""

import argparse
import csv
import io
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Cliente, Factura, LineaFactura, Vehiculo, VehiculoTitular
from app.models.enums import TipoLinea
from app.schemas.vehiculo import normalizar_matricula
from app.services import nif as nifs
from app.services.importes import redondear

SERIE_HISTORICA = "HIST"
TOLERANCIA = Decimal("0.02")
TABLAS = ("Clientes", "Facting", "Contenid")
RE_MATRICULA = re.compile(r"^(\d{4}[BCDFGHJKLMNPRSTVWXYZ]{3}|[A-Z]{1,2}\d{4}[A-Z]{0,2}|[A-Z]\d{4}[A-Z]{3})$")
RE_MANO_OBRA = re.compile(r"\b(MANO\s+DE\s+OBRA|M\.?\s?O\.?|MO|HORAS?|DIAGNOSIS)\b", re.IGNORECASE)


# --- Lectura ---


def leer_csv(carpeta: Path) -> dict[str, list[dict]]:
    datos = {}
    for tabla in TABLAS:
        ruta = carpeta / f"{tabla}.csv"
        texto = ruta.read_bytes()
        for cod in ("utf-8-sig", "cp1252"):
            try:
                contenido = texto.decode(cod)
                break
            except UnicodeDecodeError:
                continue
        datos[tabla] = list(csv.DictReader(io.StringIO(contenido)))
    return datos


def leer_mdb(ruta: Path) -> dict[str, list[dict]]:
    if shutil.which("mdb-export"):
        datos = {}
        for tabla in TABLAS:
            salida = subprocess.run(
                ["mdb-export", "-D", "%Y-%m-%d", str(ruta), tabla], capture_output=True, check=True
            ).stdout.decode("utf-8", errors="replace")
            datos[tabla] = list(csv.DictReader(io.StringIO(salida)))
        return datos
    import pyodbc  # solo en Windows con el driver de Access

    conn = pyodbc.connect(rf"DRIVER={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={ruta};")
    datos = {}
    for tabla in TABLAS:
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM {tabla}")
        columnas = [c[0] for c in cur.description]
        datos[tabla] = [dict(zip(columnas, fila)) for fila in cur.fetchall()]
    conn.close()
    return datos


# --- Conversión de valores ---


def _texto(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _decimal(v) -> Decimal | None:
    if v is None or (isinstance(v, str) and not v.strip()):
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


def _fecha(v) -> date | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip().split(" ")[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%y", "%d/%m/%y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _clave_nombre(nombre: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", nombre.upper())


def clasificar_linea(codigo: str | None, texto: str | None) -> TipoLinea:
    if RE_MANO_OBRA.search(f"{codigo or ''} {texto or ''}"):
        return TipoLinea.MANO_OBRA
    if codigo:
        return TipoLinea.RECAMBIO
    return TipoLinea.OTROS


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

    def escribir(self, destino: Path) -> tuple[Path, Path]:
        destino.parent.mkdir(parents=True, exist_ok=True)
        md = destino.with_suffix(".md")
        csv_path = destino.with_suffix(".csv")
        lineas = ["# Informe de migración desde Access", "", f"Generado: {datetime.now():%d/%m/%Y %H:%M}", ""]
        lineas += ["## Resumen", "", "| Concepto | Cantidad |", "| --- | ---: |"]
        lineas += [f"| {k} | {v} |" for k, v in sorted(self.contadores.items())]
        lineas += ["", "## Cuadre por ejercicio", ""]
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


# --- Migración ---


def migrar(db: Session, datos: dict[str, list[dict]], informe: Informe) -> None:
    # Clientes ya existentes en la base nueva (para que la carga sea repetible)
    por_nif: dict[str, Cliente] = {}
    por_nombre: dict[str, Cliente] = {}
    for c in db.scalars(select(Cliente)):
        if c.nif:
            por_nif.setdefault(c.nif, c)
        por_nombre.setdefault(_clave_nombre(c.nombre), c)

    nif_revisados: set[str] = set()

    def cliente_para(nombre: str | None, nif: str | None, direccion: str | None, ref: str) -> Cliente | None:
        nif_n = nifs.normalizar(nif)
        if nif_n and nif_n not in nif_revisados:
            nif_revisados.add(nif_n)
            if not nifs.es_valido(nif_n):
                informe.add("NIF no válido", ref, f"{nombre}: {nif_n}")
        if nif_n and nif_n in por_nif:
            return por_nif[nif_n]
        if nombre and _clave_nombre(nombre) in por_nombre:
            existente = por_nombre[_clave_nombre(nombre)]
            if nif_n and existente.nif and existente.nif != nif_n:
                informe.add("mismo nombre, distinto NIF", ref, f"{nombre}: {existente.nif} / {nif_n}")
            else:
                return existente
        if not nombre:
            return None
        c = Cliente(nombre=nombre[:200], nif=nif_n, direccion=direccion, notas="Migrado de la aplicación anterior")
        db.add(c)
        informe.contadores["clientes creados"] += 1
        if nif_n:
            por_nif[nif_n] = c
        por_nombre[_clave_nombre(nombre)] = c
        return c

    for fila in datos["Clientes"]:
        nombre = _texto(fila.get("NOMBRE"))
        if not nombre:
            informe.add("cliente sin nombre", fila.get("CIF") or "?", "se omite")
            continue
        cliente_para(nombre, _texto(fila.get("CIF")), _texto(fila.get("DIRECCION")), f"cliente {nombre}")
    informe.contadores["clientes leídos"] += len(datos["Clientes"])

    vehiculos = {v.matricula: v for v in db.scalars(select(Vehiculo))}

    # Repetible: fuera la carga anterior
    db.execute(delete(Factura).where(Factura.origen == "legacy"))
    db.flush()

    lineas_por_factura: dict[str, list[dict]] = defaultdict(list)
    for li in datos["Contenid"]:
        lineas_por_factura[str(_texto(li.get("REFERENCIA")) or "")].append(li)

    numeros_vistos: set[int] = set()
    for fila in datos["Facting"]:
        ref = _texto(fila.get("NUMERO")) or "?"
        try:
            numero = int(Decimal(ref))
        except (InvalidOperation, ValueError):
            informe.add("número de factura no numérico", ref, "se omite")
            continue
        if numero in numeros_vistos:
            informe.add("número de factura duplicado", numero, "se omite la repetida")
            continue
        numeros_vistos.add(numero)
        fecha = _fecha(fila.get("FECHA"))
        if fecha is None:
            informe.add("factura sin fecha válida", numero, f"FECHA = {fila.get('FECHA')!r}; se omite")
            continue

        nombre = _texto(fila.get("CLIENTE"))
        cliente = cliente_para(nombre, _texto(fila.get("CIF")), None, f"factura {numero}")
        if cliente is None:
            informe.add("factura sin cliente", numero, "se carga sin vincular")

        matricula = _texto(fila.get("MATRICULA"))
        vehiculo = None
        if matricula:
            matricula = normalizar_matricula(matricula)
            if not RE_MATRICULA.match(matricula):
                informe.add("matrícula con formato no reconocido", numero, matricula)
            vehiculo = vehiculos.get(matricula)
            if vehiculo is None and len(matricula) <= 15:
                vehiculo = Vehiculo(matricula=matricula, cliente=cliente, notas="Creado en la migración")
                db.add(vehiculo)
                vehiculos[matricula] = vehiculo
                informe.contadores["vehículos creados"] += 1
                if cliente is not None:
                    db.add(VehiculoTitular(vehiculo=vehiculo, cliente=cliente, desde=fecha))

        lineas = []
        suma = Decimal("0.00")
        for i, li in enumerate(lineas_por_factura.get(str(numero), []) or lineas_por_factura.get(ref, []), start=1):
            cantidad = _decimal(li.get("CANTIDAD")) or Decimal(0)
            precio = _decimal(li.get("PRECIO")) or Decimal(0)
            codigo = _texto(li.get("Codigo"))
            texto = _texto(li.get("Datos")) or "(sin descripción)"
            importe = redondear(cantidad * precio)
            suma += importe
            lineas.append(
                LineaFactura(
                    orden=i,
                    codigo=codigo[:50] if codigo else None,
                    descripcion=texto[:500],
                    cantidad=cantidad,
                    precio_unitario=precio,
                    importe=importe,
                    tipo_linea=clasificar_linea(codigo, texto).value,
                )
            )
        if not lineas:
            informe.add("factura sin líneas", numero, "se carga solo la cabecera")

        base = _decimal(fila.get("BASE1"))
        total = _decimal(fila.get("TOTAL"))
        iva_bruto = _decimal(fila.get("IVA1"))
        if base is None:
            base = suma
            informe.add("factura sin base", numero, f"se usa la suma de líneas {suma}")
        cuota, tipo = _interpretar_iva(base, iva_bruto, total)
        if tipo is not None:
            informe.contadores[f"IVA1 interpretado como {tipo}"] += 1
        tipo_efectivo = _tipo_iva_efectivo(base, cuota)
        if tipo_efectivo is None:
            if base:
                informe.add("tipo de IVA no estándar", numero, f"base {base}, IVA {cuota}")
        else:
            for li in lineas:
                li.tipo_iva = tipo_efectivo
        if total is None:
            total = base + cuota
            informe.add("factura sin total", numero, f"se calcula {total}")
        if lineas and abs(suma - base) > TOLERANCIA:
            informe.add("líneas no cuadran con la base", numero, f"líneas {suma} / base {base}")
        if abs(base + cuota - total) > TOLERANCIA:
            informe.add("base + IVA no cuadra con total", numero, f"{base} + {cuota} ≠ {total}")

        db.add(
            Factura(
                serie=SERIE_HISTORICA,
                numero=numero,
                fecha=fecha,
                cliente=cliente,
                vehiculo=vehiculo,
                nombre_cliente=(nombre or "(sin nombre)")[:200],
                nif_cliente=nifs.normalizar(_texto(fila.get("CIF"))),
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
        c = informe.cuadre[fecha.year]
        c["n"] += 1
        c["base"] += redondear(base)
        c["iva"] += redondear(cuota)
        c["total"] += redondear(total)
        informe.contadores["facturas cargadas"] += 1
        informe.contadores["líneas cargadas"] += len(lineas)
    informe.contadores["facturas leídas"] += len(datos["Facting"])
    db.flush()


TIPOS_IVA = (Decimal(0), Decimal(4), Decimal(7), Decimal(8), Decimal(10), Decimal(16), Decimal(18), Decimal(21))


def _tipo_iva_efectivo(base: Decimal, cuota: Decimal) -> Decimal | None:
    if not base:
        return None
    for tipo in TIPOS_IVA:
        if abs(redondear(base * tipo / 100) - cuota) <= TOLERANCIA:
            return tipo
    return None


def _interpretar_iva(base: Decimal, iva: Decimal | None, total: Decimal | None) -> tuple[Decimal, str | None]:
    """IVA1 puede ser la cuota o el porcentaje: se elige lo que cuadra con el total."""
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


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.migracion.access", description=__doc__.split("\n\n")[0])
    origen = parser.add_mutually_exclusive_group(required=True)
    origen.add_argument("--mdb", type=Path, help="Ruta del fichero .mdb/.accdb")
    origen.add_argument("--csv", type=Path, help="Carpeta con Clientes.csv, Facting.csv y Contenid.csv")
    parser.add_argument("--informe", type=Path, default=Path("informe_migracion"))
    parser.add_argument("--simular", action="store_true", help="No graba nada; solo genera el informe")
    args = parser.parse_args()

    from app.db.session import SessionLocal

    datos = leer_mdb(args.mdb) if args.mdb else leer_csv(args.csv)
    informe = Informe()
    with SessionLocal() as db:
        migrar(db, datos, informe)
        if args.simular:
            db.rollback()
        else:
            db.commit()
    md, csv_path = informe.escribir(args.informe)
    print(f"{'Simulación' if args.simular else 'Migración'} terminada.")
    for k, v in sorted(informe.contadores.items()):
        print(f"  {k}: {v}")
    print(f"Informe: {md} y {csv_path}")


if __name__ == "__main__":
    sys.exit(main())
