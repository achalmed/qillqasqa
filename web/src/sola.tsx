/**
 * Qillqasqa SOLA en el navegador (fase 10.2b Q6b-4, 2026-10-21): la cáscara mínima de Tiqsi con sus tres módulos web
 * (Gestión documental, Proyectos de ley y la Semana de representación) y una barra para pasar de uno a otro, contra el
 * anfitrión mínimo del backend (backend/app/qillqasqa_sola.py, QILLQASQA_WEB). No importa nada de Qillqa: ni su marco,
 * ni su sesión, ni su menú; lo que solo tiene Qillqa (el directorio, el chat, la presencia, la Mediateca…) no aparece.
 * Se construye con `npx vite build --config vite.qillqasqa.config.ts`.
 */
import { createRoot } from 'react-dom/client'
import { CascaronMinimo } from '@qillqa/tiqsi/minimo'
import { QILLQASQA } from './componentes/qillqasqa/modulo'

createRoot(document.getElementById('root')!).render(<CascaronMinimo modulos={QILLQASQA} nombre="Qillqasqa" />)
