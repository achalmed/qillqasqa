import { ACEPTA_FIRMADO, subirFirmado } from '../firmados'
import { useCallback, useEffect, useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Tooltip from '@mui/material/Tooltip'
import UploadFileIcon from '@mui/icons-material/UploadFile'
import DrawIcon from '@mui/icons-material/Draw'
import MarkEmailReadOutlinedIcon from '@mui/icons-material/MarkEmailReadOutlined'
import { etapaDe, type Etapa } from '../flujo'
import BotonPaso from './BotonPaso'
import FilaArchivo, { Vacio } from './FilaArchivo'
import { EVENTO_ADJUNTOS, excedeLimite } from './Adjuntos'
import DialogoCargo, { textoMedio, type DatosCargo } from './DialogoCargo'
import { api, confirmar, descargarArchivo, subirArchivo } from '@qillqa/tiqsi'
import { avisoSiCorresponde } from './qillqasqa/apoyo'
import { canalesDe, destinatariosConConstancia, medioLibre, nombreDeMedio, textoDeEnvio, type Canal, type Medio } from '../canalesEntrega'
// Dónde quedó lo descargado (para avisarlo) lo sabe la descarga de Qillqa: aún de la plataforma (Q6b).

// Qué se sube desde aquí: el firmado, el cargo de un destinatario o el de una persona con copia (2026-11-08).
type Categoria = 'firmado' | 'recepcion' | 'recepcion_copia'

// Adjunto de las categorías «firmado» / «recepcion» / «recepcion_copia» (constancia de entrega).
interface AdjEntrega {
  id: number
  nombre: string
  categoria: string
  etiqueta: string
  /** Cuándo lo recibió la entidad (ISO), en un cargo subido desde el 2026-10-26. */
  fecha_recepcion?: string
  /** Por dónde se entregó: «mesa_partes», «correo», «whatsapp», «presencial» ('' en los de antes). */
  medio?: string
}

/** «Recibido el 14/10/2026 por correo», o '' si el cargo no lo registró. */
const recibido = (a: AdjEntrega) => {
  const f = a.fecha_recepcion ? `el ${a.fecha_recepcion.slice(8, 10)}/${a.fecha_recepcion.slice(5, 7)}/${a.fecha_recepcion.slice(0, 4)}` : ''
  const m = textoMedio(a.medio)
  return f || m ? ['Recibido', f, m].filter(Boolean).join(' ') : ''
}

/** Un envío por WhatsApp, correo o en físico que alguien declaró (2026-10-31, DialogoEnviar): el confirmado por el
 *  destinatario vale como su constancia aunque no se suba la captura. */
interface EnvioDeclarado { id: number; clave: string; via: string; via_texto: string; estado: string; confirmado_por: string; confirmado_en: string | null; enviado_en?: string | null }

/** Una copia (c.c.) con su cargo de recepción (`GET …/copias/cargos`, 2026-11-08): cada persona con copia devuelve su
 *  propio cargo, salvo el Oficial Mayor y el Presidente de la Mesa Directiva (`devuelve_cargo` lo decide el servidor). */
export interface CopiaCargo {
  clave: string
  nombre: string
  cargo: string
  devuelve_cargo: boolean
  pendiente: boolean
  cargo_recepcion: { id: number; etiqueta: string; fecha: string; nombre: string } | null
}
export interface CargosDeCopias { copias: CopiaCargo[]; sueltos: { id: number; etiqueta: string; fecha: string; nombre: string }[]; pendientes: number }

/** Las copias que devuelven cargo, y cuántas ya lo devolvieron (para el encabezado «c.c. 1/2»). */
export const avanceCopias = (c: CargosDeCopias | null) => {
  const esperan = (c?.copias ?? []).filter((x) => x.devuelve_cargo)
  return { recibidos: esperan.filter((x) => x.cargo_recepcion).length, esperados: esperan.length }
}

/** Sin firmado no hay cargo (Edison 2026-10-26); el servidor lo exige igual (api/adjuntos.py FALTA_FIRMADO). */
const FALTA_FIRMADO = 'Primero suba el documento firmado: el cargo acredita que se entregó ese documento.'

// Lo subido o quitado aquí lo leen también el armado del expediente, el otro bloque de este panel (firmado ↔
// cargo) y el visor: se avisa a todos con el evento de los adjuntos, que este mismo componente escucha.
const avisarCambio = () => window.dispatchEvent(new Event(EVENTO_ADJUNTOS))

// Deriva la lista de destinatarios de los campos con el MISMO criterio que el
// backend (bandeja `listar`): líneas «Nombre — Cargo» en destinatario_nombre,
// tomando el texto antes de « — ». Devuelve [] cuando hay un solo destinatario
// (o ninguno), lo que activa el modo de constancia única.
export function destinatariosDe(campos: Record<string, string> | undefined): string[] {
  return (campos?.destinatario_nombre || '')
    .split('\n')
    .map((l) => l.split(' — ')[0].trim())
    .filter(Boolean)
}

// Abre el selector de archivos y resuelve con los elegidos (sin montar un
// <input> permanente: cada acción crea el suyo, como en la bandeja).
function pedirArchivos(multiple = false, acepta = '.pdf,.jpg,.jpeg,.png'): Promise<File[]> {
  return new Promise((resolver) => {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = acepta
    input.multiple = multiple
    input.onchange = () => resolver(input.files ? Array.from(input.files) : [])
    input.click()
  })
}

/**
 * Gestión de la ENTREGA de un documento desde su propia vista interna: subir
 * el documento ya firmado y registrar las constancias de entrega (recepción).
 * Sirve para TODOS los tipos (se embebe tanto en el editor de plataforma como
 * en la vista heredada) y cubre el caso de un destinatario y el de varios
 * (oficio múltiple → una constancia por destinatario, con avance n/m).
 *
 * Varios canales (2026-12-11, Edison: «enviar un documento por sus diferentes canales y registrar la constancia de
 * recepción de cada uno; no siempre por todos»): cada destinatario muestra TODAS las vías por las que salió (mesa de
 * partes, correo, WhatsApp, en persona), cada una con su constancia o con «Subir constancia» si solo se declaró el
 * envío, y «Otro canal» para registrar una más. El avance cuenta destinatarios, no cargos (`canalesEntrega.ts`).
 *
 * No requiere backend nuevo: usa `POST /api/documentos/{id}/adjuntos` con
 * categoria=firmado|recepcion y etiqueta=<destinatario>, que ya renombra el
 * archivo a la convención de la entidad.
 */
export default function GestionEntrega({
  documentoId,
  destinatarios,
  etapas,
  parte = 'ambas',
  compacto = false,
  alAvisar,
  alActualizar,
  alContar,
}: {
  /** Sin textos de vacío ni iconos: solo el botón (si falta) o las filas del
   *  archivo (si existe). Lo pide PanelArchivos, que ya rotula la pieza. */
  compacto?: boolean
  documentoId: string
  destinatarios: string[]
  /** Qué pintar: solo el firmado, solo los cargos de recepción, o ambos.
   *  PanelArchivos los pone en DOS secciones separadas (Edison 2026-09-05:
   *  «separar claramente los documentos firmados de los cargos»). */
  parte?: 'firmado' | 'recepcion' | 'ambas'
  // Ruta del proceso, para numerar «Subir firmado» (paso 4) y «Subir
  // constancia» (paso 6) igual que el resto del sistema (ver flujo.ts).
  etapas?: Etapa[]
  alAvisar?: (tipo: 'success' | 'error', texto: string) => void
  // Permite al contenedor (editor) refrescar su visor de firmado/constancias.
  alActualizar?: () => void
  // Informa el avance de la entrega para el encabezado de la sección que lo
  // contiene (PanelArchivos), sin repetir la consulta de adjuntos.
  alContar?: (r: { firmado: boolean; recepciones: number; requeridas: number; copias?: { recibidos: number; esperados: number } }) => void
}) {
  const [adj, setAdj] = useState<AdjEntrega[]>([])
  const [cc, setCc] = useState<CargosDeCopias | null>(null)
  // Los envíos que una persona declaró (enviado o confirmado) a un destinatario; los de las copias, aparte.
  const [declarados, setDeclarados] = useState<EnvioDeclarado[]>([])
  const [ocupado, setOcupado] = useState('')

  const recargar = useCallback(() => {
    Promise.all([
      api<AdjEntrega[]>(`/api/documentos/${documentoId}/adjuntos`),
      api<EnvioDeclarado[]>(`/api/documentos/${documentoId}/envios`).catch(() => [] as EnvioDeclarado[]),
      api<CargosDeCopias>(`/api/documentos/${documentoId}/copias/cargos`).catch(() => null),
    ])
      .then(([lista, envios, copias]) => {
        const piezas = (lista || []).filter(
          (a) => a.categoria === 'firmado' || a.categoria === 'recepcion' || a.categoria === 'recepcion_copia',
        )
        setCc(copias)
        // El envío a una copia (2026-11-12) no es la constancia del destinatario.
        const deCopia = new Set((copias?.copias ?? []).map((c) => c.clave))
        const suyos = (envios || []).filter((e) => (e.estado === 'enviado' || e.estado === 'confirmado') && !deCopia.has(e.clave))
        setAdj(piezas)
        setDeclarados(suyos)
        // Las constancias: los destinatarios con su cargo o con un envío que confirmaron (adjuntos.constancias). El mismo
        // destinatario por tres canales cuenta una vez.
        const cargos = piezas.filter((a) => a.categoria === 'recepcion')
        alContar?.({
          firmado: piezas.some((a) => a.categoria === 'firmado'),
          recepciones: destinatariosConConstancia(destinatarios, cargos, suyos),
          requeridas: Math.max(1, destinatarios.length),
          copias: avanceCopias(copias),
        })
      })
      .catch(() => setAdj([]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documentoId, destinatarios.join('\n'), alContar])

  useEffect(recargar, [recargar])
  // Un cambio en otra parte (anexos, edición) puede anular la firma y pasar
  // los cargos a «versión anulada» (servicios/vigencia.py): se vuelve a leer.
  useEffect(() => {
    window.addEventListener('qillqa:adjuntos', recargar)
    return () => window.removeEventListener('qillqa:adjuntos', recargar)
  }, [recargar])

  const firmado = adj.find((a) => a.categoria === 'firmado') || null
  const recepciones = adj.filter((a) => a.categoria === 'recepcion')
  const multiple = destinatarios.length > 1

  // El cargo elegido, en su ventanita (DialogoCargo) hasta «Subir el cargo».
  const [cargo, setCargo] = useState<{ archivo: File; destinatario: string; copia?: boolean; medio?: Medio } | null>(null)

  const subirUno = async (
    categoria: Categoria,
    etiqueta: string,
    file: File,
    datos?: Omit<DatosCargo, 'etiqueta'>,
  ): Promise<{ envio_automatico?: boolean } | null> => {
    const fd = new FormData()
    fd.append('archivo', file)
    fd.append('categoria', categoria)
    if (etiqueta) fd.append('etiqueta', etiqueta)
    if (datos) {
      fd.append('fecha_recepcion', datos.fecha_recepcion)
      fd.append('expediente', datos.expediente)
      fd.append('medio', datos.medio)
    }
    const ruta = `/api/documentos/${documentoId}/adjuntos`
    // El firmado pasa por la validación (firmados.ts); una constancia, no.
    return categoria === 'firmado'
      ? subirFirmado<{ envio_automatico?: boolean }>(ruta, fd)
      : subirArchivo<{ envio_automatico?: boolean }>(ruta, fd)
  }

  // Un solo archivo → una categoría (firmado o una constancia concreta).
  const elegirYSubir = async (categoria: Categoria, etiqueta = '', medio?: Medio) => {
    if (categoria !== 'firmado' && !firmado) {
      alAvisar?.('error', FALTA_FIRMADO)
      return
    }
    const [file] = await pedirArchivos(false, categoria === 'firmado' ? ACEPTA_FIRMADO : undefined)
    if (!file) return
    const exceso = excedeLimite(file)
    if (exceso) {
      alAvisar?.('error', exceso)
      return
    }
    // El cargo pasa por su ventanita: fecha de recepción y expediente, leídos del archivo (2026-10-26).
    if (categoria === 'recepcion_copia') {
      setCargo({ archivo: file, destinatario: etiqueta, copia: true })
      return
    }
    if (categoria === 'recepcion') {
      const libre = destinatarios.find((d) => !recepciones.some((r) => r.etiqueta === d)) ?? ''
      setCargo({ archivo: file, destinatario: etiqueta || (multiple ? libre : ''), medio })
      return
    }
    await subirElegido(categoria, etiqueta, file)
  }

  const subirElegido = async (categoria: Categoria, etiqueta: string, file: File, datos?: Omit<DatosCargo, 'etiqueta'>) => {
    setOcupado(`${categoria}:${etiqueta}`)
    try {
      const r = await subirUno(categoria, etiqueta, file, datos)
      if (r === null) return // el administrador no quiso forzar el firmado
      avisarCambio()
      alActualizar?.()
      if (r?.envio_automatico) {
        alAvisar?.(
          'success',
          'El documento se marcó como «Enviado» automáticamente (firmado + constancias completas).',
        )
      } else {
        alAvisar?.(
          'success',
          categoria === 'firmado'
            ? 'Documento firmado registrado.'
            : categoria === 'recepcion_copia'
              ? `Cargo de la copia registrado: ${etiqueta}.`
              : `Constancia de entrega registrada${etiqueta ? ` — ${etiqueta}` : ''}.`,
        )
      }
      if (categoria !== 'firmado') setCargo(null)
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo subir el archivo.')
    } finally {
      setOcupado('')
    }
  }

  // Varios archivos de una vez → se asignan EN ORDEN a los destinatarios que
  // aún no tienen constancia (útil en oficios múltiples). Los que sobren se
  // suben sin destinatario (quedan como constancias extra).
  const elegirYSubirVarias = async () => {
    if (!firmado) {
      alAvisar?.('error', FALTA_FIRMADO)
      return
    }
    const files = await pedirArchivos(true)
    if (!files.length) return
    const pendientes = destinatarios.filter(
      (d) => !recepciones.some((r) => r.etiqueta === d),
    )
    setOcupado('varias')
    let auto = false
    try {
      for (let i = 0; i < files.length; i++) {
        const r = await subirUno('recepcion', pendientes[i] ?? '', files[i])
        if (r?.envio_automatico) auto = true
      }
      avisarCambio()
      alActualizar?.()
      alAvisar?.(
        'success',
        auto
          ? `Se registraron ${files.length} constancia(s); el documento se marcó como «Enviado» automáticamente.`
          : `Se registraron ${files.length} constancia(s) de entrega.`,
      )
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudieron subir los archivos.')
    } finally {
      setOcupado('')
    }
  }

  const descargar = (a: AdjEntrega, comoNombre: string) => {
    descargarArchivo(`/api/documentos/${documentoId}/adjuntos/${a.id}`, comoNombre)
      .then((destino) => {
        const aviso = avisoSiCorresponde(destino, comoNombre)
        if (aviso) alAvisar?.('success', aviso)
      })
      .catch((e) => alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo descargar.'))
  }

  const eliminar = async (a: AdjEntrega, que: string) => {
    if (!(await confirmar(`¿Eliminar ${que}? Podrá volver a subirlo.`, { aceptar: 'Eliminar', peligro: true }))) return
    try {
      await api(`/api/documentos/${documentoId}/adjuntos/${a.id}`, { method: 'DELETE' })
      avisarCambio()
      alActualizar?.()
    } catch (e) {
      alAvisar?.('error', e instanceof Error ? e.message : 'No se pudo eliminar.')
    }
  }

  // Controles de una pieza ya subida: descargar + eliminar (reemplazar =
  // eliminar y volver a subir). `subir` pinta el botón de carga.
  const subir = (categoria: Categoria, etiqueta: string, texto: string, medio?: Medio) => {
    // En modo compacto la FILA ya lleva el círculo del paso: el botón va sin
    // número para no repetirlo (Edison 2026-09-05).
    const paso = compacto ? null : etapaDe(etapas, categoria === 'recepcion_copia' ? 'recepcion' : categoria)
    return (
      <BotonPaso
        paso={paso}
        size="small"
        variant="outlined"
        startIcon={paso ? undefined : <UploadFileIcon fontSize="small" />}
        disabled={ocupado !== ''}
        onClick={() => elegirYSubir(categoria, etiqueta, medio)}
        // En la tarjeta de la pieza (compacto), el botón general ocupa el ancho como una zona para
        // subir, con borde punteado; el «Subir» de cada destinatario sigue pequeño.
        fullWidth={compacto && !etiqueta}
        sx={compacto && !etiqueta ? { borderStyle: 'dashed', py: 1.1, '&:hover': { borderStyle: 'dashed' } } : undefined}
      >
        {texto}
      </BotonPaso>
    )
  }

  // Con varios destinatarios, cuántos ya tienen algún cargo (no cuántos cargos hay: uno puede tener tres canales).
  const n = destinatarios.filter((d) => recepciones.some((r) => r.etiqueta === d)).length
  const m = destinatarios.length

  // Los canales de un destinatario: cada vía por la que salió, con su constancia o con su envío declarado.
  const canalesDeDestino = (dest: string): Canal<AdjEntrega, EnvioDeclarado>[] => canalesDe(
    multiple ? recepciones.filter((r) => r.etiqueta === dest) : recepciones,
    multiple ? declarados.filter((e) => e.clave === dest) : declarados,
  )
  // Sus filas. `rotulo`: el nombre del destinatario en un oficio múltiple (va en la primera fila; las demás dicen su
  // canal); null con un solo destinatario (cada fila es su archivo). La primera lleva «Otro canal».
  const filasDe = (dest: string, rotulo: string | null) => {
    // Primero los que ya tienen su constancia (así la fila que lleva el nombre del destinatario dice lo que ya consta).
    const canales = [...canalesDeDestino(dest)].sort((a, b) => Number(!a.cargos.length) - Number(!b.cargos.length))
    const mas = firmado && canales.length ? (
      <Tooltip title="Registrar la constancia de otro canal: mesa de partes, correo, WhatsApp o en persona">
        <span>
          <Button size="small" disabled={ocupado !== ''} sx={{ whiteSpace: 'nowrap' }} onClick={() => void elegirYSubir('recepcion', dest, medioLibre(canales))}>Otro canal</Button>
        </span>
      </Tooltip>
    ) : undefined
    const tenue = (texto: string) => <Box component="span" sx={{ color: 'text.secondary' }}>{texto}</Box>
    // Con más de una vía, cada fila se llama por su canal (los cargos de un mismo destinatario llevan el mismo nombre de
    // archivo, «CR-…»); con una sola, por su archivo, como siempre.
    const varias = canales.reduce((n, c) => n + (c.cargos.length || 1), 0) > 1
    const filas: JSX.Element[] = []
    for (const canal of canales) {
      for (const c of canal.cargos) {
        const primera = filas.length === 0
        filas.push(
          <FilaArchivo
            key={`cargo-${c.id}`}
            hecho
            nombre={rotulo === null ? (varias && nombreDeMedio(c.medio)) || c.nombre : primera ? rotulo : tenue(nombreDeMedio(c.medio) || 'Otra constancia')}
            detalle={rotulo !== null ? [recibido(c), c.nombre].filter(Boolean).join(' · ')
              // La fila ya se llama por su canal: basta la fecha (el medio no se repite).
              : varias && nombreDeMedio(c.medio) ? recibido({ ...c, medio: '' }) || 'Constancia subida'
                : recibido(c) || (compacto ? undefined : 'Cargo de recepción')}
            extra={primera ? mas : undefined}
            alDescargar={() => descargar(c, c.nombre)}
            alEliminar={() => void eliminar(c, rotulo ? `la constancia de «${rotulo}»` : 'la constancia de entrega')}
          />,
        )
      }
      // Salió por esa vía y aún no tiene su constancia: enviado (falta) o confirmado por el destinatario (ya vale; la
      // captura es opcional).
      if (!canal.cargos.length && canal.envio) {
        const e = canal.envio
        const primera = filas.length === 0
        const confirmado = canal.estado === 'confirmado'
        const nota = confirmado ? (e.confirmado_por ? `Lo marcó ${e.confirmado_por}` : undefined) : 'Sin constancia todavía'
        filas.push(
          <FilaArchivo
            key={`envio-${e.id}`}
            hecho={confirmado}
            icono={confirmado ? undefined : <MarkEmailReadOutlinedIcon fontSize="small" sx={{ color: 'text.disabled' }} />}
            nombre={rotulo !== null && primera ? rotulo : rotulo !== null ? tenue(textoDeEnvio(e)) : textoDeEnvio(e)}
            detalle={rotulo !== null && primera ? [textoDeEnvio(e), nota].filter(Boolean).join(' · ') : nota}
            extra={firmado ? <>{subir('recepcion', dest, 'Subir constancia', canal.medio || undefined)}{primera ? mas : null}</> : undefined}
          />,
        )
      }
    }
    return filas
  }

  const bloqueFirmado = (
    <Box>
      {firmado ? (
        <FilaArchivo
          hecho
          nombre={firmado.nombre}
          detalle={compacto ? undefined : 'Documento firmado'}
          alDescargar={() => descargar(firmado, firmado.nombre)}
          alEliminar={() => void eliminar(firmado, 'el documento firmado')}
        />
      ) : compacto ? (
        subir('firmado', '', 'Subir documento firmado')
      ) : (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', px: 0.75 }}>
          <DrawIcon fontSize="small" sx={{ color: 'text.disabled' }} />
          <Vacio>Todavía no se sube el documento firmado.</Vacio>
          <Box sx={{ flexGrow: 1 }} />
          {subir('firmado', '', 'Subir documento firmado')}
        </Box>
      )}
    </Box>
  )

  const filasDelUnico = multiple ? [] : filasDe('', null)
  const bloqueRecepcion = !multiple ? (
    // Un solo destinatario: sus canales (casi siempre uno), o el botón para subir el primero.
    filasDelUnico.length ? (
      <>{filasDelUnico}</>
    ) : compacto ? (
      <>
        {subir('recepcion', '', 'Subir cargo de recepción')}
        {!firmado && <Vacio>Primero suba el documento firmado.</Vacio>}
      </>
    ) : (
      <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap', px: 0.75 }}>
        <MarkEmailReadOutlinedIcon fontSize="small" sx={{ color: 'text.disabled' }} />
        <Vacio>{firmado ? 'Todavía no hay cargo de recepción.' : 'Primero suba el documento firmado.'}</Vacio>
        <Box sx={{ flexGrow: 1 }} />
        {subir('recepcion', '', 'Subir cargo de recepción')}
      </Box>
    )
  ) : (
    // Varios destinatarios: una constancia por cada uno (seguimiento).
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 0.5 }}>
        <Button
          size="small"
          startIcon={<UploadFileIcon fontSize="small" />}
          disabled={ocupado !== '' || n >= m}
          onClick={elegirYSubirVarias}
        >
          Subir varias ({n}/{m})
        </Button>
      </Box>
      {destinatarios.map((dest) => {
        const filas = filasDe(dest, dest)
        return filas.length ? (
          <Box key={dest}>{filas}</Box>
        ) : (
          <FilaArchivo
            key={dest}
            icono={<MarkEmailReadOutlinedIcon fontSize="small" sx={{ color: 'text.disabled' }} />}
            nombre={dest}
            detalle="Sin cargo todavía"
            extra={subir('recepcion', dest, 'Subir')}
          />
        )
      })}
      {/* Constancias sin destinatario reconocible (extras). */}
      {recepciones
        .filter((r) => !destinatarios.includes(r.etiqueta))
        .map((r) => (
          <FilaArchivo
            key={`extra-${r.id}`}
            hecho
            nombre={r.etiqueta || 'Constancia (sin destinatario)'}
            detalle={r.nombre}
            alDescargar={() => descargar(r, r.nombre)}
            alEliminar={() => void eliminar(r, 'la constancia')}
          />
        ))}
    </Box>
  )

  // Las COPIAS (c.c.), debajo de los destinatarios (2026-11-08, Edison): cada una con su cargo, «Sin cargo todavía» y
  // «Subir», o «No devuelve cargo» (el Oficial Mayor y el Presidente de la Mesa Directiva). Una lista, sin pastillas.
  const deCopia = (id: number) => adj.find((a) => a.id === id)
  const filaCargoCopia = (clave: string, c: { id: number; fecha: string; nombre: string }) => {
    const a = deCopia(c.id)
    return (
      <FilaArchivo
        key={`cc-${clave}-${c.id}`}
        hecho
        nombre={clave}
        // Breve: cuándo y por dónde la recibió; el nombre del archivo, solo si eso no se registró.
        detalle={(a ? recibido(a) : '') || c.nombre}
        alDescargar={() => descargar(a ?? { id: c.id, nombre: c.nombre, categoria: 'recepcion_copia', etiqueta: clave }, c.nombre)}
        alEliminar={() => void eliminar(a ?? { id: c.id, nombre: c.nombre, categoria: 'recepcion_copia', etiqueta: clave }, `el cargo de la copia a «${clave}»`)}
      />
    )
  }
  const copias = cc?.copias ?? []
  const avance = avanceCopias(cc)
  const bloqueCopias = copias.length || cc?.sueltos.length ? (
    <Box sx={{ mt: 1 }}>
      <Vacio>Con copia (c.c.){avance.esperados ? ` · ${avance.recibidos}/${avance.esperados} cargos` : ''}</Vacio>
      {copias.map((c) =>
        c.cargo_recepcion ? filaCargoCopia(c.clave, c.cargo_recepcion) : (
          <FilaArchivo
            key={`cc-${c.clave}`}
            icono={<MarkEmailReadOutlinedIcon fontSize="small" sx={{ color: 'text.disabled' }} />}
            nombre={c.clave}
            detalle={c.devuelve_cargo ? 'Sin cargo todavía' : 'No devuelve cargo'}
            extra={c.devuelve_cargo ? subir('recepcion_copia', c.clave, 'Subir') : undefined}
          />
        ),
      )}
      {/* Cargos de una copia que ya no está en el documento (se corrigió o se quitó): se siguen viendo. */}
      {(cc?.sueltos ?? []).map((c) => filaCargoCopia(c.etiqueta || 'Copia', c))}
    </Box>
  ) : null

  const ventanita = (
    <DialogoCargo
      documentoId={documentoId}
      archivo={cargo?.archivo ?? null}
      destinatarios={cargo?.copia ? [] : destinatarios}
      destinatario={cargo?.destinatario ?? ''}
      copia={cargo?.copia}
      subiendo={ocupado !== ''}
      alSubir={(d) => cargo && void subirElegido(d.copia ? 'recepcion_copia' : 'recepcion', d.etiqueta, cargo.archivo, d)}
      alCancelar={() => setCargo(null)}
      medioInicial={cargo?.medio}
    />
  )

  return (
    // El título y la explicación de qué va aquí los pone PanelArchivos, que es
    // quien agrupa y diferencia las clases de archivo (Edison 2026-09-05).
    <Box>
      {parte !== 'recepcion' && bloqueFirmado}
      {parte === 'ambas' && <Box sx={{ my: 1 }} />}
      {parte !== 'firmado' && bloqueRecepcion}
      {parte !== 'firmado' && bloqueCopias}
      {parte !== 'firmado' && ventanita}
    </Box>
  )
}
