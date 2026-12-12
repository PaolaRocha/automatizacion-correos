"""Estructuras de datos compartidas por todo el proyecto."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Adjunto:
    nombre: str
    tipo: str
    contenido: bytes = field(repr=False)

    @property
    def tamano_kb(self) -> float:
        return round(len(self.contenido) / 1024, 1)


@dataclass
class Correo:
    id: str
    remitente: str
    destinatarios: list[str]
    asunto: str
    fecha: datetime | None
    cuerpo: str
    adjuntos: list[Adjunto] = field(default_factory=list)
    message_id: str = ""  # Identificador único global (cabecera Message-ID o huella del mensaje)
    # Se llenan al aplicar las reglas
    categoria: str = "Sin clasificar"
    prioridad: str = "Normal"
    datos: dict[str, str] = field(default_factory=dict)
    reglas_aplicadas: list[str] = field(default_factory=list)
    facturas: list[dict[str, str]] = field(default_factory=list)  # CFDI leídos de los adjuntos XML

    @property
    def dominio(self) -> str:
        return self.remitente.rsplit("@", 1)[-1].strip(">").lower() if "@" in self.remitente else ""

    @property
    def resumen(self) -> str:
        texto = " ".join(self.cuerpo.split())
        return texto[:160] + ("…" if len(texto) > 160 else "")

    @property
    def marca_tiempo(self) -> float:
        """Fecha como número para ordenar sin errores.

        Mezclar fechas con y sin zona horaria (o sin fecha) hace fallar `sorted`;
        aquí todo se convierte a segundos y los correos sin fecha quedan al inicio.
        """
        if self.fecha is None:
            return float("-inf")
        return self.fecha.timestamp()  # Las fechas sin zona se interpretan en hora local
