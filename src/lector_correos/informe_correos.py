"""Convierte una lista de correos procesados en un `Informe` con la plantilla estándar."""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from .modelos import Correo
from .plantilla_informe import Grafica, Indicador, Informe, Seccion, Tabla
from .reglas import ORDEN_PRIORIDAD


def _periodo(correos: list[Correo]) -> str:
    con_fecha = sorted((c for c in correos if c.fecha), key=lambda c: c.marca_tiempo)
    if not con_fecha:
        return ""
    return f"{con_fecha[0].fecha:%d/%m/%Y} – {con_fecha[-1].fecha:%d/%m/%Y}"


def _monto(texto: str) -> float:
    try:
        return float(texto.replace(",", "").replace("$", ""))
    except (ValueError, AttributeError):
        return 0.0


def construir_informe(correos: list[Correo], meta: dict | None = None) -> Informe:
    meta = meta or {}
    total = len(correos)
    por_cat = Counter(c.categoria for c in correos)
    por_prio = Counter(c.prioridad for c in correos)
    con_adj = sum(1 for c in correos if c.adjuntos)
    altas = [c for c in correos if c.prioridad == "Alta"]
    montos = [_monto(c.datos["monto"]) for c in correos if "monto" in c.datos]
    remitentes = Counter(c.remitente for c in correos).most_common(5)

    inf = Informe(
        titulo=meta.get("titulo", "Informe de correos recibidos"),
        area=meta.get("area", ""),
        autor=meta.get("autor", "Proceso automático"),
        organizacion=meta.get("organizacion", ""),
        periodo=meta.get("periodo") or _periodo(correos),
        fecha=datetime.now(),
    )

    cat_top = por_cat.most_common(1)[0] if por_cat else ("—", 0)
    inf.resumen = (
        f"Se procesaron {total} correos. La categoría con más volumen fue «{cat_top[0]}» "
        f"({cat_top[1]} correos, {cat_top[1] / total:.0%} del total). "
        f"{len(altas)} correos se marcaron con prioridad alta y {con_adj} incluían archivos adjuntos."
        + (f" Los documentos de facturación suman ${sum(montos):,.2f}." if montos else "")
    ) if total else "No se encontraron correos en el periodo seleccionado."

    inf.indicadores = [
        Indicador("Correos procesados", str(total), inf.periodo),
        Indicador("Prioridad alta", str(len(altas)), f"{len(altas) / total:.0%} del total" if total else ""),
        Indicador("Con adjuntos", str(con_adj), f"{sum(len(c.adjuntos) for c in correos)} archivos"),
        Indicador("Categorías", str(len(por_cat)), ", ".join(k for k, _ in por_cat.most_common(3))),
    ]
    if montos:
        inf.indicadores.append(Indicador("Monto facturado", f"${sum(montos):,.2f}", f"{len(montos)} documentos"))

    inf.secciones.append(Seccion(
        "Distribución por categoría",
        texto="Clasificación obtenida por el motor de reglas definido en el archivo de configuración.",
        grafica=Grafica("Correos por categoría", list(por_cat.keys()), list(por_cat.values())),
        tabla=Tabla(["Categoría", "Correos", "% del total"],
                    [[k, str(v), f"{v / total:.0%}"] for k, v in por_cat.most_common()]),
    ))

    if altas:
        inf.secciones.append(Seccion(
            "Correos que requieren atención",
            texto="Correos con prioridad alta, ordenados por fecha de recepción.",
            tabla=Tabla(["Fecha", "Remitente", "Asunto", "Categoría", "Datos extraídos"],
                        [[f"{c.fecha:%d/%m %H:%M}" if c.fecha else "", c.remitente, c.asunto, c.categoria,
                          "; ".join(f"{k}: {v}" for k, v in c.datos.items())]
                         for c in sorted(altas, key=lambda c: c.marca_tiempo)]),
        ))

    extraidos = [c for c in correos if c.datos]
    if extraidos:
        campos = sorted({k for c in extraidos for k in c.datos})
        inf.secciones.append(Seccion(
            "Datos extraídos automáticamente",
            texto="Valores identificados en el asunto o cuerpo mediante expresiones regulares.",
            tabla=Tabla(["Asunto"] + [c.upper() if len(c) <= 3 else c.capitalize() for c in campos],
                        [[c.asunto] + [c.datos.get(k, "") for k in campos] for c in extraidos]),
        ))

    facturas = [f for c in correos for f in c.facturas]
    if facturas:
        total_cfdi = sum(_monto(f["total"]) for f in facturas)
        inf.secciones.append(Seccion(
            "Facturas electrónicas (CFDI)",
            texto=(f"Datos leídos directamente de {len(facturas)} archivos XML adjuntos. "
                   f"Suman ${total_cfdi:,.2f}. Estos valores son exactos y sustituyen a los extraídos del texto del correo."),
            tabla=Tabla(["Emisor", "RFC emisor", "Folio", "Fecha", "Tipo", "Total", "Moneda", "UUID"],
                        [[f["emisor"], f["rfc_emisor"], f"{f['serie']}-{f['folio']}".strip("-"), f["fecha"][:10],
                          f["tipo"], f"${_monto(f['total']):,.2f}", f["moneda"], f["uuid"]] for f in facturas]),
        ))

    inf.secciones.append(Seccion(
        "Remitentes más frecuentes",
        tabla=Tabla(["Remitente", "Correos"], [[r, str(n)] for r, n in remitentes]),
    ))

    inf.conclusiones = []
    if altas:
        inf.conclusiones.append(f"Atender los {len(altas)} correos de prioridad alta listados en la sección correspondiente.")
    if por_cat.get("Otros"):
        n = por_cat["Otros"]
        inf.conclusiones.append(f"Revisar {'el correo' if n == 1 else f'los {n} correos'} sin clasificar y, si se repiten casos parecidos, crear reglas nuevas.")
    if con_adj:
        inf.conclusiones.append("Los adjuntos se guardaron en la carpeta de salida, organizados por categoría.")
    if not inf.conclusiones:
        inf.conclusiones.append("Sin pendientes relevantes en el periodo.")

    inf.anexos.append(Seccion(
        "Detalle de todos los correos",
        tabla=Tabla(["Fecha", "Remitente", "Asunto", "Categoría", "Prioridad", "Adjuntos", "Reglas"],
                    [[f"{c.fecha:%d/%m/%Y %H:%M}" if c.fecha else "", c.remitente, c.asunto, c.categoria,
                      c.prioridad, ", ".join(a.nombre for a in c.adjuntos), ", ".join(c.reglas_aplicadas)]
                     for c in sorted(correos, key=lambda c: (ORDEN_PRIORIDAD.get(c.prioridad, 9), c.marca_tiempo))]),
    ))
    return inf
