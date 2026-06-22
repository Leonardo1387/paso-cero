#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AUDITORIA PROFUNDA $0 — version COMPACTA (no quema contexto del agente).
Para cada query NUEVA:
 - query + respuesta completa (el claim a juzgar)
 - art# recuperados / citados / cita-fantasma
 - chunks en contexto (art/frac, deduplicado y compacto)
 - SNIPPET corto (<=420 chars) del 1er chunk de cada articulo CITADO
 - GROUNDING DE SANCIONES: cada monto del tipo 'N cuotas/UMA/salarios/dias' en la
   respuesta se busca en el texto de los chunks recuperados; marca NO-GROUNDED si
   ningun chunk recuperado contiene ese numero junto a cuota/UMA.
 - flags: abstencion, guardrail.
Sin LLM. Salida compacta para auditar por paginas + archivo pesado aparte intacto.
"""
import json, os, re, glob

RAIZ = "/home/leoncio13_/code/paso-cero"
LOGDIR = os.path.join(RAIZ, "data/logs_consultas")
ESTADO = os.path.join(LOGDIR, "AUDITORIA_ESTADO.json")
SALIDA = os.path.join(LOGDIR, "AUDITORIA_COMPACTA_45.txt")

FUENTES = {
    "CDMX": os.path.join(RAIZ, "07-index/embeddings/metadata.json"),
    "CARRETERAS-FEDERAL": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL/metadata.json"),
    "CARRETERAS-FEDERAL-AEROPUERTO": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json"),
}
_c = {}
def corpus(reg):
    if reg not in _c:
        _c[reg] = json.load(open(FUENTES[reg], encoding="utf-8"))
    return _c[reg]
def art_num(v):
    if v is None: return None
    m = re.search(r"(\d{1,3})", str(v)); return int(m.group(1)) if m else None
def idx_por_id(reg):
    return {c.get("id"): c for c in corpus(reg)}
def chunks_de_art(reg, num):
    return [c for c in corpus(reg) if art_num(c.get("articulo")) == int(num)]
def snippet_art(reg, num, cap=420):
    hits = sorted(chunks_de_art(reg, num), key=lambda x: x.get("num_chunk", 0))
    if not hits: return None
    t = re.sub(r"\s+", " ", hits[0].get("texto", "")).strip()
    return t[:cap]
def nums(lista):
    out = set()
    for s in (lista or []):
        for m in re.findall(r"\b(\d{1,3})\b", str(s)): out.add(int(m))
    return out

ABST = ["no contiene", "no especifica", "no establece", "no proporciona", "no cuento con",
        "no dispongo", "no se encuentra", "no hay informacion", "no hay información",
        "no menciona", "no se especifica", "reglamento no", "no aparece", "no figura"]
def es_abst(r): r=(r or "").lower(); return any(p in r for p in ABST)

# montos: "15 a 20 cuotas", "20-40 cuotas", "5 UMA", "tres días de salario"
RE_MONTO = re.compile(r"(\d{1,4})\s*(?:a|y|-|–|hasta)?\s*(\d{1,4})?\s*(cuotas?|umas?|salarios?|d[ií]as?)", re.I)

def grounding_sanciones(resp, reg, recu_ids_text):
    """Para cada monto en la respuesta, ¿aparece ese numero en algun chunk recuperado?"""
    blob = " ".join(recu_ids_text).lower()
    res = []
    for m in RE_MONTO.finditer(resp or ""):
        a, b, unid = m.group(1), m.group(2), m.group(3)
        partes = [a] + ([b] if b else [])
        ok = all(re.search(rf"\b{p}\b", blob) for p in partes)
        res.append((m.group(0).strip(), "GROUNDED" if ok else "NO-GROUNDED"))
    return res

def main():
    rev = set(json.load(open(ESTADO, encoding="utf-8")).get("revisadas", [])) if os.path.exists(ESTADO) else set()
    filas = [json.loads(l) for p in sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
             for l in open(p, encoding="utf-8") if l.strip()]
    nuevas = [d for d in filas if d.get("ts") not in rev]
    L = []
    L.append("="*92)
    L.append(f"AUDITORIA COMPACTA — {len(nuevas)} consultas NUEVAS (de {len(filas)}). $0, cruce vs corpus.")
    L.append("Veredicto a emitir por el auditor: CORRECTA / INCOMPLETA / INVENTADA / GUARDRAIL-MISFIRE / ABSTENCION-INDEBIDA")
    L.append("="*92)
    for i, d in enumerate(nuevas, 1):
        reg = d.get("reglamento_id") or "CDMX"
        if reg not in FUENTES: reg = "CDMX" if reg == "CDMX" else "CARRETERAS-FEDERAL"
        q = re.sub(r"\s+", " ", d.get("query") or "")
        resp = (d.get("respuesta") or "").strip()
        recu = nums(d.get("articulos_recuperados")); cit = nums(d.get("fuentes_citadas"))
        fab = sorted(cit - recu)
        guard = bool(d.get("guardrail")); bloq = bool(d.get("bloqueado")); absten = es_abst(resp)
        ids = d.get("chunks_ids") or []; catalog = idx_por_id(reg)
        # texto de chunks recuperados (para grounding de montos)
        recu_text = [c.get("texto","") for cid in ids if (c:=catalog.get(cid))]
        arts_ctx = sorted({art_num(catalog[cid].get("articulo")) for cid in ids if catalog.get(cid) and art_num(catalog[cid].get("articulo")) is not None})
        gnd = grounding_sanciones(resp, reg, recu_text)
        flags = []
        if fab: flags.append(f"CITA-FANTASMA:{fab}")
        if any(s=="NO-GROUNDED" for _,s in gnd): flags.append("MONTO-NO-GROUNDED")
        if guard and not bloq: flags.append("GUARDRAIL-MARCADO")
        if guard and bloq: flags.append("GUARDRAIL-BLOQUEO")
        if absten: flags.append("ABSTENCION?")
        L.append("\n"+"#"*92)
        L.append(f"#{i}  reg={reg}  via={d.get('via')}  iter={d.get('iteraciones')}  ts={d.get('ts')}")
        L.append(f"FLAGS: {flags if flags else '—'}")
        L.append(f"Q: {q}")
        L.append(f"R: {resp}")
        L.append(f"recu={sorted(recu)}  cit={sorted(cit) if cit else '—'}  arts_en_contexto={arts_ctx}")
        if gnd:
            L.append("montos: " + "; ".join(f"'{t}'={s}" for t,s in gnd))
        if cit:
            for a in sorted(cit):
                sn = snippet_art(reg, a)
                L.append(f"  [Art.{a}]: {sn if sn else '(NO EXISTE en este corpus)'}")
    open(SALIDA, "w", encoding="utf-8").write("\n".join(L))
    print(f"Escrito: {SALIDA}  | {len(nuevas)} consultas | {os.path.getsize(SALIDA)} bytes")

if __name__ == "__main__":
    main()
