/**
 * PARTES EDITABLES de un proyecto de ley (2026-10-19): lógica pura de mover y arrastrar, sin React,
 * para `componentes/PartesProyecto.tsx` y sus pruebas (`pruebas/partesProyecto.test.ts`). Espejo de
 * las reglas de la API (`backend/app/servicios/proyectos_partes.py`): los grupos no se cruzan, las
 * partes fijas de la fórmula legal y el título de la ley no se mueven.
 */

/** Lo que hace falta saber de cada parte (subconjunto de lo que la API devuelve). */
export interface ParteBasica {
  clave: string
  titulo: string
  grupo: string
  obligatoria: boolean
  /** Su lugar lo fija la técnica legislativa (plantilla, fórmula legal): no se arrastra. */
  fija?: boolean
  /** Apagada: conserva su texto, su historia y su sitio, pero no se imprime (ni PDF ni Word). */
  apagada?: boolean
  palabras?: number
}

export const esTitulo = (p: ParteBasica) => p.clave === 'titulo'

/**
 * ¿Se puede APAGAR esta parte (dejar de imprimirla conservándola)? Espejo de
 * `servicios/proyectos_partes.se_apaga`, donde está el porqué: se apaga todo menos lo obligatorio
 * (el título de la ley y la parte sustantiva), porque sin ello no hay proposición que presentar.
 * Aquí para que la pantalla lo diga ANTES, en vez de traducir el 422 del servidor. Pura.
 */
export const seApaga = (p: ParteBasica) => !(p.obligatoria || esTitulo(p))

/**
 * Las secciones de la exposición de motivos que el ARTÍCULO 106 del Reglamento de la Cámara de
 * Diputados enumera, por su clave. Espejo de `latex/proyecto_ley.ARTICULO_106`. Apagarlas no se
 * impide (el contenido de la exposición varía según el proyecto), pero se pregunta antes y el
 * generador lo avisa con las palabras del artículo: el día que se presenta el proyecto, su ausencia
 * no puede pasar inadvertida.
 */
export const ARTICULO_106 = ['problema', 'evidencia', 'objetivos', 'fundamentos', 'antecedentes',
  'sectores', 'efecto', 'costo-beneficio', 'ambiental']

export const laExigeElArticulo106 = (p: ParteBasica) => ARTICULO_106.includes(p.clave)

/** ¿Se puede mover `clave` a la posición de `destino` (mismo grupo, fijas quietas)? Pura. */
export function puedeMover(partes: ParteBasica[], clave: string, destino: string): boolean {
  const a = partes.find((x) => x.clave === clave)
  const b = partes.find((x) => x.clave === destino)
  return Boolean(a && b && a !== b && !a.fija && a.grupo === b.grupo && !esTitulo(a))
}

/** El orden resultante de poner `clave` donde está `destino`. Pura. */
export function moverA(partes: ParteBasica[], clave: string, destino: string): string[] {
  const claves = partes.map((x) => x.clave)
  const i = claves.indexOf(clave)
  const j = claves.indexOf(destino)
  if (i < 0 || j < 0 || i === j) return claves
  const sin = claves.filter((c) => c !== clave)
  sin.splice(j, 0, clave)
  return sin
}
