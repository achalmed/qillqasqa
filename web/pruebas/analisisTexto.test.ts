/**
 * Pruebas de `src/analisisTexto.ts` (2026-12-01): las reglas que no se ven en pantalla pero deciden si lo que
 * se muestra es verdad. El caso de verdad es el texto del proyecto 10 (PL-2026-010), de donde salen los
 * ejemplos: «institución educativa» ×30, el artículo 5 recargado y la defensoría que los fundamentos nombran
 * y el articulado no.
 */
import { strict as assert } from 'node:assert'
import { describe, it } from 'node:test'
import {
  PASOS_NUBE, analizar, bloques, esEncabezado, expresiones, firma, frases, gradoInflesz, legibilidad, llano,
  memorizados, nube, palabras, silabas, soloEnUna, unidades,
} from '../src/analisisTexto.ts'

/** Un documento TipTap de párrafos, como el que guarda el editor. */
const doc = (...textos: string[]) => ({
  type: 'doc',
  content: textos.map((t) => ({ type: 'paragraph', content: t ? [{ type: 'text', text: t }] : [] })),
})

describe('tildes y mayúsculas no parten una palabra', () => {
  it('las agrupa y muestra la forma más escrita', () => {
    const n = nube('Educación educación EDUCACIÓN educacion estudiante estudiante')
    assert.equal(n.length, 2)
    assert.equal(n[0].palabra, 'educación')
    assert.equal(n[0].veces, 4)
  })

  it('a igualdad de escrituras muestra la de media frase, no la que abría una', () => {
    assert.equal(nube('Reclamo del reclamo')[0].palabra, 'reclamo')
  })

  it('llano quita las tildes y la diéresis queda como letra, no como tilde', () => {
    assert.equal(llano('ÁÉÍÓÚñ'), 'aeioun')
    assert.equal(llano('vergüenza'), 'verguenza')
  })
})

describe('la nube deja fuera lo que no dice de qué habla', () => {
  it('sin palabras vacías del español', () => {
    assert.deepEqual(nube('para que desde entre cuando mientras'), [])
  })

  it('sin las palabras que son la forma de la ley', () => {
    const palabrasDe = nube('Artículo disposiciones complementarias transitorias estudiante estudiante').map((x) => x.palabra)
    assert.deepEqual(palabrasDe, ['estudiante'])
  })

  it('sin cifras sueltas: no son palabras', () => {
    assert.deepEqual(nube('30512 2026 1000 estudiante estudiante').map((x) => x.palabra), ['estudiante'])
  })

  it('la palabra que sale UNA vez no entra: no es de lo que habla el texto', () => {
    // En una parte corta se acaban las repetidas y la cola se llenaba de palabras sueltas en orden
    // alfabético («Ayacucho, Ayala, bachiller…»), que es el abecedario, no el tema.
    const n = nube('estudiante estudiante Ayacucho Ayala bachiller competencia Condorcunca')
    assert.deepEqual(n.map((x) => x.palabra), ['estudiante'])
  })

  it('sin ninguna palabra repetida no hay nube que mostrar', () => {
    assert.deepEqual(nube('cada palabra distinta aparece solamente'), [])
  })

  it('los pasos van del más chico al más grande y son los de la escala', () => {
    const n = nube('aaaa '.repeat(10) + 'bbbb '.repeat(5) + 'cccc')
    assert.equal(n[0].paso, PASOS_NUBE.length - 1)
    assert.equal(n[n.length - 1].paso, 0)
    assert.ok(n.every((x) => Number.isInteger(PASOS_NUBE[x.paso])), 'todo paso existe en la escala')
  })

  it('todas igual de frecuentes: ninguna manda, van al paso del medio', () => {
    const n = nube('aaaa aaaa bbbb bbbb cccc cccc dddd dddd')
    assert.ok(n.every((x) => x.paso === 2), 'una nube a gritos no dice nada')
  })
})

describe('un término no empieza ni acaba en palabra vacía', () => {
  const texto = [
    'La institución educativa entrega el documento.',
    'El estudiante reclama a la institución educativa.',
    'Corresponde a la institución educativa resolver.',
  ].join('\n')

  it('las variantes con artículo o preposición se cuentan juntas, con la cuenta verdadera', () => {
    const e = expresiones(texto)
    const ie = e.filter((x) => llano(x.expresion).includes('institucion educativa'))
    assert.equal(ie.length, 1, 'una sola fila, no tres')
    assert.equal(ie[0].expresion, 'institución educativa')
    assert.equal(ie[0].veces, 3)
  })

  it('la conjunción de en medio se conserva', () => {
    const e = expresiones('Ministerio de Economía y Finanzas. El Ministerio de Economía y Finanzas informa.')
    assert.ok(e.some((x) => x.expresion === 'Ministerio de Economía y Finanzas'), JSON.stringify(e))
  })

  it('una letra sola corta el término: la «S» de «S/» no se pega a las palabras', () => {
    const e = expresiones('Cuesta S/ 100 al año y S/ 100 al año.')
    assert.ok(!e.some((x) => /\bS\b/.test(x.expresion)), JSON.stringify(e))
  })

  it('lo que solo sale dentro de algo más largo e igual de frecuente no se repite', () => {
    const e = expresiones('tasa social de descuento. La tasa social de descuento manda.')
    assert.deepEqual(e.map((x) => x.expresion), ['tasa social de descuento'])
  })

  it('no cruza el punto ni la coma: dos frases no forman un término', () => {
    assert.deepEqual(expresiones('Queda el órgano. El órgano resuelve. Queda el órgano. El órgano resuelve.')
      .filter((x) => llano(x.expresion) === 'organo queda'), [])
  })
})

describe('las sílabas, que es lo que mide el índice', () => {
  it('cuenta los núcleos vocálicos', () => {
    for (const [palabra, n] of [['ley', 1], ['estudiante', 4], ['educación', 4], ['institución', 4],
      ['procedimiento', 5], ['a', 1], ['buey', 1], ['aire', 2]] as const) {
      assert.equal(silabas(palabra), n, palabra)
    }
  })

  it('dos vocales fuertes seguidas son hiato, no diptongo', () => {
    assert.equal(silabas('caos'), 2)
    assert.equal(silabas('aorta'), 3)
  })

  it('la débil con tilde rompe el diptongo', () => {
    assert.equal(silabas('leído'), 3)
    assert.equal(silabas('país'), 2)
    assert.equal(silabas('reino'), 2)
  })

  it('una palabra sin vocal vale una sílaba y no cero', () => {
    assert.equal(silabas('ss'), 1)
  })
})

describe('las frases', () => {
  it('el punto del número del artículo no acaba una frase', () => {
    const f = frases('Artículo 5. El estudiante tiene derecho a reclamar.')
    assert.equal(f.length, 1, JSON.stringify(f))
  })

  it('el punto tras el número de una ley sí la acaba', () => {
    const f = frases('Se aplica la Ley 30512. El estudiante reclama.')
    assert.equal(f.length, 2, JSON.stringify(f))
  })

  it('ni la abreviatura ni la letra sola la acaban', () => {
    assert.equal(frases('Lo dice el art. 133 de la ley.').length, 1)
    assert.equal(frases('Según el D. S. 012 el plazo corre.').length, 1)
  })

  it('cada bloque empieza frase: dos párrafos nunca son una sola', () => {
    assert.equal(frases('Primer párrafo sin punto\nSegundo párrafo sin punto').length, 2)
  })

  it('la raya de una disposición corta la frase, y su rótulo no es una frase', () => {
    const f = frases('Primera.—Vigencia de la ley. Entra al día siguiente.')
    assert.deepEqual(f, ['Vigencia de la ley.', 'Entra al día siguiente.'], JSON.stringify(f))
  })

  it('el rótulo de un artículo tampoco cuenta como frase', () => {
    // Contarlo falseaba el promedio: las palabras por frase salían más bajas y el índice, mejor de lo que es.
    assert.deepEqual(frases('Artículo 1.\nObjeto\nEsta ley establece el estatuto.'), ['Esta ley establece el estatuto.'])
  })
})

describe('cómo se lee', () => {
  it('la frase corta y llana se lee fácil; la larga y de palabras largas, no', () => {
    const facil = legibilidad('El plazo es de dos días. La ley es clara. Todo el mundo la lee.')
    const dificil = legibilidad('La institucionalización de los procedimientos administrativos disciplinarios '
      + 'correspondientes a las instituciones educativas requiere la implementación de mecanismos de '
      + 'participación institucionalizada conforme a la reglamentación correspondiente.')
    assert.ok(facil.inflesz > dificil.inflesz, `${facil.inflesz} debería pasar a ${dificil.inflesz}`)
    assert.ok(facil.palabrasPorFrase < dificil.palabrasPorFrase)
  })

  it('señala la frase más larga y por dónde empieza', () => {
    const l = legibilidad('Corta. Esta otra frase tiene bastantes más palabras que la primera de todas.')
    assert.equal(l.masLarga?.palabras, 12)
    assert.ok(l.masLarga?.comienzo.startsWith('Esta otra frase'))
  })

  it('el rótulo no arrastra el promedio ni mejora el índice', () => {
    // El error que más engaña: contando «PRIMERA.» y «Supletoriedad» como frases, el promedio baja y el texto
    // se declara más legible de lo que es. Las dos frases de verdad son las mismas en los dos textos, así que
    // el promedio y el índice tienen que salir iguales; con los rótulos contados saldrían mejores.
    const dos = 'Las instituciones educativas adecuan su reglamento interno al estatuto del estudiante dentro '
      + 'del plazo de noventa días hábiles. El Ministerio de Educación aprueba las disposiciones complementarias '
      + 'que resulten necesarias para la aplicación de esta ley.'
    const conRotulos = legibilidad(`PRIMERA.\nSupletoriedad\n${dos}`)
    const sinRotulos = legibilidad(dos)
    assert.equal(conRotulos.frases, sinRotulos.frases, 'los rótulos no son frases')
    assert.equal(conRotulos.palabrasPorFrase, sinRotulos.palabrasPorFrase)
    assert.equal(conRotulos.inflesz, sinRotulos.inflesz)
    assert.equal(conRotulos.frases, 2)
  })

  it('un texto sin nada no inventa un índice', () => {
    const l = legibilidad('')
    assert.equal(l.frases, 0)
    assert.equal(l.inflesz, 0)
    assert.equal(l.masLarga, null)
  })

  it('el grado sale de la escala INFLESZ', () => {
    assert.equal(gradoInflesz(85), 'muy fácil')
    assert.equal(gradoInflesz(60), 'normal')
    assert.equal(gradoInflesz(45), 'algo difícil')
    assert.equal(gradoInflesz(30), 'muy difícil')
  })

  it('el índice nunca se sale de 0 a 100', () => {
    const larguísima = legibilidad(`Palabra ${'institucionalizadamente '.repeat(200)}final`)
    assert.ok(larguísima.inflesz >= 0 && larguísima.inflesz <= 100, String(larguísima.inflesz))
  })
})

describe('un encabezado no es una frase, mida lo que mida', () => {
  it('el rótulo con su epígrafe es encabezado; con prosa detrás, no', () => {
    for (const bloque of ['Artículo 2. Finalidad', 'Artículo 1. Objeto de la ley', 'Artículo 7-A.- Objeto',
      'Artículo I. Principios', 'PRIMERA. Supletoriedad', 'PRIMERA. Concordancia con el comité de defensa del estudiante']) {
      assert.equal(esEncabezado(bloque), true, bloque)
    }
    for (const bloque of ['Artículo 12. Ámbito. La presente ley se aplica.', 'Esta ley se aplica al estudiante.',
      'Artículo 12 de la Ley 30512 se modifica conforme a lo siguiente.', 'Única forma de pedirlo es por escrito.']) {
      assert.equal(esEncabezado(bloque), false, bloque)
    }
  })

  it('el epígrafe LARGO también queda fuera, que es lo que el mínimo de tres dejaba pasar', () => {
    // Medido sobre el articulado del PL-2026-010: de dieciséis rótulos, el mínimo de tres solo quitaba los dos
    // de dos palabras y dejaba catorce sobreviviendo como frases cortas, cada una tirando del promedio.
    const texto = 'Artículo 8. Prohibición de retener documentos académicos\nLa institución educativa entrega el '
      + 'documento académico que el estudiante solicita dentro del plazo de quince días hábiles.'
    assert.deepEqual(frases(texto).length, 1, JSON.stringify(frases(texto)))
    assert.ok(!frases(texto)[0].startsWith('Artículo 8'))
  })

  it('quitar los encabezados sube el promedio y empeora el índice, que es la verdad', () => {
    const prosa = 'La institución educativa entrega el documento académico que el estudiante solicita dentro del '
      + 'plazo de quince días hábiles contados desde la presentación de la solicitud correspondiente.'
    const conEncabezado = legibilidad(`Artículo 8. Prohibición de retener documentos académicos\n${prosa}`)
    const solaProsa = legibilidad(prosa)
    assert.equal(conEncabezado.palabrasPorFrase, solaProsa.palabrasPorFrase)
    assert.equal(conEncabezado.inflesz, solaProsa.inflesz)
    assert.equal(conEncabezado.frases, 1)
  })

  it('el rótulo de una modificatoria no es encabezado: su párrafo es prosa', () => {
    const texto = 'Artículo 12 de la Ley 30512 se modifica conforme al texto siguiente, que recoge el derecho '
      + 'del estudiante a la defensa en el procedimiento sancionador.'
    assert.equal(frases(texto).length, 1)
  })
})

describe('el largo de cada artículo', () => {
  it('reparte las palabras entre los artículos y deja fuera lo de antes del primero', () => {
    const u = unidades(bloques(doc(
      'Texto suelto antes del primer artículo.',
      'Artículo 1. Objeto',
      'Esta ley establece el estatuto de derechos.',
      'Artículo 2. Finalidad',
      'Dos.',
    )))
    assert.deepEqual(u.map((x) => x.rotulo), ['Artículo 1', 'Artículo 2'])
    // El número no se cuenta (una cifra suelta no es palabra): «Artículo Objeto» son 2, más las 7 del cuerpo.
    assert.equal(u[0].palabras, 2 + 7)
    assert.equal(u[1].palabras, 2 + 1)
  })

  it('las disposiciones se cuentan por su ordinal, con tilde o sin ella y en mayúsculas', () => {
    const u = unidades(bloques(doc('PRIMERA. Vigencia', 'Entra en vigor.', 'Séptima.—Reglamento', 'Se reglamenta.')))
    assert.deepEqual(u.map((x) => x.rotulo), ['PRIMERA', 'Séptima'])
  })

  it('un párrafo que empieza en «Única forma» no es una disposición: falta su puntuación', () => {
    assert.deepEqual(unidades(bloques(doc('Única forma de pedirlo es por escrito.'))), [])
  })

  it('el título preliminar numera en romanos, y ahí también se reparten las palabras', () => {
    // Así se escribió el preliminar del PL-2026-010 (Manual de Técnica Legislativa, cap. VI, p. 61: los
    // artículos del título preliminar se identifican con números romanos). Con la regla en cifras solamente,
    // la herramienta del largo salía vacía justo en esa parte.
    const u = unidades(bloques(doc(
      'Artículo I. Principios del estatuto del estudiante',
      'El estatuto se rige por los principios siguientes.',
      'Artículo II. Aplicación inmediata y directa',
      'Dos.',
      'Artículo III: Interpretación más favorable al estudiante',
      'Tres.',
    )))
    assert.deepEqual(u.map((x) => x.rotulo), ['Artículo I', 'Artículo II', 'Artículo III'])
    // Al revés que la cifra, el romano SÍ cuenta como palabra: es una letra. «Artículo I Principios del
    // estatuto del estudiante» son 7, más las 8 del cuerpo.
    assert.equal(u[0].palabras, 7 + 8)
  })

  it('«Artículo Importante» no es el artículo I: al romano le falta su puntuación', () => {
    assert.deepEqual(unidades(bloques(doc('Artículo Importante para todos.'))), [])
    assert.deepEqual(unidades(bloques(doc('Artículo Vigente. Algo más.'))), [])
  })

  it('una modificatoria que nombra un artículo no lo rotula', () => {
    // «Artículo 12 de la Ley 30512 se modifica…» salía como el rótulo del «Artículo 12 d»: la bandera de
    // mayúsculas y minúsculas le dejaba tomar la «d» de «de» como la letra del artículo bis.
    assert.deepEqual(unidades(bloques(doc('Artículo 12 de la Ley 30512 se modifica en los términos siguientes.'))), [])
  })

  it('el rótulo vale con su puntuación o al final del bloque, y la letra del bis se conserva', () => {
    const u = unidades(bloques(doc('Artículo 7-A.- Garantía', 'Una.', 'Artículo 8')))
    assert.deepEqual(u.map((x) => x.rotulo), ['Artículo 7-A', 'Artículo 8'])
  })
})

describe('lo que una parte dice y la otra no', () => {
  const articulado = 'El comité de defensa del estudiante resuelve. El comité de defensa atiende la queja.'
  const fundamentos = 'La defensoría del estudiante del artículo 133. La defensoría es el modelo.'

  it('encuentra los dos nombres de una misma cosa, que es el defecto que se busca', () => {
    assert.ok(soloEnUna(articulado, fundamentos).some((x) => x.palabra === 'comité'))
    assert.ok(soloEnUna(fundamentos, articulado).some((x) => x.palabra === 'defensoría'))
  })

  it('no señala lo que la otra sí dice, aunque lo escriba con otra tilde o mayúscula', () => {
    assert.deepEqual(soloEnUna('Estudiante estudiante', 'ESTUDIANTE'), [])
  })

  it('lo que sale una sola vez no se señala: es ruido, no un término de la parte', () => {
    assert.deepEqual(soloEnUna('pasajero', 'otra cosa'), [])
  })
})

describe('medir cuesta: se memoriza por contenido', () => {
  it('el mismo contenido devuelve el MISMO objeto, sin volver a contar', () => {
    const d = doc('El estudiante de la institución educativa reclama ante el comité.')
    const uno = analizar(d)
    const otro = analizar(JSON.parse(JSON.stringify(d)))
    assert.equal(uno, otro, 'un documento igual no se vuelve a analizar')
  })

  it('un texto distinto se vuelve a contar', () => {
    assert.notEqual(analizar(doc('Uno uno uno.')), analizar(doc('Dos dos dos.')))
  })

  it('la memoria no crece sin tope', () => {
    for (let i = 0; i < 40; i += 1) analizar(doc(`Texto número ${i} con su propio contenido distinto.`))
    assert.ok(memorizados() <= 8, `caben ocho y hay ${memorizados()}`)
  })

  it('dos textos distintos no comparten firma', () => {
    assert.notEqual(firma('institución educativa'), firma('institución educativo'))
  })
})

describe('los bloques del documento', () => {
  it('cada párrafo es un bloque y los vacíos no cuentan', () => {
    assert.deepEqual(bloques(doc('Uno.', '', 'Dos.')).map((b) => b.texto), ['Uno.', 'Dos.'])
  })

  it('el texto citado de otra norma no se pierde ni se parte', () => {
    const b = bloques({
      type: 'doc',
      content: [{ type: 'blockquote', content: [{ type: 'paragraph', content: [{ type: 'text', text: 'Artículo 133 de la Ley 30220.' }] }] }],
    })
    assert.deepEqual(b.map((x) => x.texto), ['Artículo 133 de la Ley 30220.'])
  })

  it('un párrafo con negrita en medio es UNA palabra, no dos', () => {
    const b = bloques({
      type: 'doc',
      content: [{ type: 'paragraph', content: [
        { type: 'text', text: 'estudi' },
        { type: 'text', marks: [{ type: 'bold' }], text: 'ante' },
      ] }],
    })
    assert.deepEqual(palabras(b[0].texto), ['estudiante'])
  })
})
