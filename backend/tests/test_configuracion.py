API = "/api/v1/configuracion"


def test_fiscalidad_por_defecto(client):
    c = client.get(API).json()
    assert c["forma_juridica"] == "autonomo"
    assert c["tributacion_renta"] == "irpf_directa"
    assert c["regimen_iva"] == "general"
    assert c["verifactu_activo"] is False
    assert c["programa_contable"] == "a3"


def test_paso_de_autonomo_a_sociedad(client):
    r = client.patch(API, json={"razon_social": "Luis Moreno Gil", "nif": "12345678-z",
                                "comunidad_autonoma": "Cantabria"})
    assert r.status_code == 200, r.text
    assert r.json()["nif"] == "12345678Z"

    # Una sociedad no puede tributar por IRPF ni tener NIF de persona física
    r = client.patch(API, json={"forma_juridica": "sociedad"})
    assert r.status_code == 422
    assert "Impuesto sobre Sociedades" in r.json()["detail"]
    r = client.patch(API, json={"forma_juridica": "sociedad", "tributacion_renta": "impuesto_sociedades"})
    assert r.status_code == 422 and "persona jurídica" in r.json()["detail"]

    r = client.patch(API, json={"forma_juridica": "sociedad", "tributacion_renta": "impuesto_sociedades",
                                "razon_social": "Electromecánica Luis, S.L.", "nif": "B12345674"})
    assert r.status_code == 200, r.text
    assert client.get(API).json()["forma_juridica"] == "sociedad"


def test_coherencia_iva_y_verifactu(client):
    r = client.patch(API, json={"regimen_iva": "simplificado"})
    assert r.status_code == 422 and "módulos" in r.json()["detail"]
    r = client.patch(API, json={"regimen_iva": "simplificado", "tributacion_renta": "irpf_objetiva"})
    assert r.status_code == 200
    r = client.patch(API, json={"verifactu_activo": True})
    assert r.status_code == 422 and "Verifactu" in r.json()["detail"]
