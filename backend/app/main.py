from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    caja,
    clientes,
    ejercicios,
    facturas,
    festivos,
    health,
    importacion,
    ordenes,
    presupuestos,
    recepciones,
    sistema,
    vehiculos,
    verifactu,
)
from app.core.config import settings
from app.db.session import SessionLocal
from app.verifactu.servicio import Trabajador


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    trabajador = None
    if settings.verifactu_envio_automatico and not settings.modo_local_sin_red:
        trabajador = Trabajador(SessionLocal)
        trabajador.iniciar()
    yield
    if trabajador:
        trabajador.parar()


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    lifespan=ciclo_de_vida,
    openapi_url="/openapi.json" if settings.api_docs else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health.router)
for router in (
    sistema.auth_router,
    sistema.router,
    ejercicios.router,
    clientes.router,
    vehiculos.router,
    recepciones.router,
    presupuestos.router,
    ordenes.router,
    facturas.router,
    facturas.router_cobros,
    caja.router,
    verifactu.router,
    festivos.router,
    importacion.router,
):
    app.include_router(router, prefix="/api/v1")
