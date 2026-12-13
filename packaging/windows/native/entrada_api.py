"""Entradas del ejecutable Windows de la API."""

import sys
from pathlib import Path

from alembic import command
from alembic.config import Config


def main() -> None:
    if sys.argv[1:2] == ["cli"]:
        from app.cli import main as cli

        sys.argv.pop(1)
        cli()
        return
    if sys.argv[1:] != ["servir"]:
        raise SystemExit("Uso: taller-api servir | taller-api cli ...")

    import uvicorn

    from app.main import app

    command.upgrade(Config(str(Path(__file__).with_name("alembic.ini"))), "head")
    uvicorn.run(
        app, host="127.0.0.1", port=8766, loop="asyncio", http="h11",
        ws="none", lifespan="on", access_log=False,
    )


if __name__ == "__main__":
    main()
