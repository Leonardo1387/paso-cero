#!/usr/bin/env python3
"""_paso1_hipotesis_claveaware.py  — PASO 1 del HANDOFF_EVAL_2026-08-06_15.

GASTA (Haiku QE/reranker/evaluador + Sonnet), ~= costo de la bateria (~$0.05-0.10).
Motivo por el que gasta (y no es el "$0 puro" del handoff): el texto CRUDO de Sonnet
NO se persistio en _diag_tesis_10_out.json (el JSON guarda el mensaje canned del
guardrail, no la respuesta real). Para probar la hipotesis clave-aware necesitamos
saber que CLAVES/ARTICULOS cito Sonnet realmente -> hay que regenerar. El usuario
autorizo gasto explicitamente.

QUE PRUEBA:
  Hipotesis (handoff §4/§6): las 7 declinaciones falsas son del guardrail
  `validar_groundedness`, que es 100% numerico-centrico. Si (A) expandimos
  arts_en_contexto con los `preceptos_interpretados` parseados del TEXTO de cada
  tesis del pool, y (B) hacemos el guardrail CLAVE-AWARE (citar una clave de tesis
  que esta en el pool cuenta como grounded-por-criterio), ENTONCES las 7 pasan a
  grounded=True SIN habilitar ninguna alucinacion (permit-only).

COMO:
  1. Monkeypatch validar_groundedness -> captura (query, chunks_vistos, resp_cruda)
     y fuerza grounded=True, para que generar_respuesta devuelva el TEXTO CRUDO de
     Sonnet (no el canned). Guarda tambien ref a la funcion ORIGINAL.
  2. Corre las 10 queries -> obtiene pool real + texto crudo real de Sonnet.
  3. Por query calcula:
       - decision ORIGINAL (llamando a la funcion real capturada) -> reproduce
         los 7 bloqueos.
       - decision VARIANTE (clave-aware + preceptos) -> mide cuantos pasan.
       - CHECK ANTI-ALUCINACION: claves citadas en la respuesta que NO estan en el
         pool = alucinacion (reportar; la variante NO debe habilitarlas).
  Salida JSON: scripts/_paso1_hipotesis_out.json  (+ resumen a stdout).
"""
import os, re, sys, json, time
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
API = os.getenv("ANTHROPIC_API_KEY", "")
assert API, "sin ANTHROPIC_API_KEY"
import search as S
from router.legal_ids import expandir_conjunto as _expandir_ids

MODELO = "claude-sonnet-4-6"

# Reusar exactamente las 10 queries del spotcheck.
from importlib import util as _util
_spec = _util.spec_from_file_location("_spot", "/home/leoncio13_/code/paso-cero/scripts/_spotcheck_tesis_10.py")
# No ejecutamos main(); solo tomamos QUERIES.
_src = open("/home/leoncio13_/code/paso-cero/scripts/_spotcheck_tesis_10.py", encoding="utf-8").read()
_ns = {}
exec(compile(_src.split("def _es_tesis")[0], "_spot_queries", "exec"), _ns)
QUERIES = _ns["QUERIES"]

# ----- parser de preceptos_interpretados desde el texto de una tesis -----
# handoff §5: 272/587 COMEX y 2324/3071 FISCAL mencionan "articulo N" extraible.
_PAT_PRECEPTO = re.compile(r"art[íi]culos?\s+((?:\d+[-\s]?[A-Za-z]?\.?\s*(?:,?\s*(?:y\s+)?)?)+)", re.I)
_PAT_NUM = re.compile(r"\d+[-\s]?[A-Za-z]?")

def preceptos_de_texto(texto: str) -> set:
    out = set()
    for m in _PAT_PRECEPTO.finditer(texto or ""):
        for n in _PAT_NUM.findall(m.group(1)):
            n = n.strip().rstrip(".").replace(" ", "")
            if n and n[0].isdigit():
                out.add(n)
    return out

def norm_clave(s: str) -> str:
    return re.sub(r"\s+", "", str(s or "")).lower()

# candidatos de clave en un texto libre (para el check anti-alucinacion).
# patrones tipicos: '1a./J. 174/2025 (11a.)', 'I.11o.A.24 A (11a.)', 'P./J. 3/2026 (12a.)',
# '2a./J. 40/2022 (11a.)', 'PC.XXVII. J/4 A (11a.)'
_PAT_CLAVE_CAND = re.compile(
    r"\b(?:[IVXLC]+\.[0-9A-Za-z.\sº°/]+|[12]a\.?/?J?\.?\s*\d+/\d{4}|P\.?/?J\.?\s*\d+/\d{4}|PC\.[0-9A-Za-z.\s/]+|PR\.[0-9A-Za-z.\s/]+)\s*\(\d+a?\.?\)",
    re.I,
)

def claves_candidatas(texto: str) -> set:
    return {m.group(0).strip() for m in _PAT_CLAVE_CAND.finditer(texto or "")}


# ----- captura de texto crudo de Sonnet -----
_ORIG_VG = S.validar_groundedness
_CAPTURA = {}

def _vg_captura(query, chunks, respuesta, api_key, arts_garantizados=None, ciudad=""):
    _CAPTURA["query"] = query
    _CAPTURA["chunks"] = chunks
    _CAPTURA["respuesta"] = respuesta
    _CAPTURA["arts_garantizados"] = set(arts_garantizados or set())
    _CAPTURA["ciudad"] = ciudad
    # forzar pase para que generar_respuesta devuelva el texto crudo de Sonnet
    return {"grounded": True, "razon": "captura", "metodo": "captura"}


def _es_tesis_chunk(item: dict) -> bool:
    reg = item.get("chunk", item) if isinstance(item, dict) else {}
    return str(reg.get("tipo", "")).strip().lower() == "tesis"


def decision_variante(chunks, respuesta_cruda, ciudad, arts_garantizados):
    """Replica la parte NUMERICA de validar_groundedness + expansiones permit-only.
    Devuelve dict con el veredicto de la variante y el detalle para auditoria.
    NO re-implementa los guards anti-alucinacion de arriba (no aplican a estas
    queries fiscal/comex de tesis); la variante es SOLO permit-only sobre el
    nucleo de grounding numerico. Es exactamente lo que el fix propuesto haria.
    """
    respuesta_n = S._normalizar_montos(S._normalizar_para_match(respuesta_cruda))

    arts_en_respuesta = set(re.findall(r"(?:art(?:iculo)?\.?\s*)(\d+)", respuesta_n, re.I))
    arts_en_contexto = set(
        str(item.get("chunk", {}).get("articulo", "")).strip()
        for item in chunks
        if item.get("chunk", {}).get("articulo", "")
    )
    # cosecha [Art. N ...] del texto (R1b)
    _PAT_ART_TEXTO = re.compile(r"\[\s*art\.?\s*(\d+)", re.I)
    for item in chunks:
        for _m in _PAT_ART_TEXTO.finditer(item.get("chunk", {}).get("texto", "") or ""):
            if _m.group(1):
                arts_en_contexto.add(_m.group(1))
    arts_en_contexto |= set(str(a).strip() for a in arts_garantizados)

    # ---- EXPANSION (A): preceptos_interpretados desde el texto de las tesis del pool ----
    preceptos = set()
    claves_pool = set()
    for item in chunks:
        reg = item.get("chunk", {})
        if str(reg.get("tipo", "")).strip().lower() == "tesis":
            preceptos |= preceptos_de_texto(reg.get("texto", ""))
            cv = reg.get("clave", "") or reg.get("articulo", "")
            if cv:
                claves_pool.add(cv)
    arts_en_contexto |= preceptos

    # normalizacion de familia de ID (R1d/e/f) para COMEX/FISCAL
    if str(ciudad).strip().upper() in ("COMEX", "FISCAL-SAT"):
        arts_en_contexto = _expandir_ids(arts_en_contexto)
        arts_en_respuesta = _expandir_ids(arts_en_respuesta)

    grounded_num = bool(arts_en_respuesta and (arts_en_respuesta & arts_en_contexto))

    # ---- EXPANSION (B): clave-aware ----
    resp_norm = norm_clave(respuesta_cruda)
    claves_citadas_en_pool = {c for c in claves_pool if norm_clave(c) and norm_clave(c) in resp_norm}
    grounded_por_criterio = bool(claves_citadas_en_pool)

    # sin citas de articulo -> overlap terminos (igual que original)
    if not arts_en_respuesta:
        terminos_resp = set(re.findall(r"\b[a-z0-9]{5,}\b", respuesta_n))
        contexto = "\n".join(c.get("chunk", {}).get("texto", "") for c in chunks)[:5000]
        contexto_n = S._normalizar_montos(S._normalizar_para_match(contexto))
        terminos_ctx = set(re.findall(r"\b[a-z0-9]{5,}\b", contexto_n))
        overlap = len(terminos_resp & terminos_ctx) / max(len(terminos_resp), 1)
        grounded_num = overlap >= 0.15

    grounded = grounded_num or grounded_por_criterio

    # ---- CHECK ANTI-ALUCINACION de claves ----
    cand = claves_candidatas(respuesta_cruda)
    pool_norm = {norm_clave(c) for c in claves_pool}
    claves_fuera_de_pool = sorted(
        c for c in cand if norm_clave(c) not in pool_norm
    )

    return {
        "grounded_variante": grounded,
        "grounded_num": grounded_num,
        "grounded_por_criterio": grounded_por_criterio,
        "arts_en_respuesta": sorted(arts_en_respuesta),
        "arts_en_contexto": sorted(arts_en_contexto),
        "preceptos_parseados": sorted(preceptos),
        "claves_pool": sorted(claves_pool),
        "claves_citadas_en_pool": sorted(claves_citadas_en_pool),
        "claves_candidatas_en_respuesta": sorted(cand),
        "claves_fuera_de_pool_POSIBLE_ALUCINACION": claves_fuera_de_pool,
    }


def main():
    S.validar_groundedness = _vg_captura  # monkeypatch para capturar texto crudo
    out = []
    total_cost = 0.0
    for tag, rama, q in QUERIES:
        _CAPTURA.clear()
        print("\n" + "#" * 90)
        print(f"# {tag} [{rama}]")
        t0 = time.time()
        chunks, meta = S.buscar_con_evaluacion(query=q, filtro_ciudad=rama, verbose=False, api_key=API)
        resp_cruda, uso = S.generar_respuesta(query=q, chunks=chunks, api_key=API, modelo_llm=MODELO, meta_loop=meta)
        dt = time.time() - t0
        total_cost += uso.get("costo_usd", 0.0)

        chunks_vistos = _CAPTURA.get("chunks", chunks)
        ciudad = _CAPTURA.get("ciudad", rama)
        arts_gar = _CAPTURA.get("arts_garantizados", set())

        # decision ORIGINAL (funcion real) sobre el mismo texto crudo + chunks
        dec_orig = _ORIG_VG(q, chunks_vistos, resp_cruda, "", arts_garantizados=arts_gar, ciudad=ciudad)
        # decision VARIANTE
        dec_var = decision_variante(chunks_vistos, resp_cruda, ciudad, arts_gar)

        flip = (not dec_orig.get("grounded", False)) and dec_var["grounded_variante"]
        print(f"[latencia {dt:.1f}s | costo ${uso.get('costo_usd',0.0):.4f}]")
        print(f"  ORIGINAL grounded={dec_orig.get('grounded')} metodo={dec_orig.get('metodo')}")
        print(f"  VARIANTE grounded={dec_var['grounded_variante']} (num={dec_var['grounded_num']} criterio={dec_var['grounded_por_criterio']})")
        print(f"  FLIP bloqueo->permitir: {flip}")
        if dec_var["claves_fuera_de_pool_POSIBLE_ALUCINACION"]:
            print(f"  !! CLAVES FUERA DE POOL (revisar): {dec_var['claves_fuera_de_pool_POSIBLE_ALUCINACION']}")
        out.append({
            "tag": tag, "rama": rama, "query": q,
            "respuesta_cruda": resp_cruda,
            "original_grounded": dec_orig.get("grounded"),
            "original_metodo": dec_orig.get("metodo"),
            "original_razon": dec_orig.get("razon", ""),
            "flip_bloqueo_a_permitir": flip,
            **dec_var,
            "costo_usd": uso.get("costo_usd", 0.0),
        })

    S.validar_groundedness = _ORIG_VG  # restaurar
    outp = "/home/leoncio13_/code/paso-cero/scripts/_paso1_hipotesis_out.json"
    json.dump({"resultados": out, "costo_total": round(total_cost, 4)}, open(outp, "w"),
              ensure_ascii=False, indent=2)

    print("\n" + "=" * 90)
    n_orig_block = sum(1 for r in out if not r["original_grounded"])
    n_flip = sum(1 for r in out if r["flip_bloqueo_a_permitir"])
    n_var_ground = sum(1 for r in out if r["grounded_variante"])
    n_haluc = sum(1 for r in out if r["claves_fuera_de_pool_POSIBLE_ALUCINACION"])
    print(f"ORIGINAL: {n_orig_block}/10 bloqueadas")
    print(f"VARIANTE: {n_var_ground}/10 grounded | FLIPS bloqueo->permitir: {n_flip}")
    print(f"Queries con claves candidatas fuera del pool (revisar manual): {n_haluc}")
    print(f"COSTO TOTAL ~${total_cost:.4f}")
    print(f"Guardado: {outp}")


if __name__ == "__main__":
    main()
