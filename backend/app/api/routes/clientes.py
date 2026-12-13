from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.api.deps import solo_admin
from app.models import (
    Cliente,
    Cobro,
    ComunicacionCliente,
    Consentimiento,
    Factura,
    OrdenReparacion,
    Presupuesto,
    Recepcion,
    Usuario,
    Vehiculo,
    VehiculoTitular,
)
from app.schemas.cliente import (
    ClienteCreate,
    ClienteRead,
    ClienteFichaRead,
    ClienteUpdate,
    ComunicacionCreate,
    ComunicacionRead,
    ConsentimientoCreate,
    ConsentimientoRead,
)
from app.schemas.common import Page

router = APIRouter(prefix="/clientes", tags=["clientes"], dependencies=[Depends(solo_admin)])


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


@router.post("/{cliente_id}/reactivar", response_model=ClienteRead)
def reactivar_cliente(cliente_id: int, db: Session = Depends(get_db)):
    cliente = _get_or_404(db, cliente_id)
    cliente.activo = True
    db.commit()
    db.refresh(cliente)
    return cliente


@router.delete("/{cliente_id}/eliminar", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_cliente(cliente_id: int, db: Session = Depends(get_db)):
    """Elimina definitivamente solo fichas sin documentos generados.

    Los vehículos no se borran: quedan sin titular. El historial de titularidad
    de una ficha eliminable se retira para respetar la integridad referencial.
    """
    cliente = _get_or_404(db, cliente_id)
    documentos = {
        "recepciones": db.scalar(select(func.count()).where(Recepcion.cliente_id == cliente_id)) or 0,
        "presupuestos": db.scalar(select(func.count()).where(Presupuesto.cliente_id == cliente_id)) or 0,
        "órdenes": db.scalar(select(func.count()).where(OrdenReparacion.cliente_id == cliente_id)) or 0,
        "facturas": db.scalar(select(func.count()).where(Factura.cliente_id == cliente_id)) or 0,
    }
    if any(documentos.values()):
        detalle = ", ".join(f"{nombre}: {cantidad}" for nombre, cantidad in documentos.items() if cantidad)
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"No se puede eliminar: el cliente tiene documentos generados ({detalle}). Puedes darlo de baja.",
        )
    db.execute(update(Vehiculo).where(Vehiculo.cliente_id == cliente_id).values(cliente_id=None))
    db.execute(delete(VehiculoTitular).where(VehiculoTitular.cliente_id == cliente_id))
    db.delete(cliente)
    db.commit()


@router.get("/{cliente_id}/ficha", response_model=ClienteFichaRead)
def ficha_cliente(cliente_id: int, db: Session = Depends(get_db)):
    cliente = _get_or_404(db, cliente_id)
    facturas = db.scalars(
        select(Factura).where(Factura.cliente_id == cliente_id).order_by(Factura.fecha.desc(), Factura.id.desc())
    ).all()
    factura_ids = [f.id for f in facturas]
    cobros = db.scalars(
        select(Cobro).where(Cobro.factura_id.in_(factura_ids)).order_by(Cobro.fecha.desc(), Cobro.id.desc())
    ).all() if factura_ids else []
    return {
        "cliente": ClienteRead.model_validate(cliente),
        "vehiculos": cliente.vehiculos,
        "presupuestos": db.scalars(
            select(Presupuesto).where(Presupuesto.cliente_id == cliente_id).order_by(Presupuesto.id.desc())
        ).all(),
        "facturas": facturas,
        "cobros": cobros,
        "comunicaciones": list(reversed(cliente.comunicaciones)),
    }


@router.get("/{cliente_id}/comunicaciones", response_model=list[ComunicacionRead])
def listar_comunicaciones(cliente_id: int, db: Session = Depends(get_db)):
    cliente = _get_or_404(db, cliente_id)
    return list(reversed(cliente.comunicaciones))


@router.post(
    "/{cliente_id}/comunicaciones",
    response_model=ComunicacionRead,
    status_code=status.HTTP_201_CREATED,
)
def registrar_comunicacion(
    cliente_id: int,
    datos: ComunicacionCreate,
    db: Session = Depends(get_db),
    yo: Usuario = Depends(solo_admin),
):
    _get_or_404(db, cliente_id)
    comunicacion = ComunicacionCliente(
        cliente_id=cliente_id,
        usuario_id=yo.id,
        **datos.model_dump(),
    )
    db.add(comunicacion)
    db.commit()
    db.refresh(comunicacion)
    return comunicacion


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
