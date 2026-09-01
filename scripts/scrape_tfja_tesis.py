#!/usr/bin/env python3
"""
scrape_tfja_tesis.py — Scraper de jurisprudencia TFJA.
======================================================
El TFJA usa un formulario Django POST tradicional con CSRF token.
No hay API JSON publica — es scraping HTML directo.

Fuente: https://www.tfja.gob.mx/cesmdfa/sctj/

ESTRUCTURA DE SALIDA:
  corpus/<RAMA>_JURIS/raw/tesis_tfja_<rama_lower>.jsonl
  corpus/<RAMA>_JURIS/raw/tesis_tfja_<rama_lower>_meta.json

Un documento por linea con campos:
  id_tesis, clave, rubro, texto, materia, sala_pleno, referencia,
  epoca, tipo (siempre "tesis"), organo ("TFJA"), rama, termino_busqueda

Epocas modernas del TFJA:
  IX = Novena (Enero 2022 a la fecha)
  VIII = Octava (Agosto 2016 a Diciembre 2021)

Uso:
  venv/bin/python scripts/scrape_tfja_tesis.py --rama COMEX
  venv/bin/python scripts/scrape_tfja_tesis.py --rama FISCAL-SAT
  venv/bin/python scripts/scrape_tfja_tesis.py --rama COMEX --dry-run
"""
from __future__ import annotations
import argparse, json, re, time, os, sys
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ---------------------------------------------------------------------------
# Configuracion por rama
# ---------------------------------------------------------------------------
RAMA_CONFIG = {
    "COMEX": {
        # IX + VIII: RGCE anual, criterios pre-2016 sobre fracciones derogadas = riesgo
        "epocas": ["9", "8"],
        "terminos": ["comercio exterior", "ley aduanera", "aduanero",
                     "clasificacion arancelaria", "importacion exportacion",
                     "IMMEX decreto", "fracciones arancelarias",
                     "pedimento aduanal", "VUCEM"],
        "out_dir": ROOT / "corpus" / "COMEX_JURIS" / "raw",
        "out_file": "tesis_tfja_comex.jsonl",
    },
    "FISCAL-SAT": {
        # IX + VIII + VII: Séptima Época TFJA (2011-2016) tiene criterios
        # sobre CFF y procedimientos fiscales que siguen siendo referencia.
        "epocas": ["9", "8", "7"],
        "terminos": ["codigo fiscal federacion", "impuesto sobre la renta",
                     "impuesto al valor agregado", "IEPS",
                     "determinacion contribuciones", "devolucion fiscal",
                     "caducidad prescripcion fiscal", "multa fiscal",
                     "recurso de revocacion SAT"],
        "out_dir": ROOT / "corpus" / "FISCAL_JURIS" / "raw",
        "out_file": "tesis_tfja_fiscal.jsonl",
    },
    # Plantilla ramas futuras:
    # (ninguna pendiente)
    "CORPORATIVO": {
        # IX + VIII + VII: contratos/M&A — principios estables. El TFJA ve poca
        # materia societaria (es administrativa-fiscal), pero sí: competencia
        # económica, propiedad industrial (IMPI), concursos mercantiles.
        "epocas": ["9", "8", "7"],
        "terminos": ["propiedad industrial", "instituto mexicano de la propiedad industrial",
                     "competencia economica", "concurso mercantil",
                     "sociedades mercantiles", "comision federal de competencia",
                     "marcas registros", "titulos de credito", "acta constitutiva"],
        "out_dir": ROOT / "corpus" / "CORPORATIVO_JURIS" / "raw",
        "out_file": "tesis_tfja_corporativo.jsonl",
    },
    "LABORAL": {
        # IX + VIII: solo criterios administrativos laborales post-reforma 2019.
        # La justicia del trabajo en SCJN; el TFJA ve IMSS/INFONAVIT/sanciones STPS.
        "epocas": ["9", "8"],
        "terminos": ["ley federal del trabajo", "seguro social imss",
                     "infonavit", "multa laboral", "inspeccion del trabajo",
                     "riesgos de trabajo", "subcontratacion registro"],
        "out_dir": ROOT / "corpus" / "LABORAL_JURIS" / "raw",
        "out_file": "tesis_tfja_laboral.jsonl",
    },
    "CONSUMIDOR": {
        # IX + VIII + VII: multas PROFECO y procedimientos del consumidor son
        # materia administrativa del TFJA.
        "epocas": ["9", "8", "7"],
        "terminos": ["procuraduria federal del consumidor", "PROFECO",
                     "ley federal de proteccion al consumidor",
                     "contratos de adhesion", "clausulas abusivas",
                     "derechos del consumidor", "garantia productos"],
        "out_dir": ROOT / "corpus" / "CONSUMIDOR_JURIS" / "raw",
        "out_file": "tesis_tfja_consumidor.jsonl",
    },
}

BASE_URL = "https://www.tfja.gob.mx"
BUSQUEDA_URL = f"{BASE_URL}/cesmdfa/sctj/busqueda-resultados/"
DETALLE_URL  = f"{BASE_URL}/cesmdfa/sctj/detalle-tesis/"


# ---------------------------------------------------------------------------
def limpiar_html(html: str) -> str:
    if not html:
        return ""
    txt = re.sub(r"<[^>]+>", " ", html)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def extraer_resultados(html: str) -> list[dict]:
    """Extrae filas de la tabla de resultados del HTML de la pagina de busqueda."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 4:
            continue
        materia = tds[0].get_text(strip=True)
        # Buscar el id_tesis en el form de la celda del identificador
        form_det = tds[1].find("form")
        id_tesis = None
        if form_det:
            # El campo puede llamarse detalle_identificador o detalle_id_tesis
            inp = (form_det.find("input", {"name": "detalle_identificador"}) or
                   form_det.find("input", {"name": "detalle_id_tesis"}))
            if inp:
                id_tesis = inp.get("value", "").strip()
        clave = tds[2].get_text(strip=True) if len(tds) > 2 else ""
        rubro = limpiar_html(str(tds[3])) if len(tds) > 3 else ""
        referencia = tds[4].get_text(strip=True) if len(tds) > 4 else ""
        sala_pleno = tds[5].get_text(strip=True) if len(tds) > 5 else ""
        if id_tesis or rubro:
            rows.append({
                "id_tesis": id_tesis,
                "clave": clave,
                "rubro": rubro,
                "materia": materia,
                "referencia": referencia,
                "sala_pleno": sala_pleno,
            })
    return rows


def extraer_total_paginas(html: str) -> int:
    """Extrae el numero total de paginas del HTML."""
    m = re.search(r"1 de (\d+)", html)
    if m:
        return int(m.group(1))
    return 1


def scrape_rama(rama: str, dry_run: bool = False, headless: bool = True):
    cfg = RAMA_CONFIG[rama]
    out_dir: Path = cfg["out_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / cfg["out_file"]

    # Cargar ya vistos (idempotente)
    vistos: set[str] = set()
    if out_path.exists():
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                    if d.get("id_tesis"):
                        vistos.add(str(d["id_tesis"]))
                    elif d.get("clave"):
                        vistos.add(d["clave"])
                except Exception:
                    pass
    print(f"[{rama}] Ya descargados: {len(vistos)} tesis")

    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        ctx = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/120.0.0.0 Safari/537.36",
        )
        page = ctx.new_page()

        # Inicializar sesion y obtener CSRF token
        print("  Inicializando sesion en TFJA...")
        page.goto(f"{BASE_URL}/cesmdfa/sctj/sctj-busqueda/",
                  wait_until="networkidle", timeout=30000)
        time.sleep(1)

        def get_csrf():
            return page.evaluate(
                "document.querySelector('[name=csrfmiddlewaretoken]')?.value || ''"
            )

        def post_busqueda(termino: str, epocas: list[str], pagina: int = 1,
                          extra_fields: dict | None = None) -> str:
            """Hace POST al buscador y devuelve el HTML de resultados."""
            csrf = get_csrf()
            if not csrf:
                # Recargar pagina de busqueda para obtener CSRF fresco
                page.goto(f"{BASE_URL}/cesmdfa/sctj/sctj-busqueda/",
                          wait_until="networkidle", timeout=20000)
                csrf = get_csrf()

            fd_parts = [
                f"csrfmiddlewaretoken={csrf}",
                f"texto={termino}",
                "textoRadioEg=textoFrase",
                "rubroRadioEg=rubroFrase",
                "rubro=",
                "materia=",
                "precedente=",
                "cve_tesis=",
                "sala_pleno=",
                "referencia=",
            ]
            for ep in epocas:
                fd_parts.append(f"checkSelectEg={ep}")
            if pagina > 1:
                fd_parts.append(f"input-pagina-siguiente={pagina}")
                fd_parts.append("cbp=siguiente")

            body = "&".join(
                f"{k}={v}" for part in fd_parts
                for k, v in [part.split("=", 1)]
            )

            result = page.evaluate(
                """([url, body, csrf]) => {
                    return fetch(url, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/x-www-form-urlencoded',
                            'X-CSRFToken': csrf
                        },
                        body: body
                    }).then(r => r.text());
                }""",
                [BUSQUEDA_URL, body, csrf]
            )
            return result

        def post_detalle(id_tesis: str, csrf: str, epocas: list[str],
                         busqueda_fields: dict) -> str:
            """Obtiene el detalle de una tesis especifica."""
            fd_parts = [
                f"csrfmiddlewaretoken={csrf}",
                f"detalle_identificador={id_tesis}",
                "detalle_rubroRadioEg=rubroFrase",
                "detalle_textoRadioEg=textoFrase",
                f"detalle_texto={busqueda_fields.get('texto', '')}",
                "detalle_rubro=",
                "detalle_materia=",
                "detalle_precedente=",
                "detalle_cve_tesis=",
                "detalle_sala_pleno=",
                "detalle_referencia=",
                "detalle_jurisprudencias=None",
            ]
            for ep in epocas:
                fd_parts.append(f"detalle_checkSelectEg={ep}")

            body = "&".join(
                f"{k}={v}" for part in fd_parts
                for k, v in [part.split("=", 1)]
            )
            result = page.evaluate(
                """([url, body, csrf]) => {
                    return fetch(url, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/x-www-form-urlencoded',
                            'X-CSRFToken': csrf
                        },
                        body: body
                    }).then(r => r.text());
                }""",
                [DETALLE_URL, body, csrf]
            )
            return result

        total_nuevos = 0

        for termino in cfg["terminos"]:
            print(f"\n  Buscando: '{termino}'...")

            # Primera pagina
            html_pag1 = post_busqueda(termino, cfg["epocas"], pagina=1)
            total_pags = extraer_total_paginas(html_pag1)
            rows_p1 = extraer_resultados(html_pag1)
            print(f"    Total paginas: {total_pags}, resultados p1: {len(rows_p1)}")

            if dry_run:
                for r in rows_p1[:3]:
                    print(f"      id={r['id_tesis']} | {r['rubro'][:80]}")
                continue

            all_rows = list(rows_p1)
            for pag in range(2, total_pags + 1):
                html_pag = post_busqueda(termino, cfg["epocas"], pagina=pag)
                rows = extraer_resultados(html_pag)
                all_rows.extend(rows)
                time.sleep(0.5)

            nuevos = 0
            csrf_actual = get_csrf()
            for row in all_rows:
                key = row.get("id_tesis") or row.get("clave", "")
                if not key or key in vistos:
                    continue
                vistos.add(key)
                nuevos += 1
                total_nuevos += 1

                # Obtener texto completo
                texto = ""
                if row.get("id_tesis"):
                    try:
                        det_html = post_detalle(
                            row["id_tesis"], csrf_actual, cfg["epocas"],
                            {"texto": termino}
                        )
                        soup_det = BeautifulSoup(det_html, "html.parser")
                        # El texto suele estar en divs o parrafos despues del rubro
                        contenido = soup_det.find(id="contenido") or \
                                    soup_det.find(class_="tesis-texto") or \
                                    soup_det.find(class_="card-body")
                        if contenido:
                            texto = contenido.get_text(separator=" ", strip=True)
                        time.sleep(0.3)
                    except Exception as e:
                        print(f"    WARN detalle {row['id_tesis']}: {e}")

                registro = {
                    "id_tesis": row.get("id_tesis", ""),
                    "clave": row.get("clave", ""),
                    "rubro": row.get("rubro", ""),
                    "texto": texto,
                    "materia": row.get("materia", ""),
                    "sala_pleno": row.get("sala_pleno", ""),
                    "referencia": row.get("referencia", ""),
                    "epoca": "IX/VIII",
                    "organo": "TFJA",
                    "tipo": "tesis",
                    "rama": rama,
                    "termino_busqueda": termino,
                }
                with open(out_path, "a", encoding="utf-8") as fout:
                    fout.write(json.dumps(registro, ensure_ascii=False) + "\n")

            print(f"    {len(all_rows)} total, {nuevos} nuevos guardados")
            time.sleep(1)

        browser.close()

    meta = {
        "rama": rama,
        "total_tesis": len(vistos),
        "fuente": "Tribunal Federal de Justicia Administrativa - TFJA",
        "epocas": ["IX Novena (2022+)", "VIII Octava (2016-2021)"],
        "terminos_buscados": cfg["terminos"],
        "archivo": str(out_path),
    }
    meta_path = out_dir / cfg["out_file"].replace(".jsonl", "_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f"\n[{rama}] DONE: {len(vistos)} tesis -> {out_path}")
    return len(vistos)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scraper TFJA tesis")
    parser.add_argument("--rama", choices=list(RAMA_CONFIG), required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-headless", action="store_true")
    args = parser.parse_args()

    try:
        from bs4 import BeautifulSoup
    except ImportError:
        print("Instalando beautifulsoup4...")
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "beautifulsoup4", "-q"])
        from bs4 import BeautifulSoup

    scrape_rama(args.rama, dry_run=args.dry_run, headless=not args.no_headless)
