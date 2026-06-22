"""
promover_verificadas.py - ETAPA 3 del Modo Pruebas (promocion de veredictos). $0.
================================================================================
Lee el JSONL auditable de un dia (data/logs_consultas/consultas_AAAA-MM-DD.jsonl)
ya VERIFICADO en la Etapa 2 (cada linea con veredicto correcta|incorrecta|dudosa)
y ejecuta la promocion:

  * veredicto == "correcta"   -> se INSERTA en el cache persistente (cache_db.guardar).
                                 Asi, al reactivar CACHE_MODO=on, esa misma consulta
                                 sera Cache HIT instantaneo y $0 (sin tocar el LLM).
  * veredicto == "incorrecta" -> se VUELCA a data/logs_consultas/FALLAS_CEREBRO.md
                                 (query, respuesta defectuosa, sintoma/fuente correcta
                                 esperada de la nota, chunks recuperados). Material de
                                 arranque para casos GOLD del harness y el fix del cerebro.
  * veredicto == "dudosa"/null -> se reporta y se omite (no se promueve ni se vuelca).

POR QUE chunks=[] EN LA PROMOCION (no es un atajo, es lo correcto)
  El JSONL solo guarda chunks_ids, no el objeto chunk completo ni meta/uso/mp3. Pero
  cache_db.inicializar() YA carga las entradas desde SQLite con chunks=[] tras cada
  reinicio del proceso (los chunks NO se persisten: solo sirven para el display de la
  misma sesion). La app tolera chunks=[] en un HIT por diseno. Reconstruir chunks por
  id del corpus seria trabajo fragil e innecesario. Reproducimos EXACTAMENTE el estado
  que tendria una entrada cargada de disco -> consistencia total con produccion.

META / USO RECONSTRUIDOS (minimo que consume el camino HIT en api.py/app.py)
  - _confianza(meta) lee confianza_score/score_final: ausente -> confianza None (valido).
  - meta["iteraciones"] -> del JSONL si esta, si no 1.
  - uso["guardrail_interceptado"] -> False (una respuesta CORRECTA paso el blindaje).
  - costo_usd 0.0, cache_hit False. Se marca verificado_humano=True + traza de origen.

MP3
  El JSONL no guarda la ruta del MP3, asi que mp3_path=None. En el camino HIT, api.py
  regenera el audio bajo demanda si falta (requiere OPENAI_API_KEY). None es seguro.

GARANTIAS
  - $0 Anthropic: solo I/O local + (en autoverificacion) el embedding LOCAL
    paraphrase-multilingual-MiniLM (CPU). NUNCA llama Haiku/Sonnet.
  - Idempotente: la promocion usa INSERT OR REPLACE (hash ciudad|query) -> correr 2x no
    duplica. FALLAS_CEREBRO.md se ancla por id (<!-- falla-id:XXXX -->) -> no re-vuelca.
  - Reversible: el cache promovido se puede purgar con cache_db.purgar_version(REG_VERSION).
  - --dry-run: muestra el plan sin escribir nada (no importa search, no carga modelos).

USO
  python scripts/promover_verificadas.py --dia 2026-06-20            # ejecuta de verdad
  python scripts/promover_verificadas.py --dia 2026-06-20 --dry-run  # solo plan, $0, rapido
  python scripts/promover_verificadas.py                              # --dia = hoy
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent   # raiz del proyecto (paso-cero/)
if str(_BASE) not in sys.path:
    sys.path.insert(0, str(_BASE))

_LOG_DIR = _BASE / "data" / "logs_consultas"
_FALLAS_MD = _LOG_DIR / "FALLAS_CEREBRO.md"

_VEREDICTOS_VALIDOS = {"correcta", "incorrecta", "dudosa"}


# ---------------------------------------------------------------------------
# Lectura del JSONL del dia
# ---------------------------------------------------------------------------
def _leer_jsonl(dia: str) -> list:
    ruta = _LOG_DIR / f"consultas_{dia}.jsonl"
    if not ruta.exists():
        print(f"[ERROR] No existe el log del dia: {ruta}")
        sys.exit(2)
    registros = []
    with ruta.open(encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                registros.append(json.loads(ln))
            except Exception as e:
                print(f"[WARN] linea no parseable, se omite: {e}")
    return registros


# ---------------------------------------------------------------------------
# FALLAS_CEREBRO.md  (incorrectas) — append idempotente por id
# ---------------------------------------------------------------------------
def _ids_ya_en_fallas() -> set:
    if not _FALLAS_MD.exists():
        return set()
    ids = set()
    for ln in _FALLAS_MD.read_text(encoding="utf-8").splitlines():
        marca = "<!-- falla-id:"
        if marca in ln:
            ids.add(ln.split(marca, 1)[1].split("-->", 1)[0].strip())
    return ids


def _bloque_falla(r: dict, dia: str) -> str:
    resp = (r.get("respuesta") or "").strip()
    resp_corta = resp if len(resp) <= 1200 else resp[:1200] + " […]"
    resp_md = "\n".join("  > " + l for l in resp_corta.splitlines()) or "  > (vacia)"
    chunks = r.get("chunks_ids") or []
    chunks_str = ", ".join(chunks[:12]) + (" …" if len(chunks) > 12 else "")
    return (
        f"\n## [{r.get('id')}] {r.get('reglamento_id')} — {dia}\n"
        f"<!-- falla-id:{r.get('id')} -->\n"
        f"- Fecha consulta: {r.get('ts')}\n"
        f"- Reglamento: {r.get('reglamento')} (familia {r.get('reglamento_familia')})\n"
        f"- Query: \"{r.get('query')}\"\n"
        f"- Veredicto: **incorrecta**\n"
        f"- Sintoma / fuente correcta esperada (nota del verificador):\n"
        f"  {r.get('veredicto_nota') or '(sin nota)'}\n"
        f"- Fuentes citadas por la respuesta defectuosa: {r.get('fuentes_citadas') or '[]'}\n"
        f"- Respuesta defectuosa (recortada):\n{resp_md}\n"
        f"- chunks_ids recuperados: {chunks_str or '(ninguno)'}\n"
        f"- Candidato a caso GOLD del harness: **SI**\n"
    )


def _volcar_fallas(incorrectas: list, dia: str, dry: bool) -> dict:
    ya = _ids_ya_en_fallas()
    nuevos = [r for r in incorrectas if r.get("id") not in ya]
    repetidos = [r for r in incorrectas if r.get("id") in ya]
    if dry:
        for r in nuevos:
            print(f"    [DRY] FALLAS_CEREBRO.md += {r.get('id')}  ({r.get('reglamento_id')})")
        for r in repetidos:
            print(f"    [DRY] FALLAS_CEREBRO.md ya tiene {r.get('id')} (se omitiria)")
        return {"agregadas": len(nuevos), "omitidas": len(repetidos)}

    if nuevos:
        _LOG_DIR.mkdir(parents=True, exist_ok=True)
        cabecera = ""
        if not _FALLAS_MD.exists():
            cabecera = (
                "# FALLAS_CEREBRO — respuestas INCORRECTAS detectadas en Etapa 2\n\n"
                "Material de arranque para casos GOLD del harness y para los fixes del\n"
                "cerebro (guardrail / Capa A / generacion). NO se promueven al cache.\n"
                "Append idempotente por id (ancla `<!-- falla-id:XXXX -->`).\n"
            )
        with _FALLAS_MD.open("a", encoding="utf-8") as f:
            if cabecera:
                f.write(cabecera)
            for r in nuevos:
                f.write(_bloque_falla(r, dia))
                print(f"    [OK ] FALLAS_CEREBRO.md += {r.get('id')}  ({r.get('reglamento_id')})")
    for r in repetidos:
        print(f"    [skip] {r.get('id')} ya estaba en FALLAS_CEREBRO.md")
    return {"agregadas": len(nuevos), "omitidas": len(repetidos)}


# ---------------------------------------------------------------------------
# Promocion a cache (correctas) + autoverificacion de Cache HIT ($0, local)
# ---------------------------------------------------------------------------
def _meta_uso_para(r: dict) -> tuple:
    meta = {
        "iteraciones": r.get("iteraciones") if r.get("iteraciones") is not None else 1,
        "ciudad": r.get("reglamento_id"),
        "verificado_humano": True,
        "promovido_de": {
            "id": r.get("id"),
            "ts_consulta": r.get("ts"),
            "veredicto_nota": r.get("veredicto_nota"),
        },
    }
    # Caveat explicito para la respuesta de Uber/aeropuerto (parte interesada).
    nota = (r.get("veredicto_nota") or "").lower()
    if "uber" in nota or "aeropuerto" in (r.get("query") or "").lower():
        meta["caveat"] = ("fiel al corpus AEROPUERTO (documento de defensa de Uber, "
                          "parte interesada); NO equivale a dictamen legal imparcial")
    uso = {
        "guardrail_interceptado": False,
        "costo_usd": 0.0,
        "cache_hit": False,
        "modelo": r.get("modelo"),
        "promovido": True,
    }
    return meta, uso


def _promover_y_verificar(correctas: list, dry: bool) -> dict:
    if dry:
        for r in correctas:
            print(f"    [DRY] cache += {r.get('id')}  ciudad={r.get('reglamento_id')}  "
                  f"query=\"{(r.get('query') or '')[:60]}…\"")
        return {"promovidas": len(correctas), "hits_ok": 0, "hits_fail": 0, "verificado": False}

    # Import perezoso: solo aqui cargamos search/cache_db (carga el modelo de
    # embeddings local, $0 Anthropic). Si no hay correctas, ni se importa.
    print("    [..] cargando search/cache_db (embedding local, $0)…")
    import cache_db
    import search as _s

    promovidas = 0
    for r in correctas:
        meta, uso = _meta_uso_para(r)
        cache_db.guardar(
            query=r.get("query"),
            ciudad=r.get("reglamento_id"),
            chunks=[],                       # igual que cache_db.inicializar tras reinicio
            meta=meta,
            respuesta=r.get("respuesta"),
            uso=uso,
            mp3_path=None,                   # api.py regenera el audio en el HIT si falta
        )
        promovidas += 1
        print(f"    [OK ] promovida {r.get('id')}  ciudad={r.get('reglamento_id')}")

    # AUTOVERIFICACION del criterio de aceptacion: misma query identica = Cache HIT.
    # Usa el embedding LOCAL ($0). No depende de CACHE_MODO (cache_buscar mira
    # CACHE_HABILITADO=True, constante de search.py).
    print("    [..] autoverificando Cache HIT (sim>=%.2f, $0)…" % _s.CACHE_THRESHOLD)
    hits_ok = hits_fail = 0
    for r in correctas:
        hit = _s.cache_buscar(r.get("query"), r.get("reglamento_id"))
        if hit and hit.get("similitud", 0) >= _s.CACHE_THRESHOLD:
            hits_ok += 1
            print(f"    [HIT] {r.get('id')}  sim={hit['similitud']:.4f}  ✓")
        else:
            hits_fail += 1
            sim = hit.get("similitud") if hit else None
            print(f"    [MISS] {r.get('id')}  sim={sim}  ✗  (revisar)")
    return {"promovidas": promovidas, "hits_ok": hits_ok,
            "hits_fail": hits_fail, "verificado": True}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Etapa 3: promover veredictos verificados.")
    ap.add_argument("--dia", default=f"{datetime.now():%Y-%m-%d}",
                    help="Dia del log (AAAA-MM-DD). Default: hoy.")
    ap.add_argument("--dry-run", action="store_true",
                    help="Muestra el plan sin escribir nada (no importa search).")
    args = ap.parse_args()

    registros = _leer_jsonl(args.dia)
    correctas   = [r for r in registros if r.get("veredicto") == "correcta"]
    incorrectas = [r for r in registros if r.get("veredicto") == "incorrecta"]
    dudosas     = [r for r in registros if r.get("veredicto") == "dudosa"]
    pendientes  = [r for r in registros if r.get("veredicto") not in _VEREDICTOS_VALIDOS]

    print("=" * 70)
    print(f"ETAPA 3 — PROMOCION  ·  dia={args.dia}  ·  {'DRY-RUN' if args.dry_run else 'EJECUCION REAL'}")
    print("=" * 70)
    print(f"  total={len(registros)}  correctas={len(correctas)}  "
          f"incorrectas={len(incorrectas)}  dudosas={len(dudosas)}  pendientes={len(pendientes)}")
    if pendientes:
        print(f"  [AVISO] {len(pendientes)} consulta(s) SIN veredicto (no se tocan): "
              + ", ".join(r.get("id") for r in pendientes))
    if dudosas:
        print(f"  [AVISO] {len(dudosas)} dudosa(s) (no se promueven ni se vuelcan): "
              + ", ".join(r.get("id") for r in dudosas))

    print("\n-- INCORRECTAS -> FALLAS_CEREBRO.md ----------------------------------")
    fall = _volcar_fallas(incorrectas, args.dia, args.dry_run) if incorrectas else {"agregadas": 0, "omitidas": 0}
    if not incorrectas:
        print("    (ninguna)")

    print("\n-- CORRECTAS -> cache persistente ------------------------------------")
    prom = _promover_y_verificar(correctas, args.dry_run) if correctas else \
        {"promovidas": 0, "hits_ok": 0, "hits_fail": 0, "verificado": False}
    if not correctas:
        print("    (ninguna)")

    print("\n" + "=" * 70)
    print("RESUMEN")
    print("=" * 70)
    print(f"  FALLAS_CEREBRO.md : +{fall['agregadas']} nuevas, {fall['omitidas']} ya estaban")
    print(f"  Cache promovidas  : {prom['promovidas']}")
    if prom["verificado"]:
        print(f"  Cache HIT verificado: {prom['hits_ok']} OK / {prom['hits_fail']} fallidos")
    if args.dry_run:
        print("\n  (DRY-RUN: no se escribio nada. Quita --dry-run para ejecutar.)")
        return

    # Criterio de aceptacion Etapa 3
    ok = True
    if correctas and prom["hits_fail"] > 0:
        ok = False
    if incorrectas and (fall["agregadas"] + fall["omitidas"]) != len(incorrectas):
        ok = False
    print("\n  CRITERIO DE ACEPTACION ETAPA 3: " + ("CUMPLIDO ✓" if ok else "REVISAR ✗"))
    print("  (correctas -> Cache HIT con sim>=umbral; incorrectas -> en FALLAS_CEREBRO.md)")
    print("\n  Nota: el cache se escribio a disco (SQLite) independientemente de CACHE_MODO.")
    print("        Para que la APP lo use en runtime, poner CACHE_MODO=on en .env.")
    print("        Reversible: cache_db.purgar_version(REG_VERSION) limpia lo promovido.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
