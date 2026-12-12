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
    RECTIFICADA = "rectificada"  # tiene rectificativas parciales
    ANULADA = "anulada"  # anulada mediante rectificativa por el total; nunca se borra


class CausaRectificacion(StrEnum):
    """Tipo de factura rectificativa de Verifactu (L2 de SuministroInformacion.xsd)."""

    R1 = "R1"  # error fundado en derecho y art. 80 Uno, Dos y Seis LIVA
    R2 = "R2"  # art. 80 Tres LIVA (concurso del destinatario)
    R3 = "R3"  # art. 80 Cuatro LIVA (créditos incobrables)
    R4 = "R4"  # resto de causas
    R5 = "R5"  # rectificativa de factura simplificada


class EstadoCobro(StrEnum):
    PENDIENTE = "pendiente"
    PARCIAL = "parcial"
    COBRADA = "cobrada"
    NO_APLICA = "no_aplica"  # facturas históricas importadas


class MedioPago(StrEnum):
    EFECTIVO = "efectivo"
    TARJETA = "tarjeta"
    TRANSFERENCIA = "transferencia"
    BIZUM = "bizum"
    DOMICILIACION = "domiciliacion"
    COMPENSACION = "compensacion"  # cruce con una rectificativa


class TipoMovimientoCaja(StrEnum):
    COBRO = "cobro"
    ANULACION_COBRO = "anulacion_cobro"
    ENTRADA = "entrada"
    SALIDA = "salida"
    RETIRADA = "retirada"  # ingreso en banco


class AmbitoFestivo(StrEnum):
    NACIONAL = "nacional"
    AUTONOMICO = "autonomico"
    LOCAL = "local"


class EntornoVerifactu(StrEnum):
    PRUEBAS = "pruebas"
    PRODUCCION = "produccion"


class EstadoRegistro(StrEnum):
    """Estado del registro de facturación ante la AEAT."""

    PENDIENTE = "pendiente"
    CORRECTO = "correcto"
    ACEPTADO_CON_ERRORES = "aceptado_con_errores"
    INCORRECTO = "incorrecto"
    SUBSANADO = "subsanado"  # rechazado y sustituido por un registro de subsanación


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
