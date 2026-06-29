"""
test_webhook_firma.py — FASE D.3
Valida el nucleo HMAC de la firma del webhook MP (_firma_mp_valida).
$0: pura aritmetica HMAC, NO toca red ni MP ni Sonnet.

Correr:  ./venv/bin/python tests/test_webhook_firma.py
"""
import sys
import hmac
import hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import api

SECRET = "mi_secret_de_prueba_123"
DATA_ID = "123456789"
REQ_ID = "req-abc-001"
TS = "1700000000"


def _firmar(secret, data_id, req_id, ts):
    did = data_id.lower() if data_id.isalnum() else data_id
    manifest = f"id:{did};request-id:{req_id};ts:{ts};"
    return hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()


def main():
    fallos = 0

    # 1) Sin secret -> None (no se exige firma; fail-open controlado)
    r = api._firma_mp_valida("ts=1,v1=abc", REQ_ID, DATA_ID, "")
    if r is None:
        print("  PASS  sin secret -> None (no exige firma)")
    else:
        print(f"  FAIL  sin secret esperaba None, obtuve {r!r}"); fallos += 1

    # 2) Firma valida -> True
    v1 = _firmar(SECRET, DATA_ID, REQ_ID, TS)
    xsig = f"ts={TS},v1={v1}"
    r = api._firma_mp_valida(xsig, REQ_ID, DATA_ID, SECRET)
    if r is True:
        print("  PASS  firma valida -> True")
    else:
        print(f"  FAIL  firma valida esperaba True, obtuve {r!r}"); fallos += 1

    # 3) Firma alterada (v1 cambiado) -> False
    r = api._firma_mp_valida(f"ts={TS},v1=deadbeef", REQ_ID, DATA_ID, SECRET)
    if r is False:
        print("  PASS  firma alterada -> False")
    else:
        print(f"  FAIL  firma alterada esperaba False, obtuve {r!r}"); fallos += 1

    # 4) Falta x-signature -> False
    r = api._firma_mp_valida("", REQ_ID, DATA_ID, SECRET)
    if r is False:
        print("  PASS  sin x-signature (con secret) -> False")
    else:
        print(f"  FAIL  sin x-signature esperaba False, obtuve {r!r}"); fallos += 1

    # 5) x-signature malformado (sin v1) -> False
    r = api._firma_mp_valida(f"ts={TS}", REQ_ID, DATA_ID, SECRET)
    if r is False:
        print("  PASS  x-signature sin v1 -> False")
    else:
        print(f"  FAIL  x-signature sin v1 esperaba False, obtuve {r!r}"); fallos += 1

    # 6) data_id de otro pago -> False (no puede reusarse la firma)
    v1_otro = _firmar(SECRET, DATA_ID, REQ_ID, TS)
    r = api._firma_mp_valida(f"ts={TS},v1={v1_otro}", REQ_ID, "999999999", SECRET)
    if r is False:
        print("  PASS  data_id distinto -> False (anti-replay de otro pago)")
    else:
        print(f"  FAIL  data_id distinto esperaba False, obtuve {r!r}"); fallos += 1

    # 7) Sin request-id: el manifest omite esa parte (MP lo permite)
    did = DATA_ID.lower()
    manifest_sin_req = f"id:{did};ts:{TS};"
    v1_sin_req = hmac.new(SECRET.encode(), manifest_sin_req.encode(), hashlib.sha256).hexdigest()
    r = api._firma_mp_valida(f"ts={TS},v1={v1_sin_req}", "", DATA_ID, SECRET)
    if r is True:
        print("  PASS  sin request-id -> True (manifest omite la parte ausente)")
    else:
        print(f"  FAIL  sin request-id esperaba True, obtuve {r!r}"); fallos += 1

    if fallos:
        print(f"\n{fallos} fallo(s)"); sys.exit(1)
    print("\n7/7 verde")


if __name__ == "__main__":
    main()
