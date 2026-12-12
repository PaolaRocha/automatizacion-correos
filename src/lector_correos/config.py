"""Carga y validación de la configuración (YAML) y de las credenciales (variables de entorno / .env)."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv es opcional
    def load_dotenv(*_a, **_k):
        return False

CONDICIONES = {"remitente_contiene", "dominio", "asunto_contiene", "cuerpo_contiene", "texto_contiene",
               "tiene_adjunto", "tipo_adjunto", "asunto_regex"}
CLAVES_REGLA = {"nombre", "categoria", "prioridad", "si", "extraer"}
PRIORIDADES = {"Alta", "Media", "Normal", "Baja"}
FORMATOS = {"html", "docx", "xlsx"}


class ErrorConfig(SystemExit):
    """Error de configuración con un mensaje claro para el usuario."""


def validar_config(cfg: dict[str, Any]) -> None:
    """Revisa el archivo antes de procesar nada y junta todos los errores en un solo mensaje."""
    errores: list[str] = []

    fuente = cfg.get("fuente", {})
    tipo = fuente.get("tipo", "carpeta")
    if tipo not in ("carpeta", "imap"):
        errores.append(f"fuente.tipo debe ser 'carpeta' o 'imap', no '{tipo}'.")
    if tipo == "imap" and not fuente.get("servidor"):
        errores.append("fuente.servidor es obligatorio cuando fuente.tipo es 'imap'.")

    reglas = cfg.get("reglas", [])
    if not isinstance(reglas, list):
        errores.append("'reglas' debe ser una lista.")
        reglas = []
    for n, regla in enumerate(reglas, 1):
        nombre = regla.get("nombre") if isinstance(regla, dict) else None
        donde = f"Regla {n}" + (f" ('{nombre}')" if nombre else "")
        if not isinstance(regla, dict):
            errores.append(f"{donde}: debe ser un bloque con 'nombre', 'si', etc.")
            continue
        if not nombre:
            errores.append(f"{donde}: falta 'nombre'.")
        for clave in set(regla) - CLAVES_REGLA:
            errores.append(f"{donde}: clave desconocida '{clave}'. Válidas: {', '.join(sorted(CLAVES_REGLA))}.")
        if regla.get("prioridad") and regla["prioridad"] not in PRIORIDADES:
            errores.append(f"{donde}: prioridad '{regla['prioridad']}' no válida. Usa {', '.join(sorted(PRIORIDADES))}.")
        si = regla.get("si", {})
        if not isinstance(si, dict) or not si:
            errores.append(f"{donde}: 'si' debe tener al menos una condición.")
            si = {}
        for cond in set(si) - CONDICIONES:
            errores.append(f"{donde}: condición desconocida '{cond}'. Válidas: {', '.join(sorted(CONDICIONES))}.")
        patrones = dict(regla.get("extraer") or {})
        if "asunto_regex" in si:
            patrones["si.asunto_regex"] = si["asunto_regex"]
        for campo, patron in patrones.items():
            try:
                re.compile(str(patron))
            except re.error as e:
                errores.append(f"{donde}: la expresión regular de '{campo}' no es válida ({e}).")

    formatos = set(cfg.get("salida", {}).get("formatos", FORMATOS))
    if formatos - FORMATOS:
        errores.append(f"salida.formatos tiene valores no válidos: {', '.join(sorted(formatos - FORMATOS))}.")

    if errores:
        raise ErrorConfig("Hay errores en la configuración:\n  - " + "\n  - ".join(errores))


def cargar_config(ruta: str | Path) -> dict[str, Any]:
    load_dotenv()
    with open(ruta, encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    cfg.setdefault("fuente", {"tipo": "carpeta", "carpeta": "ejemplos/correos"})
    cfg["reglas"] = cfg.get("reglas") or []
    cfg.setdefault("informe", {})
    cfg.setdefault("salida", {"carpeta": "salida", "guardar_adjuntos": True})
    validar_config(cfg)
    return cfg


def credenciales_imap() -> tuple[str, str]:
    usuario = os.getenv("CORREO_USUARIO")
    contrasena = os.getenv("CORREO_CONTRASENA")
    if not usuario or not contrasena:
        raise ErrorConfig(
            "Faltan credenciales: define CORREO_USUARIO y CORREO_CONTRASENA en el archivo .env "
            "(ver .env.example). En Gmail usa una contraseña de aplicación."
        )
    return usuario, contrasena
