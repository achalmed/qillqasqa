---
tipo: readme
estado: activo
---
# plantilla-semana/ — la plantilla NEUTRA de una Semana de Representación

`_plantilla/` es el expediente con que nace una semana (`main.py --nuevo`, o «Nueva semana» en la web): el registro
(`expediente.yaml`) y los cuatro YAML de `datos/` (informe, actividades, pedidos, fotos). No trae nada de ningún
despacho: la prosa son guías entre «…» (lo que `pendientes()` del backend cuenta como «falta escribir») y las filas
de ejemplo (A-01, P-001, F-001, la crónica del día 1) se vacían al crear la semana desde la web.

Se usa cuando la carpeta de los expedientes (`ISR_RAIZ`) no trae su propia `_plantilla/`: Qillqasqa sola, una demo,
una instalación nueva. La del despacho, cuando existe, manda (`config.py`, `PLANTILLA_INFORME`).

`main.py --nuevo` reemplaza `ISR-00`, `SR-00`, `numero: 0`, `anio: 2000`, `mes: 1` y `«slug»`: no cambiarlos aquí.
