import json, shutil
from pathlib import Path
from collections import Counter
BASE = Path.home()/"code/paso-cero/07-index"
src, dst = BASE/"CONSTITUCION-TEMP", BASE/"CONSTITUCION"
assert src.exists(), "no existe CONSTITUCION-TEMP"
assert not dst.exists(), "CONSTITUCION ya existe; abortar"
shutil.move(str(src), str(dst))
# metadata
mp = dst/"metadata.json"
regs = json.loads(mp.read_text(encoding="utf-8"))
for r in regs:
    if r.get("ciudad","") == "CONSTITUCION-TEMP":
        r["ciudad"] = "CONSTITUCION"
    if "contexto_global" in r and r["contexto_global"]:
        r["contexto_global"] = r["contexto_global"].replace("CONSTITUCION-TEMP","CONSTITUCION")
mp.write_text(json.dumps(regs, ensure_ascii=False, indent=2), encoding="utf-8")
# index_info
ip = dst/"index_info.json"
info = json.loads(ip.read_text(encoding="utf-8"))
info["ciudades"] = ["CONSTITUCION"]
info["faiss_bin"] = str(dst/"faiss_index.bin")
info["metadata_json"] = str(dst/"metadata.json")
ip.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
print("ciudad:", Counter(r.get("ciudad") for r in regs))
print("vectores:", info["total_vectores"], "chunks:", len(regs))
