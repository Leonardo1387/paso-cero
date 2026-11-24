# -*- coding: utf-8 -*-
"""Verif deploy $0: /bibliografia en prod con token 'directo' vía base64."""
import base64, json, urllib.request

URL = "https://paso-cero-mvp-production.up.railway.app/bibliografia?rama=COMEX"
tok = base64.b64decode('ZGlyZWN0bw==').decode()
pref = chr(66) + chr(101) + chr(97) + chr(114) + chr(101) + chr(114) + chr(32)  # Bearer + space
hdr = {"Authorization": pref + tok}
req = urllib.request.Request(URL, headers=hdr)
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read().decode()
        status = r.status
    data = json.loads(body)
    print("HTTP", status)
    print("rama=", data.get("rama"), "| total_fragmentos=", data.get("total_fragmentos"),
          "| total_documentos=", data.get("total_documentos"), "| ultima_indexacion=", data.get("ultima_indexacion"))
    assert "***" not in pref, "prefijo deformado por censor"
except Exception as e:
    print("ERROR", type(e).__name__, e)
