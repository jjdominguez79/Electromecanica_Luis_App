from app.models.cliente import Cliente, ComunicacionCliente, Consentimiento
from app.models.cobros import Cobro, MovimientoCaja, SesionCaja
from app.models.factura import Factura, LineaFactura
from app.models.sistema import Auditoria, ConfiguracionTaller, Ejercicio, Empleado, Festivo, Serie, Usuario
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
from app.models.verifactu import EnvioVerifactu, RegistroFacturacion

__all__ = [
    "Auditoria",
    "Cliente",
    "ComunicacionCliente",
    "Cobro",
    "ConfiguracionTaller",
    "Consentimiento",
    "Ejercicio",
    "Empleado",
    "EnvioVerifactu",
    "Factura",
    "Festivo",
    "LecturaKm",
    "LineaFactura",
    "LineaOrden",
    "LineaPresupuesto",
    "MovimientoCaja",
    "OrdenReparacion",
    "ParteTrabajo",
    "Presupuesto",
    "Recepcion",
    "RegistroFacturacion",
    "Serie",
    "SesionCaja",
    "TareaOrden",
    "Usuario",
    "Vehiculo",
    "VehiculoTitular",
]
