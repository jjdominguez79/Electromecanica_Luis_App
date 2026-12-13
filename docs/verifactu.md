# Verifactu en la aplicación del taller

## Marco normativo y calendario (revisado el 12/12/2026)

- Art. 29.2.j) LGT, RD 1007/2023 (Reglamento de requisitos de los sistemas informáticos de
  facturación, RRSIF) y Orden HAC/1177/2024 (especificaciones técnicas).
- **RDL 43/2026** (BOE de 25/11/2026) aplaza la obligación de usar sistemas adaptados al
  **6 de octubre de 2028**, tanto para contribuyentes del Impuesto sobre Sociedades como para el
  resto (autónomos). A la fecha de esta revisión está **pendiente de convalidación** en el
  Congreso (plazo de 30 días desde su publicación). Si no se convalidara, volverían las fechas
  anteriores: **1/1/2027** para sociedades y **1/7/2027** para el resto. Conviene comprobarlo
  antes de fin de año.
- Los productores de software siguen obligados desde el 29/7/2025.

## Qué hace la aplicación

- Funciona **solo en modalidad VERI\*FACTU** (remisión a la AEAT). No implementa la modalidad
  «No VERI\*FACTU» (firma XAdES de cada registro y registro de eventos). Por tanto, cuando la
  obligación entre en vigor, Verifactu debe estar activado.
- **Desactivado por defecto.** Mientras lo está, las facturas se emiten sin registro, como hasta
  ahora. Al activarlo, la cadena de registros empieza con «PrimerRegistro».
- Cada factura emitida (F1 completa, F2 simplificada, R1–R5 rectificativa por diferencias)
  genera en la misma transacción su **registro de alta**, con la huella SHA-256 encadenada con el
  anterior. El XML se valida contra los **XSD oficiales de la AEAT** (`backend/app/verifactu/esquemas`);
  si no los cumple, la factura no se emite. La huella está comprobada con los casos de ejemplo
  publicados por la AEAT.
- Los registros y las facturas emitidas **no se pueden alterar ni borrar** (disparadores en
  PostgreSQL).
- La factura (PDF) lleva el **QR tributario** (35 mm, nivel M) con el texto «QR tributario:» y
  la leyenda «VERI\*FACTU».
- Un hilo del servidor **envía los pendientes** en lotes de hasta 1.000, respetando el
  `TiempoEsperaEnvio` que devuelve la AEAT (60 s al principio). Si no hay conexión, los
  registros quedan pendientes y se reintentan. También se puede forzar desde Empresa.
- Respuesta de la AEAT por registro: correcto, aceptado con errores o rechazado. Los
  rechazados y los aceptados con errores se pueden **subsanar** (nuevo registro con
  `Subsanacion=S` y, si fue rechazado, `RechazoPrevio=X`). Un duplicado (error 3000) se da
  por bueno.
- **Baja voluntaria:** quien remite debe seguir al menos hasta el final del año natural. Si
  ya se ha enviado algo en el año, la baja queda programada para el 31/12 y se comunica en la
  cabecera (`RemisionVoluntaria/FechaFinVeriFactu`).
- Las facturas de la serie **HIST** (importadas) nunca se envían.
- Una **cadena por entorno**: lo enviado al entorno de pruebas no se encadena con producción.

## Puesta en marcha

1. **Empresa → Titular**: razón social y NIF correctos (deben coincidir con el censo de la AEAT).
2. **Certificado**: subir el `.p12`/`.pfx` del titular (persona física, o representante de la
   sociedad) o de quien actúe en su nombre. Si el NIF del certificado no es el del titular, la
   app lo envía como **Representante**: debe existir apoderamiento en el registro de
   apoderamientos de la AEAT para este trámite o actuar como colaborador social. El
   certificado y su contraseña se guardan cifrados con una clave derivada de `SECRET_KEY`.
3. **Sistema informático**: número de instalación. El **productor** es fijo en el código
   (`app/verifactu/__init__.py`): ASESORIA GESTINEM SL, NIF B16916967.
4. Entorno **Pruebas**: activar, emitir alguna factura de prueba y comprobar que se registra.
   Las facturas emitidas en pruebas **no quedan registradas** en la AEAT real.
5. Desactivar, pasar a **Producción** y activar. Desde ese momento, cada factura real se envía.

## Pendiente (fuera de este alcance)

- Registros de **anulación** (para facturas expedidas por error; la corrección ordinaria es la
  rectificativa).
- Consulta de registros enviados (servicio `ConsultaFactuSistemaFacturacion`) y remisión por
  requerimiento.
- Facturas con destinatario extranjero sin NIF español (`IDOtro`), recargo de equivalencia,
  operaciones exentas e inversión del sujeto pasivo: ahora un tipo 0 % se informa como no sujeto
  (N1), pensado para suplidos.
- Certificados de sello de empresa (otro endpoint de la AEAT).

## Declaración responsable (RD 1007/2023, art. 13; Orden HAC/1177/2024, art. 15)

La suscribe el productor, **ASESORIA GESTINEM SL** (NIF B16916967, Calle Atilano Rodríguez 4,
entresuelo 7, 39002 Santander, Cantabria). Su texto se genera en
`app/verifactu/declaracion.py` a partir de las constantes de `app/verifactu/__init__.py`, se
sirve en `GET /api/v1/verifactu/declaracion` y se consulta en **Empresa → Verifactu →
Declaración responsable**.

Va ligada a la versión: al publicar una versión nueva hay que actualizar `VERSION_SISTEMA` y,
con ella, `FECHA_DECLARACION`. Contenido:

- Nombre del sistema (*Taller ERP*), código identificador (*TE*) y versión.
- Componentes y funcionalidades.
- Uso exclusivo como VERI\*FACTU (`TipoUsoPosibleSoloVerifactu = S`) y un único obligado
  tributario por instalación (`TipoUsoPosibleMultiOT = N`). Sin firma de registros, por
  remitirse a la AEAT.
- Productor, NIF y dirección postal de contacto.
- Manifestación de cumplimiento del art. 29.2.j) LGT, el RD 1007/2023 y la Orden HAC/1177/2024.
- Lugar y fecha de suscripción.
