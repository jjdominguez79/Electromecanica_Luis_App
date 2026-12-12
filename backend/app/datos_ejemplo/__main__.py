"""Carga una base de datos de ejemplo con datos verosímiles de un taller.

    python -m app.datos_ejemplo                      # base vacía: carga todo
    python -m app.datos_ejemplo --vaciar --si        # BORRA los datos actuales y carga el ejemplo
    python -m app.datos_ejemplo --sin-historico      # sin facturas antiguas (para probar el importador)
    python -m app.datos_ejemplo --exportar-antigua ejemplo_app_anterior.sqlite --solo-exportar

--exportar-antigua guarda el histórico con la estructura de la aplicación Access
(Clientes, Facting, Contenid) en un fichero .sqlite, o en CSV si la ruta es una
carpeta, para probar la importación desde la pantalla «Importar datos».

Usuarios creados (contraseña: taller2026): luis (gerente), marta (recepción),
antonio (jefe de taller), jose, david y raul (mecánicos). Cámbiala si la base
va a estar accesible desde fuera del taller.
"""

import argparse
import random
import sys
from datetime import date, datetime
from pathlib import Path

from app.datos_ejemplo import catalogo
from app.datos_ejemplo.generador import (
    MADRID,
    base_vacia,
    cargar_todo,
    exportar_csv,
    exportar_sqlite,
    generar_historico,
    generar_mundo,
    periodo_historico,
    vaciar,
)


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.datos_ejemplo", description=__doc__.split("\n\n")[0])
    parser.add_argument("--vaciar", action="store_true", help="Borra todos los datos de negocio antes de cargar")
    parser.add_argument("--si", action="store_true", help="No pide confirmación al vaciar")
    parser.add_argument("--sin-historico", action="store_true", help="No carga las facturas de la aplicación anterior")
    parser.add_argument("--anios", type=int, default=5, help="Años de histórico de facturas (por defecto 5)")
    parser.add_argument("--semilla", type=int, default=2026, help="Semilla aleatoria (mismos datos con la misma semilla)")
    parser.add_argument("--fecha", type=date.fromisoformat, help="Fecha de referencia AAAA-MM-DD (por defecto hoy)")
    parser.add_argument("--exportar-antigua", type=Path, help="Fichero .sqlite o carpeta CSV con el histórico")
    parser.add_argument("--solo-exportar", action="store_true", help="Solo exporta el histórico; no toca la base")
    args = parser.parse_args()
    hoy = args.fecha or datetime.now(MADRID).date()

    if args.solo_exportar:
        if not args.exportar_antigua:
            parser.error("--solo-exportar necesita --exportar-antigua")
        rnd = random.Random(args.semilla)
        mundo = generar_mundo(rnd, hoy)
        datos = generar_historico(mundo, random.Random(args.semilla + 1), *periodo_historico(hoy, args.anios))
        _exportar(datos, args.exportar_antigua)
        return 0

    from app.db.session import SessionLocal

    with SessionLocal() as db:
        if not base_vacia(db):
            if not args.vaciar:
                print("La base de datos ya tiene datos. Usa --vaciar para sustituirlos por los de ejemplo.",
                      file=sys.stderr)
                return 1
            if not args.si:
                respuesta = input("Se BORRARÁN clientes, vehículos, documentos, facturas y usuarios. ¿Seguir? [s/N] ")
                if respuesta.strip().lower() not in ("s", "si", "sí"):
                    print("Cancelado.")
                    return 1
            vaciar(db)
        resultado = cargar_todo(db, semilla=args.semilla, hoy=hoy, historico=not args.sin_historico,
                                anios_historico=args.anios)
        db.commit()

    mundo = resultado["mundo"]
    print("Base de datos de ejemplo cargada.")
    print(f"  Clientes: {sum(1 for c in mundo.clientes if c.activo)} actuales, "
          f"{sum(1 for c in mundo.clientes if not c.activo)} solo en el histórico")
    print(f"  Vehículos con ficha: {sum(1 for v in mundo.vehiculos if v.activo)}")
    if resultado["informe"] is not None:
        inf = resultado["informe"]
        print(f"  Facturas históricas (serie HIST): {inf.contadores['facturas cargadas']} "
              f"con {inf.contadores['líneas cargadas']} líneas; incidencias: {len(inf.incidencias)}")
    for k, v in sorted(resultado["taller"].items()):
        print(f"  {k}: {v}")
    print(f"  Usuarios: {', '.join(u for u, *_ in catalogo.PLANTILLA)} (contraseña: {catalogo.CLAVE_DEMO})")
    if args.exportar_antigua:
        _exportar(resultado["historico"], args.exportar_antigua)
    return 0


def _exportar(datos: dict, destino: Path) -> None:
    if destino.suffix.lower() in (".sqlite", ".db", ".sqlite3"):
        exportar_sqlite(datos, destino)
    else:
        exportar_csv(datos, destino)
    print(f"Histórico de la aplicación anterior exportado en {destino} "
          f"({len(datos['Facting'])} facturas, {len(datos['Contenid'])} líneas)")


if __name__ == "__main__":
    sys.exit(main())
