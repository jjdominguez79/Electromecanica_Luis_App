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
uvicorn app.main:app --reload
```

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

## Modelo de datos inicial

| Tabla | Contenido | Origen en Access |
|---|---|---|
| `clientes` | Ficha de cliente (nombre, NIF, dirección, contacto) | `Clientes` |
| `vehiculos` | Vehículos por matrícula (normalizada: `1234ABC`) | `Facting.MATRICULA` |
| `facturas` | Cabecera: serie, número, fecha, copia de datos del cliente, base, IVA, total | `Facting` |
| `lineas_factura` | Conceptos de cada factura | `Contenid` |

Notas de criterio:

- La factura guarda una **copia** del nombre, NIF y dirección del destinatario y de la matrícula,
  porque una factura emitida no debe cambiar si luego se edita la ficha del cliente.
- Los importes son `NUMERIC(12,2)` (nunca coma flotante).
- `facturas.origen` distingue lo emitido en la nueva app (`app`) de lo migrado desde Access (`legacy`).
- Numeración única por `(serie, numero)`.
- Borrar un cliente es una baja lógica (`activo = false`); sus facturas se conservan.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado de la API y la base de datos |
| GET/POST | `/api/v1/clientes` | Listado (búsqueda `q` por nombre o NIF) y alta |
| GET/PATCH/DELETE | `/api/v1/clientes/{id}` | Ficha, modificación y baja |
| GET/POST | `/api/v1/vehiculos` | Listado (búsqueda por `matricula`, `cliente_id`) y alta |
| GET/PATCH | `/api/v1/vehiculos/{id}` | Ficha y modificación |
| GET | `/api/v1/facturas` | Listado con filtros `cliente`, `numero`, `matricula`, `desde`, `hasta` |
| GET | `/api/v1/facturas/{id}` | Factura con sus líneas |
