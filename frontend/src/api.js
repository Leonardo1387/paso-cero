/**
 * api.js — cliente del backend FastAPI (api.py)
 *
 * En dev: URLs relativas → Vite hace proxy a localhost:8000.
 * En prod: setear VITE_API_URL=https://tu-api.railway.app
 */

const BASE = import.meta.env.VITE_API_URL || '';

/**
 * Consulta el cerebro RAG con texto.
 * @param {string} query    - Pregunta del usuario (3-600 chars)
 * @param {string} ciudad   - Identificador de ciudad (ej. "CDMX")
 * @param {string} token    - JWT de Supabase (en dev con BYPASS cualquier string sirve)
 * @returns {Promise<object>} ConsultaResponse
 */
export async function consultarTexto(query, ciudad = 'CDMX', token = 'dev') {
  const res = await fetch(`${BASE}/consulta`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify({ query, ciudad }),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }));
    const err  = new Error(body.detail || `Error ${res.status}`);
    err.status = res.status;
    throw err;
  }

  return res.json();
}

/**
 * Consulta el cerebro RAG con audio (STT → RAG → TTS).
 * @param {Blob} audioBlob  - Blob de audio grabado con MediaRecorder
 * @param {string} ciudad   - Identificador de ciudad
 * @param {string} token    - JWT de Supabase
 * @returns {Promise<object>} ConsultaResponse (incluye query_texto transcrito)
 */
export async function consultarVoz(audioBlob, ciudad = 'CDMX', token = 'dev') {
  const form = new FormData();
  form.append('audio', audioBlob, 'audio.webm');
  form.append('ciudad', ciudad);

  const res = await fetch(`${BASE}/consulta/voz`, {
    method: 'POST',
    headers: { 'Authorization': `Bearer ${token}` },
    body: form,
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }));
    const err  = new Error(body.detail || `Error ${res.status}`);
    err.status = res.status;
    throw err;
  }

  return res.json();
}

/**
 * Healthcheck rapido.
 * @returns {Promise<object>}
 */
export async function salud() {
  const res = await fetch(`${BASE}/salud`);
  return res.json();
}
