"""Declaración responsable del sistema informático de facturación.

Contenido mínimo del art. 15 de la Orden HAC/1177/2024 (desarrollo del art. 13
del RD 1007/2023). Debe estar disponible en el propio sistema y en cada versión;
si cambia la versión, la declaración se actualiza con ella.
"""

from app.verifactu import (
    FECHA_DECLARACION,
    ID_SISTEMA,
    LUGAR_DECLARACION,
    NOMBRE_SISTEMA,
    PRODUCTOR_DOMICILIO,
    PRODUCTOR_NIF,
    PRODUCTOR_NOMBRE,
    VERSION_SISTEMA,
)

TITULO = "Declaración responsable del sistema informático de facturación"


def apartados() -> list[tuple[str, str]]:
    return [
        ("Nombre del sistema informático", NOMBRE_SISTEMA),
        ("Código identificador", ID_SISTEMA),
        ("Versión", VERSION_SISTEMA),
        (
            "Componentes y funcionalidades",
            "Aplicación servidor (Python/FastAPI con base de datos PostgreSQL) y aplicación cliente "
            "(Flutter), instaladas en los equipos del usuario. Gestiona la recepción de vehículos, "
            "presupuestos y órdenes de reparación, la expedición de facturas completas, simplificadas "
            "y rectificativas, los cobros y la caja, y genera y remite a la AEAT los registros de "
            "facturación encadenados con su huella.",
        ),
        (
            "Tipo de uso",
            "Exclusivamente como sistema de emisión de facturas verificables (VERI*FACTU): "
            "remite a la AEAT todos los registros de facturación que genera.",
        ),
        ("Varios obligados tributarios", "No: cada instalación da servicio a un único obligado tributario."),
        (
            "Firma de los registros",
            "No aplica: al remitirse a la AEAT, los registros no requieren firma electrónica.",
        ),
        ("Productor", f"{PRODUCTOR_NOMBRE}, NIF {PRODUCTOR_NIF}"),
        ("Dirección de contacto del productor", PRODUCTOR_DOMICILIO),
        (
            "Declaración",
            f"{PRODUCTOR_NOMBRE} declara, bajo su responsabilidad, que el sistema informático "
            f"{NOMBRE_SISTEMA}, en la versión indicada, cumple lo dispuesto en el artículo 29.2.j) "
            "de la Ley 58/2003, de 17 de diciembre, General Tributaria, en el Reglamento que "
            "establece los requisitos que deben adoptar los sistemas y programas informáticos o "
            "electrónicos que soporten los procesos de facturación de empresarios y profesionales, "
            "aprobado por el Real Decreto 1007/2023, de 5 de diciembre, en la Orden HAC/1177/2024, "
            "de 17 de octubre, y en el resto de la normativa que los desarrolla.",
        ),
        ("Lugar y fecha de suscripción", f"{LUGAR_DECLARACION}, {FECHA_DECLARACION}"),
    ]


def texto() -> str:
    """La declaración en Markdown, para mostrarla en la aplicación o imprimirla."""
    lineas = [f"# {TITULO}", ""]
    for titulo, valor in apartados():
        lineas += [f"**{titulo}.** {valor}", ""]
    return "\n".join(lineas).rstrip() + "\n"
