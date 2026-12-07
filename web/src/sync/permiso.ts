// El permiso de Chrome sobre una carpeta y los topes de espera de la sincronización (2026-11-23). Sin dependencias,
// para probarlo con node --test (pruebas/permiso.test.ts).

/**
 * La promesa, o `alVencer` si no resuelve en `ms` (2026-11-23). Una llamada del navegador que espera a la persona o a
 * un disco que no contesta no puede dejar la pantalla en «0 / 0» sin decir nada. Pura.
 */
export function conTope<T>(promesa: Promise<T>, ms: number, alVencer: T): Promise<T> {
  let plazo: ReturnType<typeof setTimeout> | undefined
  const vencido = new Promise<T>((resolver) => {
    plazo = setTimeout(() => resolver(alVencer), ms)
  })
  return Promise.race([promesa, vencido]).finally(() => clearTimeout(plazo))
}

/** Lo que se espera a que la persona conteste el permiso de Chrome antes de decirle qué hacer. */
export const ESPERA_PERMISO_MS = 60_000
/** Lo que se espera a que la carpeta (un USB, una carpeta de red o de OneDrive) conteste. */
export const ESPERA_CARPETA_MS = 15_000

export type Permiso = 'concedido' | 'negado' | 'sin_respuesta'

/**
 * Permiso de lectura y escritura sobre la carpeta. La primera vez de cada sesión el navegador lo pide (requiere un
 * gesto del usuario); luego lo recuerda. Si Chrome lo pregunta y nadie contesta (el aviso es pequeño, junto a la barra
 * de direcciones, y en la ventana instalada a veces no se ve), `requestPermission` no termina nunca: la secretaria se
 * quedó días en «0 / 0» sin un solo mensaje (2026-11-23). Con el tope, se le dice qué hacer.
 */
export async function pedirPermiso(
  dir: FileSystemDirectoryHandle,
  esperaMs = ESPERA_PERMISO_MS,
): Promise<Permiso> {
  const opts: FileSystemHandlePermissionDescriptor = { mode: 'readwrite' }
  try {
    if ((await dir.queryPermission?.(opts)) === 'granted') return 'concedido'
    const pedido = Promise.resolve(dir.requestPermission?.(opts)).then((p): Permiso => (p === 'granted' ? 'concedido' : 'negado'))
    return await conTope(pedido, esperaMs, 'sin_respuesta' as Permiso)
  } catch {
    return 'negado'
  }
}

/**
 * Qué hacer cuando Chrome no dio el permiso (2026-11-23). Volver a elegir la carpeta lo concede en el mismo selector,
 * sin el aviso aparte que se puede quedar sin contestar. Pura.
 */
export function textoSinPermiso(carpeta: string, sinRespuesta: boolean): string {
  const causa = sinRespuesta
    ? `Chrome no respondió al pedir permiso para escribir en «${carpeta}».`
    : `Chrome no dio permiso para escribir en «${carpeta}».`
  return `${causa} Pulse «Cambiar carpeta», elija otra vez «${carpeta}» y acepte «Ver y editar archivos»: así el permiso queda dado ahí mismo.`
}
