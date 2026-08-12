#!/usr/bin/env python3
"""Test determinista del loader de catalogos Carta Porte 3.1 (B2.2).
$0 (solo lee JSON local). Ejecutar: python3 scripts/test_comex_catalogos.py
Sale con codigo !=0 si algo falla (para futuro harness_comex).
"""
import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from router.comex_catalogos import Catalogos

c = Catalogos()
fails = []


def check(cond, msg):
    print(("  OK  " if cond else "  FAIL") + " " + msg)
    if not cond:
        fails.append(msg)


print(f"Catalogos disponibles: {len(c.disponibles())}")

# --- claves VALIDAS (deben existir) ---
validos = [
    ("c_ConfigAutotransporte", "T3S3S2"),
    ("c_TipoPermiso", "TPAF14"),
    ("c_FiguraTransporte", "01"),
    ("c_SubTipoRem", "CTR007"),
    ("c_ClaveProdServCP", "53111502"),
    ("c_RegistroISTMO", "01"),  # OJO: catalogo de polos, clave 01=Coatzacoalcos I
    ("c_ClaveUnidad", "KGM"),   # catCFDI 4.0 (2418 claves) - kilogramo
    ("c_ClaveUnidad", "H87"),   # pieza
]
for cat, cl in validos:
    ok, motivo = c.validar(cat, cl)
    check(ok, f"{cat} '{cl}' existe ({motivo})")

# --- descripciones ---
check(c.descripcion("c_FiguraTransporte", "01") == "Operador",
      "descripcion c_FiguraTransporte 01 == 'Operador'")
check((c.descripcion("c_SubTipoRem", "CTR007") or "") != "",
      "descripcion c_SubTipoRem CTR007 no vacia")

# --- claves INVALIDAS (NO deben existir) ---
invalidos = [
    ("c_ConfigAutotransporte", "ZZZZZ"),
    ("c_TipoPermiso", "NOEXISTE"),
    ("c_FiguraTransporte", "99"),
    ("c_ClaveUnidad", "NOEXISTE"),
]
for cat, cl in invalidos:
    ok, motivo = c.validar(cat, cl)
    check(not ok, f"{cat} '{cl}' correctamente rechazada ({motivo})")

# --- normalizacion de artefacto float de Excel ---
# muchas claves ProdServ se guardaron como '10101500.0'; el loader debe hallar '10101500'
ok, motivo = c.validar("c_ClaveProdServCP", "10101500")
check(ok, f"c_ClaveProdServCP '10101500' hallada pese a artefacto .0 ({motivo})")

# --- catalogo inexistente da error controlado, no excepcion ---
ok, motivo = c.validar("c_NoExisteJamas", "x")
check(not ok and "no disponible" in motivo, f"catalogo inexistente -> error controlado ({motivo})")

# --- validacion cruzada CP<->colonia por PAR (cp, colonia) ---
# tomar un par real del propio catalogo para no hardcodear
import json as _json, glob as _glob
_pair = None
for _p in _glob.glob(os.path.join(os.path.dirname(__file__), "..", "data", "comex", "catalogos", "*c_colonia_1.json")):
    _regs = _json.load(open(_p, encoding="utf-8")).get("registros", [])
    for _r in _regs[2:]:
        _ks = list(_r.keys())
        _col = str(_r.get(_ks[0], "")).strip()
        _cp = str(_r.get(_ks[1], "")).strip()
        if _col and _cp and _col.lower() != "c_colonia":
            _pair = (_cp, _col)
            break
    break
if _pair:
    okcc, motcc = c.validar_cp_colonia(_pair[0], _pair[1])
    check(okcc, f"par real CP<->colonia {_pair} valido ({motcc})")
    okbad, motbad = c.validar_cp_colonia("99999", _pair[1])
    check(not okbad, f"par CP falso rechazado ({motbad})")
else:
    print("  INFO no se pudo tomar par real de c_colonia_1 (catalogo ausente)")

print()
if fails:
    print(f"RESULTADO: {len(fails)} FALLOS")
    sys.exit(1)
print("RESULTADO: TODOS LOS TESTS VERDES")
