#!/usr/bin/env python3
"""
probe_p1_fix_poda_fuente.py  ($0, sin API — api_key="")

VALIDA el FIX P1 (HANDOFF FISCAL _10 §4.A, opción B): poda de 'FUENTE: Art. N ...'
huérfana cuando el grounding se logró SÓLO por clave-aware.

Replay REAL de la consulta 5 del log (deducción marketing → estampó
"FUENTE: Art. 80 ... Ley ISR", con el '80' inexistente como label; grounded solo
por la tesis 1a./J. 75/2025 del pool).

Reconstruye el pool exacto (chunks_ids) desde 07-index/FISCAL-SAT/metadata.json +
07-index/FISCAL-SAT-JURISPRUDENCIA/metadata.json, lo pasa por la FUNCIÓN REAL
search.validar_groundedness (Capa 1 local, sin Haiku), y comprueba:
  A) grounded=True  (no re-bloquea la respuesta fundada por la tesis)
  B) fuente_podada=True  y  respuesta_saneada != None
  C) el '80' YA NO aparece en la línea FUENTE de la respuesta saneada
  D) la clave de tesis 1a./J. 75/2025 SOBREVIVE en la respuesta saneada

Además, dos guardas de NO-REGRESIÓN sobre la helper pura _podar_fuente_huerfana:
  E) FUENTE con art SÍ presente en contexto  -> NO se poda
  F) respuesta SIN línea FUENTE               -> intacta
"""
import json, re, sys
REPO = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, REPO)
import search as S
from router.legal_ids import expandir_conjunto

FISCAL   = f"{REPO}/07-index/FISCAL-SAT/metadata.json"
JURIS    = f"{REPO}/07-index/FISCAL-SAT-JURISPRUDENCIA/metadata.json"
LOG      = f"{REPO}/logs/consultas_legal.jsonl"

def _items(data):
    if isinstance(data, dict) and "chunks" in data:
        return data["chunks"]
    if isinstance(data, dict):
        vals = list(data.values())
        return vals if all(isinstance(v, dict) for v in vals) else data
    return data

def cargar_idx():
    idx = {}
    for path in (FISCAL, JURIS):
        try:
            with open(path) as fh:
                data = json.load(fh)
        except FileNotFoundError:
            continue
        for c in _items(data):
            if isinstance(c, dict):
                cid = c.get("id") or c.get("chunk_id") or c.get("uuid")
                if cid:
                    idx[str(cid)] = c
    return idx

def cargar_consulta5():
    rows = [json.loads(l) for l in open(LOG) if l.strip()]
    return rows[-13:][4]

def main():
    r   = cargar_consulta5()
    resp = r.get("respuesta", "")
    cids = r.get("chunks_ids", [])
    idx  = cargar_idx()

    # Construir el pool en el SHAPE que consume validar_groundedness: [{"chunk": {...}}]
    chunks = []
    for cid in cids:
        c = idx.get(str(cid))
        if c:
            chunks.append({"chunk": c, "score": 1.0})

    print("="*78)
    print("PROBE P1-FIX — poda de FUENTE huérfana vía validar_groundedness REAL ($0)")
    print("="*78)
    print(f"chunks reconstruidos: {len(chunks)}/{len(cids)}")
    tesis = [c["chunk"] for c in chunks if str(c["chunk"].get("tipo","")).lower()=="tesis"]
    claves_pool = sorted({str(t.get("clave","")).strip() for t in tesis if t.get("clave")})
    print(f"tesis en pool: {len(tesis)} | claves: {claves_pool}")
    print()

    g = S.validar_groundedness(r.get("query",""), chunks, resp, api_key="", ciudad="FISCAL-SAT")
    print(f"grounded          : {g.get('grounded')}")
    print(f"metodo            : {g.get('metodo')}")
    print(f"fuente_podada     : {g.get('fuente_podada')}")
    print(f"razon             : {g.get('razon')}")
    saneada = g.get("respuesta_saneada")

    okA = g.get("grounded") is True
    okB = bool(g.get("fuente_podada")) and saneada is not None
    okC = okD = None
    if saneada is not None:
        # inspeccionar SOLO las líneas FUENTE
        fuente_lines = [ln for ln in saneada.split("\n") if re.search(r"\bFUENTE\b", ln, re.I)]
        art80_en_fuente = any(re.search(r"art(?:[ií]culo)?\.?\s*80\b", ln, re.I) for ln in fuente_lines)
        okC = not art80_en_fuente
        okD = "1a./J. 75/2025" in saneada
        print()
        print("--- LÍNEAS FUENTE tras poda ---")
        for ln in fuente_lines:
            print(f"  {ln}")
        print()
        print(f"C) '80' fuera de la línea FUENTE : {okC}")
        print(f"D) tesis 1a./J. 75/2025 sobrevive: {okD}")

    # E) guarda no-regresión: FUENTE con art PRESENTE en contexto NO se poda
    arts_ctx_exp = expandir_conjunto({"27", "28"})
    resp_ok = "Cuerpo.\nFUENTE: Art. 27 — Ley del ISR; criterio: 1a./J. 75/2025 (11a.)"
    _, podado_e = S._podar_fuente_huerfana(resp_ok, arts_ctx_exp, {"1a./J. 75/2025 (11a.)"})
    okE = (podado_e is False)

    # F) sin línea FUENTE -> intacta
    resp_sin = "Solo cuerpo argumentativo, sin línea de fuente."
    out_f, podado_f = S._podar_fuente_huerfana(resp_sin, arts_ctx_exp, set())
    okF = (podado_f is False and out_f == resp_sin)

    print()
    print("="*78)
    print(f"A) grounded=True (no re-bloquea)         : {okA}")
    print(f"B) fuente_podada=True + saneada!=None     : {okB}")
    print(f"C) '80' podado de FUENTE                  : {okC}")
    print(f"D) tesis sobrevive                        : {okD}")
    print(f"E) FUENTE con art en-contexto NO se poda  : {okE}")
    print(f"F) respuesta sin FUENTE intacta           : {okF}")
    todos = all(x is True for x in (okA, okB, okC, okD, okE, okF))
    print("-"*78)
    print("VEREDICTO:", "TODO OK — fix P1 valida" if todos else "FALLA — revisar")
    print("="*78)
    sys.exit(0 if todos else 1)

if __name__ == "__main__":
    main()
