/**
 * EL CUERPO DE LA TARJETA DEL GASTO Y DE LA TÉCNICA LEGISLATIVA, que abre la marca del margen
 * (`MargenDeLaGuia.tsx`). Hasta el 2026-12-02 era un panel encima del editor, y ahí le quitaba al articulado
 * del PL-2026-010 ocho renglones de los pocos que tenía.
 *
 * LO QUE HACE FALTA A LA VISTA MIENTRAS SE ESCRIBE LA FÓRMULA LEGAL (2026-12-02;
 * `../../../qillqa/docs/plataforma/propuesta-taller-de-produccion.md` §9.6).
 *
 * El primer proyecto completo (PL-2026-010) dejó dos cosas que obligaban a salir de la pantalla donde se escribe:
 *
 *   · las restricciones que impone el gasto («ningún órgano, plaza ni dedicación exclusiva», «vigencia al día
 *     siguiente sin diferir nada a un reglamento», «no tocar la carrera pública docente») y los plazos que las
 *     transitorias deben repetir con las mismas cifras, que estaban enterrados en la prosa de dos secciones;
 *   · el verificador de técnica legislativa, que existe (`GET /api/inteligencia/taller/tecnica`) y desde aquí no
 *     tenía puerta.
 *
 * Las restricciones se LEEN del texto que la página ya tiene cargado (`restriccionesDelGasto.ts`): es una lectura,
 * no una verdad, así que cada línea dice de qué parte sale y se abre con un toque para leerla entera. El verificador
 * se pide a mano y no deja rastro todavía (está en los pendientes de §9.6): se dice la hora de la revisión.
 *
 * 2026-12-03 (Edison: «mejorar visualmente por favor»): era una lista plana donde pesaban igual una restricción del
 * gasto, los plazos que hay que repetir y el informe del verificador. Ahora cada cosa es su sección, con la misma voz
 * de las demás fichas del Taller (`fichaTaller.tsx`), y el informe baja a su bloque al pie.
 */
import { useState } from 'react'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Typography from '@mui/material/Typography'
import { api, Desplazable } from '@qillqa/tiqsi'
import { AlPie, FilaFicha, LETRA, Seccion } from './fichaTaller'
import { NOMBRE_CORTO, PARTES_DEL_GASTO } from '../restriccionesDelGasto'
import type { ParteConTexto, Plazos, Restriccion } from '../restriccionesDelGasto'

/** Una observación del verificador (`yachay/tecnica.py::_obs`). */
interface Observacion {
  regla: string
  nombre: string
  naturaleza: string
  fuente: string
  parte: string
  parte_titulo: string
  linea: number
  fragmento: string
  sugerencia: string
  por_que: string
}

interface InformeDeTecnica {
  observaciones: Observacion[]
  lineas: number
  partes_sin_texto: { clave: string; titulo: string }[]
  fuente: string
  reglas: number
}

const hora = () => new Date().toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit' })

export default function GuiaDeLaFormula({ pid, partes, clave, restricciones, plazos, alIrParte }: {
  pid: number
  /** Las partes del proyecto: solo para decir si este proyecto tiene las del gasto. */
  partes: ParteConTexto[]
  /** La parte que se está escribiendo: sus observaciones van primero. */
  clave: string
  /** Lo leído de las partes del gasto. Lo lee el margen, que también lo resume en su línea. */
  restricciones: Restriccion[]
  plazos: Plazos[]
  alIrParte: (clave: string) => void
}) {
  const [informe, setInforme] = useState<InformeDeTecnica | null>(null)
  const [revisado, setRevisado] = useState('')
  const [revisando, setRevisando] = useState(false)
  const [fallo, setFallo] = useState('')

  const hayPartesDelGasto = partes.some((x) => PARTES_DEL_GASTO.includes(x.clave))

  const revisar = () => {
    setRevisando(true)
    setFallo('')
    api<InformeDeTecnica>(`/api/inteligencia/taller/tecnica?ref=${pid}`)
      .then((r) => { setInforme(r); setRevisado(hora()) })
      // Sin Yachay montado el verificador no existe: se dice y el resto del panel sigue sirviendo.
      .catch((e) => setFallo(e instanceof Error ? e.message : 'El verificador no está disponible.'))
      .finally(() => setRevisando(false))
  }

  // Lo de la parte que se escribe, primero.
  const observaciones = informe
    ? [...informe.observaciones].sort((a, b) => Number(b.parte === clave) - Number(a.parte === clave) || a.linea - b.linea)
    : []
  const deEstaParte = observaciones.filter((o) => o.parte === clave).length

  return (
    <Box>
      <Seccion primera titulo="Lo que el gasto ya decidió"
        accion={(
          <Button size="small" variant="outlined" disabled={revisando} onClick={revisar}
            sx={{ py: 0, fontSize: LETRA.pequeno, minHeight: { xs: 40, lg: 26 } }}
            startIcon={revisando ? <CircularProgress size={12} /> : undefined}
            title="Revisa la fórmula legal contra la Guía rápida del Congreso y el Manual de Técnica Legislativa. Solo lee.">
            {revisando ? 'Revisando…' : informe ? 'Revisar otra vez' : 'Revisar técnica legislativa'}
          </Button>
        )}>
        {restricciones.map((r) => (
          <FilaFicha key={`${r.parte}:${r.texto.slice(0, 24)}`} texto={r.texto}
            titulo={`${r.texto}\n\nEscrito en «${r.parteTitulo}». Un toque la abre.`}
            de={NOMBRE_CORTO[r.parte] ?? r.parteTitulo} alIr={() => alIrParte(r.parte)} />
        ))}
        {restricciones.length === 0 && (
          <Typography sx={{ px: 0.75, py: 0.4, fontSize: LETRA.pequeno, color: 'text.secondary', lineHeight: 1.5 }}>
            {hayPartesDelGasto
              ? 'El análisis del gasto todavía no dice qué no puede crear la ley. Se lee de Financiamiento, Necesidades y Derechos a garantizar.'
              : 'Este proyecto no tiene las partes del gasto (Financiamiento, Necesidades). Si implica gasto, se añaden desde «Partes».'}
          </Typography>
        )}
      </Seccion>

      {/* Los plazos no son una restricción: son cifras que las transitorias tienen que repetir tal cual. */}
      {plazos.length > 0 && (
        <Seccion titulo="Plazos que se repiten" de="con las mismas cifras">
          {plazos.map((p) => (
            <FilaFicha key={p.parte} texto={p.cifras.join(' · ')}
              titulo={`Escritos en «${p.parteTitulo}». Las disposiciones transitorias dicen los mismos.`}
              de={NOMBRE_CORTO[p.parte] ?? p.parteTitulo} alIr={() => alIrParte(p.parte)} />
          ))}
        </Seccion>
      )}

      {fallo && (
        <Typography sx={{ mt: 1.5, px: 0.75, fontSize: LETRA.pequeno, color: 'text.secondary' }}>{fallo}</Typography>)}

      {informe && (
        <AlPie titulo={`Técnica legislativa, ${revisado}`}>
          <Typography sx={{ fontSize: LETRA.pequeno, color: 'text.secondary', lineHeight: 1.5, mt: 0.5 }}
            title={`${informe.fuente} · ${informe.reglas} reglas · ${informe.lineas} líneas leídas`}>
            {observaciones.length === 0 ? 'Sin observaciones' : `${observaciones.length} ${observaciones.length === 1 ? 'observación' : 'observaciones'}`}
            {deEstaParte > 0 ? ` · ${deEstaParte} en esta parte` : ''}
            {' · se calcula al pedirlo, no queda guardada'}
          </Typography>
          {observaciones.length > 0 && (
            <Desplazable sx={{ maxHeight: 200, mt: 0.5 }}>
              {observaciones.map((o, i) => (
                <FilaFicha key={`${o.regla}:${o.parte}:${o.linea}:${i}`}
                  texto={(
                    <>
                      <Box component="span" sx={{ color: 'text.primary' }}>{o.fragmento}</Box>
                      <Box component="span" sx={{ color: 'text.secondary' }}> — {o.sugerencia}</Box>
                    </>
                  )}
                  titulo={`${o.nombre}\n${o.por_que}\n\n${o.fuente}`}
                  de={`${o.parte === clave ? 'aquí' : o.parte_titulo.split(' ').slice(0, 2).join(' ')}, línea ${o.linea}`}
                  alIr={() => alIrParte(o.parte)} />
              ))}
            </Desplazable>
          )}
        </AlPie>
      )}
    </Box>
  )
}
