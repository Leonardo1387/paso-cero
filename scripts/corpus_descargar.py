#!/usr/bin/env python3
"""corpus_descargar.py — Descargador determinista e idempotente del corpus (E2 del handoff CORPUS §2).

Lee corpus/manifest.yaml. Descarga SOLO los registros con estado: pendiente cuya `fuente`
sea descargable por HTTP directo (diputados, url_directa). Valida cada archivo
(tamaño > MIN_KB, no es HTML de error, MIME/magic coherente), calcula sha256, y
actualiza estado -> descargado + sha256 en el manifiesto (in-place, preservando comentarios NO:
reescribe el YAML). Idempotente: no re-baja lo ya descargado salvo --forzar.

Fuentes NO-HTTP-directas (fuente: browser / dof / economia / scjn) se REPORTAN como
pendientes-manuales y NO se tocan aquí (requieren navegador; lote aparte, no bloquean el 90%).

Uso:
    venv/bin/python scripts/corpus_descargar.py                 # baja pendientes descargables
    venv/bin/python scripts/corpus_descargar.py --rama COMEX    # solo una rama
    venv/bin/python scripts/corpus_descargar.py --forzar        # re-baja aunque estén descargados
    venv/bin/python scripts/corpus_descargar.py --dry-run       # muestra qué haría, sin bajar
"""
from __future__ import annotations
import argparse, hashlib, sys, time
from pathlib import Path

import requests
import yaml

BASE = Path(__file__).resolve().parent.parent
MANIFEST = BASE / "corpus" / "manifest.yaml"
CORPUS = BASE / "corpus"
MIN_KB = 40  # un PDF de ley real pesa >>40KB; menos = página de error
UA = "Mozilla/5.0 (compatible; PasoCeroCorpusBot/1.0)"
FUENTES_HTTP = {"diputados", "url_directa"}  # descargables por GET directo
TIMEOUT = 60


def sha256_de(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(65536), b""):
            h.update(blk)
    return h.hexdigest()


def es_pdf_valido(path: Path) -> tuple[bool, str]:
    tam_kb = path.stat().st_size / 1024
    if tam_kb < MIN_KB:
        return False, f"muy chico ({tam_kb:.0f}KB < {MIN_KB}KB) — prob. página de error"
    with open(path, "rb") as f:
        cab = f.read(1024)
    low = cab.lower()
    if cab.startswith(b"%PDF"):
        return True, f"PDF ok ({tam_kb:.0f}KB)"
    if b"<html" in low or b"<!doctype html" in low:
        return False, "es HTML (página de error / redirección), no PDF"
    # .xls/.xlsx/.docx: magic OLE (D0CF) o ZIP (PK)
    if cab.startswith(b"\xd0\xcf\x11\xe0") or cab.startswith(b"PK\x03\x04"):
        return True, f"office ok ({tam_kb:.0f}KB)"
    return False, f"magic desconocido: {cab[:8]!r}"


def destino_de(reg: dict) -> Path:
    rama = reg["ramas"][0]  # rama DUEÑA = primera
    ext = reg.get("archivo", reg["documento"] + ".pdf")
    return CORPUS / rama / "raw_pdfs" / ext


def descargar_uno(reg: dict, forzar: bool, dry: bool) -> str:
    dst = destino_de(reg)
    url = reg.get("url", "")
    if not url:
        return "SIN-URL"
    if dst.exists() and not forzar:
        return "ya-existe"
    if dry:
        return f"DRY -> GET {url} -> {dst}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=TIMEOUT, allow_redirects=True)
        r.raise_for_status()
    except Exception as e:
        return f"ERROR-HTTP: {type(e).__name__}: {str(e)[:120]}"
    tmp = dst.with_suffix(dst.suffix + ".part")
    tmp.write_bytes(r.content)
    ok, motivo = es_pdf_valido(tmp)
    if not ok:
        tmp.unlink(missing_ok=True)
        return f"INVALIDO: {motivo}"
    tmp.rename(dst)
    reg["sha256"] = sha256_de(dst)
    reg["estado"] = "descargado"
    return f"OK {motivo} sha={reg['sha256'][:12]}"


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rama", default=None)
    ap.add_argument("--forzar", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    if not MANIFEST.exists():
        print(f"!!! No existe {MANIFEST} — crea el manifiesto (E1) primero.")
        sys.exit(1)

    data = yaml.safe_load(open(MANIFEST, encoding="utf-8")) or {}
    docs = data.get("documentos", [])

    bajados = errores = saltados_manual = ya = 0
    manuales = []
    print(f">>> Manifiesto: {len(docs)} documentos totales\n")
    for reg in docs:
        if args.rama and args.rama not in reg.get("ramas", []):
            continue
        if reg.get("estado") == "indexado":
            continue  # ya está en FAISS; no re-descargar
        fuente = reg.get("fuente", "diputados")
        clave = reg.get("documento", reg.get("clave", "?"))
        if fuente not in FUENTES_HTTP:
            saltados_manual += 1
            manuales.append((clave, fuente, reg.get("url", "")))
            continue
        if reg.get("estado") == "descargado" and not args.forzar:
            ya += 1
            continue
        res = descargar_uno(reg, args.forzar, args.dry_run)
        marca = "  " if res.startswith(("OK", "DRY", "ya")) else "!!"
        print(f"{marca} [{reg['ramas'][0]:11s}] {clave:45s} {res}")
        if res.startswith("OK"):
            bajados += 1
        elif res.startswith(("ERROR", "INVALIDO", "SIN")):
            errores += 1
        time.sleep(0.3)  # cortesía con el servidor

    # persistir estados/sha nuevos
    if not args.dry_run and bajados:
        yaml.safe_dump(data, open(MANIFEST, "w", encoding="utf-8"),
                       allow_unicode=True, sort_keys=False, width=120)

    print(f"\n=== RESUMEN ===")
    print(f"  descargados nuevos : {bajados}")
    print(f"  ya existían        : {ya}")
    print(f"  errores/invalidos  : {errores}")
    print(f"  fuentes manuales   : {saltados_manual} (requieren navegador, lote aparte)")
    if manuales:
        print(f"\n  --- PENDIENTES MANUALES (fuente no-HTTP-directa) ---")
        for clave, fuente, url in manuales:
            print(f"    [{fuente:9s}] {clave}  {url}")


if __name__ == "__main__":
    main(sys.argv[1:])
