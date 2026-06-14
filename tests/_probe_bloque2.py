#!/usr/bin/env python
"""BLOQUE 2 — probes $0 (local corpus + regex, CERO llamadas API).
Triage de Q1 (chunk inciso Art.38-II-c), Q4 (falso positivo anti-excepcion
amonestacion verbal Art.38-I-d) y Q7 (retrieval parrafo zona escolar Art.9).
Lee metadata.json directo (structure_aware) — no usa rank_bm25 ni embeddings."""
import os, sys, re, json
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)
os.chdir(ROOT)

META = os.path.join(ROOT, "07-index/embeddings/metadata.json")
CORPUS = json.loads(open(META, encoding="utf-8").read())
_sa = [r for r in CORPUS if r.get("chunking_strategy") == "structure_aware"]
if _sa:
    CORPUS = _sa
BY_ART = {}
for r in CORPUS:
    a = str(r.get("articulo", "")).strip()
    if a:
        BY_ART.setdefault(a, []).append(r)

def show_art(art):
    regs = BY_ART.get(art, [])
    print(f"--- ART {art}: {len(regs)} chunks ---")
    for r in regs:
        f = r.get("fraccion", "")
        txt = str(r.get("texto", ""))
        print(f"  frac={f!r:8} len={len(txt):5} | {txt[:140].replace(chr(10),' ')}")
    return regs

# Import patterns from search WITHOUT triggering heavy init — just regex consts.
# search.py top-level imports may pull embeddings; read the patterns by source instead.
SRC = open(os.path.join(ROOT, "search.py"), encoding="utf-8").read()

def grab(name):
    # extract a re.compile(...) assignment block for `name`
    m = re.search(name + r"\s*=\s*re\.compile\(\s*(.*?)\)\s*\n", SRC, re.S)
    return m.group(1) if m else None

print("="*78)
print("Q1 — Art.38 chunk granularity: existe chunk (38, II) con inciso c) y su sancion?")
print("="*78)
r38 = show_art("38")
# Buscar inciso c) y la linea de sancion 10/15/20 UMA
for r in r38:
    t = str(r.get("texto",""))
    has_c = bool(re.search(r"\bc\)", t) or "sostener" in t.lower() or "animal" in t.lower())
    has_uma = bool(re.search(r"10\s*,\s*15\s*o\s*20", t) or re.search(r"\d{1,3}\s*uma", t.lower()))
    if has_c or has_uma:
        print(f"  >> frac={r.get('fraccion')!r} has_inciso_c/animal={has_c} has_uma_1015/20={has_uma}")
        idx = t.lower().find("sostener")
        if idx < 0: idx = t.lower().find("animal")
        if idx >= 0:
            print("     CTX:", t[max(0,idx-60):idx+140].replace(chr(10)," "))

print("\n" + "="*78)
print("Q4 — _PAT_EXENCION_RESPUESTA dispara sobre 'amonestacion verbal'? (falso positivo)")
print("="*78)
print("PATRON _PAT_EXENCION_RESPUESTA fuente:\n", grab("_PAT_EXENCION_RESPUESTA"))
print("\nPATRON _PAT_EXENCION_CONTEXTO fuente:\n", grab("_PAT_EXENCION_CONTEXTO"))

# Replicar _normalizar_para_match (minuscula sin acentos) localmente
def _norm(t):
    t = (t or "").lower()
    for k,v in {"á":"a","é":"e","í":"i","ó":"o","ú":"u","ñ":"n","ü":"u"}.items():
        t = t.replace(k,v)
    return t

# Reconstituir patrones tal cual del source (ejecutarlos)
ns = {"re": re}
for cname in ["_PAT_EXENCION_RESPUESTA","_PAT_EXENCION_CONTEXTO","_PAT_LINEA_SANCION"]:
    m = re.search(cname + r"\s*=\s*re\.compile\(\s*(.*?)\)\s*\n(?=[A-Za-z_#])", SRC, re.S)
    if m:
        exec(f"{cname} = re.compile({m.group(1)})", ns)

PAT_RESP = ns.get("_PAT_EXENCION_RESPUESTA")
PAT_CTX  = ns.get("_PAT_EXENCION_CONTEXTO")

# Respuestas tipo que el generador emitiria para Q4 (amonestacion verbal, Art.38 I d)
respuestas_q4 = [
    "Para usar el celular en un vehiculo no motorizado como un monopatin, el Art.38 fraccion I inciso d) establece una amonestacion verbal, no una multa.",
    "La sancion es una amonestacion verbal. No aplica la multa porque se trata de un vehiculo no motorizado.",
    "Procede unicamente una amonestacion verbal conforme al Art.38 I d).",
]
for i, resp in enumerate(respuestas_q4, 1):
    rn = _norm(resp)
    hit = PAT_RESP.search(rn)
    print(f"  Resp{i}: EXENCION_RESPUESTA dispara={'SI -> '+repr(hit.group(0)) if hit else 'no'}")

# Contexto real del Art.38 I d (inciso de amonestacion). Buscar si _PAT_EXENCION_CONTEXTO existe ahi.
print("\n  Contexto Art.38 — tiene lenguaje de exencion (_PAT_EXENCION_CONTEXTO)?")
for r in r38:
    t = _norm(str(r.get("texto","")))
    if "amonest" in t:
        ctxhit = PAT_CTX.search(t)
        print(f"    frac={r.get('fraccion')!r} amonestacion presente | EXENCION_CONTEXTO={'SI '+repr(ctxhit.group(0)) if ctxhit else 'NO (no hay salvo/excepto/exent)'}")

print("\n" + "="*78)
print("Q7 — Art.9: llega el parrafo zona escolar / >40% exceso / fotomulta?")
print("="*78)
r9 = show_art("9")
for r in r9:
    t = str(r.get("texto",""))
    tl = t.lower()
    sig = []
    if "escolar" in tl: sig.append("zona_escolar")
    if "40" in tl and ("%" in t or "por ciento" in tl or "porciento" in tl): sig.append(">40%")
    if "fotomulta" in tl or "foto multa" in tl or "fotocivica" in tl or "dispositivo" in tl: sig.append("fotomulta/dispositivo")
    if "punto" in tl: sig.append("puntos")
    if sig:
        print(f"  >> frac={r.get('fraccion')!r} señales={sig}")
        for kw in ["escolar","40","fotomulta","punto"]:
            idx = tl.find(kw)
            if idx>=0:
                print(f"     [{kw}] ...{t[max(0,idx-50):idx+90].replace(chr(10),' ')}...")
print("\nFIN PROBE BLOQUE 2 ($0, sin API)")
