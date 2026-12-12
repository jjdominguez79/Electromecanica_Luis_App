from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    clientes,
    facturas,
    health,
    importacion,
    ordenes,
    presupuestos,
    recepciones,
    sistema,
    vehiculos,
)
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
for router in (
    sistema.auth_router,
    sistema.router,
    clientes.router,
    vehiculos.router,
    recepciones.router,
    presupuestos.router,
    ordenes.router,
    facturas.router,
    importacion.router,
):
    app.include_router(router, prefix="/api/v1")
