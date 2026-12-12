"""Punto de entrada:  python -m lector_correos --config config.yaml"""

from __future__ import annotations

import argparse
import logging
import re
from datetime import date, timedelta
from pathlib import Path

from .cfdi import enriquecer_con_cfdi
from .config import cargar_config, credenciales_imap
from .fuentes import BuzonIMAP, CarpetaEML
from .informe_correos import construir_informe
from .registro import Registro
from .reglas import MotorReglas

log = logging.getLogger("lector_correos")


def _seguro(nombre: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nombre).strip() or "archivo"


def _fuente(cfg: dict, demo: bool):
    fuente_cfg = cfg["fuente"]
    if demo:
        return CarpetaEML("ejemplos/correos")
    if fuente_cfg.get("tipo", "carpeta") == "carpeta":
        return CarpetaEML(fuente_cfg.get("carpeta", "ejemplos/correos"))
    usuario, contrasena = credenciales_imap()
    dias = fuente_cfg.get("ultimos_dias")
    return BuzonIMAP(
        servidor=fuente_cfg["servidor"], puerto=fuente_cfg.get("puerto", 993),
        usuario=usuario, contrasena=contrasena, carpeta=fuente_cfg.get("buzon", "INBOX"),
        desde=date.today() - timedelta(days=dias) if dias else None,
        solo_no_leidos=fuente_cfg.get("solo_no_leidos", False), maximo=fuente_cfg.get("maximo", 200),
    )


def _guardar_adjuntos(correos, salida: Path, limite_mb: float) -> None:
    limite = limite_mb * 1024 * 1024
    for c in correos:
        for a in c.adjuntos:
            if len(a.contenido) > limite:
                log.warning("Adjunto omitido por tamaño (%.1f MB): %s", len(a.contenido) / 1048576, a.nombre)
                continue
            destino = salida / "adjuntos" / _seguro(c.categoria) / f"{_seguro(c.id)}_{_seguro(a.nombre)}"
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(a.contenido)


def ejecutar(cfg: dict, demo: bool = False, reprocesar: bool = False) -> list[Path]:
    salida_cfg = cfg["salida"]
    salida = Path(salida_cfg.get("carpeta", "salida"))
    salida.mkdir(parents=True, exist_ok=True)

    # En modo demo no se usa el registro, para que la demostración siempre muestre los 10 correos.
    usar_registro = bool(salida_cfg.get("registro", "registro.sqlite")) and not demo and not reprocesar
    registro = Registro(salida / salida_cfg.get("registro", "registro.sqlite")) if usar_registro else None

    motor = MotorReglas(cfg["reglas"], cfg.get("categoria_por_defecto", "Otros"))
    correos, omitidos = [], 0
    try:
        for correo in _fuente(cfg, demo).leer():
            if registro and registro.ya_procesado(correo):
                omitidos += 1
                continue
            correos.append(enriquecer_con_cfdi(motor.aplicar(correo)))
        if omitidos:
            log.info("%d correos ya se habían procesado antes y se omitieron", omitidos)
        log.info("%d correos nuevos clasificados", len(correos))

        if not correos:
            log.info("No hay correos nuevos; no se genera informe.")
            return []

        if salida_cfg.get("guardar_adjuntos", True):
            _guardar_adjuntos(correos, salida, float(salida_cfg.get("tamano_maximo_adjunto_mb", 25)))

        informe = construir_informe(correos, cfg["informe"])
        nombre = salida_cfg.get("nombre_informe", "informe_correos_{fecha}").format(fecha=date.today().isoformat())
        rutas = informe.exportar(salida / nombre, tuple(salida_cfg.get("formatos", ["html", "docx", "xlsx"])))
        if registro:  # Sólo se marcan como procesados cuando el informe se generó bien
            registro.marcar(correos)
        return rutas
    finally:
        if registro:
            registro.cerrar()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Lee correos, los clasifica con reglas y genera un informe estándar.")
    ap.add_argument("--config", default="config.yaml", help="Archivo de configuración YAML")
    ap.add_argument("--demo", action="store_true", help="Usa los correos de ejemplo en ejemplos/correos")
    ap.add_argument("--reprocesar", action="store_true",
                    help="Ignora el registro y vuelve a procesar también los correos ya vistos")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s  %(message)s")

    ruta_cfg = Path(args.config)
    if not ruta_cfg.exists():
        ruta_cfg = Path("config.example.yaml")
        log.warning("No se encontró %s; usando config.example.yaml", args.config)
    for ruta in ejecutar(cargar_config(ruta_cfg), demo=args.demo, reprocesar=args.reprocesar):
        print(f"Informe generado: {ruta}")


if __name__ == "__main__":
    main()
