/**
 * Panel de SEGUIMIENTO del documento (pedidos de Edison 2026-09-04).
 *
 * Reúne en un solo lugar las tres cosas que responden «¿en qué va este
 * documento y quién tiene que hacer qué?»:
 *
 *  1. RUTA DEL TRÁMITE — los cuatro hitos (generado → enviado → constancia de
 *     recepción → registrado en el STD del Congreso) con el check verde cuando
 *     el proceso está completo. El registro en el STD se marca desde aquí y el
 *     servidor exige tener antes la constancia (no es solo la UI la que manda).
 *  2. RESPONSABLE — a quién se le encargó el documento, con su historial.
 *  3. OBSERVACIONES E INDICACIONES — qué hay que corregir o hacer, quién lo
 *     pidió, y el botón para darlo por atendido.
 *  4. LO QUE DIJO EN EL GRUPO DE TELEGRAM (2026-12-07) — en qué tema está su
 *     copia y desde cuándo, con «Quitar de Telegram» (saca la copia del grupo
 *     y no toca nada en Qillqa) y «Volver a enviar» (el aviso otra vez, con
 *     los datos de hoy y citando el anterior). La pieza es de Tiqsi web y la
 *     comparten las fichas de la Mesa de Partes y de la Agenda.
 *
 * Lo usan por igual el editor de la plataforma y la vista heredada: el
 * seguimiento del trámite no depende de cómo se redactó el documento.
 *
 * JERARQUÍA DE ACCIONES DE LA FICHA DEL DOCUMENTO (2026-11-14, Edison: «tenemos varios tipos de botón de forma, de
 * color, de tamaño»; la regla completa, en ../qillqa/docs/plataforma/rediseno-macos.md §Jerarquía de acciones):
 *  - Primaria, RELLENA y una sola por pantalla (Von Restorff): la acción del paso que toca, en la barra del editor
 *    («Registrar en el STD», «Firmar», «Enviar»…). En este panel nada va relleno cuando está en la ficha (compacto).
 *  - Secundaria, DELINEADA, 32 px y 13 px: lo que se hace en una región («Seguimiento completo», «Descargar»,
 *    «Copiar cuerpo», «Duplicar», «Registrar en el STD» cuando no es el paso, «Reiterar»).
 *  - Terciaria, de TEXTO, 32 px y 13 px: ajustes y lo que se usa poco («Cambiar», «Historial», «Quitar registro»,
 *    «Corregir este», «Anotar»).
 *  - Navegación: una lista de enlaces sin caja por elemento (las partes y los accesos de la columna izquierda).
 *  - Un selector (Automático, interno o externo) mide lo mismo que un botón: 32 px y 13 px.
 */
import OrigenSemana from './semana/OrigenSemana'
import { Fragment, useCallback, useContext, useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import useMediaQuery from '@mui/material/useMediaQuery'
import type { Theme } from '@mui/material/styles'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Link from '@mui/material/Link'
import Chip from '@mui/material/Chip'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Divider from '@mui/material/Divider'
import IconButton from '@mui/material/IconButton'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import RadioButtonUncheckedIcon from '@mui/icons-material/RadioButtonUnchecked'
import AssignmentIndIcon from '@mui/icons-material/AssignmentInd'
import CommentIcon from '@mui/icons-material/Comment'
import HowToRegIcon from '@mui/icons-material/HowToReg'
import AccountBalanceIcon from '@mui/icons-material/AccountBalance'
import PublicIcon from '@mui/icons-material/Public'
import { RESUMEN_ESTADO } from '../estados'
import type { Etapa } from '../flujo'
import BotonPaso from './BotonPaso'
import { RutaPasos } from './Paso'
import ResumenSeguimiento from './seguimiento/DestinosEnvio'
import VentanaSeguimiento from './seguimiento/VentanaSeguimiento'
import { ComentariosContext, MarcaObservacion, TarjetaComentario, fechaCorta, useComentarios, type Comentarios } from './ObservacionesSeccion'
import { PALETA, api, BotonAyuda, pedirTexto, rol } from '@qillqa/tiqsi'
import CopiaTelegram from '@qillqa/tiqsi/copia-telegram'
import NotasAdhesivas from '@qillqa/tiqsi/adhesivas'
import { abrirConExtension } from '../extensionMesa'
import { DialogoReiterar, detallePlazo, plazoBreve, ultima, type PlazoDoc } from './CeldaPlazo'
import { useNavigate } from 'react-router'
import { EstadoDocumento } from './EstadoDocumento'
import { Titulo } from '@qillqa/tiqsi/estilo'
import { BotonOpenProject } from './qillqasqa/piezas'
import { miId as idEnSesion } from '../sesion.ts'

// ---------------------------------------------------------------- tipos
/** Evento para abrir «Registrar en el STD» desde fuera del panel (detail = id del documento). */
export const EVENTO_REGISTRAR_STD = 'qillqa:registrar-std'

export interface Tramite {
  generado: boolean
  enviado: boolean
  constancia: boolean
  std: boolean
  recepciones: number
  recepciones_requeridas: number
  firmado: boolean
  hechos: number
  total: number
  completo: boolean
  siguiente: string
  std_numero: string
  std_fecha: string
  std_nota?: string
  /** N.º de expediente que le dio la entidad destinataria (leído del cargo o escrito). */
  expediente_entidad?: string
  /** Plazo legal de respuesta de la entidad (pegado de seguimiento): {norma, articulo, dias, desde, vence}. */
  plazo_legal?: { norma?: string; articulo?: string; dias?: number; desde?: string; vence?: string; activo?: boolean }
  /** El plazo de respuesta calculado (servicios/plazos.py, 2026-10-22), o null si no lleva. */
  plazo?: PlazoDoc | null
  puede_std?: boolean
  motivo_std?: string
  // Ruta COMPLETA del proceso (redactar → … → STD) con el avance de este
  // documento: es la que numera los botones del sistema (ver flujo.ts).
  etapas?: Etapa[]
  // 'interno' (circula por el STD, sin cargo) o 'externo' (necesita cargo de
  // recepción). `ambito_automatico` = lo dedujo el sistema, nadie lo fijó.
  ambito?: string
  ambito_automatico?: boolean
  // Hitos que cuentan para ESTE documento: los internos no llevan constancia.
  hitos_aplicables?: string[]
}

interface Asignacion {
  id: number
  responsable: string
  asignado_por: string
  /** «revisor» si se le eligió al enviar el documento a revisión; vacío, un encargo cualquiera. */
  funcion?: string
  nota: string
  creado_en: string | null
}

export interface MiembroEquipo {
  id: number
  nombre_completo: string
  rol: string
  cargo?: string
}

// Etiqueta y explicación de cada hito de la ruta del oficio. El orden es el
// del trámite real: sin el anterior, el siguiente no procede.
const HITOS: { clave: keyof Tramite; titulo: string; ayuda: string }[] = [
  {
    clave: 'generado',
    titulo: 'Generado',
    ayuda: 'El documento tiene número oficial de la entidad.',
  },
  {
    clave: 'enviado',
    titulo: 'Enviado',
    ayuda: 'Salió de la entidad hacia la entidad destinataria.',
  },
  {
    clave: 'constancia',
    titulo: 'Constancia',
    ayuda: 'Está el cargo sellado que prueba la recepción.',
  },
  {
    clave: 'std',
    titulo: 'Registrado en STD',
    ayuda:
      'Quedó registrado en el Sistema de Trámite Documentario del Congreso. ' +
      'Requiere la constancia de recepción.',
  },
]

const fecha = fechaCorta

// ------------------------------------------------------- ruta del trámite
/** Fila de cuatro hitos con el check verde. Reutilizable (bandeja y panel). */
export function RutaTramite({ t, compacto = false }: { t: Tramite; compacto?: boolean }) {
  // Un documento interno no lleva el hito del cargo de recepción.
  const aplican = HITOS.filter(
    (h) => !t.hitos_aplicables || t.hitos_aplicables.includes(h.clave),
  )
  return (
    <Stack direction="row" spacing={compacto ? 0.5 : 1.5} alignItems="center" flexWrap="wrap">
      {aplican.map((h) => {
        const hecho = Boolean(t[h.clave])
        const detalle =
          h.clave === 'constancia' && !hecho
            ? `${h.ayuda} (${t.recepciones}/${t.recepciones_requeridas})`
            : h.clave === 'std' && hecho && t.std_numero
              ? `${h.ayuda} — expediente ${t.std_numero}`
              : h.ayuda
        return (
          <Tooltip key={h.clave} title={`${h.titulo}: ${detalle}`}>
            <Stack direction="row" spacing={0.5} alignItems="center">
              {hecho ? (
                <CheckCircleIcon fontSize="small" color="success" />
              ) : (
                <RadioButtonUncheckedIcon fontSize="small" sx={{ opacity: 0.35 }} />
              )}
              {!compacto && (
                <Typography
                  variant="caption"
                  sx={{ color: hecho ? 'success.main' : 'text.disabled', fontWeight: hecho ? 600 : 400 }}
                >
                  {h.titulo}
                </Typography>
              )}
            </Stack>
          </Tooltip>
        )
      })}
    </Stack>
  )
}

/**
 * Indicador compacto para la bandeja: check verde si el trámite está
 * completo, o «n/4» con el detalle de lo que falta en el tooltip.
 */
/** Lo que falta del trámite ya firmado («Falta enviarlo», «Falta el cargo de recepción», «Falta
 * registrarlo en el STD»); vacío si no hay número o está completo. Va en la tarjeta del celular,
 * donde el tooltip del «n/4» no se ve. */
export function faltaTramite(t: Tramite): string {
  if (t.completo || !t.generado) return ''
  const breve: Partial<Record<keyof Tramite, string>> = {
    enviado: 'Falta enviarlo', constancia: 'Falta el cargo de recepción', std: 'Falta registrarlo en el STD',
  }
  const h = HITOS.find((x) => !t[x.clave] && (!t.hitos_aplicables || t.hitos_aplicables.includes(x.clave)))
  return h ? breve[h.clave] ?? '' : ''
}

export function ChipTramite({ t, onClick }: { t: Tramite; onClick?: (e: React.MouseEvent) => void }) {
  const faltan = HITOS.filter(
    (h) =>
      !t[h.clave] && (!t.hitos_aplicables || t.hitos_aplicables.includes(h.clave)),
  ).map((h) => h.titulo)
  const interno = t.ambito === 'interno'
  const titulo = t.completo
    ? interno
      ? 'Trámite completo: documento interno generado, enviado y registrado en el STD del Congreso.'
      : 'Trámite completo: generado, enviado, con constancia de recepción y registrado en el STD.'
    : `${interno ? 'Documento interno. ' : ''}Falta: ${faltan.join(', ')}.`
  return (
    <Tooltip title={titulo}>
      {t.completo ? (
        <IconButton size="small" color="success" onClick={onClick}>
          <CheckCircleIcon fontSize="small" />
        </IconButton>
      ) : (
        <Chip
          size="small"
          label={`${t.hechos}/${t.total}`}
          color={t.hechos >= 3 ? 'warning' : 'default'}
          variant={t.hechos >= 3 ? 'filled' : 'outlined'}
          onClick={onClick}
          sx={{ cursor: onClick ? 'pointer' : 'default', minWidth: 48 }}
        />
      )}
    </Tooltip>
  )
}

// ------------------------------------------------------------ el panel
/**
 * Qué significa cada pieza del seguimiento (Edison 2026-09-05: «definir claramente qué función
 * cumple cada estado»). Revisión 2026-10-12 («me abruma; no se ajusta al celular»): una línea por
 * pieza y por estado, en el «?» común (BotonAyuda: hoja inferior en el celular). El detalle de
 * cada estado sigue en el tooltip de su chip y en GUIA.md.
 */
function AyudaSeguimiento() {
  return (
    <BotonAyuda titulo="Cómo leer el seguimiento" etiqueta="Ayuda del seguimiento">
      <p><b>Ruta:</b> el orden del trámite. Relleno, el paso de ahora; check, lo hecho; punteado, opcional.</p>
      <p><b>Estado:</b> lo mueve el sistema con cada acción.</p>
      <Box sx={{ display: 'grid', gridTemplateColumns: 'auto 1fr', columnGap: 1, rowGap: 0.5, alignItems: 'center', mb: 1 }}>
        {Object.entries(RESUMEN_ESTADO).map(([k, v]) => (
          <Fragment key={k}>
            <EstadoDocumento estado={k} tamano="sm" />
            <Typography variant="caption">{v}</Typography>
          </Fragment>
        ))}
      </Box>
      <p><b>Responsable:</b> quien da el siguiente paso.</p>
      <p><b>Revisor:</b> a quien se eligió al enviar el documento a revisión; lo revisa y lo aprueba o lo observa. El responsable sigue siendo quien lo envió.</p>
      <p><b>Interno / externo:</b> el interno va por el STD; el externo necesita cargo.</p>
      <p><b>Observaciones:</b> van junto al campo; con una pendiente, el documento queda «Observado».</p>
    </BotonAyuda>
  )
}

export default function PanelSeguimiento({
  documentoId,
  tramite,
  responsable,
  estado,
  alCambiar,
  compacto = false,
  orientacion,
  sinRuta = false,
}: {
  documentoId: number
  tramite: Tramite | null
  responsable: string
  /** Estado actual del documento, para el chip de cabecera. */
  estado?: string
  alCambiar?: () => void
  /** Arriba del editor (Edison 2026-09-05: «el seguimiento en la parte
   *  superior, más accesible»): las observaciones ancladas a un campo se ven
   *  JUNTO al campo, así que aquí solo van las generales y un resumen. */
  compacto?: boolean
  /** Sin la ruta de pasos: la pantalla ya la muestra arriba (la línea de pasos de la ficha, 2026-12-13). */
  sinRuta?: boolean
  /** «Siguiente: …» bajo la ruta. Por defecto, solo fuera del editor; una
   *  pantalla cuya barra ya lleva la acción del paso lo apaga (2026-10-06). */
  orientacion?: boolean
}) {
  // En el celular, el diálogo ocupa la pantalla entera: es un formulario.
  const celular = useMediaQuery((t: Theme) => t.breakpoints.down('sm'))
  // Sirve para ofrecer «Conforme / Sigue pendiente» solo a quien escribió la observación; -1 si no hay
  // sesión legible, para que no empate con el autor de ninguna.
  const miId = idEnSesion() ?? -1
  const [t, setT] = useState<Tramite | null>(tramite)
  const [resp, setResp] = useState(responsable)
  // Comentarios: si el editor los comparte por contexto, se usan esos (una
  // sola carga para el panel y para las marcas junto a cada campo); si no
  // —bandeja, vista heredada—, este panel carga los suyos.
  const compartidos = useContext(ComentariosContext)
  const propios = useComentarios(documentoId, compartidos === null, (tipo, texto) => {
    if (tipo === 'error') setError(texto)
    else setAviso(texto)
  }, alCambiar)
  const com: Comentarios = compartidos ?? propios
  const [asignaciones, setAsignaciones] = useState<Asignacion[]>([])
  const [equipo, setEquipo] = useState<MiembroEquipo[]>([])
  const [error, setError] = useState('')
  const [aviso, setAviso] = useState('')
  // Diálogos
  const [dlgStd, setDlgStd] = useState(false)
  const [versionActuaciones, setVersionActuaciones] = useState(0)
  // El seguimiento completo, en su ventana tipo Zen (2026-11-12; antes «laboratorio», renombrado el 2026-11-14).
  const [seguimientoCompleto, setSeguimientoCompleto] = useState(false)
  // «Registrar en el STD» de «Siguiente paso» y de la barra del editor abren
  // ESTE diálogo (un solo lugar para la acción, 2026-10-06).
  useEffect(() => {
    const abrir = (e: Event) => {
      if ((e as CustomEvent<number>).detail === documentoId) setDlgStd(true)
    }
    window.addEventListener(EVENTO_REGISTRAR_STD, abrir)
    return () => window.removeEventListener(EVENTO_REGISTRAR_STD, abrir)
  }, [documentoId])
  const [stdNumero, setStdNumero] = useState('')
  const [stdFecha, setStdFecha] = useState(() => new Date().toISOString().slice(0, 10))
  const [dlgEncargo, setDlgEncargo] = useState(false)
  const [encargoA, setEncargoA] = useState<number | ''>('')
  const [encargoNota, setEncargoNota] = useState('')
  const [nuevoTexto, setNuevoTexto] = useState('')
  const [nuevoTipo, setNuevoTipo] = useState('observacion')
  const [verHistorial, setVerHistorial] = useState(false)

  const cargar = useCallback(async () => {
    try {
      const [tr, asig] = await Promise.all([
        api<Tramite>(`/api/documentos/${documentoId}/tramite`),
        api<Asignacion[]>(`/api/documentos/${documentoId}/asignaciones`),
      ])
      setT(tr)
      setAsignaciones(asig)
      setStdNumero(tr.std_numero || '')
      if (tr.std_fecha) setStdFecha(tr.std_fecha)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo cargar el seguimiento.')
    }
  }, [documentoId])

  useEffect(() => {
    void cargar()
    api<MiembroEquipo[]>('/api/documentos/equipo').then(setEquipo).catch(() => setEquipo([]))
  }, [cargar])

  useEffect(() => setResp(responsable), [responsable])
  // En calidad de qué lo tiene: la función del encargo más reciente, si es de quien figura a cargo.
  const esRevisor = Boolean(resp) && asignaciones[0]?.funcion === 'revisor' && asignaciones[0]?.responsable === resp
  // A quien se le encargó FIRMARLO (2026-12-11): su tarea «Firmar y subir el firmado» la lleva Tareas y se cierra sola.
  const esFirmante = Boolean(resp) && asignaciones[0]?.funcion === 'firmante' && asignaciones[0]?.responsable === resp
  const paraFirma = estado === 'APROBADO'
  // El flujo es DINÁMICO (Edison 2026-09-05): cuando el editor refresca el
  // trámite tras una acción (subir firmado, cambiar estado…), la ruta se
  // actualiza sola, sin recargar la página.
  useEffect(() => {
    if (tramite) setT(tramite)
  }, [tramite])

  const refrescar = () => {
    void cargar()
    void com.recargar()
    alCambiar?.()
  }

  // --- ámbito: interno o externo ---
  // Cambiarlo cambia el trámite (un interno deja de esperar cargo de
  // recepción), así que el servidor lo deja en la bitácora.
  const cambiarAmbito = async (valor: string) => {
    try {
      const r = await api<Tramite>(`/api/documentos/${documentoId}/ambito`, {
        method: 'PUT',
        body: JSON.stringify({ ambito: valor }),
      })
      setT(r)
      setAviso(
        valor === ''
          ? 'El sistema vuelve a deducir si el documento es interno o externo.'
          : valor === 'interno'
            ? 'Marcado como INTERNO: circula por el STD y no se le pedirá cargo de recepción.'
            : 'Marcado como EXTERNO: se le pedirá cargo o constancia de recepción.',
      )
      refrescar()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo cambiar el ámbito.')
    }
  }

  // --- registro en el STD ---
  const guardarStd = async () => {
    try {
      const r = await api<Tramite>(`/api/documentos/${documentoId}/std`, {
        method: 'PUT',
        body: JSON.stringify({ registrado: true, numero: stdNumero, fecha: stdFecha }),
      })
      setT(r)
      setDlgStd(false)
      setAviso('Registro en el STD guardado.')
      refrescar()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo registrar en el STD.')
    }
  }

  const quitarStd = async () => {
    try {
      const r = await api<Tramite>(`/api/documentos/${documentoId}/std`, {
        method: 'PUT',
        body: JSON.stringify({ registrado: false }),
      })
      setT(r)
      setAviso('Se retiró la marca de registro en el STD.')
      refrescar()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo actualizar el registro.')
    }
  }

  // --- encargo ---
  const guardarEncargo = async () => {
    try {
      const r = await api<{ responsable: string }>(`/api/documentos/${documentoId}/responsable`, {
        method: 'PUT',
        body: JSON.stringify({
          responsable_id: encargoA === '' ? null : encargoA,
          nota: encargoNota,
          funcion: paraFirma ? 'firmante' : '',
        }),
      })
      setResp(r.responsable)
      setDlgEncargo(false)
      setEncargoNota('')
      setAviso(r.responsable ? (paraFirma ? `${r.responsable} lo firma: ya tiene la tarea en Tareas.` : `Documento encargado a ${r.responsable}.`) : 'Se quitó el responsable.')
      void cargar()
      refrescar()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo asignar el responsable.')
    }
  }

  // --- comentarios (el hook compartido hace el POST y avisa si el estado
  // se movió solo; aquí solo se elige el texto y el tipo) ---
  const agregarComentario = async () => {
    await com.agregar(nuevoTexto, nuevoTipo, '')
    setNuevoTexto('')
    void cargar()
    alCambiar?.()
  }

  // En modo compacto, las observaciones de un campo se ven junto al campo:
  // aquí quedan las generales y un resumen de las otras.
  const pendientes = com.pendientes.filter((c) => !compacto || !c.seccion)
  // En el editor, el botón del STD sale aquí solo si NO es el paso que toca (ese
  // lo ofrece «Siguiente paso») y si ya se puede; el motivo lo explica esa tarjeta.
  const mostrarBotonStd = !compacto || (Boolean(t?.puede_std) && t?.etapas?.find((e) => e.actual)?.accion !== 'std')
  const atendidos = com.lista.filter((c) => c.resuelto && (!compacto || !c.seccion))

  return (
    <Paper sx={{ p: 2, bgcolor: compacto ? PALETA.superficieTenue : 'transparent', borderRadius: 2.5 }}>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1 }} flexWrap="wrap" useFlexGap>
        <Titulo sx={{ mb: 0 }} accion={<AyudaSeguimiento />}>
          Seguimiento del trámite
        </Titulo>
        <Box sx={{ flexGrow: 1 }} />
        <OrigenSemana documentoId={documentoId} />
        <BotonOpenProject clave={`qillqa:doc:${documentoId}`} compacto />
        {estado && <EstadoDocumento estado={estado} prefijo="Estado" />}
      </Stack>

      {error && (
        <Alert severity="error" onClose={() => setError('')} sx={{ mb: 1 }}>
          {error}
        </Alert>
      )}
      {aviso && (
        <Alert severity="success" onClose={() => setAviso('')} sx={{ mb: 1 }}>
          {aviso}
        </Alert>
      )}

      {/* --- Ruta del documento ----------------------------------------
          Los SIETE pasos del proceso con el avance real, en la misma
          numeración que llevan los botones (Edison 2026-09-05). Antes aquí
          iban solo los cuatro hitos del oficio ya numerado, que dejaban fuera
          justo los pasos donde la gente se pierde: redactar, mandar a revisar
          y firmar. Si un documento viejo no trae etapas, se cae a los cuatro
          hitos de siempre. */}
      {t && (
        <Box sx={{ mb: 1.5 }}>
          {/* Interno o externo: es lo que decide si hará falta cargo de
              recepción, así que se ve ANTES de la ruta (Edison 2026-09-05). */}
          {/* Es un dato, no un estado que se quite de un toque: va en texto tenue
              con su icono, no en pastilla (Edison 2026-11-13: a 375 px la
              pastilla se pisaba con «Estado» y el icono montaba el texto).
              `useFlexGap` da el mismo espacio a la fila que baja al envolverse. */}
          <Stack direction="row" spacing={1} useFlexGap alignItems="center" sx={{ mb: 1 }} flexWrap="wrap">
            <Tooltip
              title={
                t.ambito === 'interno'
                  ? 'Va a otra oficina del Congreso: circula por el STD y no se le pide cargo de recepción.'
                  : 'Va a una entidad de fuera del Congreso: hace falta guardar el cargo o la constancia de recepción.'
              }
            >
              <Box
                sx={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  columnGap: 0.75,
                  minWidth: 0,
                  color: 'text.secondary',
                  fontSize: 13,
                  lineHeight: 1.4,
                }}
              >
                <Box component="span" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.75 }}>
                  {t.ambito === 'interno' ? (
                    <AccountBalanceIcon sx={{ fontSize: 16, flex: '0 0 auto' }} />
                  ) : (
                    <PublicIcon sx={{ fontSize: 16, flex: '0 0 auto' }} />
                  )}
                  {t.ambito === 'interno' ? 'Documento interno' : 'Entidad externa'}
                </Box>
                {t.ambito_automatico && (
                  <Box component="span" sx={{ color: 'text.disabled', fontSize: 12 }}>
                    (deducido del destinatario)
                  </Box>
                )}
              </Box>
            </Tooltip>
            {/* Del alto y la letra de los demás controles de la ficha (32 px, 13 px; 2026-11-14): era un campo de
                formulario de 40 px y 16 px, el control más grande del panel para el ajuste menos usado. */}
            <TextField
              select
              size="small"
              value={t.ambito_automatico ? '' : (t.ambito ?? '')}
              onChange={(e) => cambiarAmbito(e.target.value)}
              inputProps={{ 'aria-label': 'Interno o externo' }}
              sx={{ width: 140, '& .MuiInputBase-root': { height: 32, fontSize: 13 }, '& .MuiSelect-select': { py: 0.5 } }}
              SelectProps={{ displayEmpty: true, MenuProps: { slotProps: { paper: { sx: { '& .MuiMenuItem-root': { fontSize: 13 } } } } } }}
            >
              <MenuItem value="">Automático</MenuItem>
              <MenuItem value="interno">Marcar interno</MenuItem>
              <MenuItem value="externo">Marcar externo</MenuItem>
            </TextField>
          </Stack>
          {t.etapas?.length ? sinRuta ? null : (
            <Box sx={{ maxWidth: 820, my: 0.5 }}>
              {/* En el editor (compacto) la orientación ya la da «Siguiente paso»:
                  aquí solo la ruta (Edison 2026-10-06: «aquí hay una duplicidad»). */}
              <RutaPasos etapas={t.etapas} orientacion={orientacion ?? !compacto} />
            </Box>
          ) : (
            <RutaTramite t={t} />
          )}
          <Stack direction="row" spacing={1} alignItems="center" sx={{ mt: 1 }} flexWrap="wrap">
            {/* La orientación («Siguiente: …») la da la propia ruta; aquí solo
                quedan las acciones del STD, que no tienen botón en otro sitio. */}
            {t.std ? (
              <>
                <Chip
                  size="small"
                  variant="outlined"
                  color="success"
                  label={`STD ${t.std_numero || 'registrado'}${t.std_fecha ? ` · ${t.std_fecha}` : ''}`}
                />
                <Button size="small" onClick={quitarStd}>
                  Quitar registro
                </Button>
              </>
            ) : !mostrarBotonStd ? null : (
              <Tooltip title={t.puede_std ? '' : t.motivo_std ?? ''}>
                <span>
                  {/* En la ficha (compacto) la acción rellena es la de la barra (el paso que toca): aquí, delineada. */}
                  <BotonPaso
                    paso={t.etapas?.find((e) => e.accion === 'std') ?? null}
                    size="small"
                    variant={compacto ? 'outlined' : 'contained'}
                    startIcon={t.etapas?.length ? undefined : <HowToRegIcon />}
                    disabled={!t.puede_std}
                    onClick={() => setDlgStd(true)}
                  >
                    Registrar en el STD
                  </BotonPaso>
                </span>
              </Tooltip>
            )}
          </Stack>
          {/* Lo de después del envío, en la ficha solo lo necesario (2026-11-14, Edison: «todo el cuadro grande debe estar
              en el laboratorio; aquí solo dejar lo necesario»): «Seguimiento completo», el expediente, el plazo en una
              línea y la última actuación. Lo demás (cada destino, las actuaciones, «Pegar seguimiento» y los ajustes del
              plazo) vive en la ventana del seguimiento completo (VentanaSeguimiento). */}
          <ResumenSeguimiento documentoId={documentoId} version={versionActuaciones} enviado={t.enviado}
            conDestinos={t.recepciones_requeridas > 0} expediente={t.expediente_entidad}
            plazo={(t.ambito !== 'interno' || t.plazo || t.plazo_legal?.activo)
              ? <PlazoSeguimiento breve documentoId={documentoId} t={t} alCambiar={(plazo, plazo_legal) => setT({ ...t, plazo, plazo_legal })} alError={setError} />
              : null}
            alAbrir={() => setSeguimientoCompleto(true)} />
          <VentanaSeguimiento abierta={seguimientoCompleto} documentoId={documentoId}
            plazo={(t.ambito !== 'interno' || t.plazo || t.plazo_legal?.activo)
              ? <PlazoSeguimiento documentoId={documentoId} t={t} alCambiar={(plazo, plazo_legal) => setT({ ...t, plazo, plazo_legal })} alError={setError} />
              : null}
            alCerrar={() => { setSeguimientoCompleto(false); setVersionActuaciones((n) => n + 1); void cargar() }} />
          {!compacto && !t.puede_std && !t.std && t.motivo_std && (
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
              {t.motivo_std}
            </Typography>
          )}
        </Box>
      )}

      <Divider sx={{ my: 1.5 }} />

      {/* --- Responsable ----------------------------------------------- */}
      <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
        <AssignmentIndIcon fontSize="small" sx={{ opacity: 0.6 }} />
        <Typography variant="body2">
          {/* Se le nombra por lo que hace (2026-12-11): «Revisor» si se le eligió al enviar a revisión. */}
          {(esRevisor || esFirmante) && asignaciones[0]?.asignado_por && <>Responsable: <b>{asignaciones[0].asignado_por}</b>{' · '}</>}
          {esRevisor ? 'Revisor' : esFirmante ? 'Lo firma' : 'Responsable'}: <b>{resp || '— sin asignar —'}</b>
        </Typography>
        <Button size="small" onClick={() => { setEncargoA(''); setDlgEncargo(true) }}>
          {paraFirma ? (esFirmante ? 'Cambiar' : 'Asignar quien firma') : resp ? 'Cambiar' : 'Encargar a…'}
        </Button>
        {asignaciones.length > 0 && (
          <Button size="small" onClick={() => setVerHistorial((v) => !v)}>
            {verHistorial ? 'Ocultar historial' : `Historial (${asignaciones.length})`}
          </Button>
        )}
      </Stack>
      {verHistorial && (
        <Box sx={{ mt: 1, pl: 3 }}>
          {asignaciones.map((a) => (
            <Typography key={a.id} variant="caption" sx={{ display: 'block', color: 'text.secondary' }}>
              {fecha(a.creado_en)} · <b>{a.responsable}</b>{a.funcion === 'revisor' ? ', como revisor' : a.funcion === 'firmante' ? ', para firmar' : ''} ({a.funcion === 'revisor' ? 'lo eligió' : 'asignó'} {a.asignado_por})
              {a.nota ? ` — ${a.nota}` : ''}
            </Typography>
          ))}
        </Box>
      )}

      {/* Las notas adhesivas del documento (2026-12-13): apuntes de cada quien o compartidos, que no tocan el texto ni el
          trámite. Van en el seguimiento, así las ven el editor, la vista heredada y el panel de la bandeja; las guarda
          el anfitrión y, sin él, no aparecen. */}
      <NotasAdhesivas entidad={`doc:${documentoId}`} sx={{ mt: 1.5 }} />

      {/* Lo que el documento dice en el GRUPO DE TELEGRAM, gobernado desde la ficha (2026-12-07): en qué tema está su
          copia y desde cuándo, quitarla del grupo (sin tocar nada en Qillqa) y volver a enviar el aviso con los datos
          de hoy, citando el anterior. Va en el seguimiento porque responde «¿qué dijimos de esto y dónde?», y lo ven
          por igual el editor y la vista heredada. */}
      <Divider sx={{ my: 1.5 }} />
      <CopiaTelegram base={`/api/documentos/${documentoId}`} que="el aviso del documento"
                     puedeEscribir={rol() !== 'invitado'} alCambiar={alCambiar} />

      {compacto && (
        <>
          {/* En el editor las observaciones van JUNTO a cada campo o sección (Edison 2026-09-05: «esa
              sección debemos eliminarla»). Ya no va aquí el aviso de «hay N pendientes… con el icono
              dorado» —repetía lo que cada marca dice sola— ni las generales en fila, que volvían a pegar
              observaciones al hilo de la página (Edison, 2026-11-28: «esto ya no es necesario»; «deben
              estar a la derecha como los demás»). Las generales se leen en SU marca, flotando al costado. */}
          {pendientes.length > 0 && (
            <>
              <Divider sx={{ my: 1.5 }} />
              <Stack direction="row" spacing={1} alignItems="center">
                <Typography variant="body2" color="text.secondary" sx={{ flex: 1 }}>
                  {pendientes.length === 1
                    ? '1 observación sobre todo el documento'
                    : `${pendientes.length} observaciones sobre todo el documento`}
                </Typography>
                <MarcaObservacion seccion="" />
              </Stack>
            </>
          )}
        </>
      )}

      {!compacto && <Divider sx={{ my: 1.5 }} />}

      {/* --- Observaciones e indicaciones (bandeja y vista heredada) ------ */}
      {!compacto && (<>
      <Stack direction="row" spacing={1} alignItems="center" sx={{ mb: 1 }}>
        <CommentIcon fontSize="small" sx={{ opacity: 0.6 }} />
        <Typography variant="body2" sx={{ fontWeight: 600 }}>
          Observaciones e indicaciones
        </Typography>
        {pendientes.length > 0 && (
          <Chip size="small" color="warning" label={`${pendientes.length} pendiente(s)`} />
        )}
      </Stack>

      {pendientes.length === 0 && atendidos.length === 0 && (
        <Typography variant="caption" color="text.secondary">
          Sin comentarios. Escriba aquí lo que debe corregirse o el trabajo encargado.
        </Typography>
      )}

      {pendientes.map((c) => (
        <TarjetaComentario key={c.id} c={c} conSeccion alLevantar={(x) => void com.levantar(x)} />
      ))}

      {atendidos.map((c) => (
        <Box key={c.id} sx={{ mb: 0.75, pl: 1, borderLeft: '1px solid', borderColor: 'divider' }}>
          <Typography variant="body2" sx={{ textDecoration: 'line-through', opacity: 0.65 }}>
            {c.texto}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {/* Un punto del tono (salvia = conforme, arena = pendiente de conformidad) en vez de la franja. */}
            <Box component="span" sx={{ display: 'inline-block', width: 7, height: 7, borderRadius: '50%', mr: 0.75, verticalAlign: 'middle', bgcolor: c.conformidad === 'conforme' ? PALETA.exito : PALETA.aviso }} />
            {c.tipo_nombre}
            {c.seccion ? ` sobre «${c.seccion_nombre}»` : ''} de {c.autor} · subsanada por {c.resuelto_por || '—'} {fecha(c.resuelto_en)}
            {c.respuesta ? ` — ${c.respuesta}` : ''}
            {c.conformidad === 'conforme' ? ' · conforme' : ' · pendiente de conformidad'}
          </Typography>
          {c.tipo === 'observacion' && !c.conformidad && c.usuario_id === miId && (
            <Stack direction="row" spacing={1} sx={{ mt: 0.5 }}>
              <Button size="small" variant="outlined" onClick={() => void com.conformidad(c, 'conforme')}>
                Conforme
              </Button>
              <Button size="small" color="warning" onClick={() => void com.conformidad(c, 'pendiente')}>
                Sigue pendiente
              </Button>
            </Stack>
          )}
        </Box>
      ))}

      <Stack direction="row" spacing={1} sx={{ mt: 1.5 }} alignItems="flex-start">
        <TextField
          select
          size="small"
          value={nuevoTipo}
          onChange={(e) => setNuevoTipo(e.target.value)}
          sx={{ width: 150 }}
        >
          <MenuItem value="observacion">Observación</MenuItem>
          <MenuItem value="indicacion">Indicación</MenuItem>
          <MenuItem value="nota">Nota</MenuItem>
        </TextField>
        <TextField
          size="small"
          fullWidth
          multiline
          minRows={1}
          placeholder="¿Qué se debe corregir o hacer?"
          value={nuevoTexto}
          onChange={(e) => setNuevoTexto(e.target.value)}
        />
        <Button variant="outlined" onClick={() => void agregarComentario()} sx={{ whiteSpace: 'nowrap' }}>
          Agregar
        </Button>
      </Stack>
      </>)}

      {/* --- Diálogo: registrar en el STD ------------------------------ */}
      <Dialog open={dlgStd} onClose={() => setDlgStd(false)} fullWidth maxWidth="xs" fullScreen={celular}>
        <DialogTitle>Registrar en el STD del Congreso</DialogTitle>
        <DialogContent>
          {/* Autocompletar el STD (2026-10-22, Edison: «que nuestro sistema, a través de la extensión, tenga la
              capacidad de autocompletar esos formularios»): se abre el STD y la extensión llena tipo, número,
              fecha, asunto, folios, referencia y motivo de «Registro Documento Enviado». */}
          <Button fullWidth variant="outlined" sx={{ mb: 2 }} onClick={() => {
            void api<{ url: string }>('/api/ajustes/std-url').then((r) => {
              if (!r.url) { setError('Falta el enlace del STD: el administrador lo fija en Administración.'); return }
              void abrirConExtension(documentoId, 'std', r.url).then((x) => setAviso(x.extension
                ? 'STD abierto: en «Documentos enviados › Nuevo documento», pulse «Autocompletar el STD» en el panel de Qillqa.'
                : 'STD abierto. Instale la extensión de Qillqa para autocompletarlo.'))
            }).catch(() => setError('No se pudo leer el enlace del STD.'))
          }}>
            Abrir el STD y autocompletar
          </Button>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            Al grabarlo, el STD da un registro único: anótelo aquí.
          </Typography>
          <TextField
            autoFocus
            fullWidth
            size="small"
            label="N.º de expediente STD"
            value={stdNumero}
            onChange={(e) => setStdNumero(e.target.value)}
            sx={{ mb: 2 }}
          />
          <TextField
            fullWidth
            size="small"
            type="date"
            label="Fecha de registro"
            InputLabelProps={{ shrink: true }}
            value={stdFecha}
            onChange={(e) => setStdFecha(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDlgStd(false)}>Cancelar</Button>
          <Button variant="contained" onClick={guardarStd}>
            Guardar
          </Button>
        </DialogActions>
      </Dialog>

      {/* --- Diálogo: encargar el documento ---------------------------- */}
      <Dialog open={dlgEncargo} onClose={() => setDlgEncargo(false)} fullWidth maxWidth="xs" fullScreen={celular}>
        <DialogTitle>{paraFirma ? 'Asignar quien firma' : 'Encargar el documento'}</DialogTitle>
        <DialogContent>
          <TextField
            select
            fullWidth
            size="small"
            label={paraFirma ? 'Quien firma' : 'Responsable'}
            helperText={paraFirma ? 'Tendrá la tarea «Firmar y subir el firmado» en Tareas; se cierra sola cuando suba el firmado.' : undefined}
            value={encargoA}
            onChange={(e) => setEncargoA(e.target.value === '' ? '' : Number(e.target.value))}
            sx={{ mt: 1, mb: 2 }}
          >
            <MenuItem value="">— sin responsable —</MenuItem>
            {equipo.map((m) => (
              <MenuItem key={m.id} value={m.id}>
                {m.nombre_completo} ({m.cargo || m.rol})
              </MenuItem>
            ))}
          </TextField>
          <TextField
            fullWidth
            size="small"
            multiline
            minRows={3}
            label="Indicación del trabajo (opcional)"
            placeholder="Qué debe hacer la persona encargada"
            value={encargoNota}
            onChange={(e) => setEncargoNota(e.target.value)}
          />
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDlgEncargo(false)}>Cancelar</Button>
          <Button variant="contained" onClick={guardarEncargo}>
            {paraFirma ? 'Asignar' : 'Encargar'}
          </Button>
        </DialogActions>
      </Dialog>
    </Paper>
  )
}

/** El plazo de respuesta en el seguimiento: la línea que lo explica, «Reiterar» si venció y, a mano, activarlo o
 *  apagarlo (2026-10-22, Edison: «identificar automáticamente y también activar manualmente»). Desde el 2026-10-26 se
 *  ve también ANTES de enviar (Edison: «¿en qué momento lo activo manualmente?»): se activa desde el borrador y corre
 *  desde la fecha del cargo; «Días» cambia los días hábiles. */
function PlazoSeguimiento({ documentoId, t, alCambiar, alError, breve = false }: {
  documentoId: number | string
  t: Tramite
  /** En la ficha (2026-11-14): solo la línea y, si venció, «Reiterar»; activar, apagar, los días y la regla van en la
   *  ventana del seguimiento completo. */
  breve?: boolean
  alCambiar: (plazo: PlazoDoc | null, plazoLegal: Tramite['plazo_legal']) => void
  alError: (texto: string) => void
}) {
  const navegar = useNavigate()
  const p = t.plazo
  const [reiterando, setReiterando] = useState(false)
  const poner = async (activo: boolean | null, dias: number | null = t.plazo_legal?.dias ?? null) => {
    try {
      const r = await api<{ plazo: PlazoDoc | null; plazo_legal: Tramite['plazo_legal'] }>(`/api/documentos/${documentoId}/plazo`, {
        method: 'PUT', body: JSON.stringify({ activo, dias }),
      })
      alCambiar(r.plazo, r.plazo_legal)
    } catch (err) {
      alError(err instanceof Error ? err.message : 'No se pudo cambiar el plazo.')
    }
  }
  const color = p?.situacion === 'vencido' ? PALETA.error : p?.situacion === 'por_vencer' ? PALETA.aviso : 'text.secondary'
  const manual = t.plazo_legal?.activo
  const dias = t.plazo_legal?.dias ?? p?.dias
  const cambiarDias = async () => {
    const r = await pedirTexto('Días hábiles para responder (por defecto, 15):', { inicial: String(dias ?? 15), etiqueta: 'Días hábiles', aceptar: 'Guardar' })
    const n = Number((r ?? '').trim())
    if (r === null) return
    if (!Number.isInteger(n) || n < 1 || n > 120) return alError('Escriba un número de días entre 1 y 120.')
    await poner(manual === false ? null : manual ?? (p ? null : true), n)
  }
  return (
    <Box sx={{ mt: breve ? 0 : 0.75, display: 'flex', alignItems: 'center', gap: 0.75, flexWrap: 'wrap' }}>
      {p ? (
        <Typography variant={breve ? 'caption' : 'body2'} title={breve ? detallePlazo(p) : undefined} sx={{ color, flex: '1 1 260px', minWidth: 0 }}>
          Plazo de respuesta: {breve ? plazoBreve(p) : detallePlazo(p)}
        </Typography>
      ) : (
        <Typography variant={breve ? 'caption' : 'body2'} color="text.secondary" sx={{ flex: breve ? '1 1 auto' : '1 1 260px', minWidth: 0 }}>
          {manual === false
            ? 'Sin plazo de respuesta (apagado a mano).'
            : manual
              ? `Plazo activado a mano: ${dias ?? 15} días hábiles desde que la entidad lo reciba (la fecha del cargo).`
              : t.enviado
                ? `Sin plazo de respuesta: el documento no pide nada.${breve ? '' : ' Actívelo si espera respuesta.'}`
                : `Plazo de respuesta: se activa solo al enviarlo si el documento pide algo${breve ? '.' : '; puede activarlo ya.'}`}
          {/* En la ficha, «Activar plazo» sigue a la frase como un enlace (Edison 2026-11-17: el botón suelto, debajo y
              a la derecha, junto a «Seguimiento completo», se veía desordenado). */}
          {breve && manual == null && !t.enviado && (
            <>
              {' '}
              <Link component="button" type="button" underline="hover" onClick={() => void poner(true)}
                sx={{ font: 'inherit', fontWeight: 600, color: 'text.primary', verticalAlign: 'baseline' }}>
                Activar plazo
              </Link>
            </>
          )}
        </Typography>
      )}
      {/* Reiterar, delineado: la acción rellena de la pantalla es la del paso (2026-11-14). */}
      {p && (p.situacion === 'vencido' || p.situacion === 'por_vencer') && !p.reiterado && (
        <Button size="small" variant="outlined" color={p.situacion === 'vencido' ? 'error' : 'inherit'} onClick={() => setReiterando(true)}>Reiterar</Button>
      )}
      {p?.reiterado && ultima(p)?.id && (
        <Button size="small" data-ruta={`/documentos/${ultima(p)!.id}`} onClick={() => navegar(`/documentos/${ultima(p)!.id}`)}>Ver la reiteración</Button>
      )}
      {!breve && (p
        ? <Button size="small" color="inherit" sx={{ color: 'text.secondary' }} onClick={() => void poner(false)}>Apagar plazo</Button>
        : <Button size="small" onClick={() => void poner(true)}>Activar plazo</Button>)}
      {/* Antes de enviar, la única decisión del plazo a la vista también en la ficha (revisión del 2026-11-14): activarlo
          si se espera respuesta; apagarlo, los días y la regla, en el seguimiento completo. */}
      {!breve && (p || manual) && <Button size="small" color="inherit" sx={{ color: 'text.secondary' }} onClick={() => void cambiarDias()}>Días ({dias ?? 15})</Button>}
      {!breve && manual !== undefined && manual !== null && (
        <Button size="small" color="inherit" sx={{ color: 'text.secondary' }} onClick={() => void poner(null, null)}>Según la regla</Button>
      )}
      <DialogoReiterar documentoId={reiterando ? Number(documentoId) : null} alCerrar={() => setReiterando(false)}
        alCreado={(id) => { setReiterando(false); navegar(`/documentos/${id}`) }} />
    </Box>
  )
}
