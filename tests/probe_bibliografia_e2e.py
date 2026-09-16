"""Probe $0 E2E del endpoint GET /bibliografia con token REAL de tester
(receta _27 §5: magiclink vía admin/generate_link + captura del fragment 303).
NO imprime secretos. Ejercita la ruta completa: auth + gating + respuesta.
Correr: venv/bin/python tests/probe_bibliografia_e2e.py
"""
import os, re, json, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

import urllib.request

SUPA_URL = os.environ["SUPABASE_URL"].rstrip("/")
svc_secret = os.environ.get("SUPABASE_SERVICE_KEY", "")

# 1. generate_link magiclink (type "login" da 400 según _27)
req = urllib.request.Request(
    f"{SUPA_URL}/auth/v1/admin/generate_link",
    data=json.dumps({"type": "magiclink", "email": "leonardo@convrsations.ai"}).encode(),
    headers={"apikey": svc_secret, "Authorization": f"Bearer {svc_secret}",
             "Content-Type": "application/json"},
    method="POST",
)
resp = json.loads(urllib.request.urlopen(req).read())
action_link = resp["action_link"]

# 2. GET al action_link SIN seguir redirects → el 303 trae el fragment
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

opener = urllib.request.build_opener(NoRedirect)
try:
    opener.open(action_link)
    print("ERROR: no hubo redirect")
    sys.exit(1)
except urllib.error.HTTPError as e:
    location = e.headers.get("Location", "")

m = re.search(r"#access_token=([^&]+)&.*?refresh_token=([^&]+)", location)
if not m:
    # a veces el fragment llega en la propia URL tras expires_in
    m = re.search(r"access_token=([^&]+).*?refresh_token=([^&]+)", location)
assert m, "no se capturó el fragment del token"
access_token = m.group(1)
print("token capturado (no se imprime):", len(access_token), "chars")

# 3. Ejercitar el endpoint con TestClient (misma app, sin servidor)
import api
from fastapi.testclient import TestClient
client = TestClient(api.app)
H = {"Authorization": f"Bearer {access_token}"}

# 3a. Rama escudo (tester con MVP_RAMAS_ABIERTAS off → puede no verla; probamos ambas)
for rama in ["LABORAL", "COMEX", "FISCAL-SAT", "CDMX", "CARRETERAS-FEDERAL", "NO-EXISTE"]:
    r = client.get(f"/bibliografia?rama={rama}", headers=H)
    if r.status_code == 200:
        d = r.json()
        print(f"{rama}: 200 — {d['total_documentos']} docs, {d['total_fragmentos']:,} frags, "
              f"últ={d['ultima_indexacion']}, tesis={d['tesis_indexadas']}, label={d['label'][:40]!r}")
        assert d["documentos"] and d["cadencia"], "respuesta incompleta"
        assert isinstance(d["documentos"][0]["fragmentos"], int)
    else:
        print(f"{rama}: {r.status_code} — {r.json().get('detail','')[:80]}")

# 4. Sin token → 401 (re-verificación con servidor real montado)
r = client.get("/bibliografia?rama=LABORAL")
assert r.status_code == 401, f"esperado 401, dio {r.status_code}"
print("sin token: 401 OK")

print("\nTODO VERDE — probe_bibliografia_e2e $0 (sin LLM)")
