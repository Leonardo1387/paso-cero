/**
 * api.js — cliente del backend FastAPI (api.py)
 *
 * En dev: URLs relativas → Vite hace proxy a localhost:8000.
 * En prod: setear VITE_API_URL=https://tu-api.railway.app
 *
 * El token JWT se obtiene siempre de la sesion activa de Supabase.
 * Si no hay sesion el backend responde 401 (login requerido).
 */

import { obtenerSesion } from './auth'

const BASE = import.meta.env.VITE_API_URL || ''

/** Obtiene el access_token de la sesion activa o '' si no hay sesion. */
async function _token() {
  const sesion = await obtenerSesion()
  return sesion?.access_token ?? ''
}

/**
 * Consulta el cerebro RAG con texto.
 * @param {string} query   - Pregunta del usuario (3-600 chars)
 * @param {string} ciudad  - Identificador de ciudad (ej. "CDMX")
 * @returns {Promise<object>} ConsultaResponse
 */
export async function consultarTexto(query, ciudad = 'CDMX') {
  const token = await _token()
  const res = await fetch(`${BASE}/consulta`, {
    method: 'POST',
    headers: {
      'Content-Type':  'application/json',
      'Authorization': `Bearer ${token}`,
    },
    body: JSON.stringify({ query, ciudad }),
  })

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }))
    const err  = new Error(body.detail || `Error ${res.status}`)
    err.status = res.status
    throw err
  }

  return res.json()
}

/**
 * Consulta el cerebro RAG con audio (STT → RAG → TTS).
 * @param {Blob}   audioBlob - Blob de audio grabado con MediaRecorder
 * @param {string} ciudad    - Identificador de ciudad
 * @returns {Promise<object>} ConsultaResponse (incluye query_texto transcrito)
 */
export async function consultarVoz(audioBlob, ciudad = 'CDMX') {
  const token = await _token()
  const form  = new FormData()
  form.append('audio', audioBlob, 'audio.webm')
  form.append('ciudad', ciudad)

  const res = await fetch(`${BASE}/consulta/voz`, {
    method:  'POST',
    headers: { 'Authorization': `Bearer ${token}` },
    body:    form,
  })

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }))
    const err  = new Error(body.detail || `Error ${res.status}`)
    err.status = res.status
    throw err
  }

  return res.json()
}

/**
 * Obtiene el estado del usuario (plan + queries usadas/limite).
 * @returns {Promise<{ plan: string, queries_usadas: number, queries_limite: number, queries_restantes: number }>}
 */
export async function obtenerEstadoUsuario() {
  const token = await _token()
  const res = await fetch(`${BASE}/usuario/estado`, {
    headers: { 'Authorization': `Bearer ${token}` },
  })

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }))
    const err  = new Error(body.detail || `Error ${res.status}`)
    err.status = res.status
    throw err
  }

  return res.json()
}

/**
 * Consulta el cerebro RAG con texto via streaming SSE.
 * Llama al endpoint /consulta/stream y emite eventos:
 *   onDelta(text)          — trozo de texto Sonnet recibido
 *   onMeta({cache_hit, confianza, cache_sim?})
 *   onDone({audio_url, costo_usd, confianza, iteraciones})
 *   onError({detail, status})
 *
 * Retorna una Promise que resuelve cuando el stream termina.
 * Lanza Error si el fetch falla (ej. 401, 402).
 */
export async function consultarTextoStream(query, ciudad = 'CDMX', { onDelta, onMeta, onStage, onDone, onError, historial } = {}) {
  const token = await _token()
  const res = await fetch(`${BASE}/consulta/stream`, {
    method: 'POST',
    headers: {
      'Content-Type':  'application/json',
      'Authorization': `Bearer ${token}`,
    },
    // HANDOFF_MVP_2026-09-29_33 (OPCIÓN A): historial = últimos N mensajes del
    // hilo [{rol:'user'|'bot', contenido:str}] → memoria conversacional. El
    // backend lo sanea (máx 10, ≤2000 chars) y lo usa solo en follow-ups.
    body: JSON.stringify({ query, ciudad, historial: historial || null }),
  })

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }))
    const err  = new Error(body.detail || `Error ${res.status}`)
    err.status = res.status
    throw err
  }

  const reader  = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    // Los eventos SSE terminan con \n\n; procesar todos los que haya en el buffer
    const partes = buf.split('\n\n')
    buf = partes.pop() // el último puede estar incompleto
    for (const parte of partes) {
      const linea = parte.trim()
      if (!linea.startsWith('data:')) continue
      try {
        const evento = JSON.parse(linea.slice(5).trim())
        if (evento.type === 'delta')  onDelta?.(evento.text)
        else if (evento.type === 'meta')  onMeta?.(evento)
        else if (evento.type === 'stage') onStage?.(evento.text)
        else if (evento.type === 'done')  onDone?.(evento)
        else if (evento.type === 'error') onError?.(evento)
      } catch (_) { /* línea SSE mal formada, ignorar */ }
    }
  }
}

/**
 * Busca tesis/jurisprudencia en una rama del Escudo Legal (GET /tesis).
 * $0: embeddings locales, NO descuenta consultas del usuario.
 * @param {string} rama - identificador de rama (ej. "LABORAL")
 * @param {string} q    - texto de busqueda (ej. "aguinaldo")
 * @returns {Promise<{rama:string, query:string, tesis:Array}>}
 */
export async function buscarTesis(rama, q) {
  const token = await _token()
  const res = await fetch(
    `${BASE}/tesis?rama=${encodeURIComponent(rama)}&q=${encodeURIComponent(q)}`,
    { headers: { 'Authorization': `Bearer ${token}` } },
  )

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }))
    const err  = new Error(body.detail || `Error ${res.status}`)
    err.status = res.status
    throw err
  }

  return res.json()
}

/**
 * Obtiene la bibliografía indexada de una rama (GET /bibliografia).
 * $0: lectura de metadata.json en el backend, NO descuenta consultas.
 * @param {string} rama - identificador de rama (ej. "LABORAL")
 * @returns {Promise<{rama:string, label:string, total_documentos:number, total_fragmentos:number, ultima_indexacion:string, cadencia:string, tesis_indexadas:number|null, documentos:Array}>}
 */
export async function bibliografiaRama(rama) {
  const token = await _token()
  const res = await fetch(
    `${BASE}/bibliografia?rama=${encodeURIComponent(rama)}`,
    { headers: { 'Authorization': `Bearer ${token}` } },
  )

  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }))
    const err  = new Error(body.detail || `Error ${res.status}`)
    err.status = res.status
    throw err
  }

  return res.json()
}

/**
 * Healthcheck rapido.
 * @returns {Promise<object>}
 */
export async function salud() {
  const res = await fetch(`${BASE}/salud`)
  return res.json()
}

/**
 * Publicaciones del DOF por rama (GET /dof). $0, no descuenta consultas.
 * @param {object} opts - {q, fecha, rama, limit, incluirTexto}
 * @returns {Promise<{total:number, notas:Array}>}
 */
export async function dofPublicaciones({ q = '', fecha = '', rama = '', limit = 30, incluirTexto = false } = {}) {
  const token = await _token()
  const params = new URLSearchParams()
  if (q) params.set('q', q)
  if (fecha) params.set('fecha', fecha)
  if (rama) params.set('rama', rama)
  if (limit) params.set('limit', String(limit))
  if (incluirTexto) params.set('incluir_texto', 'true')
  const res = await fetch(`${BASE}/dof?${params.toString()}`, {
    headers: { 'Authorization': `Bearer ${token}` },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: `Error ${res.status}` }))
    const err = new Error(body.detail || `Error ${res.status}`)
    err.status = res.status
    throw err
  }
  return res.json()
}
