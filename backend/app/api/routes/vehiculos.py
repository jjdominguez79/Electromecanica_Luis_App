from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Cliente, Vehiculo
from app.schemas.common import Page
from app.schemas.vehiculo import (
    VehiculoCreate,
    VehiculoRead,
    VehiculoUpdate,
    normalizar_matricula,
)

router = APIRouter(prefix="/vehiculos", tags=["vehiculos"])


def _get_or_404(db: Session, vehiculo_id: int) -> Vehiculo:
    vehiculo = db.get(Vehiculo, vehiculo_id)
    if vehiculo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vehículo no encontrado")
    return vehiculo


def _check_cliente(db: Session, cliente_id: int | None) -> None:
    if cliente_id is not None and db.get(Cliente, cliente_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "El cliente no existe")


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un vehículo con esa matrícula")


@router.get("", response_model=Page[VehiculoRead])
def listar_vehiculos(
    matricula: str | None = Query(None, description="Búsqueda parcial por matrícula"),
    cliente_id: int | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Vehiculo)
    if matricula:
        stmt = stmt.where(Vehiculo.matricula.ilike(f"%{normalizar_matricula(matricula)}%"))
    if cliente_id is not None:
        stmt = stmt.where(Vehiculo.cliente_id == cliente_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Vehiculo.matricula).limit(limit).offset(offset)).all()
    return Page(items=items, total=total or 0, limit=limit, offset=offset)


@router.post("", response_model=VehiculoRead, status_code=status.HTTP_201_CREATED)
def crear_vehiculo(datos: VehiculoCreate, db: Session = Depends(get_db)):
    _check_cliente(db, datos.cliente_id)
    vehiculo = Vehiculo(**datos.model_dump())
    db.add(vehiculo)
    _commit(db)
    db.refresh(vehiculo)
    return vehiculo


@router.get("/{vehiculo_id}", response_model=VehiculoRead)
def obtener_vehiculo(vehiculo_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, vehiculo_id)


@router.patch("/{vehiculo_id}", response_model=VehiculoRead)
def actualizar_vehiculo(vehiculo_id: int, datos: VehiculoUpdate, db: Session = Depends(get_db)):
    vehiculo = _get_or_404(db, vehiculo_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "cliente_id" in cambios:
        _check_cliente(db, cambios["cliente_id"])
    for campo, valor in cambios.items():
        setattr(vehiculo, campo, valor)
    _commit(db)
    db.refresh(vehiculo)
    return vehiculo
