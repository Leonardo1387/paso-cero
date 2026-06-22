import { useState, useRef, useEffect } from 'react'
import { consultarTexto, consultarVoz } from './api'
import './App.css'

const BASE_API = import.meta.env.VITE_API_URL || ''

// WAV silencioso minimo (0 samples). Se reproduce durante el gesto del usuario
// (tap "enviar"/mic) para DESBLOQUEAR el autoplay de audio en el navegador.
// Truco estandar para TTS en chats moviles: una vez que el <audio> sono dentro
// de un gesto, el navegador (incluido iOS Safari) permite controlarlo despues
// por codigo, aunque la respuesta llegue 30s mas tarde.
const SILENT_WAV =
  'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA='

const CIUDADES = [
  { value: 'CDMX',               label: '🏙️ Ciudad de México (CDMX)' },
  { value: 'CARRETERAS-FEDERAL', label: '🛣️ Carreteras y Puentes Federales' },
]

const MENSAJES_ERROR = {
  401: 'Sesión no válida. Por favor inicia sesión de nuevo.',
  402: 'Límite de consultas alcanzado. Actualiza tu plan para continuar.',
  422: 'No encontré información suficiente en el reglamento para responder esto.',
  429: 'Demasiadas solicitudes. Espera un momento e intenta de nuevo.',
}

// Velocidad por defecto del efecto maquina de escribir (caracteres por segundo).
// Se recalcula a partir de la duracion real del audio (cuando este carga su
// metadata) para que el texto termine de escribirse junto con la voz.
const TW_CPS_DEFAULT = 42
const TW_CPS_MIN = 24
const TW_CPS_MAX = 90

function _prefiereSinMovimiento() {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

// --- Bubble de respuesta del bot ---
// Etapa 4 (streaming en capa de presentacion): el backend entrega la respuesta
// COMPLETA y validada por el guardrail; aqui se revela con efecto maquina de
// escribir mientras el audio (single MP3) reproduce EN PARALELO. El elemento
// <audio> vive en App (uno solo, desbloqueado en el gesto de envio) para que el
// autoplay sobreviva la espera de ~30s en moviles. Esta burbuja solo refleja el
// estado de reproduccion y dispara play/pause por callback. NO toca el cerebro.
function BotBubble({ msg, audioActivo, playing, audioDuration, onToggle }) {
  const endRef = useRef(null)

  const fullText = msg.respuesta || ''
  const sinMovimiento = _prefiereSinMovimiento()

  // Numero de caracteres revelados. Si el usuario pidio menos movimiento o no
  // hay texto, se muestra todo de una.
  const [revelado, setRevelado] = useState(sinMovimiento ? fullText.length : 0)
  const completo = revelado >= fullText.length

  // Refs del motor de animacion (rAF, auto-corregido por tiempo real).
  const cpsRef    = useRef(TW_CPS_DEFAULT)  // velocidad actual (chars/seg)
  const rafRef    = useRef(null)
  const inicioRef = useRef(null)            // timestamp de arranque del tramo
  const baseRef   = useRef(0)               // chars ya revelados al (re)arrancar
  const reveladoRef = useRef(revelado)
  reveladoRef.current = revelado

  function _rebasar(nuevaCps) {
    // Ajusta la velocidad sin saltos: fija como nueva base lo ya revelado.
    cpsRef.current    = Math.max(TW_CPS_MIN, Math.min(TW_CPS_MAX, nuevaCps))
    baseRef.current   = reveladoRef.current
    inicioRef.current = null
  }

  // Motor maquina de escribir (basado en tiempo real -> nunca se atasca aunque
  // el navegador throttlee timers; siempre completa).
  useEffect(() => {
    if (sinMovimiento || fullText.length === 0) {
      setRevelado(fullText.length)
      return
    }
    let cancelado = false
    inicioRef.current = null
    baseRef.current = 0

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
    // Solo al montar: cada burbuja anima su propia respuesta una vez.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Sincroniza la velocidad del tipeo con la duracion real del audio (que llega
  // como prop desde App cuando el <audio> compartido carga su metadata) para que
  // el texto termine de escribirse justo cuando la voz acaba ("voz que sigue").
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

  // Mientras el texto se escribe, mantener visible el final de la burbuja.
  useEffect(() => {
    if (completo) return
    endRef.current?.scrollIntoView({ block: 'nearest' })
  }, [revelado, completo])

  const visible = sinMovimiento ? fullText : fullText.slice(0, revelado)
  const lineas = visible.split('\n')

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
          {msg.cache_hit && <span className="badge badge-cache">Cache HIT</span>}
          {msg.guardrail && <span className="badge badge-warn">⚠ Guardrail</span>}
          {msg.confianza === 'baja' && <span className="badge badge-low">Confianza baja</span>}
        </div>
      )}
    </div>
  )
}

// --- Bubble de error del bot ---
function ErrorBubble({ err }) {
  return (
    <div className={`bot-bubble bot-bubble--error ${err.status === 402 ? 'bot-bubble--paywall' : ''}`}>
      <p>
        {err.status === 402 ? '🔒 ' : '⚠️ '}
        {err.msg}
      </p>
      {err.status === 402 && (
        <button className="btn-plan" disabled>Ver planes (próximamente)</button>
      )}
    </div>
  )
}

// --- Microfono: estados idle / recording / processing ---
function MicDock({ onSend, loading }) {
  const [micState, setMicState] = useState('idle')  // idle | recording | processing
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

  // Cuando el padre termina de procesar, volver a idle
  useEffect(() => {
    if (!loading && micState === 'processing') {
      setMicState('idle')
    }
  }, [loading, micState])

  function handleTap() {
    if (micState === 'idle')      { startRecording(); return }
    if (micState === 'recording') { stopRecording();  return }
    // processing: boton desactivado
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
          micState === 'idle'       ? 'Iniciar consulta por voz' :
          micState === 'recording'  ? 'Tocar para enviar' :
          'Procesando...'
        }
      >
        {micState === 'processing' ? '⏳' : '🎙️'}
      </button>

      <div className="mic-hint">
        {micState === 'idle'      && 'Toca para consultar'}
        {micState === 'recording' && 'Grabando... toca para enviar'}
        {micState === 'processing'&& 'Procesando...'}
      </div>
    </div>
  )
}

// --- App principal ---
export default function App() {
  const [ciudad,   setCiudad]   = useState('CDMX')
  const [mensajes, setMensajes] = useState([])  // [{tipo, _id, texto?, respuesta?, ...}]
  const [loading,  setLoading]  = useState(false)
  const [texto,    setTexto]    = useState('')
  const chatEndRef = useRef(null)
  const idRef      = useRef(0)

  // ---- Audio compartido (uno solo para toda la app) ----
  // Vive aqui (no en cada burbuja) para poder DESBLOQUEARLO durante el gesto de
  // envio y reproducir la respuesta automaticamente cuando llega, ~30s despues,
  // sin que el navegador bloquee el autoplay (clave en moviles / iOS).
  const audioRef         = useRef(null)
  const audioUnlockedRef = useRef(false)
  // { id: <_id del mensaje activo|null>, playing: bool, duration: number|null }
  const [audioState, setAudioState] = useState({ id: null, playing: false, duration: null })

  function desbloquearAudio() {
    const el = audioRef.current
    if (!el || audioUnlockedRef.current) return
    try {
      el.src = SILENT_WAV
      const p = el.play()
      if (p && typeof p.then === 'function') {
        p.then(() => { el.pause(); audioUnlockedRef.current = true })
         .catch(() => { /* el navegador no dejo ni el silencio; quedara el ▶ */ })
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
      p.catch(() => { /* autoplay bloqueado: el usuario puede picar ▶ */ })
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

  // Scroll al ultimo mensaje
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [mensajes])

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
    // DESBLOQUEO de audio dentro del gesto del usuario (antes de cualquier await).
    desbloquearAudio()
    setLoading(true)

    // Agregar burbuja del usuario (texto o indicador de voz)
    const userMsg = { tipo: 'user', _id: ++idRef.current, texto: query || '🎙️ Consulta por voz...' }
    setMensajes(prev => [...prev, userMsg])

    try {
      let data
      if (audioBlob) {
        data = await consultarVoz(audioBlob, ciudad)
        if (data.query_texto) {
          setMensajes(prev => {
            const copia = [...prev]
            copia[copia.length - 1] = { ...copia[copia.length - 1], texto: `🎙️ "${data.query_texto}"` }
            return copia
          })
        }
      } else {
        data = await consultarTexto(query, ciudad)
      }
      const botId = ++idRef.current
      setMensajes(prev => [...prev, { tipo: 'bot', _id: botId, ...data }])
      // Autoplay EN PARALELO con el efecto maquina de escribir: el <audio>
      // compartido ya quedo desbloqueado en el gesto, asi que esto suena solo.
      if (data.audio_url) reproducir(botId, data.audio_url)
    } catch (err) {
      const msg = MENSAJES_ERROR[err.status] || err.message || 'Error inesperado.'
      setMensajes(prev => [...prev, { tipo: 'error', _id: ++idRef.current, status: err.status, msg }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="app-shell">
      {/* Audio compartido, oculto. Uno para toda la app (ver nota arriba). */}
      <audio
        ref={audioRef}
        playsInline
        preload="auto"
        style={{ display: 'none' }}
        onPlay={() => setAudioState(s => ({ ...s, playing: true }))}
        onPause={() => setAudioState(s => ({ ...s, playing: false }))}
        onEnded={() => setAudioState(s => ({ ...s, playing: false }))}
        onLoadedMetadata={e => {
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
        <div className="header-avatar" aria-label="Perfil de usuario">👤</div>
      </header>

      {/* ---- Selector de ciudad ---- */}
      <div className="city-row">
        <select
          className="city-select"
          value={ciudad}
          onChange={e => setCiudad(e.target.value)}
          disabled={loading}
          aria-label="Selecciona tu ciudad"
        >
          {CIUDADES.map(c => (
            <option key={c.value} value={c.value}>{c.label}</option>
          ))}
        </select>
      </div>

      {/* ---- Zona de chat ---- */}
      <main className="chat-zone" role="log" aria-live="polite" aria-label="Conversación">
        {mensajes.length === 0 && (
          <div className="chat-empty">
            <p className="chat-empty-icon">⚖️</p>
            <p className="chat-empty-title">¿Tienes una duda vial?</p>
            <p className="chat-empty-sub">Toca el micrófono o escribe tu pregunta abajo.</p>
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
            return <ErrorBubble key={m._id} err={m} />
          }
          return null
        })}

        {loading && (
          <div className="bot-bubble bot-bubble--typing" aria-label="Procesando...">
            <div className="typing-dots">
              <span /><span /><span />
            </div>
          </div>
        )}

        <div ref={chatEndRef} />
      </main>

      {/* ---- Microfono (entrada principal) ---- */}
      <MicDock onSend={enviarVoz} loading={loading} />

      {/* ---- Input de texto (alternativa) ---- */}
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
    </div>
  )
}
