"""Carga de configuración (YAML) y credenciales (variables de entorno / .env)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv es opcional
    def load_dotenv(*_a, **_k):
        return False


def cargar_config(ruta: str | Path) -> dict[str, Any]:
    load_dotenv()
    with open(ruta, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("fuente", {"tipo": "carpeta", "carpeta": "ejemplos/correos"})
    cfg.setdefault("reglas", [])
    cfg.setdefault("informe", {})
    cfg.setdefault("salida", {"carpeta": "salida", "guardar_adjuntos": True})
    return cfg


def credenciales_imap() -> tuple[str, str]:
    usuario = os.getenv("CORREO_USUARIO")
    contrasena = os.getenv("CORREO_CONTRASENA")
    if not usuario or not contrasena:
        raise SystemExit(
            "Faltan credenciales: define CORREO_USUARIO y CORREO_CONTRASENA en el archivo .env "
            "(ver .env.example). En Gmail/Outlook usa una contraseña de aplicación."
        )
    return usuario, contrasena
