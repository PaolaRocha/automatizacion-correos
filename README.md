# Automatización de lectura de correos + plantilla estándar de informes

Herramienta en Python que **lee correos** (de un buzón IMAP como Gmail u Outlook, o de archivos `.eml`),
los **clasifica con reglas configurables**, **extrae datos** (folios, montos, RFC, pedidos, tickets),
**guarda los adjuntos** organizados por categoría y genera un **informe estándar** en HTML, Word y Excel.

La plantilla de informes es independiente de los correos: sirve para cualquier informe con
portada, resumen ejecutivo, indicadores, secciones con tablas y gráficas, conclusiones y anexos.

## Flujo

```
Buzón IMAP / carpeta .eml ──► Parser ──► Motor de reglas ──► Informe estándar ──► HTML · DOCX · XLSX
                                             │
                                             └──► Adjuntos guardados por categoría
```

## Inicio rápido

```bash
git clone https://github.com/PaolaRocha/automatizacion-correos.git
cd automatizacion-correos
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .

# Ejecutar con los 10 correos de ejemplo incluidos
python -m lector_correos --demo
```

El resultado queda en `salida/`:

| Archivo | Contenido |
|---|---|
| `informe_correos_AAAA-MM-DD.html` | Informe listo para ver en el navegador o imprimir a PDF |
| `informe_correos_AAAA-MM-DD.docx` | El mismo informe en Word, editable |
| `informe_correos_AAAA-MM-DD.xlsx` | Indicadores y cada tabla en su propia hoja |
| `adjuntos/<categoría>/` | Archivos adjuntos de los correos |

## Leer tu buzón real (IMAP)

1. Copia `config.example.yaml` como `config.yaml` y cambia `fuente.tipo` a `imap`.
2. Copia `.env.example` como `.env` y escribe tu usuario y una **contraseña de aplicación**
   (Gmail: *Cuenta de Google → Seguridad → Contraseñas de aplicaciones*).
3. Ejecuta:

```bash
python -m lector_correos --config config.yaml
```

El buzón se abre en **modo sólo lectura**: los correos no se marcan como leídos ni se modifican.
`config.yaml` y `.env` están en `.gitignore`, así que tus credenciales nunca se suben al repositorio.

## Reglas de clasificación

Las reglas viven en el YAML y se evalúan en orden. La primera que coincide asigna la categoría; los
datos extraídos y la prioridad más alta de todas las reglas que coinciden se acumulan.

```yaml
reglas:
  - nombre: Facturas y CFDI
    categoria: Facturación
    prioridad: Media
    si:
      texto_contiene: [factura, cfdi]      # basta con una palabra
    extraer:
      folio: 'folio[:\s#]*([A-Z0-9-]{3,})'
      monto: 'total[^$\d]{0,20}\$?\s?([\d,]+\.\d{2})'
```

Condiciones disponibles (todas las de una regla deben cumplirse):

| Condición | Ejemplo |
|---|---|
| `remitente_contiene` | `[cobranza, facturacion]` |
| `dominio` | `cliente-gamma.example` |
| `asunto_contiene` / `cuerpo_contiene` / `texto_contiene` | `[urgente, crítico]` (no distingue mayúsculas ni acentos) |
| `asunto_regex` | `'^RE:\s*Pedido'` |
| `tiene_adjunto` | `true` |
| `tipo_adjunto` | `[.pdf, .xml]` |

## Usar la plantilla de informes en otros proyectos

```python
from lector_correos.plantilla_informe import Informe, Indicador, Seccion, Tabla, Grafica

inf = Informe(titulo="Informe mensual de ventas", area="Comercial", autor="Paola Rocha",
              periodo="Noviembre 2026", organizacion="Mi Empresa")
inf.resumen = "Las ventas crecieron 12% respecto al mes anterior…"
inf.indicadores = [Indicador("Ventas", "$1.2 M", "+12% vs. octubre")]
inf.secciones.append(Seccion(
    "Ventas por región",
    grafica=Grafica("Ventas por región", ["Norte", "Centro", "Sur"], [420, 510, 290]),
    tabla=Tabla(["Región", "Ventas"], [["Norte", "420"], ["Centro", "510"], ["Sur", "290"]]),
))
inf.conclusiones = ["Reforzar la región Sur."]
inf.exportar("salida/ventas_noviembre")   # .html, .docx y .xlsx
```

Para cambiar el diseño del informe HTML, edita `plantillas/informe.html.j2` (Jinja2).

## Automatizar la ejecución

- **Windows (Programador de tareas):** crea una tarea diaria que ejecute
  `C:\ruta\.venv\Scripts\python.exe -m lector_correos --config config.yaml` con la carpeta del proyecto como directorio de inicio.
- **Linux/Mac (cron):** `0 8 * * 1-5 cd /ruta/automatizacion-correos && .venv/bin/python -m lector_correos --config config.yaml`

## Estructura

```
├── src/lector_correos/
│   ├── __main__.py           # Línea de comandos y orquestación
│   ├── config.py             # Configuración YAML y credenciales (.env)
│   ├── fuentes.py            # Buzón IMAP y carpeta de .eml
│   ├── parser.py             # Correo → objeto Correo (texto, HTML, adjuntos)
│   ├── reglas.py             # Motor de reglas y extracción con regex
│   ├── informe_correos.py    # Arma el informe a partir de los correos
│   ├── plantilla_informe.py  # Plantilla estándar: HTML, Word y Excel
│   └── modelos.py
├── plantillas/informe.html.j2
├── ejemplos/correos/         # 10 correos ficticios para la demo
├── tests/                    # Pruebas con pytest
└── config.example.yaml
```

## Pruebas

```bash
pytest
```

Los correos de `ejemplos/` son ficticios y usan dominios `.example`.
