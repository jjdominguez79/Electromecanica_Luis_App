# Backend – API del taller (FastAPI + PostgreSQL)

## Arranque rápido con Docker

Desde la raíz del repositorio:

```bash
docker compose up -d          # PostgreSQL + API
# Documentación interactiva: http://localhost:8000/docs
```

## Desarrollo local (sin contenedor para la API)

```bash
docker compose up -d db       # solo PostgreSQL
cd backend
python -m venv .venv
source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head          # crea las tablas
python -m app.cli crear-usuario admin "Nombre del gerente"   # primer usuario (pide contraseña)
uvicorn app.main:app --reload
```

Con Docker: `docker compose exec api python -m app.cli crear-usuario admin "Nombre"`.

En producción define `SECRET_KEY` con una cadena aleatoria larga (ver `.env.example`).

## Migraciones (Alembic)

Tras cambiar un modelo en `app/models/`:

```bash
alembic revision --autogenerate -m "descripcion del cambio"
alembic upgrade head
```

Revisa siempre el fichero generado en `alembic/versions/` antes de subirlo.

## Tests

Se ejecutan contra un PostgreSQL real (la base `taller_test`, que crea el docker-compose):

```bash
pytest
```

## Modelo de datos

El análisis funcional completo (módulos, fases y marco legal) está en el documento
«ERP Taller Electromecánica Luis: análisis funcional».

| Área | Tablas |
|---|---|
| Sistema | `usuarios`, `empleados`, `configuracion_taller` (fila única), `series`, `auditoria` |
| Terceros | `clientes` (tipo, condiciones de pago), `consentimientos` (RGPD/LSSI) |
| Vehículos | `vehiculos`, `vehiculo_titulares` (histórico de propietarios), `lecturas_km` |
| Taller | `recepciones` (resguardo de depósito), `presupuestos` + `lineas_presupuesto`, `ordenes_reparacion` + `lineas_orden`, `tareas_orden`, `partes_trabajo` |
| Facturación | `facturas` + `lineas_factura` (el histórico de Access va en la serie `HIST`, `origen = legacy`) |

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
| `gerente` | Todo, incluidos usuarios y datos del taller |
| `recepcion` | Clientes, vehículos, recepciones, presupuestos, órdenes, entregas, facturas |
| `jefe_taller` | Órdenes, tareas y ampliaciones |
| `mecanico` | Ver órdenes **sin precios**, cambiar el estado de sus tareas e imputar sus horas |

## Migración del histórico de Access

```bash
# Primero en simulación, para revisar el informe de incidencias:
python -m app.migracion.access --mdb "ruta/datos.mdb" --informe informes/migracion --simular
# Carga definitiva (repetible: sustituye la carga anterior):
python -m app.migracion.access --mdb "ruta/datos.mdb" --informe informes/migracion
```

Lee el `.mdb` con el driver de Access (Windows) o `mdb-export` (Linux, paquete `mdbtools`),
o bien CSV exportados (`--csv carpeta`). El informe incluye el cuadre de facturas, bases,
IVA y totales por ejercicio para compararlo con Access.

## Copias de seguridad

```bash
./scripts/backup.sh               # vuelca la base a backups/taller-AAAAMMDD-HHMM.dump
```

Prográmalo a diario (cron o el Programador de tareas de Windows) y copia la carpeta fuera del taller.
Restauración: `pg_restore -d taller --clean backups/<fichero>.dump`.

## Endpoints principales

Lista completa e interactiva en `http://localhost:8000/docs`. Todas las rutas `/api/v1` exigen
sesión (`POST /api/v1/auth/login`, formulario `username`/`password`, devuelve un token *Bearer*).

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
| GET | `/api/v1/facturas[/{id}]` | Facturas (incluido el histórico) |
