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

# Productor del sistema informático: quien lo desarrolla y suscribe la declaración
# responsable (art. 13 RD 1007/2023 y art. 15 Orden HAC/1177/2024). Es un dato del
# software, igual en todas las instalaciones; no lo configura cada taller.
PRODUCTOR_NOMBRE = "ASESORIA GESTINEM SL"
PRODUCTOR_NIF = "B16916967"
PRODUCTOR_DOMICILIO = "Calle Atilano Rodríguez 4, entresuelo 7, 39002 Santander (Cantabria)"
LUGAR_DECLARACION = "Santander"
FECHA_DECLARACION = "13 de diciembre de 2026"
