"""Ciclo completo: recepción → presupuesto → orden → ampliación → partes → entrega."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import text

from app.db.session import engine
from app.services.calendario import dias_habiles_entre, sumar_dias_habiles
from app.services.importes import importe_linea, totales
from tests.conftest import cliente_con_rol

API = "/api/v1"


def _alta_cliente_vehiculo(client):
    cli = client.post(f"{API}/clientes", json={"nombre": "Ana García", "nif": "12345678Z", "telefono": "600111222"}).json()
    veh = client.post(
        f"{API}/vehiculos", json={"matricula": "1234 ABC", "marca": "Seat", "modelo": "León", "cliente_id": cli["id"]}
    ).json()
    return cli, veh


def _recepcion(client, cli, veh, **extra):
    datos = {
        "cliente_id": cli["id"],
        "vehiculo_id": veh["id"],
        "km": 120500,
        "nivel_combustible": "1/2",
        "solicitud_cliente": "Ruido al frenar y revisión",
        "finalidad": "presupuesto",
        "fecha_prevista_entrega": "2026-12-18",
    } | extra
    r = client.post(f"{API}/recepciones", json=datos)
    assert r.status_code == 201, r.text
    return r.json()


LINEAS = [
    {"tipo_linea": "mano_obra", "descripcion": "Sustituir pastillas y discos delanteros", "cantidad": "1.5"},
    {"tipo_linea": "recambio", "codigo": "BP-123", "descripcion": "Juego pastillas", "cantidad": "1", "precio_unitario": "48.90"},
    {"tipo_linea": "recambio", "descripcion": "Disco freno", "cantidad": "2", "precio_unitario": "39.95", "descuento": "10"},
]


def test_calculos_basicos():
    assert importe_linea(Decimal("2"), Decimal("39.95"), Decimal("10")) == Decimal("71.91")
    # viernes 11/12/2026 + 12 días hábiles = martes 29/12/2026
    assert sumar_dias_habiles(date(2026, 12, 11), 12) == date(2026, 12, 29)
    assert dias_habiles_entre(date(2026, 12, 11), date(2026, 12, 16)) == 3

    class L:
        def __init__(self, importe, tipo):
            self.importe, self.tipo_iva = Decimal(importe), Decimal(tipo)

    assert totales([L("67.50", 21), L("48.90", 21), L("10", 10)]) == (
        Decimal("126.40"),
        Decimal("25.44"),
        Decimal("151.84"),
    )


def test_requiere_login(anonimo):
    assert anonimo.get(f"{API}/clientes").status_code == 401
    assert anonimo.post(f"{API}/auth/login", data={"username": "x", "password": "y"}).status_code == 401


def test_ciclo_completo(client):
    client.patch(f"{API}/configuracion", json={"razon_social": "Electromecánica Luis SL", "nif": "B00000000"})
    cli, veh = _alta_cliente_vehiculo(client)
    rec = _recepcion(client, cli, veh)
    assert rec["codigo"].startswith("RD")
    assert rec["matricula"] == "1234ABC"
    assert rec["descripcion_vehiculo"] == "Seat León"

    # Sin presupuesto ni renuncia no se abre la orden
    r = client.post(f"{API}/ordenes", json={"recepcion_id": rec["id"]})
    assert r.status_code == 409

    r = client.post(f"{API}/presupuestos", json={"recepcion_id": rec["id"], "lineas": LINEAS})
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["km"] == 120500
    assert Decimal(p["lineas"][0]["precio_unitario"]) == Decimal("45")  # precio hora del taller
    assert Decimal(p["base_imponible"]) == Decimal("188.31")  # 67.50 + 48.90 + 71.91
    assert Decimal(p["cuota_iva"]) == Decimal("39.55")
    assert Decimal(p["total"]) == Decimal("227.86")
    assert date.fromisoformat(p["valido_hasta"]) == sumar_dias_habiles(date.today(), 12)

    # Presupuesto no aceptado: tampoco
    assert client.post(f"{API}/ordenes", json={"recepcion_id": rec["id"], "presupuesto_id": p["id"]}).status_code == 409

    assert client.post(f"{API}/presupuestos/{p['id']}/enviar", json={"canal": "teléfono"}).json()["estado"] == "enviado"
    assert client.patch(f"{API}/presupuestos/{p['id']}", json={"observaciones": "x"}).status_code == 409
    assert client.post(f"{API}/presupuestos/{p['id']}/aceptar").json()["estado"] == "aceptado"

    r = client.post(f"{API}/ordenes", json={"recepcion_id": rec["id"], "presupuesto_id": p["id"]})
    assert r.status_code == 201, r.text
    orden = r.json()
    assert orden["codigo"].startswith("OR")
    assert len(orden["lineas"]) == 3
    assert len(orden["tareas"]) == 1  # una por línea de mano de obra
    assert orden["total"] == p["total"]
    # El mismo presupuesto no abre dos órdenes
    assert client.post(f"{API}/ordenes", json={"recepcion_id": rec["id"], "presupuesto_id": p["id"]}).status_code == 409

    oid = orden["id"]
    assert client.post(f"{API}/ordenes/{oid}/estado", json={"estado": "terminada"}).status_code == 409
    assert client.post(f"{API}/ordenes/{oid}/estado", json={"estado": "en_curso"}).json()["estado"] == "en_curso"

    # Mecánico: ve la orden sin precios y ficha en su tarea
    jefe = client.post(f"{API}/empleados", json={"nombre": "Jefe"}).json()
    mec = cliente_con_rol("pepe", "empleado", empleado="Pepe")
    pepe_id = mec.get(f"{API}/auth/me").json()["empleado_id"]
    tarea = orden["tareas"][0]
    assert mec.get(f"{API}/ordenes").json()["total"] == 0
    assert mec.get(f"{API}/ordenes/{oid}").status_code == 404
    assert mec.patch(f"{API}/ordenes/{oid}/tareas/{tarea['id']}", json={"estado": "terminada"}).status_code == 403
    client.patch(f"{API}/ordenes/{oid}/tareas/{tarea['id']}", json={"empleado_id": pepe_id})
    client.patch(f"{API}/ordenes/{oid}", json={"jefe_taller_id": jefe["id"]})
    vista = mec.get(f"{API}/ordenes/{oid}").json()
    assert vista["total"] is None and vista["lineas"][0]["importe"] is None
    assert vista["nombre_cliente"] == "" and vista["nif_cliente"] is None
    assert vista["facturas"] == []
    assert [t["id"] for t in vista["tareas"]] == [tarea["id"]]
    assert mec.get(f"{API}/ordenes").json()["total"] == 1
    assert mec.get(f"{API}/ordenes", params={"empleado_id": jefe["id"]}).json()["total"] == 0
    assert mec.post(f"{API}/presupuestos", json={"recepcion_id": rec["id"], "lineas": LINEAS}).status_code == 403
    inicio = datetime.now(UTC) - timedelta(hours=2)
    r = mec.post(
        f"{API}/ordenes/{oid}/tareas/{tarea['id']}/partes",
        json={"inicio": inicio.isoformat(), "fin": (inicio + timedelta(minutes=90)).isoformat()},
    )
    assert r.status_code == 201, r.text
    assert Decimal(r.json()["horas"]) == Decimal("1.50")
    assert mec.patch(f"{API}/ordenes/{oid}/tareas/{tarea['id']}", json={"estado": "terminada"}).status_code == 200
    assert mec.patch(f"{API}/ordenes/{oid}/tareas/{tarea['id']}", json={"empleado_id": None}).status_code == 403

    # Avería oculta: ampliación que hay que aceptar antes de terminar
    r = client.post(
        f"{API}/ordenes/{oid}/ampliaciones",
        json={
            "observaciones": "Latiguillo delantero agrietado",
            "lineas": [{"tipo_linea": "recambio", "descripcion": "Latiguillo", "cantidad": "1", "precio_unitario": "20"}],
        },
    )
    assert r.status_code == 201, r.text
    amp = r.json()
    assert amp["tipo"] == "ampliacion" and amp["comunicado_fuera_de_plazo"] is False
    assert client.post(f"{API}/ordenes/{oid}/estado", json={"estado": "terminada"}).status_code == 409
    client.post(f"{API}/presupuestos/{amp['id']}/enviar", json={"canal": "whatsapp"})
    client.post(f"{API}/presupuestos/{amp['id']}/aceptar")
    orden = client.get(f"{API}/ordenes/{oid}").json()
    assert len(orden["lineas"]) == 4
    assert Decimal(orden["total"]) == Decimal("252.06")  # 227.86 + 20 × 1,21

    assert client.post(f"{API}/ordenes/{oid}/estado", json={"estado": "terminada"}).json()["estado"] == "terminada"
    assert client.post(f"{API}/ordenes/{oid}/lineas", json=LINEAS[:1]).status_code == 409  # ya no editable
    orden = client.post(f"{API}/ordenes/{oid}/aviso-recogida").json()
    assert orden["dias_estancia_cobrables"] == 0
    orden = client.post(f"{API}/ordenes/{oid}/entregar", json={"km_salida": 120512, "piezas_entregadas": True}).json()
    assert orden["estado"] == "entregada"

    rec = client.get(f"{API}/recepciones/{rec['id']}").json()
    assert rec["estado"] == "cerrada"
    assert client.get(f"{API}/ordenes", params={"recepcion_id": rec["id"]}).json()["total"] == 1
    assert client.get(f"{API}/ordenes", params={"empleado_id": pepe_id}).json()["total"] == 1
    assert client.get(f"{API}/ordenes", params={"estado": ["en_curso", "entregada"]}).json()["total"] == 1
    assert client.get(f"{API}/presupuestos", params={"recepcion_id": rec["id"]}).json()["total"] == 2
    assert mec.get(f"{API}/ordenes").json()["items"][0]["total"] is None

    hist = client.get(f"{API}/vehiculos/{veh['id']}/historial").json()
    assert [t["nombre"] for t in hist["titulares"]] == ["Ana García"]
    assert hist["lecturas_km"][0]["km"] == 120512
    assert hist["vehiculo"]["km_actuales"] == 120512
    assert len(hist["ordenes"]) == 1 and len(hist["recepciones"]) == 1

    # Documentos PDF
    for url in (
        f"{API}/recepciones/{rec['id']}/pdf",
        f"{API}/presupuestos/{p['id']}/pdf",
        f"{API}/presupuestos/{amp['id']}/pdf",
        f"{API}/ordenes/{oid}/pdf",
        f"{API}/ordenes/{oid}/pdf?precios=true",
    ):
        r = client.get(url)
        assert r.status_code == 200, url
        assert r.content.startswith(b"%PDF")


def test_renuncia_presupuesto_y_numeracion(client):
    cli, veh = _alta_cliente_vehiculo(client)
    r = client.post(
        f"{API}/recepciones",
        json={
            "cliente_id": cli["id"],
            "vehiculo_id": veh["id"],
            "solicitud_cliente": "Cambio de aceite",
            "finalidad": "presupuesto",
            "renuncia_presupuesto": True,
        },
    )
    assert r.status_code == 409  # renunciar solo tiene sentido si es para reparar
    rec1 = _recepcion(client, cli, veh, finalidad="reparacion", renuncia_presupuesto=True)
    rec2 = _recepcion(client, cli, veh, finalidad="reparacion", renuncia_presupuesto=True)
    assert rec2["codigo"] == rec1["codigo"][:-5] + "00002"

    orden = client.post(f"{API}/ordenes", json={"recepcion_id": rec1["id"]}).json()
    assert client.post(f"{API}/ordenes/{orden['id']}/estado", json={"estado": "en_curso"}).status_code == 200
    r = client.post(f"{API}/ordenes/{orden['id']}/lineas", json=LINEAS[1:])
    assert Decimal(r.json()["base_imponible"]) == Decimal("120.81")

    # Salida sin reparar no se permite con una orden abierta
    assert client.post(f"{API}/recepciones/{rec1['id']}/salida").status_code == 409
    assert client.post(f"{API}/recepciones/{rec2['id']}/salida").json()["estado"] == "cerrada"


def test_presupuesto_caducado(client):
    cli, veh = _alta_cliente_vehiculo(client)
    p = client.post(f"{API}/presupuestos", json={"cliente_id": cli["id"], "vehiculo_id": veh["id"], "lineas": LINEAS}).json()
    with engine.begin() as conn:
        conn.execute(text("UPDATE presupuestos SET valido_hasta = current_date - 1 WHERE id = :id"), {"id": p["id"]})
    r = client.post(f"{API}/presupuestos/{p['id']}/aceptar")
    assert r.status_code == 409 and "caducó" in r.json()["detail"]
    assert client.get(f"{API}/presupuestos/{p['id']}").json()["estado"] == "caducado"


def test_cambio_de_titular(client):
    cli, veh = _alta_cliente_vehiculo(client)
    otro = client.post(f"{API}/clientes", json={"nombre": "Luis Pérez"}).json()
    client.patch(f"{API}/vehiculos/{veh['id']}", json={"cliente_id": otro["id"]})
    hist = client.get(f"{API}/vehiculos/{veh['id']}/historial").json()
    assert [(t["nombre"], t["hasta"] is None) for t in hist["titulares"]] == [("Ana García", False), ("Luis Pérez", True)]


def test_usuarios_y_permisos(client):
    r = client.post(f"{API}/usuarios", json={"username": "Recep", "nombre": "Recepción", "rol": "empleado", "password": "12345678"})
    assert r.status_code == 201 and r.json()["username"] == "recep"
    assert r.json()["empleado_id"] is not None
    assert client.post(f"{API}/usuarios", json={"username": "recep", "nombre": "X", "rol": "empleado", "password": "12345678"}).status_code == 409
    recep = cliente_con_rol("maria", "empleado")
    assert recep.get(f"{API}/usuarios").status_code == 403
    for recurso in ("clientes", "vehiculos", "recepciones", "empleados", "configuracion", "facturas"):
        assert recep.get(f"{API}/{recurso}").status_code == 403
    assert recep.get(f"{API}/ordenes").json()["items"] == []
    assert recep.patch(f"{API}/configuracion", json={"precio_hora": "50"}).status_code == 403
    assert client.patch(f"{API}/configuracion", json={"validez_presupuesto_dias": 5}).status_code == 422
    uid_admin = client.get(f"{API}/auth/me").json()["id"]
    assert client.patch(f"{API}/usuarios/{uid_admin}", json={"rol": "empleado"}).status_code == 409
    # baja de usuario: su token deja de valer
    uid = recep.get(f"{API}/auth/me").json()["id"]
    client.patch(f"{API}/usuarios/{uid}", json={"activo": False})
    assert recep.get(f"{API}/clientes").status_code == 401


def test_consentimientos(client):
    cli, _ = _alta_cliente_vehiculo(client)
    for otorgado in (True, False):
        r = client.post(
            f"{API}/clientes/{cli['id']}/consentimientos",
            json={"finalidad": "comunicaciones_comerciales", "otorgado": otorgado, "canal": "tableta"},
        )
        assert r.status_code == 201
    assert [c["otorgado"] for c in client.get(f"{API}/clientes/{cli['id']}/consentimientos").json()] == [True, False]
