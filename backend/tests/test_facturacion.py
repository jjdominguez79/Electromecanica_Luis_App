"""Facturación desde la orden, rectificativas, cobros, caja y festivos."""

from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.session import engine
from tests.conftest import cliente_con_rol

API = "/api/v1"
HOY = date.today()


def preparar_empresa(client):
    r = client.patch(f"{API}/configuracion", json={"razon_social": "Luis Moreno Gil", "nif": "12345678Z"})
    assert r.status_code == 200, r.text
    r = client.post(f"{API}/ejercicios", json={"anio": HOY.year})
    assert r.status_code == 201, r.text


def test_ejercicios_y_series(client):
    client.patch(f"{API}/configuracion", json={"razon_social": "Luis Moreno Gil", "nif": "12345678Z"})
    orden_id = orden_terminada(client)

    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={})
    assert r.status_code == 409 and "ejercicio" in r.json()["detail"].lower()

    abierto = client.post(f"{API}/ejercicios", json={"anio": HOY.year})
    assert abierto.status_code == 201
    assert abierto.json()["estado"] == "abierto"
    assert {s["codigo"] for s in abierto.json()["series"]} >= {"F", "FS", "R"}

    extra = client.post(f"{API}/ejercicios/{HOY.year}/series", json={
        "tipo_documento": "factura", "codigo": "B", "descripcion": "Facturación especial",
    })
    assert extra.status_code == 201
    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={"serie_codigo": "B"})
    assert r.status_code == 201 and r.json()["codigo"] == f"B{HOY.year}/00001"
    assert r.json()["ejercicio"] == HOY.year

    assert client.post(f"{API}/ejercicios/{HOY.year}/cerrar").status_code == 200
    otra = orden_terminada(client, matricula="2222 BBB")
    r = client.post(f"{API}/ordenes/{otra}/facturar", json={})
    assert r.status_code == 409 and "cerrado" in r.json()["detail"]


def orden_terminada(client, lineas=None, nif="00000000T", tipo="particular", matricula="1234 ABC"):
    cli = client.post(f"{API}/clientes", json={"nombre": "Ana García", "nif": nif, "tipo": tipo}).json()
    veh = client.post(f"{API}/vehiculos", json={"matricula": matricula, "cliente_id": cli["id"]}).json()
    rec = client.post(
        f"{API}/recepciones",
        json={"cliente_id": cli["id"], "vehiculo_id": veh["id"], "solicitud_cliente": "Revisión",
              "finalidad": "reparacion", "renuncia_presupuesto": True},
    ).json()
    orden = client.post(f"{API}/ordenes", json={"recepcion_id": rec["id"]}).json()
    lineas = lineas or [
        {"tipo_linea": "mano_obra", "descripcion": "Cambio de aceite", "cantidad": "1", "precio_unitario": "40"},
        {"tipo_linea": "recambio", "descripcion": "Aceite 5W30", "cantidad": "5", "precio_unitario": "8"},
    ]
    assert client.post(f"{API}/ordenes/{orden['id']}/lineas", json=lineas).status_code == 201
    for estado in ("en_curso", "terminada"):
        r = client.post(f"{API}/ordenes/{orden['id']}/estado", json={"estado": estado})
        assert r.status_code == 200, r.text
    return orden["id"]


def test_facturar_orden(client):
    orden_id = orden_terminada(client)
    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={})
    assert r.status_code == 409 and "razón social" in r.json()["detail"]
    preparar_empresa(client)

    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={"forma_pago": "tarjeta"})
    assert r.status_code == 201, r.text
    f = r.json()
    assert f["codigo"] == f"F{HOY.year}/00001"
    assert (f["base_imponible"], f["cuota_iva"], f["total"]) == ("80.00", "16.80", "96.80")
    assert f["estado_cobro"] == "pendiente" and f["pendiente"] == "96.80"
    assert f["registros_verifactu"] == [] and f["url_qr"] is None  # Verifactu desactivado
    assert f["descripcion_operacion"].startswith("Reparación del vehículo 1234ABC")

    orden = client.get(f"{API}/ordenes/{orden_id}").json()
    assert orden["estado"] == "facturada" and orden["facturas"][0]["codigo"] == f["codigo"]
    # la recepción sigue abierta hasta que el vehículo sale
    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={})
    assert r.status_code == 409 and "ya está facturada" in r.json()["detail"]
    r = client.post(f"{API}/ordenes/{orden_id}/entregar", json={"piezas_entregadas": True})
    assert r.status_code == 200 and r.json()["estado"] == "facturada" and r.json()["fecha_entrega"]

    pdf = client.get(f"{API}/facturas/{f['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    lista = client.get(f"{API}/facturas", params={"cobro": "pendiente"}).json()
    assert lista["total"] == 1


def test_reglas_de_emision(client):
    preparar_empresa(client)
    caro = [{"tipo_linea": "recambio", "descripcion": "Embrague", "cantidad": "1", "precio_unitario": "400"}]
    orden_id = orden_terminada(client, caro)
    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={"tipo": "simplificada"})
    assert r.status_code == 422 and "400" in r.json()["detail"]
    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={"fecha": str(HOY + timedelta(days=1))})
    assert r.status_code == 422
    assert client.post(f"{API}/ordenes/{orden_id}/facturar", json={}).status_code == 201

    # empresa sin NIF: no se le puede hacer factura ordinaria
    otra = orden_terminada(client, nif=None, tipo="empresa", matricula="5678 DEF")
    r = client.post(f"{API}/ordenes/{otra}/facturar", json={})
    assert r.status_code == 422 and "NIF" in r.json()["detail"]
    # una simplificada (≤ 400 €) sí
    r = client.post(f"{API}/ordenes/{otra}/facturar", json={"tipo": "simplificada"})
    assert r.status_code == 201 and r.json()["codigo"] == f"FS{HOY.year}/00001"

    # orden sin terminar
    cli = client.post(f"{API}/clientes", json={"nombre": "X"}).json()
    veh = client.post(f"{API}/vehiculos", json={"matricula": "9999 ZZZ", "cliente_id": cli["id"]}).json()
    rec = client.post(f"{API}/recepciones", json={"cliente_id": cli["id"], "vehiculo_id": veh["id"],
                      "solicitud_cliente": "x", "finalidad": "reparacion", "renuncia_presupuesto": True}).json()
    abierta = client.post(f"{API}/ordenes", json={"recepcion_id": rec["id"]}).json()
    assert client.post(f"{API}/ordenes/{abierta['id']}/facturar", json={}).status_code == 409


def test_rectificativas_y_compensacion(client):
    preparar_empresa(client)
    f = client.post(f"{API}/ordenes/{orden_terminada(client)}/facturar", json={}).json()

    # parcial: descuento posterior de 10 € de base
    r = client.post(f"{API}/facturas/{f['id']}/rectificativa", json={
        "motivo": "Descuento por demora", "causa": "R1",
        "lineas": [{"descripcion": "Descuento", "cantidad": "1", "precio_unitario": "-10", "tipo_iva": "21"}],
    })
    assert r.status_code == 201, r.text
    r1 = r.json()
    assert r1["codigo"] == f"R{HOY.year}/00001" and r1["total"] == "-12.10"
    assert r1["causa_rectificacion"] == "R1" and r1["factura_rectificada_id"] == f["id"]
    original = client.get(f"{API}/facturas/{f['id']}").json()
    assert original["estado"] == "rectificada"
    # la rectificativa negativa compensa lo pendiente de la original
    assert original["pendiente"] == "84.70" and r1["pendiente"] == "0.00"
    assert original["cobros"][0]["medio"] == "compensacion"

    # no se puede rectificar más de lo facturado
    r = client.post(f"{API}/facturas/{f['id']}/rectificativa", json={
        "motivo": "Exceso", "lineas": [{"descripcion": "x", "cantidad": "1", "precio_unitario": "-100", "tipo_iva": "21"}],
    })
    assert r.status_code == 422
    # ni rectificar una rectificativa
    assert client.post(f"{API}/facturas/{r1['id']}/rectificativa", json={"motivo": "xxx"}).status_code == 409

    # el resto, por el total pendiente: la factura queda anulada
    r = client.post(f"{API}/facturas/{f['id']}/rectificativa", json={
        "motivo": "Resto", "lineas": [{"descripcion": "Anulación", "cantidad": "1", "precio_unitario": "-70", "tipo_iva": "21"}],
    })
    assert r.status_code == 201, r.text
    assert client.get(f"{API}/facturas/{f['id']}").json()["estado"] == "anulada"

    # la orden de una factura anulada se puede volver a facturar
    orden_id = original["orden_reparacion_id"]
    r = client.post(f"{API}/ordenes/{orden_id}/facturar", json={})
    assert r.status_code == 201 and r.json()["numero"] == 2

    # rectificativa total de una simplificada: R5
    s = client.post(f"{API}/ordenes/{orden_terminada(client, matricula='1111 BBB')}/facturar",
                    json={"tipo": "simplificada"}).json()
    r = client.post(f"{API}/facturas/{s['id']}/rectificativa", json={"motivo": "Error en el cliente"})
    assert r.status_code == 201 and r.json()["causa_rectificacion"] == "R5" and r.json()["total"] == "-96.80"
    assert client.get(f"{API}/facturas/{r.json()['id']}/pdf").status_code == 200


def test_cobros_y_caja(client):
    preparar_empresa(client)
    f = client.post(f"{API}/ordenes/{orden_terminada(client)}/facturar", json={}).json()
    url = f"{API}/facturas/{f['id']}/cobros"

    r = client.post(url, json={"importe": "50", "medio": "efectivo"})
    assert r.status_code == 409 and "abrir la caja" in r.json()["detail"]
    caja = client.post(f"{API}/caja/abrir", json={"saldo_inicial": "100"})
    assert caja.status_code == 201
    assert client.post(f"{API}/caja/abrir", json={}).status_code == 409

    assert client.post(url, json={"importe": "200", "medio": "tarjeta"}).status_code == 422  # más de lo pendiente
    r = client.post(url, json={"importe": "50", "medio": "efectivo"})
    assert r.status_code == 201 and r.json()["estado_cobro"] == "parcial"
    r = client.post(url, json={"importe": "46.80", "medio": "tarjeta", "referencia": "TPV 123"})
    assert r.json()["estado_cobro"] == "cobrada" and r.json()["pendiente"] == "0.00"
    assert client.post(url, json={"importe": "1", "medio": "tarjeta"}).status_code == 409

    # anular el cobro en efectivo devuelve el dinero de la caja
    cobro_efectivo = r.json()["cobros"][0]
    assert client.delete(f"{API}/cobros/{cobro_efectivo['id']}").status_code == 200
    assert client.get(f"{API}/facturas/{f['id']}").json()["pendiente"] == "50.00"

    client.post(f"{API}/caja/movimientos", json={"tipo": "salida", "concepto": "Sellos", "importe": "5"})
    actual = client.get(f"{API}/caja/actual").json()
    assert actual["saldo_actual"] == "95.00"
    assert [m["tipo"] for m in actual["movimientos"]] == ["cobro", "anulacion_cobro", "salida"]
    assert actual["resumen_medios"] == {"tarjeta": "46.80"}

    r = client.post(f"{API}/caja/cerrar", json={"saldo_contado": "90"})
    assert r.status_code == 422 and "descuadre" in r.json()["detail"]
    r = client.post(f"{API}/caja/cerrar", json={"saldo_contado": "90", "observaciones": "Falta cambio"})
    assert r.status_code == 200 and r.json()["descuadre"] == "-5.00"
    assert client.get(f"{API}/caja/actual").json() is None
    # la siguiente apertura parte de lo contado
    assert client.post(f"{API}/caja/abrir", json={}).json()["saldo_inicial"] == "90.00"


def test_limite_de_efectivo(client):
    preparar_empresa(client)
    caro = [{"tipo_linea": "recambio", "descripcion": "Motor", "cantidad": "1", "precio_unitario": "1000"}]
    f = client.post(f"{API}/ordenes/{orden_terminada(client, caro)}/facturar", json={}).json()
    client.post(f"{API}/caja/abrir", json={})
    url = f"{API}/facturas/{f['id']}/cobros"
    r = client.post(url, json={"importe": "1000", "medio": "efectivo"})
    assert r.status_code == 422 and "Ley 7/2012" in r.json()["detail"]
    assert client.post(url, json={"importe": "999.99", "medio": "efectivo"}).status_code == 201
    assert client.post(url, json={"importe": "0.01", "medio": "efectivo"}).status_code == 422
    assert client.post(url, json={"importe": "210.01", "medio": "transferencia"}).status_code == 201


def test_proteccion_en_base_de_datos(client):
    preparar_empresa(client)
    f = client.post(f"{API}/ordenes/{orden_terminada(client)}/facturar", json={}).json()
    for sql in (
        f"UPDATE facturas SET total = 1 WHERE id = {f['id']}",
        f"DELETE FROM facturas WHERE id = {f['id']}",
        f"UPDATE lineas_factura SET importe = 1 WHERE factura_id = {f['id']}",
    ):
        with pytest.raises(DBAPIError), engine.begin() as conn:
            conn.execute(text(sql))
    # el estado de cobro sí puede cambiar
    with engine.begin() as conn:
        conn.execute(text(f"UPDATE facturas SET importe_cobrado = 0 WHERE id = {f['id']}"))


def test_empleado_no_factura_ni_cobra(client):
    preparar_empresa(client)
    orden_id = orden_terminada(client)
    mec = cliente_con_rol("mec", "empleado", empleado="Pepe")
    assert mec.post(f"{API}/ordenes/{orden_id}/facturar", json={}).status_code == 403
    assert mec.get(f"{API}/caja/actual").status_code == 403
    assert mec.get(f"{API}/ordenes/{orden_id}").status_code == 404


def test_festivos_en_plazos(client):
    r = client.post(f"{API}/festivos/cargar", json={"comunidad": "Cantabria", "anio": 2027})
    assert r.status_code == 200 and len(r.json()) == 12
    assert client.post(f"{API}/festivos", json={"fecha": "2027-08-16", "descripcion": "San Roque"}).status_code == 201
    assert client.post(f"{API}/festivos", json={"fecha": "2027-08-16", "descripcion": "x"}).status_code == 409

    from app.services.calendario import dias_habiles_entre, sumar_dias_habiles
    from app.db.session import SessionLocal
    from app.services.calendario import festivos

    with SessionLocal() as s:
        fest = festivos(s, date(2027, 1, 1))
    # miércoles 24/03/2027 + 12 hábiles saltando Jueves y Viernes Santo
    assert sumar_dias_habiles(date(2027, 3, 24), 12) == date(2027, 4, 9)
    assert sumar_dias_habiles(date(2027, 3, 24), 12, fest) == date(2027, 4, 13)
    assert dias_habiles_entre(date(2027, 3, 24), date(2027, 3, 29), fest) == 1
