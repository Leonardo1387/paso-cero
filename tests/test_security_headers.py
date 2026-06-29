"""
test_security_headers.py — FASE D.4
Verifica que el middleware de headers de seguridad agrega los 5 headers a
TODAS las respuestas. $0: usa TestClient en memoria, NO toca red ni modelo.
Pega a /healthz (ruta liviana que no llama a Sonnet ni al retrieval).

Correr:  ./venv/bin/python tests/test_security_headers.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from fastapi.testclient import TestClient
import api

ESPERADOS = {
    "strict-transport-security": "max-age=31536000; includeSubDomains",
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "content-security-policy": "frame-ancestors 'none'",
    "referrer-policy": "strict-origin-when-cross-origin",
}


def main():
    client = TestClient(api.app)
    r = client.get("/healthz")
    assert r.status_code == 200, f"/healthz devolvio {r.status_code}"
    fallos = 0
    for h, esperado in ESPERADOS.items():
        real = r.headers.get(h)
        if real == esperado:
            print(f"  PASS  {h}: {real}")
        else:
            print(f"  FAIL  {h}: esperaba {esperado!r}, obtuve {real!r}")
            fallos += 1
    # Tambien debe aplicar al SPA catch-all (cualquier ruta no-API)
    r2 = client.get("/")
    for h in ESPERADOS:
        if r2.headers.get(h) is None:
            print(f"  FAIL  catch-all '/' sin header {h}")
            fallos += 1
    if fallos:
        print(f"\n{fallos} fallo(s)")
        sys.exit(1)
    print(f"\n{len(ESPERADOS)}/{len(ESPERADOS)} headers en /healthz + presentes en / — verde")


if __name__ == "__main__":
    main()
