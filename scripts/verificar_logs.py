#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verificar_logs.py — ETAPA 2 (Modo A: revision humana asistida, $0, sin LLM)
============================================================================
Toma el documento auditable (data/logs_consultas/consultas_AAAA-MM-DD.jsonl que
escribe logger_consultas.py en la Etapa 1) y produce, por cada consulta, un
REPORTE Markdown legible para que un humano juzgue si la respuesta fue FIEL al
reglamento — SIN gastar un centavo de LLM.

POR QUE MODO A PRIMERO
  El handoff #14 manda empezar por el Modo A ($0). El juez-LLM (Modo B, Haiku)
  es opcional y se agrega despues PIDIENDO OK explicito porque gasta. Este script
  hace SOLO el Modo A: junta la pregunta + la respuesta del sistema + las FUENTES
  citadas + el TEXTO REAL de esos articulos traido del corpus correcto, para que
  el humano lea lado a lado y marque veredicto.

DE DONDE SACA EL "TEXTO REAL" DEL ARTICULO  (clave de la Etapa 2)
  Cada linea del log trae `reglamento_id` (CDMX | CARRETERAS-FEDERAL): la
  jurisdiccion que ELIGIO el usuario. Con eso pedimos a router.ciudades
  .paths_ciudad(reglamento_id)["metadata"] el corpus correcto y abrimos su
  metadata.json (lista de chunks {id, articulo, texto, ciudad, ...}).
  Resolvemos el texto real por DOS caminos complementarios:
    1) por chunks_ids: los chunks EXACTOS que el pipeline recupero (ground truth
       de "que vio el generador").
    2) por articulo citado: para cada "Art. N" en fuentes_citadas, traemos TODOS
       los chunks de ese articulo del corpus elegido (asi el humano ve el texto
       del articulo aunque el chunk citado no haya entrado al top-K).
  Tambien cargamos el corpus del anexo federal (CARRETERAS-FEDERAL-AEROPUERTO)
  cuando aparece en reglamento_fuentes, porque el augmentador Uber/aeropuerto
  inyecta chunks de esa coleccion (familia FEDERAL, NO es cruce).

SUBCOMANDOS
  reporte [--dia AAAA-MM-DD]
      Genera data/logs_consultas/REVISION_AAAA-MM-DD.md (legible) y un indice de
      veredictos pendientes. $0. No toca el JSONL.
  veredicto --dia AAAA-MM-DD --id <ID> --fallo correcta|incorrecta|dudosa
            [--nota "..."]
      Escribe veredicto/veredicto_nota/verificado_ts EN EL JSONL para esa linea
      (match por campo `id`). Reescribe el archivo de forma atomica. $0.
      (Se llama --fallo y no --veredicto solo para no chocar con el nombre del
      subcomando; el valor que recibe es el veredicto.)
  resumen [--dia AAAA-MM-DD]
      Imprime el resumen del dia (reusa logger_consultas.resumen). $0.

GARANTIAS
  - $0: solo I/O local + lectura de los metadata.json. NUNCA llama al LLM.
  - No toca el cerebro ni el pipeline. Solo LEE el log y los corpus, y (en el
    subcomando veredicto) ESCRIBE los 3 campos de veredicto en el JSONL.
  - Degradacion segura: si un corpus o id no se encuentra, lo deja anotado en el
    reporte ("(no encontrado)") y sigue; nunca aborta por un dato faltante.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
_LOG_DIR = _BASE / "data" / "logs_consultas"

# Permite importar router.ciudades (resolver de rutas por ciudad) y
# logger_consultas (para el subcomando resumen). $0, solo import local.
if str(_BASE) not in sys.path:
    sys.path.insert(0, str(_BASE))

try:
    from router import ciudades as _ciudades
except Exception:
    _ciudades = None

# Citas tipo "Art. 30", "Articulo 67", "Art.9 Frac. VII" -> numero de articulo.
_RE_ART_NUM = re.compile(r"[Aa]rt(?:[íi]culo)?\.?\s*(\d+)")


# ---------------------------------------------------------------------------
# Carga de corpus (cacheada en proceso). Devuelve indices por id y por articulo.
# ---------------------------------------------------------------------------
_CORPUS_CACHE: dict[str, dict] = {}


def _ruta_metadata(reglamento_id: str) -> Path | None:
    """Ruta del metadata.json del corpus de un reglamento_id, via router.ciudades
    si esta disponible; si no, cae a las rutas conocidas en disco."""
    rid = (reglamento_id or "").strip().upper() or "CDMX"
    if _ciudades is not None:
        try:
            return Path(str(_ciudades.paths_ciudad(rid)["metadata"]))
        except Exception:
            pass
    # Fallback deterministico al layout conocido (sin depender del router).
    if rid == "CDMX":
        return _BASE / "07-index" / "embeddings" / "metadata.json"
    return _BASE / "07-index" / rid / "metadata.json"


def _cargar_corpus(reglamento_id: str) -> dict:
    """Carga (y cachea) el corpus de un reglamento. Devuelve:
        {"ruta": str, "existe": bool,
         "por_id": {id: chunk}, "por_articulo": {"N": [chunk, ...]}}
    chunk = dict con al menos id, articulo, fraccion, texto, ciudad."""
    rid = (reglamento_id or "").strip().upper() or "CDMX"
    if rid in _CORPUS_CACHE:
        return _CORPUS_CACHE[rid]

    ruta = _ruta_metadata(rid)
    info = {"ruta": str(ruta) if ruta else "", "existe": False,
            "por_id": {}, "por_articulo": {}}
    try:
        if ruta and ruta.exists():
            info["existe"] = True
            data = json.load(open(ruta, encoding="utf-8"))
            chunks = data if isinstance(data, list) else data.get("chunks", [])
            for ch in chunks:
                if not isinstance(ch, dict):
                    continue
                cid = str(ch.get("id", "")).strip()
                if cid:
                    info["por_id"][cid] = ch
                art = str(ch.get("articulo", "")).strip()
                if art:
                    info["por_articulo"].setdefault(art, []).append(ch)
    except Exception:
        pass  # degradacion segura: corpus vacio
    _CORPUS_CACHE[rid] = info
    return info


def _corpus_relevantes(registro: dict) -> list[str]:
    """Reglamentos cuyo corpus hay que abrir para esta consulta: el elegido +
    los que aparezcan en reglamento_fuentes (p.ej. anexo federal Uber)."""
    ids = []
    rid = (registro.get("reglamento_id") or registro.get("ciudad") or "CDMX").strip().upper()
    if rid:
        ids.append(rid)
    for f in (registro.get("reglamento_fuentes") or []):
        bruto = f.get("clave") if isinstance(f, dict) else f
        clave = str(bruto or "").strip().upper()
        if clave and clave not in ids:
            ids.append(clave)
    return ids


def _texto_chunk(ch: dict) -> tuple[str, str]:
    """Etiqueta legible (Art. N Frac. Y) y texto del chunk para el reporte."""
    t = (ch.get("texto") or "").strip()
    art = str(ch.get("articulo", "")).strip()
    frac = str(ch.get("fraccion", "")).strip()
    etq = f"Art. {art}" + (f" Frac. {frac}" if frac else "")
    return etq, t


def _num_articulos_citados(fuentes_citadas: list[str]) -> list[str]:
    """De ['Art.68', 'Art. 9 Frac. VII'] saca ['68','9'] sin duplicar, en orden."""
    out, seen = [], set()
    for f in (fuentes_citadas or []):
        m = _RE_ART_NUM.search(str(f))
        if m:
            n = m.group(1)
            if n not in seen:
                seen.add(n)
                out.append(n)
    return out


# ---------------------------------------------------------------------------
# Subcomando: reporte
# ---------------------------------------------------------------------------
def _ruta_jsonl(dia: str) -> Path:
    return _LOG_DIR / f"consultas_{dia}.jsonl"


def _leer_registros(dia: str) -> list[dict]:
    ruta = _ruta_jsonl(dia)
    out = []
    if not ruta.exists():
        return out
    with ruta.open(encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                out.append(json.loads(ln))
            except Exception:
                continue
    return out


def cmd_reporte(dia: str) -> int:
    registros = _leer_registros(dia)
    ruta_jsonl = _ruta_jsonl(dia)
    if not registros:
        print(f"[AVISO] No hay registros en {ruta_jsonl}")
        return 1

    out = []
    A = out.append
    A(f"# REVISION de consultas — {dia}\n")
    A(f"Fuente: `{ruta_jsonl}`  ·  {len(registros)} consulta(s)  ·  Modo A ($0, sin LLM)\n")
    A("> Lee cada consulta junto al TEXTO REAL de los articulos del reglamento "
      "elegido y marca el veredicto con:\n>\n"
      "> ```\n> python scripts/verificar_logs.py veredicto --dia "
      f"{dia} --id <ID> --fallo correcta|incorrecta|dudosa --nota \"...\"\n> ```\n")
    A("\n---\n")

    pendientes = []
    for i, r in enumerate(registros, 1):
        rid = r.get("id", "?")
        if not r.get("veredicto"):
            pendientes.append(rid)
        bloqueado = r.get("bloqueado")
        guardrail = r.get("guardrail")
        estado = "🔴 BLOQUEADA/GUARDRAIL" if (bloqueado or guardrail) else "🟢 respondida"
        ver = r.get("veredicto") or "— (pendiente)"

        A(f"\n## {i}. [{rid}] {estado}  ·  veredicto: {ver}\n")
        A(f"- **Reglamento elegido:** {r.get('reglamento','?')} "
          f"(`{r.get('reglamento_id','?')}`, familia {r.get('reglamento_familia','?')})")
        # ground truth de corpus realmente usados
        fuentes = r.get("reglamento_fuentes") or []
        if fuentes:
            etqs = ", ".join(f"{f.get('clave')}({f.get('familia')})"
                             if isinstance(f, dict) else str(f) for f in fuentes)
            A(f"- **Corpus REAL de los chunks:** {etqs}")
        A(f"- **Vía:** {r.get('via','?')}  ·  **cache_hit:** {r.get('cache_hit')}  "
          f"·  **iteraciones:** {r.get('iteraciones')}  ·  **costo_usd:** {r.get('costo_usd')}")
        A(f"\n**Pregunta:**\n\n> {r.get('query','').strip()}\n")
        A(f"\n**Respuesta del sistema:**\n\n```\n{(r.get('respuesta','') or '').strip()}\n```\n")

        citadas = r.get("fuentes_citadas") or []
        A(f"\n**Fuentes citadas en la respuesta:** "
          f"{', '.join(citadas) if citadas else '(ninguna)'}\n")

        # Cargar corpus relevantes una sola vez por consulta.
        corpus = {cid: _cargar_corpus(cid) for cid in _corpus_relevantes(r)}

        # (1) TEXTO REAL de los articulos CITADOS, traido del corpus elegido.
        nums = _num_articulos_citados(citadas)
        if nums:
            A("\n**Texto real de los artículos CITADOS (del corpus elegido):**\n")
            rid_eleg = (r.get("reglamento_id") or r.get("ciudad") or "CDMX").strip().upper()
            info = corpus.get(rid_eleg) or _cargar_corpus(rid_eleg)
            if not info.get("existe"):
                A(f"- _(corpus `{rid_eleg}` no encontrado en {info.get('ruta')})_\n")
            for n in nums:
                chs = info["por_articulo"].get(n, [])
                if not chs:
                    # buscar en los corpus auxiliares (anexo federal)
                    enc = False
                    for cid, ci in corpus.items():
                        if cid == rid_eleg:
                            continue
                        chs2 = ci["por_articulo"].get(n, [])
                        if chs2:
                            A(f"\n- _Art. {n}_ no está en `{rid_eleg}`; "
                              f"aparece en `{cid}`:")
                            for ch in chs2:
                                etq, t = _texto_chunk(ch)
                                A(f"  - **{etq}** ({cid}):\n\n    > " +
                                  t.replace("\n", "\n    > ") + "\n")
                            enc = True
                    if not enc:
                        A(f"\n- _Art. {n}_: (no encontrado en los corpus relevantes)")
                    continue
                for ch in chs:
                    etq, t = _texto_chunk(ch)
                    A(f"\n- **{etq}**:\n\n  > " + t.replace("\n", "\n  > ") + "\n")

        # (2) TEXTO REAL de los CHUNKS EXACTOS que vio el generador (top recuperado).
        chunks_ids = r.get("chunks_ids") or []
        if chunks_ids:
            A(f"\n<details><summary>Chunks EXACTOS recuperados "
              f"({len(chunks_ids)}) — lo que vio el generador</summary>\n")
            for cid in chunks_ids:
                ch = None
                origen = None
                for ckey, ci in corpus.items():
                    if cid in ci["por_id"]:
                        ch = ci["por_id"][cid]
                        origen = ckey
                        break
                if ch is None:
                    A(f"\n- `{cid[:8]}…` (no encontrado en los corpus relevantes)")
                    continue
                etq, t = _texto_chunk(ch)
                frag = t if len(t) <= 600 else t[:600] + " […]"
                A(f"\n- `{cid[:8]}…` · **{etq}** ({origen}):\n\n  > " +
                  frag.replace("\n", "\n  > "))
            A("\n</details>\n")

        A("\n---\n")

    # Pie con el indice de pendientes y los comandos exactos para marcar.
    A("\n## Pendientes de veredicto\n")
    if pendientes:
        A(f"{len(pendientes)} de {len(registros)} sin veredicto:\n")
        for pid in pendientes:
            A(f"- `{pid}`  →  "
              f"`python scripts/verificar_logs.py veredicto --dia {dia} "
              f"--id {pid} --fallo correcta|incorrecta|dudosa --nota \"...\"`")
    else:
        A("Ninguno. Todas las consultas tienen veredicto. ✅")

    ruta_md = _LOG_DIR / f"REVISION_{dia}.md"
    ruta_md.write_text("\n".join(out), encoding="utf-8")
    print(f"[OK] Reporte escrito: {ruta_md}")
    print(f"     Consultas: {len(registros)}  ·  pendientes de veredicto: {len(pendientes)}")
    print(f"     Ábrelo y marca cada una con el subcomando 'veredicto'.")
    return 0


# ---------------------------------------------------------------------------
# Subcomando: veredicto (escribe en el JSONL)
# ---------------------------------------------------------------------------
def cmd_veredicto(dia: str, id_: str, fallo: str, nota: str) -> int:
    ruta = _ruta_jsonl(dia)
    if not ruta.exists():
        print(f"[ERROR] No existe {ruta}")
        return 1
    fallo = fallo.strip().lower()
    if fallo not in ("correcta", "incorrecta", "dudosa"):
        print(f"[ERROR] --fallo debe ser correcta|incorrecta|dudosa (recibí '{fallo}')")
        return 1

    registros = _leer_registros(dia)
    encontrados = 0
    for r in registros:
        if r.get("id") == id_:
            r["veredicto"] = fallo
            r["veredicto_nota"] = nota or None
            r["verificado_ts"] = datetime.now().isoformat(timespec="seconds")
            encontrados += 1
    if encontrados == 0:
        print(f"[ERROR] No se encontró ninguna línea con id={id_} en {ruta}")
        print("        Usa el ID corto que aparece en el reporte (campo `id`).")
        return 1

    # Reescritura atomica (tmp + replace) para no corromper el JSONL.
    fd, tmp = tempfile.mkstemp(dir=str(_LOG_DIR), suffix=".jsonl.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for r in registros:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, ruta)
    except Exception as e:
        try:
            os.unlink(tmp)
        except Exception:
            pass
        print(f"[ERROR] No se pudo escribir el JSONL: {e}")
        return 1

    print(f"[OK] id={id_} → veredicto='{fallo}'"
          + (f"  nota='{nota}'" if nota else "")
          + (f"  ({encontrados} líneas actualizadas)" if encontrados > 1 else ""))
    return 0


# ---------------------------------------------------------------------------
# Subcomando: resumen
# ---------------------------------------------------------------------------
def cmd_resumen(dia: str) -> int:
    try:
        import logger_consultas
        print(json.dumps(logger_consultas.resumen(dia), ensure_ascii=False, indent=2))
        return 0
    except Exception as e:
        print(f"[ERROR] No se pudo calcular el resumen: {e}")
        return 1


# ---------------------------------------------------------------------------
def main(argv=None) -> int:
    hoy = f"{datetime.now():%Y-%m-%d}"
    p = argparse.ArgumentParser(
        prog="verificar_logs.py",
        description="ETAPA 2 Modo A ($0): audita el log de consultas contra el "
                    "texto real de los reglamentos.")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("reporte", help="Genera REVISION_AAAA-MM-DD.md ($0).")
    pr.add_argument("--dia", default=hoy)

    pv = sub.add_parser("veredicto", help="Escribe el veredicto de una consulta en el JSONL ($0).")
    pv.add_argument("--dia", default=hoy)
    pv.add_argument("--id", required=True, dest="id_")
    pv.add_argument("--fallo", required=True, help="correcta|incorrecta|dudosa")
    pv.add_argument("--nota", default="")

    ps = sub.add_parser("resumen", help="Imprime el resumen del día ($0).")
    ps.add_argument("--dia", default=hoy)

    args = p.parse_args(argv)
    if args.cmd == "reporte":
        return cmd_reporte(args.dia)
    if args.cmd == "veredicto":
        return cmd_veredicto(args.dia, args.id_, args.fallo, args.nota)
    if args.cmd == "resumen":
        return cmd_resumen(args.dia)
    p.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
