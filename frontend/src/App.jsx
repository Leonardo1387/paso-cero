import { useState, useRef, useEffect } from 'react'
import { consultarTextoStream, obtenerEstadoUsuario, buscarTesis, bibliografiaRama, dofPublicaciones } from './api'
import { iniciarSesion, registrarse, cerrarSesion, obtenerSesion, onAuthCambio } from './auth'
import PlanesModal from './PlanesModal'
import './App.css'

const BASE_API = import.meta.env.VITE_API_URL || ''

// Ramas del Escudo Legal con jurisprudencia (GET /tesis valida contra estas 5).
// Labels espejados de api.py (_ETIQUETAS_ESCUDO, handoff _26).
const RAMAS_JURIS = [
  { value: 'LABORAL',     emoji: '👷', nombre: 'Laboral',                 sub: 'LFT + LSS + LIFNVT' },
  { value: 'FISCAL-SAT',  emoji: '🧾', nombre: 'Fiscal / SAT',            sub: 'CFF + IVA + IEPS + RMF' },
  { value: 'COMEX',       emoji: '🚢', nombre: 'Comercio Exterior',       sub: 'Ley Aduanera + RGCE + T-MEC' },
  { value: 'CORPORATIVO', emoji: '🏢', nombre: 'Corporativo / Mercantil', sub: 'Código de Comercio + LGSM' },
  { value: 'CONSUMIDOR',  emoji: '⚖️', nombre: 'Consumidor / Código Civil', sub: 'LFPC + CCF' },
]

// CIUDADES se carga dinamicamente desde /ciudades al arrancar la app.
// Al agregar una ciudad nueva en el backend (07-index/<CIUDAD>/) aparece
// aqui automaticamente sin rebuild del frontend.
const CIUDADES_FALLBACK = [
  { value: 'CONSTITUCION',  label: '📜 Constitución Política (CPEUM)' },
  { value: 'CONSUMIDOR',    label: '⚖️ Consumidor / Código Civil (LFPC + CCF)' },
  { value: 'LABORAL',       label: '👷 Laboral (LFT + LSS + LIFNVT)' },
  { value: 'FISCAL-SAT',    label: '🧾 Fiscal / SAT (CFF + IVA + IEPS + RMF)' },
  { value: 'COMEX',         label: '🚢 Comercio Exterior (Ley Aduanera + RGCE + T-MEC)' },
  { value: 'CORPORATIVO',   label: '🏢 Corporativo / Mercantil (Código de Comercio + LGSM)' },
]

const MENSAJES_ERROR = {
  401: 'Sesión no válida. Por favor inicia sesión de nuevo.',
  402: 'Límite de consultas alcanzado. Actualiza tu plan para continuar.',
  422: 'No encontré información suficiente en el reglamento para responder esto.',
  429: 'Demasiadas solicitudes. Espera un momento e intenta de nuevo.',
}

const TW_CPS_DEFAULT = 42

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
          <span className="auth-logo-text">Escudo Legal</span>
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
function BotBubble({ msg }) {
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

  // Al terminar el streaming (onDone pone streaming=false), revelar todo el texto:
  // el typewriter corrió con fullText vacío (revelado=0) y sin esto `completo`
  // nunca sería true → el texto desaparecería y los badges no aparecerían (handoff _27 §3).
  const fueStreamingRef = useRef(esStreaming)
  useEffect(() => {
    if (fueStreamingRef.current && !esStreaming) setRevelado(fullText.length)
    fueStreamingRef.current = esStreaming
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [esStreaming])

  function revelarTodo() {
    if (rafRef.current) cancelAnimationFrame(rafRef.current)
    setRevelado(fullText.length)
  }

  useEffect(() => {
    if (completo) return
    endRef.current?.scrollIntoView({ block: 'nearest' })
  }, [revelado, completo])

  const visible = (sinMovimiento || esStreaming) ? fullText : fullText.slice(0, revelado)
  const lineas  = visible.split('\n')

  return (
    <div
      className="bot-bubble"
      onClick={() => { if (!completo) revelarTodo() }}
      title={!completo ? 'Toca para ver toda la respuesta' : undefined}
    >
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
// JurisTab — pestaña Jurisprudencia (handoff _26: consume GET /tesis, $0)
// ---------------------------------------------------------------------------
function JurisTab({ token }) {
  const [rama,      setRama]      = useState(null)    // null = grid de ramas
  const [query,     setQuery]     = useState('')
  const [resultados,setResultados]= useState(null)    // {tesis:[...]} | null
  const [cargando,  setCargando]  = useState(false)
  const [error,     setError]     = useState(null)

  async function buscar(e) {
    e?.preventDefault()
    const q = query.trim()
    if (!q || !rama || cargando) return
    setCargando(true)
    setError(null)
    try {
      const data = await buscarTesis(rama.value, q)
      setResultados(data)
    } catch (err) {
      setError(err.status === 401
        ? 'Tu sesión expiró. Vuelve a iniciar sesión.'
        : (err.message || 'No se pudo buscar. Intenta de nuevo.'))
      setResultados(null)
    } finally {
      setCargando(false)
    }
  }

  // Al entrar a una rama nueva se limpia el resultado anterior
  function entrar(r) {
    setRama(r)
    setResultados(null)
    setError(null)
  }

  // ---- vista 1: grid de ramas ----
  if (!rama) {
    return (
      <div className="juris-wrap">
        <div className="juris-head">
          <h2 className="juris-title">Jurisprudencia y tesis</h2>
          <p className="juris-sub">
            Criterios del Semanario Judicial por rama del Escudo Legal.
            La búsqueda no descuenta tus consultas.
          </p>
        </div>
        <div className="rama-list">
          {RAMAS_JURIS.map(r => (
            <button key={r.value} className="rama-row" onClick={() => entrar(r)}>
              <span className="rama-emoji">{r.emoji}</span>
              <span className="rama-txt">
                <span className="rama-name">{r.nombre}</span>
                <span className="rama-sub">{r.sub}</span>
              </span>
              <span className="rama-arrow" aria-hidden="true">›</span>
            </button>
          ))}
        </div>
      </div>
    )
  }

  // ---- vista 2: búsqueda + cards ----
  return (
    <div className="juris-wrap">
      <form className="search-row" onSubmit={buscar}>
        <button type="button" className="back-btn" onClick={() => { setRama(null); setResultados(null) }} aria-label="Volver a ramas">←</button>
        <input
          className="search-input"
          placeholder={`Buscar tesis en ${rama.nombre}...`}
          value={query}
          onChange={e => setQuery(e.target.value)}
          maxLength={120}
          autoFocus
        />
        <button type="submit" className="search-btn" disabled={cargando || query.trim().length < 3}>
          {cargando ? '…' : 'Buscar'}
        </button>
      </form>

      {error && <p className="juris-error">{error}</p>}

      {resultados && (
        <>
          <p className="search-meta">
            {resultados.tesis.length === 0
              ? `Sin resultados para “${resultados.query}” en ${rama.nombre}.`
              : `${resultados.tesis.length} tesis en ${rama.nombre} · no descuenta consultas`}
          </p>
          <div className="tesis-list">
            {resultados.tesis.map((t, i) => (
              <article key={t.registro || i} className="tesis-card">
                <div className="tesis-top">
                  {t.clave && <span className="tesis-clave">{t.clave}</span>}
                  <span className={`tesis-tipo ${/Localizacion:\s*\[J\]/.test(t.texto || '') ? 'tipo-j' : 'tipo-ta'}`}>
                    {/Localizacion:\s*\[J\]/.test(t.texto || '') ? 'Jurisprudencia' : 'Tesis aislada'}
                  </span>
                  {t.fecha_publicacion && (
                    <span className="tesis-fecha">
                      {new Date(t.fecha_publicacion).toLocaleDateString('es-MX', { day: '2-digit', month: '2-digit', year: 'numeric' })}
                    </span>
                  )}
                </div>
                <h3 className="tesis-rubro">{t.rubro || '(sin rubro)'}</h3>
                <p className="tesis-organo">
                  {[t.organo, t.epoca, t.registro ? `Reg. ${t.registro}` : null].filter(Boolean).join(' · ')}
                </p>
              </article>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// DofTab — pestaña DOF (consume GET /dof, $0): lista de notas multi-rama
// extraídas por el pipeline diario + filtro por rama + búsqueda full-text +
// texto íntegro. Las notas dudosas van etiquetadas ⚠️ (opción A, 2026-09-18).
// ---------------------------------------------------------------------------
const _DOF_RAMAS = ['COMEX', 'LABORAL', 'FISCAL-SAT', 'CONSUMIDOR', 'CORPORATIVO']

function DofTab({ token }) {
  const [query,     setQuery]     = useState('')
  const [rama,      setRama]      = useState('')      // '' = todas las ramas
  const [notas,     setNotas]     = useState(null)   // {total, notas:[]} | null
  const [cargando,  setCargando]  = useState(false)
  const [error,     setError]     = useState(null)
  const [abierta,   setAbierta]   = useState(null)   // codigo con texto íntegro
  const [textoNota, setTextoNota] = useState(null)   // cuerpo de la nota abierta

  async function cargar(q = '', r = rama) {
    setCargando(true)
    setError(null)
    try {
      const data = await dofPublicaciones({ q: q.trim(), rama: r, limit: 50 })
      setNotas(data)
    } catch (err) {
      setError(err.status === 401
        ? 'Tu sesión expiró. Vuelve a iniciar sesión.'
        : (err.message || 'No se pudo cargar el DOF. Intenta de nuevo.'))
      setNotas(null)
    } finally {
      setCargando(false)
    }
  }

  // Carga inicial al montar (o al recuperar sesión)
  useEffect(() => {
    if (token) cargar('')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token])

  function buscar(e) {
    e?.preventDefault()
    cargar(query)
  }

  function cambiarRama(r) {
    const nueva = rama === r ? '' : r   // re-click en el chip activo = quitar filtro
    setRama(nueva)
    cargar(query, nueva)
  }

  async function verTexto(nota) {
    if (abierta === nota.codigo) { setAbierta(null); setTextoNota(null); return }
    setAbierta(nota.codigo)
    if (nota.tiene_texto) {
      try {
        const data = await dofPublicaciones({ fecha: nota.fecha, limit: 50, incluirTexto: true })
        const hit = (data.notas || []).find(n => n.codigo === nota.codigo)
        setTextoNota(hit?.cuerpo || '(texto no disponible)')
      } catch {
        setTextoNota('(no se pudo cargar el texto)')
      }
    } else {
      setTextoNota('(esta nota aún no tiene texto extraído — corre E3 del pipeline DOF)')
    }
  }

  const fmtFecha = iso => {
    if (!iso) return '—'
    const d = new Date(iso + 'T12:00:00')
    return isNaN(d) ? iso : d.toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: 'numeric' })
  }

  return (
    <div className="juris-wrap">
      <div className="juris-head">
        <h2 className="juris-title">📰 DOF · Publicaciones por rama</h2>
        <p className="juris-sub">
          Notas del Diario Oficial de la Federación clasificadas por rama del derecho
          (pipeline diario automático). Ver el DOF no descuenta tus consultas.
        </p>
      </div>

      <div className="dof-ramas" role="group" aria-label="Filtrar por rama">
        <button
          type="button"
          className={`dof-chip ${rama === '' ? 'dof-chip--active' : ''}`}
          onClick={() => cambiarRama('')}
        >Todas</button>
        {_DOF_RAMAS.map(r => (
          <button
            key={r}
            type="button"
            className={`dof-chip ${rama === r ? 'dof-chip--active' : ''}`}
            onClick={() => cambiarRama(r)}
          >{r}</button>
        ))}
      </div>

      <form className="search-row" onSubmit={buscar}>
        <input
          className="search-input"
          placeholder="Buscar en el DOF (ej. antidumping, salario mínimo, 69-B)..."
          value={query}
          onChange={e => setQuery(e.target.value)}
          aria-label="Buscar notas del DOF"
        />
        <button className="search-btn" type="submit" disabled={cargando} aria-label="Buscar">
          {cargando ? '…' : 'Buscar'}
        </button>
      </form>

      {error && <p className="biblio-error">{error}</p>}
      {cargando && !notas && <p className="biblio-loading">Cargando notas del DOF…</p>}

      {notas && (
        <>
          <p className="search-meta">
            {notas.total === 0
              ? 'Sin notas que coincidan.'
              : `${notas.total} nota${notas.total === 1 ? '' : 's'} publicada${notas.total === 1 ? '' : 's'}${rama ? ` · rama ${rama}` : ''} · sin costo`}
          </p>
          <div className="tesis-list">
            {notas.notas.map((n, i) => (
              <article key={n.codigo || i} className={`tesis-card ${n.dudosa ? 'tesis-card--dudosa' : ''}`}>
                <div className="tesis-top">
                  <span className="tesis-clave">{fmtFecha(n.fecha)}</span>
                  <span className="tesis-tipo tipo-j">{n.dependencia || 'DOF'}</span>
                </div>
                <h3 className="tesis-rubro">
                  {n.titulo || '(sin título)'}
                  {n.dudosa && (
                    <span className="dof-dudosa-tag" title="Clasificación con confianza baja del clasificador automático">
                      ⚠️ Por confirmar — podría pertenecer a otra rama del derecho
                    </span>
                  )}
                </h3>
                <p className="tesis-organo">
                  {Array.isArray(n.ramas) ? n.ramas.join(' · ') : Array.isArray(n.materias) ? n.materias.join(' · ') : String(n.materias || '')}
                  {n.caracteres ? ` · ${n.caracteres.toLocaleString('es-MX')} caracteres` : ''}
                </p>
                {abierta !== n.codigo && (n.extracto || '').length > 0 && (
                  <p className="tesis-organo">{n.extracto}…</p>
                )}
                <div className="dof-actions">
                  <button className="dof-ver" type="button" onClick={() => verTexto(n)}>
                    {abierta === n.codigo ? '▲ Ocultar texto' : '▼ Ver texto íntegro'}
                  </button>
                  {n.url && (
                    <a className="dof-link" href={n.url} target="_blank" rel="noreferrer">
                      Ver en dof.gob.mx ↗
                    </a>
                  )}
                </div>
                {abierta === n.codigo && (
                  <pre className="dof-texto">{textoNota ?? 'Cargando…'}</pre>
                )}
              </article>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// BiblioPanel — bibliografía de la rama activa (GET /bibliografia, $0)
// ---------------------------------------------------------------------------
function BiblioPanel({ rama, labelRama, onClose }) {
  const [data,     setData]     = useState(null)
  const [cargando, setCargando] = useState(true)
  const [error,    setError]    = useState(null)
  const [verTodo,  setVerTodo]  = useState(false)

  useEffect(() => {
    let vivo = true
    setCargando(true)
    setError(null)
    setData(null)
    setVerTodo(false)
    bibliografiaRama(rama)
      .then(d => { if (vivo) setData(d) })
      .catch(e => {
        if (!vivo) return
        setError(e.status === 401
          ? 'Tu sesión expiró. Vuelve a iniciar sesión.'
          : (e.message || 'No se pudo cargar la bibliografía.'))
      })
      .finally(() => { if (vivo) setCargando(false) })
    return () => { vivo = false }
  }, [rama])

  const fmtFecha = iso => {
    if (!iso) return '—'
    const d = new Date(iso + 'T12:00:00')
    return isNaN(d) ? iso : d.toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: 'numeric' })
  }

  return (
    <div className="biblio-panel" role="dialog" aria-label={`Bibliografía de ${labelRama}`}>
      <div className="biblio-head">
        <div>
          <h3 className="biblio-title">📖 Bibliografía · {labelRama}</h3>
          <p className="biblio-sub">Todo lo que contiene este cerebro jurídico</p>
        </div>
        <button className="biblio-close" onClick={onClose} aria-label="Cerrar bibliografía">✕</button>
      </div>

      {cargando && <p className="biblio-loading">Cargando bibliografía…</p>}
      {error && <p className="biblio-error">{error}</p>}

      {data && (
        <>
          <div className="biblio-metrics">
            <div className="biblio-metric">
              <span className="biblio-metric-num">{data.total_documentos}</span>
              <span className="biblio-metric-lbl">documentos</span>
            </div>
            <div className="biblio-metric">
              <span className="biblio-metric-num">{data.total_fragmentos.toLocaleString('es-MX')}</span>
              <span className="biblio-metric-lbl">fragmentos</span>
            </div>
            {data.tesis_indexadas != null && (
              <div className="biblio-metric">
                <span className="biblio-metric-num">{data.tesis_indexadas.toLocaleString('es-MX')}</span>
                <span className="biblio-metric-lbl">tesis</span>
              </div>
            )}
          </div>

          <div className="biblio-updated">
            🗓️ Última actualización del índice: <b>{fmtFecha(data.ultima_indexacion)}</b>
            <span className="biblio-cadencia">{data.cadencia}</span>
          </div>

          <ul className={`biblio-docs ${verTodo ? '' : 'biblio-docs--corta'}`}>
            {data.documentos.map((d, i) => (
              <li key={d.nombre} className="biblio-doc">
                <span className="biblio-doc-name">{d.nombre}</span>
                {d.tipo && <span className="biblio-doc-tipo">{d.tipo}</span>}
                <span className="biblio-doc-frags">{d.fragmentos.toLocaleString('es-MX')} frag.</span>
                {d.actualizado && <span className="biblio-doc-fecha">{fmtFecha(d.actualizado)}</span>}
              </li>
            ))}
          </ul>
          {data.documentos.length > 8 && (
            <button className="biblio-more" onClick={() => setVerTodo(v => !v)}>
              {verTodo ? 'Mostrar menos' : `Ver los ${data.documentos.length} documentos`}
            </button>
          )}
        </>
      )}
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
  const [ciudad,       setCiudad]       = useState('CORPORATIVO')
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

  // --- Navegación por pestañas (handoff _26): consultas | juris | dof ---
  const [tab, setTab] = useState('consultas')

  // --- Panel de bibliografía de la rama activa (opción A: clic junto al selector) ---
  const [verBiblio, setVerBiblio] = useState(false)

  // --- Tema claro/oscuro (diseños B/C conmutables, persistido en localStorage) ---
  const [tema, setTema] = useState(() => {
    try { return localStorage.getItem('pz_tema') || 'claro' } catch { return 'claro' }
  })
  useEffect(() => {
    document.documentElement.dataset.tema = tema
    try { localStorage.setItem('pz_tema', tema) } catch { /* modo privado */ }
  }, [tema])

  // Resolver sesion inicial + suscribirse a cambios
  // MODO DIRECTO (Jorge): entra sin registro/login. PantallaAuth y auth.js
  // (registrarse/iniciarSesion) se mantienen en el codigo pero no se
  // renderizan en esta instancia de produccion. Reversible: restaurar el
  // useEffect original y el if (!sesion) de abajo.
  // IMPORTANTE: NO suscribirse a onAuthCambio, porque Supabase no tiene
  // sesion real y su callback con null sobrescribiria la sesion fija.
  // FIX SEGURIDAD 27-nov-2026: el token del modo directo YA NO es el literal
  // 'directo' (quedó documentado en un repo público). Se lee de la variable
  // de entorno de build VITE_DIRECTO_TOKEN. El backend exige la misma variable
  // (DIRECTO_TOKEN, >=32 chars); si no coincide o no está, rechaza con 401.
  // Para desactivar del todo el piloto: no definir ninguna de las dos.
  useEffect(() => {
    const tok = import.meta.env.VITE_DIRECTO_TOKEN || ''
    if (!tok) { setSesion(null); return }
    setSesion({ user: { id: 'jorge-directo', email: 'jorge@puente-latam.mx' }, access_token: tok })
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
  // FIX 2026-09-28: limpiar el chat al cambiar de usuario/sesion — antes los
  // mensajes del usuario anterior seguian visibles tras hacer logout+login
  // con otro correo (bug de aislamiento visual; los datos nunca se cruzaron en BD).
  useEffect(() => {
    setMensajes([])
    if (!sesion) { setEstadoUsr(null); return }
    obtenerEstadoUsuario()
      .then(d => setEstadoUsr(d))
      .catch(() => setEstadoUsr(null))
  }, [sesion?.user?.id])

  // Refrescar estado despues de cada consulta exitosa
  function refrescarEstado() {
    if (!sesion) return
    obtenerEstadoUsuario().then(d => setEstadoUsr(d)).catch(() => {})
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

  // --- Envio (la app es puro texto — decisión del usuario, handoff _27) ---
  async function enviarTexto(e) {
    e.preventDefault()
    const q = texto.trim()
    if (!q || loading) return
    setTexto('')
    await procesar(q)
  }

  async function procesar(query) {
    setLoading(true)

    // HANDOFF_MVP_2026-09-29_33 (OPCIÓN A): construir el historial del hilo
    // ANTES de agregar el userMsg actual. Últimos 8 mensajes útiles (dentro del
    // límite de 10 del backend), mapeados a {rol, contenido}, filtrando
    // burbujas vacías/streaming y errores. La memoria es POR usuario por
    // construcción: `mensajes` ya se limpia al cambiar de sesión (fix d103034).
    const historial = mensajes
      .filter(m => (m.tipo === 'user' && m.texto) ||
                   (m.tipo === 'bot' && m.respuesta && !m.streaming))
      .slice(-8)
      .map(m => m.tipo === 'user'
        ? { rol: 'user', contenido: m.texto }
        : { rol: 'bot',  contenido: m.respuesta })

    const userMsg = { tipo: 'user', _id: ++idRef.current, texto: query }
    setMensajes(prev => [...prev, userMsg])

    // Liberar el hilo principal para que el browser pueda pintar el estado de carga
    // (loading dots + texto de etapa) ANTES de disparar la llamada pesada al agente.
    // Sin este setTimeout el DOM no llega a actualizarse en pantalla, especialmente
    // en iOS Safari/PWA donde la pintura queda bloqueada hasta el primer microtask checkpoint.
    await new Promise(resolve => setTimeout(resolve, 100))

    try {
      // --- Texto: streaming SSE — el texto aparece en ~2-3s ---
      const botId = ++idRef.current
        // Insertar burbuja vacía con streaming=true para mostrar cursor/progreso
        setMensajes(prev => [...prev, { tipo: 'bot', _id: botId, respuesta: '', streaming: true }])

        let textoBuf = ''
        let metaInfo = {}
        let etapaActiva = true   // mientras true, aún mostramos el flujo de etapas

        await consultarTextoStream(query, ciudad, {
          historial,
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
      {/* ---- Header ---- */}
      <header className="app-header">
        <div className="header-top">
          <div className="brand">
            <span className="brand-badge" aria-hidden="true">⚖️</span>
            <span className="brand-txt">
              <span className="brand-name">Escudo Legal</span>
              <span className="brand-sub">ESCUDO LEGAL · 5 RAMAS</span>
            </span>
          </div>

          <div className="header-right">
            <div className="header-quota" title={`Plan ${estadoUsr?.plan ?? ''}: ${estadoUsr?.queries_usadas ?? '?'}/${limite} consultas usadas`}>
              <span className="quota-num">{restantes}</span>
              <span className="quota-label"> consultas</span>
            </div>
            <button
              className="theme-toggle"
              onClick={() => setTema(t => (t === 'claro' ? 'oscuro' : 'claro'))}
              title={tema === 'claro' ? 'Cambiar a modo nocturno' : 'Cambiar a modo claro'}
              aria-label="Cambiar tema"
            >
              {tema === 'claro' ? '🌙' : '☀️'}
            </button>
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
        </div>
        <div className="header-user">
          <span className="welcome">Hola, <b>{emailUser}</b></span>
        </div>
      </header>

      {/* ---- Aviso iOS install ---- */}
      {esIOS && (
        <div className="aviso-ios">
          En iPhone: toca Compartir &#x2197; y luego "Agregar a pantalla de inicio".
        </div>
      )}

      {/* ---- Área principal: sidebar (desktop) + contenido por pestañas ---- */}
      <main className="main-area">
      <nav className="sidebar" aria-label="Secciones">
        <button className={`side-btn ${tab === 'consultas' ? 'side-btn--active' : ''}`} onClick={() => setTab('consultas')}>
          <span className="side-ico" aria-hidden="true">💬</span> Consultas
        </button>
        <button className={`side-btn ${tab === 'juris' ? 'side-btn--active' : ''}`} onClick={() => setTab('juris')}>
          <span className="side-ico" aria-hidden="true">📚</span> Jurisprudencia
        </button>
        <button className={`side-btn ${tab === 'dof' ? 'side-btn--active' : ''}`} onClick={() => setTab('dof')}>
          <span className="side-ico" aria-hidden="true">📰</span> DOF
        </button>
      </nav>

      {/* ---- Contenido: 3 pestañas ---- */}
      <div className="tab-content">
      <section className={`tab-view ${tab === 'consultas' ? 'tab-view--active' : ''}`} aria-label="Consultas">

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
        <button
          type="button"
          className={`biblio-btn ${verBiblio ? 'biblio-btn--activo' : ''}`}
          onClick={() => setVerBiblio(v => !v)}
          title="Ver la bibliografía de esta rama"
          aria-label="Ver bibliografía de la rama"
        >
          ℹ️
        </button>
      </div>

      {verBiblio && (
        <BiblioPanel
          rama={ciudad}
          labelRama={(ciudadesOpts.find(c => c.value === ciudad) || {}).label || ciudad}
          onClose={() => setVerBiblio(false)}
        />
      )}

      {/* ---- Zona de chat ---- */}
      <div className="chat-zone" role="log" aria-live="polite" aria-label="Conversación">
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
      </div>

      {/* ---- Input de texto ---- */}
      <form className="text-dock" onSubmit={enviarTexto} aria-label="Consulta por texto">
        <input
          className="text-input"
          type="text"
          placeholder="Escribe tu pregunta..."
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
      </section>

      {/* ---- Pestaña Jurisprudencia ---- */}
      <section className={`tab-view ${tab === 'juris' ? 'tab-view--active' : ''}`} aria-label="Jurisprudencia">
        <JurisTab token={sesion?.access_token} />
      </section>

      {/* ---- Pestaña DOF (real: GET /dof, pipeline diario) ---- */}
      <section className={`tab-view ${tab === 'dof' ? 'tab-view--active' : ''}`} aria-label="DOF">
        <DofTab token={sesion?.access_token} />
      </section>
      </div>{/* /tab-content */}
      </main>{/* /main-area */}

      {/* ---- Barra de pestañas móvil ---- */}
      <nav className="tabbar" aria-label="Secciones">
        <button className={tab === 'consultas' ? 'tab-btn tab-btn--active' : 'tab-btn'} onClick={() => setTab('consultas')}>
          <span className="tab-ico" aria-hidden="true">💬</span>
          <span className="tab-lbl">Consultas</span>
        </button>
        <button className={tab === 'juris' ? 'tab-btn tab-btn--active' : 'tab-btn'} onClick={() => setTab('juris')}>
          <span className="tab-ico" aria-hidden="true">📚</span>
          <span className="tab-lbl">Jurisprudencia</span>
        </button>
        <button className={tab === 'dof' ? 'tab-btn tab-btn--active' : 'tab-btn'} onClick={() => setTab('dof')}>
          <span className="tab-ico" aria-hidden="true">📰</span>
          <span className="tab-lbl">DOF</span>
        </button>
      </nav>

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
