"""Migración del histórico de la aplicación Access a PostgreSQL.

Uso (desde backend/):

    # Directamente del .mdb (Windows con el driver de Access, o Linux con mdbtools)
    python -m app.migracion.access --mdb "C:\\ruta\\datos.mdb" --informe informe_migracion

    # O desde CSV exportados (Clientes.csv, Facting.csv, Contenid.csv)
    python -m app.migracion.access --csv carpeta_csv --informe informe_migracion

    # Añade --simular para revisar el informe sin grabar nada.

Es un atajo de ``python -m app.importacion`` con la plantilla de la aplicación
anterior (tablas Clientes, Facting y Contenid). Criterios:
- Las facturas se cargan en la serie HIST con su número y fecha originales,
  marcadas con origen 'legacy'. No se renumeran ni se envían a la AEAT.
- Es repetible: antes de cargar se borran las facturas 'legacy' anteriores;
  clientes y vehículos se reutilizan si ya existen (por NIF, nombre o matrícula).
- El informe lista las incidencias para revisarlas antes de la carga definitiva.
"""

import argparse
from pathlib import Path

from sqlalchemy.orm import Session

from app.importacion.fuentes import FuenteAccess, FuenteCSV
from app.importacion.mapeo import PLANTILLA_ACCESS
from app.importacion.motor import Informe, cargar, clasificar_linea

__all__ = ["Informe", "clasificar_linea", "leer_csv", "leer_mdb", "migrar"]

TABLAS = ("Clientes", "Facting", "Contenid")


def leer_csv(carpeta: Path) -> dict[str, list[dict]]:
    fuente = FuenteCSV(carpeta)
    return {t: fuente.leer(t) for t in TABLAS}


def leer_mdb(ruta: Path) -> dict[str, list[dict]]:
    fuente = FuenteAccess(ruta)
    return {t: fuente.leer(t) for t in TABLAS}


def a_canonico(datos: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """Traduce las tablas de Access al formato canónico del motor de importación."""
    resultado = {}
    for entidad, conf in PLANTILLA_ACCESS.items():
        if conf is None:
            continue
        resultado[entidad] = [
            {destino: fila.get(origen) for destino, origen in conf["campos"].items()}
            for fila in datos.get(conf["tabla"], [])
        ]
    return resultado


def migrar(db: Session, datos: dict[str, list[dict]], informe: Informe) -> None:
    cargar(db, a_canonico(datos), informe, nota="Migrado de la aplicación anterior")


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
    main()
