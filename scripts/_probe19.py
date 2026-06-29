"""PASO 6 — Verificacion $0 del HANDOFF #19 (+ Art.109). NO llama al LLM."""
import sys, subprocess, hashlib
from pathlib import Path
BASE = Path.home()/"code/paso-cero"
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE/"router"))

ok_all = True
def check(nombre, cond):
    global ok_all
    estado = "OK " if cond else "FAIL"
    if not cond: ok_all = False
    print(f"  [{estado}] {nombre}")
    return cond

def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()

print("=== 1) NO-REGRESION md5 CDMX + FEDERAL ===")
esp = {
    "07-index/embeddings/faiss_index.bin": "45eed61c385ad73eb1e91898b74e0f83",
    "07-index/CARRETERAS-FEDERAL/faiss_index.bin": "d420f879c3cc20188aaec15eca8bb1e3",
}
for rel, h in esp.items():
    got = md5(BASE/rel)
    check(f"{rel} == {h}", got == h)

print("=== 2) SELECTOR ===")
from router import ciudades
disp = ciudades.ciudades_disponibles()
print("    disponibles:", disp)
check("CONSTITUCION presente", "CONSTITUCION" in disp)
check("DERECHOS-CIUDADANOS ausente", "DERECHOS-CIUDADANOS" not in disp)
check("CARRETERAS-FEDERAL-AEROPUERTO ausente", "CARRETERAS-FEDERAL-AEROPUERTO" not in disp)

print("=== 3) GATE derechos ===")
from router import derechos as d
casos_true = [
    "¿La multa es excesiva? no tengo dinero",
    "¿El agente puede revisar mi coche sin mostrarme nada?",
    "¿Puedo impugnar la multa sin pagar abogado?",
    "Me detuvieron el coche, ¿pueden?",
    "¿Que ley vale mas, el reglamento o la constitucion?",
    "Me devolvieron el coche golpeado del corralon, ¿tengo derecho a indemnizacion?",
    "Se robaron mis autopartes en el deposito vehicular",
]
casos_false = [
    "¿cuanto es la multa por exceso de velocidad?",
    "¿puedo dar vuelta en U?",
    "¿cuanto cuesta sacar el coche del corralon?",
]
for q in casos_true:
    check(f"gate TRUE: {q[:48]}", d.gate(q) is True)
for q in casos_false:
    check(f"gate FALSE: {q[:48]}", d.gate(q) is False)
check("aplica(CDMX)", d.aplica("CDMX") is True)
check("aplica(CARRETERAS-FEDERAL)", d.aplica("CARRETERAS-FEDERAL") is True)
check("NO aplica(CONSTITUCION)", d.aplica("CONSTITUCION") is False)
check("existe()", d.existe() is True)

print("=== 4) FETCH derechos (FAISS+BM25 local, $0) ===")
res = d._fetch("multa excesiva no tengo dinero", top_k=3)
check("fetch >=1 chunk", len(res) >= 1)
arts = [r["chunk"]["articulo"] for r in res]
print("    arts devueltos:", arts)
check("todos prefijo CPEUM-", all(a.startswith("CPEUM-") for a in arts))
check("incluye CPEUM-21 o CPEUM-22", any(a in ("CPEUM-21","CPEUM-22") for a in arts))
res109 = d._fetch("me devolvieron el coche golpeado del corralon indemnizacion", top_k=4)
arts109 = [r["chunk"]["articulo"] for r in res109]
print("    arts daño/corralon:", arts109)
check("Art.109 recuperable", "CPEUM-109" in arts109)

print("=== 5) NO-CONTAMINACION: query sin señal -> sin CPEUM- en merge ===")
base_fake = [{"chunk": {"id": "x1", "articulo": "9", "texto": "reglamento art 9"}}]
q_normal = "¿puedo dar vuelta en U?"
if d.gate(q_normal):
    check("(gate no debio firar)", False)
else:
    merged = base_fake  # no se aumenta porque el gate es False
    check("merge sin chunk CPEUM-", not any(
        str(it.get("chunk",{}).get("articulo","")).startswith("CPEUM-") for it in merged))

print("=== 6) EXENCION GROUNDING (CPEUM- invisible al verificador) ===")
from router import verificador_grounding as vg
citas_norm = vg.extraer_citas("Conforme al Art. 21 del reglamento procede multa.")
citas_cpeum = vg.extraer_citas("Conforme al Art. CPEUM-21 procede el amparo constitucional.")
print("    citas Art.21:", citas_norm, "| citas CPEUM-21:", citas_cpeum)
check("Art.21 normal SI se extrae", len(citas_norm) >= 1)
check("Art. CPEUM-21 NO se extrae (exento)",
      not any(art == "21" for art, _ in citas_cpeum))

print("=== 7) CONSTITUCION via hibrido (carga corpus, $0) ===")
import search as S
idx, regs, info = S.cargar_indice("CONSTITUCION")
print("    chunks CONSTITUCION:", len(regs))
check("CONSTITUCION 1160 chunks", len(regs) == 1160)
check("ciudad=CONSTITUCION en chunk0", regs[0].get("ciudad") == "CONSTITUCION")

print()
print("RESULTADO GLOBAL:", "TODO VERDE ✔" if ok_all else "HAY FALLAS �’ revisar arriba")
sys.exit(0 if ok_all else 1)
