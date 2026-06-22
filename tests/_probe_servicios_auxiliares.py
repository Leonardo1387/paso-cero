#!/usr/bin/env python3
"""
Probe $0 (sin Sonnet) para la capa de SERVICIOS AUXILIARES en federal general.

Decision de negocio (Q7 del HANDOFF_live7): el tabulador de COSTOS de corralon +
improcedencia de cobro del reglamento NUEVO (2023) debe ser consultable en CUALQUIER
consulta federal de corralon, no solo bajo 'aeropuerto'. El escudo amparo Uber NO
debe filtrarse al contexto general (sigue gateado por 'aeropuerto').

Corre todo deterministicamente (FAISS+BM25 local + regex), CERO llamadas a Sonnet.
Uso:  source venv/bin/activate && python3 tests/_probe_servicios_auxiliares.py
Exit code != 0 si algun caso falla.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from router import servicios_auxiliares as SA   # noqa: E402
from router import verificador_grounding as VG   # noqa: E402
import search                                     # noqa: E402
import app                                        # noqa: E402

FALLOS = []


def chk(nombre, cond):
    print(f"  [{'PASS' if cond else 'FAIL'}] {nombre}")
    if not cond:
        FALLOS.append(nombre)


print("=" * 70)
print("1) GATE — dispara en corralon/costos, NO en consultas ajenas")
print("=" * 70)
DEBE = [
    "Se descompuso mi carro, lo remolca la grua, cuanto cobran del corralon?",
    "cuanto cuesta sacar mi coche del deposito?",
    "la grua me cobra de mas, hay un tabulador?",
    "me pidieron la memoria descriptiva, esta en el SIRSE?",
    "me llevaron mi camioneta al corralon",
]
NO_DEBE = [
    "manejaba con 0.1 de alcohol en la carretera federal",
    "no traigo tarjeta de circulacion del autotransporte",
    "me paso un alto la guardia nacional",
]
for q in DEBE:
    chk(f"gate=True :: {q[:48]}", SA.gate(q) is True)
for q in NO_DEBE:
    chk(f"gate=False :: {q[:48]}", SA.gate(q) is False)

print()
print("=" * 70)
print("2) FILTRO AMPARO UBER — 8 chunks de jurisprudencia EXCLUIDOS")
print("=" * 70)
import json  # noqa: E402
meta = json.load(open(Path(__file__).parent.parent /
                      "07-index/CARRETERAS-FEDERAL-AEROPUERTO/metadata.json"))
chunks = meta if isinstance(meta, list) else meta.get("chunks", meta)
excl = [i for i, c in enumerate(chunks) if SA._es_amparo_uber(c)]
chk("excluye exactamente los 8 chunks de amparo Uber (24-31)",
    excl == [24, 25, 26, 27, 28, 29, 30, 31])

print()
print("=" * 70)
print("3) RECUPERACION — tabulador (costo) GARANTIZADO + cero fuga amparo")
print("=" * 70)
for q in DEBE:
    got = SA._fetch_servicios_auxiliares(q, top_k=5)
    tab = any("tabulador" in str(it["chunk"].get("documento", "")).lower() for it in got)
    leak = any(SA._es_amparo_uber(it["chunk"]) for it in got)
    chk(f"tabulador presente + 0 amparo :: {q[:40]}", tab and not leak)

print()
print("=" * 70)
print("4) END-TO-END — merge federal+servaux llega al generador")
print("=" * 70)
q = "cuanto me cobran de corralon y grua por sacar mi coche del deposito federal"
merged, m = SA.recuperar_aumentado(q, api_key="", ciudad="CARRETERAS-FEDERAL")
chk("meta.servicios_auxiliares_gate True", m.get("servicios_auxiliares_gate") is True)
sel = search._seleccionar_chunks_para_generador(merged, ciudad="CARRETERAS-FEDERAL")
sa_in = [str(s["chunk"]["articulo"]) for s in sel if str(s["chunk"]["articulo"]).startswith("SA")]
tab_in = any("tabulador" in str(s["chunk"].get("documento", "")).lower() for s in sel)
chk("articulos SA llegan a la seleccion del generador", bool(sa_in))
chk("tabulador (costo) llega a la seleccion del generador", tab_in)

print()
print("=" * 70)
print("5) GROUNDING — prefijo SA- NO dispara falsos positivos")
print("=" * 70)
# La respuesta con prefijo SA- (lo que ve el grounding) no debe extraer citas
# federales falsas ni vetar.
for resp in [
    "No pueden cobrarte si no esta en SIRSE. FUENTE: Art. SA-67, Fracc. I",
    "El arrastre cuesta segun el tabulador. FUENTE: Art. SA-62",
]:
    r = VG.verificar_grounding("corralon", resp, ciudad="CARRETERAS-FEDERAL")
    chk(f"sin violaciones :: {resp[-22:]}", r["ok"] is True)

print()
print("=" * 70)
print("6) COSMETICO — prefijos SA-/AERO- limpiados al usuario final")
print("=" * 70)
out = app._limpiar_prefijos_coleccion("Costo segun tabulador. FUENTE: Art. SA-62, Fracc. III")
chk("SA-62 -> 'Art. 62' y nota del ordenamiento", "Art. 62" in out and "SA-" not in out
    and "Reglamento de los Servicios Auxiliares" in out)
out2 = app._limpiar_prefijos_coleccion("Multa de 50 a 60 veces. FUENTE: Art. 74")
chk("respuesta sin prefijo queda intacta", out2 == "Multa de 50 a 60 veces. FUENTE: Art. 74")

print()
print("=" * 70)
if FALLOS:
    print(f"RESULTADO: {len(FALLOS)} FALLO(S): {FALLOS}")
    sys.exit(1)
print("RESULTADO: TODOS LOS CASOS PASARON ($0, sin Sonnet)")
