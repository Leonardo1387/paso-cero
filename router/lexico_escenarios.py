# -*- coding: utf-8 -*-
"""
LÉXICO ESCENARIO→CONCEPTO (OPCIÓN A, HANDOFF_CORPUS_2026-11-23_6 §3.1 + §3.3).

Problema que resuelve (clase GAP ESCENARIO-vs-CONCEPTO, ver skill paso-cero-platform
references/gap-escenario-vs-concepto-ranking.md): el usuario describe un escenario de
negocio SIN término jurídico ("traer mercancías de China de forma recurrente",
"establecerse formalmente para facturar en pesos", "la matriz quiere recuperar
utilidades") y el gold-CHUNK preciso (RGCE 1.3.2 padrón, LIE 32 RNIE, LISR 164
retención 10%) queda >60 en FAISS Y BM25 crudos aunque el doc SÍ está indexado.
El generador entonces declina diciendo la verdad ("los fragmentos no contienen…").

Mecanismo: mapeo determinista frase-escenario (regex) → gold-chunks identificados
por HUELLA DE TEXTO (metadata-independiente: sobrevive reindex/re-chunk; misma
regla de diseño que tests/banco_slang.json). search.py `_inyectar_escenarios`
materializa los golds como items `_inyectado_keyword` → sobreviven al reranker y
se reinsertan al frente de chunks_finales (patrón existente, mismo que el
injector celular). UNION pura: solo AÑADE chunks ya indexados, $0, sin LLM.

GATE DE SEGURIDAD (AGENTS.md #1): diccionario POR RAMA con SOLO ramas escudo
(COMEX/CORPORATIVO/FISCAL-SAT). Vial u otra rama → detectar_escenarios devuelve
[] → search.py no hace nada → pipeline byte-idéntico. Además el caller en
search.py está gateado a `_es_escudo` (doble cerrojo).

Convenciones:
- `patron`: regex sobre query NORMALIZADA (minúsculas, sin acentos — _norm).
- `golds[].doc`: campo `documento` exacto de 07-index/<RAMA>/metadata.json.
- `golds[].rama` (opcional): rama DONDE vive el gold si es DISTINTA de la de la
  consulta (cross-rama, §3.2 handoff _6 — caso NOM-004: consulta entra por
  CONSUMIDOR pero la norma vive en COMEX). Omisión = misma rama de la consulta.
  Decisión de arquitectura (fundador, 2026-11-24): NO duplicar el doc en dos
  índices — una sola fuente de verdad + cross-inject; en la segunda etapa
  (FAISS único) el léxico se degrada a boost sin migrar duplicados.
- `golds[].huella`: frase del CUERPO del artículo (norm NFKD, sin acentos),
  validada $0 contra metadata el 2026-11-24 (scripts/_mine_escenario_golds*.py).
- `golds[].art` (opcional): filtro de `articulo` normalizado sin punto final
  (ej. "67" matchea "67.") — excluye referencias cruzadas de otros artículos.
- `golds[].max`: tope de chunks a inyectar por gold (evita saturar los 8 slots).
"""
from __future__ import annotations

import re
import unicodedata
from typing import Dict, List


def _norm(texto: str) -> str:
    """Minúsculas + sin acentos (idéntico a router/documentos_nombrados._norm)."""
    t = unicodedata.normalize("NFD", str(texto or ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t.lower()


# Ramos escudo con léxico de escenarios. Añadir una rama = añadir su lista aquí
# (el injector de search.py no se toca). Vial NUNCA entra (no tiene diccionario
# y además el caller está gateado a _es_escudo).
ESCENARIOS_POR_RAMA: Dict[str, List[dict]] = {
    "COMEX": [
        {
            # Boardy Q2: importar de China recurrente → padrón de importadores RGCE 1.3.2
            "tag": "padron_importadores",
            "patron": (r"traer (mercancias?|productos?|bienes)|empezar a importar|"
                       r"importar.{0,50}(vender|venta|comercializ|recurrente)|"
                       r"primer embarque|padron de importadores|"
                       r"registros? y permisos.{0,50}(importa|embarque|aduana)"),
            "golds": [
                {"doc": "RGCE_2026",
                 "huella": "solicitar su inscripcion en el padron de importadores",
                 "max": 2},
            ],
        },
    ],
    "CORPORATIVO": [
        {
            # Boardy Q1: empresa extranjera establecerse en MX → LIE Art.32 RNIE
            "tag": "rnie_establecerse",
            "patron": (r"establecerse|establecer.{0,30}(sucursal|filial|subsidiaria)|"
                       r"empresa.{0,30}(extranjera|de otro pais)|compania extranjera|"
                       r"filial|facturar en pesos|inversion extranjera|"
                       r"registro nacional de inversiones"),
            "golds": [
                {"doc": "Ley_de_Inversion_Extranjera",
                 "huella": "deberan inscribirse en el registro",
                 "max": 3},
            ],
        },
    ],
    "FISCAL-SAT": [
        {
            # Boardy Q10: repatriar utilidades (dividendos/préstamos/servicios) →
            # LISR 164 (retención 10% dividendos) + 140 (acumulación) + 166 (intereses)
            "tag": "dividendos_repatriacion",
            "patron": (r"dividendos|repatriar|repatricion|recuperar utilidades|"
                       r"remitir utilidades|utilidades de (su|la) filial|"
                       r"matriz extranjera|prestamos entre companias"),
            "golds": [
                {"doc": "Ley_ISR",
                 "huella": "retener el impuesto que se obtenga de aplicar la tasa del 10",
                 "max": 2},
                {"doc": "Ley_ISR",
                 "huella": "deberan acumular a sus demas ingresos, los percibidos por dividendos",
                 "max": 2},
                {"doc": "Ley_ISR",
                 "huella": "tratandose de ingresos por intereses se considerara que la fuente de riqueza",
                 "max": 1},
            ],
        },
        {
            # §3.3 handoff _6: regresión caducidad-67 (el prefijo de linaje hundió el
            # chunk en BM25 tras FASE B). "caducan las facultades del SAT" → CFF 67.
            "tag": "caducidad_facultades",
            "patron": (r"caduc|facultades.{0,40}(sat|autoridades? fiscal|revisar|comprobacion)|"
                       r"cuanto tiempo.{0,40}(revisar|auditar|fiscaliz)"),
            "golds": [
                {"doc": "Codigo_Fiscal_Federacion",
                 "huella": "las facultades de las autoridades fiscales para determinar las contribuciones o aprovechamientos",
                 "art": "67",
                 "max": 3},
            ],
        },
    ],
    "CONSUMIDOR": [
        {
            # Boolanga Q6 (§3.2 handoff _6): la consulta entra por CONSUMIDOR pero la
            # NOM-004-SCFI-2006 (etiquetado textil) está indexada en COMEX → decline
            # honesto en prod. FIX cross-rama (decisión del fundador 2026-11-24,
            # opción b): UNA sola fuente de verdad en COMEX + cross-inject, sin
            # duplicar el índice. En la segunda etapa (FAISS único) esto se degrada
            # a boost. Huellas validadas $0 2026-11-24 (scripts/_mine_nom004.py):
            # idx 19135 (4.1.1 info obligatoria de la etiqueta), 19113 (1.2 debe
            # incorporarse ANTES de la internación = consecuencia en aduana).
            "tag": "nom004_etiquetado_textil",
            "patron": (r"nom.?004|etiquetado (textil|de (productos )?textiles|de (la )?ropa|de prendas)|"
                       r"etiqueta.{0,40}(ropa|prenda|textil|uniforme|vestir)|"
                       r"(ropa|prendas?|textiles?|uniformes?).{0,40}(etiqueta|etiquetado)"),
            "golds": [
                {"doc": "NOM_004_SCFI_2006", "rama": "COMEX",
                 "huella": "deben ostentar la siguiente informacion en forma legible",
                 "max": 2},
                {"doc": "NOM_004_SCFI_2006", "rama": "COMEX",
                 "huella": "debe incorporarse antes de su internacion al pais",
                 "max": 1},
            ],
        },
    ],
}

_COMPILADO: Dict[str, List[dict]] = {
    rama: [{**esc, "_re": re.compile(esc["patron"])} for esc in escenarios]
    for rama, escenarios in ESCENARIOS_POR_RAMA.items()
}


def detectar_escenarios(query: str, rama: str) -> List[dict]:
    """Devuelve la lista de escenarios DISPARADOS por la query para esa rama.
    Lista vacía si la rama no tiene léxico (vial/otras) o nada matchea →
    el caller no hace nada (pipeline byte-idéntico)."""
    escenarios = _COMPILADO.get(str(rama or "").strip().upper())
    if not escenarios:
        return []
    texto = _norm(query)
    return [esc for esc in escenarios if esc["_re"].search(texto)]


def gold_coincide(reg: dict, gold: dict) -> bool:
    """True si el registro (chunk de metadata.json) satisface el gold:
    documento exacto + huella contenida en el texto normalizado
    + filtro opcional de artículo (normalizado, sin punto final)."""
    if str(reg.get("documento", "")) != gold["doc"]:
        return False
    art_filtro = gold.get("art")
    if art_filtro:
        art_reg = _norm(reg.get("articulo", "")).rstrip(".")
        if art_reg != _norm(art_filtro).rstrip("."):
            return False
    return _norm(gold["huella"]) in _norm(reg.get("texto", ""))
