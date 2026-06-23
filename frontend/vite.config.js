import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// En dev: proxy hacia uvicorn local (evita CORS y hardcodear localhost:8000).
// En prod: VITE_API_URL=https://tu-api.railway.app en las env vars de Railway/Vercel.
export default defineConfig({
  plugins: [react()],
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
    },
  },
})
