"""Lectura de facturas electrónicas mexicanas (CFDI 3.3 y 4.0) adjuntas como XML.

Los datos del XML (total, RFC, UUID…) son exactos, a diferencia de los que se
obtienen del texto del correo con expresiones regulares, así que tienen prioridad.

El XML viene de remitentes externos, por eso se analiza con `defusedxml`, que
bloquea entidades externas y expansiones maliciosas, y con un límite de tamaño.
"""

from __future__ import annotations

import logging

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

from .modelos import Adjunto, Correo

log = logging.getLogger(__name__)

TAMANO_MAXIMO = 2 * 1024 * 1024  # 2 MB: un CFDI normal pesa unos cuantos KB
NS_CFDI = ("http://www.sat.gob.mx/cfd/4", "http://www.sat.gob.mx/cfd/3")
NS_TFD = "http://www.sat.gob.mx/TimbreFiscalDigital"
TIPOS = {"I": "Ingreso", "E": "Egreso", "T": "Traslado", "N": "Nómina", "P": "Pago"}


def _hijo(raiz, nombre: str):
    for ns in NS_CFDI:
        nodo = raiz.find(f"{{{ns}}}{nombre}")
        if nodo is not None:
            return nodo
    return None


def leer_cfdi(contenido: bytes) -> dict[str, str] | None:
    """Devuelve los datos principales del CFDI, o None si el archivo no es un CFDI válido."""
    if len(contenido) > TAMANO_MAXIMO:
        log.warning("XML ignorado por tamaño (%d bytes)", len(contenido))
        return None
    try:
        raiz = ET.fromstring(contenido)
    except (ET.ParseError, DefusedXmlException, ValueError) as e:
        log.warning("XML no válido o inseguro: %s", e)
        return None
    if not any(raiz.tag == f"{{{ns}}}Comprobante" for ns in NS_CFDI):
        return None

    a = raiz.attrib
    emisor, receptor = _hijo(raiz, "Emisor"), _hijo(raiz, "Receptor")
    timbre = raiz.find(f".//{{{NS_TFD}}}TimbreFiscalDigital")
    datos = {
        "version": a.get("Version", a.get("version", "")),
        "serie": a.get("Serie", ""),
        "folio": a.get("Folio", ""),
        "fecha": a.get("Fecha", ""),
        "tipo": TIPOS.get(a.get("TipoDeComprobante", ""), a.get("TipoDeComprobante", "")),
        "subtotal": a.get("SubTotal", ""),
        "total": a.get("Total", ""),
        "moneda": a.get("Moneda", ""),
        "rfc_emisor": emisor.get("Rfc", "") if emisor is not None else "",
        "emisor": emisor.get("Nombre", "") if emisor is not None else "",
        "rfc_receptor": receptor.get("Rfc", "") if receptor is not None else "",
        "uuid": timbre.get("UUID", "") if timbre is not None else "",
    }
    return datos if datos["total"] else None


def _es_xml(adj: Adjunto) -> bool:
    return adj.nombre.lower().endswith(".xml") or adj.tipo in ("application/xml", "text/xml")


def enriquecer_con_cfdi(correo: Correo) -> Correo:
    """Lee los CFDI adjuntos y usa sus datos en lugar de los extraídos del texto."""
    for adj in filter(_es_xml, correo.adjuntos):
        datos = leer_cfdi(adj.contenido)
        if not datos:
            continue
        correo.facturas.append(datos | {"archivo": adj.nombre})
        folio = f"{datos['serie']}-{datos['folio']}".strip("-") if datos["serie"] else datos["folio"]
        correo.datos.update({k: v for k, v in {
            "folio": folio,
            "monto": f"{float(datos['total']):,.2f}",
            "rfc": datos["rfc_emisor"],
            "uuid": datos["uuid"],
        }.items() if v})
        if "Lectura de CFDI" not in correo.reglas_aplicadas:
            correo.reglas_aplicadas.append("Lectura de CFDI")
    return correo
