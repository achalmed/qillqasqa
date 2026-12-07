/**
 * LA SESIÓN DE ESTE NAVEGADOR (2026-11-28).
 *
 * Montado en Qillqa, el token se guarda con la clave `qillqa_token`: leerlo de ahí es cosa de este archivo, y
 * entenderlo, de `@qillqa/tiqsi/sesion`, que lo hace una sola vez para todos los módulos y tiene sus pruebas.
 * Esta es la única puerta: quien necesite saber quién está en sesión la importa, en vez de volver a decodificar
 * el token a mano (se había escrito seis veces, y tres de esas copias se saltaban la conversión de base64url).
 *
 * Pendiente (2026-11-28): un módulo de Tiqsi no debería conocer la clave de su anfitrión, sino pedirle el token
 * por el contrato (`anfitrionWeb().token()`); corriendo solo, la cáscara mínima lo guarda como `tiqsi_token` y
 * esto devolvería null. Se deja igual que antes para no cambiar de fuente en producción.
 */
import { idDeJWT } from '@qillqa/tiqsi/sesion'

/** El id de mi cuenta, o null si no hay sesión legible. Nunca empata con un id real cuando no se pudo leer. */
export const miId = (): number | null => idDeJWT(localStorage.getItem('qillqa_token'))
