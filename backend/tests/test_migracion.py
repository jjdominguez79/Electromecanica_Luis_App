from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select

from app.migracion.access import Informe, clasificar_linea, leer_csv, migrar
from app.models import Cliente, Factura, Vehiculo
from app.services.nif import es_valido

CLIENTES = """NOMBRE,CIF,DIRECCION
Ana García,12345678-z,C/ Mayor 1
TALLERES PÉREZ SL,B12345678,Pol. Ind. 3
Sin NIF,,
"""
FACTING = """NUMERO,FECHA,CLIENTE,CIF,TOTAL,BASE1,IVA1,MATRICULA
1001,15/03/2024,Ana García,12345678Z,121.00,100.00,21.00,1234 abc
1002,2024-04-02,Cliente Nuevo,,60.50,50.00,10.50,
1003,03/01/2025,TALLERES PÉREZ SL,B12345678,"242,00","200,00",21,9999-XYZ
1003,03/01/2025,Repetida,,1,1,0,
1004,,Sin fecha,,10,10,0,
"""
CONTENID = """REFERENCIA,Codigo,Datos,CANTIDAD,PRECIO
1001,,Mano de obra cambio aceite,1,40
1001,ACE-5W30,Aceite 5W30,4,15
1002,,Lavado,1,50
1003,F-1,Filtro,2,90
"""


def _datos(tmp_path: Path):
    for nombre, contenido in (("Clientes", CLIENTES), ("Facting", FACTING), ("Contenid", CONTENID)):
        (tmp_path / f"{nombre}.csv").write_text(contenido, encoding="cp1252")
    return leer_csv(tmp_path)


def test_nif():
    assert es_valido("12345678Z") and es_valido("A82018474") and es_valido("X1234567L")
    assert not es_valido("12345678A") and not es_valido("B12345678")


def test_clasificar_linea():
    assert clasificar_linea(None, "Mano de obra frenos").value == "mano_obra"
    assert clasificar_linea("MO", "Cambio correa").value == "mano_obra"
    assert clasificar_linea("F-1", "Filtro").value == "recambio"
    assert clasificar_linea(None, "Lavado").value == "otros"


def test_migracion_repetible_y_cuadre(tmp_path, db):
    datos = _datos(tmp_path)
    for _ in range(2):  # repetir la carga no duplica nada
        informe = Informe()
        migrar(db, datos, informe)
        db.commit()

    assert db.scalar(select(func.count()).select_from(Factura)) == 3
    assert db.scalar(select(func.count()).select_from(Cliente)) == 4  # 3 de Clientes + "Cliente Nuevo"
    assert db.scalar(select(func.count()).select_from(Vehiculo)) == 2

    f1001 = db.scalar(select(Factura).where(Factura.numero == 1001))
    assert f1001.serie == "HIST" and f1001.origen == "legacy"
    assert f1001.cliente.nif == "12345678Z"
    assert f1001.vehiculo.matricula == "1234ABC"
    assert [li.tipo_linea for li in f1001.lineas] == ["mano_obra", "recambio"]
    assert all(li.tipo_iva == Decimal(21) for li in f1001.lineas)

    f1002 = db.scalar(select(Factura).where(Factura.numero == 1002))
    assert f1002.lineas[0].tipo_iva == Decimal(21)  # 10,50 / 50 = 21 %

    f1003 = db.scalar(select(Factura).where(Factura.numero == 1003))
    assert f1003.cuota_iva == Decimal("42.00")  # IVA1 = 21 interpretado como porcentaje
    assert informe.contadores["IVA1 interpretado como 21 %"] == 1

    tipos = {i[0] for i in informe.incidencias}
    assert "NIF no válido" in tipos  # B12345678
    assert "número de factura duplicado" in tipos
    assert "factura sin fecha válida" in tipos
    assert "líneas no cuadran con la base" in tipos  # 1003: 180 frente a 200

    assert informe.cuadre[2024]["n"] == 2 and informe.cuadre[2024]["total"] == Decimal("181.50")
    md, csv_path = informe.escribir(tmp_path / "informe")
    assert "| 2025 | 1 | 200.00 | 42.00 | 242.00 |" in md.read_text(encoding="utf-8")
    assert csv_path.exists()
