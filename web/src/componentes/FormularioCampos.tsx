import { useContext, useEffect, useRef, useState } from 'react'
import Box from '@mui/material/Box'
import TextField from '@mui/material/TextField'
import MenuItem from '@mui/material/MenuItem'
import IconButton from '@mui/material/IconButton'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import Alert from '@mui/material/Alert'
import Tooltip from '@mui/material/Tooltip'
import CircularProgress from '@mui/material/CircularProgress'
import AddIcon from '@mui/icons-material/Add'
import DeleteOutlineIcon from '@mui/icons-material/DeleteOutline'
import BookmarkAddOutlinedIcon from '@mui/icons-material/BookmarkAddOutlined'
import EditOutlinedIcon from '@mui/icons-material/EditOutlined'
import VerticalSplitOutlinedIcon from '@mui/icons-material/VerticalSplitOutlined'
import PublishedWithChangesIcon from '@mui/icons-material/PublishedWithChanges'
import AttachFileIcon from '@mui/icons-material/AttachFile'
import VisibilityOffOutlinedIcon from '@mui/icons-material/VisibilityOffOutlined'
import VisibilityOutlinedIcon from '@mui/icons-material/VisibilityOutlined'
import { numerarCampos, subNumero } from '../numeracion'
import { rotuloCorto } from '../rotulos'
import useMediaQuery from '@mui/material/useMediaQuery'
import { useTheme } from '@mui/material/styles'
import { copiasOcultas } from '../formato'
import { Rotulo } from './Paso'
import { adjuntarArchivo, claveNombre, EVENTO_ADJUNTOS, excedeLimite } from './Adjuntos'
import VentanaDocumento, { elegirArchivos } from './VentanaDocumento'
import { conConfirmacion } from '../vigencia'
import Menu from '@mui/material/Menu'
import ListItemIcon from '@mui/material/ListItemIcon'
import ListItemText from '@mui/material/ListItemText'
import Typography from '@mui/material/Typography'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import FilaArchivo from './FilaArchivo'
import LinkIcon from '@mui/icons-material/Link'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import ArrowDropDownIcon from '@mui/icons-material/ArrowDropDown'
import { EVENTO_VER_ARCHIVO, esVisualizable } from './VisorDocumento'
import { EVENTO_RELACIONES } from './RelacionesDocumento'
import { ListaReferencias, usePopupReferencias } from './PopupReferencias'
import { api, pedirTexto } from '@qillqa/tiqsi'
import { actualizarEnDirectorio, buscarExacto, esAnterior, fechaLarga, hoyIso, nombreClave } from './qillqasqa/apoyo'
import { Titulo } from '@qillqa/tiqsi/estilo'
import type { ResultadoReferencia } from './qillqasqa/referencias'
import { AutocompletadoDirectorio, DialogoAgregarDirectorio } from './qillqasqa/piezas'
import { AccesosDestinatario, DocumentosCitados } from './AccesosDocumento'
import CampoTratamiento from './CampoTratamiento'
import Autocomplete from '@mui/material/Autocomplete'
import type { Eleccion, RefDir } from './qillqasqa/apoyo'
import {
  cambiosAlElegirInstitucion, cambiosDeVinculo, cargoDeCopia, mostrarRelacionado, SIN_VINCULO, viaPorDefecto, vias, vinculoDeEleccion, vinculoGuardado,
  type Como, type PersonaDirectorio, type Por, type Via, type Vinculo,
} from '../viasDestinatario'
import { ZonaBloqueadaActiva } from './ZonaBloqueada'

export interface CampoEsquema {
  clave: string
  etiqueta: string
  tipo:
    | 'texto'
    | 'area'
    | 'select'
    | 'fecha'
    | 'destinatarios'
    | 'copias'
    | 'referencias'
    | 'diputados'
    | 'oculto'
  opciones?: string[]
  ancho?: 'corto'
  opcional?: boolean
  /** Campo que se pinta dentro de OTRA sección del editor (p. ej. la línea
   *  «Adj.» dentro de Anexos). El formulario principal lo omite. */
  seccion?: string
}

// ---------------------------------------------------------------------
// Utilidad: estado LOCAL de filas sincronizado con el valor serializado
// del formulario. Sin esto, una fila recién agregada (aún vacía) se
// perdería al re-render, porque la serialización descarta filas vacías.
// ---------------------------------------------------------------------
function useFilas<T>(
  valor: string,
  parsear: (v: string) => T[],
  serializar: (filas: T[]) => string,
  alCambiar: (v: string) => void,
) {
  const [filas, setFilas] = useState<T[]>(() => parsear(valor))
  const ultimaEmision = useRef(valor)
  useEffect(() => {
    // Cambio EXTERNO del valor (restaurar versión, carga inicial…):
    // re-parsear; los cambios propios no rebotan (ultimaEmision).
    if (valor !== ultimaEmision.current) {
      setFilas(parsear(valor))
      ultimaEmision.current = valor
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [valor])
  const escribir = (nuevas: T[]) => {
    setFilas(nuevas)
    const s = serializar(nuevas)
    ultimaEmision.current = s
    alCambiar(s)
  }
  return [filas, escribir] as const
}

// ---------------------------------------------------------------------
// Directorio en las filas de destinatario y de copia (Edison 2026-09-05):
//
//   · Si el nombre se escribió LIBRE y al salir del campo no existe en el
//     directorio, el sistema PREGUNTA si se quiere agregar (antes había que
//     descubrir un iconito). Si existe con ese nombre exacto, vincula solo.
//   · Si la fila viene del directorio, se puede EDITAR el registro (diálogo
//     completo) o, si se corrigió aquí el nombre/cargo, ACTUALIZARLO de un
//     clic.
// ---------------------------------------------------------------------
type Avisar = (tipo: 'success' | 'error', texto: string) => void

function usePreguntarDirectorio(
  nombre: string,
  ref: RefDir | undefined,
  alVincular: (e: Eleccion) => void,
) {
  // Nombre que resultó ausente (se muestra la pregunta) y nombre para el que
  // la persona ya dijo «omitir» (no se vuelve a preguntar por él).
  const [ausente, setAusente] = useState('')
  const [omitido, setOmitido] = useState('')
  const consultar = async () => {
    const n = nombre.trim()
    if (ref || nombreClave(n).length < 4 || nombreClave(n) === nombreClave(omitido)) {
      setAusente('')
      return
    }
    const e = await buscarExacto(n)
    if (e) {
      alVincular(e)
      setAusente('')
    } else {
      setAusente(n)
    }
  }
  useEffect(() => {
    if (ausente && nombreClave(ausente) !== nombreClave(nombre)) setAusente('')
  }, [nombre, ausente])
  return {
    consultar,
    ausente: ref ? '' : ausente,
    omitir: () => {
      setOmitido(nombre)
      setAusente('')
    },
  }
}

function AvisoNoEnDirectorio({
  nombre,
  alAgregar,
  alOmitir,
}: {
  nombre: string
  alAgregar: () => void
  alOmitir: () => void
}) {
  return (
    <Alert
      severity="info"
      icon={false}
      sx={{ py: 0, mb: 0.75, '& .MuiAlert-message': { py: 0.5, display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' } }}
    >
      <span>
        «{nombre}» no está en el directorio. ¿Agregarlo?
      </span>
      <Button size="small" variant="outlined" onClick={alAgregar}>
        Agregar
      </Button>
      <Button size="small" onClick={alOmitir}>
        Omitir
      </Button>
    </Alert>
  )
}

/** ¿La fila difiere del registro del directorio del que se rellenó? `cargoDir`: el cargo que el directorio da por la vía
 *  elegida (el de la organización, o con la entidad en la copia); sin él, el de la institución. */
function modificado(nombre: string, cargo: string, ref?: RefDir, cargoDir?: string): boolean {
  if (!ref) return false
  return ref.tipo === 'persona'
    ? nombre.trim() !== ref.datos.nombre || cargo.trim() !== (cargoDir ?? ref.datos.cargo)
    : nombre.trim() !== ref.datos.nombre
}

/** Las vías de una fila tomada de una persona del directorio (ninguna si es una institución o texto libre). */
const viasDeFila = (ref?: RefDir): Via[] => (ref?.tipo === 'persona' ? vias(ref.datos) : [])

/** «Se dirige por»: con institución Y organización, la pregunta breve de cuál va (2026-10-31, Edison: «me debería
 *  preguntar si pongo el nombre de la institución o el de la organización»). Dos pastillas; la elegida, rellena. */
function PreguntaVia({ lista, por, alElegir }: { lista: readonly Via[]; por?: Por; alElegir: (v: Via) => void }) {
  if (lista.length < 2) return null
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 0.75, flexWrap: 'wrap', mt: 0.5, minWidth: 0 }}>
      <Typography variant="caption" color="text.secondary">Se dirige por</Typography>
      {lista.map((v) => (
        <Tooltip key={v.por} title={`${v.por === 'institucion' ? 'Institución' : 'Organización'}${v.cargo ? ` · ${v.cargo}` : ' · sin cargo en ella'}`}>
          <Chip size="small" clickable label={v.entidad} aria-pressed={v.por === por} onClick={() => alElegir(v)}
            variant={v.por === por ? 'filled' : 'outlined'}
            sx={{ maxWidth: '100%', fontWeight: v.por === por ? 600 : 400, '& .MuiChip-label': { overflow: 'hidden', textOverflow: 'ellipsis' } }} />
        </Tooltip>
      ))}
    </Box>
  )
}

/** El cargo que el directorio da a una copia por su vía (cargo y entidad), para saber si se corrigió aquí. */
function copiaDeVia(c: FilaCopia): string | undefined {
  const v = c.por ? viasDeFila(c.ref).find((x) => x.por === c.por) : undefined
  return v ? cargoDeCopia(v) : undefined
}

/** «Actualizar en el directorio» con el cargo de la vía: el de la organización va a `organizacion_cargo`; el resto,
 *  como siempre, al cargo de la institución. */
function actualizarConVia(ref: RefDir, por: Por | undefined, nombre: string, cargo: string): Promise<RefDir> {
  if (ref.tipo === 'persona' && por === 'organizacion') {
    return actualizarEnDirectorio({ tipo: 'persona', datos: { ...ref.datos, organizacion_cargo: cargo } }, nombre, ref.datos.cargo)
  }
  return actualizarEnDirectorio(ref, nombre, cargo)
}

/** Lo que cambia en los campos al poner a una persona del directorio como destinatario o como copia desde la ventana del
 *  directorio (un contacto relacionado; 2026-10-31). Destinatario: si hay uno, lo reemplaza con su cargo, su
 *  tratamiento y la entidad de la vía; si hay varios, se suma como uno más («Nombre — Cargo»). Copia: una más al final,
 *  con su entidad en el renglón de abajo. → [[clave, valor]…] (vacío si el tipo no tiene ese campo). */
export function cambiosAlUsar(valores: Record<string, string>, esquema: readonly CampoEsquema[], p: PersonaDirectorio, por: Por,
  como: Como): [string, string][] {
  const via = vias(p).find((v) => v.por === por) ?? { por, entidad: '', cargo: (p.cargo ?? '').trim() }
  if (como === 'copia') {
    const clave = esquema.find((c) => c.tipo === 'copias')?.clave
    if (!clave) return []
    const trat = TRATAMIENTOS_COPIA.find((t) => t === p.tratamiento) ?? 'Señor:'
    return [[clave, deCopias([...aCopias(valores[clave] ?? ''), { trat, nombre: p.nombre, cargo: cargoDeCopia(via) }])]]
  }
  if (!esquema.some((c) => c.tipo === 'destinatarios')) return []
  const lineas = (valores.destinatario_nombre ?? '').split('\n').filter((l) => l.trim())
  // Con varios destinatarios no hay número del Directorio (2026-11-12): el que había deja de valer.
  if (lineas.length > 1) return [['destinatario_nombre', [...lineas, via.cargo ? `${p.nombre} — ${via.cargo}` : p.nombre].join('\n')], ...cambiosDeVinculo(SIN_VINCULO, valores)]
  const cambios: [string, string][] = [['destinatario_nombre', p.nombre], ['destinatario_cargo', via.cargo]]
  if (p.tratamiento && esquema.some((c) => c.clave === 'destinatario_tratamiento')) cambios.push(['destinatario_tratamiento', p.tratamiento])
  const conInstitucion = esquema.some((c) => c.clave === 'destinatario_institucion')
  if (via.entidad && conInstitucion) cambios.push(['destinatario_institucion', via.entidad])
  // El número de la persona y, si su entidad quedó escrita, el de su institución (2026-11-12, viasDestinatario.ts).
  const vinculo = vinculoDeEleccion({ tipo: 'persona', datos: { id: p.id, institucion_id: p.institucion_id } }, p.nombre,
    conInstitucion ? via : undefined)
  return [...cambios, ...cambiosDeVinculo(vinculo, valores)]
}

function BotonesDirectorio({
  nombre,
  cargo,
  cargoDir,
  registro: ref,
  alActualizar,
  alEditar,
  alAgregar,
}: {
  nombre: string
  cargo: string
  cargoDir?: string
  /** Registro del directorio vinculado a la fila (`ref` es prop reservada). */
  registro?: RefDir
  alActualizar: () => void
  alEditar: () => void
  alAgregar: () => void
}) {
  if (ref) {
    return (
      <>
        {modificado(nombre, cargo, ref, cargoDir) && (
          <Tooltip title={`Actualizar «${ref.datos.nombre}» en el directorio con este dato`}>
            <IconButton size="small" color="primary" onClick={alActualizar} aria-label="Actualizar en el directorio">
              <PublishedWithChangesIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
        {/* Su ficha en el Directorio, al lado (2026-12-13): en la vista dividida va al panel del Directorio; si no hay,
            se abre uno. */}
        <Tooltip title="Ver su ficha en el Directorio, al lado">
          <IconButton size="small" aria-label="Ver en el Directorio, al lado"
            onClick={() => mostrarRelacionado(ref.tipo === 'persona' ? `/directorio?contacto=${ref.datos.id}` : `/directorio?pestana=instituciones&ver=${ref.datos.id}`, true)}>
            <VerticalSplitOutlinedIcon fontSize="small" sx={{ opacity: 0.7 }} />
          </IconButton>
        </Tooltip>
        <Tooltip title="Tomado del directorio. Editar sus datos (cargo, institución…)">
          <IconButton size="small" onClick={alEditar} aria-label="Editar en el directorio">
            <EditOutlinedIcon fontSize="small" sx={{ opacity: 0.7 }} />
          </IconButton>
        </Tooltip>
      </>
    )
  }
  if (nombre.trim()) {
    return (
      <Tooltip title="Agregar al directorio institucional (se reutilizará en próximos documentos)">
        <IconButton size="small" onClick={alAgregar} aria-label="Agregar al directorio">
          <BookmarkAddOutlinedIcon fontSize="small" sx={{ opacity: 0.6 }} />
        </IconButton>
      </Tooltip>
    )
  }
  return null
}

// ---------------------------------------------------------------------
// Destinatarios: filas Nombre + Cargo (opcional) con «Agregar
// destinatario». Se serializan en el MISMO campo destinatario_nombre:
//   1 fila  -> nombre (y el cargo va aparte, en destinatario_cargo)
//   2+ filas-> líneas «Nombre — Cargo» (el generador las apila o las
//              enumera según traigan cargo o no; formato de la casa).
// El TRATAMIENTO («Señor:») va inline, delante del nombre de la primera fila:
// es donde se lee «Señor: Fulano» (Edison 2026-09-05).
// ---------------------------------------------------------------------
interface FilaDest {
  nombre: string
  cargo: string
  // Registro del directorio del que se rellenó la fila (para ofrecer
  // «Actualizar información» si el usuario corrige el dato). Vive solo en
  // el estado local: NO se serializa al documento.
  ref?: RefDir
  /** Por dónde se dirige (institución u organización), si la persona tiene las dos. Local como `ref`. */
  por?: Por
  /** El número del Directorio que guarda el documento (2026-11-12): se fija al elegir la ficha y viaja a los campos
   *  ocultos `destinatario_persona_*` y `destinatario_institucion_*` (solo con un destinatario). */
  vinculo?: Vinculo
}

type Dialogo = { i: number; modo: 'agregar' | 'editar' } | null

function FilaDestinatario({
  i,
  total,
  numero,
  fila,
  tratamientos,
  tratamiento,
  alCambiarTratamiento,
  alCambiar,
  alElegir,
  alActualizar,
  alQuitar,
  alDialogo,
  alPegar,
  alVia,
}: {
  i: number
  total: number
  numero?: number
  fila: FilaDest
  alVia: (v: Via) => void
  tratamientos?: string[]
  tratamiento: string
  alCambiarTratamiento: (v: string) => void
  alCambiar: (campo: 'nombre' | 'cargo', v: string) => void
  alElegir: (e: Eleccion) => void
  alActualizar: () => void
  alQuitar?: () => void
  alDialogo: (modo: 'agregar' | 'editar') => void
  alPegar?: (texto: string) => boolean
}) {
  const pregunta = usePreguntarDirectorio(fila.nombre, fila.ref, alElegir)
  return (
    <Box sx={{ mb: 0.75 }}>
      {/* En el celular la fila se parte en dos (tratamiento + nombre; cargo +
          botones) en vez de apretar cinco piezas en 360 px. */}
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: { xs: 'wrap', sm: 'nowrap' } }}>
        {tratamientos && i === 0 && (
          <CampoTratamiento valor={tratamiento || tratamientos[0] || ''} opciones={tratamientos} alCambiar={alCambiarTratamiento} />
        )}
        <AutocompletadoDirectorio
          etiqueta={
            <Rotulo n={subNumero(numero)}>
              {/* Celular: junto a «Trat.» no cabe «Nombre del destinatario». */}
              {total > 1 ? `Destinatario ${i + 1}` : (
                <>
                  <Box component="span" sx={{ display: { xs: 'none', sm: 'inline' } }}>Nombre del destinatario</Box>
                  <Box component="span" sx={{ display: { sm: 'none' } }}>Destinatario</Box>
                </>
              )}
            </Rotulo>
          }
          valor={fila.nombre}
          alEscribir={(v) => alCambiar('nombre', v)}
          alElegir={alElegir}
          alSalir={() => void pregunta.consultar()}
          alPegar={alPegar}
          sx={{ flex: { xs: '1 1 150px', sm: 1.1 }, minWidth: 0 }}
        />
        <TextField
          size="small"
          label="Cargo (opcional)"
          value={fila.cargo}
          onChange={(e) => alCambiar('cargo', e.target.value)}
          sx={{ flex: { xs: '1 1 180px', sm: 1 }, minWidth: 0 }}
        />
        <BotonesDirectorio
          nombre={fila.nombre}
          cargo={fila.cargo}
          cargoDir={viasDeFila(fila.ref).find((v) => v.por === fila.por)?.cargo}
          registro={fila.ref}
          alActualizar={alActualizar}
          alEditar={() => alDialogo('editar')}
          alAgregar={() => alDialogo('agregar')}
        />
        {alQuitar && (
          <Tooltip title="Quitar destinatario">
            <IconButton size="small" onClick={alQuitar} aria-label={`Quitar destinatario ${i + 1}`}>
              <DeleteOutlineIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        )}
      </Box>
      <PreguntaVia lista={viasDeFila(fila.ref)} por={fila.por} alElegir={alVia} />
      {pregunta.ausente && (
        <Box sx={{ mt: 0.5 }}>
          <AvisoNoEnDirectorio
            nombre={pregunta.ausente}
            alAgregar={() => alDialogo('agregar')}
            alOmitir={pregunta.omitir}
          />
        </Box>
      )}
    </Box>
  )
}

function DestinatariosCampo({
  numero,
  valores,
  tratamientos,
  conInstitucion = false,
  alCambiar,
  alAvisar,
}: {
  /** El tipo tiene «Institución o entidad del destinatario» (se completa sola). */
  conInstitucion?: boolean
  // Su lugar en el índice del formulario («1. Nombre del destinatario»).
  numero?: number
  valores: Record<string, string>
  // Opciones del tratamiento (del esquema); si no hay, no se pinta.
  tratamientos?: string[]
  alCambiar: (clave: string, valor: string) => void
  alAvisar?: Avisar
}) {
  const cargoSuelto = useRef(valores.destinatario_cargo ?? '')
  cargoSuelto.current = valores.destinatario_cargo ?? ''
  const valoresRef = useRef(valores)
  valoresRef.current = valores

  const parsear = (nombre: string): FilaDest[] => {
    const lineas = (nombre ?? '').split('\n').filter((l) => l.trim() !== '')
    if (lineas.length === 0) return [{ nombre: '', cargo: cargoSuelto.current }]
    const filas: FilaDest[] = lineas.map((l) => {
      const [n, c] = l.split(' — ', 2)
      return { nombre: (n ?? '').trim(), cargo: (c ?? '').trim() }
    })
    if (filas.length === 1 && !filas[0].cargo) filas[0].cargo = cargoSuelto.current
    // Con un solo destinatario, el número que el documento ya guardó (lo que se edite después no lo pierde).
    if (filas.length === 1) filas[0] = { ...filas[0], vinculo: vinculoGuardado(valoresRef.current) }
    return filas
  }

  const [filas, setFilas] = useState<FilaDest[]>(() => parsear(valores.destinatario_nombre ?? ''))
  // Lo último que estas filas emitieron, nombre Y cargo (2026-10-29): un cargo cambiado por fuera (Word, otra pestaña,
  // lo guardado por otra persona) no se veía, porque solo se volvía a leer el nombre, y al tocar el nombre las filas
  // devolvían su cargo viejo (Edison: «cambio el cargo en Word… y volvió al valor anterior»).
  const ultimaEmision = useRef({ nombre: valores.destinatario_nombre ?? '', cargo: valores.destinatario_cargo ?? '' })
  useEffect(() => {
    const nombre = valores.destinatario_nombre ?? ''
    const cargo = valores.destinatario_cargo ?? ''
    if (nombre !== ultimaEmision.current.nombre || cargo !== ultimaEmision.current.cargo) {
      // Se conserva el registro del directorio de las filas que siguen con el mismo nombre.
      setFilas((previas) => parsear(nombre).map((f) => {
        const previa = previas.find((p) => p.nombre === f.nombre)
        return { ...f, ref: previa?.ref, por: previa?.por, vinculo: previa?.vinculo ?? f.vinculo }
      }))
      ultimaEmision.current = { nombre, cargo }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [valores.destinatario_nombre, valores.destinatario_cargo])

  const escribir = (nuevas: FilaDest[]) => {
    const limpias = nuevas.length > 0 ? nuevas : [{ nombre: '', cargo: '' }]
    setFilas(limpias)
    const conDatos = limpias.filter((f) => f.nombre.trim() !== '' || f.cargo.trim() !== '')
    // El número del Directorio: el de la única fila, o ninguno con varias. Solo se escribe lo que cambia.
    for (const [clave, valor] of cambiosDeVinculo(limpias.length === 1 ? limpias[0].vinculo ?? SIN_VINCULO : SIN_VINCULO, valoresRef.current)) {
      alCambiar(clave, valor)
    }
    if (limpias.length === 1) {
      ultimaEmision.current = { nombre: limpias[0].nombre, cargo: limpias[0].cargo }
      alCambiar('destinatario_nombre', limpias[0].nombre)
      alCambiar('destinatario_cargo', limpias[0].cargo)
    } else {
      const serial = conDatos
        .map((f) => (f.cargo.trim() ? `${f.nombre.trim()} — ${f.cargo.trim()}` : f.nombre.trim()))
        .join('\n')
      ultimaEmision.current = { nombre: serial, cargo: '' }
      alCambiar('destinatario_nombre', serial)
      alCambiar('destinatario_cargo', '')
    }
  }

  const cambiarFila = (i: number, campo: 'nombre' | 'cargo', v: string) =>
    escribir(filas.map((f, j) => (j === i ? { ...f, [campo]: v } : f)))

  // Elegir una sugerencia del directorio rellena nombre + cargo (y el
  // tratamiento del documento cuando hay UN destinatario y la sugerencia
  // lo trae; con varios no se toca, el formato usa «Señores:»).
  // La entidad de la persona elegida va a «Institución o entidad» (con un solo destinatario): sigue a la persona, para
  // que no quede la del destinatario anterior (2026-10-31; antes, del 2026-10-06, solo si el campo estaba vacío).
  const ponerEntidad = (entidad: string) => {
    if (conInstitucion && filas.length === 1 && entidad) alCambiar('destinatario_institucion', entidad)
  }
  const elegir = (i: number, e: Eleccion) => {
    // De una persona, solo su cargo (2026-10-31, Edison: «lo pone junto con el nombre de la organización y no debería
    // ser así»); la entidad va en su campo, por la vía de partida, y si tiene dos se pregunta cuál (`PreguntaVia`).
    const via = viaPorDefecto(viasDeFila(e.ref))
    const vinculo = vinculoDeEleccion(e.ref, e.nombre, conInstitucion ? via : undefined)
    escribir(filas.map((f, j) => (j === i ? { nombre: e.nombre, cargo: via ? via.cargo : e.cargo || f.cargo, ref: e.ref, por: via?.por, vinculo } : f)))
    if (filas.length === 1 && e.tratamiento) {
      alCambiar('destinatario_tratamiento', e.tratamiento)
    }
    if (via) ponerEntidad(via.entidad)
  }
  // Responder «Se dirige por»: el cargo de esa vía y su entidad en «Institución o entidad».
  const elegirVia = (i: number, v: Via) => {
    escribir(filas.map((f, j) => (j === i
      ? { ...f, cargo: v.cargo, por: v.por, vinculo: vinculoDeEleccion(f.ref, f.vinculo?.persona_texto || f.nombre, conInstitucion ? v : undefined) }
      : f)))
    ponerEntidad(v.entidad)
  }

  const actualizar = async (i: number) => {
    const f = filas[i]
    if (!f.ref) return
    try {
      const nuevoRef = await actualizarConVia(f.ref, f.por, f.nombre.trim(), f.cargo.trim())
      // El Directorio ya dice este nombre: el número vale con el texto de ahora.
      const via = viasDeFila(nuevoRef).find((v) => v.por === f.por)
      const vinculo = vinculoDeEleccion(nuevoRef, f.nombre, conInstitucion ? via : undefined)
      escribir(filas.map((x, j) => (j === i ? { ...x, ref: nuevoRef, vinculo } : x)))
      alAvisar?.('success', 'Directorio actualizado: los próximos documentos usarán este dato.')
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo actualizar el directorio.')
    }
  }

  // Un bloque de destinatario PEGADO («Señor:» / nombre / cargo / institución / «Presente.»)
  // se reparte solo en sus campos (Edison 2026-10-10: «los formularios deben reconocer y
  // estructurar el texto pegado»). Devuelve false si no parece un bloque.
  const pegarDestinatario = (i: number, texto: string): boolean => {
    const lineas = texto.split(/\r?\n/).map((l) => l.replace(/\s+/g, ' ').trim()).filter((l) => l && !/^presente\b/i.test(l))
    if (lineas.length < 2) return false
    const ES_TRATO = /^(se[ñn]or(a|es|as)?|doctor(a)?|ingenier[oa]|licenciad[oa]|mag[ií]ster|profesor(a)?|dr(a)?\.?|ing\.?|lic\.?|mg\.?|abog\.?|arq\.?|econ\.?|estimad[oa]s?)\b.{0,25}$/i
    let trato = ''
    if (ES_TRATO.test(lineas[0])) trato = lineas.shift() ?? ''
    if (!lineas.length) return false
    const nombre = lineas.shift() ?? ''
    const cargo = lineas.shift() ?? ''
    const resto = lineas.join(' ')
    escribir(filas.map((f, j) => (j === i ? { nombre, cargo: conInstitucion ? cargo : [cargo, resto].filter(Boolean).join(' ') } : f)))
    if (conInstitucion && resto) alCambiar('destinatario_institucion', resto)
    if (trato && filas.length === 1) {
      const limpio = trato.replace(/\s*:?\s*$/, ':')
      const opcion = (tratamientos ?? []).find((t) => t.toLowerCase() === limpio.toLowerCase())
      alCambiar('destinatario_tratamiento', opcion ?? limpio)
    }
    return true
  }

  // Diálogo «Agregar / Editar en el directorio» (fila que lo abrió y modo).
  const [dlg, setDlg] = useState<Dialogo>(null)
  const filaDlg = dlg !== null ? filas[dlg.i] : undefined

  return (
    <Box sx={{ mt: 1, mb: 0.5 }}>
      {filas.map((f, i) => (
        <FilaDestinatario
          key={i}
          i={i}
          total={filas.length}
          numero={numero}
          fila={f}
          tratamientos={tratamientos}
          tratamiento={valores.destinatario_tratamiento ?? ''}
          alCambiarTratamiento={(v) => alCambiar('destinatario_tratamiento', v)}
          alCambiar={(campo, v) => cambiarFila(i, campo, v)}
          alElegir={(e) => elegir(i, e)}
          alActualizar={() => void actualizar(i)}
          alQuitar={filas.length > 1 ? () => escribir(filas.filter((_, j) => j !== i)) : undefined}
          alDialogo={(modo) => setDlg({ i, modo })}
          alPegar={(t) => pegarDestinatario(i, t)}
          alVia={(v) => elegirVia(i, v)}
        />
      ))}
      <Button
        size="small"
        startIcon={<AddIcon />}
        onClick={() => escribir([...filas, { nombre: '', cargo: '' }])}
      >
        Agregar destinatario
      </Button>
      <DialogoAgregarDirectorio
        abierto={dlg !== null}
        editar={dlg?.modo === 'editar' ? filaDlg?.ref ?? null : null}
        inicial={{
          nombre: filaDlg?.nombre ?? '',
          cargo: filaDlg?.cargo ?? '',
          tratamiento: filas.length === 1 ? valores.destinatario_tratamiento ?? '' : '',
        }}
        alCerrar={() => setDlg(null)}
        alCreado={(ref) => {
          if (dlg === null) return
          const nombre = ref.datos.nombre
          const cargo = ref.tipo === 'persona' ? ref.datos.cargo : filas[dlg.i]?.cargo ?? ''
          escribir(filas.map((x, j) => (j === dlg.i ? { nombre, cargo, ref, vinculo: vinculoDeEleccion(ref, nombre) } : x)))
          if (ref.tipo === 'persona' && filas.length === 1 && ref.datos.tratamiento) {
            alCambiar('destinatario_tratamiento', ref.datos.tratamiento)
          }
        }}
        alAvisar={alAvisar}
      />
    </Box>
  )
}

// ---------------------------------------------------------------------
// Con copia (c.c.): VARIAS copias, cada una con tratamiento + nombre +
// cargo. Se serializa al formato de líneas que el generador agrupa
// (parsear_copias): «Señor:» abre una copia; luego nombre; luego cargo.
// Cada fila se autocompleta del directorio con las mismas acciones que el
// destinatario (agregar/editar/actualizar), y el sistema muestra como chip
// las copias SUGERIDAS por las reglas que todavía no están puestas
// (la primera, por defecto, es la del Presidente de la Cámara de Diputados:
// se siembra al crear el documento; Edison 2026-09-05).
// ---------------------------------------------------------------------
const TRATAMIENTOS_COPIA = ['Señor:', 'Señora:', 'Señorita:', 'Señores:', 'Señoras:']

interface FilaCopia {
  trat: string
  nombre: string
  cargo: string
  ref?: RefDir
  /** Por dónde va la copia (institución u organización): su cargo y, en el renglón de abajo, esa entidad. */
  por?: Por
}

interface CopiaSugerida {
  regla_id: number
  tratamiento: string
  nombre: string
  cargo: string
  motivo: string
  cambio_en_directorio: boolean
}

function aCopias(valor: string): FilaCopia[] {
  const lineas = (valor ?? '').split('\n').map((l) => l.trim()).filter(Boolean)
  const copias: FilaCopia[] = []
  let actual: FilaCopia | null = null
  for (const l of lineas) {
    // Con o sin los dos puntos («Señor» o «Señor:»; 2026-10-12): se guarda siempre la forma de la lista.
    const trat = TRATAMIENTOS_COPIA.find((t) => t.toLowerCase() === `${l.replace(/:\s*$/, '')}:`.toLowerCase())
    if (trat) {
      actual = { trat, nombre: '', cargo: '' }
      copias.push(actual)
      continue
    }
    if (!actual) {
      actual = { trat: '', nombre: '', cargo: '' }
      copias.push(actual)
    }
    if (!actual.nombre) actual.nombre = l
    else actual.cargo = actual.cargo ? `${actual.cargo} / ${l}` : l
  }
  return copias
}

// Orden institucional de las copias (mismas reglas que
// servicios/copias.py::rango_copia): Oficialía → Mesa Directiva → comisión →
// grupo parlamentario → oficina de enlace → Defensoría → el resto.
const RANGOS_COPIA: [number, string[]][] = [
  [1, ['oficial mayor', 'oficialia mayor']],
  [2, ['mesa directiva', 'presidente de la camara', 'presidenta de la camara']],
  [3, ['presidente de la comision', 'presidenta de la comision', 'comision ordinaria']],
  [4, ['grupo parlamentario', 'bancada', 'vocero']],
  [5, ['oficina de enlace', 'enlace con el congreso']],
  [6, ['defensor del pueblo', 'defensora del pueblo', 'defensoria del pueblo']],
]
function rangoCopia(c: FilaCopia): number {
  const texto = nombreClave(`${c.cargo} ${c.nombre}`)
  for (const [rango, claves] of RANGOS_COPIA) {
    if (claves.some((k) => texto.includes(k))) return rango
  }
  return 99
}
export function ordenarCopias(copias: FilaCopia[]): FilaCopia[] {
  return copias
    .map((c, i) => ({ c, i }))
    .sort((a, b) => rangoCopia(a.c) - rangoCopia(b.c) || a.i - b.i)
    .map((x) => x.c)
}

function deCopias(copias: FilaCopia[]): string {
  return copias
    .filter((c) => c.nombre.trim() !== '' || c.cargo.trim() !== '')
    .map((c) =>
      [
        c.trat || 'Señor:',
        c.nombre.trim(),
        ...c.cargo.split(' / ').map((s) => s.trim()).filter(Boolean),
      ].join('\n'),
    )
    .join('\n')
}

function FilaCopiaCampo({
  i,
  copia,
  alCambiar,
  alElegir,
  alActualizar,
  alQuitar,
  alDialogo,
  alVia,
}: {
  i: number
  copia: FilaCopia
  alVia: (v: Via) => void
  alCambiar: (campo: keyof FilaCopia, v: string) => void
  alElegir: (e: Eleccion) => void
  alActualizar: () => void
  alQuitar: () => void
  alDialogo: (modo: 'agregar' | 'editar') => void
}) {
  const pregunta = usePreguntarDirectorio(copia.nombre, copia.ref, alElegir)
  return (
    <Box sx={{ mb: 0.75 }}>
      {/* En el celular la fila se parte en dos (tratamiento + nombre; cargo +
          botones) en vez de apretar cinco piezas en 360 px. */}
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: { xs: 'wrap', sm: 'nowrap' } }}>
        <TextField
          select
          size="small"
          label="Trat."
          value={copia.trat || 'Señor:'}
          onChange={(e) => alCambiar('trat', e.target.value)}
          sx={{ width: 112, flex: '0 0 auto' }}
        >
          {TRATAMIENTOS_COPIA.map((t) => (
            <MenuItem key={t} value={t}>
              {t}
            </MenuItem>
          ))}
        </TextField>
        <AutocompletadoDirectorio
          etiqueta={`Copia ${i + 1}: nombre`}
          valor={copia.nombre}
          alEscribir={(v) => alCambiar('nombre', v)}
          alElegir={alElegir}
          alSalir={() => void pregunta.consultar()}
          sx={{ flex: { xs: '1 1 150px', sm: 1 }, minWidth: 0 }}
        />
        <TextField
          size="small"
          label="Cargo (opcional; use / para 2 líneas)"
          value={copia.cargo}
          onChange={(e) => alCambiar('cargo', e.target.value)}
          sx={{ flex: { xs: '1 1 180px', sm: 1 }, minWidth: 0 }}
        />
        <BotonesDirectorio
          nombre={copia.nombre}
          cargo={copia.cargo}
          cargoDir={copiaDeVia(copia)}
          registro={copia.ref}
          alActualizar={alActualizar}
          alEditar={() => alDialogo('editar')}
          alAgregar={() => alDialogo('agregar')}
        />
        <Tooltip title="Quitar copia">
          <IconButton size="small" onClick={alQuitar} aria-label={`Quitar copia ${i + 1}`}>
            <DeleteOutlineIcon fontSize="small" />
          </IconButton>
        </Tooltip>
      </Box>
      <PreguntaVia lista={viasDeFila(copia.ref)} por={copia.por} alElegir={alVia} />
      {pregunta.ausente && (
        <Box sx={{ mt: 0.5 }}>
          <AvisoNoEnDirectorio
            nombre={pregunta.ausente}
            alAgregar={() => alDialogo('agregar')}
            alOmitir={pregunta.omitir}
          />
        </Box>
      )}
    </Box>
  )
}

function CopiasCampo({
  etiqueta,
  valor,
  tipo,
  oculto,
  alCambiar,
  alMostrar,
  alAvisar,
}: {
  etiqueta: React.ReactNode
  valor: string
  // Tipo documental, para pedir las copias sugeridas que le corresponden.
  tipo?: string
  // Copias DESACTIVADAS para este documento (fmt_copia_mostrar='no'): se
  // siguen escribiendo y guardando, pero no salen en el PDF. El ajuste vive
  // en el globo de formato de esta misma parte (AjusteFormato.tsx); aquí solo
  // se avisa —si no, el texto escrito parecería perdido— y se ofrece volver
  // a imprimirlas de un clic.
  oculto?: boolean
  alCambiar: (valor: string) => void
  alMostrar?: () => void
  alAvisar?: Avisar
}) {
  const [copias, escribirCrudo] = useFilas<FilaCopia>(valor, aCopias, deCopias, alCambiar)
  // Toda escritura deja las copias en el orden institucional (las filas
  // vacías o a medio llenar se quedan al final para no saltar mientras se
  // escribe).
  const escribir = (nuevas: FilaCopia[]) => {
    const llenas = nuevas.filter((c) => c.nombre.trim())
    const vacias = nuevas.filter((c) => !c.nombre.trim())
    escribirCrudo([...ordenarCopias(llenas), ...vacias])
  }
  const [sugeridas, setSugeridas] = useState<CopiaSugerida[]>([])

  useEffect(() => {
    if (!tipo) return
    api<CopiaSugerida[]>(`/api/copias/sugeridas?tipo=${encodeURIComponent(tipo)}`)
      .then(setSugeridas)
      .catch(() => setSugeridas([]))
  }, [tipo])

  const cambiar = (i: number, campo: keyof FilaCopia, v: string) =>
    escribir(copias.map((c, j) => (j === i ? { ...c, [campo]: v } : c)))

  // De una persona, su cargo y su entidad en el renglón de abajo, por la vía de partida (2026-10-31).
  const elegir = (i: number, e: Eleccion) => {
    const via = viaPorDefecto(viasDeFila(e.ref))
    escribir(
      copias.map((x, j) =>
        j === i
          ? { trat: e.tratamiento || x.trat, nombre: e.nombre, cargo: via ? cargoDeCopia(via) : e.cargo || x.cargo, ref: e.ref, por: via?.por }
          : x,
      ),
    )
  }
  const elegirVia = (i: number, v: Via) =>
    escribir(copias.map((x, j) => (j === i ? { ...x, cargo: cargoDeCopia(v), por: v.por } : x)))

  const actualizar = async (i: number) => {
    const c = copias[i]
    if (!c.ref) return
    try {
      // Con la entidad en el renglón de abajo, al directorio va solo el cargo.
      const cargo = c.por ? c.cargo.split(' / ')[0].trim() : c.cargo.trim()
      const nuevoRef = await actualizarConVia(c.ref, c.por, c.nombre.trim(), cargo)
      escribir(copias.map((x, j) => (j === i ? { ...x, ref: nuevoRef } : x)))
      alAvisar?.('success', 'Directorio actualizado: los próximos documentos usarán este dato.')
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo actualizar el directorio.')
    }
  }

  // Sugeridas que aún no están (mismo criterio que el servidor: nombre sin
  // tildes ni mayúsculas).
  const puestas = new Set(copias.map((c) => nombreClave(c.nombre)).filter(Boolean))
  const faltantes = sugeridas.filter((s) => !puestas.has(nombreClave(s.nombre)))

  const agregarSugerida = (s: CopiaSugerida) => {
    const nueva: FilaCopia = { trat: s.tratamiento || 'Señor:', nombre: s.nombre, cargo: s.cargo }
    // Si la última fila está vacía, se rellena en vez de agregar otra.
    const ultima = copias[copias.length - 1]
    if (ultima && !ultima.nombre.trim() && !ultima.cargo.trim()) {
      escribir([...copias.slice(0, -1), nueva])
    } else {
      escribir([...copias, nueva])
    }
  }

  const [dlg, setDlg] = useState<Dialogo>(null)
  const copiaDlg = dlg !== null ? copias[dlg.i] : undefined

  return (
    <Box sx={{ mt: 1, mb: 0.5 }}>
      <Titulo nivel="grupo">{etiqueta}</Titulo>
      {/* Que no se imprimen va en una línea propia de texto tenue, bajo el
          rótulo, con la acción para volver a imprimirlas (Edison 2026-11-13: a
          375 px la pastilla del rótulo se montaba con las marcas del canal
          derecho y con la etiqueta flotante de «Copia 1: nombre»). */}
      {oculto && (
        <Box
          sx={{
            display: 'flex',
            alignItems: 'center',
            flexWrap: 'wrap',
            columnGap: 0.75,
            rowGap: 0.25,
            mb: 1.25,
            color: 'text.secondary',
            fontSize: 12,
            lineHeight: 1.4,
          }}
        >
          <VisibilityOffOutlinedIcon sx={{ fontSize: 16, flex: '0 0 auto' }} />
          <span>No se imprimen en el documento.</span>
          {alMostrar && (
            <Button size="small" onClick={alMostrar} sx={{ minWidth: 0, px: 0.75 }}>
              Imprimirlas
            </Button>
          )}
        </Box>
      )}
      <Box sx={oculto ? { opacity: 0.55 } : undefined}>
        {copias.map((c, i) => (
          <FilaCopiaCampo
            key={i}
            i={i}
            copia={c}
            alCambiar={(campo, v) => cambiar(i, campo, v)}
            alElegir={(e) => elegir(i, e)}
            alActualizar={() => void actualizar(i)}
            alQuitar={() => escribir(copias.filter((_, j) => j !== i))}
            alDialogo={(modo) => setDlg({ i, modo })}
            alVia={(v) => elegirVia(i, v)}
          />
        ))}
      </Box>
      <Box sx={{ display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap' }}>
        <Button
          size="small"
          startIcon={<AddIcon />}
          onClick={() => escribir([...copias, { trat: 'Señor:', nombre: '', cargo: '' }])}
        >
          Agregar copia
        </Button>
        {faltantes.map((s) => (
          <Tooltip
            key={s.regla_id}
            title={`Copia que el despacho suele poner${s.motivo ? `: ${s.motivo}` : ''}. Clic para agregarla.`}
          >
            <Chip
              size="small"
              variant="outlined"
              color={s.cambio_en_directorio ? 'warning' : 'primary'}
              icon={<AddIcon />}
              label={`Sugerida: ${s.nombre}`}
              onClick={() => agregarSugerida(s)}
            />
          </Tooltip>
        ))}
      </Box>
      <DialogoAgregarDirectorio
        abierto={dlg !== null}
        editar={dlg?.modo === 'editar' ? copiaDlg?.ref ?? null : null}
        inicial={{
          nombre: copiaDlg?.nombre ?? '',
          cargo: copiaDlg?.cargo ?? '',
          tratamiento: copiaDlg?.trat ?? '',
        }}
        alCerrar={() => setDlg(null)}
        alCreado={(ref) => {
          if (dlg === null) return
          const cargo = ref.tipo === 'persona' ? ref.datos.cargo : copias[dlg.i]?.cargo ?? ''
          const trat = ref.tipo === 'persona' ? ref.datos.tratamiento || copias[dlg.i]?.trat : 'Señores:'
          escribir(copias.map((x, j) => (j === dlg.i ? { trat: trat || x.trat, nombre: ref.datos.nombre, cargo, ref } : x)))
        }}
        alAvisar={alAvisar}
      />
    </Box>
  )
}

// ---------------------------------------------------------------------
// Referencias: VARIAS líneas (leyes, oficios previos…). Cada fila usa el
// MISMO autocompletado de referencias que el cuerpo del documento
// (GET /api/referencias/buscar, lista de PopupReferencias: normas,
// documentos, proyectos, semanas, personas, biblioteca…) y admite texto
// libre. Se serializan como líneas en el campo `referencia` que el
// generador une con «; » (referencia_texto).
// ---------------------------------------------------------------------

/** Un resultado de la búsqueda de referencias con el tipo del documento. */
type ResultadoRef = ResultadoReferencia & { doc_tipo?: string }

/** La ventana de una referencia: con su archivo (`archivo`), o buscándola. `indice`: cargar el archivo de una que ya
 *  estaba escrita. */
type VentanaRef = { archivo?: File; indice?: number } | null

/**
 * 1.4 DOCUMENTOS DE REFERENCIA, con la lógica de los adjuntos (2026-10-26, Edison: «un botón y la misma lógica, con
 * visor y todo»; antes eran cuadros de texto con un botón «Archivo» al lado). Una lista (FilaArchivo) y un botón
 * «Agregar referencia» con dos opciones:
 *   · «Subir su documento»: se elige el archivo y se abre la ventana (VentanaDocumento) con el archivo a la derecha y,
 *     a la izquierda, la referencia como saldrá en el documento; «Agregar» la escribe y sube el archivo como adjunto
 *     «Ref. <referencia>» (así lo reconocen el visor y la línea «Adj.»).
 *   · «Buscar o escribir»: la misma ventana sin archivo; la búsqueda de siempre (documentos, recibidos, normas…) y, si
 *     es un documento, se ve a la derecha. Un documento del sistema queda vinculado como «relacionado» (o «responde
 *     a», si es uno recibido y se marca); un recibido de Mesa de Partes, como contestado por este documento.
 * En cada fila: ver el archivo en el visor del documento, cargarlo si falta, cambiar el texto y quitarla.
 */
// Los diputados del directorio y el titular del perfil, una vez por sesión (los mismos que ofrece la ficha del
// proyecto de ley: GET /api/proyectos/catalogos).
let diputadosCache: Promise<{ diputados: string[]; autor: string }> | null = null
const cargarDiputados = () =>
  (diputadosCache ??= api<{ diputados: string[]; autor: string }>('/api/proyectos/catalogos')
    .then((c) => ({ diputados: c.diputados ?? [], autor: c.autor ?? '' }))
    .catch(() => { diputadosCache = null; return { diputados: [], autor: '' } }))

/**
 * AUTORES Y ADHERENTES de una moción (2026-10-26): varios diputados, elegidos del directorio o escritos, guardados
 * uno por línea (como los adherentes del proyecto de ley). Sin ninguno, «Agregar al titular» pone al del perfil.
 */
function DiputadosCampo({ etiqueta, valor, alCambiar, ayuda }: {
  etiqueta: React.ReactNode
  valor: string
  alCambiar: (v: string) => void
  ayuda?: string
}) {
  const [cat, setCat] = useState<{ diputados: string[]; autor: string }>({ diputados: [], autor: '' })
  useEffect(() => { void cargarDiputados().then(setCat) }, [])
  const elegidos = valor.split(/\n|;/).map((x) => x.trim()).filter(Boolean)
  const opciones = [...new Set([cat.autor, ...cat.diputados].filter(Boolean))]
  return (
    <Autocomplete multiple freeSolo size="small" options={opciones} value={elegidos}
      onChange={(_, v) => alCambiar([...new Set((v as string[]).map((x) => x.trim()).filter(Boolean))].join('\n'))}
      renderTags={(v, getTagProps) => v.map((o, i) => <Chip size="small" label={o} {...getTagProps({ index: i })} key={o} />)}
      renderInput={(params) => (
        <TextField {...params} label={etiqueta} margin="dense" placeholder={elegidos.length ? '' : 'Elegir o escribir…'}
          helperText={!elegidos.length && cat.autor
            ? <Box component="span" role="button" sx={{ color: 'primary.main', cursor: 'pointer' }} onClick={() => alCambiar(cat.autor)}>Agregar al titular ({cat.autor})</Box>
            : ayuda ?? (elegidos.length > 1 ? `${elegidos.length} diputados` : undefined)} />
      )} />
  )
}

function ReferenciasCampo({
  etiqueta,
  valor,
  documentoId,
  alCambiar,
  alAvisar,
}: {
  etiqueta: React.ReactNode
  valor: string
  documentoId?: string
  alCambiar: (valor: string) => void
  alAvisar?: Avisar
}) {
  const parsear = (v: string) =>
    (v ?? '').split('\n').map((l) => l.trim()).filter(Boolean)
  const serializar = (fs: string[]) => fs.map((f) => f.trim()).filter(Boolean).join('\n')
  const [refs, escribir] = useFilas<string>(valor, parsear, serializar, alCambiar)
  // Los archivos ya subidos de las referencias (adjuntos «Ref. <texto>»), una consulta para todas las filas.
  const [deRef, setDeRef] = useState<Record<string, { id: number; nombre: string }>>({})
  useEffect(() => {
    if (!documentoId) return
    const cargar = () =>
      api<{ id: number; nombre: string; etiqueta: string; categoria: string }[]>(`/api/documentos/${documentoId}/adjuntos`)
        .then((l) => setDeRef(Object.fromEntries((l || [])
          .filter((a) => !a.categoria && /^ref\.\s/i.test(a.etiqueta || ''))
          .map((a) => [claveNombre(a.etiqueta.replace(/^ref\.\s*/i, '')), { id: a.id, nombre: a.nombre }]))))
        .catch(() => setDeRef({}))
    cargar()
    window.addEventListener(EVENTO_ADJUNTOS, cargar)
    return () => window.removeEventListener(EVENTO_ADJUNTOS, cargar)
  }, [documentoId])

  const [menu, setMenu] = useState<HTMLElement | null>(null)
  const [ventana, setVentana] = useState<VentanaRef>(null)
  const [texto, setTexto] = useState('')
  const [elegido, setElegido] = useState<ResultadoRef | null>(null)
  const [responde, setResponde] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [consulta, setConsulta] = useState<{ consulta: string; izquierda: number; abajo: number } | null>(null)
  const campo = useRef<HTMLInputElement | null>(null)

  const elegir = (r: ResultadoRef) => {
    setTexto(r.texto)
    setElegido(r.tipo === 'documento' || r.tipo === 'entrada' ? r : null)
    setResponde(false)
    setConsulta(null)
  }
  const popup = usePopupReferencias(consulta, 'documento', elegir)
  const buscar = (v: string) => {
    const caja = campo.current?.getBoundingClientRect()
    setConsulta(v.trim().length >= 2 && caja ? { consulta: v.trim(), izquierda: caja.left, abajo: caja.bottom } : null)
  }

  const abrir = (v: VentanaRef, inicial = '') => {
    setTexto(inicial)
    setElegido(null)
    setResponde(false)
    setConsulta(null)
    setVentana(v)
  }
  const conArchivo = async (indice?: number) => {
    setMenu(null)
    const [f] = await elegirArchivos(false, '.pdf,.docx,.xlsx,.ods,.odt,.jpg,.jpeg,.png,.zip,.csv')
    if (!f) return
    const exceso = excedeLimite(f)
    if (exceso) {
      alAvisar?.('error', exceso)
      return
    }
    abrir({ archivo: f, indice }, indice !== undefined ? refs[indice] : '')
  }

  /** Vincula el documento elegido (del sistema o recibido) con este. */
  const vincular = async (r: ResultadoRef) => {
    if (!documentoId) return
    if (r.tipo === 'entrada') {
      // Un recibido de Mesa de Partes: este documento queda como su respuesta (servicios/entradas.py).
      await api(`/api/entradas/${r.id}/vincular`, { method: 'POST', body: JSON.stringify({ documento_id: Number(documentoId) }) })
      return
    }
    if (String(r.id) === documentoId) return
    try {
      await api(`/api/documentos/${documentoId}/relaciones`, {
        method: 'POST',
        body: JSON.stringify({ destino_id: Number(r.id), tipo: responde ? 'responde' : 'relacionado' }),
      })
    } catch (e) {
      // 409 = ya estaba vinculado: no es un error para quien redacta.
      if (!/ya existe/i.test(e instanceof Error ? e.message : '')) throw e
    }
    window.dispatchEvent(new Event(EVENTO_RELACIONES))
  }

  const agregar = async () => {
    const t = texto.trim()
    if (!t || !ventana) return
    setOcupado(true)
    try {
      const i = ventana.indice
      if (i !== undefined) {
        if (t !== refs[i]) escribir(refs.map((r, j) => (j === i ? t : r)))
      } else {
        escribir([...refs, t])
      }
      if (ventana.archivo && documentoId) await adjuntarArchivo(documentoId, ventana.archivo, `Ref. ${t}`)
      if (elegido) await vincular(elegido)
      alAvisar?.('success', ventana.archivo ? `Referencia «${t}» con su archivo.` : `Referencia «${t}» agregada.`)
      setVentana(null)
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo agregar la referencia.')
    } finally {
      setOcupado(false)
    }
  }

  // Cambiar el texto de una referencia: si tiene archivo, su etiqueta «Ref. …» cambia con ella (sale en la línea
  // «Adj.»: en un documento firmado se pregunta antes, vigencia.ts).
  const renombrar = async (i: number) => {
    const actual = refs[i]
    const nuevo = await pedirTexto('Texto de la referencia:', { inicial: actual, etiqueta: 'Referencia', aceptar: 'Cambiar' })
    if (nuevo === null || !nuevo.trim() || nuevo.trim() === actual) return
    const adj = deRef[claveNombre(actual)]
    if (adj && documentoId) {
      try {
        const r = await conConfirmacion((confirmar) =>
          api(`/api/documentos/${documentoId}/adjuntos/${adj.id}`, {
            method: 'PATCH',
            body: JSON.stringify({ etiqueta: `Ref. ${nuevo.trim()}`, confirmar_anulacion: confirmar }),
          }),
        )
        if (r === null) return
        window.dispatchEvent(new Event(EVENTO_ADJUNTOS))
      } catch (e) {
        alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo cambiar el nombre de su archivo.')
        return
      }
    }
    escribir(refs.map((r, j) => (j === i ? nuevo.trim() : r)))
  }

  const ruta = ventana?.archivo || !elegido ? null
    : elegido.tipo === 'entrada' ? `/api/entradas/${elegido.id}/pdf` : `/api/documentos/${elegido.id}/pdf`
  const recibido = elegido?.tipo === 'documento' && elegido.doc_tipo === 'recibido'

  return (
    <Box sx={{ mt: 1, mb: 0.5 }}>
      <Titulo nivel="grupo">{etiqueta}</Titulo>
      {refs.map((r, i) => {
        const adj = deRef[claveNombre(r)]
        return (
          <FilaArchivo
            key={`${i}-${r}`}
            icono={adj ? <AttachFileIcon fontSize="small" /> : <LinkIcon fontSize="small" sx={{ opacity: 0.6 }} />}
            nombre={r}
            detalle={adj ? 'Con su archivo' : 'Sin archivo'}
            extra={
              <>
                {adj && esVisualizable(adj.nombre) && (
                  <Tooltip title="Ver en el visor del documento">
                    <IconButton size="small" aria-label={`Ver el archivo de «${r}»`}
                      onClick={() => window.dispatchEvent(new CustomEvent(EVENTO_VER_ARCHIVO, { detail: { id: adj.id } }))}>
                      <VisibilityOutlinedIcon fontSize="small" />
                    </IconButton>
                  </Tooltip>
                )}
                {!adj && documentoId && (
                  <Tooltip title="Cargar su archivo">
                    <IconButton size="small" aria-label={`Cargar el archivo de «${r}»`} onClick={() => void conArchivo(i)}>
                      <UploadFileIcon fontSize="small" />
                    </IconButton>
                  </Tooltip>
                )}
                <Tooltip title="Cambiar el texto">
                  <IconButton size="small" aria-label={`Cambiar «${r}»`} onClick={() => void renombrar(i)}>
                    <EditOutlinedIcon fontSize="small" />
                  </IconButton>
                </Tooltip>
              </>
            }
            alEliminar={() => escribir(refs.filter((_, j) => j !== i))}
            textoEliminar="Quitar referencia"
          />
        )
      })}
      {/* Delineado: añadir una referencia es parte del formulario, no su acción principal (Von Restorff, 2026-11-13). */}
      <Button
        variant="outlined"
        size="small"
        startIcon={<AddIcon />}
        endIcon={<ArrowDropDownIcon />}
        onClick={(e) => setMenu(e.currentTarget)}
        sx={{ mt: 0.5, textTransform: 'none' }}
      >
        Agregar referencia
      </Button>
      <Menu anchorEl={menu} open={!!menu} onClose={() => setMenu(null)}>
        {documentoId && (
          <MenuItem onClick={() => void conArchivo()}>
            <ListItemIcon><UploadFileIcon fontSize="small" /></ListItemIcon>
            <ListItemText primary="Subir su documento" secondary="Se ve al lado mientras escribe la referencia" />
          </MenuItem>
        )}
        <MenuItem onClick={() => { setMenu(null); abrir({}) }}>
          <ListItemIcon><LinkIcon fontSize="small" /></ListItemIcon>
          <ListItemText primary="Buscar o escribir" secondary="Un documento de la entidad, un recibido, una ley…" />
        </MenuItem>
      </Menu>

      <VentanaDocumento
        abierta={ventana !== null}
        titulo={ventana?.archivo ? 'Referencia con su documento' : 'Referencia'}
        archivo={ventana?.archivo ?? null}
        ruta={ruta}
        accion="Agregar"
        listo={!!texto.trim()}
        ocupado={ocupado}
        alAceptar={() => void agregar()}
        alCancelar={() => { setVentana(null); setConsulta(null) }}
        pie={ventana?.archivo ? `Archivo elegido: ${ventana.archivo.name}. Nada se sube hasta «Agregar».` : undefined}
      >
        <Typography variant="body2" color="text.secondary">
          Escriba la referencia como saldrá en el documento, o búsquela: «Oficio 95», «Ley 27444», «@persona».
        </Typography>
        <TextField
          autoFocus
          fullWidth
          size="small"
          label="Referencia"
          placeholder="Oficio N.° 0159-2026-GRA/GG"
          value={texto}
          inputRef={campo}
          onChange={(e) => {
            setTexto(e.target.value)
            buscar(e.target.value)
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape' && consulta) {
              setConsulta(null)
              e.preventDefault()
              e.stopPropagation()
              return
            }
            if (popup.teclado(e)) e.preventDefault()
            else if (e.key === 'Enter') { e.preventDefault(); void agregar() }
          }}
          onBlur={() => setConsulta(null)}
          inputProps={{ 'aria-autocomplete': 'list', autoComplete: 'off' }}
          InputProps={{ endAdornment: popup.cargando && consulta ? <CircularProgress size={16} /> : undefined }}
          helperText={elegido ? (elegido.tipo === 'entrada'
            ? 'Recibido de Mesa de Partes: este documento quedará como su respuesta.'
            : 'Documento del sistema: queda vinculado; se ve a la derecha.') : ' '}
        />
        {recibido && (
          <FormControlLabel
            control={<Checkbox size="small" checked={responde} onChange={(e) => setResponde(e.target.checked)} />}
            label={<Typography variant="body2">Este documento le responde</Typography>}
          />
        )}
        {consulta && (
          <ListaReferencias
            estado={consulta}
            resultados={popup.resultados}
            cargando={popup.cargando}
            indice={popup.indice}
            alElegir={elegir}
            alApuntar={popup.setIndice}
          />
        )}
      </VentanaDocumento>
    </Box>
  )
}

// Formulario que se pinta desde el ESQUEMA del tipo documental. Añadir
// campos a un tipo (backend/app/tipos.py) los hace aparecer aquí sin
// tocar este componente.
export default function FormularioCampos({
  esquema,
  valores,
  alCambiar,
  alAvisar,
  tipo,
  documentoId,
  seccion = '',
  envolver,
  alCambiarFormato,
  numerado = false,
  accesosAparte = false,
}: {
  /** Ya tiene número oficial: su fecha es la que salió y no se sugiere cambiarla. */
  numerado?: boolean
  /** Los accesos del destinatario y los documentos citados van fuera, en la columna izquierda de la ficha. */
  accesosAparte?: boolean
  esquema: CampoEsquema[]
  valores: Record<string, string>
  alCambiar: (clave: string, valor: string) => void
  // Avisos (éxito/error) de las acciones del directorio institucional.
  alAvisar?: (tipo: 'success' | 'error', texto: string) => void
  // Tipo documental (para las copias sugeridas).
  tipo?: string
  // Id del documento (para adjuntar archivos y vincular referencias).
  documentoId?: string
  // Qué campos pintar: los del bloque principal ('') o los de una sección
  // del editor (p. ej. 'anexos' → la línea «Adj.»).
  seccion?: string
  // Envoltorio de cada campo (el editor pone ahí la marca de observación).
  envolver?: (clave: string, nodo: React.ReactNode) => React.ReactNode
  // Escritura de un ajuste fmt_* desde el propio formulario (hoy: volver a
  // imprimir las copias). El editor pasa `ponerFormato`, que además dispara
  // la vista previa automática; sin él se cae a `alCambiar`.
  alCambiarFormato?: (clave: string, valor: string) => void
}) {
  const cambiarFormato = alCambiarFormato ?? alCambiar
  // El pliego interpelatorio solo acompaña a la interpelación (art. 154.a; 2026-10-26): en las demás mociones no se
  // pide, salvo que ya tenga algo escrito.
  const pide = (c: CampoEsquema) =>
    c.clave !== 'pliego' || /interpelaci/i.test(valores.tipo_mocion ?? '') || Boolean((valores.pliego ?? '').trim())
  const visibles = esquema.filter((c) => c.tipo !== 'oculto' && (c.seccion ?? '') === seccion && pide(c))
  const cortos = visibles.filter((c) => c.ancho === 'corto')
  const largos = visibles.filter((c) => c.ancho !== 'corto')
  // Índice del formulario: «1. Destinatario», «2. Asunto»… en el orden en que
  // se ven, no en el del esquema (ver numeracion.ts). Los campos de una
  // sección no llevan número: lo lleva la sección.
  const { orden } = numerarCampos(esquema)
  // Celular: el rótulo de un campo de texto va sin paréntesis (MUI lo cortaría);
  // lo que iba entre paréntesis y el «opcional» bajan a la nota del campo.
  const celular = useMediaQuery(useTheme().breakpoints.down('sm'))
  const rotuloCampo = (c: CampoEsquema): { label: React.ReactNode; helperText?: string } => {
    if (!celular) return { label: rotulo(c) }
    const { corto, nota } = rotuloCorto(c.etiqueta, c.opcional)
    return { label: <Rotulo n={subNumero(orden[c.clave])}>{corto}</Rotulo>, helperText: nota || undefined }
  }
  const rotulo = (c: CampoEsquema): React.ReactNode => (
    <Rotulo n={subNumero(orden[c.clave])}>
      {c.etiqueta + (c.opcional ? ' (opcional)' : '')}
    </Rotulo>
  )
  const tratamientos = esquema.find((c) => c.clave === 'destinatario_tratamiento')?.opciones
  // Los accesos al directorio del destinatario (2026-10-28): bajo «Institución o entidad del destinatario» o, en los
  // tipos que no la tienen, bajo el destinatario; con otros documentos dirigidos a esa institución. Con
  // `accesosAparte` (la ficha en la computadora) van en la columna izquierda (AccesosDocumento.tsx), no aquí.
  const conInstitucion = esquema.some((x) => x.clave === 'destinatario_institucion')
  // Desde la ventana del directorio se pone a un contacto relacionado como destinatario o como copia; en solo lectura
  // (firmado), no se ofrece.
  const bloqueado = useContext(ZonaBloqueadaActiva)
  const usar = (pd: PersonaDirectorio, por: Por, como: Como) =>
    cambiosAlUsar(valores, esquema, pd, por, como).forEach(([clave, valor]) => alCambiar(clave, valor))
  const accesos = documentoId && !accesosAparte
    ? <AccesosDestinatario documentoId={Number(documentoId)} institucion={conInstitucion ? valores.destinatario_institucion ?? '' : ''} persona={valores.destinatario_nombre ?? ''}
        alUsar={bloqueado ? undefined : usar} />
    : null

  const campo = (c: CampoEsquema): React.ReactNode => {
    if (c.tipo === 'destinatarios') {
      return (
        <>
          <DestinatariosCampo
            numero={orden[c.clave]}
            valores={valores}
            tratamientos={tratamientos}
            conInstitucion={conInstitucion}
            alCambiar={alCambiar}
            alAvisar={alAvisar}
          />
          {!conInstitucion && accesos}
        </>
      )
    }
    if (c.tipo === 'copias') {
      return (
        <CopiasCampo
          etiqueta={rotulo(c)}
          valor={valores[c.clave] ?? ''}
          tipo={tipo}
          oculto={copiasOcultas(valores)}
          alCambiar={(v) => alCambiar(c.clave, v)}
          alMostrar={() => cambiarFormato('fmt_copia_mostrar', '')}
          alAvisar={alAvisar}
        />
      )
    }
    if (c.tipo === 'diputados') {
      return <DiputadosCampo etiqueta={rotulo(c)} valor={valores[c.clave] ?? ''} alCambiar={(v) => alCambiar(c.clave, v)} />
    }
    if (c.tipo === 'referencias') {
      return (
        <>
          <ReferenciasCampo
            etiqueta={rotulo(c)}
            valor={valores[c.clave] ?? ''}
            documentoId={documentoId}
            alCambiar={(v) => alCambiar(c.clave, v)}
            alAvisar={alAvisar}
          />
          {documentoId && !accesosAparte && (
            <Box data-zona-libre sx={{ mt: 0.25, mb: 1 }}>
              <DocumentosCitados documentoId={Number(documentoId)} referencia={valores[c.clave] ?? ''} />
            </Box>
          )}
        </>
      )
    }
    const comun = {
      ...rotuloCampo(c),
      value: valores[c.clave] ?? '',
      onChange: (e: React.ChangeEvent<HTMLInputElement>) => alCambiar(c.clave, e.target.value),
      fullWidth: true,
      margin: 'dense' as const,
    }
    if (c.tipo === 'select') {
      return (
        <TextField select {...comun}>
          {(c.opciones ?? []).map((o) => (
            <MenuItem key={o} value={o}>
              {o}
            </MenuItem>
          ))}
        </TextField>
      )
    }
    if (c.tipo === 'fecha') {
      // La fecha nace con el día en que se CREÓ el borrador; si se numera días
      // después, salía vieja sin que nadie lo notara (revisión de usabilidad
      // 2026-10-01). Se dice cómo saldrá y, si quedó atrás, se ofrece la de hoy.
      const v = valores[c.clave] ?? ''
      const vieja = !numerado && esAnterior(v)
      return (
        <TextField type="date" InputLabelProps={{ shrink: true }} {...comun}
          helperText={vieja
            ? <>Es del {fechaLarga(v)}, anterior a hoy. <Box component="span" role="button" sx={{ color: 'primary.main', cursor: 'pointer', fontWeight: 600 }} onClick={() => alCambiar(c.clave, hoyIso())}>Usar la de hoy</Box></>
            : v ? `Sale: ${fechaLarga(v)}` : comun.helperText}
          FormHelperTextProps={vieja ? { sx: { color: 'warning.main' } } : undefined} />
      )
    }
    // Pegar «ASUNTO: …» o «REFERENCIA: …» desde otro documento: el rótulo sobra (2026-10-10).
    const sinRotulo = (c.clave === 'asunto' || c.clave === 'referencia')
      ? { onPaste: (e: React.ClipboardEvent) => {
          const t = e.clipboardData.getData('text')
          const limpio = t.replace(/^\s*(asunto|referencia|ref\.?)\s*[:.]?\s*/i, '').replace(/\s+/g, ' ').trim()
          if (limpio !== t.trim()) { e.preventDefault(); alCambiar(c.clave, limpio) }
        } }
      : {}
    if (c.tipo === 'area') {
      return <TextField multiline minRows={1} {...comun} {...sinRotulo} />
    }
    // La institución del destinatario, del Directorio (2026-11-12, pendiente 5): se elige entre sus instituciones o se
    // escribe; elegida, guarda también su número (con un solo destinatario; viasDestinatario.ts).
    if (c.clave === 'destinatario_institucion') {
      return (
        <>
          <AutocompletadoDirectorio solo="instituciones" etiqueta={comun.label} valor={valores[c.clave] ?? ''}
            alEscribir={(v) => alCambiar(c.clave, v)}
            alElegir={(e) => { for (const [clave, valor] of cambiosAlElegirInstitucion(valores, e.ref)) alCambiar(clave, valor) }}
            sx={{ mt: 1, mb: 0.5 }} />
          {comun.helperText && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mx: 1.75, mt: -0.25 }}>{comun.helperText}</Typography>}
          {accesos}
        </>
      )
    }
    return <TextField {...comun} {...sinRotulo} />
  }

  // Retícula: los campos cortos (fecha, selects) miden 240 px. Sin envoltorio
  // comparten fila; CON envoltorio (el editor, que pone las marcas en el
  // canal derecho) cada uno va en su propia fila para que su marca quede en
  // la misma vertical que las de los campos anchos (Edison 2026-09-07).
  const render = (c: CampoEsquema) => {
    const caja =
      c.ancho === 'corto' ? <Box sx={{ width: { xs: '100%', sm: 240 }, maxWidth: '100%' }}>{campo(c)}</Box> : campo(c)
    return <Box key={c.clave}>{envolver ? envolver(c.clave, caja) : caja}</Box>
  }

  return (
    <Box>
      {largos.map(render)}
      {cortos.length > 0 &&
        (envolver ? (
          cortos.map(render)
        ) : (
          <Box sx={{ display: 'flex', gap: 2, flexWrap: 'wrap' }}>{cortos.map(render)}</Box>
        ))}
    </Box>
  )
}
