"""Correspondencia entre la base de origen y los campos de la aplicación.

Un mapeo tiene esta forma (cada entidad es opcional):

    {
      "clientes":  {"tabla": "Clientes", "campos": {"nombre": "NOMBRE", "nif": "CIF"}},
      "vehiculos": None,
      "facturas":  {"tabla": "Facting",  "campos": {"numero": "NUMERO", ...}},
      "lineas":    {"tabla": "Contenid", "campos": {"factura_numero": "REFERENCIA", ...}},
    }
"""

import re
import unicodedata
from dataclasses import dataclass

from app.importacion.fuentes import ErrorFuente, Fuente


@dataclass(frozen=True)
class Campo:
    nombre: str
    etiqueta: str
    obligatorio: bool = False
    sinonimos: tuple[str, ...] = ()


ENTIDADES: dict[str, dict] = {
    "clientes": {
        "etiqueta": "Clientes",
        "tablas": ("clientes", "cliente", "customers", "terceros", "contactos"),
        "campos": (
            Campo("nombre", "Nombre o razón social", True, ("nombre", "razonsocial", "razon", "cliente", "name", "nomcli")),
            Campo("nif", "NIF / CIF", False, ("nif", "cif", "dni", "nifcif", "cifnif", "vat", "documento")),
            Campo("tipo", "Tipo de cliente", False, ("tipo", "tipocliente")),
            Campo("direccion", "Dirección", False, ("direccion", "domicilio", "calle", "address")),
            Campo("codigo_postal", "Código postal", False, ("cp", "codpostal", "codigopostal", "postal", "zip")),
            Campo("poblacion", "Población", False, ("poblacion", "localidad", "municipio", "ciudad", "city")),
            Campo("provincia", "Provincia", False, ("provincia", "province")),
            Campo("telefono", "Teléfono", False, ("telefono", "tlf", "telf", "movil", "phone", "tfno")),
            Campo("email", "Correo electrónico", False, ("email", "correo", "mail", "eMail")),
            Campo("notas", "Notas", False, ("notas", "observaciones", "obs", "comentarios")),
        ),
    },
    "vehiculos": {
        "etiqueta": "Vehículos",
        "tablas": ("vehiculos", "vehiculo", "coches", "vehicles", "matriculas"),
        "campos": (
            Campo("matricula", "Matrícula", True, ("matricula", "placa", "plate")),
            Campo("marca", "Marca", False, ("marca", "make", "brand")),
            Campo("modelo", "Modelo", False, ("modelo", "model")),
            Campo("version", "Versión", False, ("version", "acabado")),
            Campo("motor", "Motor", False, ("motor", "codmotor", "engine")),
            Campo("combustible", "Combustible", False, ("combustible", "fuel", "carburante")),
            Campo("bastidor", "Bastidor (VIN)", False, ("bastidor", "vin", "chasis", "nbastidor")),
            Campo("anio", "Año", False, ("anio", "ano", "year")),
            Campo("fecha_matriculacion", "Fecha de matriculación", False, ("fechamatriculacion", "fmatriculacion", "fechamat")),
            Campo("proxima_itv", "Próxima ITV", False, ("proximaitv", "itv", "fechaitv")),
            Campo("km_actuales", "Kilómetros", False, ("km", "kilometros", "kms", "kmactuales")),
            Campo("cliente_nif", "NIF del titular", False, ("nifcliente", "cifcliente", "niftitular", "cif", "nif", "dni")),
            Campo("cliente_nombre", "Nombre del titular", False, ("cliente", "titular", "propietario", "nombrecliente")),
        ),
    },
    "facturas": {
        "etiqueta": "Facturas (cabeceras)",
        "tablas": ("facturas", "factura", "facting", "invoices", "ventas"),
        "campos": (
            Campo("numero", "Número", True, ("numero", "num", "nfactura", "numfactura", "number")),
            Campo("fecha", "Fecha", True, ("fecha", "fechafactura", "date")),
            Campo("serie", "Serie", False, ("serie", "series")),
            Campo("cliente_nombre", "Nombre del cliente", False, ("cliente", "nombre", "nombrecliente", "razonsocial")),
            Campo("cliente_nif", "NIF del cliente", False, ("cif", "nif", "dni", "nifcliente", "cifcliente")),
            Campo("direccion_cliente", "Dirección del cliente", False, ("direccion", "domicilio")),
            Campo("matricula", "Matrícula", False, ("matricula", "placa")),
            Campo("base", "Base imponible", False, ("base", "base1", "baseimponible", "subtotal", "neto")),
            Campo("iva", "IVA (cuota o %)", False, ("iva", "iva1", "cuotaiva", "cuota", "impuesto")),
            Campo("total", "Total", False, ("total", "importe", "totalfactura")),
        ),
    },
    "lineas": {
        "etiqueta": "Líneas de factura",
        "tablas": ("lineas", "lineasfactura", "contenid", "detalle", "lineas_factura", "facturaslineas"),
        "campos": (
            Campo("factura_numero", "Número de factura", True, ("referencia", "numfactura", "factura", "numero", "nfactura", "facturaid")),
            Campo("factura_serie", "Serie de la factura", False, ("serie",)),
            Campo("codigo", "Código / referencia", False, ("codigo", "cod", "ref", "articulo", "referenciaarticulo")),
            Campo("descripcion", "Descripción", False, ("datos", "descripcion", "concepto", "texto", "detalle")),
            Campo("cantidad", "Cantidad", False, ("cantidad", "unidades", "uds", "qty", "horas")),
            Campo("precio", "Precio unitario", False, ("precio", "pvp", "preciounitario", "price")),
            Campo("descuento", "Descuento %", False, ("descuento", "dto", "dcto")),
            Campo("tipo_iva", "Tipo de IVA %", False, ("tipoiva", "porcentajeiva", "piva")),
        ),
    },
}

# Plantilla de la aplicación Access anterior (Clientes, Facting, Contenid)
PLANTILLA_ACCESS = {
    "clientes": {"tabla": "Clientes", "campos": {"nombre": "NOMBRE", "nif": "CIF", "direccion": "DIRECCION"}},
    "vehiculos": None,
    "facturas": {
        "tabla": "Facting",
        "campos": {
            "numero": "NUMERO", "fecha": "FECHA", "cliente_nombre": "CLIENTE", "cliente_nif": "CIF",
            "matricula": "MATRICULA", "base": "BASE1", "iva": "IVA1", "total": "TOTAL",
        },
    },
    "lineas": {
        "tabla": "Contenid",
        "campos": {
            "factura_numero": "REFERENCIA", "codigo": "Codigo", "descripcion": "Datos",
            "cantidad": "CANTIDAD", "precio": "PRECIO",
        },
    },
}


def clave(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", s.lower())


def campos_de(entidad: str) -> tuple[Campo, ...]:
    return ENTIDADES[entidad]["campos"]


def describir() -> list[dict]:
    """Definición de entidades y campos de destino, para la pantalla de mapeo."""
    return [
        {
            "entidad": nombre,
            "etiqueta": e["etiqueta"],
            "campos": [{"nombre": c.nombre, "etiqueta": c.etiqueta, "obligatorio": c.obligatorio} for c in e["campos"]],
        }
        for nombre, e in ENTIDADES.items()
    ]


def _encaja_plantilla(tablas: dict[str, list[str]], plantilla: dict) -> bool:
    for ent in plantilla.values():
        if ent is None:
            continue
        columnas = tablas.get(ent["tabla"])
        if columnas is None or not set(ent["campos"].values()) <= set(columnas):
            return False
    return True


def sugerir(tablas: list[dict]) -> dict:
    """Propone un mapeo por nombres de tabla y columna. Reconoce la estructura de la
    aplicación Access anterior y en ese caso usa su plantilla exacta."""
    por_nombre = {t["nombre"]: t["columnas"] for t in tablas}
    if _encaja_plantilla(por_nombre, PLANTILLA_ACCESS):
        return {"plantilla": "aplicacion_anterior", **PLANTILLA_ACCESS}

    mapeo: dict = {"plantilla": None}
    usadas: set[str] = set()
    for entidad, definicion in ENTIDADES.items():
        candidatos = [t for t in tablas if t["nombre"] not in usadas]
        mejor, mejor_puntos, mejor_campos = None, 0, {}
        for t in candidatos:
            campos = _emparejar(definicion["campos"], t["columnas"])
            puntos = len(campos) + (3 if clave(t["nombre"]) in definicion["tablas"] else 0)
            obligatorios = all(c.nombre in campos for c in definicion["campos"] if c.obligatorio)
            if obligatorios and puntos > mejor_puntos:
                mejor, mejor_puntos, mejor_campos = t["nombre"], puntos, campos
        if mejor and mejor_puntos >= 2:
            mapeo[entidad] = {"tabla": mejor, "campos": mejor_campos}
            usadas.add(mejor)
        else:
            mapeo[entidad] = None
    return mapeo


def _emparejar(campos: tuple[Campo, ...], columnas: list[str]) -> dict[str, str]:
    libres = {clave(c): c for c in columnas}
    resultado: dict[str, str] = {}
    for campo in campos:
        for sin in (campo.nombre, *campo.sinonimos):
            col = libres.get(clave(sin))
            if col is not None:
                resultado[campo.nombre] = col
                libres = {k: v for k, v in libres.items() if v != col}
                break
    return resultado


def validar(mapeo: dict, fuente: Fuente) -> list[str]:
    """Devuelve la lista de errores (vacía si el mapeo es utilizable)."""
    errores = []
    tablas = {t["nombre"]: t["columnas"] for t in fuente.tablas()}
    alguno = False
    for entidad, definicion in ENTIDADES.items():
        conf = mapeo.get(entidad)
        if not conf:
            continue
        alguno = True
        tabla = conf.get("tabla")
        if tabla not in tablas:
            errores.append(f"{definicion['etiqueta']}: la tabla '{tabla}' no existe en el origen")
            continue
        campos = conf.get("campos") or {}
        validos = {c.nombre for c in definicion["campos"]}
        for destino, origen in campos.items():
            if destino not in validos:
                errores.append(f"{definicion['etiqueta']}: campo de destino desconocido '{destino}'")
            elif origen and origen not in tablas[tabla]:
                errores.append(f"{definicion['etiqueta']}: la columna '{origen}' no existe en '{tabla}'")
        for c in definicion["campos"]:
            if c.obligatorio and not campos.get(c.nombre):
                errores.append(f"{definicion['etiqueta']}: falta indicar la columna de «{c.etiqueta}»")
    if mapeo.get("lineas") and not mapeo.get("facturas"):
        errores.append("Las líneas de factura solo se pueden importar junto con las facturas")
    if not alguno:
        errores.append("No hay nada que importar: elige al menos una tabla")
    return errores


def aplicar(mapeo: dict, fuente: Fuente) -> dict[str, list[dict]]:
    """Lee la base de origen y devuelve los datos en el formato canónico del motor."""
    errores = validar(mapeo, fuente)
    if errores:
        raise ErrorFuente("; ".join(errores))
    datos: dict[str, list[dict]] = {}
    for entidad in ENTIDADES:
        conf = mapeo.get(entidad)
        if not conf:
            continue
        campos = {d: o for d, o in (conf.get("campos") or {}).items() if o}
        datos[entidad] = [
            {destino: fila.get(origen) for destino, origen in campos.items()}
            for fila in fuente.leer(conf["tabla"])
        ]
    return datos
