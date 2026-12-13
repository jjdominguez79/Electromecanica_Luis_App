from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import solo_admin
from app.db.session import get_db
from app.models import SesionCaja, Usuario
from app.schemas.factura import (
    AbrirCajaIn,
    CerrarCajaIn,
    MovimientoCajaIn,
    SesionCajaRead,
    SesionCajaResumen,
)
from app.services import cobros as svc
from app.services.auditoria import registrar

router = APIRouter(prefix="/caja", tags=["cobros y caja"], dependencies=[Depends(solo_admin)])


def _read(db: Session, sesion: SesionCaja) -> SesionCajaRead:
    db.expire_all()
    sesion = db.scalar(select(SesionCaja).options(selectinload(SesionCaja.movimientos)).where(SesionCaja.id == sesion.id))
    return SesionCajaRead.model_validate(sesion, from_attributes=True).model_copy(
        update={"resumen_medios": svc.resumen_medios(db, sesion)}
    )


@router.get("/actual", response_model=SesionCajaRead | None)
def caja_actual(db: Session = Depends(get_db)):
    sesion = svc.caja_abierta(db)
    return _read(db, sesion) if sesion else None


@router.post("/abrir", response_model=SesionCajaRead, status_code=status.HTTP_201_CREATED)
def abrir(datos: AbrirCajaIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    sesion = svc.abrir_caja(db, datos.saldo_inicial, yo)
    registrar(db, yo, "caja", sesion.id, "apertura", {"saldo_inicial": str(sesion.saldo_inicial)})
    db.commit()
    return _read(db, sesion)


@router.post("/movimientos", response_model=SesionCajaRead, status_code=status.HTTP_201_CREATED)
def movimiento(datos: MovimientoCajaIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    m = svc.movimiento_manual(db, datos.tipo, datos.concepto, datos.importe, yo)
    db.commit()
    return _read(db, m.sesion)


@router.post("/cerrar", response_model=SesionCajaRead)
def cerrar(datos: CerrarCajaIn, db: Session = Depends(get_db), yo: Usuario = Depends(solo_admin)):
    sesion = svc.cerrar_caja(db, datos.saldo_contado, datos.observaciones, yo)
    registrar(db, yo, "caja", sesion.id, "cierre", {"contado": str(sesion.saldo_contado), "descuadre": str(sesion.descuadre)})
    db.commit()
    return _read(db, sesion)


@router.get("/sesiones", response_model=list[SesionCajaResumen])
def sesiones(limit: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    return db.scalars(
        select(SesionCaja).options(selectinload(SesionCaja.movimientos)).order_by(SesionCaja.id.desc()).limit(limit)
    ).all()


@router.get("/sesiones/{sesion_id}", response_model=SesionCajaRead)
def sesion(sesion_id: int, db: Session = Depends(get_db)):
    s = db.get(SesionCaja, sesion_id)
    if s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sesión de caja no encontrada")
    return _read(db, s)
