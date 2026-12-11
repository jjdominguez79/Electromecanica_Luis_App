from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import oficina
from app.db.session import get_db
from app.models import Factura
from app.schemas.common import Page
from app.schemas.factura import FacturaRead, FacturaResumen
from app.schemas.vehiculo import normalizar_matricula

router = APIRouter(prefix="/facturas", tags=["facturas"], dependencies=[Depends(oficina)])


@router.get("", response_model=Page[FacturaResumen])
def listar_facturas(
    cliente: str | None = Query(None, description="Nombre o NIF del cliente (parcial)"),
    cliente_id: int | None = None,
    numero: int | None = None,
    matricula: str | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Factura)
    if cliente:
        patron = f"%{cliente}%"
        stmt = stmt.where(Factura.nombre_cliente.ilike(patron) | Factura.nif_cliente.ilike(patron))
    if cliente_id is not None:
        stmt = stmt.where(Factura.cliente_id == cliente_id)
    if numero is not None:
        stmt = stmt.where(Factura.numero == numero)
    if matricula:
        stmt = stmt.where(Factura.matricula.ilike(f"%{normalizar_matricula(matricula)}%"))
    if desde:
        stmt = stmt.where(Factura.fecha >= desde)
    if hasta:
        stmt = stmt.where(Factura.fecha <= hasta)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(
        stmt.order_by(Factura.fecha.desc(), Factura.numero.desc()).limit(limit).offset(offset)
    ).all()
    return Page(items=items, total=total or 0, limit=limit, offset=offset)


@router.get("/{factura_id}", response_model=FacturaRead)
def obtener_factura(factura_id: int, db: Session = Depends(get_db)):
    factura = db.scalar(
        select(Factura).options(selectinload(Factura.lineas)).where(Factura.id == factura_id)
    )
    if factura is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Factura no encontrada")
    return factura
