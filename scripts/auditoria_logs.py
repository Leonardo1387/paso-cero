#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Auditoria $0 de los logs JSONL de produccion. No gasta (solo lee archivos)."""
import json, glob, os
from collections import Counter, defaultdict

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def cargar(path):
    filas = []
    if not os.path.exists(path):
        return filas
    with open(path, encoding="utf-8") as f:
        for i, ln in enumerate(f, 1):
            ln = ln.strip()
            if not ln:
                continue
            try:
                filas.append(json.loads(ln))
            except Exception as e:
                filas.append({"__error_parse__": str(e), "__linea__": i})
    return filas

def dist(filas, campo):
    c = Counter()
    for d in filas:
        c[repr(d.get(campo))] += 1
    return c

def pct(n, tot):
    return f"{(100.0*n/tot):.1f}%" if tot else "0%"

def linea(s=""):
    print(s)

# ---------- LOG PRINCIPAL DE CONSULTAS ----------
logs_consultas = sorted(glob.glob(os.path.join(RAIZ, "data/logs_consultas/*.jsonl")))
todas = []
for p in logs_consultas:
    todas += cargar(p)

linea("=" * 70)
linea("AUDITORIA DE LOGS — PASO CERO")
linea("=" * 70)
linea()
linea(f"Archivos de consultas: {len(logs_consultas)}")
for p in logs_consultas:
    linea(f"  - {os.path.relpath(p, RAIZ)}: {len(cargar(p))} registros")
linea()
TOT = len(todas)
linea(f"TOTAL CONSULTAS LANZADAS: {TOT}")
linea()

# rango temporal
ts = [d.get("ts") for d in todas if d.get("ts")]
if ts:
    linea(f"Rango temporal: {min(ts)}  ->  {max(ts)}")
    linea()

# Campos categoricos clave — mostrar valores REALES
for campo in ["veredicto", "guardrail", "bloqueado", "cache_hit", "confianza",
              "via", "iteraciones", "ciudad", "reglamento_familia", "modelo"]:
    c = dist(todas, campo)
    linea(f"[{campo}]")
    for val, n in c.most_common():
        linea(f"    {val:<28} {n:>3}  ({pct(n, TOT)})")
    linea()

# ---------- INDICADORES DE CALIDAD ----------
linea("-" * 70)
linea("INDICADORES DERIVADOS")
linea("-" * 70)

bloq = sum(1 for d in todas if d.get("bloqueado"))
guard = sum(1 for d in todas if d.get("guardrail") not in (None, "", False))
cache = sum(1 for d in todas if d.get("cache_hit"))
costo = sum(float(d.get("costo_usd") or 0) for d in todas)
iters = [d.get("iteraciones") for d in todas if isinstance(d.get("iteraciones"), int)]
reintentos = sum(1 for d in todas if isinstance(d.get("iteraciones"), int) and d["iteraciones"] > 1)

# veredicto: aciertos vs errores/alucinaciones
ver = Counter(repr(d.get("veredicto")) for d in todas)
verificados = sum(1 for d in todas if d.get("verificado_ts"))

linea(f"Guardrails activados (campo guardrail):   {guard}  ({pct(guard, TOT)})")
linea(f"Respuestas BLOQUEADAS (bloqueado=True):   {bloq}  ({pct(bloq, TOT)})")
linea(f"Cache hits:                               {cache}  ({pct(cache, TOT)})")
linea(f"Consultas con reintento (iter>1):         {reintentos}  ({pct(reintentos, TOT)})")
linea(f"Consultas con veredicto verificado:       {verificados}  ({pct(verificados, TOT)})")
linea(f"Costo total acumulado (costo_usd):        ${costo:.4f}")
if iters:
    linea(f"Iteraciones agenticas: min={min(iters)} max={max(iters)} prom={sum(iters)/len(iters):.2f}")
linea()

# Consultas SIN fuentes citadas (posible alucinacion / sin grounding)
sin_fuentes = [d for d in todas if not d.get("fuentes_citadas") and not d.get("bloqueado")]
sin_articulos = [d for d in todas if not d.get("articulos_recuperados")]
linea(f"Respuestas SIN fuentes citadas (no bloqueadas): {len(sin_fuentes)}  ({pct(len(sin_fuentes), TOT)})")
linea(f"Consultas SIN articulos recuperados:            {len(sin_articulos)}  ({pct(len(sin_articulos), TOT)})")
linea()

# ---------- DETALLE: casos de riesgo ----------
linea("-" * 70)
linea("DETALLE DE CASOS DE RIESGO (bloqueados / guardrail / veredicto negativo)")
linea("-" * 70)
def es_riesgo(d):
    if d.get("bloqueado"):
        return True
    if d.get("guardrail") not in (None, "", False):
        return True
    v = str(d.get("veredicto") or "").lower()
    if any(k in v for k in ("error", "aluc", "fall", "incorrect", "mal")):
        return True
    return False

riesgos = [d for d in todas if es_riesgo(d)]
if not riesgos:
    linea("  (ninguno detectado por reglas automaticas)")
for d in riesgos:
    q = (d.get("query") or "")[:60]
    linea(f"  ts={d.get('ts')}")
    linea(f"    query: {q}")
    linea(f"    veredicto={d.get('veredicto')!r}  guardrail={d.get('guardrail')!r}  bloqueado={d.get('bloqueado')!r}")
    linea(f"    confianza={d.get('confianza')!r}  fuentes={d.get('fuentes_citadas')!r}")
    if d.get("veredicto_nota"):
        linea(f"    nota: {str(d.get('veredicto_nota'))[:120]}")
    linea()

# ---------- LOGS AUXILIARES (resumen) ----------
linea("-" * 70)
linea("LOGS AUXILIARES (07-index)")
linea("-" * 70)
for nombre, campos in [
    ("07-index/rag_audit_log.jsonl", ["bloqueado", "suficiente", "degradacion"]),
    ("07-index/cobertura_log.jsonl", ["cobertura_vacia", "guardrail", "cache_hit"]),
    ("07-index/generacion_log.jsonl", ["bloqueado", "guardrail_interceptado", "correccion_determinista", "suficiente", "cache_hit"]),
]:
    p = os.path.join(RAIZ, nombre)
    filas = cargar(p)
    linea(f"[{nombre}] — {len(filas)} registros")
    for campo in campos:
        c = dist(filas, campo)
        resumen = ", ".join(f"{v}={n}" for v, n in c.most_common())
        linea(f"    {campo}: {resumen}")
    cst = sum(float(x.get("costo_usd") or 0) for x in filas)
    if cst:
        linea(f"    costo_usd total: ${cst:.4f}")
    linea()

linea("=" * 70)
linea("FIN AUDITORIA")
linea("=" * 70)
