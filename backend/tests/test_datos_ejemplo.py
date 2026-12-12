from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.datos_ejemplo.generador import base_vacia, cargar_todo, exportar_sqlite
from app.importacion.motor import RE_MATRICULA
from app.models import Cliente, ConfiguracionTaller, Factura, OrdenReparacion, ParteTrabajo, Presupuesto, Recepcion, Usuario, Vehiculo
from app.services.nif import es_valido

HOY = date(2026, 12, 10)  # jueves


def test_base_de_ejemplo(db, tmp_path):
    assert base_vacia(db)
    resultado = cargar_todo(db, semilla=7, hoy=HOY, anios_historico=1)
    db.commit()
    assert not base_vacia(db)

    clientes = db.scalars(select(Cliente)).all()
    assert len(clientes) >= 90
    # Solo el cliente antiguo con la errata deliberada del histórico tiene NIF no válido
    assert len([c for c in clientes if c.nif and not es_valido(c.nif)]) == 1
    assert {c.tipo for c in clientes} == {"particular", "empresa", "flota"}  # apenas hay flotas

    vehiculos = db.scalars(select(Vehiculo)).all()
    assert len(vehiculos) >= 100
    assert all(RE_MATRICULA.match(v.matricula) for v in vehiculos)
    assert all(len(v.bastidor) == 17 for v in vehiculos if v.bastidor)

    # Histórico importado con el mismo motor que usará el taller
    informe = resultado["informe"]
    assert informe.contadores["facturas cargadas"] > 300
    assert [i[0] for i in informe.incidencias] == ["NIF no válido"]  # errata deliberada
    for f in db.scalars(select(Factura).limit(200)):
        assert f.serie == "HIST" and f.origen == "legacy"
        assert f.base_imponible + f.cuota_iva == f.total
        assert sum(li.importe for li in f.lineas) == f.base_imponible

    # Trabajo en curso en todos los estados habituales
    estados = set(db.scalars(select(OrdenReparacion.estado)))
    assert {"abierta", "en_curso", "espera_piezas", "terminada", "entregada"} <= estados
    estados_p = set(db.scalars(select(Presupuesto.estado)))
    assert {"borrador", "enviado", "aceptado", "rechazado"} <= estados_p
    assert db.scalar(select(func.count()).select_from(ParteTrabajo).where(ParteTrabajo.fin.is_(None))) >= 1
    assert db.scalar(select(func.count()).select_from(Recepcion)) >= 14
    assert db.scalar(select(func.count()).select_from(Usuario)) == 6
    for o in db.scalars(select(OrdenReparacion)):
        assert o.total == o.base_imponible + o.cuota_iva
        assert o.total >= Decimal(0)

    conf = db.get(ConfiguracionTaller, 1)
    assert conf.comunidad_autonoma == "Cantabria" and conf.forma_juridica == "autonomo"
    assert conf.tributacion_renta == "irpf_directa" and not conf.verifactu_activo
    assert es_valido(conf.nif) and conf.nif[0].isdigit()
    assert all(c.codigo_postal.startswith("39") for c in clientes if c.codigo_postal)

    ruta = exportar_sqlite(resultado["historico"], tmp_path / "anterior.sqlite")
    assert ruta.stat().st_size > 10_000


def test_misma_semilla_mismos_datos(db):
    a = cargar_todo(db, semilla=3, hoy=HOY, historico=False)
    db.rollback()
    b = cargar_todo(db, semilla=3, hoy=HOY, historico=False)
    db.rollback()
    assert [c.nif for c in a["mundo"].clientes] == [c.nif for c in b["mundo"].clientes]
    assert a["historico"]["Facting"] == b["historico"]["Facting"]
