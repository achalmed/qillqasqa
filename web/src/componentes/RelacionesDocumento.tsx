/**
 * DOCUMENTOS RECIBIDOS Y RELACIONADOS, en dos partes (Edison 2026-09-05):
 *
 *  INTERNOS — otros documentos DEL DESPACHO ligados a este. Se vinculan solos
 *    cuando en Referencias (1.3) se cita un documento del sistema; aquí se ve
 *    la lista y se puede vincular otro. Un solo tipo de vínculo, «Relacionado
 *    con» (continuación, mismo expediente, reiteración): el despacho no se
 *    responde a sí mismo, así que aquí NO se ofrece «Responde a».
 *
 *  EXTERNOS — documentos de OTRAS entidades. Dos vínculos, y solo dos:
 *    · «Respondido por»: la entidad contestó ESTE documento (lo normal: se
 *      registra la respuesta recibida, con sus archivos).
 *    · «Responde a»: este documento contesta a uno que la entidad envió.
 *    El encabezado dice de un vistazo si el documento ya tiene respuesta.
 *
 * El tipo de documento externo es una lista ESTÁNDAR ampliable (no texto
 * libre); la fecha se escribe mirando el documento (nace vacía); el asunto es opcional.
 *
 * 2026-10-26 (Edison: «similar a Anexos: un solo botón con sus opciones, su visor»): un botón «Agregar
 * documento» con tres opciones (respuesta de una entidad, documento al que responde, documento de la entidad) y
 * una sola lista con la fila de los adjuntos (FilaArchivo): ver en el visor, descargar y quitar. Las respuestas,
 * primero.
 *
 * 2026-11-12 (Edison: «las respuestas ingresan por nuestra mesa de partes… otra forma de subir documentos relacionados
 * o recibidos sería por gestión documental, pero esa opción sería una extensión o complemento de la misma mesa de
 * partes»): un solo camino. La lista trae los recibidos de la Mesa de Partes vinculados a este documento (los que le
 * responden, los que atiende, la respuesta que ella propone y los que el texto cita), cada uno con su número de registro,
 * su visor, sus anexos y su ficha allí. «Respuesta de una entidad» y «Documento al que responde» registran el recibido
 * EN la Mesa de Partes (su número, su aviso, sus reglas), ya vinculado; si el archivo ya estaba registrado no se crea
 * otra vez: se ofrece vincularlo. «Recibido de la Mesa de Partes» vincula uno que ya está allí.
 *
 * Los vínculos viajan por la API de siempre (`/relaciones`,
 * `/relaciones-externas`); este componente solo cambia cómo se llenan. Escucha
 * el evento `qillqa:relaciones` para refrescarse cuando otra parte del editor
 * (Referencias) vincula un documento.
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link as RouterLink, useNavigate } from 'react-router'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import Chip from '@mui/material/Chip'
import Link from '@mui/material/Link'
import { AutocompletadoDirectorio } from './qillqasqa/piezas'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import Autocomplete from '@mui/material/Autocomplete'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import AddIcon from '@mui/icons-material/Add'
import AccountBalanceIcon from '@mui/icons-material/AccountBalance'
import MarkEmailReadOutlinedIcon from '@mui/icons-material/MarkEmailReadOutlined'
import ReplyIcon from '@mui/icons-material/Reply'
import ArrowDropDownIcon from '@mui/icons-material/ArrowDropDown'
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined'
import Menu from '@mui/material/Menu'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import MoveToInboxOutlinedIcon from '@mui/icons-material/MoveToInboxOutlined'

import FilaArchivo, { Vacio } from './FilaArchivo'
import { esVisualizable } from './VisorDocumento'
import VentanaDocumento, { elegirArchivos } from './VentanaDocumento'
import { excedeLimite } from './Adjuntos'
import { api, subirArchivo, descargarArchivo as descargarConNombre, confirmar, pedirTexto } from '@qillqa/tiqsi'

export const EVENTO_RELACIONES = 'qillqa:relaciones'

interface DocRef {
  id: number | null
  numero_completo: string
  tipo_nombre: string
  estado: string
  asunto: string
  institucion?: string
  fecha?: string
}
// Un recibido de la Mesa de Partes, tal como lo da `/relaciones` (servicios/recibidos_documento.py).
interface Recibido {
  id: number
  registro: string
  documento: string
  remitente: string
  fecha: string
  estado: string
  pdf: string
  enlace: string
  anexos: { id: number; titulo: string; ruta: string }[]
  propuesto: boolean
  rol: string
  quitable: boolean
}
interface Relacion {
  relacion_id: number | null
  clave?: string
  recibido?: Recibido
  tipo: string
  sale: boolean
  externo: boolean
  etiqueta: string
  nota: string
  tiene_archivo: boolean
  archivos?: { id: number; nombre: string }[]
  documento: DocRef
}

// Vínculos posibles con un documento EXTERNO (y solo estos).
const MODOS_EXT = [
  {
    valor: 'respondido',
    etiqueta: 'Respondido por',
    ayuda: 'La entidad contestó ESTE documento: registre la respuesta recibida.',
  },
  {
    valor: 'responde',
    etiqueta: 'Responde a',
    ayuda: 'Este documento contesta a uno que la entidad envió antes.',
  },
]
const NUEVO_TIPO = '__nuevo__'
// La fecha nace vacía (2026-10-26): la del documento se mira en el visor de la ventana; antes nacía con la de hoy.
const EXT_VACIO = () => ({ numero: '', tipo: 'Oficio', institucion: '', fecha: '', asunto: '' })

export default function RelacionesDocumento({
  documentoId,
  alAvisar,
  alActualizar,
  alContar,
  alVer,
}: {
  documentoId: string
  alAvisar?: (tipo: 'success' | 'error', texto: string) => void
  /** Abre el archivo en el visor del documento, como los adjuntos (2026-10-26). */
  alVer?: (adjuntoId: number) => void
  // Refresca dependencias externas (el visor de adjuntos del editor) cuando una
  // respuesta externa con archivo se registra o se quita.
  alActualizar?: () => void
  // Informa cuántos vínculos hay, para el contador de la sección que lo
  // contiene (PanelArchivos) sin repetir la consulta.
  alContar?: (n: number) => void
}) {
  const [rels, setRels] = useState<Relacion[]>([])
  const [guardando, setGuardando] = useState(false)
  // Vínculo interno.
  const [opciones, setOpciones] = useState<DocRef[]>([])
  const [texto, setTexto] = useState('')
  const [sel, setSel] = useState<DocRef | null>(null)
  const [cargando, setCargando] = useState(false)
  const temporizador = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  // Documento externo.
  // Qué ventana está abierta (VentanaDocumento): la de un externo, con sus archivos ya elegidos, o la de uno de la entidad.
  const [ventana, setVentana] = useState<'externo' | 'interno' | 'recibido' | null>(null)
  const [archivosExt, setArchivosExt] = useState<File[]>([])
  // Un solo botón con sus opciones, como «Elegir archivo para adjuntar» de Anexos (2026-10-26).
  const [menu, setMenu] = useState<HTMLElement | null>(null)
  const [modo, setModo] = useState('respondido')
  const [ext, setExt] = useState(EXT_VACIO())
  const [tipos, setTipos] = useState<string[]>([])
  // Lo recibido (2026-11-12): el PDF de un recibido en el visor y la búsqueda de uno que ya está en la Mesa de Partes.
  const [visto, setVisto] = useState<{ titulo: string; ruta: string; enlace: string } | null>(null)
  const [opcionesRec, setOpcionesRec] = useState<Relacion[]>([])
  const [textoRec, setTextoRec] = useState('')
  const [selRec, setSelRec] = useState<Relacion | null>(null)
  const [cargandoRec, setCargandoRec] = useState(false)
  const temporizadorRec = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const navegar = useNavigate()

  const cargar = useCallback(() => {
    api<Relacion[]>(`/api/documentos/${documentoId}/relaciones`)
      .then((r) => {
        setRels(r)
        alContar?.(r.length)
      })
      .catch(() => {
        setRels([])
        alContar?.(0)
      })
  }, [documentoId, alContar])
  useEffect(cargar, [cargar])
  useEffect(() => {
    window.addEventListener(EVENTO_RELACIONES, cargar)
    return () => window.removeEventListener(EVENTO_RELACIONES, cargar)
  }, [cargar])
  useEffect(() => {
    api<string[]>('/api/ajustes/tipos-externos').then(setTipos).catch(() => setTipos(['Oficio', 'Carta', 'Otro']))
  }, [])

  const buscar = (q: string) => {
    if (temporizador.current) clearTimeout(temporizador.current)
    if (q.trim().length < 2) {
      setOpciones([])
      return
    }
    temporizador.current = setTimeout(async () => {
      setCargando(true)
      try {
        setOpciones(
          await api<DocRef[]>(
            `/api/documentos/buscar-vinculo?q=${encodeURIComponent(q)}&excluir=${documentoId}`,
          ),
        )
      } catch {
        setOpciones([])
      } finally {
        setCargando(false)
      }
    }, 250)
  }

  // Lo que ya está en la Mesa de Partes, para vincularlo y no registrarlo otra vez.
  const buscarRecibidos = (q: string) => {
    if (temporizadorRec.current) clearTimeout(temporizadorRec.current)
    if (q.trim().length < 2) {
      setOpcionesRec([])
      return
    }
    temporizadorRec.current = setTimeout(async () => {
      setCargandoRec(true)
      try {
        setOpcionesRec(await api<Relacion[]>(`/api/documentos/${documentoId}/recibidos/buscar?q=${encodeURIComponent(q)}`))
      } catch {
        setOpcionesRec([])
      } finally {
        setCargandoRec(false)
      }
    }, 250)
  }

  const vincularRecibido = async (entradaId: number, tipo: string) => {
    setGuardando(true)
    try {
      await api(`/api/documentos/${documentoId}/recibidos`, {
        method: 'POST',
        body: JSON.stringify({ entrada_id: entradaId, tipo }),
      })
      setVentana(null)
      setSelRec(null)
      setTextoRec('')
      setOpcionesRec([])
      cargar()
      window.dispatchEvent(new Event(EVENTO_RELACIONES))
      alAvisar?.('success', 'Recibido vinculado.')
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo vincular.')
    } finally {
      setGuardando(false)
    }
  }

  const vincularInterno = async () => {
    if (!sel || sel.id == null) return
    setGuardando(true)
    try {
      await api(`/api/documentos/${documentoId}/relaciones`, {
        method: 'POST',
        body: JSON.stringify({ destino_id: sel.id, tipo: 'relacionado' }),
      })
      setSel(null)
      setTexto('')
      setOpciones([])
      setVentana(null)
      cargar()
      window.dispatchEvent(new Event(EVENTO_RELACIONES))
      alAvisar?.('success', 'Documento vinculado.')
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo vincular.')
    } finally {
      setGuardando(false)
    }
  }

  const elegirTipo = async (valor: string) => {
    if (valor !== NUEVO_TIPO) {
      setExt({ ...ext, tipo: valor })
      return
    }
    const nombre = await pedirTexto('Nombre del nuevo tipo de documento (p. ej. «Carta múltiple»):', { inicial: '', etiqueta: 'Nombre', aceptar: 'Agregar' })
    if (!nombre || nombre.trim().length < 2) return
    try {
      const lista = await api<string[]>('/api/ajustes/tipos-externos', {
        method: 'POST',
        body: JSON.stringify({ nombre: nombre.trim() }),
      })
      setTipos(lista)
      const puesto = lista.find((t) => t.toLowerCase() === nombre.trim().toLowerCase()) ?? nombre.trim()
      setExt({ ...ext, tipo: puesto })
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo agregar el tipo.')
    }
  }

  const registrarExterno = async () => {
    if (!ext.numero.trim() || !ext.fecha) return
    setGuardando(true)
    try {
      const fd = new FormData()
      fd.append('tipo', modo) // responde | respondido
      fd.append('numero', ext.numero)
      fd.append('doc_tipo', ext.tipo)
      fd.append('institucion', ext.institucion)
      fd.append('fecha', ext.fecha)
      fd.append('asunto', ext.asunto)
      archivosExt.forEach((f) => fd.append('archivos', f))
      const r = await subirArchivo<{ entrada_id?: number | null; texto?: string; duplicado?: Relacion | null; rechazos?: string[] }>(
        `/api/documentos/${documentoId}/relaciones-externas`, fd)
      // Ya estaba en la Mesa de Partes: nada se creó; se ofrece vincular el que está.
      if (r?.duplicado?.recibido) {
        const ya = r.duplicado
        setVentana(null)
        setArchivosExt([])
        if (await confirmar(`Ese archivo ya está en la Mesa de Partes como ${ya.documento.numero_completo}`
          + `${ya.recibido?.documento ? ` (${ya.recibido.documento})` : ''}. ¿Vincularlo a este documento?`, { aceptar: 'Vincular' })) {
          await vincularRecibido(ya.recibido!.id, modo)
        }
        return
      }
      setVentana(null)
      setArchivosExt([])
      cargar()
      window.dispatchEvent(new Event(EVENTO_RELACIONES))
      alActualizar?.() // refresca el visor de adjuntos del editor
      const aviso = r?.texto || (modo === 'respondido' ? 'Respuesta registrada.' : 'Documento externo registrado.')
      alAvisar?.('success', r?.rechazos?.length ? `${aviso} No se leyeron: ${r.rechazos.join('; ')}` : aviso)
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo registrar.')
    } finally {
      setGuardando(false)
    }
  }

  // Descarga con el nombre del sistema (2026-10-10): una pestaña con un blob se guardaba como
  // «b11b11e4-….pdf» en otras computadoras.
  const descargarArchivo = async (adjuntoId: number) => {
    try {
      await descargarConNombre(`/api/documentos/${documentoId}/adjuntos/${adjuntoId}`)
    } catch {
      alAvisar?.('error', 'No se pudo descargar el archivo.')
    }
  }

  const desvincular = async (rel: Relacion) => {
    const quien = rel.documento.numero_completo
    if (rel.recibido) {
      // El recibido sigue en la Mesa de Partes: solo sale el vínculo.
      if (!(await confirmar(`¿Quitar el vínculo con ${quien}? El recibido sigue en la Mesa de Partes.`, { aceptar: 'Quitar', peligro: true }))) return
      try {
        await api(`/api/documentos/${documentoId}/recibidos/${rel.recibido.id}`, { method: 'DELETE' })
        cargar()
        window.dispatchEvent(new Event(EVENTO_RELACIONES))
      } catch (e) {
        alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo desvincular.')
      }
      return
    }
    if (!(await confirmar(`¿Quitar el vínculo con ${quien}?`, { aceptar: 'Quitar', peligro: true }))) return
    try {
      await api(`/api/documentos/${documentoId}/relaciones/${rel.relacion_id}`, {
        method: 'DELETE',
      })
      cargar()
      alActualizar?.() // el visor pierde la respuesta si tenía archivo
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo desvincular.')
    }
  }

  const externos = rels.filter((r) => r.externo)
  const respuestas = externos.filter((r) => r.tipo === 'respondido' && !r.recibido?.propuesto)
  const respondeA = externos.filter((r) => r.tipo === 'responde')

  // Como los adjuntos: la opción, después el archivo y después la ventana con el visor y los datos (2026-10-26).
  const abrir = async (que: 'respondido' | 'responde' | 'interno' | 'recibido') => {
    setMenu(null)
    if (que === 'recibido') {
      setSelRec(null)
      setTextoRec('')
      setOpcionesRec([])
      setModo('respondido')
      setVentana('recibido')
      return
    }
    if (que === 'interno') {
      setSel(null)
      setTexto('')
      setOpciones([])
      setVentana('interno')
      return
    }
    const archivos = await elegirArchivos(true)
    if (!archivos.length) return
    const exceso = archivos.map(excedeLimite).find(Boolean)
    if (exceso) {
      alAvisar?.('error', exceso)
      return
    }
    setModo(que)
    setExt(EXT_VACIO())
    setArchivosExt(archivos)
    setVentana('externo')
  }

  // Cada vínculo, en la misma fila que un adjunto (FilaArchivo): ícono, quién y qué, y a la derecha ver, descargar
  // y quitar. Las respuestas primero.
  const orden = (r: Relacion) => (r.externo ? (r.tipo === 'respondido' ? 0 : 1) : 2)
  const filaRecibido = (r: Relacion, rec: Recibido) => {
    const icono = r.tipo === 'respondido' || rec.propuesto
      ? <MarkEmailReadOutlinedIcon fontSize="small" sx={{ color: rec.propuesto ? 'text.secondary' : 'success.main' }} />
      : r.tipo === 'responde' ? <ReplyIcon fontSize="small" /> : <MoveToInboxOutlinedIcon fontSize="small" />
    const nombre = r.documento.institucion || rec.documento || r.documento.numero_completo
    const detalle = [
      r.etiqueta,
      [rec.registro || r.documento.numero_completo, rec.documento].filter(Boolean).join(' · '),
      rec.fecha,
      r.documento.asunto,
      !rec.pdf ? 'sin archivo' : null,
    ].filter(Boolean).join(' · ')
    const ver = (titulo: string, ruta: string, i?: number) => (
      <Tooltip key={ruta} title={`Ver en el visor: ${titulo}`}>
        <IconButton size="small" aria-label={`Ver ${titulo}`} onClick={() => setVisto({ titulo, ruta, enlace: rec.enlace })}>
          <VisibilityOutlinedIcon fontSize="small" />
          {i != null && <Box component="span" sx={{ fontSize: 11, ml: 0.25 }}>{i}</Box>}
        </IconButton>
      </Tooltip>
    )
    const conAnexos = rec.anexos.length > 0
    return (
      <FilaArchivo
        key={r.clave ?? `entrada:${rec.id}`}
        icono={icono}
        nombre={nombre}
        detalle={detalle}
        extra={[
          rec.propuesto ? (
            <Button key="confirmar" size="small" sx={{ textTransform: 'none' }} disabled={guardando}
              onClick={() => void vincularRecibido(rec.id, 'respondido')}>
              Confirmar
            </Button>
          ) : null,
          rec.pdf ? ver(rec.registro || 'documento recibido', rec.pdf, conAnexos ? 1 : undefined) : null,
          ...rec.anexos.map((a, i) => ver(a.titulo || `Anexo ${i + 1}`, a.ruta, i + 2)),
          <Tooltip key="ficha" title="Ver su ficha en la Mesa de Partes">
            <IconButton size="small" aria-label="Ficha en la Mesa de Partes" component={RouterLink} to={rec.enlace}>
              <OpenInNewIcon fontSize="small" />
            </IconButton>
          </Tooltip>,
        ]}
        alDescargar={rec.pdf ? () => void descargarConNombre(rec.pdf).catch(() => alAvisar?.('error', 'No se pudo descargar el archivo.')) : undefined}
        alEliminar={rec.quitable ? () => void desvincular(r) : undefined}
        textoEliminar="Quitar vínculo"
      />
    )
  }

  const fila = (r: Relacion) => {
    if (r.recibido) return filaRecibido(r, r.recibido)
    const archivos = r.archivos ?? []
    const icono = !r.externo
      ? <AccountBalanceIcon fontSize="small" />
      : r.tipo === 'respondido'
        ? <MarkEmailReadOutlinedIcon fontSize="small" sx={{ color: 'success.main' }} />
        : <ReplyIcon fontSize="small" />
    const nombre = r.externo
      ? r.documento.institucion || r.documento.numero_completo || r.documento.asunto || '(sin institución)'
      : (
        <Link component={RouterLink} to={`/documentos/${r.documento.id}`} sx={{ fontWeight: 600 }}>
          {r.documento.numero_completo}
        </Link>
      )
    const detalle = [
      r.etiqueta,
      r.externo ? [r.documento.tipo_nombre, r.documento.numero_completo].filter(Boolean).join(' ') : null,
      r.externo ? r.documento.fecha : null,
      r.documento.asunto,
      r.externo && !archivos.length ? 'sin archivo' : null,
    ].filter(Boolean).join(' · ')
    return (
      <FilaArchivo
        key={r.relacion_id ?? r.clave}
        icono={icono}
        nombre={nombre}
        detalle={detalle}
        extra={archivos.map((a, i) => alVer && esVisualizable(a.nombre) ? (
          <Tooltip key={a.id} title={`Ver en el visor: ${a.nombre}`}>
            <IconButton size="small" aria-label={`Ver ${a.nombre}`} onClick={() => alVer(a.id)}>
              <VisibilityOutlinedIcon fontSize="small" />
              {archivos.length > 1 && <Box component="span" sx={{ fontSize: 11, ml: 0.25 }}>{i + 1}</Box>}
            </IconButton>
          </Tooltip>
        ) : null)}
        alDescargar={archivos.length ? () => archivos.forEach((a) => void descargarArchivo(a.id)) : undefined}
        alEliminar={() => void desvincular(r)}
        textoEliminar="Quitar vínculo"
      />
    )
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap', mb: 1 }}>
        <Button
          variant="contained"
          size="small"
          startIcon={<AddIcon />}
          endIcon={<ArrowDropDownIcon />}
          onClick={(e) => setMenu(e.currentTarget)}
          sx={{ textTransform: 'none' }}
        >
          Agregar documento
        </Button>
        {respuestas.length > 0 ? (
          <Chip size="small" color="success" variant="outlined" icon={<MarkEmailReadOutlinedIcon />}
            label={respuestas.length === 1 ? 'Respondido' : `Respondido (${respuestas.length})`} />
        ) : respondeA.length > 0 ? (
          <Chip size="small" color="info" variant="outlined" label="Responde a un documento recibido" />
        ) : (
          <Chip size="small" variant="outlined" label="Sin respuesta registrada" />
        )}
      </Box>
      <Menu anchorEl={menu} open={!!menu} onClose={() => setMenu(null)}>
        <MenuItem onClick={() => abrir('respondido')}>
          <ListItemIcon><MarkEmailReadOutlinedIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Respuesta de una entidad" secondary="La entidad contestó este documento" />
        </MenuItem>
        <MenuItem onClick={() => abrir('responde')}>
          <ListItemIcon><ReplyIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Documento al que responde" secondary="Este documento contesta uno que la entidad envió" />
        </MenuItem>
        <MenuItem onClick={() => abrir('recibido')}>
          <ListItemIcon><MoveToInboxOutlinedIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Recibido de la Mesa de Partes" secondary="Vincular uno que ya está registrado" />
        </MenuItem>
        <MenuItem onClick={() => abrir('interno')}>
          <ListItemIcon><AccountBalanceIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Documento de la entidad" secondary="Continuación, mismo expediente, reiteración" />
        </MenuItem>
      </Menu>

      {/* Documento de la entidad: buscarlo a la izquierda y verlo a la derecha. */}
      <VentanaDocumento
        abierta={ventana === 'interno'}
        titulo="Documento de la entidad"
        ruta={sel?.id ? `/api/documentos/${sel.id}/pdf` : null}
        accion="Vincular"
        listo={!!sel}
        ocupado={guardando}
        alAceptar={() => void vincularInterno()}
        alCancelar={() => setVentana(null)}
        pie="Relacionado: continuación, mismo expediente o reiteración."
      >
        <Autocomplete
          size="small"
          options={opciones}
          filterOptions={(x) => x}
          getOptionLabel={(o) => `${o.numero_completo} — ${o.asunto}`}
          value={sel}
          inputValue={texto}
          onInputChange={(_, v, motivo) => {
            setTexto(v)
            if (motivo === 'input') buscar(v)
          }}
          onChange={(_, o) => setSel(o)}
          loading={cargando}
          renderOption={(props, o) => (
            <li {...props} key={o.id}>
              <Box>
                <Box sx={{ fontWeight: 600, fontSize: 13 }}>{o.numero_completo}</Box>
                <Box sx={{ fontSize: 12, color: 'text.secondary' }}>
                  {o.tipo_nombre} · {o.estado} — {o.asunto}
                </Box>
              </Box>
            </li>
          )}
          renderInput={(params) => (
            <TextField
              {...params}
              autoFocus
              label="Número o asunto"
              helperText="Al elegirlo se ve a la derecha."
              InputProps={{
                ...params.InputProps,
                endAdornment: (
                  <>
                    {cargando ? <CircularProgress size={16} /> : null}
                    {params.InputProps.endAdornment}
                  </>
                ),
              }}
            />
          )}
        />
      </VentanaDocumento>

      {/* Un recibido que ya está en la Mesa de Partes: buscarlo a la izquierda y verlo a la derecha. */}
      <VentanaDocumento
        abierta={ventana === 'recibido'}
        titulo="Recibido de la Mesa de Partes"
        ruta={selRec?.recibido?.pdf || null}
        accion="Vincular"
        listo={!!selRec?.recibido}
        ocupado={guardando}
        alAceptar={() => selRec?.recibido && void vincularRecibido(selRec.recibido.id, modo)}
        alCancelar={() => setVentana(null)}
        pie="El recibido no cambia: solo queda vinculado a este documento, como desde su ficha."
      >
        <TextField select size="small" label="Vínculo" value={modo} onChange={(e) => setModo(e.target.value)}>
          {MODOS_EXT.map((m) => <MenuItem key={m.valor} value={m.valor}>{m.etiqueta}</MenuItem>)}
        </TextField>
        <Typography variant="body2" color="text.secondary">
          {modo === 'respondido' ? 'El recibido contesta este documento.' : 'Este documento contesta el recibido.'}
        </Typography>
        <Autocomplete
          size="small"
          options={opcionesRec}
          filterOptions={(x) => x}
          getOptionLabel={(o) => `${o.documento.numero_completo} — ${o.recibido?.documento || o.documento.asunto}`}
          isOptionEqualToValue={(a, b) => a.recibido?.id === b.recibido?.id}
          value={selRec}
          inputValue={textoRec}
          onInputChange={(_, v, motivo) => {
            setTextoRec(v)
            if (motivo === 'input') buscarRecibidos(v)
          }}
          onChange={(_, o) => setSelRec(o)}
          loading={cargandoRec}
          noOptionsText={textoRec.trim().length < 2 ? 'Escriba al menos dos letras' : 'Nada en la Mesa de Partes'}
          renderOption={(props, o) => (
            <li {...props} key={o.clave}>
              <Box>
                <Box sx={{ fontWeight: 600, fontSize: 13 }}>{o.documento.numero_completo} · {o.documento.institucion}</Box>
                <Box sx={{ fontSize: 12, color: 'text.secondary' }}>
                  {[o.recibido?.documento, o.recibido?.fecha, o.documento.asunto].filter(Boolean).join(' · ')}
                </Box>
              </Box>
            </li>
          )}
          renderInput={(params) => (
            <TextField
              {...params}
              autoFocus
              label="Registro, número, asunto o remitente"
              helperText="Al elegirlo se ve a la derecha."
              InputProps={{
                ...params.InputProps,
                endAdornment: (
                  <>
                    {cargandoRec ? <CircularProgress size={16} /> : null}
                    {params.InputProps.endAdornment}
                  </>
                ),
              }}
            />
          )}
        />
      </VentanaDocumento>

      {/* El PDF de un recibido (o de uno de sus anexos), con su ficha a un toque. */}
      <VentanaDocumento
        abierta={!!visto}
        titulo={visto?.titulo ?? ''}
        ruta={visto?.ruta ?? null}
        accion="Ver su ficha"
        listo={!!visto}
        alAceptar={() => { const a = visto?.enlace; setVisto(null); if (a) navegar(a) }}
        alCancelar={() => setVisto(null)}
      >
        <Typography variant="body2" color="text.secondary">
          Está en la Mesa de Partes: su ficha tiene su número de registro, su seguimiento y sus anexos.
        </Typography>
      </VentanaDocumento>

      {/* Documento de otra entidad: sus datos a la izquierda, el archivo elegido a la derecha. */}
      <VentanaDocumento
        abierta={ventana === 'externo'}
        titulo={modo === 'respondido' ? 'Respuesta de una entidad' : 'Documento al que responde'}
        archivo={archivosExt[0] ?? null}
        accion="Registrar"
        listo={!!ext.numero.trim() && !!ext.fecha}
        ocupado={guardando}
        alAceptar={() => void registrarExterno()}
        alCancelar={() => { setVentana(null); setArchivosExt([]) }}
        pie={`${archivosExt.length === 1 ? 'Archivo elegido' : `${archivosExt.length} archivos elegidos (el primero es el principal; los demás, sus anexos)`}: ${archivosExt.map((f) => f.name).join(', ')}. Entra por la Mesa de Partes, con su número de registro; nada se sube hasta «Registrar».`}
      >
        <Typography variant="body2" color="text.secondary">
          {MODOS_EXT.find((m) => m.valor === modo)?.ayuda} A la derecha puede verlo y copiar su número.
        </Typography>
        <TextField
          select
          size="small"
          label="Tipo de documento"
          value={tipos.includes(ext.tipo) ? ext.tipo : ''}
          onChange={(e) => void elegirTipo(e.target.value)}
        >
          {tipos.map((t) => (
            <MenuItem key={t} value={t}>
              {t}
            </MenuItem>
          ))}
          <MenuItem value={NUEVO_TIPO} sx={{ color: 'primary.main' }}>
            <AddIcon fontSize="small" sx={{ mr: 0.5 }} /> Agregar otro tipo…
          </MenuItem>
        </TextField>
        <TextField
          size="small"
          autoFocus
          label="Número del documento"
          placeholder="p. ej. Oficio N.° 123-2026-MINEDU/DM"
          value={ext.numero}
          onChange={(e) => setExt({ ...ext, numero: e.target.value })}
          required
        />
        <TextField
          size="small"
          type="date"
          label="Fecha del documento"
          value={ext.fecha}
          onChange={(e) => setExt({ ...ext, fecha: e.target.value })}
          required
          InputLabelProps={{ shrink: true }}
          helperText="La que lleva el documento."
        />
        {/* Del Directorio (2026-11-12, pendiente 5): se elige entre sus instituciones (o la de la persona elegida) o se escribe. */}
        <AutocompletadoDirectorio
          solo="instituciones"
          etiqueta="Institución / entidad"
          valor={ext.institucion}
          alEscribir={(v) => setExt({ ...ext, institucion: v })}
          alElegir={(e) => {
            const nombre = e.ref.tipo === 'institucion' ? e.nombre : e.ref.datos.institucion_nombre ?? ''
            if (nombre) setExt({ ...ext, institucion: nombre })
          }}
        />
        <TextField
          size="small"
          label="Asunto (opcional)"
          value={ext.asunto}
          onChange={(e) => setExt({ ...ext, asunto: e.target.value })}
          multiline
          maxRows={3}
        />
      </VentanaDocumento>

      {rels.slice().sort((a, b) => orden(a) - orden(b)).map(fila)}
      {rels.length === 0 && (
        <Vacio>Ninguno. Los de la entidad se vinculan solos al citarlos en 1.3 Referencia; las respuestas, al registrarlas en la Mesa de Partes.</Vacio>
      )}
    </Box>
  )
}
