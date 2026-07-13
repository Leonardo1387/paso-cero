/**
 * auth.js — cliente Supabase Auth para Abogado Vial
 *
 * Exporta:
 *   supabase        — instancia del cliente (para operaciones avanzadas)
 *   iniciarSesion   — login con email+password -> { user, session, error }
 *   registrarse     — signup con email+password -> { user, session, error }
 *   cerrarSesion    — logout
 *   obtenerSesion   — sesion activa o null
 *   onAuthCambio    — suscribirse a cambios de sesion (devuelve unsubscribe)
 */

import { createClient } from '@supabase/supabase-js'

const SUPABASE_URL  = import.meta.env.VITE_SUPABASE_URL
const SUPABASE_ANON = import.meta.env.VITE_SUPABASE_ANON_KEY

if (!SUPABASE_URL || !SUPABASE_ANON) {
  console.warn('[auth] VITE_SUPABASE_URL o VITE_SUPABASE_ANON_KEY no configuradas')
}

export const supabase = createClient(SUPABASE_URL, SUPABASE_ANON)

export async function iniciarSesion(email, password) {
  const { data, error } = await supabase.auth.signInWithPassword({ email, password })
  return {
    user:    data?.user    ?? null,
    session: data?.session ?? null,
    error:   error?.message ?? null,
  }
}

export async function registrarse(email, password) {
  const { data, error } = await supabase.auth.signUp({ email, password })

  // Supabase devuelve error.message = "[]" cuando el trigger de base de datos falla
  // o cuando el proyecto esta pausado. Normalizar a mensaje legible.
  let mensajeError = null
  if (error) {
    const msg = error.message ?? ''
    if (msg === '[]' || msg === '' || msg.trim() === '[]') {
      mensajeError = 'Error al crear la cuenta. El servicio puede estar momentáneamente no disponible. Intenta de nuevo.'
    } else {
      mensajeError = msg
    }
  }

  // Supabase devuelve identities=[] cuando el email ya esta registrado
  // (con confirmacion de email activada, no lanza error — lo "silencia")
  if (!mensajeError && data?.user?.identities?.length === 0) {
    mensajeError = 'Este correo ya tiene una cuenta registrada. Inicia sesión en su lugar.'
  }

  return {
    user:    data?.user    ?? null,
    session: data?.session ?? null,
    error:   mensajeError,
  }
}

export async function cerrarSesion() {
  await supabase.auth.signOut()
}

export async function obtenerSesion() {
  const { data } = await supabase.auth.getSession()
  return data?.session ?? null
}

/**
 * Suscribirse a cambios de autenticacion.
 * @param {function} cb — recibe (session | null)
 * @returns {function} unsubscribe
 */
export function onAuthCambio(cb) {
  const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, session) => {
    cb(session)
  })
  return () => subscription.unsubscribe()
}
