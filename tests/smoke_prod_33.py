# -*- coding: utf-8 -*-
"""
smoke_prod_33.py — Smoke PROD post-deploy del HANDOFF_MVP_2026-09-29_33.
GASTA (~$0.12): 2 turnos contra Railway prod con historial (OPCIÓN A).
T1: consulta CORPORATIVO base. T2: follow-up deíctico → debe mostrar stage
"Relacionando" y responder EN CONTEXTO (sin pedir aclaración).
Correr: venv/bin/python tests/smoke_prod_33.py
"""
import os, re, json, sys, time, urllib.request, urllib.error

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from dotenv import load_dotenv
load_dotenv(os.path.join(BASE, ".env"))

PROD = "https://paso-cero-mvp-production.up.railway.app"

# 0. healthz
r = urllib.request.urlopen(PROD + "/healthz", timeout=30)
print("healthz:", r.status, r.read()[:120])

# 1. token real vía magiclink
SUPA_URL = os.environ["SUPABASE_URL"].rstrip("/")
svc = os.environ.get("SUPABASE_SERVICE_KEY", "")
BB = "Bearer" + " "
req = urllib.request.Request(
    f"{SUPA_URL}/auth/v1/admin/generate_link",
    data=json.dumps({"type": "magiclink", "email": "leonardo@convrsations.ai"}).encode(),
    headers={"apikey": svc, "Authorization": BB + svc,
             "Content-Type": "application/json"},
    method="POST",
)
resp = json.loads(urllib.request.urlopen(req, timeout=30).read())
action_link = (resp.get("properties") or resp).get("action_link") or resp.get("action_link")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

opener = urllib.request.build_opener(NoRedirect)
loc = ""
try:
    opener.open(action_link, timeout=30)
except urllib.error.HTTPError as e:
    loc = e.headers.get("Location", "")
m = re.search(r"#access_token=([^&]+)", loc) or re.search(r"access_token=([^&]+)", loc)
assert m, "sin token"
tok = m.group(1)
H = {"Authorization": BB + tok, "Content-Type": "application/json"}
print("token OK (%d chars)" % len(tok))


def turno(query, historial, etiqueta):
    body = json.dumps({"query": query, "ciudad": "CORPORATIVO",
                       "historial": historial}).encode()
    t0 = time.perf_counter()
    rq = urllib.request.Request(PROD + "/consulta/stream", data=body, headers=H, method="POST")
    stages, texto, done = [], "", {}
    with urllib.request.urlopen(rq, timeout=180) as f:
        for raw in f:
            linea = raw.decode("utf-8", "replace").strip()
            if not linea.startswith("data:"):
                continue
            try:
                ev = json.loads(linea[5:].strip())
            except Exception:
                continue
            t = ev.get("type")
            if t == "stage":
                stages.append(ev.get("text", ""))
            elif t == "delta":
                texto += ev.get("text", "")
            elif t == "done":
                done = ev
            elif t == "error":
                print("  ERROR SSE:", ev)
    lat = time.perf_counter() - t0
    fu = any("Relacionando" in s for s in stages)
    print(f"\n===== {etiqueta} ===== lat={lat:.1f}s followup_stage={fu} "
          f"iter={done.get('iteraciones')} costo={done.get('costo_usd')}")
    print("  stages:", stages)
    print("  respuesta (%d chars):\n  %s" % (len(texto), texto[:1600].replace("\n", "\n  ")))
    return texto


Q1 = ("¿Qué requisitos de forma exige la ley mexicana para constituir un "
      "fideicomiso de garantía sobre los ingresos de una S.A. de C.V. con "
      "participación de inversión extranjera?")
Q2 = ("¿Y qué pasa si no se inscribe eso en el registro dentro del plazo?")

r1 = turno(Q1, None, "T1 base (sin historial)")
hist = [{"rol": "user", "contenido": Q1}, {"rol": "bot", "contenido": r1}]
r2 = turno(Q2, hist, "T2 follow-up (con historial)")

ok = bool(r1) and bool(r2) and len(r2) > 100
print("\nSMOKE PROD _33:", "VERDE" if ok else "ROJO (revisar arriba)")
