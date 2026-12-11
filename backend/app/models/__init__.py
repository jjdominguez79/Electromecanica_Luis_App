from app.models.cliente import Cliente, Consentimiento
from app.models.factura import Factura, LineaFactura
from app.models.sistema import Auditoria, ConfiguracionTaller, Empleado, Serie, Usuario
from app.models.taller import (
    LineaOrden,
    LineaPresupuesto,
    OrdenReparacion,
    ParteTrabajo,
    Presupuesto,
    Recepcion,
    TareaOrden,
)
from app.models.vehiculo import LecturaKm, Vehiculo, VehiculoTitular

__all__ = [
    "Auditoria",
    "Cliente",
    "ConfiguracionTaller",
    "Consentimiento",
    "Empleado",
    "Factura",
    "LecturaKm",
    "LineaFactura",
    "LineaOrden",
    "LineaPresupuesto",
    "OrdenReparacion",
    "ParteTrabajo",
    "Presupuesto",
    "Recepcion",
    "Serie",
    "TareaOrden",
    "Usuario",
    "Vehiculo",
    "VehiculoTitular",
]
