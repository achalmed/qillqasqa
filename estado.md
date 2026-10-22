---
tipo: estado
estado: activo
actualizado: 2026-10-22
---
# estado.md — qillqasqa

El estado único del repo (normativa documental 3.2). Qillqasqa es parte de la plataforma Qillqa en el entorno verde: lo
monta `~/Documents/qillqa` (su `scripts/verde.sh`); producción sigue en su carpeta, con su propio marco documental, hasta el
corte (fase 10.6 de `../qillqa/docs/plataforma/propuesta-repositorios.md`).

## Hecho

| fecha | qué | dónde se ve |
|---|---|---|
| 2026-10-22 | **El nombre viejo sale de aquí** (fase 10.4 de Qillqa, su propuesta §8.9): `origen='qillqa'` y las claves `qillqa:doc:N` (migrados al arrancar, en `db.py`); quedan fijos el esquema de la huella guardada en los firmados y el id de la extensión en Firefox | el commit «Cambio: nombre-qillqa-2026-10-22» |
| 2026-10-22 | **Nace Qillqasqa** (fase 10.3, el último): Gestión documental, Proyectos de ley y la Semana salen de Qillqa con el marco documental (suite anidada), el servidor de edición simultánea, sus catálogos, el lector de proyectos de ley y la extensión de la mesa de partes; Qillqa la monta como paquete y el verde toma de aquí el marco (`MDD_RUTA`) y colab. Demo simulada, sin publicar. Etiqueta `antes-qillqasqa-2026-10-22` (en qillqa) y `UNDO.sh` en `$RESPALDOS_DIR/renombres/2026-10-22-qillqasqa-nace` | el primer commit; `CHANGELOG.md` |

## En curso

Nada en curso.

## Por hacer

| desde | qué | dueño |
|---|---|---|
| 2026-10-22 | Traer aquí, el mismo día, cada arreglo del marco, del generador del informe de la semana o de los tres módulos que entre en producción (`../qillqa/scripts/portar_produccion.py`, con `Porta: produccion <hash>`) | asistente, hasta el corte |
| 2026-10-22 | La clave `slug` de la plantilla neutra de la semana (`expediente.yaml`) incumple A03 del validador: es contrato de datos con la API y el generador; decidir si se renombra o se declara ajena en `meta/` | Edison |

## Futuro

- El corte (10.6): producción pasa a usar este marco (`MDD_RUTA`) y este servidor de colab.
- Su demo pública (`demo/`), con el visto bueno de Edison y la excepción de N 10.1 anotada en `meta/`.
