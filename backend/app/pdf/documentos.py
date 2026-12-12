"""Documentos en PDF: resguardo de depósito, presupuesto y orden de trabajo.

Los textos legales siguen el RD 1457/1986. Las cláusulas que afectan a los
derechos del usuario no pueden imprimirse en letra menor de 1,5 mm (art. 12.3):
se usa un cuerpo mínimo de 7 pt (≈ 2,5 mm de altura de línea).
"""

from datetime import datetime
from decimal import Decimal
from io import BytesIO
from zoneinfo import ZoneInfo

from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import ConfiguracionTaller, OrdenReparacion, Presupuesto, Recepcion

ZONA = ZoneInfo("Europe/Madrid")
_ss = getSampleStyleSheet()
NORMAL = ParagraphStyle("n", parent=_ss["Normal"], fontSize=9, leading=11.5)
PEQ = ParagraphStyle("p", parent=NORMAL, fontSize=7, leading=9)
TITULO = ParagraphStyle("t", parent=_ss["Heading1"], fontSize=15, spaceAfter=2)
SUB = ParagraphStyle("s", parent=_ss["Heading3"], fontSize=10, spaceBefore=6, spaceAfter=2)
DER = ParagraphStyle("d", parent=NORMAL, alignment=TA_RIGHT)

NIVEL_COMBUSTIBLE = {"reserva": "Reserva", "1/4": "1/4", "1/2": "1/2", "3/4": "3/4", "lleno": "Lleno"}
TIPO_LINEA = {"mano_obra": "Mano de obra", "recambio": "Recambio", "otros": "Otros"}


def respuesta_pdf(contenido: bytes, nombre: str) -> Response:
    return Response(
        contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{nombre}"'},
    )


def _e(texto: str | None) -> str:
    """Escapa texto libre para Paragraph y conserva saltos de línea."""
    if not texto:
        return ""
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def _euros(v: Decimal | None) -> str:
    if v is None:
        return ""
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} €"


def _num(v: Decimal) -> str:
    return f"{v.normalize():f}".replace(".", ",")


def _fecha(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, datetime):
        return v.astimezone(ZONA).strftime("%d/%m/%Y %H:%M")
    return v.strftime("%d/%m/%Y")


def _cabecera(conf: ConfiguracionTaller, titulo: str, codigo: str, fecha: str) -> list:
    nombre = conf.nombre_comercial or conf.razon_social or "Taller"
    lineas = [f"<b>{_e(nombre)}</b>"]
    if conf.nombre_comercial and conf.razon_social:
        lineas.append(_e(conf.razon_social))
    lineas.append(f"NIF: {_e(conf.nif)}")
    direccion = ", ".join(p for p in (conf.direccion, conf.codigo_postal, conf.poblacion, conf.provincia) if p)
    if direccion:
        lineas.append(_e(direccion))
    contacto = " · ".join(p for p in (conf.telefono, conf.email) if p)
    if contacto:
        lineas.append(_e(contacto))
    if conf.registro_industrial:
        lineas.append(f"Nº registro industrial: {_e(conf.registro_industrial)}")
    if conf.especialidades:
        lineas.append(f"Especialidades: {_e(conf.especialidades)}")
    izquierda = Paragraph("<br/>".join(lineas), NORMAL)
    derecha = Paragraph(f"<font size=14><b>{titulo}</b></font><br/><br/>Nº <b>{codigo}</b><br/>{fecha}", DER)
    t = Table([[izquierda, derecha]], colWidths=[105 * mm, 75 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return [t, Spacer(1, 4 * mm)]


def _bloque_cliente_vehiculo(doc, km=None, extra: list[tuple[str, str]] | None = None) -> Table:
    cliente = [
        f"<b>Cliente:</b> {_e(doc.nombre_cliente)}",
        f"<b>NIF:</b> {_e(doc.nif_cliente) or '—'}",
        f"<b>Dirección:</b> {_e(doc.direccion_cliente) or '—'}",
        f"<b>Teléfono:</b> {_e(doc.telefono_cliente) or '—'}",
    ]
    vehiculo = [
        f"<b>Matrícula:</b> {_e(doc.matricula)}",
        f"<b>Vehículo:</b> {_e(doc.descripcion_vehiculo) or '—'}",
        f"<b>Kilómetros:</b> {km if km is not None else '—'}",
    ]
    for etiqueta, valor in extra or []:
        vehiculo.append(f"<b>{etiqueta}:</b> {valor}")
    t = Table(
        [[Paragraph("<br/>".join(cliente), NORMAL), Paragraph("<br/>".join(vehiculo), NORMAL)]],
        colWidths=[95 * mm, 85 * mm],
    )
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def _tabla_lineas(lineas, con_precios: bool = True) -> Table:
    if con_precios:
        filas = [["Concepto", "Tipo", "Cant./h", "Precio", "Dto. %", "Importe"]]
        for li in lineas:
            filas.append(
                [
                    Paragraph(_e(li.descripcion) + (f" <font size=7>({_e(li.codigo)})</font>" if li.codigo else ""), NORMAL),
                    TIPO_LINEA.get(li.tipo_linea, li.tipo_linea),
                    _num(li.cantidad),
                    _euros(li.precio_unitario),
                    _num(li.descuento) if li.descuento else "",
                    _euros(li.importe),
                ]
            )
        anchos = [74 * mm, 24 * mm, 16 * mm, 24 * mm, 14 * mm, 28 * mm]
    else:
        filas = [["Concepto", "Tipo", "Cant./h", "Hecho"]]
        for li in lineas:
            filas.append([Paragraph(_e(li.descripcion), NORMAL), TIPO_LINEA.get(li.tipo_linea, li.tipo_linea), _num(li.cantidad), "[   ]"])
        anchos = [116 * mm, 28 * mm, 18 * mm, 18 * mm]
    t = Table(filas, colWidths=anchos, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e0e0")),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return t


def _totales(desglose, total: Decimal) -> Table:
    filas = []
    for d in desglose:
        filas.append([f"Base imponible al {_num(d['tipo_iva'])} %", _euros(d["base"])])
        filas.append([f"IVA {_num(d['tipo_iva'])} %", _euros(d["cuota"])])
    filas.append(["TOTAL", _euros(total)])
    t = Table(filas, colWidths=[50 * mm, 30 * mm], hAlign="RIGHT")
    t.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("LINEABOVE", (0, -1), (-1, -1), 0.75, colors.black),
            ]
        )
    )
    return t


def _firmas(izq: str, der: str) -> Table:
    t = Table([[izq, der], ["\n\n\n", "\n\n\n"]], colWidths=[90 * mm, 90 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BOX", (0, 1), (0, 1), 0.5, colors.grey),
                ("BOX", (1, 1), (1, 1), 0.5, colors.grey),
            ]
        )
    )
    return t


def _pie(conf: ConfiguracionTaller) -> list:
    partes = []
    if conf.texto_rgpd:
        partes.append(Paragraph(_e(conf.texto_rgpd), PEQ))
    if conf.pie_documentos:
        partes.append(Paragraph(_e(conf.pie_documentos), PEQ))
    partes.append(
        Paragraph("Existen hojas de reclamaciones a disposición de los usuarios.", PEQ)
    )
    return [Spacer(1, 3 * mm), *partes]


def _construir(historia: list, titulo: str) -> bytes:
    buf = BytesIO()
    SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm, bottomMargin=12 * mm, title=titulo
    ).build(historia)
    return buf.getvalue()


def resguardo_deposito(conf: ConfiguracionTaller, rec: Recepcion) -> bytes:
    h = _cabecera(conf, "RESGUARDO DE DEPÓSITO", rec.codigo, f"Entrada: {_fecha(rec.fecha_entrada)}")
    h.append(
        _bloque_cliente_vehiculo(
            rec,
            rec.km,
            [("Combustible", NIVEL_COMBUSTIBLE.get(rec.nivel_combustible or "", "—"))],
        )
    )
    finalidad = "elaboración de PRESUPUESTO" if rec.finalidad == "presupuesto" else "REPARACIÓN"
    h += [
        Paragraph("Objeto del depósito", SUB),
        Paragraph(f"El vehículo queda depositado para <b>{finalidad}</b>.", NORMAL),
        Paragraph("Trabajo solicitado", SUB),
        Paragraph(_e(rec.solicitud_cliente), NORMAL),
    ]
    if rec.danos_observados:
        h += [Paragraph("Estado y daños observados a la entrada", SUB), Paragraph(_e(rec.danos_observados), NORMAL)]
    if rec.objetos_en_vehiculo:
        h += [Paragraph("Objetos en el vehículo", SUB), Paragraph(_e(rec.objetos_en_vehiculo), NORMAL)]
    h += [
        Paragraph("Condiciones", SUB),
        Paragraph(f"Fecha prevista de entrega: <b>{_fecha(rec.fecha_prevista_entrega)}</b>.", NORMAL),
    ]
    condiciones = []
    if rec.renuncia_presupuesto:
        condiciones.append("El cliente RENUNCIA expresamente a la elaboración de presupuesto previo.")
    condiciones.append(
        "El cliente RENUNCIA a recibir las piezas sustituidas."
        if rec.renuncia_piezas
        else "Las piezas sustituidas se entregarán al cliente al finalizar la reparación."
    )
    condiciones.append(
        "El cliente AUTORIZA la prueba del vehículo en circulación."
        if rec.autoriza_prueba
        else "El cliente NO autoriza la prueba del vehículo en circulación."
    )
    condiciones.append(
        "Este resguardo es necesario para retirar el presupuesto o el vehículo "
        "(RD 1457/1986, art. 14.7)."
    )
    h += [Paragraph("• " + c, NORMAL) for c in condiciones]
    if rec.observaciones:
        h += [Paragraph("Observaciones", SUB), Paragraph(_e(rec.observaciones), NORMAL)]
    h += [Spacer(1, 6 * mm), _firmas("Por el taller (firma y sello)", "Conforme, el cliente")]
    h += _pie(conf)
    return _construir(h, f"Resguardo {rec.codigo}")


def presupuesto(conf: ConfiguracionTaller, p: Presupuesto, desglose) -> bytes:
    titulo = "AMPLIACIÓN DE PRESUPUESTO" if p.tipo == "ampliacion" else "PRESUPUESTO"
    h = _cabecera(conf, titulo, p.codigo, f"Fecha: {_fecha(p.fecha)}")
    h.append(_bloque_cliente_vehiculo(p, p.km))
    if p.observaciones:
        etiqueta = "Avería detectada" if p.tipo == "ampliacion" else "Observaciones"
        h += [Paragraph(etiqueta, SUB), Paragraph(_e(p.observaciones), NORMAL)]
    h += [Spacer(1, 3 * mm), _tabla_lineas(p.lineas), Spacer(1, 2 * mm), _totales(desglose, p.total)]
    h += [
        Paragraph("Condiciones", SUB),
        Paragraph(
            f"Validez del presupuesto: hasta el <b>{_fecha(p.valido_hasta)}</b> "
            f"({conf.validez_presupuesto_dias} días hábiles). "
            f"Fecha prevista de entrega: <b>{_fecha(p.fecha_prevista_entrega)}</b>.",
            NORMAL,
        ),
        Paragraph(
            f"Garantía de la reparación: {conf.garantia_meses} meses o "
            f"{conf.garantia_km:,} km".replace(",", ".")
            + ", lo que antes se cumpla, salvo garantía superior del fabricante de la pieza "
            "(RD 1457/1986, art. 16).",
            NORMAL,
        ),
    ]
    if p.tipo == "ampliacion":
        h.append(
            Paragraph(
                "Ampliación por avería oculta descubierta durante la reparación. "
                "No se realizará sin la conformidad expresa del cliente (art. 14.6).",
                NORMAL,
            )
        )
    h += [
        Spacer(1, 6 * mm),
        _firmas("Por el taller (firma y sello)", "ACEPTO el presupuesto. Fecha y firma del cliente"),
    ]
    h += _pie(conf)
    return _construir(h, f"Presupuesto {p.codigo}")


def orden_trabajo(conf: ConfiguracionTaller, orden: OrdenReparacion, con_precios: bool) -> bytes:
    h = _cabecera(conf, "ORDEN DE REPARACIÓN", orden.codigo, f"Apertura: {_fecha(orden.fecha_apertura)}")
    h.append(
        _bloque_cliente_vehiculo(
            orden, orden.km_entrada, [("Entrega prevista", _fecha(orden.fecha_prevista))]
        )
    )
    if orden.trabajo_solicitado:
        h += [Paragraph("Trabajo solicitado", SUB), Paragraph(_e(orden.trabajo_solicitado), NORMAL)]
    if orden.diagnostico:
        h += [Paragraph("Diagnóstico", SUB), Paragraph(_e(orden.diagnostico), NORMAL)]
    if orden.tareas:
        h.append(Paragraph("Tareas", SUB))
        filas = [["Tarea", "Mecánico", "H. previstas", "H. reales"]]
        for t in orden.tareas:
            filas.append(
                [
                    Paragraph(_e(t.descripcion), NORMAL),
                    t.empleado.nombre if t.empleado else "",
                    _num(t.horas_previstas) if t.horas_previstas is not None else "",
                    _num(t.horas_reales) if t.partes else "",
                ]
            )
        tt = Table(filas, colWidths=[100 * mm, 40 * mm, 20 * mm, 20 * mm], repeatRows=1)
        tt.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e0e0")),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ]
            )
        )
        h.append(tt)
    if orden.lineas:
        h += [Paragraph("Conceptos", SUB), _tabla_lineas(orden.lineas, con_precios)]
        if con_precios:
            from app.services.importes import desglose_iva

            h += [Spacer(1, 2 * mm), _totales(desglose_iva(orden.lineas), orden.total)]
    renuncia = orden.recepcion.renuncia_piezas if orden.recepcion else False
    h += [
        Paragraph("Notas para el taller", SUB),
        Paragraph(
            "Piezas sustituidas: "
            + ("el cliente ha renunciado a ellas." if renuncia else "<b>GUARDAR y entregar al cliente</b>."),
            NORMAL,
        ),
    ]
    if orden.observaciones:
        h.append(Paragraph(_e(orden.observaciones), NORMAL))
    h += [Spacer(1, 6 * mm), _firmas("Jefe de taller", "Control de calidad / prueba")]
    return _construir(h, f"Orden {orden.codigo}")


def _qr(url: str) -> Table:
    """QR tributario de 35 mm (entre 30 y 40 mm), nivel de corrección M, con el texto
    «QR tributario:» encima y la leyenda VERI*FACTU debajo (Orden HAC/1177/2024)."""
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing

    lado = 35 * mm
    w = QrCodeWidget(url, barLevel="M")
    x1, y1, x2, y2 = w.getBounds()
    d = Drawing(lado, lado, transform=[lado / (x2 - x1), 0, 0, lado / (y2 - y1), 0, 0])
    d.add(w)
    t = Table([[Paragraph("QR tributario:", PEQ)], [d], [Paragraph("<b>VERI*FACTU</b>", PEQ)]], colWidths=[38 * mm])
    t.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    return t


TITULOS_FACTURA = {"ordinaria": "FACTURA", "simplificada": "FACTURA SIMPLIFICADA", "rectificativa": "FACTURA RECTIFICATIVA"}
MEDIOS = {
    "efectivo": "Efectivo", "tarjeta": "Tarjeta", "transferencia": "Transferencia", "bizum": "Bizum",
    "domiciliacion": "Domiciliación bancaria", "compensacion": "Compensación",
}


def factura(conf: ConfiguracionTaller, f, url_qr: str | None, original=None) -> bytes:
    """Factura con el contenido del art. 6 (ordinaria), 7 (simplificada) y 15
    (rectificativa) del RD 1619/2012."""
    from app.services.importes import desglose_iva

    fechas = f"Fecha: {_fecha(f.fecha)}"
    if f.fecha_operacion:
        fechas += f"<br/>Fecha de la operación: {_fecha(f.fecha_operacion)}"
    cab = _cabecera(conf, TITULOS_FACTURA.get(f.tipo, "FACTURA"), f.codigo, fechas)
    if url_qr:  # el QR va al principio de la factura, junto a la cabecera
        cab[0] = Table([[cab[0], _qr(url_qr)]], colWidths=[142 * mm, 38 * mm])
        cab[0].setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    h = cab
    destinatario = [
        f"<b>Cliente:</b> {_e(f.nombre_cliente)}",
        f"<b>NIF:</b> {_e(f.nif_cliente) or '—'}",
        f"<b>Domicilio:</b> {_e(f.direccion_cliente) or '—'}",
    ]
    vehiculo = [f"<b>Matrícula:</b> {_e(f.matricula) or '—'}"]
    if f.forma_pago:
        vehiculo.append(f"<b>Forma de pago:</b> {MEDIOS.get(f.forma_pago, f.forma_pago)}")
    if f.fecha_vencimiento and f.tipo != "rectificativa":
        vehiculo.append(f"<b>Vencimiento:</b> {_fecha(f.fecha_vencimiento)}")
    t = Table(
        [[Paragraph("<br/>".join(destinatario), NORMAL), Paragraph("<br/>".join(vehiculo), NORMAL)]],
        colWidths=[110 * mm, 70 * mm],
    )
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    h.append(t)
    if f.tipo == "rectificativa":
        ref = original.codigo if original else "—"
        fecha_ref = _fecha(original.fecha) if original else "—"
        h += [
            Paragraph("Rectificación", SUB),
            Paragraph(
                f"Rectifica la factura <b>{_e(ref)}</b> de {fecha_ref}. Motivo: {_e(f.motivo_rectificacion)}. "
                "Rectificación por diferencias.",
                NORMAL,
            ),
        ]
    if f.descripcion_operacion:
        h += [Spacer(1, 2 * mm), Paragraph(_e(f.descripcion_operacion), NORMAL)]
    h += [Spacer(1, 3 * mm)]
    if f.lineas:
        h.append(_tabla_lineas(f.lineas))
        desglose = desglose_iva(f.lineas)
    else:  # facturas históricas importadas sin detalle
        desglose = [{"tipo_iva": Decimal(0), "base": f.base_imponible, "cuota": f.cuota_iva}]
    h += [Spacer(1, 2 * mm), _totales(desglose, f.total)]
    if f.tipo != "rectificativa":
        h.append(
            Paragraph(
                f"Garantía de la reparación: {conf.garantia_meses} meses o "
                f"{conf.garantia_km:,} km".replace(",", ".")
                + ", lo que antes se cumpla (RD 1457/1986, art. 16).",
                PEQ,
            )
        )
    h += _pie(conf)
    return _construir(h, f"Factura {f.codigo}")
