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
 * Healthcheck rapido.
 * @returns {Promise<object>}
 */
export async function salud() {
  const res = await fetch(`${BASE}/salud`)
  return res.json()
}
