/**
 * «Algo cambió en los documentos», entre pestañas del mismo navegador (2026-10-26, Edison: «cuando se abre el
 * borrador no aparece automáticamente en la bandeja; hay que refrescar»). Quien crea, guarda o duplica avisa; la
 * bandeja escucha y vuelve a leer la lista. BroadcastChannel no llega a la misma pestaña (ahí la bandeja se monta de
 * nuevo al volver) ni a otros equipos (para eso la bandeja relee al volver a la pestaña y cada minuto).
 */
const canal: BroadcastChannel | null = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('qillqa-documentos') : null

export function avisarCambioDocumentos(): void {
  try {
    canal?.postMessage('cambio')
  } catch {
    /* sin canal: la bandeja relee sola al volver a la pestaña */
  }
}

/** Llama a `f` cuando otra pestaña avisa un cambio; devuelve cómo dejar de escuchar. */
export function alCambiarDocumentos(f: () => void): () => void {
  if (!canal) return () => {}
  const oyente = () => f()
  canal.addEventListener('message', oyente)
  return () => canal.removeEventListener('message', oyente)
}
