"""Registro local (SQLite) de los correos ya procesados.

Evita que una ejecución programada vuelva a contar los mismos correos o a guardar
sus adjuntos otra vez. El archivo queda en la carpeta de salida, en tu equipo, y
no se sube al repositorio (está en .gitignore). Sólo guarda datos mínimos:
identificador, fecha, remitente, asunto, categoría y prioridad.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .modelos import Correo

ESQUEMA = """
CREATE TABLE IF NOT EXISTS procesados (
    message_id   TEXT PRIMARY KEY,
    fecha_correo TEXT,
    remitente    TEXT,
    asunto       TEXT,
    categoria    TEXT,
    prioridad    TEXT,
    procesado_en TEXT NOT NULL
)
"""


class Registro:
    def __init__(self, ruta: str | Path):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(self.ruta)
        self._con.execute(ESQUEMA)

    def __enter__(self) -> "Registro":
        return self

    def __exit__(self, *_exc) -> None:
        self.cerrar()

    def ya_procesado(self, correo: Correo) -> bool:
        fila = self._con.execute("SELECT 1 FROM procesados WHERE message_id = ?", (correo.message_id,)).fetchone()
        return fila is not None

    def marcar(self, correos: list[Correo]) -> None:
        ahora = datetime.now().isoformat(timespec="seconds")
        with self._con:
            self._con.executemany(
                "INSERT OR IGNORE INTO procesados VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(c.message_id, c.fecha.isoformat() if c.fecha else None, c.remitente, c.asunto,
                  c.categoria, c.prioridad, ahora) for c in correos],
            )

    def total(self) -> int:
        return self._con.execute("SELECT COUNT(*) FROM procesados").fetchone()[0]

    def cerrar(self) -> None:
        self._con.close()
