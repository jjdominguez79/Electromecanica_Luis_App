from datetime import date

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import oficina, usuario_actual
from app.api.routes.sistema import obtener_configuracion
from app.db.session import get_db
from app.models import Cliente, Recepcion, Usuario, Vehiculo
from app.models.enums import EstadoRecepcion, FinalidadDeposito, TipoDocumento
from app.pdf import documentos
from app.schemas.common import Page
from app.schemas.taller import RecepcionCreate, RecepcionRead, RecepcionResumen, RecepcionUpdate
from app.schemas.vehiculo import normalizar_matricula
from app.services import taller as svc
from app.services.auditoria import registrar
from app.services.numeracion import siguiente_numero

router = APIRouter(prefix="/recepciones", tags=["recepción"], dependencies=[Depends(usuario_actual)])


@router.get("", response_model=Page[RecepcionResumen])
def listar(
    estado: EstadoRecepcion | None = None,
    matricula: str | None = None,
    cliente_id: int | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Recepcion)
    if estado:
        stmt = stmt.where(Recepcion.estado == estado.value)
    if matricula:
        stmt = stmt.where(Recepcion.matricula.ilike(f"%{normalizar_matricula(matricula)}%"))
    if cliente_id is not None:
        stmt = stmt.where(Recepcion.cliente_id == cliente_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Recepcion.fecha_entrada.desc()).limit(limit).offset(offset)).all()
    return Page(items=items, total=total or 0, limit=limit, offset=offset)


@router.post("", response_model=RecepcionRead, status_code=status.HTTP_201_CREATED)
def crear(datos: RecepcionCreate, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)):
    cliente = svc.get_or_404(db, Cliente, datos.cliente_id, "Cliente")
    vehiculo = svc.get_or_404(db, Vehiculo, datos.vehiculo_id, "Vehículo")
    if datos.renuncia_presupuesto and datos.finalidad != FinalidadDeposito.REPARACION:
        raise svc.conflicto("Solo cabe renunciar al presupuesto si el depósito es para reparación")
    hoy = date.today()
    if vehiculo.cliente_id is None:
        svc.cambiar_titular(db, vehiculo, cliente.id, hoy)
    serie, numero = siguiente_numero(db, TipoDocumento.RESGUARDO, hoy)
    rec = Recepcion(
        serie=serie,
        numero=numero,
        usuario_id=yo.id,
        estado=EstadoRecepcion.ABIERTA.value,
        **datos.model_dump(exclude={"finalidad"}),
        finalidad=datos.finalidad.value,
    )
    svc.copiar_destinatario(rec, cliente, vehiculo)
    db.add(rec)
    svc.registrar_km(db, vehiculo, datos.km, hoy, "recepcion")
    db.flush()
    registrar(db, yo, "recepcion", rec.id, "alta")
    db.commit()
    db.refresh(rec)
    return rec


@router.get("/{recepcion_id}", response_model=RecepcionRead)
def obtener(recepcion_id: int, db: Session = Depends(get_db)):
    return svc.get_or_404(db, Recepcion, recepcion_id, "Recepción")


@router.patch("/{recepcion_id}", response_model=RecepcionRead)
def actualizar(
    recepcion_id: int, datos: RecepcionUpdate, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)
):
    rec = svc.get_or_404(db, Recepcion, recepcion_id, "Recepción")
    svc.recepcion_abierta(rec)
    if rec.firmado_en is not None:
        raise svc.conflicto("El resguardo ya está firmado por el cliente; no se puede modificar")
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(rec, campo, valor)
    registrar(db, yo, "recepcion", rec.id, "modificacion", {"campos": sorted(datos.model_fields_set)})
    db.commit()
    db.refresh(rec)
    return rec


@router.post("/{recepcion_id}/firmar", response_model=RecepcionRead)
def firmar(recepcion_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)):
    """Registra que el cliente ha firmado el resguardo de depósito."""
    rec = svc.get_or_404(db, Recepcion, recepcion_id, "Recepción")
    if rec.firmado_en is None:
        rec.firmado_en = svc.ahora()
        registrar(db, yo, "recepcion", rec.id, "firma")
        db.commit()
        db.refresh(rec)
    return rec


@router.post("/{recepcion_id}/salida", response_model=RecepcionRead)
def salida(recepcion_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)):
    """Devolución del vehículo sin reparar (presupuesto rechazado, art. 14.4)."""
    rec = svc.get_or_404(db, Recepcion, recepcion_id, "Recepción")
    svc.recepcion_abierta(rec)
    if any(o.estado not in svc.ESTADOS_CERRADOS for o in rec.ordenes):
        raise svc.conflicto("La recepción tiene órdenes de reparación sin entregar ni anular")
    rec.estado = EstadoRecepcion.CERRADA.value
    rec.fecha_salida = svc.ahora()
    registrar(db, yo, "recepcion", rec.id, "salida")
    db.commit()
    db.refresh(rec)
    return rec


@router.get("/{recepcion_id}/pdf", response_class=Response)
def pdf(recepcion_id: int, db: Session = Depends(get_db)):
    rec = svc.get_or_404(db, Recepcion, recepcion_id, "Recepción")
    contenido = documentos.resguardo_deposito(obtener_configuracion(db), rec)
    return documentos.respuesta_pdf(contenido, f"resguardo-{rec.serie}-{rec.numero}.pdf")
