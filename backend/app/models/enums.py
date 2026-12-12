"""Valores cerrados del dominio. Se guardan como texto en la base de datos
(más fácil de leer en consultas y de ampliar con migraciones sencillas)."""

from enum import StrEnum


class Rol(StrEnum):
    GERENTE = "gerente"
    RECEPCION = "recepcion"
    JEFE_TALLER = "jefe_taller"
    MECANICO = "mecanico"


class TipoCliente(StrEnum):
    PARTICULAR = "particular"
    EMPRESA = "empresa"
    FLOTA = "flota"
    ASEGURADORA = "aseguradora"
    RENTING = "renting"


class TipoLinea(StrEnum):
    MANO_OBRA = "mano_obra"
    RECAMBIO = "recambio"
    OTROS = "otros"


class TipoDocumento(StrEnum):
    """Tipos de documento con numeración propia (tabla series)."""

    RESGUARDO = "resguardo"
    PRESUPUESTO = "presupuesto"
    ORDEN = "orden"
    FACTURA = "factura"
    FACTURA_SIMPLIFICADA = "factura_simplificada"
    FACTURA_RECTIFICATIVA = "factura_rectificativa"
    HISTORICA = "historica"


class FinalidadDeposito(StrEnum):
    PRESUPUESTO = "presupuesto"
    REPARACION = "reparacion"


class EstadoRecepcion(StrEnum):
    ABIERTA = "abierta"  # vehículo en el taller
    CERRADA = "cerrada"  # vehículo entregado o devuelto


class TipoPresupuesto(StrEnum):
    INICIAL = "inicial"
    AMPLIACION = "ampliacion"  # avería oculta (RD 1457/1986 art. 14.6)


class EstadoPresupuesto(StrEnum):
    BORRADOR = "borrador"
    ENVIADO = "enviado"
    ACEPTADO = "aceptado"
    RECHAZADO = "rechazado"
    CADUCADO = "caducado"


class EstadoOrden(StrEnum):
    ABIERTA = "abierta"
    ESPERA_PIEZAS = "espera_piezas"
    EN_CURSO = "en_curso"
    TERMINADA = "terminada"
    ENTREGADA = "entregada"
    FACTURADA = "facturada"
    ANULADA = "anulada"


class EstadoTarea(StrEnum):
    PENDIENTE = "pendiente"
    EN_CURSO = "en_curso"
    TERMINADA = "terminada"


class TipoFactura(StrEnum):
    ORDINARIA = "ordinaria"
    SIMPLIFICADA = "simplificada"
    RECTIFICATIVA = "rectificativa"


class EstadoFactura(StrEnum):
    BORRADOR = "borrador"
    EMITIDA = "emitida"
    ANULADA = "anulada"  # anulada mediante rectificativa; nunca se borra


class FormaJuridica(StrEnum):
    AUTONOMO = "autonomo"  # persona física
    SOCIEDAD = "sociedad"  # SL, SA...


class RegimenIva(StrEnum):
    GENERAL = "general"
    SIMPLIFICADO = "simplificado"  # módulos (epígrafe IAE 691.1)


class TributacionRenta(StrEnum):
    IRPF_DIRECTA = "irpf_directa"  # estimación directa (normal o simplificada)
    IRPF_OBJETIVA = "irpf_objetiva"  # módulos
    IS = "impuesto_sociedades"


class ProgramaContable(StrEnum):
    A3 = "a3"
    CONTASOL = "contasol"
    OTRO = "otro"
    NINGUNO = "ninguno"
