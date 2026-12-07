/**
 * DE QUÉ HABLA ESTA PARTE (2026-12-01, pedido de Edison: «una nube de palabras y otras herramientas
 * similares» en el editor de partes). Una ventana sobre el editor con cuatro herramientas, cada una con su
 * pregunta; la cuenta la hace `analisisTexto.ts`, que es puro y se prueba aparte.
 *
 *   La nube            de qué habla lo que acabo de escribir
 *   Los términos       si llamo siempre igual a lo mismo (un concepto, un término)
 *   Cómo se lee        si se entiende de una lectura, y qué frase hay que partir
 *   El largo           si un artículo quedó recargado y se parte en dos (solo si la parte tiene artículos)
 *   Frente a otra      si la exposición de motivos justifica lo que el articulado manda
 *
 * Forma: la escala de `qillqa/frontend/src/diseno.ts` (11, 12, 13, 14, 16, 20; nada a medio píxel), rejilla de
 * 4 px, 44 px al tacto y los colores del anfitrión. La nube es TEXTO que fluye, no pastillas (decisión «nada
 * de nubes de pastillas», `docs/decisiones.md`): una pastilla es un estado que se quita de un toque, y aquí
 * ninguna palabra se quita. No se repite el recuento de palabras: ya lo dice la columna de partes.
 *
 * La ventana no lleva X propia ni `fullScreen`: las dos cosas las pone el tema (`ventanaZen` de
 * `@qillqa/tiqsi/ventana`), y ponerlas a mano la sacaba del estilo de ventana justo en el celular, donde el
 * tema ya la abre a pantalla completa.
 */
import { useMemo, useState } from 'react'
import Box from '@mui/material/Box'
import Dialog from '@mui/material/Dialog'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { PALETA } from '@qillqa/tiqsi'
import { PASOS_NUBE, analizar, soloEnUna } from '../analisisTexto'

/** El rótulo de cada herramienta: mini (11) y monoespaciado, como en las piezas del Taller. */
const ROTULO = { fontSize: 11, fontFamily: 'monospace', letterSpacing: '.08em', textTransform: 'uppercase', color: PALETA.textoTenue } as const
const NOTA = { fontSize: 12, color: PALETA.textoTenue, lineHeight: 1.45 } as const
const CIFRA = { fontSize: 20, fontWeight: 700, letterSpacing: '-.02em', lineHeight: 1.1, fontVariantNumeric: 'tabular-nums' } as const

/** Una herramienta: su rótulo, la pregunta que responde y lo que muestra. */
function Herramienta({ rotulo, pregunta, children }: { rotulo: string; pregunta: string; children: React.ReactNode }) {
  return (
    <Box component="section" sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2.5, px: { xs: 1.5, sm: 2 }, py: 1.5, minWidth: 0 }}>
      <Typography component="h3" sx={ROTULO}>{rotulo}</Typography>
      <Typography sx={{ ...NOTA, mb: 1.25 }}>{pregunta}</Typography>
      {children}
    </Box>
  )
}

/** Cuando una herramienta no tiene de qué hablar, lo dice en una línea y no deja un hueco. */
const Nada = ({ children }: { children: React.ReactNode }) => (
  <Typography sx={{ fontSize: 13, color: PALETA.textoSecundario }}>{children}</Typography>
)

export default function AnalisisTexto({ abierto, alCerrar, titulo, doc, otras }: {
  abierto: boolean
  alCerrar: () => void
  /** El nombre de la parte que se analiza, como sale en el PDF. */
  titulo: string
  /** El contenido TipTap de esta parte: el de ahora si el editor lo da, o el último guardado. */
  doc: unknown
  /** Las demás partes con texto, para comparar el vocabulario. */
  otras: { clave: string; titulo: string; doc: unknown }[]
}) {
  const [contra, setContra] = useState('')

  // Medir cuesta: solo se analiza con la ventana abierta, y `analizar` memoriza por contenido (su CACHE), así
  // que abrirla otra vez o volver a una parte ya vista no vuelve a contar nada.
  const a = useMemo(() => (abierto ? analizar(doc) : null), [abierto, doc])
  const otra = otras.find((x) => x.clave === contra)
  const comparacion = useMemo(() => {
    if (!a || !otra) return null
    const suyo = analizar(otra.doc)
    return { aqui: soloEnUna(a.texto, suyo.texto), alla: soloEnUna(suyo.texto, a.texto) }
  }, [a, otra])

  if (!a) return null
  const l = a.legibilidad
  const masLargaUnidad = a.unidades.reduce((m, u) => (u.palabras > m.palabras ? u : m), a.unidades[0] ?? { rotulo: '', palabras: 0 })
  const medianaUnidad = (() => {
    if (!a.unidades.length) return 0
    const ps = a.unidades.map((u) => u.palabras).sort((x, y) => x - y)
    return ps[Math.floor(ps.length / 2)]
  })()
  const recargada = medianaUnidad > 0 && masLargaUnidad.palabras > medianaUnidad * 2 ? masLargaUnidad : null
  const vecesNube = a.nube.length ? { max: a.nube[0].veces, min: a.nube[a.nube.length - 1].veces } : null

  return (
    <Dialog open={abierto} onClose={alCerrar} fullWidth maxWidth="md">
      <DialogTitle>
        <Typography component="span" sx={{ fontSize: 16, fontWeight: 600, lineHeight: 1.3, display: 'block' }}>De qué habla «{titulo}»</Typography>
        <Typography component="span" sx={{ ...NOTA, display: 'block' }}>
          {a.parrafos} {a.parrafos === 1 ? 'párrafo' : 'párrafos'} · {l.frases} {l.frases === 1 ? 'frase' : 'frases'}
        </Typography>
      </DialogTitle>
      <DialogContent sx={{ display: 'flex', flexDirection: 'column', gap: 1.5, pb: 2.5 }}>

        <Herramienta rotulo="La nube" pregunta="De qué habla lo que acaba de escribir. Sin las palabras vacías ni las que son la forma de la ley.">
          {!a.nube.length ? <Nada>Todavía no se repite ninguna palabra: el texto es muy corto para una nube.</Nada> : (
            <>
              {/* Alineadas por su línea de base: con tamaños distintos es lo único que las deja leer en renglones. */}
              <Box sx={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', columnGap: 1.25, rowGap: 0.5 }}>
                {a.nube.map((p) => (
                  <Typography key={p.palabra} component="span" lang="es" title={`${p.veces} ${p.veces === 1 ? 'vez' : 'veces'}`}
                    sx={{
                      fontSize: PASOS_NUBE[p.paso], lineHeight: 1.2,
                      fontWeight: p.paso >= 3 ? 700 : p.paso >= 2 ? 600 : 400,
                      // Tres colores del anfitrión, los tres probados contra el fondo: el tamaño solo no se ve
                      // en una pantalla pequeña.
                      color: p.paso >= 3 ? 'text.primary' : p.paso >= 1 ? PALETA.textoSecundario : PALETA.textoTenue,
                      overflowWrap: 'break-word', minWidth: 0,
                    }}>{p.palabra}</Typography>
                ))}
              </Box>
              {/* En el celular no hay cómo pasar el puntero: la clave del tamaño se dice con palabras. */}
              {vecesNube && vecesNube.max !== vecesNube.min && (
                <Typography sx={{ ...NOTA, mt: 1 }}>
                  El tamaño dice cuántas veces sale: de {vecesNube.min} la más pequeña a {vecesNube.max} «{a.nube[0].palabra}».
                </Typography>
              )}
            </>
          )}
        </Herramienta>

        <Herramienta rotulo="Los términos" pregunta="Si llama siempre igual a lo mismo: la técnica legislativa pide un concepto, un término.">
          {!a.expresiones.length ? <Nada>Ninguna expresión de dos palabras o más se repite.</Nada> : (
            <Box component="ol" sx={{ listStyle: 'none', m: 0, p: 0, display: 'flex', flexDirection: 'column' }}>
              {a.expresiones.map((e, i) => (
                <Box component="li" key={e.expresion}
                  sx={{ display: 'flex', alignItems: 'baseline', gap: 1, minHeight: { xs: 32, sm: 26 }, py: 0.25,
                    borderTop: i ? '1px solid' : 'none', borderColor: 'divider' }}>
                  <Typography sx={{ flex: 1, minWidth: 0, fontSize: 13, lineHeight: 1.4, overflowWrap: 'break-word' }}>{e.expresion}</Typography>
                  <Typography sx={{ fontSize: 12, color: PALETA.textoTenue, fontVariantNumeric: 'tabular-nums', flexShrink: 0 }}>{e.veces} veces</Typography>
                </Box>
              ))}
            </Box>
          )}
        </Herramienta>

        <Herramienta rotulo="Cómo se lee" pregunta="Si se entiende de una lectura, y cuál es la frase que conviene partir.">
          {!l.frases ? <Nada>Todavía no hay frases que medir.</Nada> : (
            <>
              <Box sx={{ display: 'grid', gap: 1, gridTemplateColumns: { xs: '1fr 1fr', sm: 'repeat(3, minmax(0, 1fr))' } }}>
                {/* De dónde sale el índice va en el texto al pasar, no en la pantalla: quien redacta mira la
                    cifra y el grado, no la fórmula. */}
                {([[`${l.inflesz}`, `INFLESZ · ${l.grado}`, 'Índice de perspicuidad de Szigriszt-Pazos en la escala INFLESZ, la hecha para el español: de 0 (muy difícil) a 100 (muy fácil).'],
                  [`${l.palabrasPorFrase}`, 'palabras por frase', 'Sin contar los rótulos («Artículo 5.»), que no son frases.'],
                  [`${l.silabasPorPalabra}`, 'sílabas por palabra', 'Cuanto más largas las palabras, más cuesta leer.']] as const).map(([cifra, nombre, porque]) => (
                  <Box key={nombre} sx={{ minWidth: 0 }} title={porque}>
                    <Typography sx={CIFRA}>{cifra.replace('.', ',')}</Typography>
                    <Typography sx={NOTA}>{nombre}</Typography>
                  </Box>
                ))}
              </Box>
              {l.masLarga && (
                <Typography sx={{ fontSize: 13, color: PALETA.textoSecundario, mt: 1.25, lineHeight: 1.45 }}>
                  La frase más larga tiene <b>{l.masLarga.palabras} palabras</b>: «{l.masLarga.comienzo}…».
                </Typography>
              )}
            </>
          )}
        </Herramienta>

        {/* Solo donde hay artículos o disposiciones: en la exposición de motivos no hay nada que medir así. */}
        {a.unidades.length > 1 && (
          <Herramienta rotulo="El largo de cada uno" pregunta="Si alguno quedó recargado frente a los demás: un artículo, una regla.">
            <Box component="ol" sx={{ listStyle: 'none', m: 0, p: 0, display: 'flex', flexDirection: 'column', gap: 0.5 }}>
              {a.unidades.map((u) => (
                <Box component="li" key={u.rotulo} sx={{ display: 'flex', alignItems: 'center', gap: 1, minHeight: { xs: 28, sm: 24 } }}>
                  <Typography noWrap sx={{ fontSize: 12, width: { xs: 76, sm: 92 }, flexShrink: 0, color: PALETA.textoSecundario }}>{u.rotulo}</Typography>
                  {/* Barra: elemento gráfico que informa, con su contraste propio (no es decoración). */}
                  <Box sx={{ flex: 1, minWidth: 0, height: 8, borderRadius: 1, bgcolor: PALETA.velo, overflow: 'hidden' }}>
                    <Box sx={{ width: `${Math.max(2, (u.palabras / masLargaUnidad.palabras) * 100)}%`, height: '100%',
                      bgcolor: recargada && u.rotulo === recargada.rotulo ? PALETA.aviso : PALETA.apagado }} />
                  </Box>
                  <Typography sx={{ fontSize: 12, width: 40, flexShrink: 0, textAlign: 'right', fontVariantNumeric: 'tabular-nums', color: PALETA.textoTenue }}>{u.palabras}</Typography>
                </Box>
              ))}
            </Box>
            {recargada && (
              <Typography sx={{ fontSize: 13, color: PALETA.aviso, mt: 1.25, lineHeight: 1.45 }}>
                {recargada.rotulo} dice {recargada.palabras} palabras; la mitad de los demás no pasa de {medianaUnidad}. Puede que lleve más de una regla.
              </Typography>
            )}
          </Herramienta>
        )}

        {otras.length > 0 && (
          <Herramienta rotulo="Frente a otra parte" pregunta="Si la exposición de motivos justifica lo que el articulado manda.">
            <TextField select size="small" fullWidth value={contra} label="Comparar con" onChange={(e) => setContra(e.target.value)}
              sx={{ maxWidth: { sm: 360 }, mb: contra ? 1.5 : 0, '& .MuiInputBase-root': { minHeight: { xs: 44, sm: 40 } } }}>
              <MenuItem value="">Ninguna</MenuItem>
              {otras.map((x) => <MenuItem key={x.clave} value={x.clave}>{x.titulo}</MenuItem>)}
            </TextField>
            {otra && comparacion && (
              <Box sx={{ display: 'grid', gap: 1.5, gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' } }}>
                {([[`Solo en «${titulo}»`, comparacion.aqui, `«${otra.titulo}» no lo nombra.`],
                  [`Solo en «${otra.titulo}»`, comparacion.alla, `«${titulo}» no lo nombra.`]] as const).map(([nombre, lista, vacio]) => (
                  <Box key={nombre} sx={{ minWidth: 0 }}>
                    <Typography sx={{ fontSize: 12, fontWeight: 600, mb: 0.5, lineHeight: 1.35 }}>{nombre}</Typography>
                    {!lista.length ? <Typography sx={NOTA}>Nada que la otra no diga. {vacio}</Typography> : (
                      <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
                        {lista.map((x) => (
                          <Box component="li" key={x.palabra} sx={{ display: 'flex', alignItems: 'baseline', gap: 1, py: 0.1 }}>
                            <Typography sx={{ flex: 1, minWidth: 0, fontSize: 13, overflowWrap: 'break-word' }}>{x.palabra}</Typography>
                            <Typography sx={{ fontSize: 12, color: PALETA.textoTenue, fontVariantNumeric: 'tabular-nums' }}>{x.veces}</Typography>
                          </Box>
                        ))}
                      </Box>
                    )}
                  </Box>
                ))}
              </Box>
            )}
          </Herramienta>
        )}
      </DialogContent>
    </Dialog>
  )
}
