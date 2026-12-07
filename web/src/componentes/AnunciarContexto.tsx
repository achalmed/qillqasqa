/**
 * LO QUE ESTA PANTALLA SABE de lo que se está haciendo (2026-11-24): lo anuncia con un evento de la página y el anfitrión lo usa
 * si quiere (en Qillqa, Qinti, la compañera: frontend/src/qinti.ts). Sin dependencia entre módulos; solo lo que ya se calculó
 * para la propia pantalla. Al salir, lo retira.
 */
import { useEffect, useRef } from 'react'

export interface AyudaContexto { id: string; texto: string; alAbrir: () => void }

export default function AnunciarContexto({ clave, titulo, notas, herramientas }: { clave: string; titulo: string; notas: AyudaContexto[]; herramientas: AyudaContexto[] }) {
  // Las funciones cambian en cada dibujo: se anuncia solo cuando cambia lo que se lee, y se llama siempre a la última.
  const ultimo = useRef({ notas, herramientas })
  ultimo.current = { notas, herramientas }
  const firma = JSON.stringify([clave, titulo, notas.map((x) => [x.id, x.texto]), herramientas.map((x) => [x.id, x.texto])])
  useEffect(() => {
    const vivas = (lista: 'notas' | 'herramientas') => ultimo.current[lista].map(({ id, texto }) => ({ id, texto, alAbrir: () => ultimo.current[lista].find((x) => x.id === id)?.alAbrir() }))
    window.dispatchEvent(new CustomEvent('qillqa:contexto', { detail: { clave, titulo, notas: vivas('notas'), herramientas: vivas('herramientas') } }))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [firma])
  useEffect(() => () => { window.dispatchEvent(new CustomEvent('qillqa:contexto', { detail: null })) }, [])
  return null
}
