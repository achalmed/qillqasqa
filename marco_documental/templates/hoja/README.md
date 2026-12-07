---
tipo: readme
estado: activo
---
# hoja/ — plantilla de la hoja del despacho: el papel (membrete, pie, marca de agua) con cualquier texto

`\documentclass{hoja}` (2026-11-19). La usa el módulo «Hojas» de Qillqa para las notas, los apuntes y las oralizaciones
que se escriben en modo Word: sin número, destinatario, asunto, firma ni sello; con folio.

## Datos (`metadata.tex`)

`anio`, `lugar` (el pie y el membrete leen el resto del perfil, `MDD_PERFIL`).

## Partes

`\titulohoja{…}` (opcional) · el texto.
