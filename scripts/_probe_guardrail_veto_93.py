#!/usr/bin/env python3
"""_probe_guardrail_veto_93.py -- GASTA (Sonnet+Haiku de 3 queries).
Confirma la HIPOTESIS del HANDOFF #93: Q3/Q4/Q9 recuperan el doc correcto pero
validar_groundedness() las VETA por FORMATO de ID de articulo no contemplado
(RMF/RGCE/IMMEX/INSTRUCTIVOCOM dotted + FISCAL con punto/sufijo), NO por el fix
de retrieval #92. Monkeypatch: intercepta validar_groundedness para loggear
  - la RESPUESTA cruda de Sonnet (antes del veto)
  - arts_en_respuesta que el regex extrae vs arts_en_contexto (IDs de metadata)
  - el dict de veredicto (grounded / razon / metodo)
sin alterar la logica (llama a la original y devuelve su resultado).
"""
import os, sys, time, json, re
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
API = os.getenv("ANTHROPIC_API_KEY", "")
assert API, "sin ANTHROPIC_API_KEY"
import search as S

MODELO = "claude-sonnet-4-6"

QUERIES = [
    ("Q3-cartaporte-nodos", "COMEX",
     "Segun el Instructivo del Complemento Carta Porte para Autotransporte y las actualizaciones de las "
     "RGCE para 2026, cuales son los nodos o campos obligatorios que, de omitirse en un traslado de "
     "mercancia de importacion por carretera federal, generarian una infraccion aduanera y fiscal?"),
    ("Q4-IMMEX-IVA", "COMEX",
     "Analiza el Decreto IMMEX y la Ley del IVA. Explicame cuales son los requisitos actuales para que "
     "una empresa maquiladora con programa IMMEX pueda aplicar el credito fiscal del 100% del IVA en sus "
     "importaciones temporales."),
    ("Q9-LISR-residentes-ext", "FISCAL-SAT",
     "De acuerdo con la Ley del ISR y su Reglamento, cuales son los requisitos de deducibilidad para los "
     "pagos realizados a residentes en el extranjero por concepto de asistencia tecnica o regalias?"),
]

# --- Monkeypatch: capturar entrada/salida de validar_groundedness ---
_orig_validar = S.validar_groundedness
_CAPTURA = []

def _spy_validar(query, chunks, respuesta, api_key, arts_garantizados=None, ciudad=""):
    # Replicar la extraccion que hace el guardrail para diagnostico
    respuesta_n = S._normalizar_montos(S._normalizar_para_match(respuesta))
    arts_en_respuesta = set(re.findall(r"(?:art(?:iculo)?\.?\s*)(\d+)", respuesta_n, re.I))
    arts_en_contexto = sorted(
        str(item.get("chunk", {}).get("articulo", "")).strip()
        for item in chunks
        if item.get("chunk", {}).get("articulo", "")
    )
    res = _orig_validar(query, chunks, respuesta, api_key, arts_garantizados=arts_garantizados, ciudad=ciudad)
    _CAPTURA.append({
        "ciudad": ciudad,
        "respuesta_sonnet_cruda": respuesta,
        "arts_regex_en_respuesta": sorted(arts_en_respuesta),
        "arts_metadata_en_contexto": arts_en_contexto,
        "veredicto": res,
    })
    return res

S.validar_groundedness = _spy_validar

def main():
    salida = []
    for tag, rama, q in QUERIES:
        print("\n" + "#" * 90)
        print(f"# {tag} [{rama}]")
        print("#" * 90)
        _CAPTURA.clear()
        t0 = time.time()
        chunks, meta = S.buscar_con_evaluacion(query=q, filtro_ciudad=rama, verbose=False, api_key=API)
        if meta.get("respuesta_directa"):
            resp = meta["respuesta_directa"]; uso = {"costo_usd": 0.0}
        else:
            resp, uso = S.generar_respuesta(query=q, chunks=chunks, api_key=API, modelo_llm=MODELO, meta_loop=meta)
        dt = time.time() - t0
        print(f"[latencia {dt:.1f}s | costo reportado ~${uso.get('costo_usd',0.0):.4f} | "
              f"guardrail_interceptado={uso.get('guardrail_interceptado')} | metodo={uso.get('metodo','')}]")
        for i, cap in enumerate(_CAPTURA):
            v = cap["veredicto"]
            print(f"\n  --- llamada a validar_groundedness #{i+1} ---")
            print(f"  grounded={v.get('grounded')} metodo={v.get('metodo')} accion={v.get('accion')}")
            print(f"  RAZON: {v.get('razon','')[:300]}")
            print(f"  arts que el REGEX saco de la respuesta: {cap['arts_regex_en_respuesta']}")
            print(f"  arts (metadata) en el CONTEXTO:         {cap['arts_metadata_en_contexto']}")
            print(f"  --- respuesta CRUDA de Sonnet (antes del veto) ---")
            print("  " + cap["respuesta_sonnet_cruda"].replace("\n", "\n  ")[:1400])
        print(f"\n  === TEXTO FINAL DEVUELTO AL USUARIO ===")
        print("  " + resp.replace("\n", "\n  ")[:600])
        salida.append({
            "tag": tag, "rama": rama,
            "texto_final": resp,
            "capturas": _CAPTURA.copy(),
            "guardrail_interceptado": uso.get("guardrail_interceptado"),
        })
    out = "/home/leoncio13_/code/paso-cero/scripts/_probe_guardrail_veto_93_out.json"
    json.dump(salida, open(out, "w"), ensure_ascii=False, indent=2)
    print("\n" + "=" * 90)
    print(f"Guardado: {out}")

if __name__ == "__main__":
    main()
