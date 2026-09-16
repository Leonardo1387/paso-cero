import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFileSync, writeFileSync } from 'fs'
import { resolve } from 'path'

// Plugin: inyecta un BUILD_ID unico en dist/sw.js despues de compilar.
// public/sw.js se copia tal cual a dist/; aqui reemplazamos el
// placeholder __BUILD_ID__ por un timestamp para que CACHE_NAME cambie
// en cada build y el handler 'activate' borre los caches viejos.
function swBuildId() {
  return {
    name: 'sw-build-id',
    apply: 'build',
    closeBundle() {
      const swPath = resolve('dist/sw.js')
      try {
        let src = readFileSync(swPath, 'utf8')
        src = src.replace(/__BUILD_ID__/g, Date.now().toString())
        writeFileSync(swPath, src)
        // eslint-disable-next-line no-console
        console.log('[sw-build-id] CACHE_NAME versionado en dist/sw.js')
      } catch (e) {
        // dist/sw.js puede no existir si no hay public/sw.js; no es fatal.
      }
    },
  }
}

// En dev: proxy hacia uvicorn local (evita CORS y hardcodear localhost:8000).
// En prod: VITE_API_URL=https://tu-api.railway.app en las env vars de Railway/Vercel.
export default defineConfig({
  plugins: [react(), swBuildId()],
  server: {
    host: true,            // escucha en 0.0.0.0 (necesario para tunel/LAN)
    // Permite que el tunel publico (cloudflared) y la LAN sirvan la app sin que
    // Vite bloquee el Host header. 'trycloudflare.com' cubre los quick tunnels.
    allowedHosts: ['.trycloudflare.com', '.ngrok-free.app', '.loca.lt', 'localhost'],
    proxy: {
      '/consulta': 'http://localhost:8000',
      '/salud':    'http://localhost:8000',
      '/audio':    'http://localhost:8000',
      '/usuario':  'http://localhost:8000',
      '/pagos':    'http://localhost:8000',
      '/tesis':    'http://localhost:8000',
      '/ciudades': 'http://localhost:8000',
      '/bibliografia': 'http://localhost:8000',
      '/dof':      'http://localhost:8000',
    },
  },
})
