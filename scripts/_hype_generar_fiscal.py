#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_hype_generar_fiscal.py — A1 HyPE piloto FISCAL (HANDOFF_EVAL #9).

Genera N preguntas coloquiales hipoteticas por chunk (las que ese chunk
responderia) e indexa pregunta->chunk_id. Capa ADITIVA: NO toca el FAISS de
articulos ni metadata.json. Salida: 07-index/FISCAL-SAT/hype_questions.jsonl.

Scope piloto: docs desplazados por RMF_2026 en F3/F8 (Ley_IVA, Reglamento_LIVA,
Ley_ISR, Reglamento_LISR). RMF (9,608 chunks) se EXCLUYE del piloto: es el doc
saturador, no el desplazado.

Modos:
  --calibrar         5 chunks, imprime costo real proyectado. NO escribe salida final.
  --generar          lote completo (pide --si para confirmar el gasto).
  --limit N          cap de chunks (test/gradual).
Reanudable: si el .jsonl existe, salta los chunk_id ya generados (checkpoint).

Modelo: claude-haiku-4-5 (mismo que search.py). Precio (ago-2026):
  input $1.00/M tok, output $5.00/M tok.
"""
import os, sys, json, argparse, time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=BASE / ".env", override=False)
except Exception:
    pass

META = BASE / "07-index" / "FISCAL-SAT" / "metadata.json"
OUT  = BASE / "07-index" / "FISCAL-SAT" / "hype_questions.jsonl"
DOCS_FOCO = {"Ley_IVA", "Reglamento_LIVA", "Ley_ISR", "Reglamento_LISR"}
DOCS_F3   = {"Ley_IVA", "Reglamento_LIVA"}  # piloto minimo prueba-concepto (677 ch, ~$0.80)
N_PREGUNTAS = 5
MODEL = "claude-haiku-4-5"
PRICE_IN  = 1.00 / 1_000_000    # $/token input
PRICE_OUT = 5.00 / 1_000_000    # $/token output

SYSTEM = (
    "Eres un experto en derecho fiscal mexicano. Dado el texto de un fragmento legal "
    "(articulo o fraccion), genera EXACTAMENTE {n} preguntas que un contribuyente, "
    "contador o abogado REAL haria en lenguaje coloquial y que ESTE fragmento responde. "
    "Cubre distintas formas de preguntar lo mismo (tramite, plazo, requisito, consecuencia). "
    "NO inventes datos que no esten en el texto. NO cites el numero de articulo en la pregunta "
    "(el usuario no lo sabe). Devuelve SOLO un JSON array de {n} strings, sin texto extra."
).format(n=N_PREGUNTAS)


def cargar_foco(limit=None, docs=None):
    docs = docs or DOCS_FOCO
    data = json.load(open(META, encoding="utf-8"))
    foco = [x for x in data if x.get("documento") in docs and x.get("texto", "").strip()]
    if limit:
        foco = foco[:limit]
    return foco


def ya_generados():
    hechos = set()
    if OUT.exists():
        for ln in open(OUT, encoding="utf-8"):
            try:
                hechos.add(json.loads(ln)["chunk_id"])
            except Exception:
                pass
    return hechos


def gen_uno(client, chunk, anthropic):
    texto = chunk.get("texto", "")[:1600]
    r = client.messages.create(
        model=MODEL, temperature=0.3, max_tokens=400,
        system=SYSTEM,
        messages=[{"role": "user", "content": texto}],
        timeout=30.0,
    )
    raw = r.content[0].text.strip()
    # parse tolerante: extraer el array JSON
    preguntas = []
    try:
        s = raw[raw.index("["): raw.rindex("]") + 1]
        preguntas = [p.strip() for p in json.loads(s) if isinstance(p, str) and p.strip()]
    except Exception:
        preguntas = [l.strip(" -*0123456789.\t") for l in raw.splitlines()
                     if len(l.strip()) > 12][:N_PREGUNTAS]
    usage = (r.usage.input_tokens, r.usage.output_tokens)
    return preguntas[:N_PREGUNTAS], usage


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--calibrar", action="store_true")
    g.add_argument("--generar", action="store_true")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--f3", action="store_true",
                    help="scope piloto minimo F3: solo Ley_IVA+Reglamento_LIVA (677 ch, ~$0.80)")
    ap.add_argument("--si", action="store_true", help="confirmar gasto en --generar")
    args = ap.parse_args()

    docs = DOCS_F3 if args.f3 else DOCS_FOCO

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("[ERROR] falta ANTHROPIC_API_KEY"); sys.exit(1)
    import anthropic
    client = anthropic.Anthropic(api_key=api_key, max_retries=2)

    if args.calibrar:
        muestra = cargar_foco(limit=5, docs=docs)
        tin = tout = 0
        t0 = time.time()
        for ch in muestra:
            preg, (i, o) = gen_uno(client, ch, anthropic)
            tin += i; tout += o
            print(f"  [{ch['id']}] {ch['documento']} -> {len(preg)} preguntas | ej: {preg[0][:70] if preg else '—'}")
        dt = time.time() - t0
        costo5 = tin * PRICE_IN + tout * PRICE_OUT
        foco_total = len(cargar_foco(docs=docs))
        proy = costo5 / len(muestra) * foco_total
        print(f"\n--- CALIBRACION (5 chunks) ---")
        print(f"tokens: in={tin} out={tout} | costo 5 chunks=${costo5:.4f} | {dt:.1f}s")
        print(f"chunks foco totales: {foco_total}")
        print(f"COSTO PROYECTADO lote completo: ${proy:.2f}")
        print(f"tiempo proyectado: ~{dt/len(muestra)*foco_total/60:.1f} min (serial)")
        return

    # --generar
    foco = cargar_foco(limit=args.limit, docs=docs)
    hechos = ya_generados()
    pend = [c for c in foco if c["id"] not in hechos]
    print(f"scope={'F3' if args.f3 else 'FOCO'} docs={sorted(docs)}")
    print(f"foco={len(foco)} ya_hechos={len(hechos)} pendientes={len(pend)}")
    if not args.si:
        print("[DRY] Falta --si para confirmar el gasto. No se genero nada.")
        return
    tin = tout = 0; n_ok = 0
    with open(OUT, "a", encoding="utf-8") as f:
        for k, ch in enumerate(pend):
            try:
                preg, (i, o) = gen_uno(client, ch, anthropic)
                tin += i; tout += o
                rec = {"chunk_id": ch["id"], "documento": ch["documento"],
                       "articulo": ch.get("articulo", ""), "preguntas": preg}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                n_ok += 1
                if (k + 1) % 25 == 0:
                    print(f"  {k+1}/{len(pend)} | costo parcial ${tin*PRICE_IN+tout*PRICE_OUT:.3f}")
            except Exception as e:
                print(f"  [skip {ch['id']}] {e}")
    print(f"\nLISTO: {n_ok} chunks -> {OUT}")
    print(f"costo real: ${tin*PRICE_IN+tout*PRICE_OUT:.3f} (in={tin} out={tout})")


if __name__ == "__main__":
    main()
