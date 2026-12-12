from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import oficina, usuario_actual
from app.api.routes.sistema import obtener_configuracion
from app.db.session import get_db
from app.models import Cliente, Presupuesto, Recepcion, Usuario, Vehiculo
from app.models.enums import EstadoPresupuesto, TipoDocumento, TipoPresupuesto
from app.pdf import documentos
from app.schemas.common import Page
from app.schemas.taller import (
    ComunicacionIn,
    PresupuestoCreate,
    PresupuestoRead,
    PresupuestoResumen,
    PresupuestoUpdate,
)
from app.schemas.vehiculo import normalizar_matricula
from app.services import calendario
from app.services import taller as svc
from app.services.auditoria import registrar
from app.services.importes import desglose_iva
from app.services.numeracion import siguiente_numero

router = APIRouter(prefix="/presupuestos", tags=["presupuestos"], dependencies=[Depends(oficina)])


def presupuesto_read(p: Presupuesto) -> PresupuestoRead:
    base = PresupuestoResumen.model_validate(p).model_dump()
    return PresupuestoRead(
        **base,
        km=p.km,
        fecha_prevista_entrega=p.fecha_prevista_entrega,
        observaciones=p.observaciones,
        comunicado_en=p.comunicado_en,
        canal_comunicacion=p.canal_comunicacion,
        respondido_en=p.respondido_en,
        creado_en=p.creado_en,
        lineas=p.lineas,
        desglose_iva=desglose_iva(p.lineas),
        comunicado_fuera_de_plazo=svc.comunicado_fuera_de_plazo(p),
    )


def _cargar(db: Session, presupuesto_id: int) -> Presupuesto:
    p = db.scalar(
        select(Presupuesto).options(selectinload(Presupuesto.lineas)).where(Presupuesto.id == presupuesto_id)
    )
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Presupuesto no encontrado")
    return p


def _guardar(db: Session, p: Presupuesto) -> PresupuestoRead:
    db.commit()
    db.expire_all()
    return presupuesto_read(_cargar(db, p.id))


@router.get("", response_model=Page[PresupuestoResumen])
def listar(
    estado: EstadoPresupuesto | None = None,
    matricula: str | None = None,
    cliente_id: int | None = None,
    recepcion_id: int | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Presupuesto)
    if estado:
        stmt = stmt.where(Presupuesto.estado == estado.value)
    if matricula:
        stmt = stmt.where(Presupuesto.matricula.ilike(f"%{normalizar_matricula(matricula)}%"))
    if cliente_id is not None:
        stmt = stmt.where(Presupuesto.cliente_id == cliente_id)
    if recepcion_id is not None:
        stmt = stmt.where(Presupuesto.recepcion_id == recepcion_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Presupuesto.id.desc()).limit(limit).offset(offset)).all()
    return Page(items=items, total=total or 0, limit=limit, offset=offset)


@router.post("", response_model=PresupuestoRead, status_code=status.HTTP_201_CREATED)
def crear(datos: PresupuestoCreate, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)):
    conf = obtener_configuracion(db)
    hoy = date.today()
    rec = None
    if datos.recepcion_id is not None:
        rec = svc.get_or_404(db, Recepcion, datos.recepcion_id, "Recepción")
        svc.recepcion_abierta(rec)
        cliente, vehiculo = rec.cliente, rec.vehiculo
    elif datos.cliente_id is not None and datos.vehiculo_id is not None:
        cliente = svc.get_or_404(db, Cliente, datos.cliente_id, "Cliente")
        vehiculo = svc.get_or_404(db, Vehiculo, datos.vehiculo_id, "Vehículo")
    else:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Indica la recepción, o bien el cliente y el vehículo"
        )
    p = svc.nuevo_presupuesto(conf, cliente, vehiculo, hoy, TipoPresupuesto.INICIAL, calendario.festivos(db))
    p.serie, p.numero = siguiente_numero(db, TipoDocumento.PRESUPUESTO, hoy)
    p.recepcion_id = rec.id if rec else None
    p.km = datos.km if datos.km is not None else (rec.km if rec else vehiculo.km_actuales)
    p.fecha_prevista_entrega = datos.fecha_prevista_entrega or (rec.fecha_prevista_entrega if rec else None)
    p.observaciones = datos.observaciones
    p.usuario_id = yo.id
    p.lineas = svc.lineas_presupuesto(conf, datos.lineas)
    svc.recalcular(p)
    db.add(p)
    db.flush()
    registrar(db, yo, "presupuesto", p.id, "alta", {"total": str(p.total)})
    return _guardar(db, p)


@router.get("/{presupuesto_id}", response_model=PresupuestoRead)
def obtener(presupuesto_id: int, db: Session = Depends(get_db)):
    p = _cargar(db, presupuesto_id)
    estado_previo = p.estado
    svc.caducar_si_procede(p, date.today())
    if p.estado != estado_previo:
        db.commit()
    return presupuesto_read(p)


@router.patch("/{presupuesto_id}", response_model=PresupuestoRead)
def actualizar(
    presupuesto_id: int, datos: PresupuestoUpdate, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)
):
    p = _cargar(db, presupuesto_id)
    if p.estado != EstadoPresupuesto.BORRADOR:
        raise svc.conflicto("Solo se puede modificar un presupuesto en borrador; emite uno nuevo")
    cambios = datos.model_dump(exclude_unset=True, exclude={"lineas"})
    for campo, valor in cambios.items():
        setattr(p, campo, valor)
    if datos.lineas is not None:
        p.lineas = svc.lineas_presupuesto(obtener_configuracion(db), datos.lineas)
        svc.recalcular(p)
    registrar(db, yo, "presupuesto", p.id, "modificacion", {"total": str(p.total)})
    return _guardar(db, p)


@router.post("/{presupuesto_id}/enviar", response_model=PresupuestoRead)
def enviar(
    presupuesto_id: int, datos: ComunicacionIn, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)
):
    """Registra la comunicación al cliente (fecha y canal)."""
    p = _cargar(db, presupuesto_id)
    svc.caducar_si_procede(p, date.today())
    if p.estado not in (EstadoPresupuesto.BORRADOR, EstadoPresupuesto.ENVIADO):
        raise svc.conflicto(f"El presupuesto está {p.estado}")
    p.estado = EstadoPresupuesto.ENVIADO.value
    p.comunicado_en = p.comunicado_en or svc.ahora()
    p.canal_comunicacion = datos.canal
    registrar(db, yo, "presupuesto", p.id, "comunicacion", {"canal": datos.canal})
    return _guardar(db, p)


@router.post("/{presupuesto_id}/aceptar", response_model=PresupuestoRead)
def aceptar(presupuesto_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)):
    p = _cargar(db, presupuesto_id)
    svc.aceptar_presupuesto(db, p, date.today())
    registrar(db, yo, "presupuesto", p.id, "aceptacion")
    return _guardar(db, p)


@router.post("/{presupuesto_id}/rechazar", response_model=PresupuestoRead)
def rechazar(presupuesto_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(oficina)):
    p = _cargar(db, presupuesto_id)
    if p.estado not in (EstadoPresupuesto.BORRADOR, EstadoPresupuesto.ENVIADO, EstadoPresupuesto.CADUCADO):
        raise svc.conflicto(f"El presupuesto está {p.estado}")
    p.estado = EstadoPresupuesto.RECHAZADO.value
    p.respondido_en = svc.ahora()
    registrar(db, yo, "presupuesto", p.id, "rechazo")
    return _guardar(db, p)


@router.get("/{presupuesto_id}/pdf", response_class=Response, dependencies=[Depends(usuario_actual)])
def pdf(presupuesto_id: int, db: Session = Depends(get_db)):
    p = _cargar(db, presupuesto_id)
    contenido = documentos.presupuesto(obtener_configuracion(db), p, desglose_iva(p.lineas))
    return documentos.respuesta_pdf(contenido, f"presupuesto-{p.serie}-{p.numero}.pdf")
