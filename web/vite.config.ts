// Qillqasqa SOLA (fase 10.2b Q6b-4; en su repositorio desde el 2026-10-22): una página con la cáscara mínima de Tiqsi y
// sus tres módulos, que sirve el anfitrión mínimo del backend (QILLQASQA_WEB=web/dist). Desde la raíz:
// `npm run web:construir` (o `npm run web` con la API sola en 8040).
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const aqui = (ruta: string) => fileURLToPath(new URL(ruta, import.meta.url))

export default defineConfig({
  root: aqui('./sola'),
  plugins: [react()],
  // Tiqsi web llega por enlace: sin seguirlo, sus importaciones de React y MUI se resuelven aquí (una sola copia).
  resolve: { preserveSymlinks: true },
  build: { outDir: aqui('./dist'), emptyOutDir: true, chunkSizeWarningLimit: 1600 },
  server: { port: 5308, strictPort: true, proxy: { '/api': { target: 'http://127.0.0.1:8040', ws: true } } },
})
