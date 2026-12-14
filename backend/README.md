# Backend – API del taller (FastAPI + PostgreSQL)

## Arranque rápido con Docker

Desde PowerShell, en la raíz del repositorio:

```powershell
.\packaging\windows\crear-config.ps1
docker compose up -d --build
# Documentación interactiva en http://127.0.0.1:8000/docs
```

## Desarrollo local (sin contenedor para la API)

Prepara una base PostgreSQL local separada. Compose mantiene su PostgreSQL en la
red privada de Docker. En `backend/.env` configura `DATABASE_URL` con las credenciales
de tu base local y una `SECRET_KEY` aleatoria propia.

```powershell
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
# Crea y configura backend/.env a partir de .env.example antes de continuar.
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.cli crear-usuario admin "Nombre del administrador"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1
```

Con Docker: `docker compose exec api python -m app.cli crear-usuario admin "Nombre"`.

## Migraciones (Alembic)

Tras cambiar un modelo en `app/models/`:

```bash
alembic revision --autogenerate -m "descripcion del cambio"
alembic upgrade head
```

Revisa siempre el fichero generado en `alembic/versions/` antes de subirlo.

## Tests

Se ejecutan desde la raíz contra `taller_test`, que Compose crea al inicializar
PostgreSQL. La suite recrea su esquema y vacía las tablas de esa base:

```powershell
docker compose run --rm --build -v "${PWD}\backend:/app:ro" api sh scripts/test-docker.sh
```

## Modelo de datos

El análisis funcional completo (módulos, fases y marco legal) está en el documento
«ERP Taller Electromecánica Luis: análisis funcional».

| Área | Tablas |
|---|---|
| Sistema | `usuarios`, `empleados`, `configuracion_taller` (fila única), `ejercicios`, `series`, `auditoria` |
| Terceros | `clientes` (tipo, condiciones de pago), `consentimientos` (RGPD/LSSI) |
| Vehículos | `vehiculos`, `vehiculo_titulares` (histórico de propietarios), `lecturas_km` |
| Taller | `recepciones` (resguardo de depósito), `presupuestos` + `lineas_presupuesto`, `ordenes_reparacion` + `lineas_orden`, `tareas_orden`, `partes_trabajo` |
| Facturación | `facturas` + `lineas_factura` (el histórico de Access va en la serie `HIST`, `origen = legacy`) |
| Verifactu | `verifactu_registros` (registros encadenados por huella), `verifactu_envios` (cada llamada a la AEAT) |
| Cobros y caja | `cobros`, `caja_sesiones` (apertura y cierre con arqueo), `caja_movimientos` |
| Calendario | `festivos` (nacionales, autonómicos y locales) |

Criterios:

- Los documentos (resguardo, presupuesto, orden, factura) guardan **copia** de los datos de cliente
  y vehículo: no cambian si luego se edita la ficha.
- Importes en `NUMERIC`; el IVA se calcula sobre la suma de bases de cada tipo.
- Numeración correlativa sin huecos por tipo de documento, serie y ejercicio (`series`, con bloqueo de fila).
- Bajas lógicas; nada emitido se borra.

## Reglas del RD 1457/1986 que aplica la API

| Regla | Dónde |
|---|---|
| Resguardo de depósito al dejar el vehículo (art. 14.7) | `POST /recepciones` y su PDF |
| Presupuesto escrito, validez mínima 12 días hábiles (art. 14) | `validez_presupuesto_dias ≥ 12`; caduca solo |
| Sin presupuesto aceptado ni renuncia expresa no se repara (art. 14.2) | La orden no se abre ni pasa a `en_curso` |
| Avería oculta: comunicar en 48 h y esperar conformidad (art. 14.6) | `POST /ordenes/{id}/ampliaciones`; aviso `comunicado_fuera_de_plazo`; no se termina la orden con ampliaciones pendientes |
| Piezas sustituidas al cliente salvo renuncia (art. 9.5) | `renuncia_piezas` en recepción; `piezas_entregadas` al entregar |
| Estancia solo tras 3 días hábiles desde el aviso (art. 15.2) | `dias_estancia_cobrables` en la orden |
| Garantía 3 meses o 2.000 km (art. 16) | Mínimos en `configuracion_taller`; impresa en el presupuesto |

Los días hábiles excluyen sábados y domingos; los festivos aún no se tienen en cuenta.

## Roles

| Rol | Puede |
|---|---|
| `admin` | Usuarios, fichas de empleados, clientes, vehículos, recepción, presupuestos, taller, facturación, caja, empresa e importaciones |
| `empleado` | Consultar las órdenes de sus tareas asignadas, cambiar estado y observaciones de sus tareas y fichar sus horas. La vista omite importes, facturas y datos directos de contacto del cliente |

## Base de datos de ejemplo

Para probar la aplicación sin datos reales:

```bash
python -m app.datos_ejemplo                  # sobre una base vacía
python -m app.datos_ejemplo --vaciar --si    # BORRA lo que haya y carga el ejemplo
```

Carga la configuración del taller (un autónomo de Cantabria, marcada como ejemplo y editable en la pantalla **Empresa**), 6 usuarios con contraseña
`taller2026` (`luis` administrador y `marta`, `antonio`, `jose`, `david`
y `raul` empleados), unos 100 clientes ficticios de Cantabria con NIF válidos (particulares, empresas
y una pequeña flota), unos 110 vehículos con bastidor, ITV, kilómetros y cambios
de titular, unas 3.000 facturas históricas de 5 años en la serie `HIST` y el trabajo en curso:
recepciones, presupuestos en todos los estados, órdenes abiertas, en curso, en espera de
piezas, terminadas (una ya con estancia) y entregadas, ampliaciones por avería oculta y partes
de trabajo. Los datos son siempre los mismos para la misma `--semilla` y `--fecha`.

Con `--sin-historico --exportar-antigua anterior.sqlite` se omiten las facturas y se guarda
el histórico con la estructura de la aplicación Access (`Clientes`, `Facting`, `Contenid`)
para probar el importador desde la pantalla (con una carpeta en vez de `.sqlite` lo exporta
en CSV). `--solo-exportar` genera el fichero sin tocar la base.

## Datos de la empresa

Nada viene predeterminado: cada instalación configura su titular en la pantalla **Empresa**
(solo administrador) o en `PATCH /api/v1/configuracion`: forma jurídica (autónomo o sociedad),
impuesto sobre la renta (IRPF en estimación directa u objetiva, o IS), régimen de IVA,
comunidad autónoma, programa contable (a3 por defecto) y Verifactu, **desactivado** hasta
configurar el certificado. La API rechaza combinaciones incoherentes (sociedad con IRPF,
autónomo con NIF de persona jurídica, IVA simplificado sin módulos, Verifactu sin NIF).
Si el titular pasa de autónomo a sociedad se actualizan estos datos; los documentos ya
emitidos conservan la copia de los datos de entonces.

## Facturación, cobros y caja

- **Ejercicios y series**: un administrador debe abrir cada ejercicio desde la pantalla
  correspondiente o con `POST /api/v1/ejercicios`. La apertura crea las series iniciales;
  se pueden añadir y desactivar otras. Una factura solo se emite si el ejercicio de su fecha
  está abierto y la serie elegida está activa y corresponde a su tipo. Al llegar el 1 de enero
  no se crea el nuevo ejercicio automáticamente.
- **Facturar** una orden terminada o entregada: `POST /api/v1/ordenes/{id}/facturar`. Series
  `F` (completas), `FS` (simplificadas, solo hasta 400 € IVA incluido, art. 4.1 RD 1619/2012) y
  `R` (rectificativas), por ejercicio: `F2026/00001`. La fecha no puede ser futura ni anterior a la
  última de la serie. A una empresa sin NIF no se le emite factura completa.
- **Rectificativas** por diferencias (`POST /api/v1/facturas/{id}/rectificativa`): por el total
  (anula la original) o por un importe. Causa R1–R4 a elegir; R5 automática para simplificadas.
  Si la original tenía importe pendiente, la rectificativa negativa se compensa sola.
  Las facturas históricas (`HIST`) se pueden rectificar, pero nunca se envían a la AEAT.
- **Protección en la base de datos** (disparadores): una factura emitida no se puede borrar ni
  cambiar sus datos fiscales; sus líneas, tampoco. Los registros Verifactu no se pueden alterar.
- **Cobros** (`POST /api/v1/facturas/{id}/cobros`, `DELETE /api/v1/cobros/{id}` para anular): parciales,
  devoluciones en negativo. En efectivo exigen caja abierta y respetan el límite de 1.000 € de la
  Ley 7/2012 (en una factura de 1.000 € o más, la parte en efectivo debe quedar por debajo).
- **Caja** (`/api/v1/caja/...`): una sola sesión abierta; entradas, salidas e ingresos en banco;
  cierre con arqueo (el descuadre exige explicación). La siguiente apertura parte de lo contado.
- **Festivos** (`/api/v1/festivos`): restan días hábiles en la validez de presupuestos y en la
  estancia. `POST /festivos/cargar` carga el calendario oficial predefinido (Cantabria 2027); los
  dos festivos locales se añaden a mano.

## Verifactu

Ver [docs/verifactu.md](../docs/verifactu.md): modalidad, calendario, puesta en marcha,
qué cubre y qué no, y borrador de la declaración responsable.

## Importación desde otra base de datos

En la aplicación: menú **Importar datos** (solo administrador). Desde la línea de órdenes:

```bash
python -m app.importacion "ruta/datos.mdb" --simular --informe informes/importacion
python -m app.importacion "postgresql+psycopg://usuario:clave@servidor/base" --ver-mapeo > mapeo.json
python -m app.importacion "postgresql+psycopg://usuario:clave@servidor/base" --mapeo mapeo.json
```

Orígenes: Access `.mdb/.accdb` (driver de Access en Windows o `mdbtools` en Linux; la imagen
Docker lo incluye), SQLite, CSV sueltos o en `.zip`, y conexión directa por dirección a
PostgreSQL, MySQL/MariaDB (`mysql+pymysql://`), SQL Server (`mssql+pyodbc://`, requiere el driver
ODBC) u Oracle. Solo se hacen lecturas sobre el origen.

Flujo: se abre el origen, se propone automáticamente la correspondencia de tablas y columnas
(clientes, vehículos, cabeceras y líneas de factura; reconoce la aplicación Access anterior),
se ajusta, se **simula** (no graba nada y devuelve el informe) y se importa. Criterios:

- Clientes y vehículos se localizan por NIF, nombre normalizado o matrícula; si ya existen solo
  se completan los campos vacíos, nunca se sobrescriben.
- Las facturas importadas llevan `origen = legacy`: conservan número y fecha, no consumen la
  numeración de la aplicación ni se envían a la AEAT. Sin serie de origen van a `HIST`.
- Es repetible: se sustituyen las facturas importadas antes en las mismas series; una factura
  emitida en la aplicación con la misma serie y número nunca se sobrescribe.
- El IVA de origen puede ser cuota o porcentaje: se toma el que cuadra con el total.
- Informe con contadores, cuadre de base/IVA/total por ejercicio (para compararlo con el
  programa de origen) e incidencias (NIF no válidos, matrículas raras, descuadres...). Cada
  importación real queda en `auditoria`.

`python -m app.migracion.access --mdb ... | --csv ...` sigue funcionando como atajo con la
plantilla de la aplicación anterior.

## Copias de seguridad

```bash
./scripts/backup.sh               # vuelca la base a backups/taller-AAAAMMDD-HHMM.dump
```

Prográmalo a diario (cron o el Programador de tareas de Windows) y copia la carpeta fuera del taller.
Restauración: `pg_restore -d taller --clean backups/<fichero>.dump`.

## Endpoints principales

Lista interactiva en `http://127.0.0.1:8000/docs` durante el desarrollo. El cliente obtiene
el token *Bearer* en `POST /api/v1/auth/login` con el formulario `username`/`password`.
Las demás rutas de `/api/v1` requieren sesión y aplican los permisos del rol.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado de la API y la base de datos |
| POST | `/api/v1/auth/login` · GET `/api/v1/auth/me` | Sesión |
| GET/POST/PATCH | `/api/v1/usuarios`, `/api/v1/empleados`, `/api/v1/configuracion` | Administración |
| GET/POST/PATCH/DELETE | `/api/v1/clientes[/{id}]`, `/{id}/consentimientos` | Clientes |
| GET/POST/PATCH | `/api/v1/vehiculos[/{id}]`, GET `/{id}/historial` | Vehículos e historial completo |
| GET/POST/PATCH | `/api/v1/recepciones[/{id}]`, POST `/{id}/firmar`, `/{id}/salida`, GET `/{id}/pdf` | Recepción y resguardo |
| GET/POST/PATCH | `/api/v1/presupuestos[/{id}]`, POST `/{id}/enviar`, `/{id}/aceptar`, `/{id}/rechazar`, GET `/{id}/pdf` | Presupuestos |
| GET/POST/PATCH | `/api/v1/ordenes[/{id}]`, POST `/{id}/estado`, `/{id}/aviso-recogida`, `/{id}/entregar` | Órdenes de reparación |
| POST/DELETE | `/api/v1/ordenes/{id}/lineas[/{linea}]`, POST `/{id}/ampliaciones` | Conceptos y averías ocultas |
| POST/PATCH | `/api/v1/ordenes/{id}/tareas[/{t}]`, POST `/{t}/partes`, `/{t}/partes/{p}/cerrar` | Tareas y partes de trabajo |
| GET | `/api/v1/ordenes/{id}/pdf?precios=` | Hoja de trabajo (sin precios) o copia de oficina |
| GET/POST/PATCH | `/api/v1/ejercicios`, `/{anio}/abrir`, `/{anio}/cerrar`, `/{anio}/series` | Ejercicios fiscales y sus series |
| GET | `/api/v1/facturas[/{id}]`, `/{id}/pdf` · `?cobro=pendiente` | Facturas (incluido el histórico) |
| POST | `/api/v1/ordenes/{id}/facturar`, `/api/v1/facturas/{id}/rectificativa` | Emisión y rectificación |
| POST/GET/DELETE | `/api/v1/facturas/{id}/cobros`, `/api/v1/cobros[/{id}]` | Cobros |
| GET/POST | `/api/v1/caja/actual`, `/abrir`, `/movimientos`, `/cerrar`, `/sesiones` | Caja |
| GET/POST/DELETE | `/api/v1/verifactu/estado`, `/registros`, `/enviar`, `/registros/{id}/subsanar`, `/certificado` | Verifactu |
| GET/POST/DELETE | `/api/v1/festivos`, `/festivos/cargar` | Calendario de festivos |
| POST/GET/DELETE | `/api/v1/importacion/origenes/...`, POST `/{id}/importar` | Importación desde otra base de datos (administrador) |
