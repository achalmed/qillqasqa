---
tipo: readme
estado: activo
---
# mocion/ — plantilla de la moción de orden del día: esquema `mocion` del ecosistema (Reglamento de la Cámara de Diputados, art. 99)

`\documentclass{mocion}`. El esquema (`escritura/esquemas/mocion.tex`) lo carga la clase y el compilador lo exige.

- **En Qillqa** (desde el 2026-10-26) la moción es el tipo `mocion` de Gestión documental. Qillqa genera este mismo `.tex` desde su formulario (`_maestro_mocion` de `../../../qillqasqa/latex/generador.py`) y numera con la serie de control `MOC`.
- **El número oficial** (`NNNNN-2026-2031-CD`) y el Registro Único los da la Cámara al recibirla en el STD. El `MOC` no se imprime.
- **Método**: `prompts/06 legislativo/prompt_21_mocion_de_orden_del_dia.md`.

## Datos (`metadata.tex`)

`numero`, `anio`, `fecha` y `lugar` (el de «Lima, fecha.»). `autor` sale del perfil.

## Componentes (en orden)

1. `\titulomocion{Moción de orden del día}` (en la de saludo, «Moción de saludo»).
2. `sumilla`: `\sumillamocion{…}`, el bloque «SUMILLA:» en los tres quintos derechos.
3. `considerandos`:
   - el proemio («Los diputados de la República que suscriben, … de conformidad con … presentan…»);
   - `\rotulomocion{CONSIDERANDO:}` y un «Que, …;» por norma o hecho, con su fuente;
   - subtítulos con `\rotulomocion{I. …}`.
4. Si es interpelación, el pliego: `\rotulolegislativo{Pliego interpelatorio}`, con `\ejepliego{I. …}` y `\preguntapliego{…}`, numeradas de corrido.
5. `acuerdo`:
   - `\rotulomocion{POR TANTO:}`;
   - `\formulamocion{La Cámara de Diputados del Congreso de la República}`, que imprime la fórmula y «ACUERDA:»;
   - `\acuerdomocion{PRIMERO}{…}` (sin ordinal cuando hay un solo acuerdo).
6. `\lugaryfechamocion`.
7. `firmas`: `cuadrofirmas` con un `\firmadigital` por autor y adherente. Es solo el espacio: cada uno firma el mismo PDF con ReFirma.

**La moción de saludo** (2026-10-27) sigue el modelo del despacho, no el de la Cámara: sin bloque de sumilla (el
componente se abre igual; la sumilla es el «Título» del STD), la presentación «El Diputado de la República NOMBRE,
integrante del Grupo Parlamentario … (el `grupo` del campo o, si falta, `\meta{grupo}` del perfil), con arreglo a lo
dispuesto en los artículos 99 y 100…, formula la siguiente moción de saludo:», los considerandos sin sangría
(`\considerandossaludo`), «El Congreso de la República:» y «RESUELVE:» (`\formulasaludo`), «Artículo Primero.-…»
(`\articulosaludo`), sin lugar ni fecha y una firma centrada con nombre y cargo (`\firmacentradamocion`).

Las macros viven en `../../structures/legislativo/structure.tex`. La esquina superior derecha de la primera hoja queda libre para el sello «RECIBIDO» del Área de Trámite Documentario.

## Las doce clases del STD y su fundamento

Las verifiqué el 2026-10-26 sobre el Reglamento de la Cámara de Diputados (RCD; RL 005-2025-2026-CR, *El Peruano* del 13-11-2025; Calibre 10090 y 10348) y el Reglamento del Senado (Calibre 10103). El número legal es de 130 diputados (RCD, art. 1). El registro de las doce clases es `../../../qillqasqa/servicios/mociones.py`.

| clase (opción del STD) | fundamento | firmas para presentarla |
|---|---|---|
| Conformación de comisiones de investigación | Const. 97; RCD 99.a, 161 | la pide un grupo parlamentario; admisión con el 35 % y aprobación con el 45 % |
| Comisiones ordinarias con facultades de investigación | Const. 97; RCD 99.a, 166 | sin porcentaje; asunto específico y plazo determinado |
| Conformación de comisiones especiales | RCD 99.b, 50 | dos o más voceros |
| Pedidos de interpelación | Const. 102-B y 131; RCD 99.c, 154 | 15 % (20), con pliego interpelatorio |
| Invitación a ministros para informar | RCD 99.c, 155 | sin porcentaje |
| Invitación a gobernadores regionales | Const. 191; RCD 99.c, 160 | sin porcentaje |
| Censura al Consejo de Ministros o a ministros | Const. 102-B y 132; RCD 99.d, 157 | 25 % (33); se vota entre el 4.º y el 10.º día |
| Censura a la Mesa Directiva | RCD 99.e, 100 | 15 % (20) |
| Pronunciamiento sobre interés nacional | RCD 99.f, 100 | sin porcentaje |
| Pedido de vacancia presidencial | Const. 113; RCD 99.g, 193 y 196 | 30 % (39) por incapacidad moral; 20 % (26) por salir del territorio. La Cámara propone y el Senado declara (Reglamento del Senado, 194) |
| Declaración de necesidad pública o interés nacional | RCD 99.h, 100 | por el grupo parlamentario; si necesita ley, va por proyecto de ley |
| Mociones de saludo | RCD 99 y 100 | un diputado; va directo a la Junta de Portavoces |

## Forma: mociones reales de la Cámara en el 2026

Las fórmulas se tomaron de estas mociones, consultadas el 2026-10-26 en <https://wb2server.congreso.gob.pe/smociones-portal/#/expediente/D/2026/>, seguido del número:

| moción | clase |
|---|---|
| 186 | invitación |
| 424 | interpelación con pliego |
| 445 | censura |
| 754 | comisión especial |
| 767 | necesidad pública |
| 780 | saludo |

La fórmula resolutiva aparece en tres variantes; el campo «Fórmula del acuerdo» las ofrece:

- «La Cámara de Diputados del Congreso de la República»;
- «El Pleno de la Cámara de Diputados»;
- «La Cámara de Diputados».

No hay una directiva pública de formato para mociones. El «Instructivo para la presentación de moción» del STD está en la intranet de la Cámara y no se pudo leer desde fuera.
