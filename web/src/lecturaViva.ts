/**
 * Leer DEL SERVIDOR, sin la copia del equipo (2026-12-14). El anfitrión responde una lectura con lo guardado en el
 * equipo si el servidor tarda más de 0,9 s (Qillqa: `api.ts`), y eso está bien al abrir una pantalla; justo después de
 * escribir, no: el estado que acaba de cambiar se vería como antes hasta refrescar (Edison: «subí su constancia pero
 * su estado no se actualiza»). Una lectura con `signal` va siempre al servidor: `api(ruta, viva())`.
 */
export const viva = (): RequestInit => ({ signal: new AbortController().signal })
