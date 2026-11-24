# -*- coding: utf-8 -*-
"""Probe $0 OPCIÓN A (lexico escenario→concepto). Sin API:
1. GATE vial: detectar_escenarios con rama vial/query vial → [] (pipeline byte-idéntico).
2. Detección: las 4 queries de escenario (Boardy Q1/Q2/Q10 + slang caducidad) disparan su tag.
3. Membresía final: buscar_con_evaluacion(api_key="") con las queries del banco →
   el gold-chunk (por huella) está en el top-12 y marcado _inyectado_keyword=escenario:*.
Correr: cd ~/code/paso-cero && venv/bin/python scripts/_probe_lexico_escenarios.py
(export ANTHROPIC_API_KEY=*** en comando separado si estuviera fija en el env.)"""
import os, sys, unicodedata
os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ.pop("OPENAI_API_KEY", None)
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT)

from router.lexico_escenarios import detectar_escenarios
from router import lexico_escenarios as lex

FAIL = 0
def check(nombre, cond):
    global FAIL
    print(("  OK  " if cond else "  FAIL") + f" | {nombre}")
    if not cond:
        FAIL += 1

print("== 1. GATE vial (no-regresión AGENTS.md #1) ==")
check("CDMX sin diccionario", detectar_escenarios("me pararon los tránsitos por traer celular", "CDMX") == [])
check("CUERNAVACA sin diccionario", detectar_escenarios("multa por alcohol", "CUERNAVACA") == [])
check("CARRETERAS-FEDERAL sin diccionario", detectar_escenarios("licencia suspendida", "CARRETERAS-FEDERAL") == [])
check("query vial en rama escudo no dispara", detectar_escenarios("me pararon los tránsitos, traigo celular en la mano", "COMEX") == [])

print("== 2. Detección de escenarios ==")
q1 = ("Una empresa de tecnologia de otro pais quiere establecerse formalmente en Mexico "
      "para firmar contratos con clientes locales y facturar en pesos. Que figura legal "
      "le conviene, cuanto tarda el proceso y ante que autoridades debe registrarse?")
q2 = ("Queremos empezar a traer mercancías desde China para venderlas en Mexico de forma "
      "recurrente. Que registros y permisos necesitamos tener antes del primer embarque, "
      "y quien debe hacer el tramite en la aduana por nosotros?")
q10 = ("La matriz extranjera quiere recuperar utilidades de su filial mexicana: dividendos, "
       "prestamos entre companias y pago por servicios de administracion desde el extranjero. "
       "Que impuestos se retienen en Mexico por cada esquema y cual le conviene mas?")
qcad = "cuando caducan las facultades del sat para revisar"
qnom = ("Vamos a importar y vender uniformes y ropa de trabajo en Mexico. Que exige la NOM-004 "
        "sobre etiquetado textil en espanol: que informacion debe llevar la etiqueta, quien es "
        "responsable si el producto importado no cumple, y que consecuencias hay en aduana o "
        "ante PROFECO si falta el etiquetado?")

tags1 = [e["tag"] for e in detectar_escenarios(q1, "CORPORATIVO")]
tags2 = [e["tag"] for e in detectar_escenarios(q2, "COMEX")]
tags10 = [e["tag"] for e in detectar_escenarios(q10, "FISCAL-SAT")]
tagsc = [e["tag"] for e in detectar_escenarios(qcad, "FISCAL-SAT")]
check(f"Q1 corp dispara rnie_establecerse (tags={tags1})", "rnie_establecerse" in tags1)
check(f"Q2 comex dispara padron_importadores (tags={tags2})", "padron_importadores" in tags2)
check(f"Q10 fiscal dispara dividendos_repatriacion (tags={tags10})", "dividendos_repatriacion" in tags10)
check(f"caducidad fiscal dispara caducidad_facultades (tags={tagsc})", "caducidad_facultades" in tagsc)
tagsn = [e["tag"] for e in detectar_escenarios(qnom, "CONSUMIDOR")]
check(f"NOM-004 consumidor dispara nom004_etiquetado_textil (tags={tagsn})", "nom004_etiquetado_textil" in tagsn)
# cross-rama NO debe disparar en otras ramas por error
check("NOM-004 no dispara en LABORAL", detectar_escenarios(qnom, "LABORAL") == [])
# slang del banco (acceptance criteria §3.1)
s2 = "quiero traer mercancia de china para venderla en mexico que registro necesito antes del primer embarque"
s1 = "empresa extranjera quiere establecerse formalmente en mexico para facturar en pesos ante que autoridad debe registrarse"
check("slang banco Q2 dispara", any(e["tag"]=="padron_importadores" for e in detectar_escenarios(s2,"COMEX")))
check("slang banco Q1 dispara", any(e["tag"]=="rnie_establecerse" for e in detectar_escenarios(s1,"CORPORATIVO")))

print("== 3. Membresía final determinista ($0, api_key='') ==")
import search

def norm(t):
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()

CASOS = [
    ("Q1-corp", "CORPORATIVO", q1, "Ley_de_Inversion_Extranjera",
     ["deberan inscribirse en el registro"]),
    ("Q2-comex", "COMEX", q2, "RGCE_2026",
     ["solicitar su inscripcion en el padron de importadores"]),
    ("Q10-fiscal", "FISCAL-SAT", q10, "Ley_ISR",
     ["retener el impuesto que se obtenga de aplicar la tasa del 10",
      "deberan acumular a sus demas ingresos, los percibidos por dividendos"]),
    ("caducidad-67", "FISCAL-SAT", qcad, "Codigo_Fiscal_Federacion",
     ["las facultades de las autoridades fiscales para determinar las contribuciones o aprovechamientos"]),
    ("NOM004-cross", "CONSUMIDOR", qnom, "NOM_004_SCFI_2006",
     ["deben ostentar la siguiente informacion en forma legible",
      "debe incorporarse antes de su internacion al pais"]),
]
for tag, rama, q, doc_gold, huellas in CASOS:
    chunks, meta = search.buscar_con_evaluacion(query=q, top_k=12, filtro_ciudad=rama, api_key="")
    hit_pos, hit_iny = None, False
    for pos, item in enumerate(chunks[:12], 1):
        r = item.get("chunk", item)
        if r.get("documento") == doc_gold and any(norm(h) in norm(r.get("texto")) for h in huellas):
            hit_pos = pos
            hit_iny = str(item.get("_inyectado_keyword", "")).startswith("escenario:")
            break
    check(f"{tag} [{rama}] gold HIT en top-12 (pos={hit_pos}, inyectado={hit_iny})", hit_pos is not None)

print(f"\nRESULTADO: {'TODO VERDE' if FAIL==0 else str(FAIL)+' FAIL'} | $0 (retrieval local, sin API)")
sys.exit(1 if FAIL else 0)
