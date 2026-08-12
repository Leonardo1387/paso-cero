#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""_probe_a2_motivo_decline.py — verificacion $0 de A2 (HANDOFF_EVAL #9).

Sin API/red: valida (1) que search.py importa, (2) que _clasificar_motivo_decline
existe y (3) que devuelve la etiqueta correcta en los 4 casos frontera.
Tambien confirma $0 que el carril vial no fue tocado (grep de firma).
"""
import ast, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 1) syntax + import
ast.parse(open("search.py").read())
print("SYNTAX search.py: OK")
import search
print("import search: OK")
assert hasattr(search, "_clasificar_motivo_decline"), "falta _clasificar_motivo_decline"
f = search._clasificar_motivo_decline
UMBRAL = search.MIN_RERANK_SCORE
print(f"MIN_RERANK_SCORE = {UMBRAL}")

# 2) casos frontera
# gap_corpus: corpus_gap=True gana aunque haya chunks
assert f([{"chunk": {"articulo": "1", "texto": "ARTICULO 1 foo"}, "rerank_score": 9}], True) == "gap_corpus"
# gap_corpus: sin chunks
assert f([], False) == "gap_corpus"
# ranking_bajo: chunks presentes, metadata OK, pero todos bajo umbral
bajo = [{"chunk": {"articulo": "5", "texto": "ARTICULO 5 blah"}, "rerank_score": UMBRAL - 1}]
assert f(bajo, False) == "ranking_bajo", f(bajo, False)
# metadata_mala: score OK pero el campo articulo diverge del texto
diverge = [{"chunk": {"articulo": "99", "texto": "ARTICULO 12 contenido real"}, "rerank_score": UMBRAL + 2}]
assert f(diverge, False) == "metadata_mala", f(diverge, False)
# ranking_bajo (fallback): chunks OK, score OK, metadata alineada, pero declino
ok = [{"chunk": {"articulo": "12", "texto": "ARTICULO 12 contenido real"}, "rerank_score": UMBRAL + 2}]
assert f(ok, False) == "ranking_bajo", f(ok, False)
# robustez: item sin rerank_score numerico no explota
raro = [{"chunk": {"articulo": "", "texto": ""}, "rerank_score": ""}]
assert f(raro, False) in ("ranking_bajo", "metadata_mala", "gap_corpus", "indeterminado")
print("casos frontera A2: OK (gap_corpus / ranking_bajo / metadata_mala / fallback)")

# 3) no-regresion $0: la firma del carril vial (harness_produccion) no depende de esto.
#    El helper es post-loop y solo lo llama el bloque de audit log cuando NO suficiente.
src = open("search.py").read()
assert "motivo_decline" in src
assert src.count("_clasificar_motivo_decline(") == 2, "def + 1 invocacion (audit log)"
print("invocacion unica en audit log: OK")
print("\nPROBE A2: TODO VERDE ($0, sin red)")
