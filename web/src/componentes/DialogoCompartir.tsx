/**
 * COMPARTIR EN CUALQUIER MOMENTO (2026-11-17, Edison: «la opción de compartir como la de Mesa de Partes, por Telegram,
 * WhatsApp, correo… aparte del paso Enviar del flujo; elegir el documento, compartir o armar el expediente con lo
 * elegido; y en la bandeja, al seleccionar, compartir»). No cambia ningún estado: el envío formal sigue en «Enviar».
 *
 * Se elige, documento por documento, qué va (el firmado o, si aún no hay, el generado; sus adjuntos, cargos, respuesta
 * y el expediente si está hecho) y el mensaje. «Compartir…» usa la hoja del sistema con los archivos (el celular y
 * los equipos que la tienen); WhatsApp, Telegram y Correo bajan los archivos y abren la aplicación con el mensaje,
 * para adjuntarlos ahí. Con un solo documento ya avisado, «Volver a enviar al grupo» repite su aviso en el chat y, por
 * el puente, en Telegram, con el texto a la vista para ajustarlo (`POST …/aviso/reenviar`).
 *
 * Con un solo documento, el mensaje es el de la plantilla del envío (el mismo del paso «Enviar» por WhatsApp:
 * `GET …/envio` y `POST …/envio/vista`) y «Para» trae los celulares y correos del Directorio de su destinatario y sus
 * copias (Edison 2026-11-17: «cuando enviamos por el flujo normal y elegimos WhatsApp te da una plantilla… debe estar
 * conectado con nuestro Directorio»). «Mensaje breve» vuelve al de una línea.
 */
import { useEffect, useMemo, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Divider from '@mui/material/Divider'
import FormControlLabel from '@mui/material/FormControlLabel'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import MenuItem from '@mui/material/MenuItem'
import IosShareOutlinedIcon from '@mui/icons-material/IosShareOutlined'
import WhatsAppIcon from '@mui/icons-material/WhatsApp'
import TelegramIcon from '@mui/icons-material/Telegram'
import MailOutlineIcon from '@mui/icons-material/MailOutline'
import FileDownloadOutlinedIcon from '@mui/icons-material/FileDownloadOutlined'
import ReplayOutlinedIcon from '@mui/icons-material/ReplayOutlined'
import { api } from '@qillqa/tiqsi'
import { guardarEn, traerArchivo } from './qillqasqa/apoyo'

export interface DocCompartir {
  id: number
  /** «Oficio N.° 0236-2026-…» o «Oficio S/N». */
  rotulo: string
  asunto: string
  destinatario?: string
  estado?: string
}

interface Adjunto {
  id: number
  nombre: string
  categoria: string
  anulado?: boolean
}

interface Pieza {
  clave: string
  doc: number
  url: string
  etiqueta: string
  /** Marcada al abrir: el documento (firmado o generado). */
  base: boolean
}

interface ContactoEnvio { numero?: string; correo?: string; etiqueta: string }
interface DestinoEnvio { clave: string; nombre: string; institucion: string; whatsapp: ContactoEnvio[]; correos: ContactoEnvio[] }
interface PrepEnvio {
  finalidad: string
  firma: string
  destinos: DestinoEnvio[]
  plantillas: { clave: string; valores: Record<string, string> }[]
}
/** Un contacto del Directorio para «Para»: `w:<número>` o `c:<correo>`. */
interface Para { clave: string; texto: string; destino: string }

const ROTULO_CATEGORIA: Record<string, string> = { recepcion: 'Cargo', recepcion_copia: 'Cargo de la copia', respuesta: 'Respuesta' }

/** Las piezas de un documento, la principal primero (pura). */
export function piezasDe(doc: number, adjuntos: Adjunto[], conExpediente: boolean): Pieza[] {
  const firmado = adjuntos.find((a) => a.categoria === 'firmado')
  const salida: Pieza[] = [
    firmado
      ? { clave: `${doc}:f`, doc, url: `/api/documentos/${doc}/adjuntos/${firmado.id}`, etiqueta: 'Documento firmado', base: true }
      : { clave: `${doc}:pdf`, doc, url: `/api/documentos/${doc}/pdf`, etiqueta: 'Documento (PDF generado, sin firma)', base: true },
  ]
  for (const a of adjuntos) {
    if (a.categoria === 'firmado' || a.anulado || a.categoria === 'recepcion_anulada') continue
    const tipo = ROTULO_CATEGORIA[a.categoria]
    salida.push({ clave: `${doc}:a${a.id}`, doc, url: `/api/documentos/${doc}/adjuntos/${a.id}`, etiqueta: tipo ? `${tipo}: ${a.nombre}` : a.nombre, base: false })
  }
  if (conExpediente) {
    salida.push({ clave: `${doc}:exp`, doc, url: `/api/documentos/${doc}/expediente`, etiqueta: 'Expediente (el documento con sus adjuntos, en un PDF)', base: false })
  }
  return salida
}

/** El mensaje de siempre: qué documento y de qué trata, uno por línea (pura). */
export function mensajeDe(docs: DocCompartir[]): string {
  if (docs.length === 1) {
    const d = docs[0]
    return [`*${d.rotulo}*`, d.asunto, d.destinatario ? `Para: ${d.destinatario}` : ''].filter(Boolean).join('\n')
  }
  return docs.map((d) => `• *${d.rotulo}*: ${d.asunto}`).join('\n')
}

const llano = (texto: string) => texto.replace(/\*([^*\n]+)\*/g, '$1')

export default function DialogoCompartir({ abierto, alCerrar, documentos }: {
  abierto: boolean
  alCerrar: () => void
  documentos: DocCompartir[]
}) {
  const [piezas, setPiezas] = useState<Pieza[] | null>(null)
  const [elegidas, setElegidas] = useState<Set<string>>(new Set())
  const [texto, setTexto] = useState('')
  const [ocupado, setOcupado] = useState(false)
  const [aviso, setAviso] = useState<{ tipo: 'success' | 'error' | 'info'; texto: string } | null>(null)
  // Volver a enviar al grupo (un solo documento ya avisado).
  const unico = documentos.length === 1 ? documentos[0] : null
  const reenviable = Boolean(unico && unico.estado && unico.estado !== 'BORRADOR')
  const [grupo, setGrupo] = useState<string | null>(null)
  const [grupoPropio, setGrupoPropio] = useState<string | null>(null)
  const clave = documentos.map((d) => d.id).join(',')
  // La plantilla del envío y el Directorio (un solo documento).
  const [prep, setPrep] = useState<PrepEnvio | null>(null)
  const [para, setPara] = useState('')
  const [plantilla, setPlantilla] = useState<{ whatsapp: string; asunto: string } | null>(null)
  const contactos: Para[] = useMemo(() => (prep?.destinos ?? []).flatMap((d) => {
    const quien = [d.nombre, d.institucion].filter(Boolean).join(' · ')
    return [
      ...d.whatsapp.filter((c) => c.numero).map((c) => ({ clave: `w:${c.numero}`, texto: `WhatsApp ${c.numero} · ${c.etiqueta || quien}`, destino: d.clave })),
      ...d.correos.filter((c) => c.correo).map((c) => ({ clave: `c:${c.correo}`, texto: `Correo ${c.correo} · ${c.etiqueta || quien}`, destino: d.clave })),
    ]
  }), [prep])
  const elegido = contactos.find((c) => c.clave === para)

  useEffect(() => {
    if (!abierto) return
    let vigente = true
    setPiezas(null)
    setAviso(null)
    setTexto(mensajeDe(documentos))
    setGrupo(null)
    setGrupoPropio(null)
    setPrep(null)
    setPara('')
    setPlantilla(null)
    if (unico) {
      api<PrepEnvio>(`/api/documentos/${unico.id}/envio`).then((p) => {
        if (!vigente) return
        setPrep(p)
        const primero = p.destinos.flatMap((d) => [...d.whatsapp.filter((c) => c.numero).map((c) => `w:${c.numero}`), ...d.correos.filter((c) => c.correo).map((c) => `c:${c.correo}`)])[0]
        setPara(primero ?? '')
      }).catch(() => {})
    }
    void Promise.all(documentos.map(async (d) => {
      const [adjuntos, expediente] = await Promise.all([
        api<Adjunto[]>(`/api/documentos/${d.id}/adjuntos`).catch(() => [] as Adjunto[]),
        api<{ existe: boolean }>(`/api/documentos/${d.id}/expediente/estado`).catch(() => ({ existe: false })),
      ])
      return piezasDe(d.id, adjuntos, Boolean(expediente.existe))
    })).then((listas) => {
      if (!vigente) return
      const todas = listas.flat()
      setPiezas(todas)
      setElegidas(new Set(todas.filter((p) => p.base).map((p) => p.clave)))
    })
    if (unico && reenviable) {
      api<{ disponible: boolean; texto: string }>(`/api/documentos/${unico.id}/aviso/vista-previa`, {
        method: 'POST', body: JSON.stringify({ estado: unico.estado }),
      }).then((r) => { if (vigente) setGrupo(r.disponible ? r.texto : null) }).catch(() => {})
    }
    return () => { vigente = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto, clave])

  // El mensaje de la plantilla del envío para el destino del contacto elegido (o el primero).
  useEffect(() => {
    if (!abierto || !unico || !prep) return
    let vigente = true
    const destino = elegido?.destino ?? prep.destinos[0]?.clave ?? ''
    api<{ whatsapp: string; asunto_correo: string }>(`/api/documentos/${unico.id}/envio/vista`, {
      method: 'POST',
      body: JSON.stringify({ destino, finalidad: prep.finalidad, valores: prep.plantillas.find((x) => x.clave === prep.finalidad)?.valores ?? {}, firma: prep.firma }),
    }).then((v) => {
      if (!vigente) return
      setPlantilla({ whatsapp: v.whatsapp, asunto: v.asunto_correo })
      setTexto(v.whatsapp)
    }).catch(() => {})
    return () => { vigente = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto, prep, elegido?.destino])

  const elegidasLista = useMemo(() => (piezas ?? []).filter((p) => elegidas.has(p.clave)), [piezas, elegidas])
  const alternar = (k: string) => setElegidas((s) => {
    const n = new Set(s)
    if (n.has(k)) n.delete(k)
    else n.add(k)
    return n
  })

  const traer = async (): Promise<File[]> => {
    const archivos: File[] = []
    const fallos: string[] = []
    for (const p of elegidasLista) {
      try {
        const a = await traerArchivo(p.url)
        archivos.push(new File([a.blob], a.nombre, { type: a.blob.type || 'application/pdf' }))
      } catch {
        fallos.push(p.etiqueta)
      }
    }
    if (fallos.length) setAviso({ tipo: 'error', texto: `No se pudo traer: ${fallos.join(', ')}.` })
    return archivos
  }
  const bajar = async (archivos: File[]) => {
    for (const f of archivos) await guardarEn(f, f.name)
  }

  const puedeHoja = typeof navigator !== 'undefined' && typeof navigator.share === 'function'
  const hoja = async () => {
    setOcupado(true)
    try {
      const archivos = await traer()
      const datos: ShareData = { text: llano(texto), files: archivos }
      if (archivos.length && navigator.canShare?.(datos)) await navigator.share(datos)
      else {
        await bajar(archivos)
        await navigator.share({ text: llano(texto) })
      }
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) setAviso({ tipo: 'error', texto: 'No se pudo abrir la hoja de compartir.' })
    } finally {
      setOcupado(false)
    }
  }
  const conApp = async (destino: 'whatsapp' | 'telegram' | 'correo') => {
    setOcupado(true)
    try {
      const archivos = await traer()
      await bajar(archivos)
      const t = destino === 'correo' ? llano(texto) : texto
      // WhatsApp por su web; Telegram por la aplicación (tg://, la de escritorio o la del celular: t.me/share exige un
      // enlace y aquí no hay uno público); el correo, por el programa de correo.
      const numero = para.startsWith('w:') ? para.slice(2).replace(/\D/g, '') : ''
      const wa = numero.length === 9 && numero.startsWith('9') ? `51${numero}` : numero
      const correo = para.startsWith('c:') ? para.slice(2) : ''
      const asunto = plantilla?.asunto || documentos.map((d) => d.rotulo).join(', ')
      if (destino === 'whatsapp') window.open(`https://wa.me/${wa}?text=${encodeURIComponent(t)}`, '_blank', 'noopener')
      else if (destino === 'telegram') window.location.href = `tg://msg?text=${encodeURIComponent(t)}`
      else window.location.href = `mailto:${encodeURIComponent(correo)}?subject=${encodeURIComponent(asunto)}&body=${encodeURIComponent(t)}`
      if (archivos.length) setAviso({ tipo: 'info', texto: `${archivos.length} archivo(s) descargados: adjúntelos en la conversación que se abrió.` })
    } finally {
      setOcupado(false)
    }
  }
  const soloBajar = async () => {
    setOcupado(true)
    try {
      const archivos = await traer()
      await bajar(archivos)
      if (archivos.length) setAviso({ tipo: 'success', texto: `${archivos.length} archivo(s) descargados.` })
    } finally {
      setOcupado(false)
    }
  }
  const reenviar = async () => {
    if (!unico) return
    setOcupado(true)
    try {
      const propio = grupoPropio !== null && grupoPropio.trim() !== (grupo ?? '').trim() ? grupoPropio.trim() : ''
      await api(`/api/documentos/${unico.id}/aviso/reenviar`, { method: 'POST', body: JSON.stringify({ aviso_texto: propio }) })
      setAviso({ tipo: 'success', texto: 'Aviso enviado otra vez al chat y, por el puente, al grupo de Telegram.' })
      setGrupoPropio(null)
    } catch (e) {
      setAviso({ tipo: 'error', texto: e instanceof Error ? e.message : 'No se pudo volver a enviar.' })
    } finally {
      setOcupado(false)
    }
  }

  const titulo = (id: number) => documentos.find((d) => d.id === id)
  const nada = elegidasLista.length === 0
  return (
    <Dialog open={abierto} onClose={alCerrar} maxWidth="sm" fullWidth>
      <DialogTitle>Compartir{documentos.length > 1 ? ` ${documentos.length} documentos` : ''}</DialogTitle>
      <DialogContent sx={{ display: 'grid', gap: 1.5, pt: '4px !important' }}>
        <Typography variant="caption" color="text.secondary">Qué va (no cambia el estado: el envío formal sigue en «Enviar»)</Typography>
        <Box sx={{ display: 'grid', gap: 1, maxHeight: 260, overflowY: 'auto' }}>
          {piezas === null ? (
            <Typography variant="body2" color="text.secondary">Reuniendo los archivos…</Typography>
          ) : documentos.map((d) => (
            <Box key={d.id}>
              {documentos.length > 1 && (
                <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap title={titulo(d.id)?.asunto}>{d.rotulo}</Typography>
              )}
              {piezas.filter((p) => p.doc === d.id).map((p) => (
                <FormControlLabel key={p.clave} sx={{ display: 'flex', ml: 0, mr: 0 }}
                  control={<Checkbox size="small" checked={elegidas.has(p.clave)} onChange={() => alternar(p.clave)} sx={{ p: 0.5 }} />}
                  label={<Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>{p.etiqueta}</Typography>} />
              ))}
            </Box>
          ))}
        </Box>
        {contactos.length > 0 && (
          <TextField select size="small" label="Para (del Directorio)" value={para} onChange={(e) => setPara(e.target.value)}
            SelectProps={{ displayEmpty: true }} InputLabelProps={{ shrink: true }}
            helperText="WhatsApp abre el chat de ese número; el correo va a esa dirección. Telegram elige en la aplicación.">
            {contactos.map((c) => <MenuItem key={c.clave} value={c.clave}>{c.texto}</MenuItem>)}
            <MenuItem value=""><em>Elegir en la aplicación</em></MenuItem>
          </TextField>
        )}
        {plantilla && (
          <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: -1 }}>
            {texto === plantilla.whatsapp
              ? <Button size="small" sx={{ py: 0 }} onClick={() => setTexto(mensajeDe(documentos))}>Mensaje breve</Button>
              : <Button size="small" sx={{ py: 0 }} onClick={() => setTexto(plantilla.whatsapp)}>Mensaje del envío</Button>}
          </Box>
        )}
        <TextField label="Mensaje" value={texto} onChange={(e) => setTexto(e.target.value)} multiline minRows={3} maxRows={10} size="small"
          helperText="Entre asteriscos va en negrita en WhatsApp y Telegram; al correo va sin ellos." />
        <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
          {puedeHoja && (
            <Button variant="contained" disableElevation startIcon={<IosShareOutlinedIcon />} onClick={() => void hoja()} disabled={ocupado}>
              Compartir…
            </Button>
          )}
          <Button variant="outlined" startIcon={<WhatsAppIcon />} onClick={() => void conApp('whatsapp')} disabled={ocupado}>WhatsApp</Button>
          <Button variant="outlined" startIcon={<TelegramIcon />} onClick={() => void conApp('telegram')} disabled={ocupado}>Telegram</Button>
          <Button variant="outlined" startIcon={<MailOutlineIcon />} onClick={() => void conApp('correo')} disabled={ocupado}>Correo</Button>
          <Button startIcon={<FileDownloadOutlinedIcon />} onClick={() => void soloBajar()} disabled={ocupado || nada}>Descargar</Button>
        </Box>
        {aviso && <Alert severity={aviso.tipo} sx={{ py: 0 }} onClose={() => setAviso(null)}>{aviso.texto}</Alert>}
        {reenviable && grupo !== null && (
          <>
            <Divider />
            <Box sx={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 1 }}>
              <Typography variant="caption" color="text.secondary">Grupo de la entidad: el aviso de este estado, otra vez</Typography>
              {grupoPropio === null
                ? <Button size="small" sx={{ py: 0 }} onClick={() => setGrupoPropio(grupo)}>Editar el texto</Button>
                : <Button size="small" sx={{ py: 0 }} onClick={() => setGrupoPropio(null)}>Volver al automático</Button>}
            </Box>
            {grupoPropio === null ? (
              <Box sx={{ whiteSpace: 'pre-wrap', fontSize: 13, lineHeight: 1.45, p: 1.25, borderRadius: 1.5, bgcolor: 'action.hover', maxHeight: 180, overflowY: 'auto' }}>
                {grupo}
              </Box>
            ) : (
              <TextField value={grupoPropio} onChange={(e) => setGrupoPropio(e.target.value)} multiline minRows={4} maxRows={10} size="small"
                inputProps={{ maxLength: 4000, 'aria-label': 'Texto del aviso al grupo' }} sx={{ '& textarea': { fontSize: 13 } }} />
            )}
            <Box>
              <Button variant="outlined" startIcon={<ReplayOutlinedIcon />} onClick={() => void reenviar()} disabled={ocupado}>
                Volver a enviar al grupo de Telegram
              </Button>
            </Box>
          </>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={alCerrar}>Cerrar</Button>
      </DialogActions>
    </Dialog>
  )
}
