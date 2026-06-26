/**
 * PlanesModal.jsx
 * Modal de seleccion de plan con MercadoPago.
 * Props:
 *   onClose()  — cierra el modal
 *   token      — JWT del usuario
 */

import { useState, useEffect } from 'react'

const CUPOS_TOTAL = 333

const FAMILIAS = [
  {
    id:    'basico',
    nombre: 'Basico',
    emoji:  '🛡️',
    desc:   'Para el conductor que quiere estar cubierto',
    tiers: [
      {
        // TEMPORAL: plan de prueba tecnica — QUITAR tras verificar flujo end-to-end
        id:        'prueba_20',
        duracion:  'Prueba',
        consultas: 1,
        precio:    '$20',
        tachado:   null,
        nota:      '⚠️ Plan de prueba tecnica — temporal',
        cupos:     false,
      },
      {
        id:        'basico_1m',
        duracion:  '1 mes',
        consultas: 12,
        precio:    '$100',
        tachado:   null,
        nota:      'Expira en 1 mes o al agotar consultas',
        cupos:     false,
      },
      {
        id:        'basico_3m',
        duracion:  '3 meses',
        consultas: 25,
        precio:    '$189',
        tachado:   '$299',
        nota:      'Expira en 3 meses o al agotar consultas',
        cupos:     true,
        destacado: true,
      },
      {
        id:        'basico_6m',
        duracion:  '6 meses',
        consultas: 50,
        precio:    '$299',
        tachado:   '$499',
        nota:      'Expira en 6 meses o al agotar consultas',
        cupos:     true,
      },
    ],
  },
  {
    id:    'pro',
    nombre: 'Pro',
    emoji:  '⚡',
    desc:   'Para flotillas, Uber, Didi, Rappi y empresas de transporte',
    tiers: [
      {
        id:        'pro_3m',
        duracion:  '3 meses',
        consultas: null,
        precio:    null,
        tachado:   null,
        nota:      'Plan a la medida segun el tamano de tu flota',
        cupos:     false,
        destacado: true,
        contactar: true,
      },
    ],
  },
]

// Componente del contador de cupos
function ContadorCupos({ planId }) {
  const [datos, setDatos] = useState(null)

  useEffect(() => {
    fetch(`/pagos/cupos/${planId}`)
      .then(r => r.json())
      .then(d => setDatos(d))
      .catch(() => setDatos(null))
  }, [planId])

  if (!datos) return null

  const pct = datos.restantes / CUPOS_TOTAL
  const urgente = pct < 0.3

  return (
    <div className={`cupos-contador ${urgente ? 'cupos-contador--urgente' : ''}`}>
      <span className="cupos-barra" style={{ '--pct': `${pct * 100}%` }} />
      <span className="cupos-texto">
        {urgente ? '🔥 ' : ''}
        {datos.restantes} de {CUPOS_TOTAL} disponibles a este precio
      </span>
    </div>
  )
}

export default function PlanesModal({ onClose, token }) {
  const [cargando, setCargando] = useState(null)
  const [error, setError]       = useState('')

  async function elegirPlan(planId) {
    setCargando(planId)
    setError('')
    try {
      const res = await fetch('/pagos/mercadopago/preferencia', {
        method:  'POST',
        headers: {
          'Content-Type':  'application/json',
          'Authorization': `Bearer ${token}`,
        },
        body: JSON.stringify({ plan: planId }),
      })

      if (!res.ok) {
        const data = await res.json()
        throw new Error(data.detail || `Error ${res.status}`)
      }

      const data = await res.json()
      window.location.href = data.init_point
    } catch (e) {
      setError(e.message || 'Error al conectar con el servidor de pagos.')
      setCargando(null)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-box" onClick={e => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Cerrar">✕</button>

        <h2 className="modal-title">Elige tu plan</h2>
        <p className="modal-sub">
          Pago unico. Sin renovacion automatica.<br/>
          <span className="modal-aviso">Las consultas no usadas y el tiempo vencido no se acumulan.</span>
        </p>

        <div className="planes-familias">
          {FAMILIAS.map(fam => (
            <div key={fam.id} className={`plan-familia plan-familia--${fam.id}`}>
              <div className="plan-familia-header">
                <span className="plan-familia-emoji">{fam.emoji}</span>
                <span className="plan-familia-nombre">{fam.nombre}</span>
              </div>
              <p className="plan-familia-desc">{fam.desc}</p>

              <div className="plan-tiers">
                {fam.tiers.map(t => (
                  <div
                    key={t.id}
                    className={`plan-tier ${t.destacado ? 'plan-tier--destacado' : ''}`}
                  >
                    {t.destacado && <span className="plan-tier-badge">Mejor valor</span>}

                    <div className="plan-tier-info">
                      <span className="plan-tier-duracion">{t.duracion}</span>
                      {t.consultas && (
                        <span className="plan-tier-consultas">{t.consultas} consultas</span>
                      )}
                      <span className="plan-tier-nota">{t.nota}</span>
                      {t.cupos && <ContadorCupos planId={t.id} />}
                    </div>

                    <div className="plan-tier-right">
                      {t.contactar ? (
                        <>
                          <span className="plan-tier-precio plan-tier-precio--contactar">Empresas</span>
                          <a
                            className="btn-pagar btn-pagar--contactar"
                            href="mailto:contacto.abogadovial@gmail.com?subject=Plan Pro Flotilla"
                          >
                            Contactar
                          </a>
                        </>
                      ) : (
                        <>
                          <div className="plan-tier-precios">
                            {t.tachado && (
                              <span className="plan-tier-tachado">{t.tachado}</span>
                            )}
                            <span className="plan-tier-precio">{t.precio}</span>
                          </div>
                          <button
                            className="btn-pagar"
                            onClick={() => elegirPlan(t.id)}
                            disabled={cargando !== null}
                          >
                            {cargando === t.id ? '...' : 'Pagar'}
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>

        {error && <p className="modal-error">⚠️ {error}</p>}

        <p className="modal-footer">
          Pago seguro via <strong>MercadoPago</strong>.
          Regresas aqui automaticamente al completar.
        </p>
      </div>
    </div>
  )
}
