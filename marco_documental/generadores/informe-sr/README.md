---
tipo: readme
estado: activo
---
# informe-sr/ — generador del Informe de Semana de Representación (ISR): YAML → Jinja2 → `.tex` → `build.sh`

## Uso

```bash
main.py 2026-08_SR-01_slug                  # expediente de ISR_RAIZ (representacion/ del despacho) o una ruta
main.py <carpeta> --sin-compilar            # solo escribe editables/
main.py <carpeta> --sin-fotos | --forzar-fotos
main.py <carpeta> --version 0.2 --estado revision
main.py <carpeta> --columnas 1              # variante de lectura a una columna
main.py --nuevo 2026-09 02 slug             # crea el expediente desde _plantilla/
```

Desde el despacho lo llama `<despacho>/representacion/generar.sh`, que carga el `.env` con `MDD_RUTA`,
`MDD_PERFIL`, `ISR_RAIZ`, `DESPACHO_DIR` e `ISR_TOKENS` (tokens de color del perfil de marca).
Dependencias: `python3` con `pyyaml`, `jinja2`, `matplotlib`, `Pillow`.

## La portada

Por omisión, la portada sobria de `../../structures/informe-sr/portada.tex` (`\portadainforme`), byte a byte
la de siempre. Con la clave `portada:` en `informe.yaml`, una del **catálogo de escritura** (diez estilos
visuales, once composiciones; `escritura/docs/portadas.md`):

```yaml
portada: geometrico                                   # el estilo, con su composición
portada: {estilo: institucional, composicion: banda-foto, figura: ninguna, sinfoto: false, sinlogo: false}
portada: actual                                       # la de siempre (igual que no poner la clave)
```

En la web se elige en la pestaña «Informe» de la Semana, viendo la miniatura de cada portada. Las miniaturas
(`portadas/<id>.png`) y el test `templates/informe-sr/portadas-catalogo.tex` los escribe
`python3 miniaturas_portada.py`; se corre de nuevo al añadir un estilo a la capa.

El generador comprueba que el estilo exista en el espejo de escritura (`WRITING_DIR`) y se detiene si no;
emite `\isrportadacatalogo` en el preámbulo (traduce los roles y las voces del catálogo a los colores y
fuentes del marco) y `\portadacatalogo[…]` en la parte 00, con el kicker, el título, el ámbito, el número,
la foto de portada y los emblemas que la portada de siempre ya usaba. El test es
`templates/informe-sr/portadas-catalogo.tex` (`make informe-sr`).

## Estructura

| archivo | qué es |
|---|---|
| `main.py` | orquestación: partes por edición (`publica` / `interna`), `--nuevo` |
| `config.py` | rutas por entorno, nomenclatura, recortes de foto, vocabularios (sectores, tipos), la portada por omisión y los estilos que el catálogo de escritura compone |
| `lib/datos.py`, `lib/fotos.py`, `lib/graficos.py`, `lib/latex.py`, `lib/render.py`, `lib/compilar.py` | carga y validación del YAML; EXIF y recortes; gráficos a PDF; escape y Markdown mínimo; Jinja2 con `\BLOCK{}`/`\VAR{}`; `build.sh` y archivo en `salida/` |
| `plantillas_tex/*.j2` | una plantilla por sección (`parte_*.tex.j2`), `informe.tex.j2` (maestro), `metadata.tex.j2` |
| `docs/arquitectura.md` | motor elegido, capas, modelo de datos, ediciones |
| `plantilla-semana/` | la plantilla NEUTRA de una semana (`_plantilla/`): la que copia `--nuevo` si `ISR_RAIZ` no trae la suya |
| `tokens-neutros.json` | los colores sin perfil de marca (los del núcleo del marco), si no hay `ISR_TOKENS` ni el perfil |

El retrato de la presentación y el pie de foto salen del perfil (`\despachoRetratoBusto`, `\meta{autor}`,
`\meta{cargo}`, `\meta{distrito}`) salvo que el YAML traiga `retrato_pie`.

## Límite honesto

- Los expedientes (datos, fotos, salida) son del despacho, no de este repo; sin `ISR_RAIZ` se usa el
  directorio actual.
- El generador no valida el YAML contra un esquema formal: los errores salen al renderizar. Lo opcional de una
  actividad o un pedido (lugar, participantes, hallazgos, actuación…) llega vacío si falta, y una semana sin pedidos
  ni fotos públicas se compone igual (2026-10-21).
