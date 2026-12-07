/**
 * LOS DATOS DEL FORMULARIO ENTRE PANTALLAS (2026-10-29): una sola fuente de verdad, lo guardado.
 *
 * Edison: «cambio el cargo en Word, paso a Formulario y está; vuelvo a Word y volvió al valor anterior». En vivo había
 * dos copias de los datos (lo guardado y el mapa `campos` de Yjs, que Word nunca escribía) y cada pantalla guardaba
 * todos los suyos sin comparar versiones: la que tenía uno viejo lo devolvía. Ahora el cuerpo es lo único que viaja por
 * Yjs; los datos van siempre por el guardado, con la base sobre la que se editó (`campos_base`), y el servidor aplica
 * solo lo que cambió (`servicios/colab.fusionar_campos`). Aquí, lo que cada pantalla hace con lo que guardaron otros.
 */

export type Campos = Record<string, string>

// Campo ausente y campo vacío valen lo mismo (como en el servidor).
const texto = (v: unknown): string => (v == null ? '' : String(v))

/**
 * Lo guardado (por otra pantalla, o la respuesta del propio guardado ya normalizada) entra en cada campo que esta
 * pantalla no cambió desde `base`; lo que la persona escribió y aún no se guardó se queda. Pura.
 */
export function traerGuardados(locales: Campos, base: Campos, guardados: Campos): Campos {
  const salida: Campos = { ...locales }
  for (const clave of new Set([...Object.keys(base), ...Object.keys(guardados)])) {
    if (texto(locales[clave]) !== texto(base[clave])) continue
    if (clave in guardados) salida[clave] = texto(guardados[clave])
    else delete salida[clave]
  }
  return salida
}

/** ¿Trae lo guardado algo distinto de la base? (si no, no hay nada que traer ni que avisar). */
export function cambiaronGuardados(base: Campos, guardados: Campos): boolean {
  for (const clave of new Set([...Object.keys(base), ...Object.keys(guardados)])) {
    if (texto(base[clave]) !== texto(guardados[clave])) return true
  }
  return false
}
