"""XML de los registros de facturación (SuministroLR.xsd / SuministroInformacion.xsd)."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from lxml import etree

_BASE = "https://www2.agenciatributaria.gob.es/static_files/common/internet/dep/aplicaciones/es/aeat/tike/cont/ws/"
NS_SF = _BASE + "SuministroInformacion.xsd"
NS_LR = _BASE + "SuministroLR.xsd"
NS_SOAP = "http://schemas.xmlsoap.org/soap/envelope/"
NSMAP = {"sum": NS_LR, "sum1": NS_SF}
MAX_REGISTROS = 1000
ESQUEMAS = Path(__file__).parent / "esquemas"
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)


class XMLNoValido(ValueError):
    pass


@dataclass
class Persona:
    nombre: str
    nif: str


@dataclass
class Linea:
    tipo_iva: Decimal
    base: str
    cuota: str


@dataclass
class IdFactura:
    id_emisor: str
    num_serie: str
    fecha_expedicion: str  # dd-mm-aaaa


@dataclass
class DatosAlta:
    emisor: Persona
    num_serie: str
    fecha_expedicion: str
    tipo_factura: str
    descripcion: str
    desglose: list[Linea]
    cuota_total: str
    importe_total: str
    fecha_hora: str
    huella: str
    sistema: dict[str, str]
    anterior: tuple[IdFactura, str] | None  # (factura anterior, huella anterior)
    destinatario: Persona | None = None
    tipo_rectificativa: str | None = None
    rectificadas: list[IdFactura] = field(default_factory=list)
    fecha_operacion: str | None = None
    subsanacion: bool = False
    rechazo_previo: bool = False


def _e(padre, nombre: str, texto: str | None = None):
    el = etree.SubElement(padre, f"{{{NS_SF}}}{nombre}")
    if texto is not None:
        el.text = texto
    return el


def _persona(padre, nombre: str, p: Persona) -> None:
    el = _e(padre, nombre)
    _e(el, "NombreRazon", p.nombre[:120])
    _e(el, "NIF", p.nif)


def _id(padre, nombre: str, f: IdFactura) -> None:
    el = _e(padre, nombre)
    _e(el, "IDEmisorFactura", f.id_emisor)
    _e(el, "NumSerieFactura", f.num_serie)
    _e(el, "FechaExpedicionFactura", f.fecha_expedicion)


def _sistema(padre, s: dict[str, str]) -> None:
    el = _e(padre, "SistemaInformatico")
    for clave in (
        "NombreRazon",
        "NIF",
        "NombreSistemaInformatico",
        "IdSistemaInformatico",
        "Version",
        "NumeroInstalacion",
        "TipoUsoPosibleSoloVerifactu",
        "TipoUsoPosibleMultiOT",
        "IndicadorMultiplesOT",
    ):
        _e(el, clave, s[clave])


def _encadenamiento(padre, anterior: tuple[IdFactura, str] | None) -> None:
    enc = _e(padre, "Encadenamiento")
    if anterior is None:
        _e(enc, "PrimerRegistro", "S")
        return
    f, huella = anterior
    ant = _e(enc, "RegistroAnterior")
    _e(ant, "IDEmisorFactura", f.id_emisor)
    _e(ant, "NumSerieFactura", f.num_serie)
    _e(ant, "FechaExpedicionFactura", f.fecha_expedicion)
    _e(ant, "Huella", huella)


def registro_alta(d: DatosAlta) -> etree._Element:
    raiz = etree.Element(f"{{{NS_LR}}}RegistroFactura", nsmap=NSMAP)
    el = _e(raiz, "RegistroAlta")
    _e(el, "IDVersion", "1.0")
    _id(el, "IDFactura", IdFactura(d.emisor.nif, d.num_serie, d.fecha_expedicion))
    _e(el, "NombreRazonEmisor", d.emisor.nombre[:120])
    if d.subsanacion:
        _e(el, "Subsanacion", "S")
    if d.rechazo_previo:
        _e(el, "RechazoPrevio", "X")
    _e(el, "TipoFactura", d.tipo_factura)
    if d.tipo_rectificativa:
        _e(el, "TipoRectificativa", d.tipo_rectificativa)
    if d.rectificadas:
        cont = _e(el, "FacturasRectificadas")
        for f in d.rectificadas:
            _id(cont, "IDFacturaRectificada", f)
    if d.fecha_operacion:
        _e(el, "FechaOperacion", d.fecha_operacion)
    _e(el, "DescripcionOperacion", d.descripcion[:500])
    if d.destinatario is None and d.tipo_factura not in ("F2", "R5"):
        _e(el, "FacturaSinIdentifDestinatarioArt61d", "S")
    if d.destinatario is not None:
        _persona(_e(el, "Destinatarios"), "IDDestinatario", d.destinatario)
    desglose = _e(el, "Desglose")
    for ln in d.desglose:
        det = _e(desglose, "DetalleDesglose")
        _e(det, "Impuesto", "01")  # IVA
        _e(det, "ClaveRegimen", "01")  # régimen general
        if ln.tipo_iva > 0:
            _e(det, "CalificacionOperacion", "S1")  # sujeta y no exenta, sin inversión
            _e(det, "TipoImpositivo", f"{ln.tipo_iva:.2f}")
            _e(det, "BaseImponibleOimporteNoSujeto", ln.base)
            _e(det, "CuotaRepercutida", ln.cuota)
        else:
            _e(det, "CalificacionOperacion", "N1")  # no sujeta (p. ej. suplidos)
            _e(det, "BaseImponibleOimporteNoSujeto", ln.base)
    _e(el, "CuotaTotal", d.cuota_total)
    _e(el, "ImporteTotal", d.importe_total)
    _encadenamiento(el, d.anterior)
    _sistema(el, d.sistema)
    _e(el, "FechaHoraHusoGenRegistro", d.fecha_hora)
    _e(el, "TipoHuella", "01")  # SHA-256
    _e(el, "Huella", d.huella)
    return raiz


def a_texto(el: etree._Element) -> str:
    return etree.tostring(el, encoding="unicode")


def peticion(
    obligado: Persona,
    representante: Persona | None,
    registros_xml: list[str],
    fecha_fin_verifactu: date | None = None,
) -> etree._Element:
    """RegFactuSistemaFacturacion con los registros ya generados (cada uno un
    ``sum:RegistroFactura`` guardado en la base de datos, sin tocar)."""
    if not registros_xml or len(registros_xml) > MAX_REGISTROS:
        raise ValueError(f"Un envío lleva entre 1 y {MAX_REGISTROS} registros")
    raiz = etree.Element(f"{{{NS_LR}}}RegFactuSistemaFacturacion", nsmap=NSMAP)
    cab = etree.SubElement(raiz, f"{{{NS_LR}}}Cabecera")
    _persona(cab, "ObligadoEmision", obligado)
    if representante is not None:
        _persona(cab, "Representante", representante)
    if fecha_fin_verifactu is not None:
        vol = _e(cab, "RemisionVoluntaria")
        _e(vol, "FechaFinVeriFactu", fecha_fin_verifactu.strftime("%d-%m-%Y"))
    for x in registros_xml:
        raiz.append(etree.fromstring(x.encode(), _PARSER))
    return raiz


def sobre_soap(peticion_el: etree._Element) -> bytes:
    env = etree.Element(f"{{{NS_SOAP}}}Envelope", nsmap={"soapenv": NS_SOAP, **NSMAP})
    etree.SubElement(env, f"{{{NS_SOAP}}}Header")
    etree.SubElement(env, f"{{{NS_SOAP}}}Body").append(peticion_el)
    return etree.tostring(env, xml_declaration=True, encoding="UTF-8")


@lru_cache(maxsize=1)
def _esquema() -> etree.XMLSchema:
    return etree.XMLSchema(etree.parse(str(ESQUEMAS / "SuministroLR.xsd"), _PARSER))


def validar(el: etree._Element) -> None:
    """Valida una petición completa contra el XSD oficial."""
    esquema = _esquema()
    if not esquema.validate(el):
        raise XMLNoValido("; ".join(f"línea {e.line}: {e.message}" for e in esquema.error_log))


def validar_registro(registro_xml: str, obligado: Persona) -> None:
    """Valida un registro suelto envolviéndolo en una petición mínima."""
    validar(peticion(obligado, None, [registro_xml]))


# --- Respuesta ---


@dataclass
class LineaRespuesta:
    num_serie: str
    tipo_operacion: str  # Alta | Anulacion
    estado: str  # Correcto | AceptadoConErrores | Incorrecto
    subsanacion: bool
    codigo_error: int | None
    descripcion_error: str | None


@dataclass
class Respuesta:
    estado: str  # Correcto | ParcialmenteCorrecto | Incorrecto
    csv: str | None
    tiempo_espera: int
    lineas: list[LineaRespuesta]


class FalloSOAP(Exception):
    def __init__(self, codigo: str, texto: str):
        super().__init__(f"{codigo}: {texto}")
        self.codigo = codigo
        self.texto = texto


def _local(el) -> str:
    return etree.QName(el).localname


def _hijo(el, *ruta: str):
    for nombre in ruta:
        if el is None:
            return None
        el = next((h for h in el if isinstance(h.tag, str) and _local(h) == nombre), None)
    return el


def _txt(el, *ruta: str) -> str | None:
    h = _hijo(el, *ruta)
    return h.text.strip() if h is not None and h.text else None


def leer_respuesta(contenido: bytes) -> Respuesta:
    raiz = etree.fromstring(contenido, _PARSER)
    cuerpo = _hijo(raiz, "Body")
    if cuerpo is None or len(cuerpo) == 0:
        raise FalloSOAP("Cliente", "Respuesta sin cuerpo SOAP")
    resp = cuerpo[0]
    if _local(resp) == "Fault":
        raise FalloSOAP(_txt(resp, "faultcode") or "", _txt(resp, "faultstring") or "")
    lineas = []
    for ln in resp:
        if not isinstance(ln.tag, str) or _local(ln) != "RespuestaLinea":
            continue
        codigo = _txt(ln, "CodigoErrorRegistro")
        num = _txt(ln, "IDFactura", "NumSerieFactura") or _txt(ln, "IDFactura", "NumSerieFacturaAnulada") or ""
        lineas.append(
            LineaRespuesta(
                num_serie=num,
                tipo_operacion=_txt(ln, "Operacion", "TipoOperacion") or "",
                estado=_txt(ln, "EstadoRegistro") or "",
                subsanacion=_txt(ln, "Operacion", "Subsanacion") == "S",
                codigo_error=int(codigo) if codigo else None,
                descripcion_error=_txt(ln, "DescripcionErrorRegistro"),
            )
        )
    return Respuesta(
        estado=_txt(resp, "EstadoEnvio") or "",
        csv=_txt(resp, "CSV"),
        tiempo_espera=int(_txt(resp, "TiempoEsperaEnvio") or 60),
        lineas=lineas,
    )
