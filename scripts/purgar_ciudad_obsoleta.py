#!/usr/bin/env python3
"""
purgar_ciudad_obsoleta.py — Borrado QUIRURGICO ($0, sin Anthropic, SIN re-embeddings).

OBJETIVO: eliminar del indice legacy (07-index/embeddings/) los chunks etiquetados
'CIUDAD DE MEXICO' (lote OBSOLETO del 23-may, chunking 'articulo', HOY inalcanzable por
el alias de search.py:2113), conservando intactos los 598 chunks 'CDMX' (lote nuevo del
1-jun, chunking 'structure_aware', el que la app SI usa).

SEGURIDAD (por que NO puede romper CDMX):
  - FAISS esta alineado 1:1 con metadata por posicion (verificado: 876==876).
  - NO se re-embebe nada: los vectores de los 598 que se quedan se EXTRAEN del FAISS
    actual con index.reconstruct(i) -> son los MISMOS bytes que hoy. Imposible que el
    comportamiento de CDMX cambie.
  - Backup automatico de metadata.json + faiss_index.bin + index_info.json antes de tocar.
  - Auto-verificacion: aborta y NO escribe si algun vector conservado no es byte-identico.

USO ($0):  cd ~/code/paso-cero && ./venv/bin/python scripts/purgar_ciudad_obsoleta.py
  (dry-run por defecto; muestra que haria sin escribir)
USO real:  ./venv/bin/python scripts/purgar_ciudad_obsoleta.py --aplicar
"""
import os, sys, json, shutil, datetime
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import faiss
import search as S

ETIQUETA_OBSOLETA = "CIUDAD DE MEXICO"
ETIQUETA_BUENA    = "CDMX"
APLICAR = "--aplicar" in sys.argv

META = S.META_JSON
FBIN = S.FAISS_BIN
INFO = S.INFO_JSON

def main():
    # --- Cargar estado actual ---
    registros = json.load(open(META, encoding="utf-8"))
    index = faiss.read_index(str(FBIN))
    n = len(registros)
    print(f"[ESTADO] metadata={n} chunks | FAISS.ntotal={index.ntotal}")
    if index.ntotal != n:
        print("[ABORTA] FAISS y metadata NO estan alineados 1:1. No es seguro continuar.")
        return 1

    # --- Particionar por posicion (conserva orden relativo) ---
    keep_pos, drop_pos = [], []
    for i, r in enumerate(registros):
        c = r.get("ciudad", "").strip().upper()
        if c == ETIQUETA_OBSOLETA:
            drop_pos.append(i)
        else:
            keep_pos.append(i)
    print(f"[PLAN] conservar={len(keep_pos)} | eliminar('{ETIQUETA_OBSOLETA}')={len(drop_pos)}")
    if not drop_pos:
        print("[NADA QUE HACER] No hay chunks con esa etiqueta. Sin cambios.")
        return 0
    # sanity: lo que se queda no debe contener la etiqueta obsoleta
    ciudades_keep = sorted({registros[i].get("ciudad","").strip().upper() for i in keep_pos})
    print(f"[PLAN] etiquetas que quedan: {ciudades_keep}")

    # --- Extraer vectores EXACTOS (sin re-embeddings) ---
    dim = index.d
    vec_keep = np.zeros((len(keep_pos), dim), dtype="float32")
    for j, i in enumerate(keep_pos):
        vec_keep[j] = index.reconstruct(int(i))
    meta_keep = [registros[i] for i in keep_pos]

    # --- Auto-verificacion byte-identica ANTES de escribir ---
    # Reconstruimos un indice nuevo en memoria y confirmamos que cada vector conservado
    # coincide EXACTAMENTE con el original en su posicion vieja.
    new_index = faiss.IndexFlatIP(dim)
    new_index.add(vec_keep)
    ok = True
    for j, i in enumerate(keep_pos):
        a = index.reconstruct(int(i))
        b = new_index.reconstruct(int(j))
        if not np.array_equal(a, b):
            ok = False
            print(f"[VERIFICA] MISMATCH en keep_pos[{j}] (pos vieja {i}) -> ABORTA")
            break
    if not ok:
        print("[ABORTA] verificacion byte-identica fallo. No se escribio nada.")
        return 1
    print(f"[VERIFICA] OK: {len(keep_pos)} vectores conservados son byte-identicos a los originales.")

    if not APLICAR:
        print("\n[DRY-RUN] No se escribio nada. Re-ejecuta con --aplicar para confirmar.")
        return 0

    # --- Backup antes de tocar disco ---
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bdir = META.parent / f"_backup_purga_{ts}"
    bdir.mkdir(parents=True, exist_ok=True)
    for p in (META, FBIN, INFO):
        if p.exists():
            shutil.copy2(p, bdir / p.name)
    print(f"[BACKUP] copiado a {bdir}")

    # --- Escribir indice y metadata nuevos ---
    faiss.write_index(new_index, str(FBIN))
    with open(META, "w", encoding="utf-8") as f:
        json.dump(meta_keep, f, ensure_ascii=False, indent=2)
    # info_json: actualizar total + ciudades
    try:
        info = json.load(open(INFO, encoding="utf-8"))
    except Exception:
        info = {}
    info["total_vectores"] = new_index.ntotal
    info["ciudades"] = sorted({r.get("ciudad","") for r in meta_keep})
    with open(INFO, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print(f"[ESCRITO] metadata={len(meta_keep)} | FAISS.ntotal={new_index.ntotal} | info.ciudades={info['ciudades']}")

    # --- Verificacion final releyendo de disco ---
    reg2 = json.load(open(META, encoding="utf-8"))
    idx2 = faiss.read_index(str(FBIN))
    ciud2 = S.listar_ciudades()
    print(f"[FINAL] disco -> metadata={len(reg2)} | FAISS={idx2.ntotal} | listar_ciudades()={ciud2}")
    assert len(reg2) == len(meta_keep) == idx2.ntotal, "desalineado tras escribir"
    assert ETIQUETA_OBSOLETA not in ciud2, "la etiqueta obsoleta sigue presente"
    print("[FINAL] OK. Purga completada de forma segura.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
