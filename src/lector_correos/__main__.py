"""Punto de entrada:  python -m lector_correos --config config.yaml"""

from __future__ import annotations

import argparse
import logging
import re
from datetime import date, timedelta
from pathlib import Path

from .config import cargar_config, credenciales_imap
from .fuentes import BuzonIMAP, CarpetaEML
from .informe_correos import construir_informe
from .reglas import MotorReglas

log = logging.getLogger("lector_correos")


def _seguro(nombre: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nombre).strip() or "archivo"


def ejecutar(cfg: dict, demo: bool = False) -> list[Path]:
    fuente_cfg = cfg["fuente"]
    if demo or fuente_cfg.get("tipo", "carpeta") == "carpeta":
        fuente = CarpetaEML(fuente_cfg.get("carpeta", "ejemplos/correos") if not demo else "ejemplos/correos")
    else:
        usuario, contrasena = credenciales_imap()
        dias = fuente_cfg.get("ultimos_dias")
        fuente = BuzonIMAP(
            servidor=fuente_cfg["servidor"], puerto=fuente_cfg.get("puerto", 993),
            usuario=usuario, contrasena=contrasena, carpeta=fuente_cfg.get("buzon", "INBOX"),
            desde=date.today() - timedelta(days=dias) if dias else None,
            solo_no_leidos=fuente_cfg.get("solo_no_leidos", False), maximo=fuente_cfg.get("maximo", 200),
        )

    motor = MotorReglas(cfg["reglas"], cfg.get("categoria_por_defecto", "Otros"))
    correos = [motor.aplicar(c) for c in fuente.leer()]
    log.info("%d correos clasificados", len(correos))

    salida = Path(cfg["salida"].get("carpeta", "salida"))
    salida.mkdir(parents=True, exist_ok=True)

    if cfg["salida"].get("guardar_adjuntos", True):
        for c in correos:
            for a in c.adjuntos:
                destino = salida / "adjuntos" / _seguro(c.categoria) / f"{_seguro(c.id)}_{_seguro(a.nombre)}"
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(a.contenido)

    informe = construir_informe(correos, cfg["informe"])
    nombre = cfg["salida"].get("nombre_informe", "informe_correos_{fecha}").format(fecha=date.today().isoformat())
    formatos = tuple(cfg["salida"].get("formatos", ["html", "docx", "xlsx"]))
    return informe.exportar(salida / nombre, formatos)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Lee correos, los clasifica con reglas y genera un informe estándar.")
    ap.add_argument("--config", default="config.yaml", help="Archivo de configuración YAML")
    ap.add_argument("--demo", action="store_true", help="Usa los correos de ejemplo en ejemplos/correos")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s  %(message)s")

    ruta_cfg = Path(args.config)
    if not ruta_cfg.exists():
        ruta_cfg = Path("config.example.yaml")
        log.warning("No se encontró %s; usando config.example.yaml", args.config)
    for ruta in ejecutar(cargar_config(ruta_cfg), demo=args.demo):
        print(f"Informe generado: {ruta}")


if __name__ == "__main__":
    main()
