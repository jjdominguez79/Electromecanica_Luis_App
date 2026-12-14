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
os.environ["VERIFACTU_ENVIO_AUTOMATICO"] = "false"
os.environ["SECRET_KEY"] = os.urandom(32).hex()

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import Empleado, Usuario  # noqa: E402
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
            text(
                "TRUNCATE partes_trabajo, tareas_orden, lineas_orden, lineas_presupuesto, "
                "ordenes_reparacion, presupuestos, recepciones, lecturas_km, vehiculo_titulares, "
                "cliente_comunicaciones, consentimientos, caja_movimientos, cobros, caja_sesiones, verifactu_registros, "
                "verifactu_envios, festivos, lineas_factura, facturas, vehiculos, clientes, empleados, "
                "auditoria, usuarios, series, ejercicios RESTART IDENTITY CASCADE"
            )
        )
        conn.execute(
            text(
                "UPDATE configuracion_taller SET razon_social = '', nif = '', precio_hora = 45, "
                "tipo_iva = 21, validez_presupuesto_dias = 12, forma_juridica = 'autonomo', "
                "regimen_iva = 'general', tributacion_renta = 'irpf_directa', verifactu_activo = false, "
                "comunidad_autonoma = NULL, verifactu_fin = NULL, verifactu_entorno = 'pruebas', "
                "verifactu_certificado = NULL, verifactu_certificado_clave = NULL, "
                "verifactu_certificado_titular = NULL, verifactu_certificado_nif = NULL, "
                "verifactu_certificado_caduca = NULL "
                "WHERE id = 1"
            )
        )


def crear_usuario(username: str, rol: str, password: str = "secreto123", empleado: str | None = None) -> int:
    with SessionLocal() as s:
        u = Usuario(username=username, nombre=username.title(), rol=rol, password_hash=hash_password(password))
        s.add(u)
        s.flush()
        if empleado:
            s.add(Empleado(nombre=empleado, usuario_id=u.id))
        s.commit()
        return u.id


def cliente_con_rol(username: str, rol: str, empleado: str | None = None) -> TestClient:
    crear_usuario(username, rol, empleado=empleado)
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", data={"username": username, "password": "secreto123"})
    assert r.status_code == 200, r.text
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return c


@pytest.fixture
def anonimo():
    return TestClient(app)


@pytest.fixture
def client():
    """Cliente autenticado como administrador."""
    return cliente_con_rol("admin", "admin")


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()
