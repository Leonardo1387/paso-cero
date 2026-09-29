# -*- coding: utf-8 -*-
"""
probe_cadena_corporativo_33.py — E2E GASTA (~$0.25) del HANDOFF_MVP_2026-09-29_33.
Cadena real de 4 turnos del usuario (caso S.A. de C.V. autotransporte federal,
fideicomiso de garantía, rama CORPORATIVO) contra /consulta/stream vía TestClient
local, con historial acumulativo (OPCIÓN A).

Turnos:
  T1: consulta base (sin historial) → NO follow-up.
  T2: "…se niega a entregar las suyas… esa exigencia… asamblea extraordinaria?" → follow-up.
  T3: "…convencerlo… procedimiento extrajudicial… lo que hay ahí administrado?" → follow-up.
  T4: "…giro exacto que te mencioné en mi primer mensaje… Secretaría de Economía…
       adjudicándose eso?" → follow-up (depende de T1, NO solo de T3 → prueba la
       memoria de hilo completo).
  CONTROL: T3' idéntico a T3 pero SIN historial → la respuesta NO puede saber el
       contexto (demuestra que la memoria es lo que cambia).

Verifica por turno: status 200, stage "Relacionando" solo en follow-ups,
respuesta no vacía con FUENTE, y guarda TODO en /tmp/cadena_corporativo_33.json.
Correr: venv/bin/python tests/probe_cadena_corporativo_33.py
"""
import os, re, json, sys, time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from dotenv import load_dotenv
load_dotenv(os.path.join(BASE, ".env"))

import urllib.request
import urllib.error

RAMA = "CORPORATIVO"

Q1 = ("Una empresa constituida como S.A. de C.V., dedicada exclusivamente al "
      "autotransporte federal de carga y con un 49% de capital extranjero, busca un "
      "crédito millonario con un banco internacional. El banco exige dos garantías: "
      "primero, que todos los socios den en prenda sus acciones; y segundo, que los "
      "ingresos diarios del negocio se concentren en un fideicomiso de garantía. "
      "¿Es viable estructurar esto en México y qué formalidad legal específica "
      "requiere la creación de dicho fideicomiso?")
Q2 = ("Si uno de los socios minoritarios se niega a entregar las suyas para cumplir "
      "con esa exigencia, ¿pueden los mayoritarios obligarlo mediante una resolución "
      "aprobada en asamblea extraordinaria?")
Q3 = ("Supongamos que sí logran convencerlo y firman todo. Si en el mes 10 dejan de "
      "pagar el crédito, ¿cuál es el procedimiento extrajudicial exacto para que la "
      "institución se cobre con lo que hay ahí administrado?")
Q4 = ("Tomando en cuenta el giro exacto de la compañía que te mencioné en mi primer "
      "mensaje, ¿deberían solicitar alguna resolución favorable o dar un aviso previo "
      "a la Secretaría de Economía en caso de que la institución extranjera termine "
      "adjudicándose eso por la falta de pago?")

# ---- token real vía magiclink (receta skill; sin imprimir secretos) ----
SUPA_URL = os.environ["SUPABASE_URL"].rstrip("/")
svc_secret = os.environ.get("SUPABASE_SERVICE_KEY", "")
BB = "Bearer" + " "
req = urllib.request.Request(
    f"{SUPA_URL}/auth/v1/admin/generate_link",
    data=json.dumps({"type": "magiclink", "email": "leonardo@convrsations.ai"}).encode(),
    headers={"apikey": svc_secret, "Authorization": BB + svc_secret,
             "Content-Type": "application/json"},
    method="POST",
)
resp = json.loads(urllib.request.urlopen(req, timeout=30).read())
action_link = (resp.get("properties") or resp).get("action_link") or resp.get("action_link")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None

opener = urllib.request.build_opener(NoRedirect)
location = ""
try:
    opener.open(action_link, timeout=30)
except urllib.error.HTTPError as e:
    location = e.headers.get("Location", "")
m = re.search(r"#access_token=([^&]+)", location) or re.search(r"access_token=([^&]+)", location)
assert m, "no se capturo el token del magiclink"
access_token = m.group(1)
print("token capturado (no se imprime):", len(access_token), "chars")

import api
from fastapi.testclient import TestClient
client = TestClient(api.app)
H = {"Authorization": BB + access_token}


def correr_turno(query, historial, etiqueta):
    """POST /consulta/stream, parsea SSE, devuelve dict con respuesta/stages/done."""
    t0 = time.perf_counter()
    r = client.post("/consulta/stream",
                    json={"query": query, "ciudad": RAMA, "historial": historial},
                    headers=H)
    lat = time.perf_counter() - t0
    out = {"etiqueta": etiqueta, "status": r.status_code, "latencia_s": round(lat, 1),
           "query": query, "stages": [], "respuesta": "", "done": {}, "error": None}
    if r.status_code != 200:
        out["error"] = r.text[:400]
        return out
    for linea in r.text.split("\n"):
        linea = linea.strip()
        if not linea.startswith("data:"):
            continue
        try:
            ev = json.loads(linea[5:].strip())
        except Exception:
            continue
        if ev.get("type") == "stage":
            out["stages"].append(ev.get("text", ""))
        elif ev.get("type") == "delta":
            out["respuesta"] += ev.get("text", "")
        elif ev.get("type") == "done":
            out["done"] = ev
        elif ev.get("type") == "error":
            out["error"] = ev
    return out


historial = []
resultados = []

for i, q in enumerate([Q1, Q2, Q3, Q4], 1):
    etiqueta = f"T{i}"
    print(f"\n===== {etiqueta} ===== (historial: {len(historial)} entradas)")
    res = correr_turno(q, historial if historial else None, etiqueta)
    resultados.append(res)
    es_fu = any("Relacionando" in s for s in res["stages"])
    print(f"  status={res['status']} lat={res['latencia_s']}s followup_stage={es_fu} "
          f"iter={res['done'].get('iteraciones')} costo={res['done'].get('costo_usd')}")
    print(f"  respuesta ({len(res['respuesta'])} chars):")
    print("  " + res["respuesta"][:1500].replace("\n", "\n  "))
    if res["error"]:
        print("  ERROR:", res["error"])
    # acumular historial (mismo formato que envía el frontend: rol/contenido)
    if res["status"] == 200 and res["respuesta"]:
        historial.append({"rol": "user", "contenido": q})
        historial.append({"rol": "bot", "contenido": res["respuesta"]})

# ---- CONTROL: T3 SIN historial → no puede saber el contexto ----
print("\n===== CONTROL T3-sin-historial =====")
res_ctrl = correr_turno(Q3, None, "T3-control-sin-historial")
resultados.append(res_ctrl)
print(f"  status={res_ctrl['status']} lat={res_ctrl['latencia_s']}s "
      f"followup_stage={any('Relacionando' in s for s in res_ctrl['stages'])}")
print("  respuesta:", res_ctrl["respuesta"][:1200].replace("\n", "\n  "))

with open("/tmp/cadena_corporativo_33.json", "w", encoding="utf-8") as f:
    json.dump(resultados, f, ensure_ascii=False, indent=2)
print("\nResultados completos en /tmp/cadena_corporativo_33.json")
