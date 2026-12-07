---
tipo: estado
estado: activo
actualizado: 2026-11-19
---
# estado.md — qillqasqa

El estado único del repo (normativa documental 3.2). Qillqasqa es parte de la plataforma Qillqa y está en producción
desde el corte del 2026-10-22: `~/Documents/qillqa` la monta como paquete (instalado como editable: un reinicio de Qillqa
publica lo que haya en esta carpeta; `../qillqa/docs/decisiones.md` §Producción corre desde los árboles de trabajo), toma
de aquí el marco (`MDD_RUTA`) y corre este servidor de edición simultánea (8001). Su base es `qillqa_qillqasqa`.

## Hecho

| fecha | qué | dónde se ve |
|---|---|---|
| 2026-11-19 | **Hojas**: un módulo aparte para escribir libre en modo Word (notas, apuntes, oralizaciones) sin formulario ni trámite, con el PDF en el papel del despacho (clase `hoja` del marco). Publicado (13:30, web y API, con aviso) | 54f7093, fd83e17; en Qillqa ea3949d |
| 2026-11-12 | **Más espacio para redactar** (divisor entre el texto y la vista previa, recordado) y la tabla con sus anchos en proporción; las manijas bien puestas en el modo Word; el oficio 0215 compactado de 15 a 5 páginas. Publicado (solo la web, 05:52) | 75dcd91, 2665dc2, 96139b9 |
| 2026-11-12 | **Tablas inteligentes en todos los editores**, publicadas (05:14, API y colab reiniciados): letras y números alrededor de la tabla (seleccionar, mover, anchos, rellenar), barra de la tabla con fórmulas y menús, revisar la tabla, filtros y repetidos en pantalla, CSV y Excel, fondos, estilos y página horizontal; también en el informe de la Semana | 234367a, 6c1441b; `../qillqa/docs/arquitectura.md` §42 |
| 2026-11-12 | **Las tablas del editor como hoja de cálculo**, publicadas (03:46, API y colab reiniciados): numerar filas, subtotales y total solo en cifras, formato por columna, ordenar, filas y columnas en bloque, líneas del PDF, mayúsculas; probado con el oficio real 0215 (mismas 8 páginas) | aa6c18d, 6c3442d, d36aa5b; `../qillqa/docs/arquitectura.md` §42 |
| 2026-10-27 | **Mociones de saludo por aniversario** con la forma del modelo del despacho; Formato Word con todos los documentos de cada quien, filtros, días e idioma; la bandeja por días | 764f1a9, ef22cfe, aa1cbb2 |
| 2026-10-26 | **Documentos, cargo y bandeja**: moción de orden del día con las doce clases del STD y su envío por la extensión; revisor obligatorio, revisión con IA antes de firmar, resumen antes de numerar y duplicar varias copias; plazos visibles en la fila y «Reiterar»; cargo con el firmado exigido, el medio de entrega y la fecha leída del sello; pestaña «Respuesta» y «Atendido»; recibidos y referencias con la ventana de adjuntos; sincronizar la laptop y el USB por separado; Formato Word desde «Más» | 4256577, 7028cfd, a098f2f, cc24d25, b577f0a, cb3494b, d9841ef, 4b23982, 0fcb091, 0c56c79, 6d147bb, c52d2e1, 869b11e, dab4cd4, 0ed9d12, 24dcb77, a9ff5c6 |
| 2026-10-25 | **El marco y el catálogo al día**: plantillas legislativas con el reglamento de la Cámara de Diputados; el TUO vigente de la Ley N° 27444 es el D. S. 006-2026-JUS | 814138d, 88c2ede |
| 2026-10-24 | **El interbloqueo de la compilación** (incidente del 2026-10-24 en Qillqa): `compilar` suelta la fila antes de esperar el candado y la base corta toda espera de bloqueo a los dos minutos | 2854d6a, 2fa1a18 |
| 2026-10-22 | **El corte**: producción usa este marco (`MDD_RUTA`) y este servidor de colab, con la base propia `qillqa_qillqasqa` | `../qillqa/estado.md`, el corte del 2026-10-22 |
| 2026-10-22 | **Su demo pública, publicada** en `github.com/achalmed/qillqasqa` (AGPL-3.0, rama huérfana `demo`, escáner limpio; excepción a N 10.1 anotada en `meta/docs/decisiones.md` §4.4), con su recorrido interactivo en `https://achalmed.github.io/qillqasqa/` | `demo/`; `demo/vendor/sitio/` |
| 2026-10-22 | **El nombre viejo sale de aquí** (fase 10.4 de Qillqa, su propuesta §8.9): `origen='qillqa'` y las claves `qillqa:doc:N` (migrados al arrancar, en `db.py`); quedan fijos el esquema de la huella guardada en los firmados y el id de la extensión en Firefox | el commit «Cambio: nombre-qillqa-2026-10-22» |
| 2026-10-22 | **Nace Qillqasqa** (fase 10.3, el último): Gestión documental, Proyectos de ley y la Semana salen de Qillqa con el marco documental (suite anidada), el servidor de edición simultánea, sus catálogos, el lector de proyectos de ley y la extensión de la mesa de partes; Qillqa la monta como paquete y el verde toma de aquí el marco (`MDD_RUTA`) y colab. Demo simulada, sin publicar. Etiqueta `antes-qillqasqa-2026-10-22` (en qillqa) y `UNDO.sh` en `$RESPALDOS_DIR/renombres/2026-10-22-qillqasqa-nace` | el primer commit; `CHANGELOG.md` |

## En curso

Nada en curso.

## Por hacer

| desde | qué | dueño |
|---|---|---|
| 2026-11-14 | **Publicar «Normas citadas»** (rama `wip/2026-11-14-normas-citadas`, después de Yachay `wip/2026-11-14-normas-citadas`; Qillqa registra la pieza `normas.Vistazo`): sin publicar, verificada en una API privada y una web de ensayo | Edison |
| 2026-10-22 | La clave `slug` de la plantilla neutra de la semana (`expediente.yaml`) incumple A03 del validador: es contrato de datos con la API y el generador; decidir si se renombra o se declara ajena en `meta/` | Edison |

## Futuro

- Una instalación fijada por versión para producción (la propuesta de `../qillqa/docs/decisiones.md`), con la que
  esta carpeta deja de ser lo que corre.
