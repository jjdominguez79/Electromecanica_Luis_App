from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import solo_admin
from app.api.routes.sistema import obtener_configuracion
from app.db.session import get_db
from app.models import Cobro, Factura, Usuario
from app.models.enums import EstadoCobro, TipoFactura
from app.pdf import documentos
from app.schemas.common import Page
from app.schemas.factura import (
    CobroIn,
    CobroRead,
    FacturaRead,
    FacturaResumen,
    RectificativaIn,
)
from app.schemas.vehiculo import normalizar_matricula
from app.services import cobros as svc_cobros
from app.services import facturacion
from app.services.auditoria import registrar
from app.verifactu import servicio as verifactu

router = APIRouter(prefix="/facturas", tags=["facturas"])
router_cobros = APIRouter(prefix="/cobros", tags=["cobros y caja"])


def cargar(db: Session, factura_id: int) -> Factura:
    factura = db.scalar(
        select(Factura)
        .options(selectinload(Factura.lineas), selectinload(Factura.cobros), selectinload(Factura.registros))
        .where(Factura.id == factura_id)
    )
    if factura is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Factura no encontrada")
    return factura


def factura_read(db: Session, f: Factura) -> FacturaRead:
    rectificativas = db.scalars(
        select(Factura).where(Factura.factura_rectificada_id == f.id).order_by(Factura.id)
    ).all()
    return FacturaRead.model_validate(f).model_copy(
        update={
            "rectificativas": [FacturaResumen.model_validate(r) for r in rectificativas],
            "registros_verifactu": f.registros,
            "url_qr": verifactu.url_qr(f, obtener_configuracion(db)),
        }
    )


@router.get("", response_model=Page[FacturaResumen], dependencies=[Depends(solo_admin)])
def listar_facturas(
    cliente: str | None = Query(None, description="Nombre o NIF del cliente (parcial)"),
    cliente_id: int | None = None,
    numero: int | None = None,
    serie: str | None = None,
    tipo: TipoFactura | None = None,
    matricula: str | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    cobro: EstadoCobro | None = Query(None, description="pendiente devuelve también las parcialmente cobradas"),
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
    if serie:
        stmt = stmt.where(Factura.serie == serie.upper())
    if tipo:
        stmt = stmt.where(Factura.tipo == tipo.value)
    if matricula:
        stmt = stmt.where(Factura.matricula.ilike(f"%{normalizar_matricula(matricula)}%"))
    if desde:
        stmt = stmt.where(Factura.fecha >= desde)
    if hasta:
        stmt = stmt.where(Factura.fecha <= hasta)
    if cobro in (EstadoCobro.PENDIENTE, EstadoCobro.PARCIAL):
        stmt = stmt.where(Factura.origen == "app", Factura.total != Factura.importe_cobrado)
        if cobro == EstadoCobro.PARCIAL:
            stmt = stmt.where(Factura.importe_cobrado != 0)
    elif cobro == EstadoCobro.COBRADA:
        stmt = stmt.where(Factura.origen == "app", Factura.total == Factura.importe_cobrado)
    elif cobro == EstadoCobro.NO_APLICA:
        stmt = stmt.where(Factura.origen == "legacy")
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(
        stmt.options(selectinload(Factura.registros))
        .order_by(Factura.fecha.desc(), Factura.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return Page(items=items, total=total or 0, limit=limit, offset=offset)


@router.get("/{factura_id}", response_model=FacturaRead, dependencies=[Depends(solo_admin)])
def obtener_factura(factura_id: int, db: Session = Depends(get_db)):
    return factura_read(db, cargar(db, factura_id))


@router.get("/{factura_id}/pdf", response_class=Response, dependencies=[Depends(solo_admin)])
def pdf_factura(factura_id: int, db: Session = Depends(get_db)):
    f = cargar(db, factura_id)
    conf = obtener_configuracion(db)
    original = db.get(Factura, f.factura_rectificada_id) if f.factura_rectificada_id else None
    contenido = documentos.factura(conf, f, verifactu.url_qr(f, conf), original)
    return documentos.respuesta_pdf(contenido, f"factura-{f.serie}-{f.numero}.pdf")


@router.post("/{factura_id}/rectificativa", response_model=FacturaRead, status_code=status.HTTP_201_CREATED)
def emitir_rectificativa(
    factura_id: int, datos: RectificativaIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)
):
    original = cargar(db, factura_id)
    r = facturacion.rectificar(db, original, datos, obtener_configuracion(db), yo)
    registrar(db, yo, "factura", r.id, "rectificativa", {"original": original.codigo, "motivo": datos.motivo})
    db.commit()
    db.expire_all()
    return factura_read(db, cargar(db, r.id))


@router.post("/{factura_id}/cobros", response_model=FacturaRead, status_code=status.HTTP_201_CREATED)
def cobrar(factura_id: int, datos: CobroIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    f = cargar(db, factura_id)
    cobro = svc_cobros.registrar_cobro(db, f, datos, yo)
    registrar(db, yo, "cobro", cobro.id, "alta", {"factura": f.codigo, "importe": str(cobro.importe), "medio": cobro.medio})
    db.commit()
    db.expire_all()
    return factura_read(db, cargar(db, factura_id))


@router_cobros.get("", response_model=list[CobroRead], dependencies=[Depends(solo_admin)])
def listar_cobros(desde: date | None = None, hasta: date | None = None, db: Session = Depends(get_db)):
    stmt = select(Cobro).order_by(Cobro.fecha.desc(), Cobro.id.desc()).limit(500)
    if desde:
        stmt = stmt.where(Cobro.fecha >= desde)
    if hasta:
        stmt = stmt.where(Cobro.fecha <= hasta)
    return db.scalars(stmt).all()


@router_cobros.delete("/{cobro_id}", response_model=CobroRead)
def anular_cobro(cobro_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    cobro = db.get(Cobro, cobro_id)
    if cobro is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cobro no encontrado")
    svc_cobros.anular_cobro(db, cobro, yo)
    registrar(db, yo, "cobro", cobro.id, "anulacion", {"importe": str(cobro.importe)})
    db.commit()
    db.refresh(cobro)
    return cobro
