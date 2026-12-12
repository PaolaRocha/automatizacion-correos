"""Fuentes de correo: buzón IMAP (Gmail, Outlook, etc.) o carpeta con archivos .eml."""

from __future__ import annotations

import imaplib
import logging
from datetime import date
from pathlib import Path
from typing import Iterator

from .modelos import Correo
from .parser import parsear_bytes

log = logging.getLogger(__name__)


class CarpetaEML:
    """Lee archivos .eml de una carpeta. Útil para pruebas y para el modo demo."""

    def __init__(self, carpeta: str | Path):
        self.carpeta = Path(carpeta)

    def leer(self) -> Iterator[Correo]:
        archivos = sorted(self.carpeta.glob("*.eml"))
        log.info("Leyendo %d archivos .eml de %s", len(archivos), self.carpeta)
        for ruta in archivos:
            yield parsear_bytes(ruta.read_bytes(), id_correo=ruta.stem)


class BuzonIMAP:
    """Lee correos de un buzón IMAP en modo sólo lectura (no marca como leídos)."""

    def __init__(self, servidor: str, usuario: str, contrasena: str, carpeta: str = "INBOX",
                 puerto: int = 993, desde: date | None = None, solo_no_leidos: bool = False,
                 maximo: int = 200):
        self.servidor, self.puerto = servidor, puerto
        self.usuario, self.contrasena = usuario, contrasena
        self.carpeta, self.desde = carpeta, desde
        self.solo_no_leidos, self.maximo = solo_no_leidos, maximo

    def _criterio(self) -> str:
        partes = []
        if self.solo_no_leidos:
            partes.append("UNSEEN")
        if self.desde:
            partes.append(f'SINCE {self.desde.strftime("%d-%b-%Y")}')
        return " ".join(partes) or "ALL"

    def leer(self) -> Iterator[Correo]:
        with imaplib.IMAP4_SSL(self.servidor, self.puerto) as imap:
            imap.login(self.usuario, self.contrasena)
            imap.select(self.carpeta, readonly=True)
            estado, datos = imap.search(None, self._criterio())
            if estado != "OK":
                raise RuntimeError(f"La búsqueda IMAP falló: {estado}")
            ids = datos[0].split()[-self.maximo:]
            log.info("%d correos encontrados en %s", len(ids), self.carpeta)
            for num in ids:
                estado, partes = imap.fetch(num, "(BODY.PEEK[])")
                if estado == "OK" and partes and isinstance(partes[0], tuple):
                    yield parsear_bytes(partes[0][1], id_correo=num.decode())
