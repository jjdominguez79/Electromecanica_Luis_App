from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.deps import usuario_actual
from app.models import Cliente, Consentimiento
from app.schemas.cliente import (
    ClienteCreate,
    ClienteRead,
    ClienteUpdate,
    ConsentimientoCreate,
    ConsentimientoRead,
)
from app.schemas.common import Page

router = APIRouter(prefix="/clientes", tags=["clientes"], dependencies=[Depends(usuario_actual)])


def _get_or_404(db: Session, cliente_id: int) -> Cliente:
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado")
    return cliente


@router.get("", response_model=Page[ClienteRead])
def listar_clientes(
    q: str | None = Query(None, description="Busca en nombre o NIF"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Cliente)
    if q:
        patron = f"%{q}%"
        stmt = stmt.where(or_(Cliente.nombre.ilike(patron), Cliente.nif.ilike(patron)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Cliente.nombre).limit(limit).offset(offset)).all()
    return Page(items=items, total=total or 0, limit=limit, offset=offset)


@router.post("", response_model=ClienteRead, status_code=status.HTTP_201_CREATED)
def crear_cliente(datos: ClienteCreate, db: Session = Depends(get_db)):
    cliente = Cliente(**datos.model_dump())
    db.add(cliente)
    db.commit()
    db.refresh(cliente)
    return cliente


@router.get("/{cliente_id}", response_model=ClienteRead)
def obtener_cliente(cliente_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, cliente_id)


@router.patch("/{cliente_id}", response_model=ClienteRead)
def actualizar_cliente(cliente_id: int, datos: ClienteUpdate, db: Session = Depends(get_db)):
    cliente = _get_or_404(db, cliente_id)
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(cliente, campo, valor)
    db.commit()
    db.refresh(cliente)
    return cliente


@router.delete("/{cliente_id}", status_code=status.HTTP_204_NO_CONTENT)
def baja_cliente(cliente_id: int, db: Session = Depends(get_db)):
    """Baja lógica: el cliente se marca inactivo y se conservan sus facturas."""
    cliente = _get_or_404(db, cliente_id)
    cliente.activo = False
    db.commit()


@router.get("/{cliente_id}/consentimientos", response_model=list[ConsentimientoRead])
def listar_consentimientos(cliente_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, cliente_id).consentimientos


@router.post(
    "/{cliente_id}/consentimientos",
    response_model=ConsentimientoRead,
    status_code=status.HTTP_201_CREATED,
)
def registrar_consentimiento(cliente_id: int, datos: ConsentimientoCreate, db: Session = Depends(get_db)):
    """Alta o revocación (otorgado = false) de un consentimiento. Nunca se borran."""
    _get_or_404(db, cliente_id)
    c = Consentimiento(cliente_id=cliente_id, **datos.model_dump())
    db.add(c)
    db.commit()
    db.refresh(c)
    return c
