#!/usr/bin/env python3
"""Descarga recursiva y OFFLINE-izada de los XSD oficiales del SAT para validar
CFDI 4.0 + complemento Carta Porte 3.1 con lxml, sin depender de la red en runtime.

- Parte de URLs semilla (Comprobante CFDI 4.0, TimbreFiscalDigital 1.1, CartaPorte 3.1).
- Sigue xs:import/xs:include (schemaLocation) recursivamente.
- Guarda cada XSD como archivo local con nombre = basename de la URL.
- Reescribe los schemaLocation a rutas locales (basename) para resolucion offline.
- Genera catalog.json {namespace/url -> archivo local} para trazabilidad.

Idempotente y reejecutable. $0 (solo red de descarga de esquemas publicos SAT/W3C).
"""
import os, re, sys, json, time, subprocess
import urllib.request
from urllib.parse import urljoin

OUT = os.path.join(os.path.dirname(__file__), "..", "xsd")
OUT = os.path.abspath(OUT)
os.makedirs(OUT, exist_ok=True)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")

SEEDS = [
    "http://www.sat.gob.mx/sitio_internet/cfd/4/cfdv40.xsd",
    "http://www.sat.gob.mx/sitio_internet/cfd/timbrefiscaldigital/TimbreFiscalDigitalv11.xsd",
    "http://www.sat.gob.mx/sitio_internet/cfd/CartaPorte/CartaPorte31.xsd",
]

visited = {}   # url -> local basename
schema_loc_re = re.compile(r'schemaLocation\s*=\s*"([^"]+)"')


def fetch(url, tries=3):
    # SAT bloquea http/urllib de forma inconsistente (403); forzar https y,
    # si urllib falla, caer a curl (probado que funciona con https+UA).
    https = url.replace("http://", "https://", 1)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(https, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    # fallback curl
    try:
        out = subprocess.run(
            ["curl", "-sS", "-m", "30", "-A", UA, "-L", https],
            capture_output=True, timeout=45)
        if out.returncode == 0 and out.stdout.strip().startswith(b"<?xml"):
            return out.stdout.decode("utf-8", errors="replace")
        last = RuntimeError(f"curl rc={out.returncode} head={out.stdout[:80]!r}")
    except Exception as e:
        last = e
    raise last  # type: ignore[misc]


def local_name(url):
    base = url.rstrip("/").split("/")[-1]
    if not base.endswith(".xsd"):
        base += ".xsd"
    return base


def crawl(url):
    if url in visited:
        return visited[url]
    print(f"GET {url}")
    text = fetch(url)
    base = local_name(url)
    # evitar colision de basenames distintos
    if base in visited.values() and visited.get(url) != base:
        # prefijo con hash corto del path
        import hashlib
        h = hashlib.sha1(url.encode()).hexdigest()[:6]
        base = f"{h}_{base}"
    visited[url] = base

    # resolver imports/includes
    def repl(m):
        loc = m.group(1)
        child_url = urljoin(url, loc)
        # solo seguir http(s)
        if child_url.startswith("http"):
            child_local = crawl(child_url)
            return f'schemaLocation="{child_local}"'
        return m.group(0)

    new_text = schema_loc_re.sub(repl, text)
    with open(os.path.join(OUT, base), "w", encoding="utf-8") as f:
        f.write(new_text)
    return base


def main():
    for s in SEEDS:
        crawl(s)
    catalog = {u: b for u, b in visited.items()}
    with open(os.path.join(OUT, "_catalog.json"), "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)
    print(f"\nOK: {len(visited)} XSD descargados en {OUT}")
    for u, b in sorted(catalog.items(), key=lambda x: x[1]):
        print(f"  {b:40s} <- {u}")


if __name__ == "__main__":
    main()
