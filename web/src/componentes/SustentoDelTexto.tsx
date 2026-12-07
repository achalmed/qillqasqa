/**
 * EL SUSTENTO DE LO QUE SE ESTÁ LEYENDO (2026-12-02; encargo de Edison para revisar el PL-2026-010 con el diputado:
 * «mostrar el sustento de cada cosa, del título, de un artículo, de un párrafo», uno por uno).
 *
 * Va en la tercera columna del Texto, al lado del articulado, y SIGUE AL CURSOR: se pone el cursor en un artículo y
 * aquí aparece su porqué. Fuera de un artículo (el título de la ley, una parte de la exposición, el espacio entre
 * dos artículos) explica la parte entera, que es la misma pregunta en su escala.
 *
 * No guarda nada ni inventa ningún almacén: junta lo que ya estaba escrito (`src/sustento.ts` dice de dónde sale
 * cada cosa) y lo lee de corrido. Lo que no tiene sustento registrado se dice con todas sus letras, porque antes de
 * la reunión eso también es información.
 *
 * 2026-12-03 (Edison: «está muy bien esto, pero está muy abrumador y no da ganas de leer»). Era el mismo contenido,
 * puesto como un muro: todo en un solo tamaño y un solo color, párrafos que empiezan con su entrada y ocho
 * referencias completas una tras otra. No se quitó nada —una fuente se cita entera (APA 7) y lo que falta se dice—:
 * se ordenó.
 *
 *   1. La cabecera se queda arriba al desplazar (de qué artículo es esto) y lleva debajo una línea de cifras: si
 *      tiene fila en la matriz, cuántas fuentes y cuántas citas. Quien llega sabe qué hay antes de leer.
 *   2. Cada sección empieza con una raya y su rótulo, con la procedencia al otro extremo de la misma línea.
 *   3. La matriz se lee como una ficha: la entrada corta a la izquierda («El problema», «Su causa») y el texto al
 *      lado, en vez de cuatro párrafos que empiezan con dos puntos.
 *   4. Las fuentes van con sangría francesa, como una bibliografía, y la que trae enlace se abre desde aquí.
 *   5. Lo del cotejo baja a su propio bloque, un aviso por línea, y deja de ser un párrafo gris al pie.
 *
 * Las medidas salen de la escala de diseño del anfitrión (`qillqa/frontend/src/diseno.ts`): letra 11-16, espacio en
 * la rejilla de 4, el texto que se lee en el gris que contrasta (1.4.3) y no en el apagado, y el renglón atado a unos
 * 72-84 caracteres, que es lo que el ojo sigue sin perder la línea (y lo que mide `auditoria_diseno.js`).
 */
import { useEffect, useMemo, useState } from 'react'
import Box from '@mui/material/Box'
import CircularProgress from '@mui/material/CircularProgress'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import { PALETA, api, Desplazable } from '@qillqa/tiqsi'
import {
  citasDeDoc, claveDeCita, comillas, entradaBreve, explicacionDeFila, resumenDeParte, sustentoDeUnidad, unidadEnBloque,
  unidadesDeDoc,
} from '../sustento'
import type { Cita, FilaMatriz, FuenteBasica, UnidadCotejada } from '../sustento'
import { NOMBRE_CORTO, restriccionesDe } from '../restriccionesDelGasto'
import type { ParteConTexto } from '../restriccionesDelGasto'
import { referenciaDeFuente } from '../fuentesApa'
import { AlPie, Dato, LETRA, Seccion } from './fichaTaller'

interface Articulado { articulos: UnidadCotejada[]; avisos: string[] }
interface Pieza { datos: { filas?: FilaMatriz[] }; version: number }
/** Una fila de la pieza `alternativas`: por qué se eligió esta forma y no otra. */
interface Alternativa { opcion?: string; en_que_consiste?: string; elegida?: boolean | string; por_que?: string; a_favor?: string }

const Parrafo = ({ children }: { children: React.ReactNode }) => (
  <Typography sx={{ fontSize: LETRA.nota, lineHeight: 1.6, color: 'text.primary', mb: 1, maxWidth: '72ch' }}>{children}</Typography>
)

/** Lo que falta: contorno y etiqueta en tinta, sin color de alarma (regla de la casa). */
function Falta({ frases }: { frases: string[] }) {
  if (!frases.length) return null
  return (
    <Box sx={{ mt: 3, border: '1px solid', borderColor: PALETA.bordeFuerte, borderRadius: 2, px: 1.5, py: 1.25 }}>
      <Typography sx={{ fontSize: LETRA.mini, fontWeight: 700, letterSpacing: 0.6, textTransform: 'uppercase', color: 'text.primary' }}>
        Sin sustento registrado
      </Typography>
      {frases.map((f) => (
        <Typography key={f} sx={{ fontSize: LETRA.nota, lineHeight: 1.55, color: 'text.primary', mt: 0.75, maxWidth: '72ch' }}>{f}</Typography>
      ))}
    </Box>
  )
}

/** Una fuente del expediente, con su referencia en APA 7 cuando la tiene: entera, con sangría francesa y su número,
 *  como se lee una bibliografía —y como se la nombra en la reunión: «la tres». La que trae enlace se abre desde aquí. */
function Fuente({ f, n }: { f: FuenteBasica; n?: number }) {
  const r = referenciaDeFuente({ tipo: f.tipo, referencia: f.referencia, url: f.url ?? '', clave_externa: f.clave_externa ?? '', resuelta: f.resuelta })
  const texto = r.texto || f.referencia
  return (
    <Typography component="div" sx={{ fontSize: LETRA.pequeno, lineHeight: 1.55, mb: 1, color: 'text.secondary', pl: 3, textIndent: -24, maxWidth: '78ch' }}>
      {n !== undefined && <Box component="span" sx={{ color: PALETA.textoTenue, fontVariantNumeric: 'tabular-nums' }}>{n}. </Box>}
      {f.url
        ? <Link href={f.url} target="_blank" rel="noopener" underline="hover" sx={{ color: 'inherit' }}>{texto}</Link>
        : texto}
      {!r.apa && <Box component="span" sx={{ color: PALETA.textoTenue }}> · sin forma APA</Box>}
    </Typography>
  )
}

/** Una cita del texto y si el expediente la respalda. */
function CitaFila({ cita, fuente }: { cita: Cita; fuente: FuenteBasica | null }) {
  return (
    <Typography sx={{ fontSize: LETRA.pequeno, lineHeight: 1.55, mb: 0.75, color: 'text.secondary' }}>
      <Box component="span" sx={{ color: 'text.primary' }}>{cita.texto || cita.id}</Box>
      {fuente ? ' · con fuente en el expediente' : claveDeCita(cita) ? ' · no está en el expediente' : ''}
      {cita.nota && <Box component="span" sx={{ color: PALETA.textoTenue }}> · {cita.nota}</Box>}
    </Typography>
  )
}

export default function SustentoDelTexto({ pid, parte, partes, fuentes, bloque, alto }: {
  pid: number
  /** La parte que se está mirando, con su texto. */
  parte: { clave: string; titulo: string; contenido: object; borrador?: object | null }
  /** Todas las partes del proyecto (de ahí sale lo que impuso el gasto). */
  partes: ParteConTexto[]
  fuentes: FuenteBasica[]
  /** El bloque del texto donde está el cursor; -1 cuando no se sabe. */
  bloque: number
  alto?: string
}) {
  const [articulado, setArticulado] = useState<Articulado | null>(null)
  const [matriz, setMatriz] = useState<FilaMatriz[] | null>(null)
  const [alternativas, setAlternativas] = useState<Alternativa[] | null>(null)
  const [cargando, setCargando] = useState(true)
  const [sinYachay, setSinYachay] = useState('')

  useEffect(() => {
    const c = new AbortController()
    setCargando(true)
    const pieza = <T,>(nombre: string) => api<Pieza>(`/api/inteligencia/taller/pieza?clase=ley&ref=${pid}&pieza=${nombre}`, { signal: c.signal })
      .then((r) => (r.datos.filas ?? []) as T[])
    Promise.all([
      api<Articulado>(`/api/inteligencia/taller/ley/articulado?ref=${pid}`, { signal: c.signal }),
      pieza<FilaMatriz>('matriz'),
      pieza<Alternativa>('alternativas'),
    ])
      .then(([a, m, alt]) => { setArticulado(a); setMatriz(m); setAlternativas(alt) })
      .catch((e) => { if (!c.signal.aborted) setSinYachay(e instanceof Error ? e.message : 'El cotejo con la matriz no está disponible.') })
      .finally(() => { if (!c.signal.aborted) setCargando(false) })
    return () => c.abort()
  }, [pid])

  const doc = parte.borrador ?? parte.contenido
  const unidades = useMemo(() => unidadesDeDoc(doc), [doc])
  const unidad = unidadEnBloque(unidades, bloque)
  const cotejadas = articulado?.articulos ?? []

  // Lo de una unidad (un artículo, una disposición) o lo de la parte entera, que es la misma pregunta en su escala.
  const suyo = unidad ? sustentoDeUnidad({ unidad, parte: parte.clave, doc, cotejadas, matriz: matriz ?? [], fuentes }) : null
  const resumen = useMemo(() => resumenDeParte(unidades, parte.clave, cotejadas), [unidades, parte.clave, cotejadas])
  const citasDeLaParte = useMemo(() => citasDeDoc(doc), [doc])
  const deLaParte = fuentes.filter((f) => (f.seccion ?? '') === parte.clave)
  const delProyecto = fuentes.filter((f) => !f.seccion)
  const elegida = (alternativas ?? []).find((a) => a.elegida === true || a.elegida === 'si')
  const restricciones = useMemo(() => restriccionesDe(partes), [partes])

  // Las fuentes que se muestran para una unidad: las suyas, las de su parte o, si no hay, las del proyecto.
  const suyasOde = suyo ? (suyo.fuentesPropias.length ? suyo.fuentesPropias : suyo.fuentesDeLaParte.length ? suyo.fuentesDeLaParte : suyo.fuentesDelProyecto) : []
  // La línea de cifras de la cabecera: qué hay aquí, antes de leerlo.
  const cifras = suyo
    ? [suyo.filas.length ? `fila ${suyo.filas.map((f) => f.n).join(', ')} de la matriz` : 'sin fila en la matriz',
      `${suyasOde.length} ${suyasOde.length === 1 ? 'fuente' : 'fuentes'}`,
      suyo.citas.length ? `${suyo.citas.length} ${suyo.citas.length === 1 ? 'cita' : 'citas'} en su texto` : ''].filter(Boolean)
    : [`${unidades.length} ${unidades.length === 1 ? 'componente' : 'componentes'}`,
      `${resumen.conFila} con fila en la matriz`,
      `${deLaParte.length} ${deLaParte.length === 1 ? 'fuente' : 'fuentes'} de esta parte`].filter(Boolean)

  return (
    <Desplazable sx={{ height: alto ?? 'auto' }} sxContenido={{ px: 2, pb: 3, pt: 0 }}>
      {cargando && !articulado && (
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, py: 2 }}>
          <CircularProgress size={14} />
          <Typography sx={{ fontSize: LETRA.nota, color: 'text.secondary' }}>Reuniendo el sustento…</Typography>
        </Box>
      )}

      {/* Qué se está explicando: se queda arriba al desplazar, que es la pregunta que no se puede perder. */}
      <Box sx={{ position: 'sticky', top: 0, zIndex: 1, bgcolor: 'background.paper', pt: 1.5, pb: 1 }}>
        <Typography sx={{ fontSize: LETRA.destacado, fontWeight: 600, lineHeight: 1.3 }}>
          {unidad
            ? `${unidad.clase === 'articulo' ? 'Artículo' : 'Disposición'} ${unidad.numero}${unidad.epigrafe ? `. ${unidad.epigrafe}` : ''}`
            : parte.titulo}
        </Typography>
        <Typography sx={{ fontSize: LETRA.pequeno, color: 'text.secondary', mt: 0.25 }}>
          {unidad
            ? `De «${parte.titulo}». Mueva el cursor por el texto y aquí cambia.`
            : unidades.length
              ? 'Ponga el cursor dentro de un artículo para ver el suyo. Esto es el sustento de la parte entera.'
              : 'El sustento de esta parte.'}
        </Typography>
        {(articulado || !cargando) && (
          <Typography sx={{ fontSize: LETRA.pequeno, color: PALETA.textoTenue, mt: 0.25 }}>{cifras.join(' · ')}</Typography>)}
      </Box>

      {suyo && (
        <>
          <Seccion titulo="Por qué está" de={suyo.filas.length ? `matriz de trazabilidad, ${suyo.filas.length === 1 ? `fila ${suyo.filas[0].n}` : `filas ${suyo.filas.map((f) => f.n).join(', ')}`}` : undefined}>
            {suyo.filas.length
              ? suyo.filas.map(({ n, fila }) => (
                <Box key={n}>
                  {explicacionDeFila(fila).map((f) => (
                    <Dato key={f.rotulo} entrada={entradaBreve(f.rotulo)}>{f.texto}</Dato>
                  ))}
                </Box>
              ))
              : <Parrafo>No hay nada registrado todavía.</Parrafo>}
          </Seccion>

          <Seccion titulo="Lo que lo respalda" de={
            suyo.fuentesPropias.length ? `${suyo.fuentesPropias.length} del expediente, anotadas a este ${suyo.unidad.clase === 'articulo' ? 'artículo' : 'disposición'}`
              : suyo.fuentesDeLaParte.length ? `${suyo.fuentesDeLaParte.length} de su parte`
                : `${suyo.fuentesDelProyecto.length} de todo el proyecto`}>
            {suyasOde.map((f, i) => <Fuente key={f.id} f={f} n={i + 1} />)}
            {!suyasOde.length && <Parrafo>Ninguna fuente anotada.</Parrafo>}
          </Seccion>

          {suyo.citas.length > 0 && (
            <Seccion titulo="Lo que su texto cita" de={`${suyo.citas.length}`}>
              {suyo.citas.map((c) => <CitaFila key={`${c.cita.tipo}:${c.cita.id}`} cita={c.cita} fuente={c.fuente} />)}
            </Seccion>
          )}

          <Falta frases={suyo.falta} />
        </>
      )}

      {!suyo && (
        <>
          {unidades.length > 0 && (
            <Seccion titulo="Cómo va el sustento de la parte" de="matriz de trazabilidad">
              <Parrafo>
                {`${unidades.length} ${unidades.length === 1 ? 'componente' : 'componentes'}, ${resumen.conFila} con su fila en la matriz.`}
                {resumen.sinFila.length > 0 && ` Sin fila: ${resumen.sinFila.map((u) => u.numero).join(', ')}.`}
              </Parrafo>
            </Seccion>
          )}

          {elegida && (
            <Seccion titulo="Por qué esta forma" de="alternativas del Taller">
              <Parrafo>
                Se eligió {comillas(elegida.opcion ?? 'la alternativa marcada')}
                {elegida.en_que_consiste ? `, que consiste en ${comillas(elegida.en_que_consiste)}` : ''}.
              </Parrafo>
              {elegida.por_que && <Parrafo>{elegida.por_que}</Parrafo>}
            </Seccion>
          )}

          {restricciones.length > 0 && (
            <Seccion titulo="Lo que el gasto impuso" de="análisis del gasto">
              {restricciones.map((r) => (
                <Typography key={r.texto.slice(0, 30)} sx={{ fontSize: LETRA.nota, lineHeight: 1.55, mb: 0.75 }}>
                  {r.texto}
                  <Box component="span" sx={{ color: PALETA.textoTenue }}> · {NOMBRE_CORTO[r.parte] ?? r.parteTitulo}</Box>
                </Typography>
              ))}
            </Seccion>
          )}

          <Seccion titulo="Fuentes de esta parte" de={`${deLaParte.length} de ${fuentes.length} del expediente`}>
            {deLaParte.map((f, i) => <Fuente key={f.id} f={f} n={i + 1} />)}
            {!deLaParte.length && <Parrafo>Ninguna fuente anotada a esta parte.</Parrafo>}
          </Seccion>

          {delProyecto.length > 0 && (
            <Seccion titulo="Fuentes de todo el proyecto" de={`${delProyecto.length}`}>
              {delProyecto.map((f, i) => <Fuente key={f.id} f={f} n={i + 1} />)}
            </Seccion>
          )}

          {citasDeLaParte.length > 0 && (
            <Seccion titulo="Lo que esta parte cita" de={`${citasDeLaParte.length}`}>
              {citasDeLaParte.map((c) => (
                <CitaFila key={`${c.tipo}:${c.id}`} cita={c} fuente={fuentes.find((f) => f.clave_externa === claveDeCita(c)) ?? null} />
              ))}
            </Seccion>
          )}
        </>
      )}

      {sinYachay && <AlPie titulo="Sin el cotejo de la matriz" frases={[`${sinYachay} Se muestran las fuentes del expediente y las citas del texto, que no dependen de la matriz.`]} />}
      {articulado?.avisos?.length ? <AlPie titulo="Del cotejo de la matriz" frases={articulado.avisos} /> : null}
    </Desplazable>
  )
}
