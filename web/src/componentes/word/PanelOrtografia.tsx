/**
 * PanelOrtografia — LAS PALABRAS A CORREGIR, EN UNA LISTA (2026-11-28, pedido de Edison: «con la corrección y otro
 * tratamiento me puede ayudar Qinti, por favor, mostrándome las palabras a corregir o para agregar al diccionario»).
 *
 * El subrayado rojo sirve mientras se escribe, pero no deja ver el documento entero ni se toca con el dedo. Aquí está
 * lo mismo en una lista: cada palabra una vez, con cuántas veces aparece, lo que Hunspell propone y los dos caminos
 * que importan, «cambiarla» o «agregarla al diccionario de la entidad» (que la agrega para todo el equipo, no para
 * esta pestaña). Debajo, lo que señala la guía de redacción y lo que el documento escribe de dos maneras (§8).
 *
 * Lo abre Qinti (el editor le anuncia cuántas hay) o Herramientas › Revisar. Corregir todas las apariciones de una
 * palabra es UN solo cambio: un solo «deshacer».
 */
import { useMemo, useState } from 'react'
import type { Editor } from '@tiptap/core'
import Drawer from '@mui/material/Drawer'
import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import Divider from '@mui/material/Divider'
import CloseIcon from '@mui/icons-material/Close'
import LibraryAddOutlinedIcon from '@mui/icons-material/LibraryAddOutlined'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { faltasDe, type Falta } from '@qillqa/tiqsi/editor/Ortografia.ts'
import { revisarDocumento } from '@qillqa/tiqsi/editor/revision.ts'
import { ensenar } from '@qillqa/tiqsi/editor/diccionario.ts'

/** Las apariciones de una misma cosa, juntas: la lista muestra cada palabra una vez. */
interface Grupo {
  clave: string
  texto: string
  que: string
  sugerencias: string[]
  porQue?: string
  regla?: string
  tipo: Falta['tipo']
  veces: Falta[]
}

function agrupar(faltas: Falta[], tipo: Falta['tipo']): Grupo[] {
  const mapa = new Map<string, Grupo>()
  for (const f of faltas.filter((x) => x.tipo === tipo)) {
    const clave = tipo === 'ortografia' ? f.texto.toLowerCase() : f.que
    const ya = mapa.get(clave)
    if (ya) ya.veces.push(f)
    else mapa.set(clave, { clave, texto: f.texto, que: f.que, sugerencias: f.sugerencias, porQue: f.porQue, regla: f.regla, tipo, veces: [f] })
  }
  return [...mapa.values()].sort((a, b) => b.veces.length - a.veces.length || a.texto.localeCompare(b.texto, 'es'))
}

/** Reemplaza de atrás hacia adelante para que las posiciones de las demás no se corran. */
function cambiarTodas(editor: Editor, veces: Falta[], por: string): void {
  editor.chain().focus().command(({ tr }) => {
    for (const f of [...veces].sort((a, b) => b.desde - a.desde)) tr.insertText(por, f.desde, f.hasta)
    return true
  }).revisarOrtografia().run()
}

function irA(editor: Editor, falta: Falta): void {
  editor.chain().focus().setTextSelection({ from: falta.desde, to: falta.hasta }).scrollIntoView().run()
}

function Fila({ grupo, editor, alHacer }: { grupo: Grupo; editor: Editor; alHacer: () => void }) {
  const [ocupada, setOcupada] = useState(false)
  const principal = grupo.porQue ?? grupo.sugerencias[0]
  const otras = grupo.porQue ? [] : grupo.sugerencias.slice(1, 4)
  // Una SIGLA no se corrige: se agrega. Hunspell propone «VAS» para «CAS» y «CE» para «CR», y ofrecer eso como la
  // acción destacada era absurdo (2026-11-28, visto en la lista de un oficio real). La acción rellena es una sola
  // (Edison, «diseño medido»): en una sigla, agregarla al diccionario; en lo demás, la corrección.
  const esSigla = grupo.tipo === 'ortografia' && grupo.texto.length > 1 && grupo.texto === grupo.texto.toUpperCase()
  const alDiccionario = () => {
    setOcupada(true)
    void ensenar(grupo.texto, esSigla ? 'siglas' : 'general')
      .then(() => { editor.commands.revisarOrtografia(); alHacer() })
      .finally(() => setOcupada(false))
  }
  return (
    <Box sx={{ py: 1.25, px: 2, minHeight: 44, '&:hover': { bgcolor: 'action.hover' } }}>
      <Stack direction="row" spacing={1} alignItems="baseline" sx={{ cursor: 'pointer' }} onClick={() => irA(editor, grupo.veces[0])}>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>
          {grupo.tipo === 'ortografia' ? grupo.texto : grupo.que}
        </Typography>
        {grupo.veces.length > 1 && (
          <Typography variant="caption" color="text.secondary">{grupo.veces.length} veces</Typography>
        )}
      </Stack>
      {grupo.tipo === 'redaccion' && grupo.regla && (
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>{grupo.regla}</Typography>
      )}
      {grupo.tipo === 'ortografia' && !grupo.sugerencias.length && (
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
          No está en el diccionario y no hay nada parecido.
        </Typography>
      )}
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 0.75, flexWrap: 'wrap', gap: 0.75 }}>
        {esSigla && (
          <Button size="small" variant="contained" disableElevation disabled={ocupada} sx={{ minHeight: 32 }}
                  startIcon={<LibraryAddOutlinedIcon fontSize="small" />} onClick={alDiccionario}>
            Al diccionario
          </Button>
        )}
        {principal && (
          <Button size="small" variant={esSigla ? 'text' : 'contained'} color={esSigla ? 'inherit' : 'primary'}
                  disableElevation sx={{ minHeight: 32 }}
                  onClick={() => { cambiarTodas(editor, grupo.veces, principal); alHacer() }}>
            {esSigla
              ? principal
              : grupo.veces.length > 1
                ? `Cambiar las ${grupo.veces.length} por «${principal.trim() || 'un espacio'}»`
                : `Cambiar por «${principal.trim() || 'un espacio'}»`}
          </Button>
        )}
        {otras.map((s) => (
          <Button key={s} size="small" color="inherit" sx={{ minHeight: 32 }}
                  onClick={() => { cambiarTodas(editor, grupo.veces, s); alHacer() }}>{s}</Button>
        ))}
        {grupo.tipo === 'ortografia' && !esSigla && (
          <Button size="small" color="inherit" startIcon={<LibraryAddOutlinedIcon fontSize="small" />}
                  disabled={ocupada} sx={{ minHeight: 32 }} onClick={alDiccionario}>
            Al diccionario
          </Button>
        )}
      </Stack>
    </Box>
  )
}

export default function PanelOrtografia({ editor, abierto, alCerrar }: { editor: Editor | null; abierto: boolean; alCerrar: () => void }) {
  const tema = useTheme()
  const celular = useMediaQuery(tema.breakpoints.down('sm'))
  const [vuelta, revisarDeNuevo] = useState(0)

  const { ortografia, redaccion, dispares } = useMemo(() => {
    if (!editor || editor.isDestroyed) return { ortografia: [], redaccion: [], dispares: [] }
    const faltas = faltasDe(editor.state)
    return {
      ortografia: agrupar(faltas, 'ortografia'),
      redaccion: agrupar(faltas, 'redaccion'),
      dispares: revisarDocumento(editor.state.doc.textContent),
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editor, abierto, vuelta])

  const nada = !ortografia.length && !redaccion.length && !dispares.length
  return (
    <Drawer anchor={celular ? 'bottom' : 'right'} open={abierto} onClose={alCerrar}
            PaperProps={{ sx: { width: celular ? '100%' : 380, maxHeight: celular ? '72dvh' : '100%' } }}>
      <Stack direction="row" alignItems="center" sx={{ px: 2, py: 1.5 }}>
        <Typography variant="subtitle1" sx={{ flex: 1, fontWeight: 600 }}>Revisión</Typography>
        <IconButton onClick={alCerrar} size="small" aria-label="Cerrar"><CloseIcon fontSize="small" /></IconButton>
      </Stack>
      <Divider />
      <Box sx={{ overflowY: 'auto', pb: 2 }}>
        {nada && (
          <Typography variant="body2" color="text.secondary" sx={{ px: 2, py: 3 }}>
            No hay nada que señalar en este documento.
          </Typography>
        )}
        {ortografia.length > 0 && (
          <>
            <Typography variant="overline" color="text.secondary" sx={{ px: 2, pt: 1.5, display: 'block' }}>
              Palabras que no están en el diccionario
            </Typography>
            {ortografia.map((g) => <Fila key={g.clave} grupo={g} editor={editor!} alHacer={() => revisarDeNuevo((n) => n + 1)} />)}
          </>
        )}
        {redaccion.length > 0 && (
          <>
            <Divider sx={{ mt: 1 }} />
            <Typography variant="overline" color="text.secondary" sx={{ px: 2, pt: 1.5, display: 'block' }}>
              Lo que dice la guía de redacción
            </Typography>
            {redaccion.map((g) => <Fila key={g.clave} grupo={g} editor={editor!} alHacer={() => revisarDeNuevo((n) => n + 1)} />)}
          </>
        )}
        {dispares.length > 0 && (
          <>
            <Divider sx={{ mt: 1 }} />
            <Typography variant="overline" color="text.secondary" sx={{ px: 2, pt: 1.5, display: 'block' }}>
              Escrito de dos maneras
            </Typography>
            {dispares.map((d) => (
              <Box key={d.que} sx={{ px: 2, py: 1.25 }}>
                <Typography variant="body2" sx={{ fontWeight: 600 }}>{d.que}</Typography>
                <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
                  {d.formas.map((f) => `${f.forma} (${f.veces})`).join(' · ')} — {d.regla}
                </Typography>
              </Box>
            ))}
          </>
        )}
      </Box>
    </Drawer>
  )
}
