from pathlib import Path

import pytest

from lector_correos.__main__ import ejecutar
from lector_correos.config import cargar_config
from lector_correos.fuentes import CarpetaEML
from lector_correos.plantilla_informe import Indicador, Informe, Seccion, Tabla
from lector_correos.reglas import MotorReglas

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "ejemplos" / "correos"


@pytest.fixture(scope="module")
def cfg():
    return cargar_config(RAIZ / "config.example.yaml")


@pytest.fixture(scope="module")
def correos(cfg):
    motor = MotorReglas(cfg["reglas"])
    return {c.id: motor.aplicar(c) for c in CarpetaEML(EJEMPLOS).leer()}


def test_lee_todos_los_ejemplos(correos):
    assert len(correos) == 10


def test_parser_adjuntos_y_html(correos):
    assert [a.nombre for a in correos["01"].adjuntos] == ["F-20931.pdf", "F-20931.xml"]
    assert "cotización" in correos["04"].cuerpo  # correo con parte HTML


def test_clasificacion(correos):
    assert correos["01"].categoria == "Facturación"
    assert correos["03"].categoria == "Ventas"
    assert correos["05"].categoria == "Soporte"
    assert correos["06"].categoria == "RR. HH."
    assert correos["07"].categoria == "Boletines"
    assert correos["10"].categoria == "Otros"


def test_prioridades(correos):
    assert correos["02"].prioridad == "Alta"   # factura vencida
    assert correos["04"].prioridad == "Alta"   # urgente
    assert correos["07"].prioridad == "Baja"


def test_extraccion(correos):
    assert correos["01"].datos == {"folio": "F-20931", "monto": "18,450.00", "rfc": "PAL010203AB1"}
    assert correos["03"].datos["pedido"] == "OC-7781"
    assert correos["03"].datos["cantidad"] == "250"
    assert correos["05"].datos["ticket"] == "INC-3302"


def test_plantilla_generica(tmp_path):
    inf = Informe(titulo="Prueba", area="QA", resumen="Texto",
                  indicadores=[Indicador("Casos", "3")],
                  secciones=[Seccion("Tabla", tabla=Tabla(["A", "B"], [["1", "2"]]))])
    rutas = inf.exportar(tmp_path / "x")
    assert {r.suffix for r in rutas} == {".html", ".docx", ".xlsx"}
    assert "Prueba" in rutas[0].read_text(encoding="utf-8")


def test_flujo_completo(cfg, tmp_path, monkeypatch):
    monkeypatch.chdir(RAIZ)
    cfg = {**cfg, "salida": {**cfg["salida"], "carpeta": str(tmp_path)}}
    rutas = ejecutar(cfg, demo=True)
    assert all(r.exists() and r.stat().st_size > 0 for r in rutas)
    assert (tmp_path / "adjuntos" / "Facturación").is_dir()
