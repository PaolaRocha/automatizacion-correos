"""Convierte mensajes de correo (RFC 822 / .eml) en objetos `Correo`."""

from __future__ import annotations

import email
import hashlib
from email import policy
from email.message import EmailMessage
from email.utils import getaddresses, parsedate_to_datetime

from bs4 import BeautifulSoup

from .modelos import Adjunto, Correo


def _texto_del_cuerpo(msg: EmailMessage) -> str:
    """Devuelve el cuerpo en texto plano; si sólo hay HTML, lo convierte."""
    parte = msg.get_body(preferencelist=("plain", "html"))
    if parte is None:
        return ""
    contenido = parte.get_content()
    if parte.get_content_type() == "text/html":
        contenido = BeautifulSoup(contenido, "html.parser").get_text("\n")
    return contenido.strip()


def _adjuntos(msg: EmailMessage) -> list[Adjunto]:
    salida = []
    for parte in msg.iter_attachments():
        nombre = parte.get_filename() or "adjunto.bin"
        salida.append(Adjunto(nombre=nombre, tipo=parte.get_content_type(),
                              contenido=parte.get_payload(decode=True) or b""))
    return salida


def parsear_bytes(datos: bytes, id_correo: str | None = None) -> Correo:
    msg = email.message_from_bytes(datos, policy=policy.default)
    try:
        fecha = parsedate_to_datetime(msg["Date"]) if msg["Date"] else None
    except (TypeError, ValueError):
        fecha = None
    remitente = getaddresses([msg.get("From", "")])
    destinatarios = [d for _, d in getaddresses(msg.get_all("To", []) + msg.get_all("Cc", []))]
    huella = hashlib.sha256(datos).hexdigest()[:16]
    message_id = str(msg.get("Message-ID", "")).strip() or f"sha256:{huella}"
    return Correo(
        id=id_correo or huella,
        message_id=message_id,
        remitente=remitente[0][1] if remitente else "",
        destinatarios=destinatarios,
        asunto=str(msg.get("Subject", "(sin asunto)")),
        fecha=fecha,
        cuerpo=_texto_del_cuerpo(msg),
        adjuntos=_adjuntos(msg),
    )
