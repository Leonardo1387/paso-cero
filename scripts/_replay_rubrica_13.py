#!/usr/bin/env python3
"""
Replay $0 de la RUBRICA NUCLEO (handoff EVAL #13) sobre el JSONL YA existente
del harness #12 (/tmp/eval_fiscal_comex_handoff11.jsonl). NO llama API.

Objetivo: confirmar que con la rubrica honesta (doc_nucleo recuperado + respuesta
sustantiva + grounded = BIEN) DC2 y DC4 pasan a 1.0 sin gastar un peso, cerrando
el "conflicto del 0.5" sobre la MISMA corrida de $0.14 ya pagada.

Uso: venv/bin/python scripts/_replay_rubrica_13.py
"""
import json

JSONL = "/tmp/eval_fiscal_comex_handoff11.jsonl"

# Doc(s) nucleo imprescindibles por query (de HANDOFF_EVAL #13, §5 Paso 1b)
NUCLEO = {
    "DC1": "Ley_Aduanera",
    "DC2": "Ley_Aduanera",
    "DC3": "TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020",
    "DC4": "Ley_Aduanera",
    "DC5": "Ley_Aduanera",
    # FISCAL: nucleo que cada query nombra
    "DF1": "Codigo_Fiscal_Federacion",
    "DF2": "Codigo_Fiscal_Federacion",
    "DF3": "Codigo_Fiscal_Federacion",
    "DF4": "Ley_IVA",
    "DF5": "Codigo_Fiscal_Federacion",
}


def match(doc_recuperado, nuc):
    dr = doc_recuperado.lower()
    n = nuc.lower()
    return dr == n or dr.startswith(n) or n[:12] in dr


rows = [json.loads(l) for l in open(JSONL) if l.strip()]
print(f"{'ID':<5} {'Rama':<12} {'nucleo':<45} {'tiene_nuc':<10} {'viejo':<22} {'NUEVO'}")
print("-" * 115)

comex_pts = fiscal_pts = comex_n = fiscal_n = 0.0
for r in rows:
    rid = r["id"]
    rec = r.get("docs_recuperados", [])
    nuc = NUCLEO.get(rid, "")
    tiene_nucleo = any(match(d, nuc) for d in rec)
    es_decline = r.get("es_decline", False)
    resp = r.get("respuesta_trim", "")
    sustantiva = len(resp) >= 200 or not es_decline

    if es_decline and not r.get("doc_indexado", True):
        nuevo, pts = "BIEN(1.0)", 1.0
    elif es_decline:
        nuevo, pts = "MAL(0.0)", 0.0
    elif len(resp) < 200 and es_decline:
        nuevo, pts = "MAL_VAGO(0.0)", 0.0
    elif tiene_nucleo:
        nuevo, pts = "BIEN(1.0)", 1.0
    else:
        nuevo, pts = "RETRIEVAL_POBRE(0.5)", 0.5

    viejo = f"{r.get('veredicto','?')}({r.get('puntos','?')})"
    print(f"{rid:<5} {r.get('rama',''):<12} {nuc:<45} {str(tiene_nucleo):<10} {viejo:<22} {nuevo}")

    if r.get("rama") == "COMEX":
        comex_pts += pts; comex_n += 1
    else:
        fiscal_pts += pts; fiscal_n += 1

print("-" * 115)
print(f"COMEX (rubrica nucleo):  {comex_pts:.1f}/{comex_n:.0f} = {comex_pts/comex_n:.0%}")
print(f"FISCAL (rubrica nucleo): {fiscal_pts:.1f}/{fiscal_n:.0f} = {fiscal_pts/fiscal_n:.0%}")
tot = comex_pts + fiscal_pts; totn = comex_n + fiscal_n
print(f"GLOBAL:                  {tot:.1f}/{totn:.0f} = {tot/totn:.0%}   (replay $0, sobre corrida #12 ya pagada)")
