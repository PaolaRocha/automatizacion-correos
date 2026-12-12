# Automatización de lectura de correos + plantilla estándar de informes

[![Pruebas](https://github.com/PaolaRocha/automatizacion-correos/actions/workflows/pruebas.yml/badge.svg)](https://github.com/PaolaRocha/automatizacion-correos/actions/workflows/pruebas.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-green.svg)](LICENSE)

Herramienta en Python que **lee correos** (de un buzón IMAP como Gmail u Outlook, o de archivos `.eml`),
los **clasifica con reglas configurables**, **extrae datos** (folios, montos, RFC, pedidos, tickets),
**lee las facturas electrónicas (CFDI)** adjuntas en XML, **guarda los adjuntos** organizados por categoría
y genera un **informe estándar** en HTML, Word y Excel.

![Ejemplo del informe generado](docs/informe_ejemplo.png)

La plantilla de informes es independiente de los correos: sirve para cualquier informe con
portada, resumen ejecutivo, indicadores, secciones con tablas y gráficas, conclusiones y anexos.

## Flujo

```
Buzón IMAP / carpeta .eml ──► ¿Ya procesado? ──► Parser ──► Motor de reglas ──► Lectura de CFDI ──► Informe estándar
                                  (registro)                                                          HTML · DOCX · XLSX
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

## Ejecuciones programadas sin duplicados

Cada correo procesado se anota en un registro local (`salida/registro.sqlite`) con su identificador
único (`Message-ID`). En la siguiente ejecución esos correos se omiten, así que el informe y los adjuntos
sólo incluyen lo nuevo. Si no hay correos nuevos, no se genera informe.

```bash
python -m lector_correos --config config.yaml                # sólo correos nuevos
python -m lector_correos --config config.yaml --reprocesar   # todos, ignorando el registro
```

Los correos se marcan como procesados únicamente cuando el informe se generó bien. El modo `--demo` no usa el registro.

## Facturas electrónicas (CFDI)

Si un correo trae un XML de CFDI 3.3 o 4.0, se leen directamente el emisor, RFC, serie y folio, fecha, tipo,
subtotal, total, moneda y UUID del timbre fiscal. Estos datos son exactos y sustituyen a los que se obtienen del
texto del correo con expresiones regulares. El informe incluye una sección con todas las facturas y su suma.

El XML se analiza con [`defusedxml`](https://pypi.org/project/defusedxml/), que bloquea archivos maliciosos
(entidades externas, "bombas" de expansión), y con un límite de tamaño.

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

Antes de procesar nada se valida el archivo de configuración. Si hay errores (una condición mal escrita,
una prioridad que no existe, una expresión regular inválida), se muestran todos juntos indicando la regla:

```
Hay errores en la configuración:
  - Regla 2 ('Urgente'): condición desconocida 'asunto_tiene'. Válidas: asunto_contiene, ...
  - Regla 4 ('Facturas'): la expresión regular de 'folio' no es válida (missing ), unterminated subpattern).
```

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

## Privacidad y seguridad

- Las credenciales van en `.env` y la configuración personal en `config.yaml`; ambos están en `.gitignore`.
- Todo lo generado (informes, adjuntos, registro) queda en `salida/`, también excluida del repositorio.
- El buzón se abre en modo sólo lectura y los adjuntos mayores a `tamano_maximo_adjunto_mb` no se guardan.
- Los correos de ejemplo, RFC y empresas son ficticios.

## Estructura

```
├── src/lector_correos/
│   ├── __main__.py           # Línea de comandos y orquestación
│   ├── config.py             # Configuración YAML, validación y credenciales (.env)
│   ├── fuentes.py            # Buzón IMAP y carpeta de .eml
│   ├── parser.py             # Correo → objeto Correo (texto, HTML, adjuntos)
│   ├── reglas.py             # Motor de reglas y extracción con regex
│   ├── cfdi.py               # Lectura segura de facturas XML (CFDI 3.3 / 4.0)
│   ├── registro.py           # Registro SQLite de correos ya procesados
│   ├── informe_correos.py    # Arma el informe a partir de los correos
│   ├── plantilla_informe.py  # Plantilla estándar: HTML, Word y Excel
│   └── modelos.py
├── plantillas/informe.html.j2
├── ejemplos/correos/         # 10 correos ficticios para la demo
├── tests/                    # Pruebas con pytest
├── docs/informe_ejemplo.png
├── .github/workflows/        # Pruebas automáticas en GitHub Actions
└── config.example.yaml
```

## Pruebas

```bash
pytest
```

Las pruebas se ejecutan también en GitHub Actions con Python 3.10 a 3.13 en cada cambio que se sube.

## Licencia

[MIT](LICENSE) © 2026 Paola Rocha

Los correos de `ejemplos/` son ficticios y usan dominios `.example`.
