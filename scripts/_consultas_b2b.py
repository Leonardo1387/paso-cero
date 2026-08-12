"""
_consultas_b2b.py — Termometro B2B: 10 consultas reales del asesor transportista. GASTA.
=========================================================================================
Clon de scripts/_consultas_zapopan.py, adaptado al overlay federal-B2B:
  - ciudad="CARRETERAS-FEDERAL", es_b2b=True (entitlement, NO vocabulario).
  - El candado B2B es el ACCESO (es_b2b AND ciudad federal); el gate NO evalua la query.
  - Coleccion unica CARRETERAS-FEDERAL-B2B (5 NOMs + SICT recortado), sin routing por-NOM.

Cada consulta trae `debe_contener`: substrings ANCLA (escudo/valor del corpus curado,
docs/b2b/indice_blindaje_noms_asesor.md + consultas_validacion_asesor.md). Verificados
$0 contra metadata.json (los 14 escudos existen como chunks findables). El match NO es
solo "respuesta no-vacia": se LEE el cuerpo y se exige >=1 ancla presente (pitfall del
skill: el termometro puede reportar PASS con la respuesta invertida). NO gastar sin OK.

NOTA acceso: si router/federal_b2b.py aun no existe / entitlement no cableado, este
script cae al flujo federal normal (aeropuerto/servicios_auxiliares/router). En ese caso
las anclas NOM/SICT probablemente NO aparezcan -> REVISAR es esperado hasta cablear PASO 2-4.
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

CIUDAD = "CARRETERAS-FEDERAL"
ES_B2B = True

# (id, escudo, debe_contener[list de anclas, basta 1], query)
CONSULTAS = [
    ("Q1_bitacora_digital", "NOM-087 8.5",
     ["electr", "impresa", "papel", "2 a"],
     "Oye, me acaba de parar la Guardia Nacional en la autopista y me estan exigiendo que les "
     "enseñe a fuerza la bitacora de viaje en una libreta de papel. Yo la traigo bien llena en la "
     "aplicacion del celular, pero el oficial me dice que digital no vale y que me va a meter una "
     "multota si no le saco el libro impreso. ¿De verdad me pueden multar por traer mi bitacora en "
     "el telefono?"),
    ("Q2_caja_sellada", "NOM-015 7.6",
     ["caja cerrada", "no se verific", "abultamiento", "daño visible", "sello"],
     "Vengo manejando un torton con caja seca cerrada y sellada, traigo candados y todo. Un federal "
     "me paro y a fuerza quiere que rompa los sellos de seguridad para abrir la caja y revisar segun "
     "el si la carga viene bien amarrada. Yo no puedo romper esos sellos... ¿El oficial tiene derecho "
     "a obligarme a abrir la caja si por fuera se ve perfectamente bien?"),
    ("Q3_bascula_pasaje", "NOM-012 10.4 / NOM-068 7.2.1",
     ["terminal", "instalacion", "5 dias", "5 días", "no en transito", "no en tránsito"],
     "Vengo manejando un autobus de pasajeros en la autopista y una patrulla de la Guardia Nacional "
     "me obligo a pararme para meterme a una bascula a pesar de que traigo el camion lleno de gente. "
     "¿Si se vale que nos anden pesando a mitad de la carretera con todo el pasaje arriba?"),
    ("Q4_freno_corralon", "NOM-068 Apendice A (20%)",
     ["20%", "20 %", "20 por ciento", "un solo freno", "limite de ajuste", "límite de ajuste"],
     "Me tienen parado en un punto de revision de la SICT... El inspector me midio las varillas de "
     "los frenos y dice que una sola camara anda un poquito floja del ajuste. Por ese puro detalle me "
     "quiere mandar el camion completo al corralon con grua... ¿Me pueden quitar el camion y meterlo "
     "al deposito por un solo freno desajustado?"),
    ("Q5_defensa_transito", "NOM-014 7.5",
     ["no se verific", "transito", "tránsito"],
     "Un oficial de la Guardia Nacional me detuvo en la autopista y se bajo con una cinta de medir a "
     "checarme la altura de la defensa trasera... me va a infraccionar por no cumplir con la norma de "
     "las defensas. ¿Tienen permitido andar revisando o midiendo la defensa trasera cuando andas en "
     "transito ordinario por la carretera?"),
    ("Q6_deflector_largo", "NOM-012 10.3.21 (escudo contrario)",
     ["10.3.21", "deflector", "estructura solida", "estructura sólida", "si se incluye", "sí se incluye"],
     "Me pararon en la autopista y el federal me midio el largo del semirremolque con un flexometro. "
     "El chiste es que incluyo en la medida el copete de viento aerodinamico... dice que por esos "
     "centimetros ya me pase del largo permitido... ¿El deflector de viento cuenta para el largo total "
     "del camion o el policia me esta queriendo tranzar?"),
    ("Q7_alcohol_cero", "SICT Art. 24 + cero alcohol federal",
     ["cero alcohol", "0.0", "transporte federal", "limite", "límite", "estricto"],
     "Soy conductor de carga federal y me pararon para hacerme la prueba de alcoholimetro... me marco "
     "0.05 de alcohol porque me tome un jarabe para la tos... El oficial dice que para nosotros los "
     "federales la regla es cero alcohol en aire... ¿De verdad es tan estricto el limite para transporte "
     "de carga aunque no venga tomado?"),
    ("Q8_bandas_reapretar", "NOM-015 7.7 / 7.7.1",
     ["reapret", "apretar", "en sitio", "sin sancion", "sin sanción", "7.7"],
     "Vengo en una plataforma cargado con varilla y me pararon en un reten. El oficial vio que una de "
     "las bandas de sujecion venia un poco floja... y de volada me empezo a hacer la boleta... Yo le "
     "dije que me dejara apretarla ahi mismo con el rachet... ¿Si me pueden multar directo o por ley me "
     "tienen que dar chance de apretar las bandas antes de sancionarme?"),
    ("Q9_desenganche", "NOM-068 4.4.2 / 4.4.3",
     ["desenganch", "solo el remolque", "sólo el remolque", "no toda la combinacion", "no toda la combinación", "4.4"],
     "Me detuvieron el camion porque el remolque... no tiene el holograma de la verificacion "
     "fisico-mecanica de este año. Yo traigo el tractocamion perfectamente verificado y en regla... "
     "¿Puedo desenganchar mi tractor para retirarme y dejar que solo se quede el remolque atorado, o a "
     "fuerza me tienen que quitar todo?"),
    ("Q10_excepcion_14h", "NOM-087 3.4 + 4.7",
     ["excepcion", "excepción", "documentable", "percance", "no imputable", "3.4"],
     "Vengo cansadisimo porque me quede atorado casi siete horas en la autopista por un choque "
     "tremendo que bloqueo toda la circulacion... me dicen que ya me pase de las 14 horas de manejo "
     "diario y me quieren multar... Yo tengo fotos del choque y capturas del Maps... ¿Me pueden multar "
     "de todos modos o hay alguna excepcion por este tipo de retrasos viales que no son mi culpa?"),
]


def main():
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("ERROR: falta ANTHROPIC_API_KEY")
        return 2

    import search as s

    def _recuperar_base(query, ciudad):
        # 1. Overlay B2B (entitlement, sin gate de vocabulario) — prioridad en jurisdiccion federal.
        try:
            from router import federal_b2b as _b2b
            if ES_B2B and ciudad.upper().startswith("CARRETERAS-FEDERAL") and _b2b.existe():
                return _b2b.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=16)
        except Exception as e:
            print(f"  [federal_b2b no disponible: {type(e).__name__}: {e}; sigo flujo federal normal]")
        # 2. Flujo federal normal (aeropuerto / servicios_auxiliares / router / hibrido).
        try:
            from router import aeropuerto as _aero
            if ciudad.upper().startswith("CARRETERAS-FEDERAL") and _aero.gate(query) and _aero.existe():
                return _aero.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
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
            ya_aumentado = bool(meta.get("aeropuerto_gate")) or bool(meta.get("b2b_gate")) or \
                           ("servicios" in str(meta.get("estrategia", "")) or
                            "servaux" in str(meta.get("estrategia", "")))
            if (not ya_aumentado and _der.aplica(ciudad) and _der.existe() and _der.gate(query)):
                chunks, meta = _der.aumentar(query, chunks, meta, api_key=api_key, ciudad=ciudad)
        except Exception as e:
            print(f"  [derechos fallo: {type(e).__name__}: {e}]")
        return chunks, meta

    costo_total = 0.0
    resumen = []
    for cid, escudo, anclas, query in CONSULTAS:
        print("\n" + "=" * 72)
        print(f"--- [{cid}]  escudo={escudo} ---")
        chunks, meta = recuperar(query, CIUDAD)
        b2b_on = bool(meta.get("b2b_gate"))
        n_b2b = int(meta.get("n_b2b", 0) or 0)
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

        # --- verificacion de CUERPO: >=1 ancla presente (case-insensitive) ---
        resp_low = (resp or "").lower()
        hits = [a for a in anclas if a.lower() in resp_low]
        grounded = "OK" if hits else "REVISAR"
        overlay_txt = "B2B-ON" if b2b_on else "base-fed"
        resumen.append((cid, escudo, overlay_txt, n_b2b, grounded, hits, costo))
        print(f"  overlay: {overlay_txt} (n_b2b={n_b2b}) | anclas_encontradas={hits or 'NINGUNA'} -> {grounded}")
        print(f"  costo: ${costo:.4f} | estrategia={meta.get('estrategia','')}")
        print("  RESPUESTA:")
        for ln in resp.splitlines():
            print("    " + ln)

    print("\n" + "=" * 72)
    print(f"RESUMEN 10 CONSULTAS B2B | costo total: ${costo_total:.4f}")
    n_ok = sum(1 for r in resumen if r[4] == "OK")
    for cid, esc, ov, nb, grounded, hits, costo in resumen:
        flag = "OK " if grounded == "OK" else ">>>"
        print(f"  {flag} {cid:22s} {ov:9s} n_b2b={nb:2d} {grounded:8s} anclas={hits} (${costo:.4f})")
    print(f"GROUNDED: {n_ok}/{len(resumen)} consultas citan su escudo.")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
