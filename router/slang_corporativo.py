# -*- coding: utf-8 -*-
"""
EXPANSION DE SLANG CIUDADANO -> FORMA CANONICA LEGAL (FASE 4 rama CORPORATIVO).

Diagnostico raiz (misma clase que LABORAL handoff _17, P2-slang): el MiniLM-L12
NO acerca el lenguaje coloquial del emprendedor ("quiero abrir una empresa",
"protejo el nombre de mi negocio") al texto formal de LGSM/CCom/LFPPI. Baseline
pre-slang CORPORATIVO = 0/10 (tests/_recall_baseline_corporativo.json): el doc
gold suele entrar al top-12, pero el chunk del articulo especifico no sube.

Diseno (espejo exacto de router/slang_laboral.py, gate seguro AGENTS.md #1):
- Diccionario SOLO para rama CORPORATIVO. Cualquier otra rama NO matchea nada
  -> expandir_query_slang devuelve la query SIN CAMBIOS -> pipeline byte-identico.
- La expansion se APENDE a la query cruda (no la reemplaza). $0: regex sobre
  texto normalizado (sin acentos), sin LLM.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Tuple


def _norm(texto: str) -> str:
    """Minusculas + sin acentos, para matchear el lenguaje del ciudadano."""
    t = unicodedata.normalize("NFD", str(texto or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t.lower()


# (regex sobre texto normalizado sin acentos) -> terminos canonicos a apendir.
_SLANG_POR_RAMA: Dict[str, List[Tuple[str, str]]] = {
    "CORPORATIVO": [
        # --- Constitucion de sociedades (LGSM 87/91) ---
        (r"abrir una empresa|constituir una (empresa|sociedad)|crear una empresa|quiero una empresa|sa de cv|s ?de ?rl|abrir un negocio",
            "sociedad anónima denominación socios cuya obligación se limita escritura constitutiva sociedades mercantiles"),
        (r"papeles.*constituir|acta constitutiva|estatutos|que necesito para constituir|escritura",
            "escritura constitutiva póliza de la sociedad anónima deberá contener estatutos sociales notario fedatario"),
        # --- Organos y responsabilidad (LGSM 10 y sigs.) ---
        (r"administrador [uú]nico|consejo de administraci|gerente general|directivo|responsabilidad del administrador",
            "administración de la sociedad corresponderá a su administrador o administradores quienes podrán realizar todas las operaciones inherentes al objeto de la sociedad"),
        (r"asamblea|reunion de socios|junta de accionistas",
            "asamblea general de accionistas deliberaciones resoluciones convocatoria"),
        # --- Registro y formalidad mercantil (CCom 18, 3o) ---
        (r"donde registro|registrar mi empresa|registro de mi negocio|que sea legal|formalizar mi negocio",
            "Registro Público de Comercio inscriben los actos mercantiles comerciantes"),
        (r"actos de comercio|actividad comercial|soy comerciante",
            "actos de comercio comerciantes Código de Comercio"),
        # --- Crisis de la empresa / quiebra (LCM 2o) ---
        (r"no puede pagar sus deudas|no puedo pagar a mis|quiebra|bancarrota|concurso|insolvencia|deudas de la empresa",
            "concurso mercantil consta de dos etapas sucesivas denominadas conciliación y quiebra declaración de concurso"),
        # --- Propiedad industrial (LFPPI 170/2) ---
        (r"protejo el nombre|nombre de mi negocio|registrar mi marca|logo de mi empresa|mi marca",
            "marca uso exclusivo se obtiene mediante su registro ante el Instituto Mexicano de la Propiedad Industrial"),
        (r"patent|invento|invenzione|mi invento|modelo de utilidad|diseño industrial",
            "patentes de invención otorgamiento registros de modelos de utilidad diseños industriales Instituto Mexicano de la Propiedad Industrial"),
        # --- Competencia economica (LFCE 2) ---
        (r"domine todo el mercado|monopolio|practica monop|competencia desleal|cartel de precios",
            "monopolios prácticas monopólicas concentraciones ilícitas libre concurrencia y la competencia económica"),
        # --- Titulos de credito (LGTOC 1o) ---
        (r"pagare|letra de cambio|cheque|titulo de credito|endoso",
            "títulos de crédito cosas mercantiles emisión expedición endoso aval o aceptación"),
        # --- Inversion extranjera (LIE 4o) ---
        (r"extranjero puede ser socio|inversionista extranjero|capital extranjero|socio extranjero",
            "inversión extranjera podrá participar en cualquier proporción en el capital social de sociedades mexicanas"),
        # --- Banca y mercado de valores (LIC 2o / LMV 114) ---
        (r"banco|banca|casa de bolsa|bolsa de valores|bursatil",
            "instituciones de banca y crédito casa de bolsa autorización Comisión Nacional Bancaria y de Valores"),
    ],
}

# Regex precompilados por rama (una sola vez a la importacion).
_COMPILADO: Dict[str, List[Tuple["re.Pattern", str]]] = {
    rama: [(re.compile(pat), exp) for pat, exp in reglas]
    for rama, reglas in _SLANG_POR_RAMA.items()
}


def expandir_query_slang(query: str, rama: str) -> str:
    """Devuelve la query CRUDA con los terminos canonicos apendidos si la rama
    tiene mapa de slang y la query matchea coloquialismos. Si la rama no tiene
    mapa o no hay match -> devuelve la query SIN CAMBIOS (gate seguro)."""
    reglas = _COMPILADO.get(str(rama).strip().upper())
    if not reglas:
        return query
    texto = _norm(query)
    extras: List[str] = []
    vistos: set = set()
    for pat, exp in reglas:
        if pat.search(texto):
            for tok in exp.split():
                low = tok.lower()
                if low not in vistos:
                    vistos.add(low)
                    extras.append(tok)
    if not extras:
        return query
    return f"{query} {' '.join(extras)}"


if __name__ == "__main__":
    # Autotest $0: las 10 queries del banco deben expandir; ramas ajenas intactas.
    import json
    banco = json.load(open("tests/banco_slang.json"))
    fallos = 0
    for it in banco.get("CORPORATIVO", []):
        out = expandir_query_slang(it["slang"], "CORPORATIVO")
        ok = out != it["slang"]
        fallos += 0 if ok else 1
        print(f"  [{'OK ' if ok else 'FAIL'}] {it['slang'][:45]!r} -> +{len(out.split())-len(it['slang'].split())} tokens")
    # gate: otras ramas sin cambio
    for rama in ("LABORAL", "FISCAL-SAT", "COMEX", "CDMX"):
        q = "quiero abrir una empresa sa de cv"
        assert expandir_query_slang(q, rama) == q, f"gate roto en {rama}"
    print(f"AUTOTEST slang_corporativo: {'OK' if fallos == 0 else f'{fallos} FALLOS'}")
