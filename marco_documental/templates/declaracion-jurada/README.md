---
tipo: readme
estado: activo
---
# declaracion-jurada/ — plantilla de la declaración jurada: título centrado, lo declarado y la firma, sin número impreso

`\documentclass{declaracion-jurada}`, serie `DJ` (`PDJ` en el espacio personal de Qillqa, 2026-11-18). Firma sin
«Atentamente,»; reusa `\lugaryfecha` de la solicitud.

## Datos (`metadata.tex`)

`numero`, `anio`, `lugar`, `fecha` (comentada = hoy).

## Partes

`\titulodeclaracion{Declaración jurada}` · identificación («Yo, …, identificado con DNI…») · «declaro bajo juramento» ·
lo declarado · la advertencia del artículo 438 del Código Penal · `\vfill` · `\lugaryfecha` · `\bloquefirma[2.0cm]`.
