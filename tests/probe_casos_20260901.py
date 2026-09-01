#!/usr/bin/env python3
"""
probe_casos_20260901.py — Diagnóstico $0 (solo embeddings locales, sin API):
¿el retrieval de las ramas EXISTENTES recupera el doc-núcleo para los 12 casos
reales de la batería 2026-09-01? Usa buscar() con _skip_reranker + _query_override
(sin Haiku/Sonnet). Veredicto por caso: HIT si doc_nucleo en top-12, MISS si no.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import search  # noqa: E402

CASOS = [
    # ---- CONSUMIDOR (LFPC + CCF) ----
    {"id": "CON1", "rama": "CONSUMIDOR",
     "q": "La empresa canceló órdenes de compra por un error de precio publicado en el comercio electrónico; la oferta pública y el error manifiesto en la voluntad conforme a la Ley Federal de Protección al Consumidor",
     "nucleo": ["LFPC"]},
    {"id": "CON2", "rama": "CONSUMIDOR",
     "q": "Contrato de adhesión con renovación automática sin consentimiento expreso del consumidor, registro ante PROFECO y cláusulas abusivas",
     "nucleo": ["LFPC"]},
    {"id": "CON3", "rama": "CONSUMIDOR",
     "q": "Acción colectiva de consumidores por defecto de fabricación, bonificación del veinte por ciento y legitimación de PROFECO",
     "nucleo": ["LFPC", "Codigo_Federal_de_Procedimientos_Civiles"]},
    # ---- FISCAL-SAT (CFF, RMF, LISR, LIVA) ----
    {"id": "FIS1", "rama": "FISCAL-SAT",
     "q": "Restricción temporal del certificado de sello digital por proveedor en la lista de operaciones inexistentes, procedimiento de aclaración y restablecimiento",
     "nucleo": ["Codigo_Fiscal_Federacion"]},
    {"id": "FIS2", "rama": "FISCAL-SAT",
     "q": "Materialidad y razón de negocios de las deducciones de servicios de consultoría en visita domiciliaria, carga probatoria del contribuyente",
     "nucleo": ["Ley_ISR", "Codigo_Fiscal_Federacion"]},
    {"id": "FIS3", "rama": "FISCAL-SAT",
     "q": "Acreditamiento de IVA en operaciones con proveedor publicado en la lista definitiva de operaciones inexistentes, autocorrección y plazos",
     "nucleo": ["Codigo_Fiscal_Federacion", "Ley_IVA"]},
    # ---- COMEX ----
    {"id": "CMX1", "rama": "COMEX",
     "q": "Faltante de inventario en visita de inspección a planta IMMEX, regularización voluntaria y suspensión del programa",
     "nucleo": ["Ley_Aduanera", "Decreto_IMMEX_reforma_2020"]},
    {"id": "CMX2", "rama": "COMEX",
     "q": "Verificación de origen bajo el tratado entre México Estados Unidos y Canadá, valor de contenido regional y procedimiento de impugnación",
     "nucleo": ["TMEC_04_ESP_Reglas_de_Origen_CLEAN_Junio_2020"]},
    {"id": "CMX3", "rama": "COMEX",
     "q": "Valor de transacción entre partes vinculadas rechazado por la aduana y métodos de valoración sustitutivos",
     "nucleo": ["Ley_Aduanera"]},
    # ---- CORPORATIVO ----
    {"id": "COR1", "rama": "CORPORATIVO",
     "q": "Emisión de acciones con derechos patrimoniales y voto restringido para mantener el control en una sociedad anónima frente a inversión extranjera",
     "nucleo": ["Ley_General_de_Sociedades_Mercantiles", "Ley_de_Inversion_Extranjera"]},
    {"id": "COR2", "rama": "CORPORATIVO",
     "q": "Fideicomiso para adquirir inmuebles en zona restringida por sociedad extranjera conforme a la Ley de Inversión Extranjera",
     "nucleo": ["Ley_de_Inversion_Extranjera"]},
    {"id": "COR3", "rama": "CORPORATIVO",
     "q": "Fusión de sociedades mercantiles y responsabilidad solidaria por créditos fiscales, requisitos de la ley general de sociedades mercantiles",
     "nucleo": ["Ley_General_de_Sociedades_Mercantiles"]},
]


def main():
    print("=" * 78)
    print("PROBE CASOS 2026-09-01 — retrieval $0 (sin API)")
    print("=" * 78)
    hits = miss = 0
    detalle = []
    for c in CASOS:
        try:
            chunks = search.buscar(
                c["q"], top_k=12, filtro_ciudad=c["rama"], verbose=False, api_key="",
                _query_override=c["q"], _skip_reranker=True, _es_escudo=True,
            )
            docs = []
            for it in chunks:
                d = str(it.get("chunk", {}).get("documento", ""))
                if d and d not in docs:
                    docs.append(d)
        except Exception as e:
            docs = []
            print(f"  ERROR {c['id']}: {e}")

        def _m(nucleo, d):
            n, dd = nucleo.lower(), d.lower()
            return dd == n or dd.startswith(n) or n[:12] in dd

        encontrados = [n for n in c["nucleo"] if any(_m(n, d) for d in docs)]
        ok = len(encontrados) > 0
        if ok:
            hits += 1
        else:
            miss += 1
        estado = "HIT " if ok else "MISS"
        print(f"  [{estado}] {c['id']} ({c['rama']}): nucleo={c['nucleo']} "
              f"encontrados={encontrados}")
        print(f"         docs_top: {docs[:4]}")
        detalle.append({"id": c["id"], "rama": c["rama"], "ok": ok,
                        "encontrados": encontrados, "docs_top": docs[:4]})
    print("-" * 78)
    print(f"RESUMEN: {hits} HIT / {miss} MISS de {len(CASOS)}")
    return 0 if miss == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
