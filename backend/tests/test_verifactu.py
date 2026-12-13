"""Verifactu: huella, XML validado con el XSD de la AEAT, QR, certificado, envío
(con la AEAT simulada), subsanación y reglas de activación."""

from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import BestAvailableEncryption, pkcs12
from cryptography.x509.oid import NameOID
from lxml import etree
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db.session import SessionLocal, engine
from app.models import RegistroFacturacion
from app.verifactu import cliente, huella, xml
from tests.test_facturacion import API, HOY, orden_terminada

# Casos del documento de la AEAT sobre la huella
CASO1 = "3C464DAF61ACB827C65FDA19F352A4E3BDC2C640E9E9FC4CC058073F38F12F60"
CASO2 = "F7B94CFD8924EDFF273501B01EE5153E4CE8F259766F88CF6ACB8935802A2B97"
CASO3 = "177547C0D57AC74748561D054A9CEC14B4C4EA23D1BEFD6F2E69E3A388F90C68"


def test_huella_casos_aeat():
    c1 = huella.cadena_alta("89890001K", "12345678/G33", "01-01-2024", "F1", "12.35", "123.45", None,
                            "2024-01-01T19:20:30+01:00")
    assert c1 == ("IDEmisorFactura=89890001K&NumSerieFactura=12345678/G33&FechaExpedicionFactura=01-01-2024"
                  "&TipoFactura=F1&CuotaTotal=12.35&ImporteTotal=123.45&Huella="
                  "&FechaHoraHusoGenRegistro=2024-01-01T19:20:30+01:00")
    assert huella.sha256(c1) == CASO1
    c2 = huella.cadena_alta("89890001K", "12345679/G34", "01-01-2024", "F1", "12.35", "123.45", CASO1,
                            "2024-01-01T19:20:35+01:00")
    assert huella.sha256(c2) == CASO2
    c3 = huella.cadena_anulacion("89890001K", "12345679/G34", "01-01-2024", CASO2, "2024-01-01T19:20:40+01:00")
    assert huella.sha256(c3) == CASO3


def certificado_p12(nif="12345678Z", nombre="LUIS", apellidos="MORENO GIL", clave=b"1234", org_nif=None) -> bytes:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    attrs = [x509.NameAttribute(NameOID.COUNTRY_NAME, "ES"),
             x509.NameAttribute(NameOID.SERIAL_NUMBER, f"IDCES-{nif}"),
             x509.NameAttribute(NameOID.GIVEN_NAME, nombre),
             x509.NameAttribute(NameOID.SURNAME, apellidos),
             x509.NameAttribute(NameOID.COMMON_NAME, f"{apellidos} {nombre} - {nif}")]
    if org_nif:
        attrs += [x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ASESORIA SL"),
                  x509.NameAttribute(NameOID.ORGANIZATION_IDENTIFIER, f"VATES-{org_nif}")]
    sujeto = x509.Name(attrs)
    ahora = datetime.now(UTC)
    cert = (x509.CertificateBuilder().subject_name(sujeto).issuer_name(sujeto).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(ahora - timedelta(days=1))
            .not_valid_after(ahora + timedelta(days=700)).sign(key, hashes.SHA256()))
    return pkcs12.serialize_key_and_certificates(b"cert", key, cert, None, BestAvailableEncryption(clave))


def activar(client, **cert):
    r = client.patch(f"{API}/configuracion", json={
        "razon_social": "Luis Moreno Gil", "nif": "12345678Z",
    })
    assert r.status_code == 200, r.text
    r = client.patch(f"{API}/configuracion", json={"verifactu_activo": True})
    assert r.status_code == 422 and "certificado" in r.json()["detail"]
    r = client.post(f"{API}/verifactu/certificado", data={"clave": "mala"},
                    files={"fichero": ("c.p12", certificado_p12(**cert), "application/x-pkcs12")})
    assert r.status_code == 422 and "contraseña" in r.json()["detail"]
    r = client.post(f"{API}/verifactu/certificado", data={"clave": "1234"},
                    files={"fichero": ("c.p12", certificado_p12(**cert), "application/x-pkcs12")})
    assert r.status_code == 200, r.text
    r = client.patch(f"{API}/configuracion", json={"verifactu_activo": True})
    assert r.status_code == 200, r.text
    return r.json()


def respuesta_aeat(lineas: list[tuple[str, str, str, int | None]], estado="Correcto", espera=60) -> bytes:
    filas = "".join(
        f"""<tikR:RespuestaLinea><tikR:IDFactura><tik:IDEmisorFactura>12345678Z</tik:IDEmisorFactura>
        <tik:NumSerieFactura>{num}</tik:NumSerieFactura><tik:FechaExpedicionFactura>{HOY:%d-%m-%Y}</tik:FechaExpedicionFactura>
        </tikR:IDFactura><tikR:Operacion><tik:TipoOperacion>{op}</tik:TipoOperacion></tikR:Operacion>
        <tikR:EstadoRegistro>{est}</tikR:EstadoRegistro>
        {f'<tikR:CodigoErrorRegistro>{cod}</tikR:CodigoErrorRegistro><tikR:DescripcionErrorRegistro>Error {cod}</tikR:DescripcionErrorRegistro>' if cod else ''}
        </tikR:RespuestaLinea>"""
        for num, op, est, cod in lineas
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<env:Envelope xmlns:env="http://schemas.xmlsoap.org/soap/envelope/"><env:Body>
<tikR:RespuestaRegFactuSistemaFacturacion xmlns:tikR="https://www2.agenciatributaria.gob.es/static_files/common/internet/dep/aplicaciones/es/aeat/tike/cont/ws/RespuestaSuministro.xsd" xmlns:tik="{xml.NS_SF}">
<tikR:CSV>A-ABCDEFGH12345</tikR:CSV><tikR:TiempoEsperaEnvio>{espera}</tikR:TiempoEsperaEnvio>
<tikR:EstadoEnvio>{estado}</tikR:EstadoEnvio>{filas}
</tikR:RespuestaRegFactuSistemaFacturacion></env:Body></env:Envelope>""".encode()


@pytest.fixture
def aeat(monkeypatch):
    """Sustituye la llamada SOAP: guarda los sobres enviados y devuelve la respuesta preparada."""

    class Falsa:
        enviados: list[bytes] = []
        respuesta: bytes | Exception = b""

        def __call__(self, entorno, sobre, contexto, timeout=60):
            assert entorno == "pruebas" and contexto is not None
            self.enviados.append(sobre)
            if isinstance(self.respuesta, Exception):
                raise self.respuesta
            return self.respuesta

    falsa = Falsa()
    falsa.enviados = []
    monkeypatch.setattr(cliente, "enviar", falsa)
    return falsa


def test_registro_encadenado_y_valido(client):
    activar(client)
    f1 = client.post(f"{API}/ordenes/{orden_terminada(client)}/facturar", json={}).json()
    f2 = client.post(f"{API}/ordenes/{orden_terminada(client, nif=None, matricula='2222 CCC')}/facturar",
                     json={"tipo": "simplificada"}).json()
    r1, r2 = f1["registros_verifactu"][0], f2["registros_verifactu"][0]
    assert r1["estado"] == "pendiente" and r1["tipo_factura"] == "F1" and r1["huella_anterior"] is None
    assert r2["tipo_factura"] == "F2" and r2["huella_anterior"] == r1["huella"]
    assert f1["estado_verifactu"] == "pendiente"
    assert f1["url_qr"] == (
        "https://prewww2.aeat.es/wlpl/TIKE-CONT/ValidarQR?nif=12345678Z"
        f"&numserie=F{HOY.year}%2F00001&fecha={HOY:%d-%m-%Y}&importe=96.80"
    )
    # la huella guardada es la de los datos guardados
    cadena = huella.cadena_alta("12345678Z", f1["codigo"], f"{HOY:%d-%m-%Y}", "F1", "16.80", "96.80", None,
                                r1["fecha_hora_huso"])
    assert huella.sha256(cadena) == r1["huella"]

    with SessionLocal() as s:
        reg = s.get(RegistroFacturacion, r1["id"])
        el = etree.fromstring(reg.xml.encode())
        ns = {"sf": xml.NS_SF}
        assert el.findtext(".//sf:Destinatarios/sf:IDDestinatario/sf:NIF", namespaces=ns) == "00000000T"
        assert el.findtext(".//sf:Encadenamiento/sf:PrimerRegistro", namespaces=ns) == "S"
        assert el.findtext(".//sf:SistemaInformatico/sf:NIF", namespaces=ns) == "B16916967"
        reg2 = s.get(RegistroFacturacion, r2["id"])
        assert "FacturaSinIdentifDestinatarioArt61d" not in reg2.xml  # F2 sin destinatario
    # rectificativa: R1 por diferencias, referida a la original, validada contra el XSD
    r = client.post(f"{API}/facturas/{f1['id']}/rectificativa", json={"motivo": "Devolución de recambio"})
    reg = r.json()["registros_verifactu"][0]
    assert reg["tipo_factura"] == "R1" and reg["importe_total"] == "-96.80"
    with SessionLocal() as s:
        x = s.get(RegistroFacturacion, reg["id"]).xml
        assert "<sum1:TipoRectificativa>I</sum1:TipoRectificativa>" in x
        assert f"<sum1:NumSerieFactura>{f1['codigo']}</sum1:NumSerieFactura>" in x
    # el PDF lleva el QR
    assert client.get(f"{API}/facturas/{f1['id']}/pdf").status_code == 200

    # los registros no se pueden alterar ni borrar
    with pytest.raises(DBAPIError), engine.begin() as conn:
        conn.execute(text(f"UPDATE verifactu_registros SET huella = 'X' WHERE id = {r1['id']}"))
    with pytest.raises(DBAPIError), engine.begin() as conn:
        conn.execute(text(f"DELETE FROM verifactu_registros WHERE id = {r1['id']}"))


def test_envio_y_subsanacion(client, aeat):
    activar(client)
    f1 = client.post(f"{API}/ordenes/{orden_terminada(client)}/facturar", json={}).json()
    f2 = client.post(f"{API}/ordenes/{orden_terminada(client, matricula='3333 DDD')}/facturar", json={}).json()

    aeat.respuesta = respuesta_aeat(
        [(f1["codigo"], "Alta", "Correcto", None), (f2["codigo"], "Alta", "Incorrecto", 1100)],
        estado="ParcialmenteCorrecto",
    )
    est = client.post(f"{API}/verifactu/enviar").json()
    assert est["pendientes"] == 0 and est["incorrectos"] == 1
    assert est["ultimo_envio"]["csv"] == "A-ABCDEFGH12345" and est["segundos_para_envio"] > 0
    # lo enviado es un sobre SOAP válido según el XSD de la AEAT, con los dos registros
    sobre = etree.fromstring(aeat.enviados[0])
    peticion = sobre.find(f"{{{xml.NS_SOAP}}}Body")[0]
    xml.validar(peticion)
    assert len(peticion.findall(f"{{{xml.NS_LR}}}RegistroFactura")) == 2

    assert client.get(f"{API}/facturas/{f1['id']}").json()["estado_verifactu"] == "correcto"
    malo = client.get(f"{API}/facturas/{f2['id']}").json()["registros_verifactu"][0]
    assert malo["estado"] == "incorrecto" and malo["codigo_error"] == 1100

    # subsanación: nuevo registro encadenado con Subsanacion=S y RechazoPrevio=X
    r = client.post(f"{API}/verifactu/registros/{malo['id']}/subsanar")
    assert r.status_code == 200 and r.json()["subsanacion"] is True
    with SessionLocal() as s:
        x = s.get(RegistroFacturacion, r.json()["id"]).xml
        assert "<sum1:Subsanacion>S</sum1:Subsanacion>" in x and "<sum1:RechazoPrevio>X</sum1:RechazoPrevio>" in x
    assert client.post(f"{API}/verifactu/registros/{malo['id']}/subsanar").status_code == 409

    # control de flujo: hasta que pase el TiempoEsperaEnvio no se vuelve a enviar
    client.post(f"{API}/verifactu/enviar")
    assert len(aeat.enviados) == 1
    with engine.begin() as conn:
        conn.execute(text("UPDATE verifactu_envios SET fecha = fecha - interval '2 minutes'"))
    # un fallo de conexión deja el registro pendiente para reintentar
    aeat.respuesta = cliente.ErrorConexion("sin red")
    est = client.post(f"{API}/verifactu/enviar").json()
    assert est["pendientes"] == 1 and "sin red" in est["ultimo_envio"]["error"]
    with engine.begin() as conn:
        conn.execute(text("UPDATE verifactu_envios SET fecha = fecha - interval '2 minutes'"))
    # duplicado (3000): ya estaba en la AEAT, se da por correcto
    aeat.respuesta = respuesta_aeat([(f2["codigo"], "Alta", "Incorrecto", 3000)], estado="Incorrecto")
    est = client.post(f"{API}/verifactu/enviar").json()
    assert est["pendientes"] == 0 and est["incorrectos"] == 0
    assert client.get(f"{API}/facturas/{f2['id']}").json()["estado_verifactu"] == "correcto"


def test_baja_hasta_fin_de_anio(client, aeat):
    activar(client)
    client.post(f"{API}/ordenes/{orden_terminada(client)}/facturar", json={})
    # sin envíos en el año la baja es inmediata
    r = client.patch(f"{API}/configuracion", json={"verifactu_activo": False})
    assert r.json()["verifactu_activo"] is False and r.json()["verifactu_fin"] is None
    client.patch(f"{API}/configuracion", json={"verifactu_activo": True})
    f = client.get(f"{API}/facturas").json()["items"][0]
    aeat.respuesta = respuesta_aeat([(f["codigo"], "Alta", "Correcto", None)])
    client.post(f"{API}/verifactu/enviar")
    # tras remitir, la baja se aplaza al 31/12
    r = client.patch(f"{API}/configuracion", json={"verifactu_activo": False})
    assert r.json()["verifactu_activo"] is True and r.json()["verifactu_fin"] == f"{HOY.year}-12-31"
    assert client.get(f"{API}/verifactu/estado").json()["vigente"] is True
    # no se puede quitar el certificado ni cambiar de entorno con pendientes
    assert client.delete(f"{API}/verifactu/certificado").status_code == 409


def test_certificado_de_representante(client, aeat):
    est = activar(client, nif="11111111H", nombre="ANA", apellidos="ASESORA", org_nif="B12345674")
    estado = client.get(f"{API}/verifactu/estado").json()
    assert estado["certificado_nif"] == "B12345674" and estado["actua_como_representante"] is True
    f = client.post(f"{API}/ordenes/{orden_terminada(client)}/facturar", json={}).json()
    aeat.respuesta = respuesta_aeat([(f["codigo"], "Alta", "Correcto", None)])
    client.post(f"{API}/verifactu/enviar")
    cab = etree.fromstring(aeat.enviados[0]).find(f".//{{{xml.NS_LR}}}Cabecera")
    assert cab.findtext(f"{{{xml.NS_SF}}}Representante/{{{xml.NS_SF}}}NIF") == "B12345674"
    assert cab.findtext(f"{{{xml.NS_SF}}}ObligadoEmision/{{{xml.NS_SF}}}NIF") == "12345678Z"
    assert est["verifactu_tiene_certificado"] is True and "verifactu_certificado" not in est


def test_declaracion_responsable(client):
    r = client.get(f"{API}/verifactu/declaracion")
    assert r.status_code == 200, r.text
    d = r.json()
    valores = {a["titulo"]: a["valor"] for a in d["apartados"]}
    assert valores["Productor"] == "ASESORIA GESTINEM SL, NIF B16916967"
    assert "39002 Santander" in valores["Dirección de contacto del productor"]
    assert valores["Versión"] in d["texto"]
    # El productor ya no se configura por instalación
    assert "sif_productor_nif" not in client.get(f"{API}/configuracion").json()
