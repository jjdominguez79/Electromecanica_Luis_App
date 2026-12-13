"""Verifactu: estado, registros, envío manual, subsanación y certificado."""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import solo_admin
from app.core.config import settings
from app.api.routes.sistema import obtener_configuracion
from app.db.session import get_db
from app.models import EnvioVerifactu, RegistroFacturacion, Usuario
from app.models.enums import EstadoRegistro
from app.schemas.common import Page
from app.schemas.factura import RegistroVerifactuRead
from app.services.auditoria import registrar
from app.verifactu import certificado, declaracion
from app.verifactu import servicio as svc

router = APIRouter(prefix="/verifactu", tags=["verifactu"])

# Calendario de obligación (RD 1007/2023, disp. final 4ª, en la redacción del
# RDL 43/2026, BOE de 25/11/2026). El RDL debe convalidarse en el Congreso: si no se
# convalidara, volverían las fechas del RDL 15/2025 (1/1/2027 y 1/7/2027).
OBLIGACION = {
    "sociedades": date(2028, 10, 6),
    "resto": date(2028, 10, 6),
    "norma": "RDL 43/2026 (pendiente de convalidación); si decae: 1/1/2027 sociedades y 1/7/2027 resto",
}


class EnvioRead(BaseModel):
    id: int
    fecha: object
    entorno: str
    num_registros: int
    estado: str
    csv: str | None
    error: str | None


class EstadoVerifactu(BaseModel):
    activo: bool
    vigente: bool
    entorno: str
    fin: date | None
    certificado_titular: str | None
    certificado_nif: str | None
    certificado_caduca: date | None
    actua_como_representante: bool
    requisitos_pendientes: list[str]
    pendientes: int
    incorrectos: int
    aceptados_con_errores: int
    segundos_para_envio: int
    ultimo_envio: EnvioRead | None
    obligacion: dict


@router.get("/estado", response_model=EstadoVerifactu, dependencies=[Depends(solo_admin)])
def estado(db: Session = Depends(get_db)):
    conf = obtener_configuracion(db)
    contar = lambda e: db.scalar(  # noqa: E731
        select(func.count()).select_from(RegistroFacturacion).where(RegistroFacturacion.estado == e)
    ) or 0
    ultimo = db.scalars(select(EnvioVerifactu).order_by(EnvioVerifactu.id.desc()).limit(1)).first()
    return EstadoVerifactu(
        activo=conf.verifactu_activo,
        vigente=svc.vigente(conf),
        entorno=conf.verifactu_entorno,
        fin=conf.verifactu_fin,
        certificado_titular=conf.verifactu_certificado_titular,
        certificado_nif=conf.verifactu_certificado_nif,
        certificado_caduca=conf.verifactu_certificado_caduca,
        actua_como_representante=svc.representante(conf) is not None,
        requisitos_pendientes=svc.requisitos_activacion(conf),
        pendientes=contar(EstadoRegistro.PENDIENTE),
        incorrectos=contar(EstadoRegistro.INCORRECTO),
        aceptados_con_errores=contar(EstadoRegistro.ACEPTADO_CON_ERRORES),
        segundos_para_envio=svc.turno(db).segundos,
        ultimo_envio=EnvioRead.model_validate(ultimo, from_attributes=True) if ultimo else None,
        obligacion={k: str(v) for k, v in OBLIGACION.items()},
    )


class DeclaracionRead(BaseModel):
    titulo: str
    apartados: list[dict[str, str]]
    texto: str


@router.get("/declaracion", response_model=DeclaracionRead, dependencies=[Depends(solo_admin)])
def declaracion_responsable():
    """Declaración responsable del productor, accesible desde la propia aplicación."""
    return DeclaracionRead(
        titulo=declaracion.TITULO,
        apartados=[{"titulo": t, "valor": v} for t, v in declaracion.apartados()],
        texto=declaracion.texto(),
    )


@router.get("/registros", response_model=Page[RegistroVerifactuRead], dependencies=[Depends(solo_admin)])
def registros(
    estado: EstadoRegistro | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(RegistroFacturacion)
    if estado:
        stmt = stmt.where(RegistroFacturacion.estado == estado.value)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(RegistroFacturacion.id.desc()).limit(limit).offset(offset)).all()
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("/enviar", response_model=EstadoVerifactu)
def enviar(db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    """Envía ya los pendientes si el control de flujo de la AEAT lo permite."""
    if settings.modo_local_sin_red:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "El envío a la AEAT está deshabilitado en la instalación sin red")
    try:
        envio = svc.enviar_pendientes(db)
    except svc.VerifactuNoDisponible as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    if envio is not None:
        registrar(db, yo, "verifactu", envio.id, "envio_manual", {"estado": envio.estado})
    db.commit()
    return estado(db)


@router.post("/registros/{registro_id}/subsanar", response_model=RegistroVerifactuRead)
def subsanar(registro_id: int, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    r = db.get(RegistroFacturacion, registro_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Registro no encontrado")
    try:
        nuevo = svc.subsanar(db, r)
    except ValueError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, str(e))
    registrar(db, yo, "verifactu", nuevo.id, "subsanacion", {"registro": r.id})
    db.commit()
    db.refresh(nuevo)
    return nuevo


@router.post("/certificado", response_model=EstadoVerifactu)
async def subir_certificado(
    fichero: UploadFile = File(..., description="Certificado .p12 o .pfx"),
    clave: str = Form(""),
    db: Session = Depends(get_db),
    yo: Usuario = Depends(solo_admin),
):
    contenido = await fichero.read()
    if len(contenido) > 100_000:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "El fichero es demasiado grande para ser un certificado")
    try:
        info = certificado.leer(contenido, clave)
    except certificado.CertificadoNoValido as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    conf = obtener_configuracion(db)
    conf.verifactu_certificado = certificado.cifrar(contenido)
    conf.verifactu_certificado_clave = certificado.cifrar(clave.encode())
    conf.verifactu_certificado_titular = info.titular
    conf.verifactu_certificado_nif = info.nif
    conf.verifactu_certificado_caduca = info.caduca
    registrar(db, yo, "configuracion", 1, "certificado", {"titular": info.titular, "nif": info.nif, "caduca": str(info.caduca)})
    db.commit()
    return estado(db)


@router.delete("/certificado", response_model=EstadoVerifactu)
def quitar_certificado(db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    conf = obtener_configuracion(db)
    if svc.vigente(conf):
        raise HTTPException(status.HTTP_409_CONFLICT, "Verifactu está activo: no se puede quitar el certificado")
    conf.verifactu_certificado = conf.verifactu_certificado_clave = None
    conf.verifactu_certificado_titular = conf.verifactu_certificado_nif = None
    conf.verifactu_certificado_caduca = None
    registrar(db, yo, "configuracion", 1, "quitar_certificado")
    db.commit()
    return estado(db)
