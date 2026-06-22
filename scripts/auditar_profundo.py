#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AUDITORIA PROFUNDA $0 de las consultas NUEVAS (no revisadas).
Para CADA query cruza la respuesta contra el TEXTO LITERAL del corpus:
 - resuelve chunks_ids -> articulo/fraccion/texto del indice correcto
 - extrae texto literal de los articulos CITADOS (para verificar el claim)
 - si la respuesta es una ABSTENCION ('no contiene/no especifica'), vuelca
   tambien snippets de los chunks recuperados (para cazar abstencion indebida)
 - marca citas-fantasma (citado pero NO recuperado)
Sin LLM, sin tokens de API. Escribe a un .txt para auditar por paginas.
"""
import json, os, re, glob, sys

RAIZ = "/home/leoncio13_/code/paso-cero"
LOGDIR = os.path.join(RAIZ, "data/logs_consultas")
ESTADO = os.path.join(LOGDIR, "AUDITORIA_ESTADO.json")
SALIDA = os.path.join(LOGDIR, "AUDITORIA_PROFUNDA_45.txt")

FUENTES = {
    "CDMX": os.path.join(RAIZ, "07-index/embeddings/metadata.json"),
    "CARRETERAS-FEDERAL": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL/metadata.json"),
    "CARRETERAS-FEDERAL-AEROPUERTO": os.path.join(RAIZ, "07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json"),
}
_cache = {}
def corpus(reg):
    if reg not in _cache:
        _cache[reg] = json.load(open(FUENTES[reg], encoding="utf-8"))
    return _cache[reg]

def art_num(v):
    if v is None: return None
    m = re.search(r"(\d{1,3})", str(v))
    return int(m.group(1)) if m else None

def idx_por_id(reg):
    return {c.get("id"): c for c in corpus(reg)}

def texto_articulo(reg, num, cap=900):
    hits = [c for c in corpus(reg) if art_num(c.get("articulo")) == int(num)]
    if not hits:
        return None
    out = []
    for c in sorted(hits, key=lambda x: x.get("num_chunk", 0)):
        out.append(f"  [id={c.get('id','')[:8]} frac={c.get('fraccion')!r}] {c.get('texto','').strip()[:cap]}")
    return "\n".join(out)

def nums(lista):
    out = set()
    for s in (lista or []):
        for m in re.findall(r"\b(\d{1,3})\b", str(s)):
            out.add(int(m))
    return out

ABSTENCION = ["no contiene", "no especifica", "no establece", "no proporciona",
              "no cuento con", "no dispongo", "no se encuentra", "no hay informacion",
              "no hay información", "no menciona", "no se especifica", "reglamento no"]

def es_abstencion(resp):
    r = (resp or "").lower()
    return any(p in r for p in ABSTENCION)

def main():
    rev = set(json.load(open(ESTADO, encoding="utf-8")).get("revisadas", [])) if os.path.exists(ESTADO) else set()
    filas = [json.loads(l) for p in sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
             for l in open(p, encoding="utf-8") if l.strip()]
    nuevas = [d for d in filas if d.get("ts") not in rev]

    L = []
    L.append("=" * 100)
    L.append(f"AUDITORIA PROFUNDA — {len(nuevas)} consultas NUEVAS (de {len(filas)} totales). $0, cruce vs corpus literal.")
    L.append("=" * 100)

    for i, d in enumerate(nuevas, 1):
        reg = d.get("reglamento_id") or "CDMX"
        if reg not in FUENTES:
            reg = "CDMX" if reg == "CDMX" else "CARRETERAS-FEDERAL"
        q = (d.get("query") or "").replace("\n", " ")
        resp = d.get("respuesta") or ""
        recu = nums(d.get("articulos_recuperados"))
        cit = nums(d.get("fuentes_citadas"))
        fab = sorted(cit - recu)
        guard = bool(d.get("guardrail"))
        bloq = bool(d.get("bloqueado"))
        absten = es_abstencion(resp)
        ids = d.get("chunks_ids") or []
        catalog = idx_por_id(reg)

        flags = []
        if fab: flags.append(f"CITA-FANTASMA:{fab}")
        if guard and not bloq: flags.append("GUARDRAIL-MARCADO")
        if guard and bloq: flags.append("GUARDRAIL-BLOQUEO")
        if absten: flags.append("ABSTENCION?")
        if cit and not (cit - recu) == cit:
            pass

        L.append("\n" + "#" * 100)
        L.append(f"NUEVA #{i}  ts={d.get('ts')}  reg={reg}  via={d.get('via')}  iter={d.get('iteraciones')}  conf={d.get('confianza')}")
        L.append(f"FLAGS: {flags if flags else 'sin flags automaticos'}")
        L.append(f"\nQUERY: {q}")
        L.append(f"\nRESPUESTA:\n{resp}")
        L.append(f"\nRECUPERADOS (art#): {sorted(recu)}")
        L.append(f"CITADOS (art#):     {sorted(cit) if cit else '(ninguno)'}")
        if fab:
            L.append(f">> CITA-FANTASMA (citado pero NO recuperado): {fab}")

        # chunks que entraron (art/frac)
        chunk_arts = []
        for cid in ids:
            c = catalog.get(cid)
            if c:
                chunk_arts.append(f"Art.{c.get('articulo')}/Frac.{c.get('fraccion')}")
        L.append(f"CHUNKS EN CONTEXTO ({len(ids)}): {chunk_arts}")

        # texto literal de los CITADOS (verificar el claim)
        if cit:
            L.append("\n--- TEXTO LITERAL DE ARTICULOS CITADOS (corpus) ---")
            for a in sorted(cit):
                t = texto_articulo(reg, a)
                L.append(f"[Art.{a} {reg}]:\n{t if t else '  (NO EXISTE en este corpus)'}")

        # si abstuvo: volcar snippets de recuperados para cazar abstencion indebida
        if absten and recu:
            L.append("\n--- ABSTENCION: snippets de RECUPERADOS (¿estaba el dato?) ---")
            for a in sorted(recu):
                t = texto_articulo(reg, a, cap=500)
                if t:
                    L.append(f"[Art.{a}]:\n{t}")

    L.append("\n" + "=" * 100)
    L.append("FIN. Auditar cada NUEVA: veredicto = CORRECTA / INCOMPLETA / INVENTADA / GUARDRAIL-MISFIRE /")
    L.append("ABSTENCION-INDEBIDA / CITA-FANTASMA. Registrar en informe + FIXES_PENDIENTES + marcar_revisadas.")
    open(SALIDA, "w", encoding="utf-8").write("\n".join(L))
    print(f"Escrito: {SALIDA}")
    print(f"Lineas: {len(L)}  | Consultas auditadas: {len(nuevas)}")
    print(f"Tamano: {os.path.getsize(SALIDA)} bytes")

if __name__ == "__main__":
    main()
