"""
_consultas_monterrey.py — 15 consultas de Monterrey (HANDOFF #45/#46). GASTA.
Reusa EXACTAMENTE el camino real del harness (_recuperar_base + derechos + Sonnet),
ciudad="MONTERREY". MONTERREY es coleccion BASE SELECCIONABLE (NO overlay municipal):
no hay gate municipal propio; se rastrea el gate de DERECHOS-CIUDADANOS (auto-aplica
porque MTY no esta en router/derechos._EXCLUIDAS). Cache BYPASS (igual que el harness).

Todas las consultas estan ancladas al corpus REAL de MTY (grep-verificado vs
07-index/MONTERREY/fuente_norm.txt). 'esperado' = clasificacion de referencia:
  BASE     = debe responder con el Reglamento de Transito de Monterrey (grounded).
  DERECHOS = se espera que ademas dispare el gate de derechos-ciudadanos.
  FRONTERA = clasificar a que fuente cae (informativo, no penaliza).
"""
import os
import sys
import time as _t
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

CIUDAD = "MONTERREY"

CONSULTAS = [
    ("01_alcohol_multa", "BASE",
     "El alcoholimetro me marco arriba del limite y el oficial dice que me van a multar por "
     "manejar borracho. De cuantas cuotas es la multa por conducir en estado de ebriedad en "
     "Monterrey y que pasa si soy reincidente?"),
    ("02_limite_alcohol", "BASE",
     "A partir de cuantos gramos de alcohol por litro de sangre se considera que voy en estado "
     "de ebriedad segun el reglamento de transito de Monterrey?"),
    ("03_cinturon", "BASE",
     "Me pararon porque no traia puesto el cinturon de seguridad. Es obligatorio en Monterrey "
     "y de cuanto es la multa por no usarlo?"),
    ("04_casco_moto", "BASE",
     "Voy en motocicleta sin casco. Que dice el reglamento de Monterrey sobre el casco protector "
     "y de cuantas cuotas es la sancion por no traerlo?"),
    ("05_velocidad", "BASE",
     "Cual es la velocidad maxima permitida en el municipio de Monterrey y que pasa si excedo el "
     "limite en una zona escolar?"),
    ("06_licencia_vencida", "BASE",
     "Me detuvieron manejando con la licencia vencida. Estoy obligado a llevar la licencia vigente "
     "conmigo y de cuanto es la multa por manejar con licencia vencida o sin licencia en Monterrey?"),
    ("07_corralon", "BASE",
     "Se llevaron mi camioneta al corralon con la grua. En que casos pueden remitir mi vehiculo al "
     "deposito y que dice el reglamento de Monterrey sobre el arrastre?"),
    ("08_estacionar_prohibido", "BASE",
     "Me multaron por dejar el carro estacionado en doble fila y frente a una rampa para personas "
     "con discapacidad. En que lugares prohibe estacionar el reglamento de Monterrey?"),
    ("09_placas", "BASE",
     "Puedo circular sin placas en Monterrey si traigo un permiso de la autoridad municipal? Que "
     "dice el reglamento sobre los permisos para circular sin placas?"),
    ("10_semaforo_alto", "BASE",
     "Me infraccionaron por pasarme un alto en un crucero. Que reglas de preferencia y senal de ALTO "
     "aplica el reglamento de transito de Monterrey en los cruceros?"),
    ("11_audifonos", "BASE",
     "El oficial dice que es infraccion ir manejando con audifonos puestos. Que dice el reglamento de "
     "Monterrey sobre usar audifonos o ir distraido al conducir?"),
    ("12_requisitos_licencia", "BASE",
     "Que requisitos me piden para obtener la licencia de manejar en Monterrey, necesito examen medico "
     "y examen de manejo?"),
    ("13_cuanto_multa", "BASE",
     "Donde puedo ver el tabulador de multas del reglamento de transito de Monterrey y como se calcula "
     "el monto de cada sancion en cuotas?"),
    ("14_detencion_derechos", "DERECHOS",
     "Un policia de transito me detuvo, me esposo y no me quiso decir de que se me acusa ni me dejo "
     "hacer una llamada. Cuales son mis derechos como ciudadano durante una detencion de transito en "
     "Monterrey?"),
    ("15_ninos_asiento", "BASE",
     "Llevo a mis hijos pequenios en el carro. El reglamento de Monterrey obliga a que los ninos usen "
     "cinturon y viajen en el asiento de atras?"),
]


def main():
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("ERROR: falta ANTHROPIC_API_KEY")
        return 2

    import search as s

    def _recuperar_base(query, ciudad):
        try:
            from router import aeropuerto as _aero
            if ciudad.upper().startswith("CARRETERAS-FEDERAL") and _aero.gate(query) and _aero.existe():
                return _aero.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import guadalajara as _gdl
            if ciudad.upper().startswith("GUADALAJARA") and _gdl.gate(query) and _gdl.existe():
                return _gdl.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import servicios_auxiliares as _sa
            if ciudad.upper().startswith("CARRETERAS-FEDERAL") and _sa.gate(query) and _sa.existe():
                return _sa.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import retriever_router
            chunks, meta = retriever_router.buscar_con_router(query, api_key=api_key, ciudad=ciudad)
            if chunks:
                return chunks, meta
        except Exception as e:
            print(f"  [router fallo: {type(e).__name__}: {e}; fallback hibrido]")
        return s.buscar_con_evaluacion(query=query, top_k=12, filtro_ciudad=ciudad, verbose=False, api_key=api_key)

    def recuperar(query, ciudad):
        chunks, meta = _recuperar_base(query, ciudad)
        try:
            from router import derechos as _der
            ya_aumentado = bool(meta.get("aeropuerto_gate")) or \
                           ("servicios" in str(meta.get("estrategia", "")) or
                            "servaux" in str(meta.get("estrategia", "")))
            if (not ya_aumentado and _der.aplica(ciudad) and _der.existe() and _der.gate(query)):
                chunks, meta = _der.aumentar(query, chunks, meta, api_key=api_key, ciudad=ciudad)
        except Exception as e:
            print(f"  [derechos fallo: {type(e).__name__}: {e}]")
        return chunks, meta

    costo_total = 0.0
    resumen = []
    for cid, esperado, query in CONSULTAS:
        print("\n" + "=" * 72)
        print(f"--- [{cid}]  esperado={esperado} ---")
        chunks, meta = recuperar(query, CIUDAD)
        der_on = bool(meta.get("derechos_gate"))
        n_der = int(meta.get("n_derechos", 0) or 0)
        resp, uso = "", {}
        for _intento in range(3):
            resp, uso = s.generar_respuesta(query, chunks, api_key=api_key, meta_loop=meta)
            costo = float(uso.get("costo_usd", 0.0) or 0.0)
            if costo > 0 or (resp and "no se encontraron fragmentos" not in resp.lower()):
                break
            print(f"  [retry generacion {_intento+1} costo $0; reintento]")
            _t.sleep(3 * (_intento + 1))
        costo = float(uso.get("costo_usd", 0.0) or 0.0)
        costo_total += costo
        der_txt = "DERECHOS-ON" if der_on else "base-only"
        # falso-veto de Zapopan: base-only con costo $0.0000 y respuesta vacia
        falso_veto = (costo == 0.0 and (not resp or "no se encontraron fragmentos" in resp.lower()))
        match = "OK" if (
            (esperado == "DERECHOS" and der_on) or
            (esperado == "BASE" and not falso_veto) or
            (esperado == "FRONTERA")
        ) else "REVISAR"
        resumen.append((cid, esperado, der_txt, n_der, match, costo, falso_veto))
        print(f"  gate_derechos: {der_txt} (n_der={n_der}) | esperado={esperado} -> {match}")
        if falso_veto:
            print("  >>> ALERTA FALSO-VETO: costo $0 y respuesta vacia (sintoma Zapopan).")
        print(f"  costo: ${costo:.4f} | estrategia={meta.get('estrategia','')}")
        print("  RESPUESTA:")
        for ln in resp.splitlines():
            print("    " + ln)

    print("\n" + "=" * 72)
    print(f"RESUMEN 15 CONSULTAS MONTERREY | costo total: ${costo_total:.4f}")
    for cid, esp, dv, nd, match, costo, fv in resumen:
        flag = "OK " if match == "OK" else ">>>"
        veto = " [FALSO-VETO]" if fv else ""
        print(f"  {flag} {cid:26s} esp={esp:8s} {dv:11s} n_der={nd:2d} {match} (${costo:.4f}){veto}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
