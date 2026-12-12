"""Plantilla estándar de informes.

Define una estructura de informe reutilizable (portada, resumen ejecutivo, indicadores,
secciones con texto/tablas/gráficas, conclusiones y anexos) y la exporta a HTML, Word
(.docx) y Excel. Es independiente de los correos: puede usarse para cualquier informe.

Ejemplo:
    inf = Informe(titulo="Informe semanal", area="Operaciones", autor="Ana López")
    inf.resumen = "Durante la semana se atendieron 120 solicitudes…"
    inf.indicadores = [Indicador("Solicitudes", "120", "+8% vs. semana anterior")]
    inf.secciones.append(Seccion("Detalle", tabla=Tabla(["Col A", "Col B"], [["1", "2"]])))
    inf.exportar("salida/informe")   # crea .html, .docx y .xlsx
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

DIR_PLANTILLAS = Path(__file__).resolve().parents[2] / "plantillas"


@dataclass
class Indicador:
    nombre: str
    valor: str
    detalle: str = ""


@dataclass
class Tabla:
    columnas: list[str]
    filas: list[list[str]]


@dataclass
class Grafica:
    titulo: str
    etiquetas: list[str]
    valores: list[float]
    tipo: str = "barras"  # barras | pastel

    def png(self) -> bytes:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(7, 3.4), dpi=130)
        colores = ["#1f4e79", "#2e75b6", "#9dc3e6", "#c55a11", "#f4b183", "#548235", "#a9d18e", "#7f7f7f"]
        if self.tipo == "pastel":
            ax.pie(self.valores, labels=self.etiquetas, autopct="%1.0f%%", colors=colores[: len(self.valores)],
                   startangle=90, textprops={"fontsize": 8})
            ax.axis("equal")
        else:
            barras = ax.barh(self.etiquetas[::-1], self.valores[::-1], color=colores[1])
            ax.bar_label(barras, padding=3, fontsize=8)
            ax.spines[["top", "right"]].set_visible(False)
            ax.tick_params(labelsize=8)
            from matplotlib.ticker import MaxNLocator
            ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.set_title(self.titulo, fontsize=10, loc="left")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        return buf.getvalue()

    def data_uri(self) -> str:
        return "data:image/png;base64," + base64.b64encode(self.png()).decode()


@dataclass
class Seccion:
    titulo: str
    texto: str = ""
    tabla: Tabla | None = None
    grafica: Grafica | None = None
    vinetas: list[str] = field(default_factory=list)


@dataclass
class Informe:
    titulo: str
    area: str = ""
    autor: str = ""
    periodo: str = ""
    organizacion: str = ""
    fecha: datetime = field(default_factory=datetime.now)
    resumen: str = ""
    indicadores: list[Indicador] = field(default_factory=list)
    secciones: list[Seccion] = field(default_factory=list)
    conclusiones: list[str] = field(default_factory=list)
    anexos: list[Seccion] = field(default_factory=list)

    # ------------------------------------------------------------------ HTML
    def a_html(self, plantilla: str = "informe.html.j2") -> str:
        env = Environment(loader=FileSystemLoader(DIR_PLANTILLAS), autoescape=select_autoescape(["html", "j2"]))
        return env.get_template(plantilla).render(inf=self)

    # ------------------------------------------------------------------ Word
    def a_docx(self, ruta: str | Path) -> Path:
        from docx import Document
        from docx.enum.table import WD_TABLE_ALIGNMENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Inches, Pt, RGBColor

        azul = RGBColor(0x1F, 0x4E, 0x79)
        doc = Document()
        for s in doc.sections:
            s.left_margin = s.right_margin = Inches(1)
        normal = doc.styles["Normal"]
        normal.font.name, normal.font.size = "Calibri", Pt(11)
        for nivel in (1, 2):
            doc.styles[f"Heading {nivel}"].font.color.rgb = azul

        def sombrear(celda, color):
            tcpr = celda._tc.get_or_add_tcPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color)
            tcpr.append(shd)

        def tabla(t: Tabla):
            tb = doc.add_table(rows=1, cols=len(t.columnas))
            tb.style = "Table Grid"; tb.alignment = WD_TABLE_ALIGNMENT.CENTER
            for i, col in enumerate(t.columnas):
                c = tb.rows[0].cells[i]; c.text = ""
                r = c.paragraphs[0].add_run(col); r.bold = True; r.font.color.rgb = RGBColor(255, 255, 255); r.font.size = Pt(9.5)
                sombrear(c, "1F4E79")
            for k, fila in enumerate(t.filas):
                celdas = tb.add_row().cells
                for i, v in enumerate(fila):
                    celdas[i].text = str(v)
                    for p in celdas[i].paragraphs:
                        for r in p.runs: r.font.size = Pt(9.5)
                    if k % 2: sombrear(celdas[i], "EAF1F8")
            doc.add_paragraph()

        def seccion(s: Seccion, nivel=1):
            doc.add_heading(s.titulo, level=nivel)
            for parrafo in filter(None, s.texto.split("\n\n")):
                doc.add_paragraph(parrafo.strip())
            for v in s.vinetas:
                doc.add_paragraph(v, style="List Bullet")
            if s.grafica:
                doc.add_picture(io.BytesIO(s.grafica.png()), width=Inches(6))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            if s.tabla:
                tabla(s.tabla)

        # Portada
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(self.organizacion.upper()); r.font.size = Pt(10); r.font.color.rgb = RGBColor(0x7F, 0x7F, 0x7F)
        t = doc.add_paragraph(); r = t.add_run(self.titulo); r.bold = True; r.font.size = Pt(24); r.font.color.rgb = azul
        meta = [("Área", self.area), ("Periodo", self.periodo), ("Elaboró", self.autor),
                ("Fecha de emisión", self.fecha.strftime("%d/%m/%Y %H:%M"))]
        for etq, val in meta:
            if val:
                p = doc.add_paragraph(); p.add_run(f"{etq}: ").bold = True; p.add_run(val)

        if self.resumen:
            doc.add_heading("Resumen ejecutivo", level=1)
            doc.add_paragraph(self.resumen)
        if self.indicadores:
            doc.add_heading("Indicadores clave", level=1)
            tabla(Tabla(["Indicador", "Valor", "Detalle"], [[i.nombre, i.valor, i.detalle] for i in self.indicadores]))
        for s in self.secciones:
            seccion(s)
        if self.conclusiones:
            doc.add_heading("Conclusiones y recomendaciones", level=1)
            for c in self.conclusiones:
                doc.add_paragraph(c, style="List Number")
        if self.anexos:
            doc.add_page_break()
            doc.add_heading("Anexos", level=1)
            for s in self.anexos:
                seccion(s, nivel=2)

        # Pie de página
        pie = doc.sections[0].footer.paragraphs[0]
        pie.text = f"{self.titulo} · {self.area} · Generado automáticamente"
        pie.runs[0].font.size = Pt(8)
        ruta = Path(ruta); ruta.parent.mkdir(parents=True, exist_ok=True)
        doc.save(ruta)
        return ruta

    # ------------------------------------------------------------------ Excel
    def a_excel(self, ruta: str | Path) -> Path:
        import pandas as pd

        ruta = Path(ruta); ruta.parent.mkdir(parents=True, exist_ok=True)
        with pd.ExcelWriter(ruta, engine="openpyxl") as xw:
            pd.DataFrame([vars(i) for i in self.indicadores] or [{"nombre": "", "valor": "", "detalle": ""}]) \
                .rename(columns=str.capitalize).to_excel(xw, sheet_name="Indicadores", index=False)
            usados = set()
            for s in self.secciones + self.anexos:
                if not s.tabla:
                    continue
                nombre = "".join(ch for ch in s.titulo if ch not in "[]:*?/\\")[:28] or "Tabla"
                while nombre in usados:
                    nombre = nombre[:26] + str(len(usados))
                usados.add(nombre)
                pd.DataFrame(s.tabla.filas, columns=s.tabla.columnas).to_excel(xw, sheet_name=nombre, index=False)
            for hoja in xw.book.worksheets:
                for col in hoja.columns:
                    ancho = max(len(str(c.value or "")) for c in col)
                    hoja.column_dimensions[col[0].column_letter].width = min(max(10, ancho + 2), 60)
        return ruta

    # ------------------------------------------------------------------ Todo
    def exportar(self, base: str | Path, formatos: tuple[str, ...] = ("html", "docx", "xlsx")) -> list[Path]:
        base = Path(base); base.parent.mkdir(parents=True, exist_ok=True)
        rutas = []
        if "html" in formatos:
            r = base.with_suffix(".html"); r.write_text(self.a_html(), encoding="utf-8"); rutas.append(r)
        if "docx" in formatos:
            rutas.append(self.a_docx(base.with_suffix(".docx")))
        if "xlsx" in formatos:
            rutas.append(self.a_excel(base.with_suffix(".xlsx")))
        return rutas
