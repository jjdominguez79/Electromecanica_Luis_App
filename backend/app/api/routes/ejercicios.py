"""Apertura/cierre de ejercicios fiscales y administración de sus series."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import solo_admin
from app.db.session import get_db
from app.models import Ejercicio, Serie, Usuario
from app.models.enums import TipoDocumento
from app.schemas.sistema import EjercicioCreate, EjercicioRead, SerieCreate, SerieRead, SerieUpdate
from app.services.auditoria import registrar
from app.services.numeracion import SERIES_POR_DEFECTO

router = APIRouter(prefix="/ejercicios", tags=["ejercicios y series"])

DESCRIPCIONES = {
    TipoDocumento.RESGUARDO: "Resguardos de depósito",
    TipoDocumento.PRESUPUESTO: "Presupuestos",
    TipoDocumento.ORDEN: "Órdenes de reparación",
    TipoDocumento.FACTURA: "Facturas ordinarias",
    TipoDocumento.FACTURA_SIMPLIFICADA: "Facturas simplificadas",
    TipoDocumento.FACTURA_RECTIFICATIVA: "Facturas rectificativas",
}


def _read(db: Session, ejercicio: Ejercicio) -> EjercicioRead:
    series = db.scalars(
        select(Serie).where(Serie.ejercicio == ejercicio.anio).order_by(Serie.tipo_documento, Serie.codigo)
    ).all()
    return EjercicioRead.model_validate(ejercicio).model_copy(update={"series": series})


def _get(db: Session, anio: int, *, bloquear: bool = False) -> Ejercicio:
    stmt = select(Ejercicio).where(Ejercicio.anio == anio)
    if bloquear:
        stmt = stmt.with_for_update()
    ejercicio = db.scalar(stmt)
    if ejercicio is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ejercicio no encontrado")
    return ejercicio


def _crear_series_iniciales(db: Session, anio: int) -> None:
    for tipo, codigo in SERIES_POR_DEFECTO.items():
        db.execute(
            insert(Serie).values(
                tipo_documento=tipo.value,
                codigo=codigo,
                ejercicio=anio,
                ultimo_numero=0,
                descripcion=DESCRIPCIONES[tipo],
                activa=True,
            ).on_conflict_do_nothing(constraint="uq_series_tipo_codigo_ejercicio")
        )


@router.get("", response_model=list[EjercicioRead], dependencies=[Depends(solo_admin)])
def listar(db: Session = Depends(get_db)):
    return [_read(db, e) for e in db.scalars(select(Ejercicio).order_by(Ejercicio.anio.desc()))]


@router.post("", response_model=EjercicioRead, status_code=status.HTTP_201_CREATED)
def abrir_nuevo(datos: EjercicioCreate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    if db.get(Ejercicio, datos.anio) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"El ejercicio {datos.anio} ya existe")
    ejercicio = Ejercicio(anio=datos.anio, estado="abierto", abierto_por_id=yo.id)
    db.add(ejercicio)
    db.flush()
    _crear_series_iniciales(db, datos.anio)
    registrar(db, yo, "ejercicio", datos.anio, "apertura", None)
    db.commit()
    return _read(db, ejercicio)


@router.post("/{anio}/abrir", response_model=EjercicioRead)
def reabrir(anio: int, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    ejercicio = _get(db, anio, bloquear=True)
    if ejercicio.estado == "abierto":
        raise HTTPException(status.HTTP_409_CONFLICT, "El ejercicio ya está abierto")
    ejercicio.estado = "abierto"
    ejercicio.abierto_en = datetime.now(UTC)
    ejercicio.abierto_por_id = yo.id
    ejercicio.cerrado_en = None
    ejercicio.cerrado_por_id = None
    _crear_series_iniciales(db, anio)
    registrar(db, yo, "ejercicio", anio, "reapertura", None)
    db.commit()
    return _read(db, ejercicio)


@router.post("/{anio}/cerrar", response_model=EjercicioRead)
def cerrar(anio: int, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    ejercicio = _get(db, anio, bloquear=True)
    if ejercicio.estado == "cerrado":
        raise HTTPException(status.HTTP_409_CONFLICT, "El ejercicio ya está cerrado")
    ejercicio.estado = "cerrado"
    ejercicio.cerrado_en = datetime.now(UTC)
    ejercicio.cerrado_por_id = yo.id
    registrar(db, yo, "ejercicio", anio, "cierre", None)
    db.commit()
    return _read(db, ejercicio)


@router.post("/{anio}/series", response_model=SerieRead, status_code=status.HTTP_201_CREATED)
def crear_serie(
    anio: int, datos: SerieCreate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)
):
    _get(db, anio)
    codigo = datos.codigo.strip().upper()
    serie = Serie(
        ejercicio=anio,
        tipo_documento=datos.tipo_documento.value,
        codigo=codigo,
        descripcion=datos.descripcion,
        activa=True,
        ultimo_numero=0,
    )
    db.add(serie)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe esa serie para el tipo y ejercicio")
    registrar(db, yo, "serie", serie.id, "alta", {"ejercicio": anio, "codigo": codigo})
    db.commit()
    return serie


@router.patch("/{anio}/series/{serie_id}", response_model=SerieRead)
def actualizar_serie(
    anio: int,
    serie_id: int,
    datos: SerieUpdate,
    db: Session = Depends(get_db),
    yo: Usuario = Depends(solo_admin),
):
    serie = db.get(Serie, serie_id)
    if serie is None or serie.ejercicio != anio:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Serie no encontrada en el ejercicio")
    cambios = datos.model_dump(exclude_unset=True)
    for campo, valor in cambios.items():
        setattr(serie, campo, valor)
    registrar(db, yo, "serie", serie.id, "modificacion", {"campos": sorted(cambios)})
    db.commit()
    return serie
