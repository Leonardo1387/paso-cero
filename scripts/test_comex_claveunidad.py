import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from router.comex_catalogos import CATALOGOS as C

print("disponibles:", len(C.disponibles()))
print("c_claveunidad en lista:", "c_claveunidad" in C.disponibles())
for k in ["KGM", "H87", "E48", "XXX_NOPE"]:
    print("  ", k, "->", C.validar("c_ClaveUnidad", k))
print("descripcion KGM (esperado None/vacio):", C.descripcion("c_ClaveUnidad", "KGM"))
