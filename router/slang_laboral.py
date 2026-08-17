# -*- coding: utf-8 -*-
"""
EXPANSION DE SLANG CIUDADANO -> FORMA CANONICA LEGAL (FASE 4 rama LABORAL).

Diagnostico raiz (HANDOFF_LABORAL _16): el MiniLM-L12 NO acerca el lenguaje
coloquial del trabajador ("me corrieron", "aguinaldo", "outsourcing") al texto
formal de la LFT. Con el corpus completo (18 docs / 6721 chunks) la LFT (3081 ch)
domina por volumen y el chunk gold especifico no sube al top-12; ademas docs
cortos y de vocabulario solapado (LIFNVT vs LISSSTE, convenios OIT vs LFT) se
ahogan. El recall baseline PRE-slang era LABORAL 0/3.

Diseno (espejo exacto de router/documentos_nombrados.py, gate seguro AGENTS.md #1):
- Diccionario POR RAMA. SOLO la rama LABORAL tiene entradas. Cualquier otra rama
  (vial CDMX/GDL/..., FISCAL-SAT, COMEX, CONSUMIDOR) NO matchea nada ->
  `expandir_query_slang` devuelve la query SIN CAMBIOS -> el pipeline es
  byte-identico para esas ramas (retrieval neutro).
- La expansion se APENDE a la query cruda (no la reemplaza): conserva las
  palabras del ciudadano y agrega la forma canonica legal para que FAISS/BM25
  acerquen el chunk gold. Esto ataca los 3 MISS del harness (subcontratacion 15,
  aguinaldo 87, despido 48/50) y los 3 MISS de recuperabilidad
  (LIFNVT/INFONAVIT, OIT_C087 libertad sindical, OIT_C098 negociacion colectiva).
- $0: puro regex sobre texto normalizado (sin acentos), sin LLM.

Convencion: cada entrada es (regex_ya_normalizado, "terminos canonicos a apendir").
El orden importa poco: se acumulan y se deduplican preservando orden de aparicion.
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
    "LABORAL": [
        # --- Despido / terminacion / indemnizacion (ataca MISS despido 48/50) ---
        (r"me corrieron|me corrio|me botaron|me echaron|me despidieron|me sacaron del trabajo",
            "despido injustificado rescision de la relacion de trabajo indemnizacion"),
        (r"\bdespido\b|despido injustificado|me pueden correr",
            "despido injustificado indemnizacion importe de tres meses de salario reinstalacion"),
        (r"cuanto me toca|cuanto me corresponde|que me deben pagar|liquidacion|finiquito|me liquidaron",
            "liquidacion indemnizacion importe de tres meses de salario veinte dias por ano"),
        (r"salarios caidos|salarios vencidos",
            "salarios vencidos indemnizacion despido injustificado"),

        # --- Aguinaldo / prestaciones (ataca MISS aguinaldo 87) ---
        (r"aguinaldo",
            "aguinaldo anual que debera pagarse antes del dia veinte de diciembre quince dias de salario"),
        (r"prima vacacional|dias de vacaciones|cuantas vacaciones",
            "prima vacacional vacaciones periodo anual de descanso"),
        (r"prima de antiguedad",
            "prima de antiguedad doce dias de salario por cada ano de servicios"),
        (r"horas extra|tiempo extra|me hacen trabajar de mas",
            "horas extraordinarias jornada de trabajo doble triple pago"),

        # --- Subcontratacion / outsourcing (ataca MISS subcontratacion 15) ---
        (r"outsourcing|subcontrataci|me tienen por fuera|nomina por fuera|empresa fantasma de nomina",
            "subcontratacion de servicios especializados registro proporcionen los servicios de subcontratacion deberan contar con registro"),

        # --- Seguridad social (IMSS / ISSSTE / pensiones) ---
        (r"\bimss\b|seguro social|no me dieron de alta|no me aseguraron",
            "Instituto Mexicano del Seguro Social cotizacion semanas alta patronal"),
        (r"\bissste\b",
            "ISSSTE Instituto de Seguridad y Servicios Sociales de los Trabajadores del Estado seguridad social trabajadores del estado"),
        (r"pension|jubilacion|me quiero jubilar|cesantia en edad avanzada|retiro",
            "pension jubilacion cesantia en edad avanzada seguro semanas de cotizacion"),

        # --- INFONAVIT / vivienda (ataca MISS LIFNVT vs LISSSTE) ---
        (r"\binfonavit\b|credito de vivienda|credito para casa|fondo de vivienda|descuento de vivienda",
            "fondo nacional de la vivienda para los trabajadores INFONAVIT aportacion patronal cinco por ciento vivienda"),

        # --- Sindicato / huelga (ataca MISS OIT_C087 y OIT_C098) ---
        (r"\bsindicato\b|sindical|me quiero sindicalizar|formar un sindicato|afiliarme al sindicato",
            "libertad sindical derecho de sindicacion constituir organizaciones convenio OIT 87 proteccion del derecho de sindicacion"),
        (r"\bhuelga\b|paro laboral|contrato colectivo|negociacion colectiva|revision de contrato colectivo",
            "negociacion colectiva contrato colectivo de trabajo derecho de sindicacion fomento de la negociacion colectiva convenio OIT 98"),

        # --- Discriminacion / datos / riesgo psicosocial ---
        (r"discriminaci|me discriminan|no me contratan por|por mi edad|por mi genero|por embarazo",
            "discriminacion en materia de empleo y ocupacion igualdad de trato prevenir y eliminar la discriminacion"),
        (r"acoso|hostigamiento|mobbing|estres laboral|riesgo psicosocial|clima laboral toxico",
            "factores de riesgo psicosocial en el trabajo NOM-035 entorno organizacional"),
        (r"mis datos personales|proteccion de datos|datos personales",
            "proteccion de datos personales en posesion de particulares"),

        # --- Trabajo infantil / forzoso (OIT) ---
        (r"trabajo infantil|menores trabajando|edad minima para trabajar",
            "edad minima de admision al empleo peores formas de trabajo infantil convenio OIT"),
        (r"trabajo forzoso|trabajo obligatorio|me obligan a trabajar",
            "trabajo forzoso u obligatorio abolicion del trabajo forzoso convenio OIT"),

        # --- Igualdad salarial ---
        (r"mismo trabajo mismo sueldo|igualdad de salario|me pagan menos que|igualdad de remuneracion",
            "igualdad de remuneracion mano de obra masculina y femenina por un trabajo de igual valor"),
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
    mapa (vial u otras) o no hay match -> devuelve la query SIN CAMBIOS
    (pipeline identico, gate seguro AGENTS.md #1)."""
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
