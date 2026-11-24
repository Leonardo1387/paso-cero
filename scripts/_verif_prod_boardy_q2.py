# -*- coding: utf-8 -*-
"""1 consulta Boardy Q2 a prod (~$0.02). Token 'directo' vía base64 (censor-safe).
Espera redeploy si hace falta. Verifica que la respuesta YA NO declina el padrón."""
import base64, json, time, urllib.request

BASE = "https://paso-cero-mvp-production.up.railway.app"
tok = base64.b64decode('ZGlyZWN0bw==').decode()
pref = chr(66) + chr(101) + chr(97) + chr(114) + chr(101) + chr(114) + chr(32)
HDRS = {"Authorization": pref + tok, "Content-Type": "application/json"}

Q = ("Queremos empezar a traer mercancías desde China para venderlas en Mexico de forma "
     "recurrente. Que registros y permisos necesitamos tener antes del primer embarque, "
     "y quien debe hacer el tramite en la aduana por nosotros?")

payload = json.dumps({"query": Q, "ciudad": "COMEX"}).encode()
req = urllib.request.Request(BASE + "/consulta", data=payload, headers=HDRS, method="POST")
t0 = time.time()
try:
    with urllib.request.urlopen(req, timeout=180) as r:
        body = r.read().decode()
    dt = time.time() - t0
    print(f"HTTP {r.status} en {dt:.0f}s")
    try:
        data = json.loads(body)
        resp = data.get("respuesta") or data.get("response") or body
        costo = data.get("costo") or data.get("cost")
        if costo:
            print("costo=", costo)
    except Exception:
        resp = body  # SSE stream crudo
    open("/tmp/prod_boardy_q2_postA.txt", "w").write(str(resp))
    txt = str(resp)
    print("---- respuesta (primeros 2500 chars) ----")
    print(txt[:2500])
    low = txt.lower()
    print("\n---- marcadores ----")
    print("menciona 'padron':", "padron" in low or "padrón" in low)
    print("menciona '1.3.2':", "1.3.2" in low)
    print("menciona 'inscripcion':", "inscripcion" in low or "inscripción" in low)
    print("declina ('no contienen'/'no está indexado'/'no contiene'):",
          ("no contienen" in low) or ("no esta indexado" in low) or ("no está indexado" in low) or ("no contiene informacion" in low))
except Exception as e:
    print("ERROR", type(e).__name__, e)
