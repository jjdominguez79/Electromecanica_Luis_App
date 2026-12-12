"""Cobros de facturas y caja.

- Límite de pagos en efectivo: en operaciones en las que interviene un empresario o
  profesional no puede pagarse en efectivo un importe igual o superior a 1.000 €
  (art. 7 Ley 7/2012, redacción de la Ley 11/2021). En una factura de 1.000 € o más,
  la parte en efectivo debe quedar por debajo de ese importe; el resto, por banco.
  (La excepción de 10.000 € para particulares no residentes no se contempla.)
- Los cobros en efectivo exigen caja abierta y generan su movimiento de caja.
- Un cobro no se borra: se anula, y si era en efectivo se anota la salida en la
  caja abierta.
"""

from collections import defaultdict
from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cobro, Factura, MovimientoCaja, SesionCaja, Usuario
from app.models.enums import EstadoFactura, MedioPago, TipoMovimientoCaja
from app.schemas.factura import CobroIn

LIMITE_EFECTIVO = Decimal("1000.00")
SIGNO = {
    TipoMovimientoCaja.ENTRADA: 1,
    TipoMovimientoCaja.SALIDA: -1,
    TipoMovimientoCaja.RETIRADA: -1,
}


def _error(msg: str, codigo: int = status.HTTP_409_CONFLICT) -> HTTPException:
    return HTTPException(codigo, msg)


def caja_abierta(db: Session, bloquear: bool = False) -> SesionCaja | None:
    stmt = select(SesionCaja).where(SesionCaja.cerrada_en.is_(None))
    if bloquear:
        stmt = stmt.with_for_update()
    return db.scalars(stmt).first()


def efectivo_de(factura: Factura) -> Decimal:
    return sum(
        (Decimal(c.importe) for c in factura.cobros if c.medio == MedioPago.EFECTIVO and not c.anulado),
        Decimal("0.00"),
    )


def registrar_cobro(db: Session, factura: Factura, datos: CobroIn, yo: Usuario) -> Cobro:
    if factura.origen == "legacy":
        raise _error("Las facturas históricas no admiten cobros: su cobro se gestionó en la aplicación anterior")
    if factura.estado == EstadoFactura.BORRADOR:
        raise _error("La factura no está emitida")
    pendiente = factura.pendiente
    importe = Decimal(datos.importe)
    if pendiente == 0:
        raise _error("La factura no tiene importe pendiente")
    if (importe > 0) != (pendiente > 0):
        raise _error("El signo del importe no corresponde: en una rectificativa negativa se registra una devolución",
                     status.HTTP_422_UNPROCESSABLE_CONTENT)
    if abs(importe) > abs(pendiente):
        raise _error(f"El importe supera lo pendiente ({pendiente} €)", status.HTTP_422_UNPROCESSABLE_CONTENT)

    sesion = None
    if datos.medio == MedioPago.EFECTIVO:
        if abs(Decimal(factura.total)) >= LIMITE_EFECTIVO and abs(efectivo_de(factura) + importe) >= LIMITE_EFECTIVO:
            raise _error(
                "Límite de pagos en efectivo: en operaciones de 1.000 € o más con un empresario, la parte "
                "en efectivo debe ser inferior a 1.000 € (art. 7 Ley 7/2012). Cobra el resto por banco o tarjeta.",
                status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        sesion = caja_abierta(db, bloquear=True)
        if sesion is None:
            raise _error("Para cobrar en efectivo hay que abrir la caja")

    cobro = Cobro(
        factura_id=factura.id,
        fecha=datos.fecha or date.today(),
        importe=importe,
        medio=datos.medio.value,
        referencia=datos.referencia,
        notas=datos.notas,
        sesion_caja_id=sesion.id if sesion else None,
        usuario_id=yo.id,
    )
    factura.cobros.append(cobro)
    factura.importe_cobrado = Decimal(factura.importe_cobrado or 0) + importe
    db.flush()
    if sesion is not None:
        db.add(
            MovimientoCaja(
                sesion_id=sesion.id,
                tipo=TipoMovimientoCaja.COBRO.value,
                concepto=f"{'Cobro' if importe > 0 else 'Devolución'} factura {factura.codigo} ({factura.nombre_cliente})",
                importe=importe,
                cobro_id=cobro.id,
                usuario_id=yo.id,
            )
        )
    return cobro


def anular_cobro(db: Session, cobro: Cobro, yo: Usuario) -> None:
    if cobro.anulado:
        raise _error("El cobro ya está anulado")
    if cobro.medio == MedioPago.COMPENSACION:
        raise _error("Una compensación con rectificativa no se anula")
    if cobro.medio == MedioPago.EFECTIVO:
        sesion = caja_abierta(db, bloquear=True)
        if sesion is None or sesion.id != cobro.sesion_caja_id:
            raise _error("El cobro en efectivo es de una caja ya cerrada: registra una salida de caja y un nuevo cobro")
        db.add(
            MovimientoCaja(
                sesion_id=sesion.id,
                tipo=TipoMovimientoCaja.ANULACION_COBRO.value,
                concepto=f"Anulación de cobro de la factura {cobro.factura.codigo}",
                importe=-Decimal(cobro.importe),
                cobro_id=cobro.id,
                usuario_id=yo.id,
            )
        )
    cobro.anulado = True
    cobro.anulado_en = datetime.now(UTC)
    cobro.factura.importe_cobrado = Decimal(cobro.factura.importe_cobrado) - Decimal(cobro.importe)


# --- Caja ---


def abrir_caja(db: Session, saldo_inicial: Decimal | None, yo: Usuario) -> SesionCaja:
    if caja_abierta(db) is not None:
        raise _error("Ya hay una caja abierta")
    if saldo_inicial is None:
        anterior = db.scalars(
            select(SesionCaja).where(SesionCaja.cerrada_en.is_not(None)).order_by(SesionCaja.id.desc()).limit(1)
        ).first()
        saldo_inicial = anterior.saldo_contado if anterior else Decimal("0.00")
    sesion = SesionCaja(saldo_inicial=saldo_inicial, usuario_apertura_id=yo.id, movimientos=[])
    db.add(sesion)
    db.flush()
    return sesion


def movimiento_manual(db: Session, tipo: TipoMovimientoCaja, concepto: str, importe: Decimal, yo: Usuario) -> MovimientoCaja:
    sesion = caja_abierta(db, bloquear=True)
    if sesion is None:
        raise _error("No hay ninguna caja abierta")
    valor = Decimal(importe) * SIGNO[tipo]
    if valor < 0 and sesion.saldo_actual + valor < 0:
        raise _error(f"No hay suficiente efectivo en caja (saldo {sesion.saldo_actual} €)")
    m = MovimientoCaja(sesion_id=sesion.id, tipo=tipo.value, concepto=concepto, importe=valor, usuario_id=yo.id)
    sesion.movimientos.append(m)
    db.flush()
    return m


def cerrar_caja(db: Session, saldo_contado: Decimal, observaciones: str | None, yo: Usuario) -> SesionCaja:
    sesion = caja_abierta(db, bloquear=True)
    if sesion is None:
        raise _error("No hay ninguna caja abierta")
    sesion.saldo_teorico = sesion.saldo_actual
    sesion.saldo_contado = saldo_contado
    sesion.descuadre = Decimal(saldo_contado) - sesion.saldo_teorico
    if sesion.descuadre != 0 and not observaciones:
        raise _error(
            f"Hay un descuadre de {sesion.descuadre} €: explica el motivo en observaciones",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    sesion.observaciones = observaciones
    sesion.cerrada_en = datetime.now(UTC)
    sesion.usuario_cierre_id = yo.id
    db.flush()
    return sesion


def resumen_medios(db: Session, sesion: SesionCaja) -> dict[str, Decimal]:
    """Cobros por medio de pago desde la apertura hasta el cierre (o ahora)."""
    hasta = sesion.cerrada_en or datetime.now(UTC)
    cobros = db.scalars(
        select(Cobro).where(Cobro.creado_en >= sesion.abierta_en, Cobro.creado_en <= hasta, Cobro.anulado.is_(False))
    )
    total: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for c in cobros:
        total[c.medio] += Decimal(c.importe)
    return dict(total)
