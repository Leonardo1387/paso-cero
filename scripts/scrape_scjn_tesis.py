#!/usr/bin/env python3
"""
scrape_scjn_tesis.py — Scraper de jurisprudencia SCJN via su API interna.
=========================================================================
Usa Playwright para mantener la sesion con cookies/tokens Incapsula, luego
llama la API JSON directamente desde el contexto del browser.

ESTRUCTURA DE SALIDA:
  corpus/<RAMA>_JURIS/raw/tesis_scjn_<rama>.jsonl
  corpus/<RAMA>_JURIS/raw/tesis_scjn_<rama>_meta.json

Un documento por linea JSONL con campos:
  registro, rubro, texto, localizacion, claveTesis, epocaAbr, instanciaAbr,
  sala, fechaPublicacion, fuente, rama, tipo (siempre "tesis")

Uso:
  venv/bin/python scripts/scrape_scjn_tesis.py --rama COMEX
  venv/bin/python scripts/scrape_scjn_tesis.py --rama FISCAL-SAT
  venv/bin/python scripts/scrape_scjn_tesis.py --rama COMEX --dry-run
"""
from __future__ import annotations
import argparse, json, re, time, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ---------------------------------------------------------------------------
# Configuracion por rama
# ---------------------------------------------------------------------------
RAMA_CONFIG = {
    "COMEX": {
        # 12a + 11a: RGCE se publica anual, criterios pre-2021 sobre fracciones
        # o reglas ya derogadas generan riesgo de grounding incorrecto.
        "epocas": ["210", "200"],
        "terminos": ["comercio exterior", "aduanero", "aduanal", "ley aduanera",
                     "importacion", "exportacion", "IMMEX", "RGCE",
                     "nomenclatura arancelaria", "reglas de origen"],
        "out_dir": ROOT / "corpus" / "COMEX_JURIS" / "raw",
        "out_file": "tesis_scjn_comex.jsonl",
    },
    "FISCAL-SAT": {
        # 12a + 11a + 10a: CFF art.67 (caducidad), art.42 (facultades), LISR, LIVA
        # tienen nucleos estables desde 2011. La 10a Epoca tiene el criterio rector
        # que los abogados fiscales citan hoy. Omitirla empobrece el corpus.
        "epocas": ["210", "200", "100"],
        "terminos": ["derecho fiscal", "contribuciones", "CFF codigo fiscal",
                     "impuesto sobre la renta", "ISR", "IVA impuesto al valor agregado",
                     "IEPS", "SAT servicio administracion tributaria",
                     "determinacion de contribuciones", "devolucion saldo a favor"],
        "out_dir": ROOT / "corpus" / "FISCAL_JURIS" / "raw",
        "out_file": "tesis_scjn_fiscal.jsonl",
    },
    # Plantilla para ramas futuras:
    # "LABORAL": {
    #     "epocas": ["210", "200"],   # solo post-reforma 2019
    #     ...
    # },
    "CORPORATIVO": {
        # 12a + 11a + 10a: derecho societario/contratos/M&A — principios estables
        # (LGSM, CCom, LGTOC tienen núcleos que llevan décadas vigentes).
        # Casos reales de la batería 2026-09-01: acciones voto restringido,
        # fideicomiso zona restringida, responsabilidad solidaria en fusión.
        "epocas": ["210", "200", "100"],
        "terminos": ["sociedades mercantiles", "ley general de sociedades mercantiles",
                     "accionistas", "acciones voto restringido", "asamblea de accionistas",
                     "administrador unico", "acta constitutiva", "codigo de comercio",
                     "titulos de credito", "concurso mercantil",
                     "fusion de sociedades", "escision de sociedades",
                     "inversion extranjera", "propiedad industrial marcas"],
        "out_dir": ROOT / "corpus" / "CORPORATIVO_JURIS" / "raw",
        "out_file": "tesis_scjn_corporativo.jsonl",
    },
    "LABORAL": {
        # Solo 12a + 11a: la reforma laboral 2019 rompe criterios previos
        # (justicia laboral, outsourcing, vacaciones dignas).
        "epocas": ["210", "200"],
        "terminos": ["ley federal del trabajo", "despido injustificado",
                     "indemnizacion constitucional", "relacion laboral",
                     "subcontratacion outsourcing", "tribunales laborales",
                     "negociacion colectiva", "salario remuneracion",
                     "vacaciones dignas", "riesgos de trabajo"],
        "out_dir": ROOT / "corpus" / "LABORAL_JURIS" / "raw",
        "out_file": "tesis_scjn_laboral.jsonl",
    },
    "CONSUMIDOR": {
        # 12a + 11a + 10a: LFPC tiene núcleos estables (contratos de adhesión,
        # ofertas, garantías). Casos reales 2026-09-01: precio error manifiesto,
        # renovaciones automáticas, acciones colectivas.
        "epocas": ["210", "200", "100"],
        "terminos": ["ley federal de proteccion al consumidor", "PROFECO",
                     "contrato de adhesion", "clausulas abusivas",
                     "derechos del consumidor", "oferta publica",
                     "garantia de productos", "accion colectiva",
                     "renovacion automatica", "comercio electronico"],
        "out_dir": ROOT / "corpus" / "CONSUMIDOR_JURIS" / "raw",
        "out_file": "tesis_scjn_consumidor.jsonl",
    },
}

# Epocas SCJN por id:  210=12a (2021+), 200=11a (2021 transicion),
#                      100=10a (2011-2021), 5=9a (1995-2011)
# Criterio por area:
#   FISCAL-SAT / CORPORATIVO  -> 10a incluida (CFF/LISR/LIVA tienen nucleos estables)
#   COMEX / VIAL              -> solo 11a+12a (RGCE anual, multas cambian)
#   LABORAL (futuro)          -> solo 11a+12a (reforma 2019 rompe criterios previos)
PAGE_SIZE = 100   # max permitido por la API
BASE_URL = "https://sjf2.scjn.gob.mx"
API_BASE = f"{BASE_URL}/services/sjftesismicroservice/api/public"

# ---------------------------------------------------------------------------
def limpiar_html(html: str) -> str:
    if not html:
        return ""
    txt = re.sub(r"<[^>]+>", " ", html)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def scrape_rama(rama: str, dry_run: bool = False, headless: bool = True):
    cfg = RAMA_CONFIG[rama]
    out_dir: Path = cfg["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / cfg["out_file"]

    # Cargar registros ya descargados (idempotente)
    vistos: set[int] = set()
    if out_path.exists():
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                    vistos.add(int(d["registro"]))
                except Exception:
                    pass
    print(f"[{rama}] Ya descargados: {len(vistos)} tesis")

    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

    resultados_totales = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        ctx = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
        )
        page = ctx.new_page()

        # 1. Visitar el portal para establecer cookies Incapsula
        print("  Inicializando sesion en SCJN...")
        page.goto(f"{BASE_URL}/busqueda-principal-tesis", wait_until="networkidle", timeout=30000)
        time.sleep(2)

        # 2. Scraper de listado via API
        def api_post(endpoint: str, body: dict) -> dict:
            """POST a la API desde el contexto del browser (con cookies validas).
            FIX 2026-09-01: retry con backoff — Incapsula/servidor a veces devuelve
            cuerpo vacio ('Unexpected end of JSON input') en el primer request."""
            last_err: Exception = RuntimeError("api_post sin intentos")
            for intento in range(3):
                try:
                    result = page.evaluate(
                        """([url, body]) => {
                            return fetch(url, {
                                method: 'POST',
                                headers: {'Accept': 'application/json', 'Content-Type': 'application/json'},
                                body: JSON.stringify(body)
                            }).then(r => r.json());
                        }""",
                        [endpoint, body]
                    )
                    return result
                except Exception as e:
                    last_err = e
                    time.sleep(1.5 * (intento + 1))
            raise last_err

        def api_get(endpoint: str) -> dict:
            """GET a la API desde el contexto del browser."""
            result = page.evaluate(
                """([url]) => {
                    return fetch(url, {
                        headers: {'Accept': 'application/json'}
                    }).then(r => r.json());
                }""",
                [endpoint]
            )
            return result

        # 3. Iterar por termino de busqueda
        for termino in cfg["terminos"]:
            print(f"\n  Buscando: '{termino}'...")
            page_num = 0
            total_paginas = 1  # se actualiza en el primer request

            while page_num < total_paginas:
                body = {
                    "classifiers": [
                        {"name": "idEpoca", "value": cfg["epocas"],
                         "allSelected": False, "visible": False, "isMatrix": False},
                        {"name": "tipoDocumento", "value": ["1"],
                         "allSelected": False, "visible": False, "isMatrix": False},
                    ],
                    "searchTerms": [{
                        "expression": termino,
                        "fields": ["localizacionBusqueda", "rubro", "texto"],
                        "operator": "AND",
                    }],
                }
                url = f"{API_BASE}/tesis?page={page_num}&size={PAGE_SIZE}"
                try:
                    resp = api_post(url, body)
                except Exception as e:
                    print(f"    ERROR al buscar pagina {page_num}: {e}")
                    break

                if "error" in resp:
                    print(f"    API error: {resp}")
                    break

                documentos = resp.get("documents", [])
                total = resp.get("total", 0)
                total_paginas = resp.get("totalPage", max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE))

                if page_num == 0:
                    print(f"    Total encontrados: {total} (paginas: {total_paginas})")
                    if dry_run:
                        print("    [DRY-RUN] Primeros 3 rubros:")
                        for d in documentos[:3]:
                            print(f"      IUS={d.get('ius')} | {d.get('rubro','')[:80]}")
                        break

                nuevos = 0
                for doc in documentos:
                    ius = doc.get("ius")
                    if not ius or int(ius) in vistos:
                        continue
                    vistos.add(int(ius))
                    nuevos += 1

                    # Obtener detalle con texto completo
                    try:
                        detalle_url = (f"{API_BASE}/tesis/{ius}?"
                                       f"isSemanal=false&hostName={BASE_URL}")
                        det = api_get(detalle_url)
                        texto = limpiar_html(det.get("texto") or "")
                        rubro = limpiar_html(det.get("rubro") or doc.get("rubro", ""))
                        materias = det.get("materias") or doc.get("materias")
                        sala = det.get("sala") or doc.get("sala", "")
                    except Exception:
                        texto = ""
                        rubro = limpiar_html(doc.get("rubro", ""))
                        materias = None
                        sala = doc.get("sala", "")

                    registro = {
                        "registro": ius,
                        "rubro": rubro,
                        "texto": texto,
                        "localizacion": doc.get("localizacion", ""),
                        "claveTesis": doc.get("claveTesis", ""),
                        "epocaAbr": doc.get("epocaAbr", ""),
                        "instanciaAbr": doc.get("instanciaAbr", ""),
                        "sala": sala,
                        "fechaPublicacion": doc.get("fechaPublicacion", ""),
                        "fuente": doc.get("fuente", "Gaceta del Semanario Judicial de la Federación"),
                        "materias": materias,
                        "rama": rama,
                        "tipo": "tesis",
                        "termino_busqueda": termino,
                    }
                    resultados_totales.append(registro)

                    # Guardar progresivo
                    with open(out_path, "a", encoding="utf-8") as fout:
                        fout.write(json.dumps(registro, ensure_ascii=False) + "\n")

                    if nuevos % 20 == 0:
                        time.sleep(0.5)  # cortesia con el servidor

                print(f"    Pagina {page_num+1}/{total_paginas}: "
                      f"{len(documentos)} docs, {nuevos} nuevos guardados")
                page_num += 1
                time.sleep(0.3)

        browser.close()

    # Resumen final
    meta = {
        "rama": rama,
        "total_tesis": len(vistos),
        "fuente": "SCJN Semanario Judicial de la Federacion",
        "epocas": ["11a", "12a"],
        "terminos_buscados": cfg["terminos"],
        "archivo": str(out_path),
    }
    meta_path = out_dir / cfg["out_file"].replace(".jsonl", "_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"\n[{rama}] DONE: {len(vistos)} tesis -> {out_path}")
    return len(vistos)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scraper SCJN tesis")
    parser.add_argument("--rama", choices=list(RAMA_CONFIG), required=True)
    parser.add_argument("--dry-run", action="store_true",
                        help="Solo contar, no descargar texto completo")
    parser.add_argument("--no-headless", action="store_true",
                        help="Abrir browser visible (debug)")
    args = parser.parse_args()
    scrape_rama(args.rama, dry_run=args.dry_run, headless=not args.no_headless)
