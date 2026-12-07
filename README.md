# Qillqasqa — gestión documental, proyectos de ley e informes de semana

Qillqasqa («lo escrito» en quechua) reúne tres módulos que trabajan juntos sobre un marco documental LuaLaTeX:
**Gestión documental** (redactar, numerar con un contador transaccional, compilar a PDF, firmar y seguir el trámite),
**Proyectos de ley** (partes, fases, fuentes y edición simultánea) y la **Semana de representación** (actividades,
pedidos, fotos y su informe en PDF). Trae el marco (`marco_documental/`) y el servidor de edición simultánea
(`web/colab/`). Es un conjunto de módulos de [Tiqsi](https://github.com/achalmed/tiqsi): funciona solo, con el anfitrión
mínimo de Tiqsi, o dentro de una plataforma que lo monte por sus manifiestos (como Qillqa).

**Recorrido interactivo:** <https://achalmed.github.io/qillqasqa/> (el código del sitio está en [`sitio/`](sitio/)).

```bash
/usr/bin/python3 -m venv .venv && .venv/bin/pip install -r requirements.txt -e '.[pruebas,sola]'   # requiere tiqsi
.venv/bin/python -m pytest -q tests
npm install && npm run web:construir && npm run web:pruebas
QILLQASQA_DATABASE_URL=postgresql+asyncpg://…/qillqasqa QILLQASQA_DIR=… JWT_SECRET=<32 o más caracteres> \
  QILLQASQA_WEB=web/dist .venv/bin/uvicorn qillqasqa.sola:app --port 8040
```

Compilar exige LuaLaTeX y Biber (TeX Live); el informe de la semana, un Python con jinja2, matplotlib y Pillow
(`ISR_PYTHON`). Esta es una **versión de demostración**. Licencia: AGPL-3.0 (`LICENSE`).
