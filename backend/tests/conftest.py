"""Los tests se ejecutan contra un PostgreSQL real.

Define TEST_DATABASE_URL (por defecto la base taller_test del docker-compose).
El esquema se crea con las migraciones de Alembic, así que los tests también
comprueban que las migraciones funcionan.
"""

import os

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://taller:taller@localhost:5432/taller_test"
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="session", autouse=True)
def _migrar():
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def _limpiar():
    yield
    with engine.begin() as conn:
        conn.execute(
            text("TRUNCATE lineas_factura, facturas, vehiculos, clientes RESTART IDENTITY CASCADE")
        )


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()
