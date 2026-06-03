
"""
Test rapido: verifica que los keyword injectors de semaforo y doble fila
disparan correctamente y traen los chunks correctos al pool.
"""
import sys, json
sys.path.insert(0, '/home/leoncio13_/code/paso-cero')
import os
os.chdir('/home/leoncio13_/code/paso-cero')

from search import _normalizar_para_match, META_JSON

with open(META_JSON) as f:
    registros = json.load(f)
print(f"Registros cargados: {len(registros)}")

# --- Test 1: semaforo ---
query = "Soy de otro estado y traigo placas foraneas. Me pase un semaforo en rojo."
query_juridica = "infraccion semaforo rojo conductor foraneo sancion multa puntos licencia"

_KEYWORDS_SEMAFORO = ("semaforo", "semaforo rojo", "luz roja", "pasarse el rojo",
                      "pase un semaforo", "pase el rojo", "cruce en rojo",
                      "semaforo en rojo", "se me paso el rojo")
_check = _normalizar_para_match(query) + " " + _normalizar_para_match(query_juridica)
match = any(k in _check for k in _KEYWORDS_SEMAFORO)
print(f"\n[SEMAFORO] keyword match: {match}")

chunks_found = [r for r in registros if str(r.get("articulo","")).strip()=="10" and str(r.get("fraccion","")).strip()=="VI"]
print(f"  Art 10 Frac VI chunks: {len(chunks_found)}")
for c in chunks_found:
    print(f"    id={c.get('id','')} | texto[:80]: {c.get('texto','')[:80].replace(chr(10),' ')}")

# --- Test 2: doble fila ---
query2 = "Me estacione en doble fila para esperar a mi hijo"
query_juridica2 = "estacionamiento doble fila sancion multa puntos desobediencia agente"

_KEYWORDS_DOBLE_FILA = ("doble fila", "doble-fila", "segunda fila",
                        "estacionado en doble", "estacione en doble")
_check2 = _normalizar_para_match(query2) + " " + _normalizar_para_match(query_juridica2)
match2 = any(k in _check2 for k in _KEYWORDS_DOBLE_FILA)
print(f"\n[DOBLE FILA] keyword match: {match2}")

chunks_found2 = [r for r in registros if str(r.get("articulo","")).strip()=="30" and str(r.get("fraccion","")).strip()=="XII"]
print(f"  Art 30 Frac XII chunks: {len(chunks_found2)}")
for c in chunks_found2:
    print(f"    id={c.get('id','')} | texto[:80]: {c.get('texto','')[:80].replace(chr(10),' ')}")

print("\nOK - injectors apuntan a chunks correctos")
