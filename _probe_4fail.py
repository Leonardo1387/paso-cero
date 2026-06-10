#!/usr/bin/env python
"""$0 triage de los 4 FAIL de Streamlit. Read-only: embeddings locales + FAISS +
capa determinista. NO llama API de pago. Probe 1 (recuperacion) + Probe 2 (hechos)."""
import os, json
os.environ["TQDM_DISABLE"] = "1"; os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
import sys
sys.path.insert(0, ".")
from pathlib import Path
import faiss
from sentence_transformers import SentenceTransformer
from router import verificador_caso as vc

IDX = Path("07-index/embeddings")
recs = json.load(open(IDX / "metadata.json"))
index = faiss.read_index(str(IDX / "faiss_index.bin"))
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
def art(r): return str(r.get("articulo", ""))
def frac(r): return str(r.get("fraccion", ""))

casos = {
 "ambulancia_carril_confinado": (
   "Manejo una ambulancia privada. Iba circulando por el carril confinado del Metrobus sin las luces ni la sirena encendidas porque no llevaba ningun paciente, pero un policia me detuvo. Tiene derecho a multarme si soy un vehiculo de emergencia?",
   {"11", "13"}),
 "ciclista_embestido_sin_lesion": (
   "Iba en mi bicicleta por el carril derecho y un coche particular que dio vuelta a la derecha me embistio. No hubo lesiones. El conductor se quiere ir diciendo que solo le toca una multa. Que sancion le corresponde y a donde lo deben remitir si yo lo exijo?",
   {"56", "15"}),
 "hidrante_inmovilizador_grua_10min": (
   "Me estacione frente a un hidrante. Llego transito y le puso la arana inmovilizador a mi coche. Llegue 10 minutos despues de que me infraccionaron pero ya habia una grua lista para llevarselo. Si se lo llevan al corralon tengo que pagar el arrastre y aparte la cuota por el retiro del inmovilizador?",
   {"33", "30", "67"}),
 "menor_14_monopatin_vemepe": (
   "Mi hijo de 14 anos iba manejando su monopatin electrico VEMEPE en la calle. Un policia lo paro y le dijo que le va a quitar el monopatin y mandarlo al corralon por ser menor de edad. Es cierto que el reglamento ordena corralon para los monopatines de menores?",
   {"67", "44"}),
}

print("=" * 78)
print("PROBE 1 - llega el ARTICULO DECISIVO al top-25 del generador? (recuperacion)")
print("=" * 78)
for nombre, (q, esp) in casos.items():
    qv = model.encode([q], normalize_embeddings=True).astype("float32")
    _, I = index.search(qv, 25)
    arts_top = [(art(recs[i]), frac(recs[i])) for i in I[0]]
    print(f"\n=== {nombre}")
    print("  TOP-12:", [f"{a}-{f}" if f else a for a, f in arts_top[:12]])
    for ae in sorted(esp):
        rank = next((k for k, (a, _) in enumerate(arts_top) if a == ae), None)
        flag = "OK" if (rank is not None and rank <= 7) else ("PROFUNDO" if rank is not None else "AUSENTE")
        print(f"    Art {ae:>3} decisivo -> {'rank ' + str(rank) if rank is not None else 'NO en top-25'}   [{flag}]")

print("\n" + "=" * 78)
print("PROBE 2 - dispara la RED DETERMINISTA (detectar_hechos)? (capa A)")
print("=" * 78)
for nombre, (q, esp) in casos.items():
    h = sorted(vc.detectar_hechos(q))
    g = sorted(vc.articulos_garantizados_por_hechos(q))
    print(f"\n{nombre}")
    print(f"   hechos={h}")
    print(f"   arts_forzados={g}")
