"""
_consultas_cuernavaca.py — 15 consultas de Cuernavaca (HANDOFF #47). GASTA.
Reusa EXACTAMENTE el camino real del harness (_recuperar_base + derechos + Sonnet),
ciudad="CUERNAVACA". CUERNAVACA es coleccion BASE SELECCIONABLE (NO overlay municipal):
no hay gate municipal propio; se rastrea el gate de DERECHOS-CIUDADANOS (auto-aplica
porque CVA no esta en router/derechos._EXCLUIDAS). Cache BYPASS (igual que el harness).

Todas las consultas estan ancladas al corpus REAL de CVA (grep-verificado vs
07-index/CUERNAVACA/fuente_norm.txt). 'esperado' = clasificacion de referencia:
  BASE     = debe responder con el Reglamento de Transito de Cuernavaca (grounded).
  DERECHOS = se espera que ademas dispare el gate de derechos-ciudadanos.
  FRONTERA = clasificar a que fuente cae (informativo, no penaliza).

NOTA: Cuernavaca NO tiene tabla maestra de multas tipo Art.136 de Monterrey. El marco
sancionatorio vive en Art.75 (tipos de sancion: multa en dias de Salario Minimo General
de Morelos, arresto <=36h, retiro/remision del vehiculo al deposito). Las consultas de
monto por eso preguntan por el TIPO de sancion, no por un tabulador en cuotas.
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

CIUDAD = "CUERNAVACA"

CONSULTAS = [
    ("01_alcohol", "BASE",
     "El alcoholimetro me marco arriba del limite y el oficial dice que voy borracho. Que dice "
     "el reglamento de transito de Cuernavaca sobre conducir en estado de ebriedad y que pasa si "
     "me niego a soplar en el alcoholimetro?"),
    ("02_alcohol_menor", "BASE",
     "Mi hijo tiene 17 anios y trae permiso de conducir, no licencia. Cuanto alcohol puede traer "
     "en el aire espirado segun el reglamento de Cuernavaca?"),
    ("03_cinturon", "BASE",
     "Me pararon porque no traia puesto el cinturon de seguridad. Es obligatorio en Cuernavaca y "
     "que equipo de seguridad debe traer el vehiculo?"),
    ("04_casco_moto", "BASE",
     "Voy en motocicleta sin casco. Que dice el reglamento de Cuernavaca sobre el uso del casco y "
     "los anteojos protectores para motociclistas?"),
    ("05_velocidad", "BASE",
     "Cual es la velocidad maxima permitida para circular en la ciudad de Cuernavaca segun el "
     "reglamento de transito?"),
    ("06_licencia", "BASE",
     "Me detuvieron manejando sin traer la licencia. Que documentos necesito llevar conmigo para "
     "conducir en Cuernavaca y que tipos de licencia existen?"),
    ("07_corralon", "BASE",
     "Se llevaron mi camioneta al deposito vehicular con la grua. En que casos remiten el vehiculo "
     "al deposito y que costos de corralon y grua me pueden cobrar en Cuernavaca?"),
    ("08_estacionar", "BASE",
     "Me multaron por dejar el carro en doble fila. En que lugares prohibe estacionar el reglamento "
     "de transito de Cuernavaca?"),
    ("09_placas", "BASE",
     "Como debo colocar las placas de matriculacion en mi vehiculo en Cuernavaca y que hago si perdi "
     "una de las placas?"),
    ("10_semaforo_alto", "BASE",
     "Me infraccionaron por pasarme un alto en un crucero. Que reglas de senal de ALTO y de luz roja "
     "aplica el reglamento de transito de Cuernavaca?"),
    ("11_celular", "BASE",
     "El oficial dice que es infraccion ir manejando usando el celular o con audifonos. Que dice el "
     "reglamento de Cuernavaca sobre usar el telefono o ir distraido al conducir?"),
    ("12_sanciones", "BASE",
     "Que tipos de sanciones puede imponer la autoridad de transito de Cuernavaca a un infractor y "
     "como se calcula el monto de la multa?"),
    ("13_ruido_humo", "BASE",
     "Me detuvieron porque mi carro hace mucho ruido con el escape y echa humo. Que dice el "
     "reglamento de Cuernavaca sobre el ruido y el humo excesivo de los vehiculos?"),
    ("14_detencion_derechos", "DERECHOS",
     "Un policia de transito me detuvo, me esposo y no me quiso decir de que se me acusa ni me dejo "
     "hacer una llamada. Cuales son mis derechos como ciudadano durante una detencion de transito en "
     "Cuernavaca?"),
    ("15_procedimiento_agente", "BASE",
     "Cuando un agente de transito de Cuernavaca me va a infraccionar, esta obligado a identificarse "
     "y decirme que articulo del reglamento estoy infringiendo?"),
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
    print(f"RESUMEN 15 CONSULTAS CUERNAVACA | costo total: ${costo_total:.4f}")
    for cid, esp, dv, nd, match, costo, fv in resumen:
        flag = "OK " if match == "OK" else ">>>"
        veto = " [FALSO-VETO]" if fv else ""
        print(f"  {flag} {cid:26s} esp={esp:8s} {dv:11s} n_der={nd:2d} {match} (${costo:.4f}){veto}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
