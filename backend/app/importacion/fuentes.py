"""Lectura de la base de datos de origen. Solo se hacen consultas de lectura.

Tipos admitidos:
- ``url``: cualquier base que entienda SQLAlchemy y tenga el driver instalado
  (PostgreSQL ``postgresql+psycopg://``, MySQL/MariaDB ``mysql+pymysql://``,
  SQL Server ``mssql+pyodbc://``).
- ``sqlite``: fichero .sqlite/.db subido (se abre en solo lectura).
- ``access``: fichero .mdb/.accdb (driver de Access en Windows o ``mdbtools`` en Linux).
- ``csv``: carpeta con un CSV por tabla (o un .zip con ellos).
"""

import csv
import io
import os
import shutil
import subprocess
import tempfile
import zipfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, Table, create_engine, func, inspect, select
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError, NoSuchModuleError

DIALECTOS_URL = ("postgresql", "mysql", "mariadb", "mssql", "oracle")
EXTENSIONES = {".mdb": "access", ".accdb": "access", ".sqlite": "sqlite", ".sqlite3": "sqlite",
               ".db": "sqlite", ".zip": "csv", ".csv": "csv"}


class ErrorFuente(Exception):
    """Error comprensible para el usuario al abrir o leer la base de origen."""


def _valor_json(v: Any) -> Any:
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return None
    return v


class Fuente:
    tipo: str = ""
    descripcion: str = ""

    def tablas(self) -> list[dict]:
        """[{nombre, columnas: [..], filas: int}]"""
        raise NotImplementedError

    def leer(self, tabla: str, limite: int | None = None) -> list[dict]:
        raise NotImplementedError

    def comprobar_tabla(self, tabla: str) -> None:
        if tabla not in {t["nombre"] for t in self.tablas()}:
            raise ErrorFuente(f"La tabla '{tabla}' no existe en la base de origen")

    def cerrar(self) -> None:
        pass

    def muestra(self, tabla: str, limite: int = 20) -> list[dict]:
        return [{k: _valor_json(v) for k, v in fila.items()} for fila in self.leer(tabla, limite)]


class FuenteSQL(Fuente):
    def __init__(self, engine: Engine, tipo: str, descripcion: str):
        self.engine, self.tipo, self.descripcion = engine, tipo, descripcion
        self._tablas: list[dict] | None = None
        self._meta = MetaData()
        try:
            with engine.connect():
                pass
        except Exception as e:  # noqa: BLE001 - mensaje para el usuario
            raise ErrorFuente(f"No se puede conectar con la base de origen: {e.__class__.__name__}: {e}") from e

    @classmethod
    def desde_url(cls, url: str) -> "FuenteSQL":
        try:
            u = make_url(url)
        except ArgumentError as e:
            raise ErrorFuente("La dirección de la base de datos no es válida") from e
        if u.get_backend_name() not in DIALECTOS_URL:
            raise ErrorFuente(
                "Tipo de base no admitido por dirección. Usa postgresql, mysql, mariadb, mssql u oracle; "
                "para SQLite o Access sube el fichero."
            )
        try:
            engine = create_engine(u, pool_pre_ping=True)
        except NoSuchModuleError as e:
            raise ErrorFuente(f"Falta el driver para '{u.drivername}' en el servidor") from e
        except ModuleNotFoundError as e:
            raise ErrorFuente(f"Falta el módulo Python '{e.name}' para conectar con esa base") from e
        return cls(engine, u.get_backend_name(), u.render_as_string(hide_password=True))

    @classmethod
    def desde_sqlite(cls, ruta: Path) -> "FuenteSQL":
        engine = create_engine(f"sqlite:///file:{ruta}?mode=ro&uri=true")
        return cls(engine, "sqlite", ruta.name)

    def tablas(self) -> list[dict]:
        if self._tablas is None:
            insp = inspect(self.engine)
            resultado = []
            with self.engine.connect() as conn:
                for nombre in sorted(insp.get_table_names()):
                    t = self._tabla(nombre)
                    filas = conn.execute(select(func.count()).select_from(t)).scalar_one()
                    resultado.append({"nombre": nombre, "columnas": [c.name for c in t.columns], "filas": filas})
            self._tablas = resultado
        return self._tablas

    def _tabla(self, nombre: str) -> Table:
        if nombre in self._meta.tables:
            return self._meta.tables[nombre]
        return Table(nombre, self._meta, autoload_with=self.engine)

    def leer(self, tabla: str, limite: int | None = None) -> list[dict]:
        self.comprobar_tabla(tabla)
        t = self._tabla(tabla)
        consulta = select(t)
        if limite:
            consulta = consulta.limit(limite)
        with self.engine.connect() as conn:
            return [dict(fila._mapping) for fila in conn.execute(consulta)]

    def cerrar(self) -> None:
        self.engine.dispose()


def _decodificar(datos: bytes) -> str:
    for cod in ("utf-8-sig", "cp1252"):
        try:
            return datos.decode(cod)
        except UnicodeDecodeError:
            continue
    return datos.decode("latin-1")


def _leer_csv_texto(contenido: str) -> list[dict]:
    try:
        dialecto = csv.Sniffer().sniff(contenido[:4096], delimiters=",;\t|")
    except csv.Error:
        dialecto = csv.excel
    return list(csv.DictReader(io.StringIO(contenido), dialect=dialecto))


class FuenteCSV(Fuente):
    tipo = "csv"

    def __init__(self, carpeta: Path):
        self.carpeta = carpeta
        self.descripcion = carpeta.name
        self._datos: dict[str, list[dict]] = {}
        for ruta in sorted(carpeta.rglob("*")):
            if ruta.suffix.lower() in (".csv", ".txt") and ruta.is_file():
                self._datos[ruta.stem] = _leer_csv_texto(_decodificar(ruta.read_bytes()))
        if not self._datos:
            raise ErrorFuente("No hay ficheros CSV en el origen")

    def tablas(self) -> list[dict]:
        return [
            {"nombre": n, "columnas": list(filas[0].keys()) if filas else [], "filas": len(filas)}
            for n, filas in self._datos.items()
        ]

    def leer(self, tabla: str, limite: int | None = None) -> list[dict]:
        self.comprobar_tabla(tabla)
        filas = self._datos[tabla]
        return filas[:limite] if limite else filas


class FuenteAccess(Fuente):
    tipo = "access"

    def __init__(self, ruta: Path):
        self.ruta = ruta
        self.descripcion = ruta.name
        self._cache: dict[str, list[dict]] = {}
        self._tablas: list[dict] | None = None
        lector = os.environ.get("TALLER_LECTOR_ACCESS")
        self._lector = Path(lector) if lector else None
        self._mdbtools = shutil.which("mdb-export") is not None
        if self._lector is None and not self._mdbtools:
            try:
                import pyodbc  # noqa: F401
            except ImportError as e:
                raise ErrorFuente(
                    "Para leer Access hace falta mdbtools (Linux) o el driver de Access con pyodbc (Windows)"
                ) from e

    def _leer_nativo(self, *args: str, diccionario: bool = False) -> list:
        assert self._lector is not None
        comando = [
            str(self._lector / "java" / "bin" / "java.exe"),
            "-Xmx192m",
            "-cp",
            str(self._lector) + os.pathsep + str(self._lector / "jackcess.jar"),
            "LectorAccess",
            str(self.ruta),
            *args,
        ]
        with tempfile.TemporaryFile(mode="w+b") as destino:
            try:
                subprocess.run(
                    comando, stdout=destino, stderr=subprocess.PIPE, check=True,
                    timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, subprocess.SubprocessError) as e:
                raise ErrorFuente(
                    "No se pudo leer el fichero Access. Comprueba que sea un MDB/ACCDB local válido, "
                    "sin cifrado, y que las tablas que quieres importar estén dentro del archivo."
                ) from e
            destino.seek(0)
            with io.TextIOWrapper(destino, encoding="utf-8", newline="") as texto:
                return list(csv.DictReader(texto) if diccionario else csv.reader(texto))

    def _conectar(self):
        import pyodbc

        return pyodbc.connect(rf"DRIVER={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={self.ruta};")

    def _nombres(self) -> list[str]:
        if self._mdbtools:
            salida = subprocess.run(
                ["mdb-tables", "-1", str(self.ruta)], capture_output=True, check=False
            )
            if salida.returncode != 0:
                raise ErrorFuente("El fichero no parece una base de datos Access válida")
            return [n for n in salida.stdout.decode("utf-8", errors="replace").splitlines() if n.strip()]
        conn = self._conectar()
        try:
            return [t.table_name for t in conn.cursor().tables(tableType="TABLE")]
        finally:
            conn.close()

    def _todas(self, tabla: str) -> list[dict]:
        if tabla not in self._cache:
            if self._mdbtools:
                salida = subprocess.run(
                    ["mdb-export", "-D", "%Y-%m-%d", str(self.ruta), tabla], capture_output=True, check=False
                )
                if salida.returncode != 0:
                    raise ErrorFuente(f"No se pudo leer la tabla '{tabla}' del fichero Access")
                self._cache[tabla] = list(csv.DictReader(io.StringIO(_decodificar(salida.stdout))))
            else:
                conn = self._conectar()
                try:
                    cur = conn.cursor()
                    cur.execute(f"SELECT * FROM [{tabla.replace(']', '')}]")
                    columnas = [c[0] for c in cur.description]
                    self._cache[tabla] = [dict(zip(columnas, fila)) for fila in cur.fetchall()]
                finally:
                    conn.close()
        return self._cache[tabla]

    def tablas(self) -> list[dict]:
        if self._tablas is None:
            if self._lector is not None:
                self._tablas = [
                    {"nombre": nombre, "columnas": columnas, "filas": int(filas)}
                    for nombre, filas, *columnas in self._leer_nativo("tablas")
                ]
                if not self._tablas:
                    raise ErrorFuente("El fichero Access no contiene tablas locales que se puedan importar")
                return self._tablas
            resultado = []
            for nombre in sorted(self._nombres()):
                filas = self._todas(nombre)
                resultado.append({"nombre": nombre, "columnas": list(filas[0].keys()) if filas else [],
                                  "filas": len(filas)})
            self._tablas = resultado
        return self._tablas

    def leer(self, tabla: str, limite: int | None = None) -> list[dict]:
        self.comprobar_tabla(tabla)
        if self._lector is not None:
            return self._leer_nativo("leer", tabla, str(limite or 0), diccionario=True)
        filas = self._todas(tabla)
        return filas[:limite] if limite else filas


def tipo_por_extension(nombre: str) -> str | None:
    return EXTENSIONES.get(Path(nombre).suffix.lower())


def abrir_fichero(ruta: Path) -> Fuente:
    """Abre un fichero subido según su extensión. Un .zip se descomprime junto a él."""
    tipo = tipo_por_extension(ruta.name)
    if tipo == "sqlite":
        return FuenteSQL.desde_sqlite(ruta)
    if tipo == "access":
        return FuenteAccess(ruta)
    if tipo == "csv":
        if ruta.suffix.lower() == ".zip":
            destino = ruta.with_suffix("")
            destino.mkdir(exist_ok=True)
            try:
                with zipfile.ZipFile(ruta) as z:
                    for miembro in z.infolist():
                        nombre = Path(miembro.filename).name
                        if miembro.is_dir() or not nombre.lower().endswith((".csv", ".txt")):
                            continue
                        (destino / nombre).write_bytes(z.read(miembro))
            except zipfile.BadZipFile as e:
                raise ErrorFuente("El fichero .zip está dañado") from e
            return FuenteCSV(destino)
        return FuenteCSV(ruta.parent)
    raise ErrorFuente("Formato no admitido: sube un .mdb, .accdb, .sqlite, .db, .csv o .zip de CSV")


def abrir(origen: str | Path) -> Fuente:
    """Para la línea de órdenes: una URL de base de datos, un fichero o una carpeta de CSV."""
    if isinstance(origen, str) and "://" in origen:
        return FuenteSQL.desde_url(origen)
    ruta = Path(origen)
    if ruta.is_dir():
        return FuenteCSV(ruta)
    if not ruta.exists():
        raise ErrorFuente(f"No existe {ruta}")
    return abrir_fichero(ruta)
