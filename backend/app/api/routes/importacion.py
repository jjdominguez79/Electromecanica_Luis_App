"""Importación de datos desde otra base de datos (solo gerente).

Flujo: abrir origen (fichero o dirección) → ver tablas y muestra → ajustar el
mapeo sugerido → simular (no graba) → importar.
"""

import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import solo_admin
from app.core.config import settings
from app.db.session import get_db
from app.importacion import mapeo as mapeos
from app.importacion import registro
from app.importacion.fuentes import ErrorFuente, FuenteSQL, abrir_fichero, tipo_por_extension
from app.importacion.motor import SERIE_HISTORICA, Informe, cargar
from app.models import Usuario
from app.services import auditoria

router = APIRouter(prefix="/importacion", tags=["importación"])

TAMANO_MAXIMO = 500 * 1024 * 1024  # 500 MB


class OrigenUrl(BaseModel):
    url: str = Field(min_length=5, max_length=500, examples=["postgresql+psycopg://usuario:clave@servidor:5432/base"])


class OrigenRead(BaseModel):
    id: str
    tipo: str
    descripcion: str
    tablas: list[dict[str, Any]]
    mapeo_sugerido: dict[str, Any]


class Muestra(BaseModel):
    tabla: str
    columnas: list[str]
    filas: list[dict[str, Any]]


class PeticionImportar(BaseModel):
    mapeo: dict[str, Any]
    serie: str = Field(default=SERIE_HISTORICA, min_length=1, max_length=10)
    simular: bool = True


class ResultadoImportacion(BaseModel):
    simulacion: bool
    contadores: dict[str, int]
    cuadre: list[dict[str, Any]]
    total_incidencias: int
    incidencias: list[dict[str, str]]


def _error(e: ErrorFuente) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))


def _origen(origen_id: str, usuario: Usuario) -> registro.Origen:
    o = registro.obtener(origen_id, usuario.id)
    if o is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Origen no encontrado o caducado: vuelve a abrirlo")
    return o


def _respuesta(o: registro.Origen) -> OrigenRead:
    try:
        tablas = o.fuente.tablas()
    except ErrorFuente as e:
        registro.cerrar(o.id)
        raise _error(e) from e
    except Exception as e:  # noqa: BLE001
        registro.cerrar(o.id)
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"No se pudo leer el origen: {e}") from e
    return OrigenRead(
        id=o.id, tipo=o.fuente.tipo, descripcion=o.fuente.descripcion, tablas=tablas,
        mapeo_sugerido=mapeos.sugerir(tablas),
    )


@router.get("/entidades")
def entidades(_: Usuario = Depends(solo_admin)) -> list[dict[str, Any]]:
    """Campos de destino de cada entidad, para construir la pantalla de mapeo."""
    return mapeos.describir()


@router.post("/origenes/fichero", response_model=OrigenRead, status_code=status.HTTP_201_CREATED)
def abrir_desde_fichero(archivo: UploadFile = File(...), usuario: Usuario = Depends(solo_admin)):
    """Sube un .mdb/.accdb (Access), .sqlite/.db, .csv o .zip con CSV."""
    nombre = Path(archivo.filename or "origen").name
    if tipo_por_extension(nombre) is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Formato no admitido: sube un .mdb, .accdb, .sqlite, .db, .csv o .zip de CSV",
        )
    carpeta = registro.carpeta_temporal()
    destino = carpeta / nombre
    try:
        with destino.open("wb") as f:
            copiado = 0
            while bloque := archivo.file.read(1024 * 1024):
                copiado += len(bloque)
                if copiado > TAMANO_MAXIMO:
                    raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "El fichero supera los 500 MB")
                f.write(bloque)
        fuente = abrir_fichero(destino)
    except ErrorFuente as e:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise _error(e) from e
    except Exception:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise
    return _respuesta(registro.registrar(fuente, usuario.id, carpeta))


@router.post("/origenes/url", response_model=OrigenRead, status_code=status.HTTP_201_CREATED)
def abrir_desde_url(datos: OrigenUrl, usuario: Usuario = Depends(solo_admin)):
    """Conecta con otra base de datos (PostgreSQL, MySQL/MariaDB, SQL Server...). Solo lectura."""
    if settings.modo_local_sin_red:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "En esta instalación solo se importan ficheros locales")
    try:
        fuente = FuenteSQL.desde_url(datos.url.strip())
    except ErrorFuente as e:
        raise _error(e) from e
    return _respuesta(registro.registrar(fuente, usuario.id, None))


@router.get("/origenes/{origen_id}", response_model=OrigenRead)
def ver_origen(origen_id: str, usuario: Usuario = Depends(solo_admin)):
    return _respuesta(_origen(origen_id, usuario))


@router.get("/origenes/{origen_id}/tablas/{tabla}", response_model=Muestra)
def muestra_tabla(
    origen_id: str, tabla: str, limite: int = Query(20, ge=1, le=200), usuario: Usuario = Depends(solo_admin)
):
    o = _origen(origen_id, usuario)
    try:
        filas = o.fuente.muestra(tabla, limite)
        columnas = next(t["columnas"] for t in o.fuente.tablas() if t["nombre"] == tabla)
    except ErrorFuente as e:
        raise _error(e) from e
    return Muestra(tabla=tabla, columnas=columnas, filas=filas)


@router.post("/origenes/{origen_id}/importar", response_model=ResultadoImportacion)
def importar(
    origen_id: str,
    peticion: PeticionImportar,
    usuario: Usuario = Depends(solo_admin),
    db: Session = Depends(get_db),
):
    """Con ``simular = true`` (por defecto) valida y devuelve el informe sin grabar nada."""
    o = _origen(origen_id, usuario)
    try:
        datos = mapeos.aplicar(peticion.mapeo, o.fuente)
    except ErrorFuente as e:
        raise _error(e) from e
    informe = Informe()
    try:
        cargar(db, datos, informe, serie_por_defecto=peticion.serie.strip().upper())
    except Exception:
        db.rollback()
        raise
    if peticion.simular:
        db.rollback()
    else:
        auditoria.registrar(
            db, usuario, "importacion", 0, "importar",
            {"origen": o.fuente.descripcion, "tipo": o.fuente.tipo, "contadores": dict(informe.contadores)},
        )
        db.commit()
    return ResultadoImportacion(simulacion=peticion.simular, **informe.como_dict())


@router.delete("/origenes/{origen_id}", status_code=status.HTTP_204_NO_CONTENT)
def cerrar_origen(origen_id: str, usuario: Usuario = Depends(solo_admin)):
    _origen(origen_id, usuario)
    registro.cerrar(origen_id)
