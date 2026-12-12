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
    # Se llenan al aplicar las reglas
    categoria: str = "Sin clasificar"
    prioridad: str = "Normal"
    datos: dict[str, str] = field(default_factory=dict)
    reglas_aplicadas: list[str] = field(default_factory=list)

    @property
    def dominio(self) -> str:
        return self.remitente.rsplit("@", 1)[-1].strip(">").lower() if "@" in self.remitente else ""

    @property
    def resumen(self) -> str:
        texto = " ".join(self.cuerpo.split())
        return texto[:160] + ("…" if len(texto) > 160 else "")
