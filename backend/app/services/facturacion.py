"""Emisión de facturas desde la orden de reparación y facturas rectificativas.

Referencias: Ley 37/1992 (LIVA), RD 1619/2012 (Reglamento de facturación) y
RD 1007/2023 (Verifactu).

- Series por tipo de documento y ejercicio: F (ordinarias), FS (simplificadas) y
  R (rectificativas), numeradas sin huecos (art. 6.1.a RD 1619/2012). Las
  rectificativas van en serie propia (art. 15.5).
- Dentro de una serie la fecha no puede ser anterior a la de la última factura
  (la numeración debe seguir el orden cronológico) ni posterior a hoy.
- Factura simplificada: solo hasta 400 € IVA incluido (art. 4.1).
- Rectificativa por diferencias (TipoRectificativa = I). Por el total se anula la
  original; en parte, la original queda «rectificada».
- La serie HIST (facturas importadas) nunca se envía a la AEAT; sí se puede
  rectificar una factura histórica.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, object_session

from app.models import (
    Cliente,
    Cobro,
    ConfiguracionTaller,
    Factura,
    LineaFactura,
    OrdenReparacion,
    Usuario,
)
from app.models.enums import (
    CausaRectificacion,
    EstadoFactura,
    EstadoOrden,
    MedioPago,
    TipoCliente,
    TipoDocumento,
    TipoFactura,
)
from app.schemas.factura import FacturarOrdenIn, RectificativaIn
from app.services import nif as nifs
from app.services.ejercicios import exigir_abierto
from app.services.importes import importe_linea, redondear, totales
from app.services.numeracion import SERIES_POR_DEFECTO, siguiente_numero
from app.verifactu import servicio as verifactu

LIMITE_SIMPLIFICADA = Decimal("400.00")
DOC_POR_TIPO = {
    TipoFactura.ORDINARIA: TipoDocumento.FACTURA,
    TipoFactura.SIMPLIFICADA: TipoDocumento.FACTURA_SIMPLIFICADA,
    TipoFactura.RECTIFICATIVA: TipoDocumento.FACTURA_RECTIFICATIVA,
}


def _error(msg: str, codigo: int = status.HTTP_409_CONFLICT) -> HTTPException:
    return HTTPException(codigo, msg)


def orden_facturas(orden: OrdenReparacion) -> list[Factura]:
    db = object_session(orden)
    if db is None or orden.id is None:
        return []
    return list(db.scalars(select(Factura).where(Factura.orden_reparacion_id == orden.id).order_by(Factura.id)))


def _comprobar_fecha(db: Session, serie: str, fecha: date) -> None:
    hoy = date.today()
    if fecha > hoy:
        raise _error("La fecha de la factura no puede ser posterior a hoy", status.HTTP_422_UNPROCESSABLE_ENTITY)
    ultima = db.scalar(select(func.max(Factura.fecha)).where(Factura.serie == serie, Factura.origen == "app"))
    if ultima and fecha < ultima:
        raise _error(
            f"La serie {serie} ya tiene facturas del {ultima:%d/%m/%Y}: la fecha no puede ser anterior "
            "porque la numeración debe seguir el orden de expedición"
        )


def _numerar(db: Session, f: Factura, tipo: TipoFactura, codigo: str | None = None) -> None:
    doc = DOC_POR_TIPO[tipo]
    ejercicio = exigir_abierto(db, f.fecha)
    codigo = (codigo or SERIES_POR_DEFECTO[doc]).strip().upper()
    serie_prevista = f"{codigo}{ejercicio.anio}"
    _comprobar_fecha(db, serie_prevista, f.fecha)
    try:
        f.serie, f.numero = siguiente_numero(db, doc, f.fecha, codigo, crear=False)
    except ValueError as exc:
        raise _error(str(exc), status.HTTP_422_UNPROCESSABLE_ENTITY) from exc
    f.ejercicio = ejercicio.anio


def _emitir(db: Session, f: Factura, conf: ConfiguracionTaller, yo: Usuario) -> None:
    f.estado = EstadoFactura.EMITIDA.value
    f.origen = "app"
    f.emitida_en = datetime.now(UTC)
    f.usuario_id = yo.id
    db.add(f)
    db.flush()
    if verifactu.vigente(conf, f.fecha):
        try:
            verifactu.generar_alta(db, f, conf)
        except ValueError as e:  # XML que no cumple el esquema: no se emite
            raise _error(f"No se puede generar el registro Verifactu: {e}", status.HTTP_422_UNPROCESSABLE_ENTITY)


def facturar_orden(
    db: Session, orden: OrdenReparacion, datos: FacturarOrdenIn, conf: ConfiguracionTaller, yo: Usuario
) -> Factura:
    if not (conf.razon_social and conf.nif):
        raise _error("Antes de facturar hay que completar la razón social y el NIF en Empresa")
    vigentes = [x for x in orden_facturas(orden) if x.estado != EstadoFactura.ANULADA and x.tipo != TipoFactura.RECTIFICATIVA]
    if vigentes:
        raise _error(f"La orden ya está facturada en la factura {vigentes[0].codigo}")
    if orden.estado not in (EstadoOrden.TERMINADA, EstadoOrden.ENTREGADA, EstadoOrden.FACTURADA):
        raise _error("Solo se factura una orden terminada o entregada")
    if not orden.lineas:
        raise _error("La orden no tiene conceptos que facturar")
    cliente = db.get(Cliente, orden.cliente_id)
    nif = nifs.normalizar(orden.nif_cliente)
    if nif and not nifs.es_valido(nif):
        raise _error(f"El NIF del cliente ({nif}) no es válido: corrígelo en la ficha y vuelve a intentarlo",
                     status.HTTP_422_UNPROCESSABLE_ENTITY)
    if datos.tipo == TipoFactura.ORDINARIA and cliente and cliente.tipo != TipoCliente.PARTICULAR and not nif:
        raise _error("Para facturar a una empresa hace falta su NIF (art. 6.1.d RD 1619/2012)",
                     status.HTTP_422_UNPROCESSABLE_ENTITY)

    fecha = datos.fecha or date.today()
    f = Factura(
        fecha=fecha,
        tipo=datos.tipo.value,
        cliente_id=orden.cliente_id,
        vehiculo_id=orden.vehiculo_id,
        orden_reparacion_id=orden.id,
        nombre_cliente=orden.nombre_cliente,
        nif_cliente=nif,
        direccion_cliente=orden.direccion_cliente,
        matricula=orden.matricula,
        fecha_operacion=datos.fecha_operacion if datos.fecha_operacion and datos.fecha_operacion != fecha else None,
        descripcion_operacion=datos.descripcion_operacion
        or f"Reparación del vehículo {orden.matricula} (orden {orden.codigo})",
        forma_pago=(datos.forma_pago.value if datos.forma_pago else None) or (cliente.forma_pago if cliente else None),
        fecha_vencimiento=datos.fecha_vencimiento
        or (fecha + timedelta(days=cliente.dias_pago) if cliente and cliente.dias_pago else fecha),
        importe_cobrado=Decimal("0.00"),
        lineas=[
            LineaFactura(
                orden=i,
                tipo_linea=li.tipo_linea,
                codigo=li.codigo,
                descripcion=li.descripcion,
                cantidad=li.cantidad,
                precio_unitario=li.precio_unitario,
                descuento=li.descuento,
                tipo_iva=li.tipo_iva,
                importe=li.importe,
            )
            for i, li in enumerate(orden.lineas, start=1)
        ],
    )
    f.base_imponible, f.cuota_iva, f.total = totales(f.lineas)
    if f.total <= 0:
        raise _error("El total a facturar debe ser positivo")
    if datos.tipo == TipoFactura.SIMPLIFICADA and f.total > LIMITE_SIMPLIFICADA:
        raise _error(
            f"Una factura simplificada solo puede emitirse hasta {LIMITE_SIMPLIFICADA} € IVA incluido "
            "(art. 4.1 RD 1619/2012): emite factura ordinaria",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    _numerar(db, f, datos.tipo, datos.serie_codigo)
    _emitir(db, f, conf, yo)
    orden.estado = EstadoOrden.FACTURADA.value
    return f


def rectificar(db: Session, original: Factura, datos: RectificativaIn, conf: ConfiguracionTaller, yo: Usuario) -> Factura:
    if original.tipo == TipoFactura.RECTIFICATIVA:
        raise _error("No se rectifica una rectificativa: rectifica la factura original")
    if original.estado == EstadoFactura.ANULADA:
        raise _error("La factura ya está anulada por una rectificativa")
    if original.estado == EstadoFactura.BORRADOR:
        raise _error("Un borrador no se rectifica")
    causa = CausaRectificacion.R5 if original.tipo == TipoFactura.SIMPLIFICADA else datos.causa
    if causa == CausaRectificacion.R5 and original.tipo != TipoFactura.SIMPLIFICADA:
        raise _error("R5 solo se usa para rectificar facturas simplificadas", status.HTTP_422_UNPROCESSABLE_ENTITY)

    total = datos.lineas is None
    if total:
        lineas = [
            LineaFactura(
                orden=li.orden,
                tipo_linea=li.tipo_linea,
                codigo=li.codigo,
                descripcion=li.descripcion,
                cantidad=-Decimal(li.cantidad),
                precio_unitario=li.precio_unitario,
                descuento=li.descuento,
                tipo_iva=li.tipo_iva,
                importe=-Decimal(li.importe),
            )
            for li in original.lineas
        ]
        if not lineas:  # histórica sin líneas: una por tipo de IVA no es posible, una global
            lineas = [
                LineaFactura(
                    orden=1, tipo_linea="otros", descripcion=f"Anulación de la factura {original.codigo}",
                    cantidad=Decimal(-1), precio_unitario=original.base_imponible, descuento=Decimal(0),
                    tipo_iva=_tipo_medio(original), importe=-Decimal(original.base_imponible),
                )
            ]
    else:
        lineas = [
            LineaFactura(
                orden=i,
                tipo_linea=li.tipo_linea.value,
                codigo=li.codigo,
                descripcion=li.descripcion,
                cantidad=li.cantidad,
                precio_unitario=li.precio_unitario,
                descuento=li.descuento,
                tipo_iva=li.tipo_iva,
                importe=importe_linea(li.cantidad, li.precio_unitario, li.descuento),
            )
            for i, li in enumerate(datos.lineas, start=1)
        ]
        if not lineas:
            raise _error("Indica al menos una línea de diferencias", status.HTTP_422_UNPROCESSABLE_ENTITY)

    r = Factura(
        fecha=date.today(),
        tipo=TipoFactura.RECTIFICATIVA.value,
        cliente_id=original.cliente_id,
        vehiculo_id=original.vehiculo_id,
        orden_reparacion_id=original.orden_reparacion_id,
        nombre_cliente=original.nombre_cliente,
        nif_cliente=original.nif_cliente,
        direccion_cliente=original.direccion_cliente,
        matricula=original.matricula,
        factura_rectificada_id=original.id,
        factura_rectificada=original,
        causa_rectificacion=causa.value,
        tipo_rectificativa="I",
        motivo_rectificacion=datos.motivo,
        descripcion_operacion=f"Rectificación de la factura {original.codigo}: {datos.motivo}",
        forma_pago=original.forma_pago,
        fecha_vencimiento=date.today(),
        importe_cobrado=Decimal("0.00"),
        lineas=lineas,
    )
    r.base_imponible, r.cuota_iva, r.total = totales(lineas)
    if r.total == 0:
        raise _error("La rectificación no cambia el importe", status.HTTP_422_UNPROCESSABLE_ENTITY)
    # Lo ya rectificado no puede dejar la factura en negativo
    previas = db.scalar(
        select(func.coalesce(func.sum(Factura.total), 0)).where(Factura.factura_rectificada_id == original.id)
    )
    neto = Decimal(original.total) + Decimal(previas) + r.total
    if neto < 0:
        raise _error(
            f"La rectificación supera el importe pendiente de rectificar ({redondear(Decimal(original.total) + Decimal(previas))} €)",
            status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    _numerar(db, r, TipoFactura.RECTIFICATIVA)
    _emitir(db, r, conf, yo)
    original.estado = (EstadoFactura.ANULADA if neto == 0 else EstadoFactura.RECTIFICADA).value
    _compensar(db, original, r, yo)
    return r


def _tipo_medio(f: Factura) -> Decimal:
    if not f.base_imponible:
        return Decimal(0)
    return redondear(Decimal(f.cuota_iva) / Decimal(f.base_imponible) * 100)


def _compensar(db: Session, original: Factura, r: Factura, yo: Usuario) -> None:
    """Si la original tiene importe pendiente, la rectificativa negativa lo cancela:
    se anotan dos cobros de compensación, sin movimiento de dinero."""
    if original.origen == "legacy" or r.total >= 0:
        return
    importe = min(original.pendiente, -Decimal(r.total))
    if importe <= 0:
        return
    hoy = date.today()
    nota = f"Compensación {original.codigo} / {r.codigo}"
    for factura, valor in ((original, importe), (r, -importe)):
        db.add(Cobro(factura_id=factura.id, fecha=hoy, importe=valor, medio=MedioPago.COMPENSACION.value,
                     notas=nota, usuario_id=yo.id))
        factura.importe_cobrado = Decimal(factura.importe_cobrado or 0) + valor
