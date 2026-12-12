"""Motor de reglas configurable: clasifica correos y extrae datos con expresiones regulares.

Cada regla del archivo de configuración tiene esta forma:

    - nombre: Facturas
      categoria: Facturación
      prioridad: Alta
      si:                       # todas las condiciones deben cumplirse
        asunto_contiene: [factura, cfdi]   # basta con una palabra de la lista
        tiene_adjunto: true
      extraer:
        folio: 'Folio[:\\s]+([A-Z0-9-]+)'
        monto: '\\$\\s?([\\d,]+\\.\\d{2})'

La primera regla que coincide define la categoría; los extractores de todas las
reglas que coinciden se acumulan.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from .modelos import Correo

ORDEN_PRIORIDAD = {"Alta": 0, "Media": 1, "Normal": 2, "Baja": 3}


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def _contiene_alguna(texto: str, palabras: list[str] | str) -> bool:
    if isinstance(palabras, str):
        palabras = [palabras]
    t = _normalizar(texto)
    return any(_normalizar(p) in t for p in palabras)


@dataclass
class Regla:
    nombre: str
    categoria: str | None = None
    prioridad: str | None = None
    si: dict[str, Any] = field(default_factory=dict)
    extraer: dict[str, str] = field(default_factory=dict)

    def coincide(self, c: Correo) -> bool:
        cond = self.si
        pruebas = {
            "remitente_contiene": lambda v: _contiene_alguna(c.remitente, v),
            "dominio": lambda v: c.dominio in ([v] if isinstance(v, str) else v),
            "asunto_contiene": lambda v: _contiene_alguna(c.asunto, v),
            "cuerpo_contiene": lambda v: _contiene_alguna(c.cuerpo, v),
            "texto_contiene": lambda v: _contiene_alguna(f"{c.asunto}\n{c.cuerpo}", v),
            "tiene_adjunto": lambda v: bool(c.adjuntos) == bool(v),
            "tipo_adjunto": lambda v: any(_contiene_alguna(a.nombre, v) for a in c.adjuntos),
            "asunto_regex": lambda v: re.search(v, c.asunto, re.I) is not None,
        }
        for clave, valor in cond.items():
            if clave not in pruebas:
                raise ValueError(f"Condición desconocida en la regla '{self.nombre}': {clave}")
            if not pruebas[clave](valor):
                return False
        return True

    def extraer_datos(self, c: Correo) -> dict[str, str]:
        texto = f"{c.asunto}\n{c.cuerpo}"
        datos = {}
        for campo, patron in self.extraer.items():
            m = re.search(patron, texto, re.I | re.M)
            if m:
                datos[campo] = (m.group(1) if m.groups() else m.group(0)).strip()
        return datos


class MotorReglas:
    def __init__(self, reglas: list[dict[str, Any]], categoria_defecto: str = "Otros"):
        self.reglas = [Regla(**r) for r in reglas]
        self.categoria_defecto = categoria_defecto

    def aplicar(self, correo: Correo) -> Correo:
        prioridad_asignada = False
        for regla in self.reglas:
            if not regla.coincide(correo):
                continue
            correo.reglas_aplicadas.append(regla.nombre)
            if regla.categoria and correo.categoria == "Sin clasificar":
                correo.categoria = regla.categoria
            # La primera prioridad encontrada se asigna tal cual (puede ser Baja);
            # las siguientes sólo pueden subirla.
            if regla.prioridad and (not prioridad_asignada or
                                    ORDEN_PRIORIDAD.get(regla.prioridad, 9) < ORDEN_PRIORIDAD.get(correo.prioridad, 9)):
                correo.prioridad = regla.prioridad
                prioridad_asignada = True
            for k, v in regla.extraer_datos(correo).items():
                correo.datos.setdefault(k, v)
        if correo.categoria == "Sin clasificar":
            correo.categoria = self.categoria_defecto
        return correo
