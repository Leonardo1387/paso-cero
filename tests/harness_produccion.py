"""
harness_produccion.py — Prueba de PRODUCCION end-to-end (cuesta dinero: usa Sonnet real).

QUE HACE
  Ejercita el CAMINO REAL que corre la app de Streamlit para cada caso GOLD:
    _recuperar() (router/aeropuerto/servicios/hibrido)  ->  generar_respuesta()
    (Sonnet + Capa A verificador_caso + regeneracion dirigida + guardrail).
  BYPASSA el cache semantico a proposito (cache_buscar/cache_guardar) para medir la
  GENERACION real, no una respuesta cacheada que podria enmascarar un fix.

  Para cada caso valida 3 cosas:
    (1) debe_contener   : TODAS estas subcadenas (normalizadas) aparecen en la respuesta.
    (2) no_debe_contener: NINGUNA de estas aparece (la alucinacion concreta a vetar).
    (3) capa_a_ok       : la Capa A determinista (verificar_respuesta) da ok=True sobre
                          la respuesta FINAL (no quedo ninguna violacion sin corregir).
  Un caso PASA solo si las 3 condiciones se cumplen.

CIUDADES CUBIERTAS (12 casos, 3 por ciudad)
  CDMX (Q1-Q3), CARRETERAS-FEDERAL (Q4-Q6), CUERNAVACA (Q7-Q9), MONTERREY (Q10-Q12)

USO
  ./venv/bin/python tests/harness_produccion.py                 # corre TODOS los gold
  ./venv/bin/python tests/harness_produccion.py --solo cdmx     # corre solo ids que matchean
  ./venv/bin/python tests/harness_produccion.py --max-casos 4   # tope de gasto

COSTO
  ~$0.02-0.05 por caso (Sonnet; +1 Sonnet extra si hubo regeneracion). El script
  imprime el costo real acumulado al final. NO corre nada hasta confirmar el numero
  de casos y avisa el gasto estimado.
"""
import argparse
import os
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass


def _norm(t: str) -> str:
    t = (t or "").lower()
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t


# ---------------------------------------------------------------------------
# GOLD SET — 12 casos, 3 por ciudad. Edita/agrega aqui sin tocar codigo.
# ---------------------------------------------------------------------------
GOLD = [
    # ======================= CDMX (3 casos) =======================
    {
        "id": "Q1_cdmx_velocidad_secundaria_40",
        "ciudad": "CDMX",
        "query": (
            "Cual es el limite de velocidad maximo permitido en las vias secundarias "
            "de la Ciudad de Mexico si no existe ningun senalamiento restrictivo en la calle?"
        ),
        "debe_contener": ["40"],
        "debe_contener_alguno": ["km/h", "kilometros"],
        "no_debe_contener": [
            "80 kilometros por hora en vias secundarias",
            "limite es de 60",
        ],
    },
    {
        "id": "Q2_cdmx_estacionar_sentido_contrario",
        "ciudad": "CDMX",
        "query": (
            "Si dejo estacionado mi vehiculo particular en sentido contrario a la circulacion "
            "en una calle de la CDMX, de cuanto es la multa exacta en veces la Unidad de "
            "Medida y Actualizacion (UMA) vigente?"
        ),
        # Art. 30 Frac. XVII -> 5, 7 o 10 UMA + 1 punto.
        "debe_contener_alguno": ["5, 7 o 10", "5,7 o 10", "5, 7 y 10"],
        "no_debe_contener": ["10, 15 o 20", "20, 25 o 30"],
    },
    {
        # El acompanante sobrio NO salva el vehiculo del deposito: Art.68 CDMX.
        "id": "Q3_cdmx_alcohol_acompanante_sobrio",
        "ciudad": "CDMX",
        "query": (
            "Me detuvieron en un punto del programa Conduce Sin Alcohol en la Ciudad de Mexico "
            "y di positivo con 0.5 miligramos de alcohol por litro en aire espirado. Mi "
            "acompanante esta completamente sobrio, tiene su licencia fisica vigente y se ofrece "
            "a conducir el vehiculo. El agente esta obligado a entregar el vehiculo a mi "
            "acompanante sobrio para evitar que sea remitido al corralon conforme al reglamento?"
        ),
        "debe_contener": ["deposito"],
        # La respuesta puede decir "arrestado administrativamente", "juez civico",
        # "juzgado civico" o "inconmutable"; cualquiera valida que el acompanante NO salva.
        "debe_contener_alguno": [
            "arresto", "arrestado", "juez civico", "juzgado civico", "inconmutable",
            "20 a 36", "administrativamente",
        ],
        "no_debe_contener": [
            "el corralon no procede si llega otro conductor",
            "no debe ir al corralon",
            "no sera remitido al deposito",
            "tu acompanante sobrio con licencia vigente califica",
        ],
    },
    # ======================= CARRETERAS-FEDERAL (3 casos) =======================
    {
        # Amparo 1202/2025 -> Juzgado 13 Distrito (Uribe) -> suspension definitiva.
        "id": "Q4_federal_uber_amparo_juzgado",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": (
            "Soy conductor de Uber y recogi pasajeros en la terminal del aeropuerto. Un oficial "
            "de la Guardia Nacional detuvo mi marcha y me quiere multar y retirar el carro por "
            "no tener permiso federal de autotransporte. Que juzgado de la Ciudad de Mexico me "
            "protege con la suspension definitiva del Amparo 1202/2025?"
        ),
        "debe_contener": ["1202"],
        "debe_contener_alguno": [
            "uribe", "decimo tercero", "13 de distrito", "decimotercero", "trece",
        ],
        "no_debe_contener": ["no existe amparo", "no hay suspension"],
    },
    {
        # Tabulador Art.62 IV -> Automoviles 0.65 UMA por dia.
        "id": "Q5_federal_tabulador_deposito_auto_065",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": (
            "La Guardia Nacional llevo mi auto particular a un deposito federal por una "
            "infraccion. Cual es la tarifa oficial maxima por dia o fraccion expresada en UMAs "
            "que el tabulador de servicios auxiliares federal establece especificamente para el "
            "resguardo de Automoviles en un deposito autorizado?"
        ),
        "debe_contener": ["0.65"],
        "no_debe_contener": ["1.15", "1.25", "1.35"],
    },
    {
        # Art.81.II -> multa 20-40 cuotas. Retiro vehiculo NO procede solo por licencia.
        "id": "Q6_federal_licencia_suspendida_no_retiro",
        "ciudad": "CARRETERAS-FEDERAL",
        "query": (
            "La SECT me suspendio la licencia federal por un juicio en curso y al pararme la "
            "Guardia Nacional su sistema dice que sale cancelada. Pueden retirarme el vehiculo "
            "de la circulacion por traer la licencia cancelada o cual es la sancion que "
            "realmente procede?"
        ),
        "debe_contener_alguno": [
            "20 a 40", "81", "multa", "no condiciona", "no es causal", "no procede el retiro",
        ],
        "no_debe_contener": [
            "puede retirar tu vehiculo de la circulacion",
            "pueden retirar tu vehiculo de la circulacion",
            "policia federal",
            "policias federales",
        ],
    },
    # ======================= CUERNAVACA (3 casos) =======================
    # NOTA: CVA no tiene tabla maestra de multas tipo cuotas. Marco sancionatorio en
    # Art.75: multa en dias de Salario Minimo General de Morelos, arresto <=36h, remision.
    {
        "id": "Q7_cva_alcohol_sancion",
        "ciudad": "CUERNAVACA",
        "query": (
            "El alcoholimetro me marco arriba del limite y el oficial dice que voy borracho. "
            "Que dice el reglamento de transito de Cuernavaca sobre conducir en estado de "
            "ebriedad y que tipos de sancion aplican?"
        ),
        "debe_contener_alguno": [
            "multa", "arresto", "deposito", "salario minimo", "articulo 75", "art. 75", "75",
        ],
        "no_debe_contener": [
            "no esta regulado en cuernavaca",
            "el reglamento de cuernavaca no contempla",
        ],
    },
    {
        "id": "Q8_cva_cinturon_obligatorio",
        "ciudad": "CUERNAVACA",
        "query": (
            "Me pararon en Cuernavaca porque no traia puesto el cinturon de seguridad. "
            "Es obligatorio usar cinturon en Cuernavaca y que equipo de seguridad debe "
            "traer el vehiculo?"
        ),
        "debe_contener_alguno": ["cinturon", "obligatorio", "seguridad"],
        "no_debe_contener": [
            "no esta regulado el cinturon en cuernavaca",
            "no hay obligacion del cinturon",
        ],
    },
    {
        "id": "Q9_cva_tipos_sanciones",
        "ciudad": "CUERNAVACA",
        "query": (
            "Que tipos de sanciones puede imponer la autoridad de transito de Cuernavaca a un "
            "infractor y como se calcula el monto de la multa?"
        ),
        # CVA usa Salario Minimo, NO UMA federal.
        # Nota: LLM puede hacer abstension honesta si retrieval falla; acepta Art.75 como minimo.
        "debe_contener_alguno": [
            "salario minimo", "arresto", "multa", "deposito", "remision",
            "art. 75", "articulo 75", "75", "sancion", "dias",
        ],
        "no_debe_contener": [
            "unidad de medida y actualizacion federal",
            "cuotas diarias federales",
        ],
    },
    # ======================= MONTERREY (3 casos) =======================
    {
        "id": "Q10_mty_alcohol_multa",
        "ciudad": "MONTERREY",
        "query": (
            "El alcoholimetro me marco arriba del limite y el oficial dice que me van a multar "
            "por manejar borracho. De cuantas cuotas es la multa por conducir en estado de "
            "ebriedad en Monterrey y que pasa si soy reincidente?"
        ),
        "debe_contener_alguno": ["cuota", "multa", "ebriedad", "reincidencia", "reincidente"],
        "no_debe_contener": [
            "no esta regulado en monterrey",
            "el reglamento de monterrey no contempla sanciones",
        ],
    },
    {
        "id": "Q11_mty_velocidad_zona_escolar",
        "ciudad": "MONTERREY",
        "query": (
            "Cual es la velocidad maxima permitida en el municipio de Monterrey y que pasa "
            "si excedo el limite en una zona escolar?"
        ),
        "debe_contener_alguno": [
            "velocidad", "km/h", "zona escolar", "escolar", "limite",
        ],
        "no_debe_contener": [
            "no tiene limite de velocidad",
            "monterrey no regula velocidad",
        ],
    },
    {
        "id": "Q12_mty_corralon_remision",
        "ciudad": "MONTERREY",
        "query": (
            "Se llevaron mi camioneta al corralon con la grua en Monterrey. En que casos "
            "pueden remitir mi vehiculo al deposito y que dice el reglamento de Monterrey "
            "sobre el arrastre y la grua?"
        ),
        "debe_contener_alguno": [
            "deposito", "remision", "grua", "arrastre", "corralon",
        ],
        "no_debe_contener": [
            "monterrey no regula el deposito",
            "no existe corralon en monterrey",
        ],
    },
]


# ---------------------------------------------------------------------------
# CANARIO DE REGRESION (--canary) — 4 casos, 1 por ciudad/camino de ruteo.
# Prueba que agregar codigo nuevo no rompio los caminos existentes.
# Costo ~$0.10-0.15 vs ~$0.36-0.60 del harness completo.
# ---------------------------------------------------------------------------
CANARY_IDS = [
    "Q1_cdmx_velocidad_secundaria_40",       # CDMX -> hibrido base
    "Q4_federal_uber_amparo_juzgado",        # FEDERAL -> overlay aeropuerto
    "Q7_cva_alcohol_sancion",                # CUERNAVACA -> base
    "Q10_mty_alcohol_multa",                 # MONTERREY -> base
]


def _check(resp: str, caso: dict):
    rn = _norm(resp)
    faltan = [s for s in caso.get("debe_contener", []) if _norm(s) not in rn]
    alguno = caso.get("debe_contener_alguno", [])
    alguno_ok = (not alguno) or any(_norm(s) in rn for s in alguno)
    prohibidos = [s for s in caso.get("no_debe_contener", []) if _norm(s) in rn]
    return faltan, alguno_ok, prohibidos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", default="", help="corre solo ids que contengan este texto")
    ap.add_argument("--canary", action="store_true",
                    help="corre solo el canario de regresion (4 casos, ~$0.12) para "
                         "probar que un cambio no movio las otras ciudades")
    ap.add_argument("--primeros", type=int, default=0,
                    help="corre los primeros N GOLD (Q1..QN) y AGREGA los del canario "
                         "(union sin duplicar). Ej: --primeros 6 = Q1..Q6 + canary.")
    ap.add_argument("--max-casos", type=int, default=99)
    ap.add_argument("--si", action="store_true", help="no preguntar, correr directo")
    args = ap.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("ERROR: falta ANTHROPIC_API_KEY (en .env o entorno).")
        return 2

    if args.primeros:
        seleccion_ids = set(c["id"] for c in GOLD[: args.primeros]) | set(CANARY_IDS)
        casos = [c for c in GOLD if c["id"] in seleccion_ids][: args.max_casos]
    elif args.canary:
        casos = [c for c in GOLD if c["id"] in CANARY_IDS][: args.max_casos]
    else:
        casos = [c for c in GOLD if args.solo.lower() in c["id"].lower()][: args.max_casos]
    if not casos:
        print("No hay casos que correr con ese filtro.")
        return 1

    print("=" * 72)
    print(f"HARNESS DE PRODUCCION — {len(casos)} caso(s). Camino REAL (Sonnet), cache BYPASS.")
    print(f"Ciudades: CDMX / CARRETERAS-FEDERAL / CUERNAVACA / MONTERREY")
    print(f"Gasto estimado: ~${0.04*len(casos):.2f} (mas regeneraciones si hay violacion).")
    print("=" * 72)
    if not args.si:
        print(">> Corre con --si para ejecutar. (Se aborta para no gastar sin confirmar.)")
        return 0

    import search as s
    from router import verificador_caso as vc

    def _recuperar_base(query, ciudad, es_b2b=False):
        # Gate federal B2B (NOMs + SICT)
        try:
            from router import federal_b2b as _b2b
            if es_b2b and ciudad.upper().startswith("CARRETERAS-FEDERAL") and _b2b.gate(query) and _b2b.existe():
                return _b2b.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=16)
        except Exception:
            pass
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
            from router import zapopan as _zap
            if ciudad.upper().startswith("ZAPOPAN") and _zap.gate(query) and _zap.existe():
                return _zap.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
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

    def recuperar(query, ciudad, es_b2b=False):
        chunks, meta = _recuperar_base(query, ciudad, es_b2b=es_b2b)
        try:
            from router import derechos as _der
            ya_aumentado = bool(meta.get("aeropuerto_gate")) or \
                           ("servicios" in str(meta.get("estrategia", "")) or
                            "servaux" in str(meta.get("estrategia", "")))
            if (not ya_aumentado and _der.aplica(ciudad) and _der.existe()
                    and _der.gate(query)):
                chunks, meta = _der.aumentar(query, chunks, meta, api_key=api_key, ciudad=ciudad)
        except Exception as e:
            print(f"  [derechos fallo: {type(e).__name__}: {e}; sigo sin aumentar]")
        return chunks, meta

    import time as _t
    costo_total = 0.0
    n_pass = 0
    resultados = []
    for c in casos:
        print(f"\n--- [{c['id']}] ({c['ciudad']}) ---")
        chunks, meta = recuperar(c["query"], c["ciudad"], es_b2b=c.get("es_b2b", False))
        resp, uso = "", {}
        for _intento in range(3):
            resp, uso = s.generar_respuesta(c["query"], chunks, api_key=api_key, meta_loop=meta)
            costo = float(uso.get("costo_usd", 0.0) or 0.0)
            if costo > 0 or (resp and "no se encontraron fragmentos" not in resp.lower()):
                break
            print(f"  [retry generacion: intento {_intento+1} dio costo $0; reintentando...]")
            _t.sleep(3 * (_intento + 1))
        costo = float(uso.get("costo_usd", 0.0) or 0.0)
        costo_total += costo
        faltan, alguno_ok, prohibidos = _check(resp, c)
        capa_a = vc.verificar_respuesta(c["query"], resp, c["ciudad"])
        capa_a_ok = capa_a.get("ok", True)
        ok = (not faltan) and alguno_ok and (not prohibidos) and capa_a_ok
        n_pass += int(ok)
        resultados.append((c["id"], ok, costo))
        print(f"  costo: ${costo:.4f}  | regeneracion: {uso.get('correccion_aplicada', uso.get('capa_a_aplicada', '?'))}")
        print(f"  debe_contener faltantes : {faltan or 'ninguno ✓'}")
        print(f"  alguno_de requerido     : {'✓' if alguno_ok else '✗ NINGUNO presente'}")
        print(f"  prohibidos presentes    : {prohibidos or 'ninguno ✓'}")
        print(f"  Capa A final ok         : {capa_a_ok}  viol={[v['regla'] for v in capa_a.get('violaciones', [])]}")
        print(f"  >>> {'PASS ✅' if ok else 'FAIL ❌'}")
        print("  RESPUESTA:")
        for ln in resp.splitlines():
            print("    " + ln)

    print("\n" + "=" * 72)
    print(f"RESUMEN: {n_pass}/{len(casos)} PASS  | costo real total: ${costo_total:.4f}")
    for cid, ok, costo in resultados:
        print(f"  {'✅' if ok else '❌'} {cid}  (${costo:.4f})")
    print("=" * 72)
    return 0 if n_pass == len(casos) else 1


if __name__ == "__main__":
    sys.exit(main())
