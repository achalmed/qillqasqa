/**
 * LA CABECERA DE UNA SEMANA (2026-12-13): de un vistazo, cuándo fue y cuánto recorrió, por dónde va su informe y cuánto
 * lleva. Tres piezas, todas calculadas de lo que la semana ya trae (`avance.ts`):
 *
 *   · la línea de contexto: «2 al 6 de mayo de 2033 · 20 actividades · en 3 provincias»;
 *   · los anillos (actividades, pedidos, fotos), con la misma cifra de su sección: tocar uno lleva a ella;
 *   · la línea de pasos del informe (la común, `LineaPasos`): lo hecho marcado, el paso de ahora en tinta, lo que falta
 *     tenue y, en la ayuda de cada paso, qué le falta. Tocar un paso lleva a su sección; no añade acciones.
 *
 * `compacta` (la pestaña del informe, donde el alto es del editor y del PDF) deja solo el contexto y los pasos.
 *
 * El mosaico (2026-12-13): fuera de la pestaña del informe la cabecera es la franja de la semana, una ficha de radio
 * grande con su código de rótulo, el tema en grande, la línea de contexto, los anillos a la derecha y, al pie, los
 * pasos. Las cifras y los pasos son los mismos; cambia cómo se presentan.
 */
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { FICHA, FranjaTitulo, entrada } from '@qillqa/tiqsi'
import { LineaPasos } from '../Paso'
import { AnilloCifra } from './Anillo'
import { SECCION_DE_PASO, avanceDePasos, cifrasDeSemana, contextoDeSemana, pasosDeSemana } from './avance'
import { temaDe, type SemanaDetalle } from './modelo'

type Seccion = (typeof SECCION_DE_PASO)[string]

const plural = (n: number, uno: string, varios: string) => `${n} ${n === 1 ? uno : varios}`

export default function CabeceraSemana({ s, compacta = false, alIr }: { s: SemanaDetalle; compacta?: boolean; alIr: (seccion: Seccion) => void }) {
  const c = cifrasDeSemana(s)
  const pasos = pasosDeSemana(s)
  const { hechos, total } = avanceDePasos(pasos)
  const ayudaDe = Object.fromEntries(pasos.map((p) => [p.clave, p.ayuda]))
  const anillos = (
    <>
      <AnilloCifra n={c.actividades} parte={c.conFoto} total={c.actividades} nombre="Actividades"
        detalle={c.actividades ? `${c.conFoto} con foto` : 'sin registrar'} ayuda={ayudaDe.actividades} alPulsar={() => alIr('actividades')} />
      <AnilloCifra n={c.pedidos} parte={c.atendidos} total={c.pedidos} nombre="Pedidos"
        detalle={c.pedidos ? plural(c.atendidos, 'atendido', 'atendidos') : 'ninguno'} ayuda={ayudaDe.pedidos} alPulsar={() => alIr('pedidos')} />
      <AnilloCifra n={c.fotos} parte={c.fotos - c.porRevisar} total={c.fotos} nombre="Fotos"
        detalle={!c.fotos ? 'sin subir' : c.porRevisar ? `${c.porRevisar} por revisar` : 'revisadas'} ayuda={ayudaDe.fotos} alPulsar={() => alIr('fotos')} />
    </>
  )
  const lineaDePasos = (
    <LineaPasos etapas={pasos} etiqueta="Pasos del informe de la semana" angosta={860}
      nombre={(e) => e.titulo} ayuda={(e) => e.ayuda} alPulsar={(e) => () => alIr(SECCION_DE_PASO[e.clave] ?? 'textos')} />
  )
  if (!compacta) {
    return (
      <Box sx={{ ...FICHA, borderRadius: { xs: '20px', md: '28px' }, boxShadow: '0 1px 2px rgba(0, 0, 0, .04), 0 4px 16px rgba(0, 0, 0, .06)',
        px: { xs: 2, md: 3, lg: 4 }, pt: { xs: 1.5, md: 2, lg: 2.5 }, pb: { xs: 1.25, md: 1.5 }, mb: 2.5, ...entrada(0) }}>
        <FranjaTitulo plana rotulo={`${s.codigo} · Semana de representación`} titulo={temaDe(s)} sx={{ px: 0, pt: 0, pb: 1, animation: 'none' }}
          contexto={<>{contextoDeSemana(s)} · <Box component="span" sx={{ color: 'text.primary', fontWeight: 600, whiteSpace: 'nowrap' }}>{hechos === total ? 'Informe completo' : `Informe: ${hechos} de ${total} pasos`}</Box></>}>
          <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 0.5, width: { xs: '100%', md: 460 }, minWidth: 0 }}>{anillos}</Box>
        </FranjaTitulo>
        {lineaDePasos}
      </Box>
    )
  }
  return (
    <Box component="header" sx={{ mb: compacta ? 1.5 : 2.5, ...entrada(0) }}>
      <Box sx={{ display: 'flex', alignItems: 'center', columnGap: 3, rowGap: 1, flexWrap: 'wrap', mb: 1 }}>
        <Box sx={{ flex: '1 1 260px', minWidth: 0 }}>
          <Typography component="p" sx={{ fontSize: 13, lineHeight: 1.4, color: 'text.secondary', m: 0 }}>{contextoDeSemana(s)}</Typography>
          <Typography component="p" sx={{ fontSize: 12, lineHeight: 1.4, color: 'text.disabled', m: 0 }}>
            {hechos === total ? 'Informe completo' : `Informe: ${hechos} de ${total} pasos`}
          </Typography>
        </Box>
      </Box>
      {lineaDePasos}
    </Box>
  )
}
