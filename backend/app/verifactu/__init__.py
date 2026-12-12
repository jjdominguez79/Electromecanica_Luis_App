"""Sistema Verifactu (RD 1007/2023, Orden HAC/1177/2024), modalidad de remisión a la AEAT.

- ``huella``: cálculo de la huella (SHA-256) y encadenamiento.
- ``xml``: construcción y validación (XSD oficial) del XML de los registros.
- ``qr``: URL de cotejo y código QR de la factura.
- ``certificado``: carga y custodia cifrada del certificado electrónico.
- ``cliente``: llamada SOAP al servicio web de la AEAT.
- ``servicio``: reglas de la aplicación (generar, encadenar, enviar, subsanar).

Los esquemas XSD de ``esquemas/`` son los publicados por la AEAT y sirven para
validar cada registro antes de guardarlo.
"""

NOMBRE_SISTEMA = "Taller ERP"  # máx. 30 caracteres
ID_SISTEMA = "TE"  # máx. 2 caracteres
VERSION_SISTEMA = "0.3.0"
