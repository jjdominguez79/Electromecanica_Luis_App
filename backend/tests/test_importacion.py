import io
import sqlite3
import zipfile
from datetime import date

import pytest
from sqlalchemy import func, select

from app.importacion import fuentes, mapeo
from app.models import Auditoria, Cliente, Factura, Vehiculo
from tests.conftest import cliente_con_rol

ESQUEMA_OTRO_PROGRAMA = """
CREATE TABLE TERCEROS (ID INTEGER PRIMARY KEY, RAZON_SOCIAL TEXT, NIF TEXT, TELEFONO TEXT, EMAIL TEXT, POBLACION TEXT);
CREATE TABLE COCHES (MATRICULA TEXT, MARCA TEXT, MODELO TEXT, BASTIDOR TEXT, KMS INTEGER, NIF_CLIENTE TEXT);
CREATE TABLE FACTURAS (SERIE TEXT, NUM_FACTURA INTEGER, FECHA DATE, CLIENTE TEXT, NIF TEXT,
                       BASE_IMPONIBLE NUMERIC, CUOTA_IVA NUMERIC, TOTAL NUMERIC, MATRICULA TEXT);
CREATE TABLE LINEAS (SERIE TEXT, NUM_FACTURA INTEGER, CONCEPTO TEXT, UNIDADES NUMERIC, PRECIO NUMERIC, DTO NUMERIC);
INSERT INTO TERCEROS VALUES (1, 'Ana García López', '12345678Z', '600111222', 'ana@correo.example', 'Utrera');
INSERT INTO TERCEROS VALUES (2, 'Transportes Ejemplo, S.L.', 'A82018474', '955000000', NULL, 'Sevilla');
INSERT INTO TERCEROS VALUES (3, NULL, 'X1234567L', NULL, NULL, NULL);
INSERT INTO COCHES VALUES ('1234-BCD', 'SEAT', 'León', 'VSSZZZ5FZKR000001', 85000, '12345678Z');
INSERT INTO COCHES VALUES ('5678 fgh', 'Ford', 'Transit', NULL, 210000, 'A82018474');
INSERT INTO FACTURAS VALUES ('A', 1, '2025-03-01', 'Ana García López', '12345678Z', 100, 21, 121, '1234BCD');
INSERT INTO FACTURAS VALUES ('A', 2, '2025-03-02', 'Transportes Ejemplo, S.L.', 'A82018474', 200, 42, 242, '5678FGH');
INSERT INTO FACTURAS VALUES ('B', 1, '2025-03-02', 'Cliente de mostrador', NULL, 10, 2.1, 12.1, NULL);
INSERT INTO LINEAS VALUES ('A', 1, 'Mano de obra cambio de aceite', 1, 50, 0);
INSERT INTO LINEAS VALUES ('A', 1, 'Aceite 5W30', 5, 10, 0);
INSERT INTO LINEAS VALUES ('A', 2, 'Neumático', 2, 125, 20);
INSERT INTO LINEAS VALUES ('B', 1, 'Lavado', 1, 10, 0);
"""


@pytest.fixture
def otro_programa(tmp_path):
    ruta = tmp_path / "otro_programa.sqlite"
    con = sqlite3.connect(ruta)
    con.executescript(ESQUEMA_OTRO_PROGRAMA)
    con.close()
    return ruta


def test_sugerencia_de_mapeo(otro_programa):
    f = fuentes.abrir(otro_programa)
    m = mapeo.sugerir(f.tablas())
    assert m["plantilla"] is None
    assert m["clientes"] == {"tabla": "TERCEROS", "campos": {
        "nombre": "RAZON_SOCIAL", "nif": "NIF", "poblacion": "POBLACION", "telefono": "TELEFONO", "email": "EMAIL"}}
    assert m["vehiculos"]["tabla"] == "COCHES"
    assert m["vehiculos"]["campos"]["cliente_nif"] == "NIF_CLIENTE"
    assert m["vehiculos"]["campos"]["km_actuales"] == "KMS"
    assert m["facturas"]["tabla"] == "FACTURAS"
    assert m["facturas"]["campos"]["base"] == "BASE_IMPONIBLE"
    assert m["facturas"]["campos"]["iva"] == "CUOTA_IVA"
    assert m["lineas"]["tabla"] == "LINEAS"
    assert m["lineas"]["campos"] == {
        "factura_numero": "NUM_FACTURA", "factura_serie": "SERIE", "descripcion": "CONCEPTO",
        "cantidad": "UNIDADES", "precio": "PRECIO", "descuento": "DTO"}
    assert mapeo.validar(m, f) == []
    f.cerrar()


def test_validacion_del_mapeo(otro_programa):
    f = fuentes.abrir(otro_programa)
    errores = mapeo.validar({"clientes": {"tabla": "TERCEROS", "campos": {"nif": "NIF", "x": "NO_EXISTE"}},
                             "lineas": {"tabla": "NOPE", "campos": {}}}, f)
    assert any("campo de destino desconocido" in e for e in errores)
    assert any("falta indicar la columna de «Nombre o razón social»" in e for e in errores)
    assert any("'NOPE' no existe" in e for e in errores)
    assert any("solo se pueden importar junto con las facturas" in e for e in errores)


def test_url_no_admitida():
    with pytest.raises(fuentes.ErrorFuente):
        fuentes.FuenteSQL.desde_url("sqlite:////etc/passwd")
    with pytest.raises(fuentes.ErrorFuente):
        fuentes.FuenteSQL.desde_url("esto no es una url")


def test_flujo_completo_por_api(client, db, otro_programa):
    r = client.post("/api/v1/importacion/origenes/fichero",
                    files={"archivo": ("otro_programa.sqlite", otro_programa.read_bytes())})
    assert r.status_code == 201, r.text
    origen = r.json()
    assert origen["tipo"] == "sqlite"
    assert {t["nombre"]: t["filas"] for t in origen["tablas"]}["FACTURAS"] == 3
    oid = origen["id"]

    r = client.get(f"/api/v1/importacion/origenes/{oid}/tablas/COCHES", params={"limite": 1})
    assert r.status_code == 200 and len(r.json()["filas"]) == 1
    assert client.get(f"/api/v1/importacion/origenes/{oid}/tablas/NO_EXISTE").status_code == 422

    m = origen["mapeo_sugerido"]
    r = client.post(f"/api/v1/importacion/origenes/{oid}/importar", json={"mapeo": m})
    assert r.status_code == 200, r.text
    sim = r.json()
    assert sim["simulacion"] is True
    assert sim["contadores"]["facturas cargadas"] == 3
    assert sim["contadores"]["incidencia: cliente sin nombre"] == 1
    assert db.scalar(select(func.count()).select_from(Cliente)) == 0  # la simulación no graba

    for _ in range(2):  # repetible
        r = client.post(f"/api/v1/importacion/origenes/{oid}/importar", json={"mapeo": m, "simular": False})
        assert r.status_code == 200, r.text
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Factura)) == 3
    assert db.scalar(select(func.count()).select_from(Cliente)) == 3  # Ana, Transportes y el de mostrador
    ana = db.scalar(select(Cliente).where(Cliente.nif == "12345678Z"))
    assert ana.telefono == "600111222" and ana.poblacion == "Utrera" and ana.tipo == "particular"
    assert db.scalar(select(Cliente).where(Cliente.nif == "A82018474")).tipo == "empresa"
    leon = db.scalar(select(Vehiculo).where(Vehiculo.matricula == "1234BCD"))
    assert leon.marca == "SEAT" and leon.km_actuales == 85000 and leon.cliente_id == ana.id
    assert db.scalar(select(Vehiculo).where(Vehiculo.matricula == "5678FGH")) is not None
    fa2 = db.scalar(select(Factura).where(Factura.serie == "A", Factura.numero == 2))
    assert fa2.lineas[0].importe == 200  # 2 x 125 con 20 % de descuento
    fb1 = db.scalar(select(Factura).where(Factura.serie == "B", Factura.numero == 1))
    assert [li.descripcion for li in fb1.lineas] == ["Lavado"]  # líneas enlazadas por serie y número
    assert db.scalar(select(func.count()).select_from(Auditoria).where(Auditoria.entidad == "importacion")) == 2

    assert client.delete(f"/api/v1/importacion/origenes/{oid}").status_code == 204
    assert client.get(f"/api/v1/importacion/origenes/{oid}").status_code == 404


def test_no_sobrescribe_facturas_de_la_aplicacion(client, db, otro_programa):
    db.add(Factura(serie="A", numero=1, fecha=date(2026, 1, 1), nombre_cliente="Emitida aquí",
                   base_imponible=1, cuota_iva=0, total=1, origen="app"))
    db.commit()
    oid = client.post("/api/v1/importacion/origenes/fichero",
                      files={"archivo": ("o.sqlite", otro_programa.read_bytes())}).json()["id"]
    m = client.get(f"/api/v1/importacion/origenes/{oid}").json()["mapeo_sugerido"]
    r = client.post(f"/api/v1/importacion/origenes/{oid}/importar", json={"mapeo": m, "simular": False}).json()
    assert r["contadores"]["incidencia: factura ya existente en la aplicación"] == 1
    db.expire_all()
    assert db.scalar(select(Factura).where(Factura.serie == "A", Factura.numero == 1)).origen == "app"


def test_zip_de_csv_y_mapeo_manual(client, db):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("export/clientes.csv", "Nombre;DNI;Movil\nLuis Pérez;12345678Z;611222333\n".encode("cp1252"))
        z.writestr("export/coches.csv", "Placa;Dueño\n9999XYZ;12345678Z\n")
    r = client.post("/api/v1/importacion/origenes/fichero", files={"archivo": ("datos.zip", buf.getvalue())})
    assert r.status_code == 201, r.text
    oid = r.json()["id"]
    m = {"clientes": {"tabla": "clientes", "campos": {"nombre": "Nombre", "nif": "DNI", "telefono": "Movil"}},
         "vehiculos": {"tabla": "coches", "campos": {"matricula": "Placa", "cliente_nif": "Dueño"}}}
    r = client.post(f"/api/v1/importacion/origenes/{oid}/importar", json={"mapeo": m, "simular": False})
    assert r.status_code == 200, r.text
    db.expire_all()
    v = db.scalar(select(Vehiculo).where(Vehiculo.matricula == "9999XYZ"))
    assert v.cliente.nombre == "Luis Pérez" and v.cliente.telefono == "611222333"

    r = client.post(f"/api/v1/importacion/origenes/{oid}/importar",
                    json={"mapeo": {"clientes": {"tabla": "clientes", "campos": {}}}})
    assert r.status_code == 422


def test_formatos_y_permisos(client):
    r = client.post("/api/v1/importacion/origenes/fichero", files={"archivo": ("a.exe", b"MZ")})
    assert r.status_code == 422
    r = client.post("/api/v1/importacion/origenes/fichero", files={"archivo": ("a.sqlite", b"no soy sqlite")})
    assert r.status_code == 422
    r = client.post("/api/v1/importacion/origenes/url", json={"url": "mysql+nodriver://u:p@h/b"})
    assert r.status_code == 422
    recepcion = cliente_con_rol("marta", "recepcion")
    assert recepcion.get("/api/v1/importacion/entidades").status_code == 403
    assert len(client.get("/api/v1/importacion/entidades").json()) == 4
