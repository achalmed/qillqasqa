/**
 * OBSERVACIONES JUNTO A CADA PARTE DEL DOCUMENTO (Edison 2026-09-05).
 *
 * «Las observaciones deberían colocarse al lado de cada formulario o sección
 * correspondiente. De esta manera, el secretario podrá identificar fácilmente
 * qué parte debe modificarse.» Antes todas iban en el panel de seguimiento,
 * en una lista, y quien corregía tenía que adivinar a qué campo se refería
 * «está mal el cargo».
 *
 * Cómo funciona:
 *   · Cada comentario lleva `seccion`: la clave del campo ('asunto',
 *     'con_copia'…) o de la sección ('cuerpo', 'anexos', 'archivos'). Vacío
 *     = el documento en general (lo de siempre, en el panel de seguimiento).
 *   · UN solo origen de datos: `useComentarios` carga la lista una vez y la
 *     comparte por contexto con el formulario, las secciones y el panel de
 *     seguimiento. Sin contexto (la bandeja, la vista heredada) el panel usa
 *     su propia copia del hook: nada cambia para ellos.
 *   · `MarcaObservacion` es el botoncito de comentario que se pone junto a
 *     un campo o al título de una sección (con el conteo de pendientes);
 *     abre un globo para escribir la observación anclada ahí.
 *   · Lo pendiente de una parte se lee en su propia marca, flotando al costado
 *     (antes iba pegado debajo del campo y estiraba el formulario).
 *   · `ConObservaciones` envuelve un campo con las dos cosas de arriba.
 *
 * La regla de quién puede observar y si eso mueve el estado sigue en el
 * servidor (`servicios/revision.py`): aquí solo se ELIGE el lugar.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import Badge from '@mui/material/Badge'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import ListSubheader from '@mui/material/ListSubheader'
import Menu from '@mui/material/Menu'
import MenuItem from '@mui/material/MenuItem'
import Popover from '@mui/material/Popover'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { alpha } from '@mui/material/styles'
import CommentOutlinedIcon from '@mui/icons-material/CommentOutlined'
import DoneAllIcon from '@mui/icons-material/DoneAll'
import LowPriorityIcon from '@mui/icons-material/LowPriority'
import { ETIQUETA_ESTADO } from '../estados'
import { api, esSinServidor } from '@qillqa/tiqsi'
import { SE_GUARDARA, cuerpoDe, encolarEscritura, useEnEspera } from './qillqasqa/apoyo'
import { Titulo } from '@qillqa/tiqsi/estilo'

export interface Comentario {
  id: number
  tipo: string
  tipo_nombre: string
  texto: string
  seccion: string
  seccion_nombre: string
  autor: string
  dirigido_a: string
  estado_destino: string
  resuelto: boolean
  resuelto_por: string
  resuelto_en: string | null
  respuesta: string
  creado_en: string | null
  usuario_id?: number
  conformidad?: string
}

// Copia del mapa del servidor (servicios/comentarios.py::ETIQUETA_SECCION)
// para rotular sin esperar la respuesta; el servidor manda `seccion_nombre`
// en cada comentario y es el que vale.
export const ETIQUETA_SECCION: Record<string, string> = {
  '': 'General',
  destinatario_nombre: 'Destinatario',
  destinatario_tratamiento: 'Tratamiento',
  destinatario_cargo: 'Cargo del destinatario',
  asunto: 'Asunto',
  referencia: 'Referencia',
  fecha: 'Fecha',
  con_copia: 'Copias (c.c.)',
  anexo: 'Línea Adj.',
  para: 'Para',
  de: 'De',
  sumilla_solicito: 'Sumilla',
  destinatario_institucion: 'Institución',
  destinatario_lugar: 'Dependencia',
  clase_sesion: 'Clase de sesión',
  organo: 'Órgano',
  presidente_nombre: 'Presidente',
  presidente_cargo: 'Cargo del presidente',
  secretario_nombre: 'Secretario',
  secretario_cargo: 'Cargo del secretario',
  cuerpo: 'Cuerpo del documento',
  anexos: 'Anexos',
  formato: 'Formato',
  archivos: 'Archivos',
}

interface RespuestaEstado {
  estado?: string
  estado_automatico?: boolean
  /** El id del comentario creado (2026-10-19): para anclarlo a un tramo del texto. */
  id?: number
}

export interface Comentarios {
  lista: Comentario[]
  pendientes: Comentario[]
  recargar: () => Promise<void>
  /** Devuelve el id del comentario creado, o null si quedó en espera o falló. */
  agregar: (texto: string, tipo: string, seccion: string) => Promise<number | null>
  levantar: (c: Comentario) => Promise<void>
  /** Quien observó revisa la subsanación: 'conforme' o 'pendiente' (reabre). */
  conformidad: (c: Comentario, valor: 'conforme' | 'pendiente') => Promise<void>
  /** Lleva la observación a otra parte del documento: el ajuste a mano de lo que la IA colocó mal. */
  mover: (c: Comentario, seccion: string) => Promise<void>
}

export const fechaCorta = (iso: string | null): string =>
  iso ? new Date(iso).toLocaleString('es-PE', { dateStyle: 'short', timeStyle: 'short' }) : ''

/**
 * Carga y opera los comentarios de UN documento. `activo=false` no consulta
 * nada (para que un componente pueda ceder el trabajo al contexto).
 * `alAvisar` recibe los mensajes de éxito/error; `alEstado` se llama cuando
 * un comentario movió el estado del documento (observar / levantar).
 */
export function useComentarios(
  documentoId: number | string,
  activo = true,
  alAvisar?: (tipo: 'success' | 'error' | 'info', texto: string) => void,
  alEstado?: () => void,
): Comentarios {
  const [lista, setLista] = useState<Comentario[]>([])

  const recargar = useCallback(async () => {
    if (!activo) return
    try {
      setLista(await api<Comentario[]>(`/api/documentos/${documentoId}/comentarios`))
    } catch {
      setLista([])
    }
  }, [documentoId, activo])

  useEffect(() => {
    void recargar()
  }, [recargar])

  const agregar = useCallback(
    async (texto: string, tipo: string, seccion: string) => {
      if (texto.trim().length < 5) {
        alAvisar?.('error', 'Escriba al menos una frase: quien corrige debe entender qué hacer.')
        return null
      }
      try {
        const r = await api<RespuestaEstado>(`/api/documentos/${documentoId}/comentarios`, {
          method: 'POST',
          body: JSON.stringify({ texto, tipo, seccion }),
        }).catch((e: unknown) => {
          if (!esSinServidor(e)) throw e
          // Sin servidor (2026-10-18): la observación espera en la cola y se ve «En espera»; el
          // servidor aplica al recibirla las mismas reglas (y el cambio de estado, si toca).
          encolarEscritura(`/api/documentos/${documentoId}/comentarios`, JSON.stringify({ texto, tipo, seccion }), `Comentario: ${texto.slice(0, 40)}`, 'observacion')
          return 'en_espera' as const
        })
        if (r === 'en_espera') {
          alAvisar?.('info', SE_GUARDARA)
          return null
        }
        await recargar()
        if (r?.estado_automatico) {
          alAvisar?.(
            'info',
            `Observación registrada. El documento pasó a «${ETIQUETA_ESTADO[r.estado ?? ''] ?? r.estado}».`,
          )
          alEstado?.()
        } else {
          alAvisar?.('success', 'Comentario registrado.')
        }
        return r?.id ?? null
      } catch (e) {
        alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo guardar el comentario.')
        return null
      }
    },
    [documentoId, recargar, alAvisar, alEstado],
  )

  const levantar = useCallback(
    async (c: Comentario) => {
      if (c.id < 0) return alAvisar?.('info', SE_GUARDARA)
      try {
        const r = await api<RespuestaEstado>(
          `/api/documentos/${documentoId}/comentarios/${c.id}/levantar`,
          { method: 'POST', body: JSON.stringify({ respuesta: '' }) },
        )
        await recargar()
        if (r?.estado_automatico) {
          alAvisar?.(
            'info',
            'Era la última observación pendiente: el documento volvió a '
              + `«${ETIQUETA_ESTADO[r.estado ?? ''] ?? r.estado}».`,
          )
          alEstado?.()
        }
      } catch (e) {
        alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo atender el comentario.')
      }
    },
    [documentoId, recargar, alAvisar, alEstado],
  )

  /** La revisión con IA acierta casi siempre con la parte, pero cuando no, hay que poder moverla: todo
   *  automatismo lleva su ajuste a mano. No toca el texto ni al autor; solo dónde se lee. */
  const mover = useCallback(
    async (c: Comentario, seccion: string) => {
      if (c.id < 0) return alAvisar?.('info', SE_GUARDARA)
      try {
        await api(`/api/documentos/${documentoId}/comentarios/${c.id}/seccion`, {
          method: 'PUT',
          body: JSON.stringify({ seccion }),
        })
        await recargar()
        alAvisar?.('success', `La observación quedó en «${ETIQUETA_SECCION[seccion] ?? seccion}».`)
      } catch (e) {
        alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo mover la observación.')
      }
    },
    [documentoId, recargar, alAvisar],
  )

  const conformidad = useCallback(
    async (c: Comentario, valor: 'conforme' | 'pendiente') => {
      if (c.id < 0) return alAvisar?.('info', SE_GUARDARA)
      try {
        const r = await api<RespuestaEstado>(
          `/api/documentos/${documentoId}/comentarios/${c.id}/conformidad`,
          { method: 'POST', body: JSON.stringify({ valor }) },
        )
        await recargar()
        alAvisar?.(
          valor === 'conforme' ? 'success' : 'info',
          valor === 'conforme'
            ? 'Conformidad registrada.'
            : `La observación vuelve a estar pendiente${r?.estado_automatico ? ` y el documento pasó a «${ETIQUETA_ESTADO[r.estado ?? ''] ?? r.estado}»` : ''}.`,
        )
        if (r?.estado_automatico) alEstado?.()
      } catch (e) {
        alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo registrar.')
      }
    },
    [documentoId, recargar, alAvisar, alEstado],
  )

  // Lo observado sin servidor, al final y rotulado «En espera» (id negativo: no se atiende aún).
  const enEspera = useEnEspera(`/api/documentos/${documentoId}/comentarios`, undefined, () => void recargar())
  const listaCompleta = useMemo(
    () => [
      ...lista,
      ...enEspera.map((c, i): Comentario => {
        const o = cuerpoDe(c)
        const seccion = String(o.seccion ?? '')
        return {
          id: -(i + 1), tipo: String(o.tipo ?? 'comentario'), tipo_nombre: o.tipo === 'observacion' ? 'Observación' : 'Comentario', texto: String(o.texto ?? ''),
          seccion, seccion_nombre: ETIQUETA_SECCION[seccion] ?? seccion, autor: 'usted · en espera, se enviará al volver la conexión',
          dirigido_a: '', estado_destino: '', resuelto: false, resuelto_por: '', resuelto_en: null, respuesta: '',
          creado_en: new Date(c.creado_en).toISOString(),
        }
      }),
    ],
    [lista, enEspera],
  )
  const pendientes = useMemo(() => listaCompleta.filter((c) => !c.resuelto), [listaCompleta])

  return useMemo(
    () => ({ lista: listaCompleta, pendientes, recargar, agregar, levantar, conformidad, mover }),
    [listaCompleta, pendientes, recargar, agregar, levantar, conformidad, mover],
  )
}

export const ComentariosContext = createContext<Comentarios | null>(null)

/** Botón de comentario anclado a una parte del documento. Sin contexto (una
 *  vista que no comparte comentarios) no pinta nada. */
export function MarcaObservacion({
  seccion,
  sx,
  cita,
  zona,
}: {
  seccion: string
  sx?: object
  /** Lo que está resaltado en esta parte, si lo hay: la observación lo cita y queda anclada a ese tramo
   *  (Edison, 2026-11-28: «en todos los formularios, cuando resalte me debe dar la opción de observar»). */
  cita?: () => string
  /** Zona cuyo paso del puntero también asoma lo pendiente: el campo entero, no solo esta marca (Edison,
   *  2026-11-28: «cuando pase por el formulario debe mostrar la observación sin hacer clic»). */
  zona?: React.RefObject<HTMLElement | null>
}) {
  const com = useContext(ComentariosContext)
  const [ancla, setAncla] = useState<HTMLElement | null>(null)
  const boton = useRef<HTMLButtonElement | null>(null)
  // Abierta con el puntero (se cierra al salir) o FIJADA con un clic (se queda, que dentro se escribe)
  // (Edison, 2026-11-28: «cuando pase el puntero por ahí que se abran las observaciones, sin hacer clic»).
  const [fijada, setFijada] = useState(false)
  const cierre = useRef(0)
  const [texto, setTexto] = useState('')
  const [tipo, setTipo] = useState('observacion')
  const [enviando, setEnviando] = useState(false)
  useEffect(() => () => window.clearTimeout(cierre.current), [])
  // El paso del puntero por el CAMPO asoma lo pendiente, anclado igualmente a la marca, que es donde la
  // tarjeta se lee sin tapar lo que se escribe. Solo si hay algo que mostrar; escribir no abre nada.
  const hayPendientes = (com?.pendientes.filter((c) => c.seccion === seccion).length ?? 0) > 0
  useEffect(() => {
    const el = zona?.current
    if (!el || !hayPendientes) return
    const entra = () => {
      window.clearTimeout(cierre.current)
      setAncla((previa) => previa ?? boton.current)
    }
    const sale = () => {
      window.clearTimeout(cierre.current)
      cierre.current = window.setTimeout(() => setFijada((f) => { if (!f) setAncla(null); return f }), 220)
    }
    el.addEventListener('mouseenter', entra)
    el.addEventListener('mouseleave', sale)
    return () => { el.removeEventListener('mouseenter', entra); el.removeEventListener('mouseleave', sale) }
  }, [zona, hayPendientes])
  if (!com) return null
  const propias = com.pendientes.filter((c) => c.seccion === seccion)
  const n = propias.length
  const etiqueta = ETIQUETA_SECCION[seccion] ?? seccion

  const quedarse = () => window.clearTimeout(cierre.current)
  // Un respiro antes de cerrar: el puntero cruza el hueco entre la marca y la tarjeta sin perderla.
  const irse = () => {
    if (fijada) return
    quedarse()
    cierre.current = window.setTimeout(() => setAncla(null), 220)
  }
  const cerrar = () => {
    quedarse()
    setAncla(null)
    setFijada(false)
  }

  const resaltado = (cita?.() ?? '').trim()

  const enviar = async () => {
    setEnviando(true)
    // Con algo resaltado, la observación lo cita: así se lee a qué tramo se refiere y, en el cuerpo, se
    // ancla a él. Es el mismo formato que `MargenRevision` reconoce.
    await com.agregar(resaltado ? `«${resaltado}»\n${texto}` : texto, tipo, seccion)
    setEnviando(false)
    setTexto('')
    cerrar()
  }

  return (
    <>
      {/* Con la tarjeta abierta NO hay globo: se tapaban el uno al otro, y lo que el globo contaba ya está
          escrito dentro (Edison, 2026-11-28: «que no se tapen»). Un título vacío apaga el globo. */}
      <Tooltip title={ancla !== null ? '' : resaltado ? `Observar lo resaltado en «${etiqueta}»`
        : n ? `${n} pendiente(s) en «${etiqueta}». Clic para observar esta parte.` : `Observar «${etiqueta}»`}>
        <IconButton
          ref={boton}
          size="small"
          // `data-qinti`: su aviso lo dice la compañera y no un recuadro negro, que se montaba sobre la
          // tarjeta. Donde ella no esté (el celular, oculta, en concentración), vuelve el recuadro.
          data-qinti=""
          onClick={(e) => { quedarse(); setAncla(e.currentTarget); setFijada(true) }}
          onMouseEnter={(e) => { quedarse(); if (n) setAncla(e.currentTarget) }}
          onMouseLeave={irse}
          onFocus={(e) => { if (n) setAncla(e.currentTarget) }}
          aria-label={`Observar ${etiqueta}`}
          sx={{ color: n ? 'warning.main' : 'text.disabled', ...sx }}
        >
          {/* La insignia tapaba doce de los dieciocho píxeles del icono (Edison, 2026-11-28: «uno está
              encima de otro»): más pequeña, algo más afuera y con un aro del color del fondo, para que el
              icono se siga leyendo y el número siga siendo suyo. */}
          <Badge
            badgeContent={n}
            color="warning"
            overlap="circular"
            sx={{
              '& .MuiBadge-badge': {
                height: 16, minWidth: 16, px: 0.5, fontSize: 11, fontWeight: 700,
                transform: 'translate(65%, -55%)',
                boxShadow: (t) => `0 0 0 2px ${t.palette.background.paper}`,
              },
            }}
          >
            <CommentOutlinedIcon sx={{ fontSize: 18 }} />
          </Badge>
        </IconButton>
      </Tooltip>
      <Popover
        open={ancla !== null}
        anchorEl={ancla}
        onClose={cerrar}
        // Abierta con el puntero no roba el foco ni tapa el clic de lo que hay debajo; fijada con un clic, sí
        // atiende el ratón, que es cuando se escribe dentro.
        disableAutoFocus={!fijada}
        disableEnforceFocus={!fijada}
        disableRestoreFocus={!fijada}
        hideBackdrop={!fijada}
        sx={fijada ? undefined : { pointerEvents: 'none' }}
        anchorOrigin={{ vertical: 'top', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'left' }}
        slotProps={{ paper: {
          onMouseEnter: quedarse,
          onMouseLeave: irse,
          sx: { p: 1.5, ml: 1, width: 360, maxWidth: '90vw', maxHeight: '70vh', pointerEvents: 'auto' },
        } }}
      >
        <Typography variant="caption" sx={{ fontWeight: 700, display: 'block', mb: 1 }}>
          Sobre «{etiqueta}»
        </Typography>
        {/* Lo resaltado, a la vista: quien escribe ve exactamente sobre qué va a observar. */}
        {resaltado && (
          <Typography sx={{
            display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: 2, overflow: 'hidden',
            mb: 1.5, pl: 1.5, borderLeft: '3px solid', borderColor: 'warning.main',
            fontSize: 13, lineHeight: 1.5, color: 'text.secondary',
          }}>«{resaltado}»</Typography>
        )}
        {/* LO PENDIENTE DE ESTA PARTE, aquí y flotando al costado, ya no pegado debajo del campo
            (Edison, 2026-11-28: «la observación debe estar a la derecha como la del cuerpo, flotando;
            todas las observaciones deben ser flotantes»). Así el formulario no se estira cada vez que
            llega una observación y se lee igual que al margen del cuerpo. */}
        {propias.length > 0 && (
          <Box sx={{ mb: 1.5 }}>
            {propias.map((c) => (
              <TarjetaComentario key={c.id} c={c} alLevantar={(x) => void com.levantar(x)} />
            ))}
          </Box>
        )}
        <Stack spacing={1}>
          <TextField
            select
            size="small"
            value={tipo}
            onChange={(e) => setTipo(e.target.value)}
            sx={{ width: 160 }}
          >
            <MenuItem value="observacion">Observación</MenuItem>
            <MenuItem value="indicacion">Indicación</MenuItem>
            <MenuItem value="nota">Nota</MenuItem>
          </TextField>
          <TextField
            autoFocus
            size="small"
            fullWidth
            multiline
            minRows={2}
            placeholder="¿Qué hay que corregir aquí?"
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) void enviar()
            }}
          />
          <Stack direction="row" spacing={1} justifyContent="flex-end">
            <Button size="small" onClick={cerrar}>
              Cancelar
            </Button>
            <Button
              size="small"
              variant="contained"
              onClick={() => void enviar()}
              disabled={enviando || texto.trim().length < 5}
            >
              Registrar
            </Button>
          </Stack>
        </Stack>
      </Popover>
    </>
  )
}

/** Una observación pendiente, compacta, con su botón de «atendido». */
/**
 * El rótulo de la etiqueta y el texto que queda debajo. «Revisión con IA: …» lleva su origen en las
 * primeras palabras: sube al rótulo, que es donde se dice de qué va, y deja de robarle la entrada a lo
 * que la observación realmente dice.
 */
export function titularComentario(texto: string, tipoNombre: string): { titulo: string; cuerpo: string; ia: boolean } {
  const marca = texto.match(/^Revisión con IA\s*:\s*/)
  if (!marca) return { titulo: tipoNombre || 'Observación', cuerpo: texto, ia: false }
  const resto = texto.slice(marca[0].length).trim()
  return { titulo: 'Revisión con IA', cuerpo: resto.charAt(0).toLocaleUpperCase('es') + resto.slice(1), ia: true }
}

/**
 * UNA OBSERVACIÓN, con la forma de las etiquetas del documento (Edison, 2026-11-28: «quiero que esta
 * tarjeta de observación sea tipo etiqueta visualmente», «todas las observaciones, sean de la IA o
 * manuales, deben tener el mismo formato»): tinte tenue del tono sobre papel opaco, punto de color,
 * rótulo breve, el texto y, al pie, quién y cuándo.
 *
 * Antes era un `Alert`: su marco y su icono de admiración competían con el texto, el tipo y el autor se
 * leían como un pie de página y el rótulo «Revisión con IA:» se comía la primera línea de lo observado.
 * La pinta esta función y nadie más, para que la observación se vea igual junto al campo, en el panel de
 * seguimiento, en el modo Word y al margen del editor.
 */
export function TarjetaComentario({
  c,
  alLevantar,
  conSeccion = false,
}: {
  c: Comentario
  alLevantar?: (c: Comentario) => void
  conSeccion?: boolean
}) {
  const com = useContext(ComentariosContext)
  const [menu, setMenu] = useState<HTMLElement | null>(null)
  const { titulo, cuerpo, ia } = titularComentario(c.texto, c.tipo_nombre)
  // La de la IA se distingue por el tono, no por la forma: azul la automática, arena la de una persona.
  const clave = ia || c.tipo !== 'observacion' ? 'info' : 'warning'
  return (
    <Box
      sx={{
        p: 1.5,
        mb: 0.75,
        borderRadius: 2.5,
        bgcolor: 'background.paper',
        backgroundImage: (t) => {
          const tinte = alpha(t.palette[clave].main, 0.1)
          return `linear-gradient(${tinte}, ${tinte})`
        },
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, mb: 0.75 }}>
        <Box sx={{ width: 6, height: 6, borderRadius: '50%', bgcolor: `${clave}.main`, flexShrink: 0 }} />
        <Typography sx={{ flex: 1, minWidth: 0, fontSize: 11, fontWeight: 600, letterSpacing: 0.1, color: `${clave}.main` }}>
          {titulo}
          {conSeccion && c.seccion_nombre ? ` · ${c.seccion_nombre}` : ''}
        </Typography>
        {/* EL AJUSTE A MANO de lo que la IA colocó mal (Edison, 2026-11-28: «deben estar en su formulario
            correspondiente»). El prompt ya exige acertar la parte, pero lo automático lleva siempre su
            corrección, y las observaciones ya guardadas no se recolocan solas. */}
        {com?.mover && !c.resuelto && (
          <Tooltip title="Llevar esta observación a la parte del documento que le corresponde">
            <IconButton size="small" sx={{ m: -0.5 }} aria-label="Mover a otra parte del documento"
              onClick={(e) => setMenu(e.currentTarget)}>
              <LowPriorityIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
        {alLevantar && (
          <Tooltip title="Marcar como subsanada: avisa a quien observó para que revise la nueva versión">
            <IconButton size="small" sx={{ m: -0.5 }} aria-label="Marcar como subsanada" onClick={() => alLevantar(c)}>
              <DoneAllIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
        <Menu anchorEl={menu} open={menu !== null} onClose={() => setMenu(null)}>
          <ListSubheader sx={{ lineHeight: '28px', fontSize: 11, textTransform: 'uppercase', letterSpacing: 0.5 }}>
            Mover a
          </ListSubheader>
          {Object.entries(ETIQUETA_SECCION).map(([valor, nombre]) => (
            <MenuItem key={valor || 'general'} dense selected={valor === (c.seccion || '')}
              onClick={() => { setMenu(null); if (valor !== (c.seccion || '')) void com?.mover(c, valor) }}>
              {nombre}
            </MenuItem>
          ))}
        </Menu>
      </Box>
      <Typography sx={{ fontSize: 14, lineHeight: 1.55 }}>{cuerpo}</Typography>
      <Typography sx={{ mt: 0.75, fontSize: 11, color: 'text.secondary' }}>
        {c.autor}
        {c.dirigido_a ? ` para ${c.dirigido_a}` : ''} · {fechaCorta(c.creado_en)}
      </Typography>
    </Box>
  )
}

/**
 * CANAL DERECHO de marcas (Edison 2026-09-07: «alinear verticalmente todos
 * los iconos de comentarios»). Cada campo y cada título de sección reserva a
 * la derecha una columna del MISMO ancho, con los iconos pegados al borde
 * derecho; así la marca de observación queda siempre en la misma vertical
 * (antes la de la fecha se quedaba junto a su campo corto y la del cuerpo
 * junto al texto del título). Si una parte tiene además ajustes de formato,
 * su icono va a la IZQUIERDA de la marca de observación, en el mismo canal.
 */
export const ANCHO_CANAL = 64

/** El canal: iconos a la derecha, ancho fijo. */
export function Canal({ children, sx }: { children: React.ReactNode; sx?: object }) {
  return (
    <Box
      sx={{
        flex: `0 0 ${ANCHO_CANAL}px`,
        display: 'flex',
        justifyContent: 'flex-end',
        alignItems: 'center',
        gap: 0,
        ...sx,
      }}
    >
      {children}
    </Box>
  )
}

/**
 * Lo que está RESALTADO dentro de un trozo de página. En un `<input>` o un `<textarea>` la selección no
 * sale en `window.getSelection()`, hay que leerla del propio campo; fuera de ellos, sí. Pura salvo por
 * mirar el DOM. Es lo que permite observar sobre lo resaltado desde cualquier campo del formulario.
 */
function resaltadoEn(raiz: HTMLElement): string {
  const activo = document.activeElement as HTMLInputElement | HTMLTextAreaElement | null
  if (activo && raiz.contains(activo) && typeof activo.selectionStart === 'number' && activo.selectionEnd !== null
    && activo.selectionEnd > (activo.selectionStart ?? 0)) {
    return activo.value.slice(activo.selectionStart ?? 0, activo.selectionEnd).trim()
  }
  const sel = window.getSelection()
  if (!sel || sel.isCollapsed || !sel.anchorNode || !sel.focusNode) return ''
  return raiz.contains(sel.anchorNode) && raiz.contains(sel.focusNode) ? sel.toString().trim() : ''
}

/**
 * Envuelve un campo del formulario: el botón de observar (y, si lo hay, el de formato) en el canal
 * derecho. Lo pendiente se lee en la marca, flotando al costado. Sin contexto devuelve el campo tal cual.
 *
 * Si hay texto resaltado dentro del campo, la marca observa SOBRE ESE TRAMO y lo cita (Edison,
 * 2026-11-28: «en todos los formularios, cuando resalte me debe dar la opción de observar»).
 */
export function ConObservaciones({
  seccion,
  children,
  extra,
}: {
  seccion: string
  children: React.ReactNode
  /** Otra marca de la misma parte (p. ej. el icono de formato). */
  extra?: React.ReactNode
}) {
  const com = useContext(ComentariosContext)
  const campo = useRef<HTMLDivElement>(null)
  // Lo resaltado se GUARDA al resaltarlo, no se relee al pintar: al abrir la tarjeta el foco deja el campo
  // y la selección se pierde, así que leerla entonces daría vacío. Se mira al soltar el ratón o el teclado,
  // no en cada render, que un campo se escribe sin parar. Dura hasta que se resalte otra cosa ahí.
  const [resaltado, setResaltado] = useState('')
  const mirar = () => {
    const ahora = campo.current ? resaltadoEn(campo.current) : ''
    setResaltado((antes) => (antes === ahora ? antes : ahora))
  }
  if (!com) return <>{children}</>
  return (
    <Box>
      <Box sx={{ display: 'flex', alignItems: 'flex-start' }}>
        <Box ref={campo} onMouseUp={mirar} onKeyUp={mirar} onSelect={mirar} sx={{ flex: 1, minWidth: 0 }}>
          {children}
        </Box>
        <Canal sx={{ mt: 1.25 }}>
          {extra}
          <MarcaObservacion seccion={seccion} zona={campo} cita={resaltado ? () => resaltado : undefined} />
        </Canal>
      </Box>
    </Box>
  )
}

/** Título de sección con su marca de observación (y la de formato, si la
 *  hay) en el canal derecho (mismo `Titulo` del sistema, ver Estilo.tsx). */
export function TituloSeccion({
  seccion,
  children,
  variant = 'h6',
  sx,
  extra,
}: {
  seccion: string
  children: React.ReactNode
  variant?: 'h6' | 'subtitle2'
  sx?: object
  extra?: React.ReactNode
}) {
  return (
    <Box>
      <Titulo
        nivel={variant === 'h6' ? 'seccion' : 'sub'}
        sx={sx}
        accion={
          <Canal>
            {extra}
            <MarcaObservacion seccion={seccion} />
          </Canal>
        }
      >
        {children}
      </Titulo>
    </Box>
  )
}
