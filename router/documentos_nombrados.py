# -*- coding: utf-8 -*-
"""
BOOST POR DOCUMENTO NOMBRADO (handoff EVAL 2026-08-04_11, Opción 1).

Diagnóstico raíz: el abogado NOMBRA la ley aplicable ("Ley del IVA", "Código
Fiscal", "Ley Aduanera") pero los documentos SATURADORES de alto volumen
(RMF 9,608 ch / LFD 4,058 / RGCE+Anexos) aplastan a la ley específica (Ley_IVA
577 ch) en el top-K. Este módulo detecta el/los documento(s) nombrado(s) en la
query y devuelve los "matchers" del campo `documento` (metadata.json) para que
search.py haga un boost determinista ($0, sin LLM) en el ranking.

Diseño:
- Diccionario POR RAMA. SOLO tienen entradas las ramas escudo legal-neutro
  FISCAL-SAT y COMEX. Cualquier otra rama (vial CDMX/GDL/... u otra) NO matchea
  nada -> `detectar_docs_nombrados` devuelve set() vacío -> search.py no hace
  nada -> pipeline byte-identico (gate seguro, AGENTS.md #1). NO depende de
  _es_escudo (FISCAL/COMEX SON escudo; el gate real es "la rama tiene mapa").
- Nombres de `documento` verificados contra metadata.json el 2026-08-04.
  CFF y RMF viven en AMBAS ramas con nombres DISTINTOS -> por eso el mapa es
  por rama.

Convención de matchers (ver `doc_coincide`):
    "Ley_IVA"               -> exacto (doc == matcher)
    "TMEC_*"                -> prefijo (doc.startswith("TMEC_"))
    "*delasRGCEpara2026*"   -> contiene (substr in doc)
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Set, Tuple


def _norm(texto: str) -> str:
    """Minúsculas + sin acentos, para matchear robustamente el lenguaje del abogado."""
    t = unicodedata.normalize("NFD", str(texto or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t.lower()


# (regex ya sobre texto normalizado sin acentos) -> lista de matchers de `documento`.
# El orden no importa: se acumulan en un set.
_DOCS_POR_RAMA: Dict[str, List[Tuple[str, List[str]]]] = {
    "FISCAL-SAT": [
        (r"ley del (impuesto al valor agregado|iva)|\bliva\b|\biva\b",
            ["Ley_IVA", "Reglamento_LIVA"]),
        (r"reglamento .{0,30}(iva|valor agregado)|\brliva\b",
            ["Reglamento_LIVA"]),
        (r"ley del (impuesto sobre la renta|isr)|\blisr\b|\bisr\b",
            ["Ley_ISR", "Reglamento_LISR"]),
        (r"reglamento .{0,30}(isr|renta)",
            ["Reglamento_LISR"]),
        (r"codigo fiscal( de la federacion)?|\bcff\b",
            ["Codigo_Fiscal_Federacion", "Reglamento_CFF"]),
        (r"reglamento .{0,30}codigo fiscal|\brcff\b",
            ["Reglamento_CFF"]),
        (r"ley del (ieps|impuesto especial)|\blieps\b|\bieps\b",
            ["Ley_IEPS", "Reglamento_LIEPS"]),
        (r"resolucion miscelanea( fiscal)?|\brmf\b",
            ["RMF_2026-DOF-28122025"]),
        (r"ley federal de derechos|\blfd\b",
            ["Ley_Federal_de_Derechos"]),
        (r"ley (antilavado|federal para la prevencion)|prevencion de operaciones",
            ["Ley_Antilavado"]),
        (r"ley del sat|servicio de administracion tributaria",
            ["Ley_del_SAT"]),
    ],
    "COMEX": [
        (r"ley aduanera",
            ["Ley_Aduanera", "Reglamento_Ley_Aduanera"]),
        (r"reglamento .{0,30}ley aduanera|\brla\b",
            ["Reglamento_Ley_Aduanera"]),
        (r"ley de comercio exterior|\blce\b",
            ["Ley_Comercio_Exterior", "LCE"]),
        (r"reglas generales de comercio exterior|\brgce\b",
            ["RGCE_2026", "*delasRGCEpara2026*"]),
        (r"anexo\s*24",
            ["Anexo24delasRGCEpara2026"]),
        (r"anexo\s*22",
            ["Anexo22delasRGCEpara2026"]),
        (r"anexo\s*20|guia de llenado|cfdi",
            ["Anexo_20_Guia_de_llenado_CFDI"]),
        (r"\bimmex\b|decreto immex|maquiladora",
            ["Decreto_IMMEX_reforma_2020", "IMMEX"]),
        (r"\bt-?mec\b|tratado .{0,40}(mexico|america del norte)|reglamentaciones uniformes",
            ["TMEC_*"]),
        (r"regla(s)? de origen|verificacion de origen|valor de contenido regional|\bvcr\b",
            ["TMEC_*"]),
        (r"carta porte",
            ["Carta_Porte_31", "Instructivo_ComplementoCartaPorte_*", "guia-completo-carta-porte"]),
        (r"\bligie\b|clasificacion arancelaria|fraccion(es)? arancelaria|tigie|notas explicativas",
            ["DOF_LIGIE", "NotasNacionalesTIGIE_*",
             "REGLASCOMPLEMENTARIAS-LIGIE_20240228-20240228",
             "REGLASGENERALES-FEB24-LIGIE_20240228-20240228"]),
        (r"codigo fiscal( de la federacion)?|\bcff\b",
            ["CFF"]),
        (r"resolucion miscelanea( fiscal)?|\brmf\b",
            ["RMF_2026"]),
        (r"ley del (impuesto al valor agregado|iva)|\bliva\b",
            ["LIVA"]),
        (r"ley del (ieps|impuesto especial)|\blieps\b",
            ["LIEPS"]),
        (r"ley federal de derechos|\blfd\b",
            ["LFD"]),
    ],
    # CORPORATIVO (2026-09-01): nombres `documento` verbatim de
    # 07-index/CORPORATIVO/metadata.json (handoff _20). Fix del MISS COR1
    # (acciones voto restringido): sin boost, LMV/LCM aplastaban a LGSM.
    "CORPORATIVO": [
        (r"sociedades mercantiles|ley general de sociedades mercantiles|\blgsm\b|"
         r"sociedad anonima|accionistas|asamblea de accionistas|administrador unico|"
         r"acta constitutiva|fusion de sociedades|escision de sociedades",
            ["Ley_General_de_Sociedades_Mercantiles"]),
        (r"codigo de comercio|comerciantes|actos de comercio|registro publico de comercio",
            ["Codigo_de_Comercio"]),
        (r"concurso mercantil|\blcm\b",
            ["Ley_de_Concursos_Mercantiles"]),
        (r"competencia economica|practicas monopolicas|\blfce\b|cofece|concentracion economica",
            ["Ley_Federal_de_Competencia_Economica"]),
        (r"propiedad industrial|marcas?|patentes?|signos distintivos|\blfppi\b|impi",
            ["Ley_Federal_de_Proteccion_a_la_Propiedad_Industrial"]),
        (r"titulos de credito|letra de cambio|cheque|\blgtoc\b",
            ["Ley_General_de_Titulos_y_Operaciones_de_Credito"]),
        (r"instituciones de credito|banca multiple|\blic\b",
            ["Ley_de_Instituciones_de_Credito"]),
        (r"inversion extranjera|\blie\b|capital extranjero|zona restringida",
            ["Ley_de_Inversion_Extranjera"]),
        (r"mercado de valores|casas de bolsa|\blmv\b",
            ["Ley_del_Mercado_de_Valores"]),
        (r"sociedades cooperativas|\blgsc\b|cooperativa",
            ["Ley_General_de_Sociedades_Cooperativas"]),
        (r"procedimientos civiles|accion(es)? colectiva|\bcfpc\b",
            ["Codigo_Federal_de_Procedimientos_Civiles"]),
        (r"terrenos rusticos|zonas restringidas|articulo 27",
            ["Constitucion_Art25_28"]),
    ],
}

# Regex precompilados por rama (una sola vez a la importación).
_COMPILADO: Dict[str, List[Tuple["re.Pattern", List[str]]]] = {
    rama: [(re.compile(pat), docs) for pat, docs in reglas]
    for rama, reglas in _DOCS_POR_RAMA.items()
}


def detectar_docs_nombrados(query: str, rama: str) -> Set[str]:
    """Devuelve el set de MATCHERS de `documento` nombrados en la query para esa
    rama. Set vacío si la rama no tiene mapa (vial u otras) o si la query no
    nombra ninguna ley -> el caller no hace nada (pipeline idéntico)."""
    reglas = _COMPILADO.get(str(rama).strip().upper())
    if not reglas:
        return set()
    texto = _norm(query)
    encontrados: Set[str] = set()
    for pat, docs in reglas:
        if pat.search(texto):
            encontrados.update(docs)
    return encontrados


def doc_coincide(documento: str, matchers: Set[str]) -> bool:
    """True si el `documento` de un chunk coincide con algún matcher.
    Soporta exacto, prefijo ('X_*') y contiene ('*X*')."""
    if not matchers:
        return False
    doc = str(documento or "")
    for m in matchers:
        if m.startswith("*") and m.endswith("*"):
            if m[1:-1] in doc:
                return True
        elif m.endswith("*"):
            if doc.startswith(m[:-1]):
                return True
        elif doc == m:
            return True
    return False
