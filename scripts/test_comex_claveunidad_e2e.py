import sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.harness_comex import _caso_traslado_nacional
from router.comex_cartaporte import generar_xml

base = _caso_traslado_nacional()

def find_claveunidad(d, path=""):
    hits = []
    if isinstance(d, dict):
        for k, v in d.items():
            if k == "ClaveUnidad":
                hits.append((path, v))
            hits += find_claveunidad(v, path + "/" + k)
    elif isinstance(d, list):
        for i, v in enumerate(d):
            hits += find_claveunidad(v, path + f"[{i}]")
    return hits

print("ClaveUnidad en el caso base:", find_claveunidad(base))

# CASO A: clave valida (la del caso base) -> debe emitir, sin advertencia de 'hueco'
xmlA, repA = generar_xml(base, validar_xsd=True)
adv_hueco = [a for a in repA.get("advertencias", []) if "sin JSON" in a or "hueco" in a]
print("\n[A] valida  -> ok=%s  xml=%s  adv_hueco=%d" % (repA["ok"], xmlA is not None, len(adv_hueco)))
cu_val = [v for v in repA["validaciones"] if v["atributo"] == "ClaveUnidad"]
for v in cu_val:
    print("    validacion ClaveUnidad:", v["valor"], "ok=%s" % v["ok"], v["catalogo"], v["motivo"])

# CASO B: clave INVALIDA en la MERCANCIA (nodo Carta Porte) -> debe VETAR via catalogo
mala = copy.deepcopy(base)
mala["carta_porte"]["mercancias"]["mercancia"][0]["ClaveUnidad"] = "ZZZ_NO_EXISTE"
xmlB, repB = generar_xml(mala, validar_xsd=True)
print("\n[B] invalida -> ok=%s  xml=%s (esperado ok=False, xml=None)" % (repB["ok"], xmlB is not None))
print("    errores_catalogo:", [e for e in repB["errores_catalogo"] if "ClaveUnidad" in e])

ok = (repA["ok"] and xmlA is not None and len(adv_hueco) == 0
      and (not repB["ok"]) and xmlB is None
      and any("ClaveUnidad" in e for e in repB["errores_catalogo"]))
print("\nRESULTADO E2E:", "VERDE" if ok else "ROJO")
sys.exit(0 if ok else 1)
