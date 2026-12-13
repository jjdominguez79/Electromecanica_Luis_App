from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import solo_admin, usuario_actual
from app.api.routes.presupuestos import presupuesto_read
from app.api.routes.sistema import obtener_configuracion
from app.db.session import get_db
from app.models import (
    Empleado,
    LineaOrden,
    OrdenReparacion,
    ParteTrabajo,
    Presupuesto,
    Recepcion,
    TareaOrden,
    Usuario,
)
from app.models.enums import (
    EstadoOrden,
    EstadoPresupuesto,
    EstadoTarea,
    Rol,
    TipoDocumento,
    TipoPresupuesto,
)
from app.pdf import documentos
from app.schemas.common import Page
from app.schemas.taller import (
    AmpliacionCreate,
    CambioEstadoIn,
    EntregaIn,
    LineaIn,
    LineaRead,
    OrdenCreate,
    OrdenRead,
    OrdenResumen,
    OrdenUpdate,
    ParteIn,
    ParteRead,
    PresupuestoRead,
    PresupuestoResumen,
    TareaIn,
    TareaRead,
    TareaUpdate,
)
from app.schemas.vehiculo import normalizar_matricula
from app.schemas.factura import FacturaResumen
from app.services import calendario
from app.services import taller as svc
from app.schemas.factura import FacturaRead, FacturarOrdenIn
from app.services import facturacion
from app.services.facturacion import orden_facturas
from app.services.auditoria import registrar
from app.services.numeracion import siguiente_numero

router = APIRouter(prefix="/ordenes", tags=["órdenes de reparación"])


def _cargar(db: Session, orden_id: int) -> OrdenReparacion:
    orden = db.scalar(
        select(OrdenReparacion)
        .options(
            selectinload(OrdenReparacion.lineas),
            selectinload(OrdenReparacion.tareas).selectinload(TareaOrden.partes),
            selectinload(OrdenReparacion.ampliaciones),
        )
        .where(OrdenReparacion.id == orden_id)
    )
    if orden is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Orden de reparación no encontrada")
    return orden


def _resumen(orden: OrdenReparacion, admin: bool) -> OrdenResumen:
    resumen = OrdenResumen.model_validate(orden)
    if admin:
        return resumen
    return resumen.model_copy(update={
        "total": None, "nombre_cliente": "", "nif_cliente": None,
        "direccion_cliente": None, "telefono_cliente": None,
    })


def _empleado_activo(usuario: Usuario) -> int | None:
    empleado = usuario.empleado
    return empleado.id if empleado is not None and empleado.activo else None


def orden_read(orden: OrdenReparacion, usuario: Usuario, festivos=calendario.SIN_FESTIVOS) -> OrdenRead:
    ver_precios = usuario.rol == Rol.ADMIN
    lineas = [LineaRead.model_validate(li) for li in orden.lineas]
    if not ver_precios:
        lineas = [li.model_copy(update={"precio_unitario": None, "importe": None, "descuento": None}) for li in lineas]
    tareas = [TareaRead.model_validate(t) for t in orden.tareas]
    if not ver_precios:
        empleado_id = _empleado_activo(usuario)
        tareas = [
            t.model_copy(update={"partes": [p for p in t.partes if p.empleado_id == empleado_id]})
            for t in tareas if t.empleado_id == empleado_id
        ]
    return OrdenRead(
        **_resumen(orden, ver_precios).model_dump(),
        base_imponible=orden.base_imponible if ver_precios else None,
        cuota_iva=orden.cuota_iva if ver_precios else None,
        presupuesto_id=orden.presupuesto_id,
        jefe_taller_id=orden.jefe_taller_id,
        km_entrada=orden.km_entrada,
        km_salida=orden.km_salida,
        trabajo_solicitado=orden.trabajo_solicitado,
        diagnostico=orden.diagnostico,
        observaciones=orden.observaciones,
        fecha_terminacion=orden.fecha_terminacion,
        fecha_aviso_recogida=orden.fecha_aviso_recogida,
        fecha_entrega=orden.fecha_entrega,
        piezas_entregadas=orden.piezas_entregadas,
        renuncia_piezas=bool(orden.recepcion and orden.recepcion.renuncia_piezas),
        lineas=lineas,
        tareas=tareas,
        ampliaciones=[PresupuestoResumen.model_validate(a) for a in orden.ampliaciones] if ver_precios else [],
        dias_estancia_cobrables=svc.dias_estancia_cobrables(orden, date.today(), festivos),
        facturas=[FacturaResumen.model_validate(f) for f in orden_facturas(orden)] if ver_precios else [],
    )


def _guardar(db: Session, orden: OrdenReparacion, yo: Usuario) -> OrdenRead:
    db.commit()
    db.expire_all()
    return orden_read(_cargar(db, orden.id), yo, calendario.festivos(db))


@router.get("", response_model=Page[OrdenResumen])
def listar(
    estado: list[EstadoOrden] | None = Query(None),
    matricula: str | None = None,
    cliente_id: int | None = None,
    recepcion_id: int | None = None,
    empleado_id: int | None = Query(None, description="Órdenes con tareas asignadas a este empleado"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    yo: Usuario = Depends(usuario_actual),
):
    stmt = select(OrdenReparacion)
    if yo.rol == Rol.EMPLEADO:
        propio_id = _empleado_activo(yo)
        if propio_id is None or (empleado_id is not None and empleado_id != propio_id):
            return Page(items=[], total=0, limit=limit, offset=offset)
        empleado_id = propio_id
    if estado:
        stmt = stmt.where(OrdenReparacion.estado.in_([e.value for e in estado]))
    if matricula:
        stmt = stmt.where(OrdenReparacion.matricula.ilike(f"%{normalizar_matricula(matricula)}%"))
    if cliente_id is not None:
        stmt = stmt.where(OrdenReparacion.cliente_id == cliente_id)
    if recepcion_id is not None:
        stmt = stmt.where(OrdenReparacion.recepcion_id == recepcion_id)
    if empleado_id is not None:
        stmt = stmt.where(
            OrdenReparacion.id.in_(select(TareaOrden.orden_id).where(TareaOrden.empleado_id == empleado_id))
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(OrdenReparacion.id.desc()).limit(limit).offset(offset)).all()
    items = [_resumen(o, yo.rol == Rol.ADMIN) for o in items]
    return Page(items=items, total=total or 0, limit=limit, offset=offset)


@router.post("", response_model=OrdenRead, status_code=status.HTTP_201_CREATED)
def crear(datos: OrdenCreate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    rec = svc.get_or_404(db, Recepcion, datos.recepcion_id, "Recepción")
    svc.recepcion_abierta(rec)
    presupuesto = None
    if datos.presupuesto_id is not None:
        presupuesto = svc.get_or_404(db, Presupuesto, datos.presupuesto_id, "Presupuesto")
        if presupuesto.vehiculo_id != rec.vehiculo_id:
            raise svc.conflicto("El presupuesto es de otro vehículo")
        if presupuesto.estado != EstadoPresupuesto.ACEPTADO:
            raise svc.conflicto("El presupuesto no está aceptado por el cliente")
        if db.scalar(select(OrdenReparacion.id).where(OrdenReparacion.presupuesto_id == presupuesto.id)):
            raise svc.conflicto("Ese presupuesto ya tiene una orden de reparación")
    elif not rec.renuncia_presupuesto:
        raise svc.conflicto(
            "Para abrir la orden hace falta un presupuesto aceptado o la renuncia expresa "
            "del cliente al presupuesto (RD 1457/1986, art. 14)"
        )
    hoy = date.today()
    orden = OrdenReparacion(
        estado=EstadoOrden.ABIERTA.value,
        cliente_id=rec.cliente_id,
        vehiculo_id=rec.vehiculo_id,
        recepcion_id=rec.id,
        presupuesto_id=presupuesto.id if presupuesto else None,
        jefe_taller_id=datos.jefe_taller_id,
        km_entrada=rec.km,
        trabajo_solicitado=rec.solicitud_cliente,
        fecha_prevista=datos.fecha_prevista or rec.fecha_prevista_entrega,
        diagnostico=datos.diagnostico,
        observaciones=datos.observaciones,
        usuario_id=yo.id,
        lineas=[],
        tareas=[],
    )
    orden.serie, orden.numero = siguiente_numero(db, TipoDocumento.ORDEN, hoy)
    svc.copiar_destinatario(orden, rec.cliente, rec.vehiculo)
    if presupuesto:
        svc.incorporar_lineas(orden, presupuesto)
    db.add(orden)
    db.flush()
    registrar(db, yo, "orden", orden.id, "alta")
    return _guardar(db, orden, yo)


@router.get("/{orden_id}", response_model=OrdenRead)
def obtener(orden_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(usuario_actual)):
    orden = _cargar(db, orden_id)
    if yo.rol == Rol.EMPLEADO:
        empleado_id = _empleado_activo(yo)
        if empleado_id is None or not any(t.empleado_id == empleado_id for t in orden.tareas):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Orden de reparación no encontrada")
    return orden_read(orden, yo, calendario.festivos(db))


@router.patch("/{orden_id}", response_model=OrdenRead)
def actualizar(orden_id: int, datos: OrdenUpdate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    orden = _cargar(db, orden_id)
    if orden.estado in svc.ESTADOS_CERRADOS:
        raise svc.conflicto(f"La orden está {orden.estado}")
    for campo, valor in datos.model_dump(exclude_unset=True).items():
        setattr(orden, campo, valor)
    return _guardar(db, orden, yo)


@router.post("/{orden_id}/estado", response_model=OrdenRead)
def cambiar_estado(
    orden_id: int, datos: CambioEstadoIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)
):
    orden = _cargar(db, orden_id)
    anterior = orden.estado
    svc.cambiar_estado(orden, datos.estado)
    if datos.estado == EstadoOrden.ANULADA:
        svc.cerrar_recepcion_si_procede(db, orden.recepcion)
    registrar(db, yo, "orden", orden.id, "estado", {"de": anterior, "a": orden.estado, "motivo": datos.motivo})
    return _guardar(db, orden, yo)


@router.post("/{orden_id}/aviso-recogida", response_model=OrdenRead)
def aviso_recogida(orden_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    """Registra el aviso al cliente de que el vehículo está listo (art. 15.2)."""
    orden = _cargar(db, orden_id)
    if orden.estado != EstadoOrden.TERMINADA:
        raise svc.conflicto("Solo se avisa de la recogida cuando la orden está terminada")
    orden.fecha_aviso_recogida = svc.ahora()
    registrar(db, yo, "orden", orden.id, "aviso_recogida")
    return _guardar(db, orden, yo)


@router.post("/{orden_id}/entregar", response_model=OrdenRead)
def entregar(orden_id: int, datos: EntregaIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    orden = _cargar(db, orden_id)
    if orden.estado == EstadoOrden.FACTURADA:
        # facturada antes de recoger el vehículo: solo se anota la entrega
        if orden.fecha_entrega is not None:
            raise svc.conflicto("El vehículo ya se entregó")
    else:
        svc.cambiar_estado(orden, EstadoOrden.ENTREGADA)
    orden.fecha_entrega = svc.ahora()
    orden.km_salida = datos.km_salida
    orden.piezas_entregadas = datos.piezas_entregadas
    if datos.km_salida is not None:
        svc.registrar_km(db, orden.recepcion.vehiculo, datos.km_salida, date.today(), "entrega")
    svc.cerrar_recepcion_si_procede(db, orden.recepcion)
    registrar(db, yo, "orden", orden.id, "entrega")
    return _guardar(db, orden, yo)


# --- Líneas ---


@router.post("/{orden_id}/lineas", response_model=OrdenRead, status_code=status.HTTP_201_CREATED)
def anadir_lineas(
    orden_id: int, lineas: list[LineaIn], db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)
):
    """Añade recambios u otros conceptos. Si hacen falta trabajos no presupuestados y
    el cliente tenía presupuesto, lo correcto es una ampliación (avería oculta)."""
    orden = _cargar(db, orden_id)
    svc.editable(orden)
    nuevas = svc.lineas_orden(obtener_configuracion(db), lineas)
    base = len(orden.lineas)
    for i, li in enumerate(nuevas, start=1):
        li.orden = base + i
        orden.lineas.append(li)
    svc.recalcular(orden)
    registrar(db, yo, "orden", orden.id, "lineas", {"añadidas": len(nuevas)})
    return _guardar(db, orden, yo)


@router.delete("/{orden_id}/lineas/{linea_id}", response_model=OrdenRead)
def borrar_linea(orden_id: int, linea_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    orden = _cargar(db, orden_id)
    svc.editable(orden)
    linea = db.get(LineaOrden, linea_id)
    if linea is None or linea.orden_id != orden.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Línea no encontrada")
    orden.lineas.remove(linea)
    svc.recalcular(orden)
    registrar(db, yo, "orden", orden.id, "borrar_linea", {"descripcion": linea.descripcion})
    return _guardar(db, orden, yo)


# --- Ampliaciones por avería oculta ---


@router.post("/{orden_id}/ampliaciones", response_model=PresupuestoRead, status_code=status.HTTP_201_CREATED)
def crear_ampliacion(
    orden_id: int, datos: AmpliacionCreate, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)
):
    """Avería oculta: hay que comunicarla al cliente en 48 horas y esperar su
    conformidad (art. 14.6). Al aceptarse, sus líneas pasan a la orden."""
    orden = _cargar(db, orden_id)
    svc.editable(orden)
    conf = obtener_configuracion(db)
    hoy = date.today()
    rec = orden.recepcion
    p = svc.nuevo_presupuesto(
        conf, rec.cliente, rec.vehiculo, hoy, TipoPresupuesto.AMPLIACION, calendario.festivos(db)
    )
    p.serie, p.numero = siguiente_numero(db, TipoDocumento.PRESUPUESTO, hoy)
    p.recepcion_id = rec.id
    p.orden_id = orden.id
    p.km = orden.km_entrada
    p.observaciones = datos.observaciones
    p.usuario_id = yo.id
    p.lineas = svc.lineas_presupuesto(conf, datos.lineas)
    svc.recalcular(p)
    db.add(p)
    db.flush()
    registrar(db, yo, "presupuesto", p.id, "alta_ampliacion", {"orden_id": orden.id})
    db.commit()
    db.refresh(p)
    return presupuesto_read(p)


# --- Tareas y partes de trabajo ---


def _tarea(db: Session, orden_id: int, tarea_id: int, usuario: Usuario) -> TareaOrden:
    tarea = db.get(TareaOrden, tarea_id)
    if tarea is None or tarea.orden_id != orden_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")
    if usuario.rol == Rol.EMPLEADO:
        empleado_id = _empleado_activo(usuario)
        if empleado_id is None or tarea.empleado_id != empleado_id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "La tarea no está asignada a ti")
    return tarea


def _check_empleado(db: Session, empleado_id: int | None) -> None:
    if empleado_id is not None and db.get(Empleado, empleado_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "El empleado no existe")


@router.post("/{orden_id}/tareas", response_model=TareaRead, status_code=status.HTTP_201_CREATED)
def crear_tarea(orden_id: int, datos: TareaIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    orden = _cargar(db, orden_id)
    svc.editable(orden)
    _check_empleado(db, datos.empleado_id)
    tarea = TareaOrden(orden_id=orden.id, **datos.model_dump())
    db.add(tarea)
    db.commit()
    db.refresh(tarea)
    return tarea


@router.patch("/{orden_id}/tareas/{tarea_id}", response_model=TareaRead)
def actualizar_tarea(
    orden_id: int,
    tarea_id: int,
    datos: TareaUpdate,
    db: Session = Depends(get_db),
    yo: Usuario = Depends(usuario_actual),
):
    tarea = _tarea(db, orden_id, tarea_id, yo)
    orden = _cargar(db, orden_id)
    svc.editable(orden)
    cambios = datos.model_dump(exclude_unset=True)
    if yo.rol == Rol.EMPLEADO:
        if set(cambios) - {"estado", "observaciones"}:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes cambiar estado y observaciones")
    if "empleado_id" in cambios:
        _check_empleado(db, cambios["empleado_id"])
    if cambios.get("estado") == EstadoTarea.EN_CURSO and orden.estado != EstadoOrden.EN_CURSO:
        raise svc.conflicto("La orden no está en curso")
    for campo, valor in cambios.items():
        setattr(tarea, campo, valor.value if hasattr(valor, "value") else valor)
    db.commit()
    db.refresh(tarea)
    return tarea


@router.post("/{orden_id}/tareas/{tarea_id}/partes", response_model=ParteRead, status_code=status.HTTP_201_CREATED)
def registrar_parte(
    orden_id: int,
    tarea_id: int,
    datos: ParteIn,
    db: Session = Depends(get_db),
    yo: Usuario = Depends(usuario_actual),
):
    tarea = _tarea(db, orden_id, tarea_id, yo)
    orden = _cargar(db, orden_id)
    if orden.estado not in (EstadoOrden.EN_CURSO, EstadoOrden.TERMINADA):
        raise svc.conflicto("Solo se imputan horas a órdenes en curso o terminadas")
    empleado_id = datos.empleado_id
    if yo.rol == Rol.EMPLEADO or empleado_id is None:
        if yo.empleado is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Tu usuario no está asociado a un empleado")
        if empleado_id is not None and empleado_id != yo.empleado.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes imputar tus propias horas")
        empleado_id = yo.empleado.id
    _check_empleado(db, empleado_id)
    if datos.fin is not None and datos.fin <= datos.inicio:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "El fin debe ser posterior al inicio")
    parte = ParteTrabajo(tarea_id=tarea.id, empleado_id=empleado_id, **datos.model_dump(exclude={"empleado_id"}))
    db.add(parte)
    if tarea.estado == EstadoTarea.PENDIENTE:
        tarea.estado = EstadoTarea.EN_CURSO.value
    db.commit()
    db.refresh(parte)
    return parte


@router.post("/{orden_id}/tareas/{tarea_id}/partes/{parte_id}/cerrar", response_model=ParteRead)
def cerrar_parte(
    orden_id: int,
    tarea_id: int,
    parte_id: int,
    db: Session = Depends(get_db),
    yo: Usuario = Depends(usuario_actual),
):
    """Cierra un fichaje abierto con la hora actual."""
    _tarea(db, orden_id, tarea_id, yo)
    parte = db.get(ParteTrabajo, parte_id)
    if parte is None or parte.tarea_id != tarea_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Parte no encontrado")
    if yo.rol == Rol.EMPLEADO and (yo.empleado is None or parte.empleado_id != yo.empleado.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes cerrar tus propios partes")
    if parte.fin is not None:
        raise svc.conflicto("El parte ya está cerrado")
    parte.fin = svc.ahora()
    db.commit()
    db.refresh(parte)
    return parte


@router.post("/{orden_id}/facturar", response_model=FacturaRead, status_code=status.HTTP_201_CREATED)
def facturar(orden_id: int, datos: FacturarOrdenIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    """Emite la factura de la orden (ordinaria o simplificada) y, si Verifactu está
    activo, genera su registro de facturación encadenado."""
    from app.api.routes.facturas import cargar, factura_read

    orden = _cargar(db, orden_id)
    f = facturacion.facturar_orden(db, orden, datos, obtener_configuracion(db), yo)
    registrar(db, yo, "factura", f.id, "emision", {"orden": orden.codigo, "total": str(f.total)})
    registrar(db, yo, "orden", orden.id, "facturada", {"factura": f.codigo})
    db.commit()
    db.expire_all()
    return factura_read(db, cargar(db, f.id))


@router.get("/{orden_id}/pdf", response_class=Response)
def pdf(
    orden_id: int,
    precios: bool = Query(False, description="Incluir precios (copia para oficina)"),
    db: Session = Depends(get_db),
    _: Usuario = Depends(solo_admin),
):
    orden = _cargar(db, orden_id)
    contenido = documentos.orden_trabajo(obtener_configuracion(db), orden, precios)
    return documentos.respuesta_pdf(contenido, f"orden-{orden.serie}-{orden.numero}.pdf")
