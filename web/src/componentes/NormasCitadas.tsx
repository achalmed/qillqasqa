/**
 * LAS NORMAS QUE CITA EL DOCUMENTO (2026-11-14, Edison: al redactar sobre una norma, «la Ley de Presupuesto, la Ley
 * Universitaria u otra», que el sistema la reconozca y ofrezca ir a Yachay a ver sus estudios,
 * análisis, cuadernos y vigencia).
 *
 * Mientras se escribe (lo de la pantalla, aún sin guardar), el servidor junta los campos y el cuerpo y se los pasa a
 * Yachay por su contrato (`POST /api/referencias/normas` → «normas.v1».citadas): ella las halla con su
 * propia detección y dice de cada una si la tiene, su vigencia, una alerta si está derogada, suspendida o modificada, y
 * cuántos estudios, cuadernos y análisis hay. Una fila por norma (no pastillas); al tocarla, su ficha en una ventana
 * sobre el documento (la pieza `normas.Vistazo`); si nadie la estudió, «Armar un estudio» con la norma ya cargada.
 * Sin Yachay o sin normas en el texto, no se pinta nada.
 */
import { useEffect, useRef, useState } from 'react'
import type { Editor } from '@tiptap/react'
import { useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import ButtonBase from '@mui/material/ButtonBase'
import Typography from '@mui/material/Typography'
import ChevronRightIcon from '@mui/icons-material/ChevronRight'
import GavelOutlinedIcon from '@mui/icons-material/GavelOutlined'
import { api, BotonAyuda } from '@qillqa/tiqsi'
import { Bloque, Titulo } from '@qillqa/tiqsi/estilo'
import { VistazoNorma, hayVistazoNorma } from './qillqasqa/piezas'
import { lineaDe, tituloDe, type NormaCitada, type Respuesta } from '../normasCitadas'

const ESPERA_MS = 1200

/** Las normas que cita lo escrito, releídas un momento después de la última tecla (o al cambiar un campo). No pregunta
 *  dos veces por lo mismo: si lo que se mandaría es igual a lo último mandado, no hay petición. */
export function useNormasCitadas(editor: Editor | null, campos: Record<string, unknown>) {
  const [r, setR] = useState<Respuesta | null>(null)
  const [version, setVersion] = useState(0)
  const ultimo = useRef('')
  useEffect(() => {
    if (!editor) return
    const alCambiar = () => setVersion((v) => v + 1)
    editor.on('update', alCambiar)
    alCambiar()                                  // la carga del cuerpo no emite «update»
    return () => { editor.off('update', alCambiar) }
  }, [editor])
  useEffect(() => {
    if (!editor) return
    let vivo = true
    const t = window.setTimeout(() => {
      const cuerpo = JSON.stringify({ campos, cuerpo: editor.getJSON() })
      if (cuerpo === ultimo.current) return
      ultimo.current = cuerpo
      api<Respuesta>('/api/referencias/normas', { method: 'POST', body: cuerpo })
        .then((x) => { if (vivo) setR(x) })
        .catch(() => { if (vivo) setR({ disponible: false, normas: [] }) })
    }, ultimo.current ? ESPERA_MS : 300)
    return () => { vivo = false; window.clearTimeout(t) }
  }, [editor, campos, version])
  return r
}

function Fila({ n, alAbrir, alEstudiar }: { n: NormaCitada; alAbrir: () => void; alEstudiar: () => void }) {
  const fuerte = n.alerta && n.alerta.estado !== 'modificada'
  const titulo = tituloDe(n)
  const armar = n.en_acervo && n.estudios === 0
  return (
    // En el celular, «Armar un estudio» va debajo: a la derecha cortaba la línea de estado, donde va la alerta.
    <Box sx={{ display: 'flex', flexDirection: { xs: 'column', sm: 'row' }, alignItems: { xs: 'stretch', sm: 'center' }, borderTop: '1px solid',
      borderColor: 'divider', '&:first-of-type': { borderTop: 0 } }}>
      <ButtonBase onClick={alAbrir} disabled={!n.en_acervo && !n.ruta_buscar}
        aria-label={n.en_acervo ? `${n.legible}: ver en Yachay` : `${n.legible}: buscarla en Yachay`}
        sx={{ flex: 1, minWidth: 0, display: 'flex', alignItems: 'center', gap: 1, textAlign: 'left', px: 1.5, py: 1, minHeight: 44,
          '&:hover': { bgcolor: 'action.hover' } }}>
        <Box sx={{ flex: 1, minWidth: 0 }}>
          <Typography variant="body2" sx={{ display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
            <Box component="span" sx={{ fontWeight: 600 }}>{n.legible}</Box>
            {titulo && <Box component="span" sx={{ color: 'text.secondary' }}>{` · ${titulo}`}</Box>}
          </Typography>
          <Typography variant="caption" sx={{ display: 'block', color: fuerte ? 'warning.dark' : 'text.secondary', fontWeight: fuerte ? 600 : 400 }}>
            {lineaDe(n)}
          </Typography>
        </Box>
        {(n.en_acervo || n.ruta_buscar) && !armar && <ChevronRightIcon fontSize="small" sx={{ color: 'text.secondary', flexShrink: 0 }} />}
      </ButtonBase>
      {armar && (
        <Button size="small" onClick={alEstudiar}
          sx={{ flexShrink: 0, whiteSpace: 'nowrap', alignSelf: { xs: 'flex-start', sm: 'center' }, ml: { xs: 0.75, sm: 0 }, mr: 0.5, mt: { xs: -0.75, sm: 0 }, mb: { xs: 0.5, sm: 0 } }}>
          Armar un estudio
        </Button>
      )}
    </Box>
  )
}

export default function NormasCitadas({ editor, campos, antesDeSalir }: {
  /** El editor del cuerpo y los campos tal como están en pantalla (aún sin guardar). */
  editor: Editor | null
  campos: Record<string, unknown>
  /** Guardar lo escrito antes de ir a Yachay; false si no se pudo (y entonces no se va). */
  antesDeSalir?: () => Promise<boolean>
}) {
  const navegar = useNavigate()
  const [abierta, setAbierta] = useState<NormaCitada | null>(null)
  const respuesta = useNormasCitadas(editor, campos)
  if (!respuesta?.disponible || !respuesta.normas.length) return null

  const ir = async (ruta: string) => {
    if (antesDeSalir && !(await antesDeSalir())) return
    navegar(ruta)
  }
  const abrir = (n: NormaCitada) => {
    if (!n.en_acervo) { if (n.ruta_buscar) void ir(n.ruta_buscar); return }
    if (hayVistazoNorma()) setAbierta(n); else void ir(n.ruta)
  }

  return (
    <Bloque>
      {/* La orientación no ocupa la pantalla: va en el «?» y, al pasar por encima, la dice Qinti
          (Edison, 2026-11-28: «esta tampoco, ya lo dije varias veces»). */}
      <Titulo icono={<GavelOutlinedIcon />} accion={
        <BotonAyuda titulo="Normas citadas" etiqueta="Lo que Yachay sabe de cada norma citada. Toque una para ver su vigencia y sus estudios.">
          <p>Las normas que cita el documento, con lo que Yachay sabe de cada una.</p>
          <p>Toque una para ver su <b>vigencia</b> y los <b>estudios</b> que la tratan.</p>
        </BotonAyuda>
      }>Normas citadas</Titulo>
      <Box sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2, overflow: 'hidden', bgcolor: 'background.paper' }}>
        {respuesta.normas.map((n) => (
          <Fila key={n.clave || n.cita} n={n} alAbrir={() => abrir(n)} alEstudiar={() => void ir(n.ruta_estudio)} />
        ))}
      </Box>
      {abierta && (
        <VistazoNorma clave={abierta.clave} abierto alCerrar={() => setAbierta(null)} alerta={abierta.alerta}
          antesDeSalir={async () => { if (antesDeSalir && !(await antesDeSalir())) throw new Error('No se pudo guardar.') }} />
      )}
    </Bloque>
  )
}
