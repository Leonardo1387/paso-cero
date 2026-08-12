#!/usr/bin/env python3
"""_poc_jerarquia_isr.py — PoC $0 NIVEL 1 (herencia jerarquica por posicion).
Extrae Ley_ISR.pdf en memoria (pdfplumber, mismo extractor que prod), localiza el
encabezado de SECCION del RESICO y confirma que 113-E..113-I lo heredan por posicion.
NO toca prod, NO llama API. Solo demuestra que el linaje es recuperable por posicion.
"""
import re, unicodedata, sys
import pdfplumber

PDF = "/home/leoncio13_/code/paso-cero/01-ocr/_input_bak_fiscal/Ley_ISR.pdf"

def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()

def main():
    with pdfplumber.open(PDF) as p:
        full = "\n".join((pg.extract_text() or "") for pg in p.pages)
    print("total chars extraidos:", len(full))
    n = norm(full)

    # 1) donde aparece la frase "simplificado de confianza"
    idxs = [m.start() for m in re.finditer("simplificado de confianza", n)]
    print("\nocurrencias 'simplificado de confianza':", len(idxs))
    for i in idxs[:12]:
        print("  @", i, "::", repr(full[max(0,i-70):i+40].replace("\n"," ")))

    # 2) buscar encabezados de SECCION en el texto
    print("\n--- encabezados SECCION detectados (linea que arranca con 'Seccion') ---")
    for m in re.finditer(r"(?im)^\s*secci[oó]n\s+[ivxlcdm0-9]+[^\n]*", full):
        print("  @", m.start(), "::", repr(m.group(0).strip()[:90]))

    # 3) posiciones de los headers de articulo 113-E..113-J (RESICO)
    print("\n--- headers de articulo 113-x (RESICO) ---")
    pat_art = re.compile(r"(?im)^Art(?:i|í)culo\s+(113-[A-J])\b[^\n]*")
    arts = [(m.group(1), m.start()) for m in pat_art.finditer(full)]
    for a, pos in arts:
        print(f"  {a} @ {pos}")

    # 4) EXTRACTOR DE LINAJE: pila de encabezados por posicion.
    #    Un encabezado estructural = linea "SECCION <rom>" / "CAPITULO <rom>" /
    #    "TITULO <rom>" seguida (misma o siguientes 1-2 lineas) de su titulo
    #    descriptivo en mayusculas. Se captura numero + titulo.
    hdr_pat = re.compile(
        r"(?im)^\s*(SECCI[OÓ]N|CAP[IÍ]TULO|T[IÍ]TULO)\s+"
        r"([IVXLCDM]+|\d+)\b[ \t]*\n+"
        r"([A-ZÁÉÍÓÚÑ][^\n]{3,120})"
    )
    headers = []
    for m in hdr_pat.finditer(full):
        tipo = m.group(1).upper()
        numero = m.group(2)
        titulo = re.sub(r"\s+", " ", m.group(3)).strip()
        # cortar el titulo si arranca metadata "Seccion adicionada DOF..."
        titulo = re.split(r"\b(Secci[oó]n|Cap[ií]tulo|T[ií]tulo|Art[ií]culo)\b\s+(adicionad|reformad|derogad)", titulo)[0].strip()
        headers.append((tipo, numero, titulo, m.start()))
    print(f"\n--- encabezados estructurales con titulo capturado: {len(headers)} ---")
    for t, num, tit, pos in headers:
        if "SIMPLIFICADO" in norm(tit).upper() or pos > 520000 and pos < 560000:
            print(f"  @{pos} {t} {num}: {tit[:70]!r}")

    # 5) HERENCIA POR POSICION: para cada 113-x, pila de headers vigentes
    print("\n--- HERENCIA POR POSICION (linaje vigente en cada 113-x) ---")
    ok = 0
    for a, pos in arts:
        prev = [h for h in headers if h[3] < pos]
        # linaje = ultimo TITULO + ultimo CAPITULO + ultima SECCION vigentes
        linaje_parts = {}
        for t, num, tit, hpos in prev:
            linaje_parts[t] = f"{t} {num} — {tit}"
        linaje = " / ".join(linaje_parts.get(k, "") for k in ("TÍTULO", "CAPÍTULO", "SECCIÓN") if linaje_parts.get(k))
        hereda = "simplificado de confianza" in norm(linaje)
        if hereda:
            ok += 1
        print(f"  {a}: {linaje[:95]!r}  hereda_RESICO={hereda}")
    print(f"\nRESULTADO PoC: {ok}/{len(arts)} chunks 113-x heredan 'Regimen Simplificado de Confianza' por posicion")
    print("EXITO" if ok == len(arts) and arts else "REVISAR")

if __name__ == "__main__":
    main()
