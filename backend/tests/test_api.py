from datetime import date
from decimal import Decimal

from app.models import Factura, LineaFactura


def test_asistente_crea_solo_el_primer_administrador(anonimo):
    estado = anonimo.get("/api/v1/auth/setup")
    assert estado.status_code == 200
    assert estado.json() == {"requerida": True}

    creado = anonimo.post(
        "/api/v1/auth/setup",
        json={
            "username": " Gestinem ",
            "nombre": " Gestinem ",
            "password": "segura-123",
        },
    )
    assert creado.status_code == 201
    token = creado.json()["access_token"]

    yo = anonimo.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert yo.status_code == 200
    assert yo.json()["username"] == "gestinem"
    assert yo.json()["rol"] == "admin"
    assert anonimo.get("/api/v1/auth/setup").json() == {"requerida": False}

    repetido = anonimo.post(
        "/api/v1/auth/setup",
        json={
            "username": "intruso",
            "nombre": "Otra persona",
            "password": "segura-456",
        },
    )
    assert repetido.status_code == 409


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}


def test_crud_clientes(client):
    r = client.post("/api/v1/clientes", json={"nombre": "Talleres Pérez SL", "nif": " b-12345678 "})
    assert r.status_code == 201
    cliente = r.json()
    assert cliente["nif"] == "B12345678"
    assert cliente["activo"] is True

    r = client.get("/api/v1/clientes", params={"q": "pérez"})
    assert r.json()["total"] == 1

    r = client.get("/api/v1/clientes", params={"q": "B1234"})
    assert r.json()["total"] == 1

    r = client.patch(f"/api/v1/clientes/{cliente['id']}", json={"telefono": "600000000"})
    assert r.status_code == 200
    assert r.json()["telefono"] == "600000000"
    assert r.json()["nombre"] == "Talleres Pérez SL"

    r = client.delete(f"/api/v1/clientes/{cliente['id']}")
    assert r.status_code == 204
    assert client.get(f"/api/v1/clientes/{cliente['id']}").json()["activo"] is False

    assert client.get("/api/v1/clientes/9999").status_code == 404


def test_ficha_comunicaciones_y_eliminacion_segura(client, db):
    creado = client.post(
        "/api/v1/clientes",
        json={
            "nombre": "Laura Gómez",
            "direccion": "Calle Mayor 10",
            "codigo_postal": "28001",
            "poblacion": "Madrid",
            "provincia": "Madrid",
            "telefono": "600111222",
            "email": "laura@example.com",
        },
    ).json()
    cliente_id = creado["id"]
    vehiculo = client.post(
        "/api/v1/vehiculos",
        json={"matricula": "1111BBB", "cliente_id": cliente_id, "marca": "Seat", "modelo": "Ibiza"},
    )
    assert vehiculo.status_code == 201

    comunicacion = client.post(
        f"/api/v1/clientes/{cliente_id}/comunicaciones",
        json={
            "canal": "whatsapp",
            "destinatario": "600111222",
            "mensaje": "Su vehículo está listo",
        },
    )
    assert comunicacion.status_code == 201
    assert comunicacion.json()["canal"] == "whatsapp"

    ficha = client.get(f"/api/v1/clientes/{cliente_id}/ficha")
    assert ficha.status_code == 200
    assert ficha.json()["cliente"]["codigo_postal"] == "28001"
    assert ficha.json()["vehiculos"][0]["matricula"] == "1111BBB"
    assert ficha.json()["comunicaciones"][0]["mensaje"] == "Su vehículo está listo"

    eliminado = client.delete(f"/api/v1/clientes/{cliente_id}/eliminar")
    assert eliminado.status_code == 204
    assert client.get(f"/api/v1/clientes/{cliente_id}").status_code == 404
    assert client.get(f"/api/v1/vehiculos/{vehiculo.json()['id']}").json()["cliente_id"] is None

    protegido = client.post("/api/v1/clientes", json={"nombre": "Cliente con factura"}).json()
    db.add(
        Factura(
            serie="A",
            numero=9090,
            fecha=date.today(),
            cliente_id=protegido["id"],
            nombre_cliente=protegido["nombre"],
            base_imponible=Decimal("10.00"),
            cuota_iva=Decimal("2.10"),
            total=Decimal("12.10"),
            origen="legacy",
        )
    )
    db.commit()
    bloqueado = client.delete(f"/api/v1/clientes/{protegido['id']}/eliminar")
    assert bloqueado.status_code == 409
    assert "documentos generados" in bloqueado.json()["detail"]


def test_vehiculos_matricula_normalizada_y_unica(client):
    cliente_id = client.post("/api/v1/clientes", json={"nombre": "Ana"}).json()["id"]

    r = client.post("/api/v1/vehiculos", json={"matricula": "1234 abc", "cliente_id": cliente_id})
    assert r.status_code == 201
    assert r.json()["matricula"] == "1234ABC"

    r = client.post("/api/v1/vehiculos", json={"matricula": "1234-ABC"})
    assert r.status_code == 409

    r = client.post("/api/v1/vehiculos", json={"matricula": "9999ZZZ", "cliente_id": 9999})
    assert r.status_code == 422

    r = client.get("/api/v1/vehiculos", params={"matricula": "34 ab"})
    assert r.json()["total"] == 1


def test_facturas_listado_y_detalle(client, db):
    factura = Factura(
        serie="A",
        numero=1001,
        fecha=date(2024, 3, 15),
        nombre_cliente="Ana García",
        nif_cliente="12345678Z",
        matricula="1234ABC",
        base_imponible=Decimal("100.00"),
        cuota_iva=Decimal("21.00"),
        total=Decimal("121.00"),
        origen="legacy",
        lineas=[
            LineaFactura(
                orden=1,
                descripcion="Cambio de aceite",
                cantidad=Decimal("1"),
                precio_unitario=Decimal("100"),
                importe=Decimal("100.00"),
            )
        ],
    )
    db.add(factura)
    db.commit()

    r = client.get("/api/v1/facturas", params={"matricula": "1234 abc"})
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["total"] == "121.00"

    assert client.get("/api/v1/facturas", params={"desde": "2025-01-01"}).json()["total"] == 0

    r = client.get(f"/api/v1/facturas/{factura.id}")
    assert r.status_code == 200
    detalle = r.json()
    assert len(detalle["lineas"]) == 1
    assert detalle["lineas"][0]["descripcion"] == "Cambio de aceite"
