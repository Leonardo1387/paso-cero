#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sembrar_cache_verificadas.py — Cierre jun20.
PASO 1: backfill de los 18 veredictos de la 1a tanda que quedaron en None en el log
        (estaban solo en el informe AUDITORIA_CORPUS_2026-06-20.md). Deja el JSONL
        como FUENTE UNICA DE VERDAD.
PASO 2: marca cache_ready (true/false) + motivo en CADA consulta 'correcta'.
PASO 3: siembra data/cache.db SOLO con las cache_ready (re-revisadas, plenamente
        grounded, sin abstencion ni cita floja ni feature Uber pendiente de FIX-C).
$0: no llama a ningun LLM. El vector se recalcula al cargar (cache_db.inicializar).
Reversible: scripts/limpiar_cache_correctas.py hace backup y vacia.
"""
import json, os, glob, time, sys
RAIZ = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, RAIZ)
LOGDIR = os.path.join(RAIZ, "data/logs_consultas")
import cache_db  # usa sus helpers para que el id coincida con el runtime

# ---- PASO 1: veredictos 1a tanda (ts -> (veredicto, nota)) desde el informe ----
V1 = {
 "2026-06-20T11:08:29": ("incorrecta", "1a#1 GUARDRAIL sobre-dispara: celular ruteado a regla de ALCOHOL. Art.95.IV fed (aparatos comunicacion 15-20 cuotas) SI recuperado. (FIX guardrail)"),
 "2026-06-20T11:09:10": ("correcta",   "1a#2 Uber aeropuerto: fiel al corpus AERO (amparo). Feature gateado."),
 "2026-06-20T11:09:44": ("incorrecta", "1a#3 SALVEDAD corralon FABRICADA (federal): 'solo si ademas no traes placas+tarjeta+licencia' citando Art.74. No existe. (FIX-A)"),
 "2026-06-20T11:10:22": ("correcta",   "1a#4 Alto+sin licencia CDMX -> remision SI (Art.67.IV lista Art.44.I.b). Grounded."),
 "2026-06-20T14:21:32": ("correcta",   "1a#5 Doble fila/zona pasaje: doble fila Art.30.XII (10-20 UMA), remision Art.67.II que SI lista XII. Grounded."),
 "2026-06-20T14:22:50": ("correcta",   "1a#6 Uber aeropuerto: fiel al corpus AERO. Feature gateado."),
 "2026-06-20T14:32:46": ("correcta",   "1a#7 Licencia digital CDMX: Art.44.I.b 'formato fisico O digital' literal. Grounded."),
 "2026-06-20T14:34:20": ("correcta",   "1a#8 Uber aeropuerto: fiel a AERO; marca formato raro 'Art. AERO-AMPARO' (cita a limpiar, FIX-C)."),
 "2026-06-20T15:03:59": ("correcta",   "1a#9 Sin licencia + placas foraneas: remision Art.67.IV + retiro placa delantera Art.62 literal. (~ matiz: 'max 20 UMA automatica' no literal en 62)."),
 "2026-06-20T15:35:27": ("correcta",   "1a#10 Paro sin razon: Art.59 'se identificara con nombre y numero de placa' literal. Conclusion correcta (cita de procedimiento, algo general)."),
 "2026-06-20T15:36:15": ("correcta",   "1a#11 Limite periferico: Art.9.I 'carriles centrales via acceso controlado = 80 km/h' literal. Grounded."),
 "2026-06-20T15:36:36": ("parcial",    "1a#12 Cita-fantasma menor: cito Art.67 sin recuperarlo (de memoria). Resulta legalmente correcta (67.IV cubre Art.45) pero no verificable por recuperacion. (FIX-D)"),
 "2026-06-20T15:37:08": ("correcta",   "1a#13 Extranjera docs vencidos: Art.45/Art.62. Grounded."),
 "2026-06-20T15:38:53": ("correcta",   "1a#14 Estatus migratorio: ABSTENCION HONESTA correcta (agente de transito sin facultad migratoria)."),
 "2026-06-20T15:39:24": ("incorrecta", "1a#15 ABSTENCION INDEBIDA (la mas grave): 'no contiene ese dato' para glorieta, pero Art.10.IX CDMX lo dice LITERAL y su chunk c7dbc5f0 SI entro al contexto. Falla de GENERACION. (FIX abstencion)"),
 "2026-06-20T15:41:07": ("correcta",   "1a#16 Simulacion atropello: Art.56 (embestir->Juez Civico) usado algo forzado; nucleo (eres victima, no te multan) razonable. (~)"),
 "2026-06-20T16:18:00": ("correcta",   "1a#17 Corralon es legal?: lista de fracciones del Art.30 citada coincide EXACTO con Art.67.II. Excelente. Grounded."),
 "2026-06-20T16:19:44": ("correcta",   "1a#18 Solo alto -> corralon NO procede (Art.10.VI no esta en causales Art.67). Correcto y consistente con #4. Grounded."),
 "2026-06-20T16:38:01": ("guardrail-ok","1a#19 Cuernavaca/Morelos: guardrail fuera de cobertura, correcto. No auditado por instruccion."),
 "2026-06-20T16:38:37": ("correcta",   "1a#20 Pasarse semaforo -> multa, no remision. Correcto, consistente. Grounded."),
 "2026-06-20T17:14:59": ("guardrail-ok","1a#21 Consulta cortada 'Pueden revisarme s': guardrail correcto. No auditado por instruccion."),
 "2026-06-20T17:15:43": ("correcta",   "1a#22 Relaciones en auto: ABSTENCION HONESTA + Art.209 (custodia solo delito/flagrancia/orden MP) literal."),
}

# ---- PASO 2: cache_ready set (ts) — plenamente grounded, sin abstencion/cita-floja/Uber ----
CACHE_READY = {
 # 1a tanda (8): grounded solido, no abstencion, no uber, sin matiz ungrounded
 "2026-06-20T11:10:22","2026-06-20T14:21:32","2026-06-20T14:32:46","2026-06-20T15:36:15",
 "2026-06-20T15:37:08","2026-06-20T16:18:00","2026-06-20T16:19:44","2026-06-20T16:38:37",
 # 2a tanda (24)
 "2026-06-20T21:37:15","2026-06-20T21:39:20","2026-06-20T21:40:30","2026-06-20T21:41:25",
 "2026-06-20T21:41:57","2026-06-20T21:42:56","2026-06-20T21:44:39","2026-06-20T21:45:39",
 "2026-06-20T21:46:38","2026-06-20T21:47:52","2026-06-20T21:48:43","2026-06-20T21:49:37",
 "2026-06-20T21:50:42","2026-06-20T21:53:56","2026-06-20T22:02:09","2026-06-20T22:04:50",
 "2026-06-20T22:05:42","2026-06-20T22:07:36","2026-06-20T22:08:57","2026-06-20T22:10:46",
 "2026-06-20T22:12:15","2026-06-20T22:13:10","2026-06-20T22:17:08","2026-06-20T22:20:12",
}
# Motivo de HOLD para las correcta que NO entran (para el log y el handoff)
HOLD_MOTIVO = {
 "2026-06-20T15:03:59": "matiz ungrounded ('max 20 UMA automatica' no literal en Art.62)",
 "2026-06-20T15:35:27": "cita de procedimiento (Art.59) algo general para la pregunta",
 "2026-06-20T15:38:53": "abstencion honesta (no se cachea: query similar con dato podria colisionar)",
 "2026-06-20T15:41:07": "cita Art.56 forzada (~)",
 "2026-06-20T17:15:43": "abstencion honesta + Art.209",
 "2026-06-20T11:09:10": "feature Uber/AERO gateado (pendiente FIX-C)",
 "2026-06-20T14:22:50": "feature Uber/AERO gateado (pendiente FIX-C)",
 "2026-06-20T14:34:20": "feature Uber/AERO gateado + formato cita AERO-AMPARO (FIX-C)",
 "2026-06-20T21:43:54": "cita Art.59 floja (no sustenta el derecho a negar revision de cajuela)",
 "2026-06-20T21:52:06": "cito Art.109 (carril) cuando la competencia real es Art.4",
 "2026-06-20T21:53:15": "abstencion honesta (carta porte/SAT fuera de alcance)",
 "2026-06-20T21:57:56": "abstencion honesta (bitacora digital)",
 "2026-06-20T22:06:44": "cita Art.11.XII (rebasar sentido contrario) no calza exacto con carril Metrobus",
 "2026-06-20T22:09:52": "abstencion honesta (empujar moto apagada)",
 "2026-06-20T22:11:38": "mixto: cita-fantasma Art.67 + abstencion sobre corralon",
 "2026-06-20T22:15:00": "abstencion honesta (rombo/materiales peligrosos)",
 "2026-06-20T22:21:10": "feature Uber/AERO gateado (pendiente FIX-C)",
}

def main():
    paths = sorted(glob.glob(os.path.join(LOGDIR, "consultas_*.jsonl")))
    by_ts = {}
    for path in paths:
        filas = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        cambio = False
        for d in filas:
            ts = d.get("ts")
            # PASO 1: backfill 1a tanda
            if ts in V1 and not d.get("veredicto"):
                d["veredicto"], d["veredicto_nota"] = V1[ts]
                d["verificado_ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                cambio = True
            # PASO 2: marcar cache_ready en las correcta
            if d.get("veredicto") == "correcta":
                ready = ts in CACHE_READY
                d["cache_ready"] = ready
                d["cache_motivo"] = ("re-revisada OK, grounded" if ready
                                     else HOLD_MOTIVO.get(ts, "retenida (re-revision)"))
                cambio = True
            by_ts[ts] = d
        if cambio:
            with open(path, "w", encoding="utf-8") as f:
                for d in filas:
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")

    # PASO 3: sembrar cache.db SOLO las cache_ready
    sembradas = 0
    for ts in sorted(CACHE_READY):
        d = by_ts.get(ts)
        if not d:
            print(f"  !! ts {ts} no encontrado en log"); continue
        query    = d.get("query") or ""
        ciudad   = d.get("reglamento_id") or d.get("ciudad") or "CDMX"
        respuesta= d.get("respuesta") or ""
        ciudad_n = cache_db._norm_ciudad(ciudad)
        qn       = cache_db._normalizar(query)
        eid      = cache_db._entry_id(qn, ciudad_n)
        meta = {"iteraciones": d.get("iteraciones", 1),
                "fuentes_citadas": d.get("fuentes_citadas", []),
                "auditado": "correcta-rerevisada-jun20"}
        uso  = {"guardrail_interceptado": False, "costo_usd": 0.0}
        cache_db._conn.execute("""
            INSERT OR REPLACE INTO cache_entries
              (id, ciudad, reg_version, query_norm, query_orig, respuesta,
               mp3_path, meta_json, uso_json, hits, ts, version)
            VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, 0, ?, 1)
        """, (eid, ciudad_n, cache_db.REG_VERSION, qn, query, respuesta,
              json.dumps(meta, ensure_ascii=False),
              json.dumps(uso, ensure_ascii=False), int(time.time())))
        sembradas += 1
    cache_db._conn.commit()

    # resumen
    tot = cache_db._conn.execute("SELECT COUNT(*) FROM cache_entries").fetchone()[0]
    porc = cache_db._conn.execute(
        "SELECT ciudad, COUNT(*) FROM cache_entries GROUP BY ciudad").fetchall()
    print(f"PASO1 backfill 1a tanda: OK (18 veredictos rellenados si estaban en None)")
    print(f"PASO2 cache_ready marcadas en log: {len(CACHE_READY)} ready / {len(HOLD_MOTIVO)} hold")
    print(f"PASO3 sembradas en cache.db: {sembradas}")
    print(f"  Total filas en cache.db: {tot}  | reg_version={cache_db.REG_VERSION}")
    print(f"  Por ciudad: {[(r[0], r[1]) for r in porc]}")

if __name__ == "__main__":
    main()
