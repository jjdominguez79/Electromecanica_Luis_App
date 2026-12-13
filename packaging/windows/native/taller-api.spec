from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

backend = Path(SPECPATH).parents[2] / "backend"
entrada = Path(SPECPATH) / "entrada_api.py"
dependencias_dinamicas = [
    "psycopg_binary",
    "sqlalchemy.dialects.postgresql.psycopg",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.lifespan.on",
    "multipart.multipart",
    "python_multipart.multipart",
]

a = Analysis(
    [str(entrada)],
    pathex=[str(backend)],
    datas=[
        (str(backend / "alembic.ini"), "."),
        (str(backend / "alembic"), "alembic"),
        (str(backend / "app" / "verifactu" / "esquemas"), "app/verifactu/esquemas"),
    ],
    hiddenimports=dependencias_dinamicas + collect_submodules("pydantic"),
    excludes=["pytest", "tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="taller-api", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="taller-api")
