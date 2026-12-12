"""Orígenes abiertos desde la aplicación mientras el usuario prepara la importación.

Se guardan en memoria del proceso de la API (un solo proceso, como en el
docker-compose) y caducan a las dos horas. Los ficheros subidos se guardan en un
directorio temporal propio y se borran al cerrar o caducar el origen.
"""

import shutil
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from app.importacion.fuentes import Fuente

CADUCIDAD_SEGUNDOS = 2 * 3600


@dataclass
class Origen:
    id: str
    fuente: Fuente
    usuario_id: int
    carpeta: Path | None = None
    creado: float = field(default_factory=time.monotonic)


_origenes: dict[str, Origen] = {}
_lock = threading.Lock()


def carpeta_temporal() -> Path:
    return Path(tempfile.mkdtemp(prefix="taller-importacion-"))


def registrar(fuente: Fuente, usuario_id: int, carpeta: Path | None) -> Origen:
    purgar()
    origen = Origen(id=uuid.uuid4().hex, fuente=fuente, usuario_id=usuario_id, carpeta=carpeta)
    with _lock:
        _origenes[origen.id] = origen
    return origen


def obtener(origen_id: str, usuario_id: int) -> Origen | None:
    purgar()
    with _lock:
        o = _origenes.get(origen_id)
    if o is None or o.usuario_id != usuario_id:
        return None
    return o


def _liberar(o: Origen) -> None:
    try:
        o.fuente.cerrar()
    finally:
        if o.carpeta is not None:
            shutil.rmtree(o.carpeta, ignore_errors=True)


def cerrar(origen_id: str) -> None:
    with _lock:
        o = _origenes.pop(origen_id, None)
    if o is not None:
        _liberar(o)


def purgar() -> None:
    limite = time.monotonic() - CADUCIDAD_SEGUNDOS
    with _lock:
        caducados = [k for k, o in _origenes.items() if o.creado < limite]
        quitados = [_origenes.pop(k) for k in caducados]
    for o in quitados:
        _liberar(o)
