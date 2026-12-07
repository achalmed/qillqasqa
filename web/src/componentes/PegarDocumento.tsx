/**
 * PEGAR UN DOCUMENTO REDACTADO (2026-10-12): el bloque `documento-administrativo` que produce el skill
 * `documentos-administrativos` (oficio, memorando, solicitud, acta…) prellena el formulario del editor
 * y su cuerpo. Reusa `PegarResultado` contra `POST /api/pegar/interpretar` (sin cruces con la base);
 * el editor aplica lo aceptado en memoria y la persona guarda con el botón de siempre. Lo que viaja
 * como lista (destinatarios, referencias, adjuntos, copias) se vuelve «una por línea», que es como
 * el formulario lo guarda; el cuerpo en párrafos se vuelve HTML para TipTap.
 */
import { confirmar } from '@qillqa/tiqsi'
import Dialog from '@mui/material/Dialog'
import DialogTitle from '@mui/material/DialogTitle'
import DialogContent from '@mui/material/DialogContent'
import Typography from '@mui/material/Typography'
import type { PegadoAplicado, RespuestaPegado } from './qillqasqa/pegar'
import { PegarResultado } from './qillqasqa/piezas'
import { aplicarCuerpoPorParrafos, observacionesPorCampo, type ObservacionLote } from '../revisionIA'
import { pareceApa } from '@qillqa/tiqsi/apa'

// Las de la moción (2026-10-26): autores y adherentes, acuerdos y preguntas del pliego, una por línea.
const LISTAS = new Set(['destinatario_nombre', 'referencia', 'anexo', 'con_copia', 'autores', 'adherentes', 'acuerdo', 'pliego'])

/** El formato de pegado del tipo al redactar: la moción tiene el suyo (`mocion`, prompt 21); los demás, el
 *  administrativo. La revisión con IA sigue con el administrativo (prompt 20). */
export const formatoPegado = (tipo: string) => (tipo === 'mocion' ? 'mocion' : 'documento-administrativo')

/** Un valor del pegado como lo guarda el formulario (texto; listas una por línea). */
export const textoCampo = (v: unknown): string => (Array.isArray(v) ? v.map(String).join('\n') : v == null ? '' : String(v))

const escapar = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

const atributo = (s: string) => escapar(s).replace(/"/g, '&quot;')

/** Las celdas de una fila `| a | b |` («\|» es una barra literal). */
const celdas = (linea: string): string[] =>
  linea.trim().replace(/^\|/, '').replace(/(?<!\\)\|$/, '').split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, '|'))

/** Una celda → párrafos de TipTap: «<br>» dentro de la celda separa párrafos. */
const parrafosCelda = (c: string) =>
  c.split(/<br\s*\/?>/i).map((p) => `<p>${escapar(p.trim())}</p>`).join('')

const ROTULO_TABLA = /^(tabla|cuadro)(\s+n\.?\s*[°º]?\s*\d+)?\s*[:.]\s*/i

/** Un cuadro (2026-11-13): «Tabla: título» opcional, la tabla Markdown con su fila de cabecera y su línea `|---|`, y
 *  «Fuente: …» opcional (entera, como vino; si no tiene la forma APA 7, el pie del cuadro lo avisa en pantalla:
 *  TablaRotulada de Tiqsi, 2026-11-16). Sale como la tabla rotulada del editor (rótulo «CUADRO N° n» numerado, título y fuente) con
 *  columnas según su contenido, igual que un cuadro armado a mano. Devuelve null si el bloque no es una tabla. */
export function htmlDeTabla(lineas: string[]): string | null {
  const filas = [...lineas]
  let titulo = ''
  let fuente = ''
  if (filas.length && !filas[0].startsWith('|') && ROTULO_TABLA.test(filas[0])) titulo = filas.shift()!.replace(ROTULO_TABLA, '')
  if (filas.length && /^fuente\s*:/i.test(filas[filas.length - 1])) fuente = filas.pop()!.replace(/^fuente\s*:\s*/i, '')
  if (filas.length < 2 || !filas.every((l) => l.startsWith('|'))) return null
  if (!/^\|?(\s*:?-+:?\s*\|)+\s*(:?-+:?\s*)?\|?$/.test(filas[1])) return null
  const cabecera = celdas(filas[0])
  const cuerpo = filas.slice(2).map(celdas)
  const n = Math.max(cabecera.length, ...cuerpo.map((f) => f.length))
  const fila = (cs: string[], etiqueta: 'th' | 'td') =>
    `<tr>${Array.from({ length: n }, (_, i) => `<${etiqueta}>${parrafosCelda(cs[i] ?? '')}</${etiqueta}>`).join('')}</tr>`
  const attrs = [
    titulo && `data-titulo="${atributo(titulo)}"`,
    fuente && `data-fuente="${atributo(fuente)}"`,
    titulo && 'data-numerar=""',
    'data-anchos="contenido"',
  ].filter(Boolean).join(' ')
  return `<table ${attrs}><tbody>${fila(cabecera, 'th')}${cuerpo.map((f) => fila(f, 'td')).join('')}</tbody></table>`
}

/** Una imagen `![título](fuente)` sola en su párrafo (2026-11-13): la IA no puede entregar el archivo, así que queda un
 *  aviso resaltado en su sitio para insertar la fotografía con el botón del editor (que la sube, la numera y la rotula). */
export function htmlDeImagen(lineas: string[]): string | null {
  const m = lineas.length === 1 ? /^!\[([^\]]*)\]\(([^)]*)\)$/.exec(lineas[0]) : null
  if (!m) return null
  const titulo = m[1].trim() || 'sin título'
  const fuente = m[2].trim()
  // La fuente queda como vino; si no tiene la forma APA 7, el aviso lo dice para escribirla bien al insertar (2026-11-16).
  const revisar = fuente && !pareceApa(fuente) ? ' (escríbala en APA 7 al insertar la foto: Autor. (Año). Título. URL)' : ''
  return `<p><mark data-resaltado="">${escapar(`[Insertar aquí la fotografía: ${titulo}${fuente ? `. Fuente: ${fuente}${revisar}` : ''}]`)}</mark></p>`
}

/** El cuerpo en párrafos (líneas en blanco entre ellos; listas con «-» o «1.»; cuadros en tabla Markdown con «Tabla:»
 *  y «Fuente:»; fotografías `![título](fuente)`) → HTML de TipTap. */
export function htmlDeCuerpo(texto: string): string {
  const bloques = (texto ?? '').replace(/\r\n/g, '\n').split(/\n{2,}/).map((b) => b.trim()).filter(Boolean)
  const html: string[] = []
  for (const b of bloques) {
    const lineas = b.split('\n').map((l) => l.trim()).filter(Boolean)
    const especial = htmlDeTabla(lineas) ?? htmlDeImagen(lineas)
    if (especial) html.push(especial)
    else if (lineas.length > 1 && lineas.every((l) => /^[-•*]\s+/.test(l)))
      html.push(`<ul>${lineas.map((l) => `<li><p>${escapar(l.replace(/^[-•*]\s+/, ''))}</p></li>`).join('')}</ul>`)
    else if (lineas.length > 1 && lineas.every((l) => /^\d+[.)]\s+/.test(l)))
      html.push(`<ol>${lineas.map((l) => `<li><p>${escapar(l.replace(/^\d+[.)]\s+/, ''))}</p></li>`).join('')}</ol>`)
    else html.push(`<p>${lineas.map(escapar).join('<br>')}</p>`)
  }
  return html.join('')
}

/** Los anexos del cuerpo pegado (2026-11-13): una línea «Anexo: título» (o «ANEXO N° 1: título») en su propio párrafo
 *  abre un anexo, y lo que sigue hasta el próximo, sea cuadro, lista o texto, va a «Figuras y tablas» (ANEXO N tras la
 *  firma) en vez del cuerpo. Lo de antes del primero es el cuerpo. */
const ROTULO_ANEXO = /^anexo(\s+n\.?\s*[°º]?\s*\d+)?\s*[:.]\s*(.*)$/i
export function separarAnexos(texto: string): { cuerpo: string; anexos: { titulo: string; html: string }[] } {
  const bloques = (texto ?? '').replace(/\r\n/g, '\n').split(/\n{2,}/)
  const cuerpo: string[] = []
  const anexos: { titulo: string; partes: string[] }[] = []
  for (const b of bloques) {
    const [primera, ...resto] = b.trim().split('\n')
    const m = ROTULO_ANEXO.exec((primera ?? '').trim())
    if (m) {
      anexos.push({ titulo: m[2].trim(), partes: resto.length ? [resto.join('\n')] : [] })
      continue
    }
    if (anexos.length) anexos[anexos.length - 1].partes.push(b)
    else cuerpo.push(b)
  }
  return {
    cuerpo: cuerpo.join('\n\n'),
    anexos: anexos.map((a) => ({ titulo: a.titulo, html: htmlDeCuerpo(a.partes.join('\n\n')) })).filter((a) => a.html),
  }
}

/** Lo que trae una REVISIÓN con IA además de los campos: las observaciones por campo y lo del cuerpo que no se
 *  pudo aplicar solo (párrafos con formato) o nada, si la IA cambió el número de párrafos. */
export interface ExtraRevision {
  observaciones: ObservacionLote[]
  cuerpoNoAlineado: boolean
}

export default function PegarDocumento({ abierto, tipo, campos, cuerpoTexto, alCerrar, alAplicar, textoInicial, modo = 'redaccion', cuerpoJson, personal = false }: {
  abierto: boolean
  personal?: boolean
  /** Texto que llega ya pegado (del chat, `?pegar=<id>`): se lee solo al abrir. */
  textoInicial?: string
  /** Tipo documental del documento abierto (oficio, memorando…): se avisa si el bloque dice otro. */
  tipo: string
  campos: Record<string, string>
  cuerpoTexto: string
  alCerrar: () => void
  /** Campos (ya como texto) y, si cambió, el cuerpo: HTML al redactar, el documento TipTap al revisar. */
  alAplicar: (campos: Record<string, string>, cuerpo: string | object | null, aplicado: PegadoAplicado, extra?: ExtraRevision, anexos?: { titulo: string; html: string }[]) => void
  /** «revision» (2026-10-26): el bloque es el mismo documento corregido por la IA (prompt_20). El cuerpo se aplica
   *  párrafo por párrafo sobre `cuerpoJson` (revisionIA.ts) y las observaciones van a su campo. */
  modo?: 'redaccion' | 'revision'
  cuerpoJson?: unknown
}) {
  const revision = modo === 'revision'
  const formato = revision ? 'documento-administrativo' : formatoPegado(tipo)
  const claves = new Set([...Object.keys(campos), 'cuerpo', 'asunto', 'referencia', 'anexo', 'con_copia'])
  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="md" scroll="paper">
      <DialogTitle>{revision ? 'Pegar la revisión de la IA' : 'Pegar el documento redactado'}</DialogTitle>
      <DialogContent dividers>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
          {revision
            ? 'Pegue la respuesta de la IA. Verá cada cambio frente a lo que hay: acepte los que correspondan. El cuerpo se corrige párrafo por párrafo sin perder negritas ni notas al pie, y las observaciones quedan junto a su campo.'
            : `Pegue aquí la respuesta de la IA (el bloque que empieza por «tipo: ${formato}»). El número lo pone el sistema al generar.`}
        </Typography>
        <PegarResultado
          ruta="/api/pegar/interpretar"
          tipos={[formato]}
          cuerpoExtra={{ tipos: [formato] }}
          // El tipo va en «actual»: sin él, la fila Tipo salía «nuevo» con «—» aunque el documento ya fuera de ese tipo (2026-11-28).
          actual={{ ...campos, tipo, cuerpo: cuerpoTexto }}
          abiertoAlInicio
          textoInicial={textoInicial}
          etiquetaBoton={revision ? 'Pegar la respuesta de la IA' : 'Pegar el resultado del prompt'}
          alAplicar={async (c, aplicado, r: RespuestaPegado) => {
            const salida: Record<string, string> = { ...campos }
            let cuerpo: string | object | null = null
            let anexos: { titulo: string; html: string }[] = []
            let extra: ExtraRevision | undefined
            if (revision) {
              const observaciones = observacionesPorCampo(r.informativos?.observaciones ?? r.campos.observaciones, aplicado.aceptadas, claves)
              extra = { observaciones, cuerpoNoAlineado: false }
              if (aplicado.aceptadas.has('cuerpo') && cuerpoJson) {
                const res = aplicarCuerpoPorParrafos(cuerpoJson, String(c.cuerpo ?? ''))
                if (res.doc === null && personal) {
                  const reemplazar = await confirmar(
                    'La revisión cambió la cantidad de párrafos. Si reemplaza el cuerpo, se usará el texto de la respuesta y se perderá el formato del cuerpo actual.',
                    { titulo: 'Reemplazar el cuerpo del documento', aceptar: 'Reemplazar cuerpo' },
                  )
                  if (!reemplazar) {
                    alCerrar()
                    return
                  }
                  cuerpo = htmlDeCuerpo(String(c.cuerpo ?? ''))
                } else if (res.doc === null) extra.cuerpoNoAlineado = true
                else if (res.aplicados) cuerpo = res.doc as object
                for (const p of res.pendientes)
                  observaciones.push({ tipo: 'observacion', seccion: 'cuerpo', texto: `Revisión con IA: el párrafo tiene formato y no se cambió solo; corríjalo a mano: «${p.antes}» → «${p.despues}»` })
              }
            }
            for (const [k, v] of Object.entries(c)) {
              if (k === 'cuerpo') {
                if (!revision && aplicado.aceptadas.has('cuerpo')) {
                  const separado = separarAnexos(String(v ?? ''))
                  cuerpo = htmlDeCuerpo(separado.cuerpo)
                  anexos = separado.anexos
                }
              } else if (k === 'tipo') {
                /* el tipo documental no se cambia desde el pegado */
              } else if (LISTAS.has(k) || typeof v !== 'object') salida[k] = textoCampo(v)
            }
            if (personal && tipo === 'solicitud' && aplicado.aceptadas.has('asunto')
                && !aplicado.aceptadas.has('sumilla_solicito') && !salida.sumilla_solicito?.trim() && salida.asunto?.trim()) {
              salida.sumilla_solicito = /^solicito\s*:/i.test(salida.asunto) ? salida.asunto : 'SOLICITO: ' + salida.asunto
            }
            alAplicar(salida, cuerpo, aplicado, extra, anexos)
            const dicho = String(r.campos.tipo ?? '')
            if (dicho && dicho !== tipo) console.info(`El bloque dice ${dicho}; este documento es ${tipo}.`)
          }}
        />
      </DialogContent>
    </Dialog>
  )
}
