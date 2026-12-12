from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.api.deps import solo_gerente, usuario_actual
from app.db.session import get_db
from app.models import Festivo
from app.models.enums import AmbitoFestivo
from app.services.calendario import CALENDARIOS

router = APIRouter(prefix="/festivos", tags=["calendario"])


class FestivoIn(BaseModel):
    fecha: date
    descripcion: str = Field(min_length=1, max_length=120)
    ambito: AmbitoFestivo = AmbitoFestivo.LOCAL


class FestivoRead(FestivoIn):
    model_config = ConfigDict(from_attributes=True)

    id: int


class CargarIn(BaseModel):
    comunidad: str
    anio: int


@router.get("", response_model=list[FestivoRead], dependencies=[Depends(usuario_actual)])
def listar(anio: int | None = Query(None), db: Session = Depends(get_db)):
    stmt = select(Festivo).order_by(Festivo.fecha)
    if anio:
        stmt = stmt.where(Festivo.fecha >= date(anio, 1, 1), Festivo.fecha <= date(anio, 12, 31))
    return db.scalars(stmt).all()


@router.get("/predefinidos", dependencies=[Depends(usuario_actual)])
def predefinidos() -> list[dict]:
    return [{"comunidad": c, "anio": a} for c, a in sorted(CALENDARIOS)]


@router.post("", response_model=FestivoRead, status_code=status.HTTP_201_CREATED, dependencies=[Depends(solo_gerente)])
def crear(datos: FestivoIn, db: Session = Depends(get_db)):
    if db.scalar(select(Festivo.id).where(Festivo.fecha == datos.fecha)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Esa fecha ya es festivo")
    f = Festivo(fecha=datos.fecha, descripcion=datos.descripcion, ambito=datos.ambito.value)
    db.add(f)
    db.commit()
    db.refresh(f)
    return f


@router.post("/cargar", response_model=list[FestivoRead], dependencies=[Depends(solo_gerente)])
def cargar(datos: CargarIn, db: Session = Depends(get_db)):
    """Carga el calendario oficial de una comunidad y año (no pisa festivos ya dados de alta)."""
    lista = CALENDARIOS.get((datos.comunidad, datos.anio))
    if lista is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay calendario predefinido para esa comunidad y año")
    for fecha, descripcion, ambito in lista:
        db.execute(
            insert(Festivo)
            .values(fecha=date.fromisoformat(fecha), descripcion=descripcion, ambito=ambito)
            .on_conflict_do_nothing(index_elements=["fecha"])
        )
    db.commit()
    return listar(datos.anio, db)


@router.delete("/{festivo_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(solo_gerente)])
def borrar(festivo_id: int, db: Session = Depends(get_db)):
    f = db.get(Festivo, festivo_id)
    if f is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Festivo no encontrado")
    db.delete(f)
    db.commit()
