#!/usr/bin/env python3
"""
FASE A (HANDOFF #59) — Extraccion estructurada del Acuerdo 30/2026.

Lee el PDF de la Gaceta Oficial CDMX No.1877 (10 jun 2026) y extrae las dos
listas de oficiales autorizados para multar hacia un JSON determinista:

  PUNTO PRIMERO  -> via publica / equipo electronico portatil  (717 registros)
  PUNTO SEGUNDO  -> sistemas tecnologicos / fotomultas         (570 registros)

Salida: data/acuerdo_30_2026.json

$0 — no usa LLM. Solo pdfplumber (ya en venv) + regex determinista.
Idempotente: se puede re-correr sin efectos secundarios.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = BASE_DIR / "01-ocr" / "input" / "lista de quien te puede multar en cdmx.pdf"
OUT_PATH = BASE_DIR / "data" / "acuerdo_30_2026.json"

# Fila de la tabla: "  N   PLACA   APELLIDO1 APELLIDO2 NOMBRE(S)"
# PLACA = 4-7 digitos; NOMBRE = mayusculas + espacios (con acentos). No-greedy
# para que el $ multilinea no arrastre la fila siguiente.
_ROW_RX = re.compile(
    r"^\s*(\d+)\s+(\d+)\s+([A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ\s]+?)\s*$",
    re.MULTILINE,
)

# Marcadores REALES del cuerpo del Acuerdo (no los del indice/sumario de la Gaceta).
# El sumario menciona PRIMERO/SEGUNDO/TRANSITORIO en las primeras paginas; anclamos
# al encabezado que precede a la primera fila de datos para evitar esos falsos hits.
_ANCLA_PRIMERO = "PRIMERO. Se da a conocer"
_ANCLA_SEGUNDO = "SEGUNDO. Se da a conocer"
_ANCLA_TRANSITORIO = "TRANSITORIO"


def normalizar_nombre(s: str) -> str:
    """Lowercase + quitar acentos (NFKD -> ascii) + colapsar espacios.
    Permite matching 'garcia' == 'GARCÍA'."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def _extraer_filas(region: str) -> list:
    filas = []
    for num, placa, nombre in _ROW_RX.findall(region):
        nombre = re.sub(r"\s+", " ", nombre).strip()
        filas.append({
            "num": int(num),
            "placa": placa.strip(),
            "nombre": nombre,
            "nombre_norm": normalizar_nombre(nombre),
        })
    return filas


def main() -> int:
    if not PDF_PATH.exists():
        print(f"[ERROR] no existe el PDF: {PDF_PATH}", file=sys.stderr)
        return 2

    import pdfplumber

    with pdfplumber.open(str(PDF_PATH)) as pdf:
        alltext = "\n".join((pg.extract_text() or "") for pg in pdf.pages)

    # Split determinista por el ancla del PUNTO SEGUNDO (aparece 1 sola vez en el cuerpo).
    idx_seg = alltext.find(_ANCLA_SEGUNDO)
    if idx_seg < 0:
        print("[ERROR] no se encontro el ancla del PUNTO SEGUNDO", file=sys.stderr)
        return 3

    # PRIMERO: desde el ancla real (ultima aparicion antes de idx_seg) hasta idx_seg.
    idx_pri = alltext.rfind(_ANCLA_PRIMERO, 0, idx_seg)
    if idx_pri < 0:
        idx_pri = 0
    region_primero = alltext[idx_pri:idx_seg]

    # SEGUNDO: desde idx_seg hasta el primer TRANSITORIO que sigue al bloque de datos.
    idx_trans = alltext.find(_ANCLA_TRANSITORIO, idx_seg)
    region_segundo = alltext[idx_seg: idx_trans if idx_trans > 0 else len(alltext)]

    primero = _extraer_filas(region_primero)
    segundo = _extraer_filas(region_segundo)

    # Verificacion de integridad: numeracion secuencial 1..N sin huecos.
    def _seq_ok(filas):
        nums = [f["num"] for f in filas]
        return nums == list(range(1, len(nums) + 1))

    if not _seq_ok(primero):
        print(f"[WARN] PRIMERO numeracion no secuencial (n={len(primero)})", file=sys.stderr)
    if not _seq_ok(segundo):
        print(f"[WARN] SEGUNDO numeracion no secuencial (n={len(segundo)})", file=sys.stderr)

    data = {
        "acuerdo": "30/2026",
        "publicado": "2026-06-10",
        "vigente_desde": "2026-06-11",
        "abroga": "40/2024",
        "firmante": "Lic. Pablo Vázquez Camacho",
        "cargo_firmante": "Secretario de Seguridad Ciudadana CDMX",
        "fuente": "Gaceta Oficial CDMX No. 1877, 10 jun 2026",
        "fundamento_legal": "Art. 21 CPEUM; Arts. 59-60 Reglamento de Tránsito CDMX",
        "primero": primero,
        "segundo": segundo,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    total = len(primero) + len(segundo)
    print(f"PRIMERO: {len(primero)} | SEGUNDO: {len(segundo)} | Total: {total}")
    print(f"Escrito: {OUT_PATH}")

    if len(primero) != 717 or len(segundo) != 570:
        print(f"[WARN] conteos != esperados (717/570). Revisar el PDF/regex.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
