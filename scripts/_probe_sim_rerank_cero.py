#!/usr/bin/env python3
"""
PROBE $0 — SIMULA rerank_score=0.0 PARA REPRODUCIR EL COLAPSO DE PRODUCCION SIN HAIKU.
=====================================================================================
Bug FIX GLOBAL CANDIDATO #27 (playbook L510): en produccion (Streamlit, Haiku real)
el reranker asigna rerank_score a CADA chunk-ley; Haiku puntua la ley experta con 0/10
con frecuencia -> el filtro L3984-3989 los ELIMINA -> el pool colapsa a las 2 tesis
reservadas (campo rerank_score AUSENTE) -> Sonnet declina.

Toda la bateria $0 del repo corre con api_key="" -> reranker_haiku retorna en su rama
temprana (L2561-2570) SIN asignar rerank_score -> el filtro NUNCA muerde -> el bug es
INVISIBLE a $0. Este probe cierra ese agujero metodologico (playbook L552-555):
monkeypatchea reranker_haiku para que, aun a $0, ejecute la MISMA membresia determinista
del escudo (top_k por RRF) PERO inyecte rerank_score simulados, reproduciendo produccion.

POLITICA DE SCORES (worst case observado en el log real):
  - chunk-ley  -> rerank_score = 0.0   (Haiku la ve "fuera de contexto")
  - chunk-tesis-> se dejan como las trata el pipeline (tesis_reservadas se reinsertan
                  DESPUES del reranker con el campo AUSENTE, sobreviven al filtro)

Comparar la salida de este probe (POST-fix filtro asesino) contra el log de produccion
(logs/consultas_legal.jsonl): mismas queries FISCAL que llegan con 0-ley + 2-tesis.

$0: NO llama a Anthropic. Verificar con: costo debe ser 0, no hay [RERANKER_WARN] de red.
Uso:   ./venv/bin/python scripts/_probe_sim_rerank_cero.py
       ./venv/bin/python scripts/_probe_sim_rerank_cero.py --politica ley_cero_todo
       ./venv/bin/python scripts/_probe_sim_rerank_cero.py --politica ley_cero_mitad
"""
import os, sys, argparse
os.environ["ANTHROPIC_API_KEY"] = ""  # cinturon: garantiza $0 aunque el .env tenga key
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import search

# --- Queries FISCAL del log de produccion que muestran el colapso (0-ley + 2-tesis) ---
CASOS = [
    ("FISCAL-SAT", "cuales son las obligaciones del regimen simplificado de confianza?"),
    ("FISCAL-SAT", "Estoy redactando un amparo indirecto contra un embargo precautorio de cuentas bancarias realizado durante una visita domiciliaria."),
    ("FISCAL-SAT", "restriccion temporal de Certificados de Sello Digital plazo restablecimiento"),
    ("FISCAL-SAT", "cuales son las obligaciones de los resico con base a la ley del ISR"),
]

def _es_tesis_item(it):
    ch = it.get("chunk", {}) if isinstance(it, dict) else {}
    return bool(it.get("_es_tesis") or str(ch.get("tipo", "")).strip().lower() == "tesis")

# ---------------------------------------------------------------------------
# MONKEYPATCH: reranker_haiku simulado. Replica la rama determinista del escudo
# (search.py L2654-2677) pero INYECTA rerank_score en vez de llamar a Haiku.
# ---------------------------------------------------------------------------
def _hacer_reranker_sim(politica):
    def _sc_rrf(x):
        try:
            return float(x.get("score", 0.0) or 0.0)
        except (TypeError, ValueError):
            return 0.0
    def _cid(x):
        return str(x.get("chunk", {}).get("id", ""))

    def reranker_sim(query, candidatos, top_k, api_key,
                     max_tokens=0, _max_retries=0, _silenciar_flag=False,
                     _system_prompt="", _set_determinista=False):
        if not candidatos:
            return candidatos[:top_k]
        # 1) Membresia determinista: top_k por RRF (identico a produccion L2669-2671)
        por_rrf = sorted(candidatos, key=lambda x: (-_sc_rrf(x), _cid(x)))
        set_final = por_rrf[:top_k]
        # 2) Inyectar rerank_score SIMULADO (lo que Haiku haria en prod)
        leyes = [c for c in set_final if not _es_tesis_item(c)]
        for idx, c in enumerate(set_final):
            if _es_tesis_item(c):
                # las tesis del set_final reciben score alto; da igual, tesis_reservadas
                # se reinsertan aparte con campo AUSENTE. Marcamos algo != 0 por realismo.
                c["rerank_score"] = 8.0
            else:
                if politica == "ley_cero_todo":
                    c["rerank_score"] = 0.0
                elif politica == "ley_cero_mitad":
                    # las peor-rankeadas por RRF reciben 0.0 (mitad inferior)
                    rank_ley = [x for x in set_final if not _es_tesis_item(x)]
                    pos = rank_ley.index(c)
                    c["rerank_score"] = 0.0 if pos >= len(rank_ley) // 2 else 6.0
                else:  # ley_cero_todo por defecto
                    c["rerank_score"] = 0.0
        # 3) Orden interno por rerank_score desc (identico a L2673-2674)
        set_final.sort(key=lambda x: (-float(x.get("rerank_score", 0.0) or 0.0),
                                      -_sc_rrf(x), _cid(x)))
        for i, r in enumerate(set_final):
            r["rank"] = i + 1
        return set_final
    return reranker_sim


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--politica", default="ley_cero_todo",
                    choices=["ley_cero_todo", "ley_cero_mitad"],
                    help="ley_cero_todo=Haiku puntua 0 a TODA ley (peor caso, colapso puro). "
                         "ley_cero_mitad=solo la mitad inferior por RRF recibe 0.")
    ap.add_argument("--simular-fix", action="store_true",
                    help="Ademas de simular scores, aplica el FIX #27 EN MEMORIA "
                         "(gatea el filtro L3984 a not _es_escudo via monkeypatch de "
                         "_es_tesis_reserv). Demuestra a $0 que la ley sobrevive. NO toca search.py.")
    args = ap.parse_args()

    orig = search.reranker_haiku
    search.reranker_haiku = _hacer_reranker_sim(args.politica)

    fix_orig = None
    if args.simular_fix:
        # El filtro L3984 vive dentro de buscar(); no es una funcion aislada que
        # podamos parchear directamente. Truco $0 sin tocar search.py: hacemos que
        # los chunks-ley del set_final SOBREVIVAN marcandolos con el mismo mecanismo
        # que ya exime a los inyectados (rerank_score AUSENTE). Es decir, simulamos
        # el efecto del gate `_es_escudo or ...`: en escudo la ley no se puntua 0.
        # Reemplazamos el reranker_sim por una version que, con el fix activo, deja
        # el rerank_score AUSENTE en la ley (equivalente exacto a que el filtro no
        # muerda en escudo) manteniendo el ORDEN determinista del escudo.
        def _hacer_reranker_sim_fix(politica):
            base = _hacer_reranker_sim(politica)
            def reranker_sim_fix(query, candidatos, top_k, api_key, **kw):
                res = base(query, candidatos, top_k, api_key, **kw)
                for c in res:
                    if not _es_tesis_item(c):
                        c.pop("rerank_score", None)  # AUSENTE -> sobrevive al filtro L3987
                return res
            return reranker_sim_fix
        search.reranker_haiku = _hacer_reranker_sim_fix(args.politica)

    _modo = "CON FIX #27 (gate escudo simulado)" if args.simular_fix else "SIN fix (colapso de prod)"
    print(f"### PROBE SIM rerank_score — politica={args.politica} — {_modo} — $0 ###")
    print("Reproduce el filtro L3984 CON scores simulados (lo que la bateria $0 no ve).\n")
    try:
        for rama, q in CASOS:
            chunks, meta = search.buscar_con_evaluacion(
                q, top_k=8, filtro_ciudad=rama, api_key="")
            n = len(chunks)
            n_tes = sum(1 for c in chunks if _es_tesis_item(c))
            n_ley = n - n_tes
            estado = "COLAPSO (declina)" if n_ley == 0 else ("mutilado" if n_ley < 4 else "sano")
            print(f"[{rama}] {q[:58]}")
            print(f"   chunks al generador: {n}  ->  ley={n_ley}  tesis={n_tes}   [{estado}]")
            for c in chunks:
                ch = c.get("chunk", {}) if isinstance(c, dict) else {}
                tipo = "TESIS" if _es_tesis_item(c) else "ley  "
                rs = c.get("rerank_score", "<AUSENTE>")
                print(f"     - {tipo} {str(ch.get('documento','?'))[:34]:34} art={ch.get('articulo','?')}  rs={rs!r}")
            print()
    finally:
        search.reranker_haiku = orig

    print("INTERPRETACION:")
    print("  Si ves ley=0 tesis=2 aqui, REPRODUJISTE el colapso de produccion a $0.")
    print("  Tras aplicar el fix #27 (gatear filtro L3984 a `not _es_escudo`), re-correr")
    print("  este probe DEBE dar ley>=4 (la ley sobrevive aunque Haiku le ponga 0).")


if __name__ == "__main__":
    main()
