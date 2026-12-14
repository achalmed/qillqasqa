/**
 * UNA SECCIÓN del Formato Word (2026-10-19): un documento real del sistema como página simulada.
 *
 * Arriba, una franja con «Oficio 2 de 3», el estado y el número; en la hoja, los campos del formulario
 * escritos en su sitio (lugar y fecha, «Señor:», nombre, cargo, institución, ASUNTO, REFERENCIA…) como
 * texto editable en línea, el cuerpo con el mismo editor TipTap del formulario (`extensionesDocumento`)
 * y, al cierre, «Atentamente,», Adj., c.c. e iniciales. El guardado es el de siempre: `PUT
 * /api/documentos/{id}` con `version_base` (409 → lo escrito queda apartado para «Cargar mis cambios»
 * del formulario, y se recarga lo vigente); sin servidor, se encola (`sinconexion.encolar`). Solo se
 * edita un borrador sin número y sin firma en curso: lo numerado se ve y se tramita en el formulario.
 */
import { rotuloQuienLoVe } from '../../quienLoVe'
import { miId } from '../../sesion.ts'
import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { EditorContent, type Editor } from '@tiptap/react'
import { NodeSelection, type Transaction } from '@tiptap/pm/state'
import { ySyncPluginKey } from '@tiptap/y-tiptap'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import IconButton from '@mui/material/IconButton'
import InputBase from '@mui/material/InputBase'
import MenuItem from '@mui/material/MenuItem'
import Select from '@mui/material/Select'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import CloseIcon from '@mui/icons-material/Close'
import OpenInNewIcon from '@mui/icons-material/OpenInNew'
import PersonOutlineIcon from '@mui/icons-material/PersonOutline'
import { COLOR_ESTADO } from '../../estados'
import { extensionesDocumento } from '../../extensiones/esquema'
import { EVENTO_ABRIR_NOTA } from '../../extensiones/NotaAlPie'
import type { CampoEsquema } from '../FormularioCampos'
import PaginaWord, { estilosHoja } from './PaginaWord'
import { useEditorWord } from './useEditorWord'
import { BarraTablaVinculada, useTablasVinculadas } from '../TablaVinculada'
import { crearControl, type ControlReferencias } from '../../extensiones/AutocompletarReferencias'
import CampoTratamiento from '../CampoTratamiento'
import { alCambiarDocumentos, avisarCambioDocumentos } from '../../canalDocumentos'
import { disposicion, editableEnWord, etiquetaCorta, fechaLarga, rotuloSeccion, type DisposicionPagina } from './modelo'
import type { NotaResumen, SeccionResumen } from './PanelEstructura'
import { api, ErrorApi, esSinServidor, PALETA } from '@qillqa/tiqsi'
import { SE_GUARDARA, avisoBreve, encolar } from '../qillqasqa/apoyo'
import { guardarApartado } from '../qillqasqa/apartados'
import { cambiaronGuardados, traerGuardados } from '../../datosFormulario'
import { BotonEtiquetas, MenuEtiquetasDocumento, PestanasDocumento } from '../Etiquetas'
import { autosVisibles, type EtiquetaAuto } from '../../etiquetas'

const AUTO_MS = 4000
// Una lectura del editor espera al servidor; la copia «lo último visto» solo si no hay conexión (2026-10-29: a los
// 6 s la web devolvía la copia, con los datos de antes, y la sección los mostraba como vigentes).
const ESPERA_LECTURA_MS = 45_000

interface DocumentoWord {
  colaboracion?: boolean
  generacion?: number
  /** Quién tocó el contenido por última vez y cuándo; el nombre llega vacío al invitado. */
  ultima_edicion?: { por: string; en: string }
  /** Genera el oficial: todo el equipo menos el invitado (2026-11-14). */
  puede_numerar?: boolean
  id: number
  tipo: string
  tipo_nombre: string
  numero: number | null
  numero_completo: string
  estado: string
  campos: Record<string, string>
  cuerpo: object
  esquema_campos: CampoEsquema[]
  version: number
  origen?: string
  firma_en_curso?: boolean
  borrador?: { campos?: Record<string, string>; cuerpo?: object } | null
  /** Solo lo ven su autor y su responsable (2026-10-29). */
  privado?: boolean
  privado_con?: number[]
  /** Sus etiquetas, ids del catálogo (2026-10-29). */
  etiquetas?: number[]
  /** Las automáticas, con `apagada` si este documento las apagó. */
  etiquetas_auto?: EtiquetaAuto[]
}

export interface ManejadorSeccion {
  guardar: () => Promise<boolean>
  /** Vuelve a leer el documento del servidor (tras restaurar una versión). */
  recargar: () => Promise<unknown>
  editor: Editor | null
  irANota: (pos: number) => void
  desplazar: () => void
  sucio: boolean
  /** Cambia un campo del documento (la barra del Formato Word: tamaño de letra, interlineado). */
  ponerCampo?: (clave: string, valor: string) => void
  /** Abre el historial o las versiones de la sección (la barra y el menú Archivo). */
  abrirHistorial?: () => void
}

/** Lo que una sección recién creada trae del pegado de un prompt (fase 4): se aplica al cargar. */
export interface ContenidoInicial { campos: Record<string, string>; cuerpoHtml: string | null }

function notasDe(editor: Editor | null): NotaResumen[] {
  const salida: NotaResumen[] = []
  editor?.state.doc.descendants((n, pos) => {
    if (n.type.name === 'footnote') salida.push({ pos, texto: String(n.attrs.texto ?? '') })
    return true
  })
  return salida
}

const SeccionWord = forwardRef<ManejadorSeccion, {
  id: number
  /** A cargo de quién está o quién lo procesó; `ajeno`, si es de otra persona (2026-10-27). */
  persona?: string
  ajeno?: boolean
  indice: number
  total: number
  /** Ancho de la hoja en píxeles (la página se adapta al contenedor; los márgenes van en proporción). */
  anchoHoja: number
  activo: boolean
  inicial?: ContenidoInicial
  alActivar: (id: number) => void
  /** El editor de esta sección, cuando existe (la barra de formato de arriba lo usa). */
  alEditor: (id: number, editor: Editor | null, control?: ControlReferencias) => void
  alCambio: (r: SeccionResumen, notas: NotaResumen[]) => void
  alQuitar: (id: number) => void
  /** Abre el historial y las versiones del documento (CajonActividad, el mismo del formulario). */
  alHistorial?: (id: number) => void
  alAviso: (tipo: 'success' | 'info' | 'warning' | 'error', texto: string) => void
}>(function SeccionWord({ id, persona, ajeno, indice, total, anchoHoja, activo, inicial, alActivar, alEditor, alCambio, alQuitar, alHistorial, alAviso }, ref) {
  const navegar = useNavigate()
  const [doc, setDoc] = useState<DocumentoWord | null>(null)
  const [campos, setCampos] = useState<Record<string, string>>({})
  const [sucio, setSucio] = useState(false)
  const [guardando, setGuardando] = useState(false)
  const [error, setError] = useState('')
  // Las etiquetas: pestañas de color al borde derecho de la hoja y el menú para ponerlas (2026-10-29).
  const [anclaEtiquetas, setAnclaEtiquetas] = useState<HTMLElement | null>(null)
  const baseRef = useRef(0)
  // Los datos GUARDADOS sobre los que se edita (2026-10-29): viajan como `campos_base` y el servidor aplica solo lo
  // que cambió desde ahí; lo que guardan otros entra en lo no tocado (datosFormulario.ts).
  const camposBaseRef = useRef<Record<string, string>>({})
  // Cada cambio de la persona suma uno: un guardado solo deja «Guardado» si nada cambió mientras viajaba.
  const cambiosRef = useRef(0)
  // Un guardado a la vez: «Formulario» mientras viajaba el automático mandaba otro con la misma base (en turnos, un
  // 409 falso que apartaba lo escrito).
  const enCursoRef = useRef<Promise<boolean> | null>(null)
  // De qué editor y versión es el cuerpo que hay en pantalla: el propio guardado no lo vuelve a cargar (borraba lo
  // escrito mientras viajaba).
  const cargadoRef = useRef<{ editor: Editor | null; version: number }>({ editor: null, version: -1 })
  const sucioRef = useRef(false)
  const camposRef = useRef(campos)
  camposRef.current = campos
  const temporizador = useRef<number | null>(null)
  const inicialRef = useRef<ContenidoInicial | undefined>(inicial)
  const contenedor = useRef<HTMLDivElement | null>(null)

  // Local o en edición simultánea, según el documento (como el formulario: `doc:<id>:<generación>`).
  const cargarRef = useRef<() => Promise<unknown>>(async () => undefined)
  const controlReferencias = useMemo(crearControl, [])
  const { editor, enVivo, proveedor } = useEditorWord({
    extensiones: extensionesDocumento,
    nombreCompartido: doc?.colaboracion ? `doc:${id}:${doc.generacion ?? 0}` : null,
    control: controlReferencias,
    alRecargar: () => void cargarRef.current(),
    alFallar: () => alAviso('warning', `${doc?.tipo_nombre ?? 'Documento'} ${indice + 1}: la edición simultánea no responde; abra el formulario para seguir por turnos.`),
  })
  const enVivoRef = useRef(enVivo)
  enVivoRef.current = enVivo
  const proveedorRef = useRef(proveedor)
  proveedorRef.current = proveedor
  useEffect(() => { alEditor(id, editor, controlReferencias); return () => alEditor(id, null) }, [editor, id, alEditor, controlReferencias])
  // Las tablas que salen de un consolidado se ponen al día solas (2026-11-12; componentes/TablaVinculada.tsx).
  useTablasVinculadas(editor, `doc:${id}`, proveedor)

  const marcarSucio = useCallback(() => {
    cambiosRef.current += 1
    sucioRef.current = true
    setSucio(true)
    if (temporizador.current) window.clearTimeout(temporizador.current)
    temporizador.current = window.setTimeout(() => void guardarRef.current(true), AUTO_MS)
  }, [])

  // Cargar el documento y ponerlo en el editor (sin entrar al historial de deshacer).
  const cargar = useCallback(async () => {
    const d = await api<DocumentoWord>(`/api/documentos/${id}`, { signal: AbortSignal.timeout(ESPERA_LECTURA_MS) })
    baseRef.current = d.version
    camposBaseRef.current = d.campos ?? {}
    setDoc(d)
    // Los campos, siempre los GUARDADOS (2026-10-27): el texto compartido solo lleva el cuerpo.
    setCampos({ ...d.campos })
    return d
  }, [id])
  // Con cambios propios y en vivo, lo que guardaron otros entra en los datos no tocados aquí; el cuerpo llega por Yjs
  // (2026-10-29). Por turnos manda el 409 de siempre al guardar.
  const traerDeOtros = useCallback(async () => {
    const d = await api<DocumentoWord>(`/api/documentos/${id}`, { signal: AbortSignal.timeout(ESPERA_LECTURA_MS) })
    if (!sucioRef.current) return cargar()
    if (!enVivoRef.current) return d
    const base = camposBaseRef.current
    if (d.campos && cambiaronGuardados(base, d.campos)) {
      camposBaseRef.current = d.campos
      camposRef.current = traerGuardados(camposRef.current, base, d.campos)
      setCampos((c) => traerGuardados(c, base, d.campos))
    }
    return d
  }, [id, cargar])
  const traerRef = useRef(traerDeOtros)
  traerRef.current = traerDeOtros
  useEffect(() => {
    let vivo = true
    cargar().catch((e) => {
      if (!vivo) return
      // El documento ya no existe (lo borraron desde la bandeja u otra cuenta): la sección se retira del
      // espacio sin aviso, en vez de quedar en «Cargando…» con «El documento no existe» (2026-10-19).
      if (e instanceof ErrorApi && e.estado === 404) { alQuitar(id); return }
      setError(e instanceof Error ? e.message : 'No se pudo cargar.')
    })
    return () => { vivo = false }
  }, [cargar, alQuitar, id])
  cargarRef.current = cargar
  // Lo guardado en otra pestaña (el formulario) o mientras esta estaba en segundo plano se trae solo, si aquí no
  // hay nada sin guardar (2026-10-27: los dos modos, siempre iguales). Con cambios propios manda el 409 de siempre.
  useEffect(() => {
    const refrescar = () => { if (!enCursoRef.current) void traerRef.current().catch(() => {}) }
    const alVolver = () => { if (document.visibilityState === 'visible') refrescar() }
    const dejar = alCambiarDocumentos(refrescar)
    document.addEventListener('visibilitychange', alVolver)
    return () => { dejar(); document.removeEventListener('visibilitychange', alVolver) }
  }, [])
  useEffect(() => {
    if (!editor || !doc) return
    const yaEsta = cargadoRef.current.editor === editor && cargadoRef.current.version === doc.version
    if (!enVivo && !yaEsta) {
      const cuerpo = doc.borrador?.cuerpo ?? doc.cuerpo
      editor.chain().command(({ tr }) => { tr.setMeta('addToHistory', false); return true }).setContent(cuerpo, { emitUpdate: false }).run()
    }
    cargadoRef.current = { editor, version: doc.version }
    editor.setEditable(editableEnWord(doc), false)
    // Lo pegado de un prompt (fase 4) entra una vez, ya sobre el documento creado, y se guarda solo.
    const ini = inicialRef.current
    if (ini) {
      inicialRef.current = undefined
      setCampos((c) => ({ ...c, ...ini.campos }))
      if (ini.cuerpoHtml) editor.commands.setContent(ini.cuerpoHtml, { emitUpdate: false })
      marcarSucio()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editor, doc?.id, doc?.version, enVivo])

  // Cada tecleo del cuerpo: cambios sin guardar y el guardado automático.
  useEffect(() => {
    if (!editor) return
    // Lo que llega del texto compartido (Yjs) no es un cambio de esta persona: no ensucia ni guarda.
    const alCambiar = ({ transaction }: { transaction: Transaction }) => { if (!transaction.getMeta(ySyncPluginKey)) marcarSucio() }
    const alEnfocar = () => alActivar(id)
    editor.on('update', alCambiar)
    editor.on('focus', alEnfocar)
    return () => { editor.off('update', alCambiar); editor.off('focus', alEnfocar) }
  }, [editor, id, alActivar, marcarSucio])

  const guardarRef = useRef<(auto?: boolean, saliendo?: boolean) => Promise<boolean>>(async () => false)
  const guardar = useCallback(async (auto = false, saliendo = false): Promise<boolean> => {
    // Si ya viaja uno, se espera: este sale después, con la versión que aquel deje.
    while (enCursoRef.current) await enCursoRef.current.catch(() => false)
    if (!doc || !editor || !editableEnWord(doc) || !sucioRef.current) return true
    if (temporizador.current) window.clearTimeout(temporizador.current)
    // En vivo, el cuerpo llega por el texto compartido un instante después de abrir. Guardar antes enviaba el editor
    // aún VACÍO y borraba el documento (2026-11-10: el borrador 479, recién creado con 27 CUI, quedó en blanco porque el
    // formato marcó cambios al abrirlo). Se espera a la primera sincronía y se vuelve a intentar.
    if (enVivoRef.current && proveedorRef.current && !proveedorRef.current.synced) {
      temporizador.current = window.setTimeout(() => void guardarRef.current(auto, saliendo), 1000)
      return false
    }
    const cambios = cambiosRef.current
    const datos = { campos: camposRef.current, campos_base: camposBaseRef.current, cuerpo: editor.getJSON(), version_base: baseRef.current, confirmar_anulacion: false, auto, generacion: enVivoRef.current ? doc.generacion : undefined }
    setGuardando(true)
    const envio = (async (): Promise<boolean> => { try {
      const cuerpo = JSON.stringify(datos)
      // Al salir, `keepalive` deja terminar la petición aunque la página se descargue (hasta 64 KB: lo más largo
      // sale como una petición común, que el navegador suele completar al pasar a segundo plano).
      const r = await api<{ version: number; estado: string; campos?: Record<string, string> }>(`/api/documentos/${id}`, { method: 'PUT', body: cuerpo, keepalive: saliendo && cuerpo.length < 60000 })
      baseRef.current = r.version
      // Lo guardado (fusionado con lo de otros y normalizado) es la nueva base; entra en lo que no se tocó desde el
      // envío. Lo escrito mientras viajaba sigue pendiente y sale en el próximo guardado.
      const guardados = r.campos ?? datos.campos
      camposBaseRef.current = guardados
      camposRef.current = traerGuardados(camposRef.current, datos.campos, guardados)
      setCampos((c) => traerGuardados(c, datos.campos, guardados))
      if (cambiosRef.current === cambios) {
        sucioRef.current = false
        setSucio(false)
      } else {
        temporizador.current = window.setTimeout(() => void guardarRef.current(true), AUTO_MS)
      }
      avisarCambioDocumentos()
      cargadoRef.current = { editor, version: r.version }
      // La última edición es la de esta cuenta, ahora (el servidor dice lo mismo en el próximo GET).
      const ultima = { por: localStorage.getItem('qillqa_nombre') ?? '', en: new Date().toISOString() }
      setDoc((d) => (d ? { ...d, version: r.version, estado: r.estado, campos: guardados, cuerpo: datos.cuerpo, ultima_edicion: ultima } : d))
      setError('')
      return true
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 409 && (e.detalle as { codigo?: string } | undefined)?.codigo === 'documento_modificado') {
        // Otra persona guardó antes: lo de aquí se aparta (nunca se pierde) y se muestra lo vigente.
        try { guardarApartado(id, { campos: datos.campos, cuerpo: datos.cuerpo, version_base: datos.version_base, apartado_en: Date.now() }) } catch { /* sin sitio */ }
        sucioRef.current = false
        setSucio(false)
        await cargar().catch(() => {})
        alAviso('warning', `${doc.tipo_nombre} ${indice + 1}: otra persona guardó antes; se cargó su versión y lo suyo quedó apartado («Cargar mis cambios» en el formulario).`)
        return false
      }
      if (esSinServidor(e)) {
        encolar(`/api/documentos/${id}`, JSON.stringify(datos), doc.numero_completo || 'Borrador')
        sucioRef.current = false
        setSucio(false)
        if (!auto) avisoBreve(SE_GUARDARA)
        return true
      }
      setError(e instanceof Error ? e.message : 'No se pudo guardar.')
      return false
    } finally {
      setGuardando(false)
    } })()
    enCursoRef.current = envio
    try {
      return await envio
    } finally {
      if (enCursoRef.current === envio) enCursoRef.current = null
    }
  }, [doc, editor, id, indice, cargar, alAviso])
  guardarRef.current = guardar

  // Al salir con cambios: un último guardado (como el formulario con un borrador sin número).
  useEffect(() => () => { if (sucioRef.current) void guardarRef.current(true, true) }, [])
  // Al cerrar o recargar la pestaña, o al pasar a segundo plano (el celular la suspende), lo pendiente se guarda
  // ya, sin esperar los 4 s (2026-10-22, Edison: «entro, edito, salgo y no se había guardado como borrador»).
  useEffect(() => {
    const alSalir = () => { if (sucioRef.current) void guardarRef.current(true, true) }
    const alCambiarVista = () => { if (document.visibilityState === 'hidden') alSalir() }
    window.addEventListener('pagehide', alSalir)
    document.addEventListener('visibilitychange', alCambiarVista)
    return () => { window.removeEventListener('pagehide', alSalir); document.removeEventListener('visibilitychange', alCambiarVista) }
  }, [])

  // Lo que el panel de estructura muestra de esta sección.
  useEffect(() => {
    alCambio({ id, tipoNombre: doc?.tipo_nombre ?? '', campos, estado: doc?.estado ?? '', numero: doc?.numero ?? null, sucio, cargando: !doc, ultimaEdicion: doc?.ultima_edicion, puedeNumerar: doc?.puede_numerar ?? localStorage.getItem('qillqa_rol') !== 'invitado' }, notasDe(editor))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [doc?.tipo_nombre, doc?.estado, doc?.numero, doc?.ultima_edicion?.en, doc?.puede_numerar, campos.asunto, campos.destinatario_nombre, campos.fmt_tamano, campos.fmt_interlineado, sucio, doc === null])
  useEffect(() => {
    if (!editor) return
    // Lo que llega de Yjs (la sincronía al abrir, el tecleo de otra persona) refresca las notas sin ensuciar.
    const alCambiar = ({ transaction }: { transaction: Transaction }) => {
      const sucioAhora = sucioRef.current || !transaction.getMeta(ySyncPluginKey)
      alCambio({ id, tipoNombre: doc?.tipo_nombre ?? '', campos: camposRef.current, estado: doc?.estado ?? '', numero: doc?.numero ?? null, sucio: sucioAhora, ultimaEdicion: doc?.ultima_edicion, puedeNumerar: doc?.puede_numerar ?? localStorage.getItem('qillqa_rol') !== 'invitado' }, notasDe(editor))
    }
    editor.on('update', alCambiar)
    return () => { editor.off('update', alCambiar) }
  }, [editor, id, doc?.tipo_nombre, doc?.estado, doc?.numero, doc?.ultima_edicion, doc?.puede_numerar, alCambio])

  const ponerCampoRef = useRef<(clave: string, valor: string) => void>(() => {})
  useImperativeHandle(ref, () => ({
    guardar: () => guardar(false),
    recargar: () => cargar(),
    editor,
    sucio,
    ponerCampo: (clave: string, valor: string) => ponerCampoRef.current(clave, valor),
    abrirHistorial: alHistorial ? () => alHistorial(id) : undefined,
    desplazar: () => contenedor.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }),
    irANota: (pos: number) => {
      if (!editor) return
      try {
        const sel = NodeSelection.create(editor.state.doc, pos)
        editor.view.dispatch(editor.state.tr.setSelection(sel).scrollIntoView())
        editor.view.focus()
        editor.view.dom.dispatchEvent(new CustomEvent(EVENTO_ABRIR_NOTA, { detail: { texto: sel.node.attrs.texto } }))
      } catch { /* la nota ya no está */ }
    },
  }), [guardar, cargar, editor, sucio])

  // Al formulario con todo guardado: si no, el formulario leía la versión de antes mientras el último guardado
  // aún viajaba (el de la salida es en segundo plano).
  const irAlFormulario = async () => {
    if (sucioRef.current && !(await guardar(false))) return
    navegar(`/documentos/${id}?modalidad=formulario`)
  }
  const ponerCampo = (clave: string, valor: string) => {
    setCampos((c) => ({ ...c, [clave]: valor }))
    marcarSucio()
  }
  ponerCampoRef.current = ponerCampo

  const editable = doc ? editableEnWord(doc) : false
  const dispo: DisposicionPagina = useMemo(() => disposicion(doc?.esquema_campos), [doc?.esquema_campos])
  const letra = anchoHoja < 560 ? 15 : 14.5

  /** Un campo escrito en su sitio: texto plano, sin caja; la etiqueta solo como guía cuando está vacío. */
  const campo = (c: CampoEsquema, sx: object = {}, prefijo?: string) => {
    const valor = campos[c.clave] ?? ''
    // El tratamiento: de la lista o escrito a mano (2026-10-26, CampoTratamiento).
    if (c.clave === 'destinatario_tratamiento' && c.opciones?.length) {
      return <CampoTratamiento key={c.clave} hoja valor={valor} opciones={c.opciones} alCambiar={(v) => ponerCampo(c.clave, v)} deshabilitado={!editable} letra={letra} alEnfocar={() => alActivar(id)} />
    }
    const rotulo = prefijo && <Typography component="span" sx={{ fontSize: letra, fontWeight: 700, flexShrink: 0 }}>{prefijo}</Typography>
    if (c.opciones?.length) {
      return (
        <Box key={c.clave} sx={{ display: 'flex', alignItems: 'baseline', gap: 0.5, minWidth: 0 }}>
          {rotulo}
          <Select variant="standard" disableUnderline size="small" value={valor} displayEmpty disabled={!editable} onChange={(e) => ponerCampo(c.clave, String(e.target.value))} onFocus={() => alActivar(id)} sx={{ fontSize: letra, flex: 1, minWidth: 0, ...sx }} inputProps={{ 'aria-label': c.etiqueta }}>
            <MenuItem value=""><em>{etiquetaCorta(c.etiqueta)}</em></MenuItem>
            {c.opciones.map((o) => <MenuItem key={o} value={o}>{o}</MenuItem>)}
          </Select>
        </Box>
      )
    }
    const multilinea = c.tipo === 'area' || c.tipo === 'copias' || c.tipo === 'destinatarios' || c.tipo === 'referencias' || c.tipo === 'diputados' || c.clave === 'anexo'
    // Un texto largo con rótulo va debajo de él, a todo el ancho (2026-10-27: los acuerdos de la moción quedaban en una
    // columna angosta a la derecha de una etiqueta larga).
    const enBloque = Boolean(prefijo) && multilinea && c.clave !== 'anexo' && c.clave !== 'con_copia'
    return (
      <Box key={c.clave} sx={enBloque ? { display: 'flex', flexDirection: 'column', gap: 0.25, minWidth: 0, mt: 0.5 } : { display: 'flex', alignItems: 'baseline', gap: 0.5, minWidth: 0 }}>
        {rotulo}
        <InputBase
          value={valor}
          onChange={(e) => ponerCampo(c.clave, e.target.value)}
          onFocus={() => alActivar(id)}
          placeholder={etiquetaCorta(c.etiqueta)}
          multiline={multilinea}
          disabled={!editable}
          inputProps={{ 'aria-label': c.etiqueta, type: c.tipo === 'fecha' ? 'date' : 'text' }}
          sx={{ fontSize: letra, lineHeight: 1.45, width: '100%', p: 0, '& input, & textarea': { p: 0 }, '&.Mui-disabled': { color: 'text.primary', WebkitTextFillColor: 'inherit' }, ...sx }}
        />
      </Box>
    )
  }
  const lugar = dispo.lugarFecha.find((c) => c.clave === 'lugar')
  const fecha = dispo.lugarFecha.find((c) => c.clave === 'fecha')
  const estadoColor = COLOR_ESTADO[doc?.estado ?? ''] ?? PALETA.textoTenue

  const franja = (
    <>
      <Typography variant="subtitle2" sx={{ color: activo ? 'primary.main' : 'text.secondary', fontWeight: 700 }}>{rotuloSeccion(doc?.tipo_nombre ?? '', indice, total)}</Typography>
      {doc && <Chip size="small" label={doc.numero != null ? doc.numero_completo : (doc.estado || 'Borrador').toLowerCase().replace(/_/g, ' ')} sx={{ height: 20, fontSize: 11, fontWeight: 600, color: estadoColor, bgcolor: `${estadoColor}1A` }} />}
      {sucio && <Typography variant="caption" sx={{ color: 'warning.main' }}>{guardando ? 'Guardando…' : 'Sin guardar'}</Typography>}
      {!sucio && doc && editable && <Typography variant="caption" sx={{ color: 'text.secondary' }}>Guardado</Typography>}
      {error && <Typography variant="caption" color="error">{error}</Typography>}
      {persona && (
        <Tooltip title={ajeno ? `Es de ${persona}: coordine antes de editarlo` : 'A su cargo'}>
          <Typography variant="caption" sx={{ display: 'inline-flex', alignItems: 'center', gap: 0.4, color: ajeno ? 'warning.dark' : 'text.secondary', minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            <PersonOutlineIcon sx={{ fontSize: 14 }} />{persona}
          </Typography>
        </Tooltip>
      )}
      <Box sx={{ flex: 1 }} />
      <BotonEtiquetas cuantas={(doc?.etiquetas?.length ?? 0) + autosVisibles(doc?.etiquetas_auto).length} alPulsar={(e) => setAnclaEtiquetas(e.currentTarget)} />
      <Tooltip title="Abrir en el formulario: trámite, numeración, firma, formato y vista PDF">
        <Button size="small" color="inherit" startIcon={<OpenInNewIcon fontSize="small" />} onClick={(e) => { e.stopPropagation(); void irAlFormulario() }} sx={{ color: 'text.secondary' }}>Formulario</Button>
      </Tooltip>
      {doc?.privado
        ? <Tooltip title="Quién lo ve se cambia en el formulario o en «Mi área de trabajo»"><Chip size="small" variant="outlined" label={rotuloQuienLoVe(doc, miId())} sx={{ height: 20, fontSize: 11 }} /></Tooltip>
        : enVivo && <Chip size="small" label="En vivo" sx={{ height: 20, fontSize: 11, fontWeight: 600, color: PALETA.exito, bgcolor: `${PALETA.exito}1A` }} />}
      <Tooltip title="Quitar del espacio (el documento sigue en la bandeja)">
        <IconButton size="small" aria-label="Quitar del espacio" onClick={(e) => { e.stopPropagation(); alQuitar(id) }}><CloseIcon fontSize="small" /></IconButton>
      </Tooltip>
    </>
  )
  const avisoHoja = doc && !editable
    ? (doc.firma_en_curso ? 'Firma en curso: solo lectura.' : (doc.origen ?? 'qillqa') !== 'qillqa' ? 'Este documento se elaboró fuera del editor: solo lectura.' : 'Ya está firmado o enviado: solo lectura.')
    : undefined

  return (
    <Box ref={contenedor}>
      {activo && <BarraTablaVinculada editor={editor} documento={`doc:${id}`} alAviso={(texto, error) => alAviso(error ? 'error' : 'success', texto)} />}
      <PaginaWord id={`seccion-${id}`} anchoHoja={anchoHoja} campos={campos} activo={activo} franja={franja} aviso={avisoHoja} cargando={!doc && !error} alActivar={() => alActivar(id)}
        marcadores={(ancho) => <PestanasDocumento ids={doc?.etiquetas} autos={doc?.etiquetas_auto} ancho={ancho} alPulsar={(e) => setAnclaEtiquetas(e.currentTarget)} />}>
        {!doc && error && <Typography variant="caption" color="error">{error}</Typography>}
        {doc && (
          <>
            {(lugar || fecha || campos.lugar) && (
              <Box sx={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'baseline', gap: 0.5, mb: 2, fontSize: letra }}>
                {lugar ? <Box sx={{ width: 160 }}>{campo(lugar, { textAlign: 'right', '& input': { textAlign: 'right' } })}</Box>
                  : campos.lugar ? <Typography component="span" sx={{ fontSize: letra }}>{campos.lugar}</Typography> : null}
                {(lugar || campos.lugar) && <Typography component="span" sx={{ fontSize: letra }}>,</Typography>}
                {fecha && (editable ? <Box sx={{ width: 150 }}>{campo(fecha)}</Box> : <Typography component="span" sx={{ fontSize: letra }}>{fechaLarga(campos.fecha)}</Typography>)}
              </Box>
            )}
            <Box sx={{ mb: 1.5, display: 'flex', flexDirection: 'column', gap: 0.25 }}>
              {dispo.encabezado.filter((c) => !['asunto', 'sumilla', 'sumilla_solicito', 'referencia'].includes(c.clave)).map((c) => campo(c, c.clave === 'destinatario_nombre' ? { fontWeight: 700, textTransform: 'uppercase' } : {}))}
              {dispo.encabezado.some((c) => c.clave.startsWith('destinatario')) && <Typography sx={{ fontSize: letra, mt: 0.5 }}>Presente.-</Typography>}
            </Box>
            <Box sx={{ mb: 2, display: 'flex', flexDirection: 'column', gap: 0.5 }}>
              {dispo.encabezado.filter((c) => ['asunto', 'sumilla', 'sumilla_solicito'].includes(c.clave)).map((c) => campo(c, { fontWeight: 600 }, doc.tipo === 'mocion' ? 'SUMILLA:' : campos.fmt_asunto_estilo === 'A' ? 'ASUNTO:' : 'Asunto:'))}
              {dispo.encabezado.filter((c) => c.clave === 'referencia').map((c) => campo(c, {}, campos.fmt_asunto_estilo === 'A' ? 'REFERENCIA:' : 'Referencia:'))}
              {dispo.otros.map((c) => campo(c, {}, `${etiquetaCorta(c.etiqueta)}:`))}
            </Box>
            <Box sx={estilosHoja(letra)}>
              <EditorContent editor={editor} />
            </Box>
            {/* La moción: pliego (solo en la interpelación), fórmula y acuerdos, en el orden del PDF. */}
            {dispo.trasCuerpo.length > 0 && (
              <Box sx={{ mt: 2, display: 'flex', flexDirection: 'column', gap: 0.75 }}>
                {dispo.trasCuerpo
                  .filter((c) => c.clave !== 'pliego' || /interpelaci/i.test(campos.tipo_mocion ?? '') || Boolean(campos.pliego))
                  .map((c) => campo(c, {}, `${etiquetaCorta(c.etiqueta)}:`))}
              </Box>
            )}
            {doc.tipo !== 'mocion' && <Typography sx={{ fontSize: letra, mt: 2, mb: 5 }}>Atentamente,</Typography>}
            <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.5, fontSize: letra - 11, color: PALETA.textoSecundario }}>
              {dispo.cierre.map((c) => campo(c, { fontSize: letra - 11 }, c.clave === 'anexo' ? 'Adj.:' : c.clave === 'con_copia' ? 'c.c.:' : undefined))}
            </Box>
          </>
        )}
      </PaginaWord>
      {doc && (
        <MenuEtiquetasDocumento ancla={anclaEtiquetas} documentoId={id} ids={doc.etiquetas ?? []} autos={doc.etiquetas_auto ?? []} alCerrar={() => setAnclaEtiquetas(null)}
          alCambiar={(ids, apagadas) => setDoc((d) => (d ? { ...d, etiquetas: ids, etiquetas_auto: d.etiquetas_auto?.map((a) => ({ ...a, apagada: apagadas.includes(a.clave) })) } : d))} />
      )}
    </Box>
  )
})

export default SeccionWord
