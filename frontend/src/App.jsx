import { useState, useRef, useEffect } from 'react'
import { consultarTexto, consultarTextoStream, consultarVoz, obtenerEstadoUsuario } from './api'
import { iniciarSesion, registrarse, cerrarSesion, obtenerSesion, onAuthCambio } from './auth'
import PlanesModal from './PlanesModal'
import './App.css'

const BASE_API = import.meta.env.VITE_API_URL || ''

const SILENT_WAV =
  'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA='

// CIUDADES se carga dinamicamente desde /ciudades al arrancar la app.
// Al agregar una ciudad nueva en el backend (07-index/<CIUDAD>/) aparece
// aqui automaticamente sin rebuild del frontend.
const CIUDADES_FALLBACK = [
  { value: 'CDMX',               label: '🏙️ Ciudad de México (CDMX)' },
  { value: 'CARRETERAS-FEDERAL', label: '🛣️ Carreteras y Puentes Federales' },
  { value: 'CONSTITUCION',       label: '📜 Constitución Política (CPEUM)' },
]

const MENSAJES_ERROR = {
  401: 'Sesión no válida. Por favor inicia sesión de nuevo.',
  402: 'Límite de consultas alcanzado. Actualiza tu plan para continuar.',
  422: 'No encontré información suficiente en el reglamento para responder esto.',
  429: 'Demasiadas solicitudes. Espera un momento e intenta de nuevo.',
}

const TW_CPS_DEFAULT = 42
const TW_CPS_MIN     = 24
const TW_CPS_MAX     = 90

function _prefiereSinMovimiento() {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

// ---------------------------------------------------------------------------
// PantallaAuth — Login / Signup
// ---------------------------------------------------------------------------
function PantallaAuth({ onAuth }) {
  const [modo,    setModo]    = useState('login')   // 'login' | 'signup'
  const [email,   setEmail]   = useState('')
  const [pass,    setPass]    = useState('')
  const [cargando,setCargando]= useState(false)
  const [error,   setError]   = useState(null)
  const [info,    setInfo]    = useState(null)

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setInfo(null)
    setCargando(true)

    try {
      if (modo === 'login') {
        const { session, error: err } = await iniciarSesion(email, pass)
        if (err) { setError(err); return }
        onAuth(session)
      } else {
        const { error: err } = await registrarse(email, pass)
        if (err) { setError(err); return }
        setInfo('Revisa tu correo para confirmar tu cuenta, luego inicia sesión.')
        setModo('login')
      }
    } finally {
      setCargando(false)
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-logo">
          <span className="auth-logo-icon">⚖️</span>
          <span className="auth-logo-text">Abogado Vial</span>
        </div>

        <div className="auth-tabs">
          <button
            className={`auth-tab ${modo === 'login' ? 'auth-tab--active' : ''}`}
            onClick={() => { setModo('login'); setError(null); setInfo(null) }}
            type="button"
          >
            Iniciar sesión
          </button>
          <button
            className={`auth-tab ${modo === 'signup' ? 'auth-tab--active' : ''}`}
            onClick={() => { setModo('signup'); setError(null); setInfo(null) }}
            type="button"
          >
            Registrarse
          </button>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <label className="auth-label" htmlFor="auth-email">Correo electrónico</label>
          <input
            id="auth-email"
            className="auth-input"
            type="email"
            placeholder="tu@correo.com"
            value={email}
            onChange={e => setEmail(e.target.value)}
            required
            disabled={cargando}
            autoComplete="email"
          />

          <label className="auth-label" htmlFor="auth-pass">Contraseña</label>
          <input
            id="auth-pass"
            className="auth-input"
            type="password"
            placeholder="Mínimo 6 caracteres"
            value={pass}
            onChange={e => setPass(e.target.value)}
            required
            minLength={6}
            disabled={cargando}
            autoComplete={modo === 'login' ? 'current-password' : 'new-password'}
          />

          {error && <p className="auth-error">{error}</p>}
          {info  && <p className="auth-info">{info}</p>}

          <button
            className="auth-submit"
            type="submit"
            disabled={cargando || !email || pass.length < 6}
          >
            {cargando
              ? 'Procesando...'
              : modo === 'login' ? 'Entrar' : 'Crear cuenta'}
          </button>
        </form>

        <div className="auth-install">
          <p className="auth-install-title">📲 Ingresa a la app desde tu pantalla de inicio</p>
          <p className="auth-install-os"><b>iPhone:</b> Compartir → Agregar a pantalla de inicio</p>
          <p className="auth-install-os"><b>Android:</b> ⋮ (3 puntos) → Agregar a pantalla de inicio</p>
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// BotBubble
// ---------------------------------------------------------------------------
function BotBubble({ msg, audioActivo, playing, audioDuration, onToggle }) {
  const endRef = useRef(null)

  const fullText      = msg.respuesta || ''
  const esStreaming   = msg.streaming === true   // recibiendo deltas en tiempo real
  const sinMovimiento = _prefiereSinMovimiento()

  // En modo streaming mostramos todo el texto recibido directamente (el delta ya anima).
  // En modo normal usamos el typewriter (revelado).
  const [revelado, setRevelado] = useState(sinMovimiento || esStreaming ? fullText.length : 0)
  const completo = esStreaming ? !esStreaming : (revelado >= fullText.length)

  const cpsRef      = useRef(TW_CPS_DEFAULT)
  const rafRef      = useRef(null)
  const inicioRef   = useRef(null)
  const baseRef     = useRef(0)
  const reveladoRef = useRef(revelado)
  reveladoRef.current = revelado

  function _rebasar(nuevaCps) {
    cpsRef.current    = Math.max(TW_CPS_MIN, Math.min(TW_CPS_MAX, nuevaCps))
    baseRef.current   = reveladoRef.current
    inicioRef.current = null
  }

  useEffect(() => {
    if (sinMovimiento || fullText.length === 0) {
      setRevelado(fullText.length)
      return
    }
    let cancelado = false
    inicioRef.current = null
    baseRef.current   = 0

    function tick(ts) {
      if (cancelado) return
      if (inicioRef.current === null) inicioRef.current = ts
      const transcurrido = (ts - inicioRef.current) / 1000
      const siguiente = Math.min(
        fullText.length,
        Math.floor(baseRef.current + transcurrido * cpsRef.current)
      )
      setRevelado(siguiente)
      if (siguiente < fullText.length) {
        rafRef.current = requestAnimationFrame(tick)
      }
    }
    rafRef.current = requestAnimationFrame(tick)
    return () => {
      cancelado = true
      if (rafRef.current) cancelAnimationFrame(rafRef.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (!audioActivo || !audioDuration || sinMovimiento || completo) return
    const restantes = fullText.length - reveladoRef.current
    if (restantes <= 0) return
    _rebasar(restantes / audioDuration)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [audioDuration, audioActivo])

  function revelarTodo() {
    if (rafRef.current) cancelAnimationFrame(rafRef.current)
    setRevelado(fullText.length)
  }

  useEffect(() => {
    if (completo) return
    endRef.current?.scrollIntoView({ block: 'nearest' })
  }, [revelado, completo])

  const visible = sinMovimiento ? fullText : fullText.slice(0, revelado)
  const lineas  = visible.split('\n')

  return (
    <div
      className="bot-bubble"
      onClick={() => { if (!completo) revelarTodo() }}
      title={!completo ? 'Toca para ver toda la respuesta' : undefined}
    >
      {msg.audio_url && (
        <div className="audio-row" onClick={e => e.stopPropagation()}>
          <button
            className={`play-btn ${playing ? 'playing' : ''}`}
            onClick={onToggle}
            aria-label={playing ? 'Pausar' : 'Reproducir respuesta'}
          >
            {playing ? '⏸' : '▶'}
          </button>
          <div className="audio-wave" aria-hidden="true">
            {[...Array(8)].map((_, i) => (
              <div key={i} className="wbar" />
            ))}
          </div>
          <span className="audio-time">Escuchar</span>
        </div>
      )}
      <div className="bubble-text">
        {lineas.map((linea, i) => {
          const esUltima = i === lineas.length - 1
          if (!linea && !(esUltima && !completo)) return null
          return (
            <p key={i}>
              {linea}
              {esUltima && !completo && <span className="tw-cursor" aria-hidden="true" />}
            </p>
          )
        })}
        <span ref={endRef} />
      </div>
      {completo && (
        <div className="bubble-badges">
          {msg.cache_hit  && <span className="badge badge-cache">Cache HIT</span>}
          {msg.guardrail  && <span className="badge badge-warn">⚠ Guardrail</span>}
          {msg.confianza === 'baja' && <span className="badge badge-low">Confianza baja</span>}
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// ErrorBubble
// ---------------------------------------------------------------------------
function ErrorBubble({ err, onVerPlanes }) {
  return (
    <div className={`bot-bubble bot-bubble--error ${err.status === 402 ? 'bot-bubble--paywall' : ''}`}>
      <p>
        {err.status === 402 ? '🔒 ' : '⚠️ '}
        {err.msg}
      </p>
      {err.status === 402 && (
        <button className="btn-plan" onClick={onVerPlanes}>Ver planes</button>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// MicDock
// ---------------------------------------------------------------------------
function MicDock({ onSend, loading }) {
  const [micState, setMicState] = useState('idle')
  const mediaRecRef = useRef(null)
  const chunksRef   = useRef([])

  async function startRecording() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const rec    = new MediaRecorder(stream)
      chunksRef.current = []
      rec.ondataavailable = e => { if (e.data.size > 0) chunksRef.current.push(e.data) }
      rec.onstop = () => {
        stream.getTracks().forEach(t => t.stop())
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
        onSend(blob)
      }
      rec.start()
      mediaRecRef.current = rec
      setMicState('recording')
    } catch {
      alert('No se pudo acceder al micrófono. Verifica los permisos del navegador.')
    }
  }

  function stopRecording() {
    if (mediaRecRef.current && mediaRecRef.current.state === 'recording') {
      mediaRecRef.current.stop()
      setMicState('processing')
    }
  }

  function cancelRecording() {
    if (mediaRecRef.current && mediaRecRef.current.state === 'recording') {
      mediaRecRef.current.ondataavailable = null
      mediaRecRef.current.onstop = () => {}
      mediaRecRef.current.stop()
      mediaRecRef.current.stream?.getTracks().forEach(t => t.stop())
    }
    setMicState('idle')
  }

  useEffect(() => {
    if (!loading && micState === 'processing') {
      setMicState('idle')
    }
  }, [loading, micState])

  function handleTap() {
    if (micState === 'idle')      { startRecording(); return }
    if (micState === 'recording') { stopRecording();  return }
  }

  return (
    <div className="mic-dock">
      {micState === 'recording' && (
        <>
          <div className="mic-sound-wave" aria-hidden="true">
            {[...Array(7)].map((_, i) => <div key={i} className="sbar" />)}
          </div>
          <button
            className="mic-cancel"
            onClick={cancelRecording}
            aria-label="Cancelar grabación"
          >
            ✕ Cancelar
          </button>
        </>
      )}

      <button
        id="mic-btn"
        className={`mic-button ${micState === 'recording' ? 'mic-button--recording' : ''} ${micState === 'processing' ? 'mic-button--processing' : ''}`}
        onClick={handleTap}
        disabled={micState === 'processing'}
        aria-label={
          micState === 'idle'      ? 'Iniciar consulta por voz' :
          micState === 'recording' ? 'Tocar para enviar' :
          'Procesando...'
        }
      >
        {micState === 'processing' ? '⏳' : '🎙️'}
      </button>

      <div className="mic-hint">
        {micState === 'idle'       && 'Toca para consultar'}
        {micState === 'recording'  && 'Grabando... toca para enviar'}
        {micState === 'processing' && 'Procesando...'}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// App principal
// ---------------------------------------------------------------------------
export default function App() {
  // --- Auth state ---
  const [sesion,   setSesion]   = useState(undefined)  // undefined=cargando, null=no autenticado, obj=autenticado
  const [estadoUsr,setEstadoUsr]= useState(null)        // { plan, queries_usadas, queries_limite, queries_restantes }

  // --- Planes / pagos ---
  const [mostrarPlanes, setMostrarPlanes] = useState(false)
  const [toastPago, setToastPago] = useState(null)  // 'ok' | 'fail' | 'pending' | null

  // --- PWA install ---
  const [installPrompt, setInstallPrompt] = useState(null)
  const [esIOS, setEsIOS] = useState(false)

  // --- Chat state ---
  const [ciudad,       setCiudad]       = useState('CDMX')
  const [ciudadesOpts, setCiudadesOpts] = useState(CIUDADES_FALLBACK)
  const [mensajes, setMensajes] = useState([])
  const [loading,  setLoading]  = useState(false)
  const [etapa,    setEtapa]    = useState('')   // texto del flujo visible mientras "escribe"
  const [texto,    setTexto]    = useState('')
  const chatEndRef = useRef(null)
  const idRef      = useRef(0)

  // --- Rotacion de textos de espera (independiente del SSE) ---
  const TEXTOS_ESPERA = [
    '🔍 Analizando tu consulta...',
    '📚 Buscando en el reglamento...',
    '⚖️ Preparando tu respuesta legal...',
    '✍️ Redactando tu defensa...',
  ]
  const etapaRotRef = useRef(null)
  useEffect(() => {
    if (loading) {
      let idx = 0
      setEtapa(TEXTOS_ESPERA[0])
      etapaRotRef.current = setInterval(() => {
        idx = (idx + 1) % TEXTOS_ESPERA.length
        setEtapa(TEXTOS_ESPERA[idx])
      }, 4000)
    } else {
      if (etapaRotRef.current) clearInterval(etapaRotRef.current)
      setEtapa('')
    }
    return () => { if (etapaRotRef.current) clearInterval(etapaRotRef.current) }
  }, [loading])

  // --- Audio compartido ---
  const audioRef         = useRef(null)
  const audioUnlockedRef = useRef(false)
  const [audioState, setAudioState] = useState({ id: null, playing: false, duration: null })

  // Resolver sesion inicial + suscribirse a cambios
  useEffect(() => {
    obtenerSesion().then(s => setSesion(s ?? null))
    const unsub = onAuthCambio(s => setSesion(s ?? null))
    return unsub
  }, [])

  // Cargar ciudades disponibles desde el backend (dinamico: no requiere rebuild del frontend)
  // Se llama sin token al arrancar (ciudades publicas) y de nuevo con token cuando hay sesion
  // para incluir colecciones gateadas (ej. CARRETERAS-FEDERAL-B2B para usuarios B2B).
  function cargarCiudades(token) {
    const headers = token ? { Authorization: `Bearer ${token}` } : {}
    fetch(`${BASE_API}/ciudades`, { headers })
      .then(r => r.ok ? r.json() : null)
      .then(data => { if (data && data.length) setCiudadesOpts(data) })
      .catch(() => { /* si falla, quedamos con CIUDADES_FALLBACK */ })
  }

  // Cargar ciudades al montar: con token si ya hay sesion activa (ej. recarga de pagina),
  // sin token si no. Esto evita que un usuario B2B con sesion ya cargada desde localStorage
  // vea solo las ciudades publicas al recargar.
  useEffect(() => { cargarCiudades(sesion?.access_token || null) }, [])

  // Re-fetch ciudades cuando cambia la sesion (con token para revelar colecciones gateadas)
  useEffect(() => {
    if (sesion?.access_token) cargarCiudades(sesion.access_token)
  }, [sesion])

  // Detectar retorno desde MercadoPago (?pago=ok)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const pago = params.get('pago')
    if (pago) {
      window.history.replaceState({}, '', window.location.pathname)
      setToastPago(pago)
      setTimeout(() => setToastPago(null), 5000)
      if (pago === 'ok') {
        obtenerEstadoUsuario().then(d => setEstadoUsr(d)).catch(() => {})
      }
    }
  }, [])

  // Cuando hay sesion, cargar estado del usuario
  useEffect(() => {
    if (!sesion) { setEstadoUsr(null); return }
    obtenerEstadoUsuario()
      .then(d => setEstadoUsr(d))
      .catch(() => setEstadoUsr(null))
  }, [sesion])

  // Refrescar estado despues de cada consulta exitosa
  function refrescarEstado() {
    if (!sesion) return
    obtenerEstadoUsuario().then(d => setEstadoUsr(d)).catch(() => {})
  }

  // --- Audio helpers ---
  function desbloquearAudio() {
    const el = audioRef.current
    if (!el || audioUnlockedRef.current) return
    try {
      el.src = SILENT_WAV
      const p = el.play()
      if (p && typeof p.then === 'function') {
        p.then(() => { el.pause(); audioUnlockedRef.current = true })
         .catch(() => {})
      } else {
        audioUnlockedRef.current = true
      }
    } catch { /* noop */ }
  }

  function reproducir(id, url) {
    const el = audioRef.current
    if (!el || !url) return
    el.src = `${BASE_API}${url}`
    setAudioState({ id, playing: false, duration: null })
    const p = el.play()
    if (p && typeof p.catch === 'function') {
      p.catch(() => {})
    }
  }

  function toggleAudio(id, url) {
    const el = audioRef.current
    if (!el) return
    if (audioState.id === id) {
      if (audioState.playing) el.pause()
      else { const p = el.play(); if (p && p.catch) p.catch(() => {}) }
    } else {
      reproducir(id, url)
    }
  }

  // --- Scroll ---
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [mensajes])

  // --- PWA install prompt ---
  useEffect(() => {
    const onBIP = (e) => { e.preventDefault(); setInstallPrompt(e) }
    window.addEventListener('beforeinstallprompt', onBIP)
    const ua = navigator.userAgent || ''
    const iOS = /iphone|ipad|ipod/i.test(ua) && !/crios|fxios/i.test(ua)
    const standalone = window.navigator.standalone === true ||
                       window.matchMedia('(display-mode: standalone)').matches
    if (iOS && !standalone) setEsIOS(true)
    return () => window.removeEventListener('beforeinstallprompt', onBIP)
  }, [])

  // --- Envio ---
  // Polling: esperar hasta que el mp3 exista en /audio/<hash>.mp3
  async function esperarAudio(url, intentos = 25, esperaMs = 400) {
    const full = url.startsWith('http') ? url : `${url}`
    // Primer intento a los 800ms (TTS necesita al menos ~2s), luego cada 400ms
    await new Promise(res => setTimeout(res, 800))
    for (let i = 0; i < intentos; i++) {
      try {
        const r = await fetch(full, { method: 'HEAD' })
        if (r.ok) return true
      } catch (_) {}
      await new Promise(res => setTimeout(res, esperaMs))
    }
    return false
  }

  async function enviarTexto(e) {
    e.preventDefault()
    const q = texto.trim()
    if (!q || loading) return
    setTexto('')
    await procesar(q, null)
  }

  async function enviarVoz(audioBlob) {
    await procesar(null, audioBlob)
  }

  async function procesar(query, audioBlob) {
    desbloquearAudio()
    setLoading(true)
    // Para voz mostramos texto de etapa desde el inicio; texto usa el primer evento stage del SSE.
    setEtapa(audioBlob ? '🎙️ Analizando tu consulta...' : '')

    const userMsg = { tipo: 'user', _id: ++idRef.current, texto: query || '🎙️ Consulta por voz...' }
    setMensajes(prev => [...prev, userMsg])

    // Liberar el hilo principal para que el browser pueda pintar el estado de carga
    // (loading dots + texto de etapa) ANTES de disparar la llamada pesada al agente.
    // Sin este setTimeout el DOM no llega a actualizarse en pantalla, especialmente
    // en iOS Safari/PWA donde la pintura queda bloqueada hasta el primer microtask checkpoint.
    await new Promise(resolve => setTimeout(resolve, 100))

    try {
      if (audioBlob) {
        // --- Voz: sin streaming (STT primero, luego respuesta completa) ---
        const data = await consultarVoz(audioBlob, ciudad)
        if (data.query_texto) {
          setMensajes(prev => {
            const copia = [...prev]
            copia[copia.length - 1] = { ...copia[copia.length - 1], texto: `🎙️ "${data.query_texto}"` }
            return copia
          })
        }
        const botId = ++idRef.current
        setMensajes(prev => [...prev, { tipo: 'bot', _id: botId, ...data }])
        if (data.audio_url) {
          esperarAudio(data.audio_url).then(ok => {
            if (ok) reproducir(botId, data.audio_url)
          })
        }
        if (!data.cache_hit) refrescarEstado()

      } else {
        // --- Texto: streaming SSE — el texto aparece en ~2-3s ---
        const botId = ++idRef.current
        // Insertar burbuja vacía con streaming=true para mostrar cursor/progreso
        setMensajes(prev => [...prev, { tipo: 'bot', _id: botId, respuesta: '', streaming: true }])

        let textoBuf = ''
        let metaInfo = {}
        let etapaActiva = true   // mientras true, aún mostramos el flujo de etapas

        await consultarTextoStream(query, ciudad, {
          onMeta: (evt) => {
            metaInfo = evt
          },
          onStage: (txt) => {
            // Flujo visible: actualiza el texto de la burbuja "escribiendo".
            if (etapaActiva) setEtapa(txt)
          },
          onDelta: (txt) => {
            // En cuanto llega texto real, el flujo de etapas termina.
            if (etapaActiva) { etapaActiva = false; setEtapa('') }
            textoBuf += txt
            // Actualizar la burbuja bot con el texto acumulado en tiempo real
            setMensajes(prev => {
              const copia = [...prev]
              const idx   = copia.findIndex(m => m._id === botId)
              if (idx !== -1) copia[idx] = { ...copia[idx], respuesta: textoBuf }
              return copia
            })
          },
          onDone: (evt) => {
            // Finalizar burbuja con todos los metadatos
            setMensajes(prev => {
              const copia = [...prev]
              const idx   = copia.findIndex(m => m._id === botId)
              if (idx !== -1) copia[idx] = {
                ...copia[idx],
                respuesta:   textoBuf,
                audio_url:   evt.audio_url || null,
                cache_hit:   metaInfo.cache_hit ?? false,
                cache_sim:   metaInfo.cache_sim ?? null,
                confianza:   evt.confianza ?? metaInfo.confianza ?? null,
                costo_usd:   evt.costo_usd ?? null,
                iteraciones: evt.iteraciones ?? 1,
                streaming:   false,
              }
              return copia
            })
            if (evt.audio_url) {
              esperarAudio(evt.audio_url).then(ok => {
                if (ok) reproducir(botId, evt.audio_url)
              })
            }
            if (!metaInfo.cache_hit) refrescarEstado()
          },
          onError: (evt) => {
            const msg = MENSAJES_ERROR[evt.status] || evt.detail || 'Error inesperado.'
            setMensajes(prev => {
              // Reemplazar la burbuja de streaming por un error
              const copia = [...prev]
              const idx   = copia.findIndex(m => m._id === botId)
              if (idx !== -1) copia[idx] = { tipo: 'error', _id: botId, status: evt.status, msg }
              return copia
            })
          },
        })
      }
    } catch (err) {
      const msg = MENSAJES_ERROR[err.status] || err.message || 'Error inesperado.'
      setMensajes(prev => {
        // Si ya hay burbuja de streaming, reemplazarla; si no, agregar error nuevo
        const copia = [...prev]
        const idx   = copia.findIndex(m => m.streaming)
        if (idx !== -1) copia[idx] = { tipo: 'error', _id: copia[idx]._id, status: err.status, msg }
        else copia.push({ tipo: 'error', _id: ++idRef.current, status: err.status, msg })
        return copia
      })
    } finally {
      setLoading(false)
      setEtapa('')
    }
  }

  // --- Render: cargando sesion ---
  if (sesion === undefined) {
    return (
      <div className="auth-shell">
        <p style={{ color: 'var(--text-dim)', fontSize: 14 }}>Cargando...</p>
      </div>
    )
  }

  // --- Render: no autenticado -> pantalla login/signup ---
  if (!sesion) {
    return <PantallaAuth onAuth={s => setSesion(s)} />
  }

  // --- Render: app principal ---
  const restantes = estadoUsr?.queries_restantes ?? '...'
  const limite    = estadoUsr?.queries_limite    ?? '...'
  const emailUser = sesion?.user?.email ?? ''

  return (
    <div className="app-shell">
      <audio
        ref={audioRef}
        playsInline
        preload="auto"
        style={{ display: 'none' }}
        onPlay={()            => setAudioState(s => ({ ...s, playing: true }))}
        onPause={()           => setAudioState(s => ({ ...s, playing: false }))}
        onEnded={()           => setAudioState(s => ({ ...s, playing: false }))}
        onLoadedMetadata={e   => {
          const d = e.currentTarget.duration
          if (d && !isNaN(d) && d > 0) setAudioState(s => ({ ...s, duration: d }))
        }}
      />

      {/* ---- Header ---- */}
      <header className="app-header">
        <div className="header-logo">
          <span className="header-logo-icon" aria-hidden="true">⚖️</span>
          <span className="header-logo-text">Abogado Vial</span>
        </div>

        <div className="header-right">
          <div className="header-quota" title={`Plan ${estadoUsr?.plan ?? ''}: ${estadoUsr?.queries_usadas ?? '?'}/${limite} consultas usadas`}>
            <span className="quota-num">{restantes}</span>
            <span className="quota-label"> consultas</span>
          </div>
          {installPrompt && (
            <button className="btn-instalar" onClick={async () => {
              installPrompt.prompt()
              await installPrompt.userChoice
              setInstallPrompt(null)
            }}>Instalar app</button>
          )}
          <button
            className="header-logout"
            onClick={cerrarSesion}
            title={`Cerrar sesión (${emailUser})`}
            aria-label="Cerrar sesión"
          >
            Salir
          </button>
        </div>
      </header>

      {/* ---- Aviso iOS install ---- */}
      {esIOS && (
        <div className="aviso-ios">
          En iPhone: toca Compartir &#x2197; y luego "Agregar a pantalla de inicio".
        </div>
      )}

      {/* ---- Selector de ciudad ---- */}
      <div className="city-row">
        <select
          className="city-select"
          value={ciudad}
          onChange={e => setCiudad(e.target.value)}
          disabled={loading}
          aria-label="Selecciona tu ciudad"
        >
          {ciudadesOpts.map(c => (
            <option key={c.value} value={c.value}>{c.label}</option>
          ))}
        </select>
      </div>

      {/* ---- Zona de chat ---- */}
      <main className="chat-zone" role="log" aria-live="polite" aria-label="Conversación">
        {mensajes.length === 0 && (
          <div className="chat-empty">
            <p className="chat-empty-icon">⚖️</p>
            {estadoUsr?.plan === 'gratis' || !estadoUsr ? (
              <>
                <p className="chat-empty-title">Tienes 2 consultas de prueba</p>
                <ul className="chat-empty-bullets">
                  <li>Pregúntame lo que quieras saber sobre el reglamento que elegiste arriba.</li>
                  <li>Si hay música o mucho ruido, usa el chat escrito — el mensaje de voz puede fallar.</li>
                </ul>
              </>
            ) : (
              <>
                <p className="chat-empty-title">Tienes {estadoUsr.queries_restantes} consultas disponibles</p>
                <ul className="chat-empty-bullets">
                  <li>Pregúntame lo que quieras saber sobre el reglamento que elegiste arriba.</li>
                  <li>Si hay música o mucho ruido, usa el chat escrito — el mensaje de voz puede fallar.</li>
                </ul>
              </>
            )}
          </div>
        )}

        {mensajes.map((m) => {
          if (m.tipo === 'user') {
            return <div key={m._id} className="user-bubble">{m.texto}</div>
          }
          if (m.tipo === 'bot') {
            return (
              <BotBubble
                key={m._id}
                msg={m}
                audioActivo={audioState.id === m._id}
                playing={audioState.id === m._id && audioState.playing}
                audioDuration={audioState.id === m._id ? audioState.duration : null}
                onToggle={() => toggleAudio(m._id, m.audio_url)}
              />
            )
          }
          if (m.tipo === 'error') {
            return <ErrorBubble key={m._id} err={m} onVerPlanes={() => setMostrarPlanes(true)} />
          }
          return null
        })}

        {loading && (
          <div className="bot-bubble bot-bubble--typing" aria-label="Procesando...">
            {etapa && <div className="typing-stage">{etapa}</div>}
            <div className="typing-dots">
              <span /><span /><span />
            </div>
          </div>
        )}

        <div ref={chatEndRef} />
      </main>

      {/* ---- Microfono ---- */}
      <MicDock onSend={enviarVoz} loading={loading} />

      {/* ---- Input de texto ---- */}
      <form className="text-dock" onSubmit={enviarTexto} aria-label="Consulta por texto">
        <input
          className="text-input"
          type="text"
          placeholder="O escribe tu pregunta..."
          value={texto}
          onChange={e => setTexto(e.target.value)}
          maxLength={600}
          disabled={loading}
          aria-label="Pregunta por texto"
        />
        <button
          type="submit"
          className="text-send"
          disabled={loading || texto.trim().length < 3}
          aria-label="Enviar pregunta"
        >
          →
        </button>
      </form>

      {mostrarPlanes && (
        <PlanesModal
          onClose={() => setMostrarPlanes(false)}
          token={sesion?.access_token}
        />
      )}

      {toastPago && (
        <div className={`toast-pago toast-pago--${toastPago}`} role="status">
          {toastPago === 'ok'      && '✅ ¡Pago confirmado! Tu plan fue activado.'}
          {toastPago === 'fail'    && '❌ El pago no se completó. Intenta de nuevo.'}
          {toastPago === 'pending' && '⏳ Pago pendiente. Te avisaremos cuando se confirme.'}
        </div>
      )}
    </div>
  )
}
