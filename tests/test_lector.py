from pathlib import Path

import pytest

from datetime import datetime, timedelta, timezone

from lector_correos.__main__ import ejecutar
from lector_correos.cfdi import enriquecer_con_cfdi, leer_cfdi
from lector_correos.config import ErrorConfig, validar_config
from lector_correos.informe_correos import construir_informe
from lector_correos.modelos import Correo
from lector_correos.registro import Registro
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
    assert correos["01"].datos == {"folio": "F-20931", "monto": "18,450.00", "rfc": "PAL010203AB1"}  # del texto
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


# ---------------------------------------------------------------- fechas
def test_fechas_mezcladas_no_rompen_el_informe():
    con_zona = Correo("a", "x@a.example", [], "urgente", datetime(2026, 12, 1, tzinfo=timezone(timedelta(hours=-6))), "")
    sin_zona = Correo("b", "y@b.example", [], "urgente", datetime(2026, 12, 2), "")
    sin_fecha = Correo("c", "z@c.example", [], "urgente", None, "")
    for c in (con_zona, sin_zona, sin_fecha):
        c.prioridad = "Alta"
    inf = construir_informe([con_zona, sin_zona, sin_fecha])
    assert inf.anexos[0].tabla.filas[0][0] == ""  # el correo sin fecha queda primero


def test_correo_de_ejemplo_sin_fecha(correos):
    assert correos["08"].fecha is None


# ---------------------------------------------------------------- CFDI
def test_lee_cfdi_adjunto(correos):
    c = enriquecer_con_cfdi(correos["01"])
    assert c.facturas[0]["uuid"] == "6F1C2A9E-3B4D-4E5F-8A7B-1C2D3E4F5A6B"
    assert c.facturas[0]["emisor"] == "PROVEEDOR ALFA SA DE CV"
    assert c.datos["monto"] == "18,450.00" and c.datos["uuid"]


def test_xml_que_no_es_cfdi():
    assert leer_cfdi(b"<pedido><total>10</total></pedido>") is None
    assert leer_cfdi(b"esto no es xml") is None


def test_xml_malicioso_se_rechaza():
    bomba = b"""<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]>
    <cfdi:Comprobante xmlns:cfdi="http://www.sat.gob.mx/cfd/4" Total="&b;"/>"""
    assert leer_cfdi(bomba) is None


# ---------------------------------------------------------------- registro
def test_registro_evita_duplicados(cfg, tmp_path, monkeypatch):
    monkeypatch.chdir(RAIZ)
    cfg = {**cfg, "fuente": {"tipo": "carpeta", "carpeta": str(EJEMPLOS)},
           "salida": {**cfg["salida"], "carpeta": str(tmp_path), "formatos": ["html"]}}
    assert len(ejecutar(cfg)) == 1             # primera vez: genera informe
    assert ejecutar(cfg) == []                 # segunda vez: nada nuevo
    assert len(ejecutar(cfg, reprocesar=True)) == 1
    with Registro(tmp_path / "registro.sqlite") as reg:
        assert reg.total() == 10


# ---------------------------------------------------------------- validación
def test_config_con_errores_da_mensaje_claro():
    cfg = {"fuente": {"tipo": "pop3"}, "reglas": [
        {"nombre": "Mala", "prioridad": "Altísima", "si": {"asunto_tiene": "x"}, "extraer": {"folio": "(["}},
        {"categoria": "Sin nombre", "si": {}},
    ]}
    with pytest.raises(ErrorConfig) as e:
        validar_config(cfg)
    msg = str(e.value)
    for texto in ["fuente.tipo", "Altísima", "asunto_tiene", "folio", "falta 'nombre'", "al menos una condición"]:
        assert texto in msg
