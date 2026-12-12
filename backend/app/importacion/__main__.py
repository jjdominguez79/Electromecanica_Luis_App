"""Importa datos desde otra base de datos.

    python -m app.importacion ORIGEN [--mapeo mapeo.json] [--serie HIST] [--simular] [--informe ruta]

ORIGEN puede ser:
  - una dirección de base de datos: postgresql+psycopg://usuario:clave@servidor/base,
    mysql+pymysql://..., mssql+pyodbc://...
  - un fichero .mdb/.accdb, .sqlite/.db o .zip de CSV
  - una carpeta con un CSV por tabla

Sin --mapeo se usa la sugerencia automática (y la plantilla de la aplicación
anterior si se reconoce). Con --ver-mapeo solo se muestra la sugerencia, para
guardarla en un fichero, ajustarla y pasarla con --mapeo.
"""

import argparse
import json
import sys
from pathlib import Path

from app.importacion import fuentes, mapeo
from app.importacion.motor import SERIE_HISTORICA, Informe, cargar


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.importacion", description=__doc__.split("\n\n")[0])
    parser.add_argument("origen")
    parser.add_argument("--mapeo", type=Path, help="Fichero JSON con el mapeo de tablas y columnas")
    parser.add_argument("--ver-mapeo", action="store_true", help="Muestra el mapeo sugerido y termina")
    parser.add_argument("--serie", default=SERIE_HISTORICA, help="Serie para facturas sin serie (por defecto HIST)")
    parser.add_argument("--simular", action="store_true", help="No graba nada; solo genera el informe")
    parser.add_argument("--informe", type=Path, default=Path("informe_importacion"))
    args = parser.parse_args()

    try:
        fuente = fuentes.abrir(args.origen)
        m = json.loads(args.mapeo.read_text(encoding="utf-8")) if args.mapeo else mapeo.sugerir(fuente.tablas())
        if args.ver_mapeo:
            print(json.dumps(m, ensure_ascii=False, indent=2))
            return 0
        datos = mapeo.aplicar(m, fuente)
    except fuentes.ErrorFuente as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    from app.db.session import SessionLocal

    informe = Informe()
    with SessionLocal() as db:
        cargar(db, datos, informe, serie_por_defecto=args.serie)
        if args.simular:
            db.rollback()
        else:
            db.commit()
    fuente.cerrar()
    md, csv_path = informe.escribir(args.informe)
    print(f"{'Simulación' if args.simular else 'Importación'} terminada.")
    for k, v in sorted(informe.contadores.items()):
        print(f"  {k}: {v}")
    print(f"Informe: {md} y {csv_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
