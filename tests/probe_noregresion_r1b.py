#!/usr/bin/env python3
"""
PROBE DE NO-REGRESION ($0, sin Anthropic) para el fix R1b en validar_groundedness.

QUE VERIFICA
  El fix R1b cosecha numeros de articulo desde el TEXTO del chunk para repararlos
  cuando router/aeropuerto.py (o servicios_auxiliares.py) reescriben la metadata
  'articulo' a etiquetas no numericas (AERO-AMPARO/SCJN/DECRETO).

  RIESGO UNICO DE BUG NUEVO: el fix solo AGREGA articulos a arts_en_contexto, asi
  que NUNCA puede bloquear una respuesta que antes pasaba (un bloqueo->permitir es
  la unica direccion posible). El unico riesgo es que la regex de cosecha capture
  un numero ESPURIO (una referencia cruzada tipo 'articulo 44 de este reglamento',
  no el encabezado propio del chunk) y deje pasar una cita alucinada.

  Esta probe RECORRE TODAS las colecciones en disco ($0) y, por cada chunk, compara:
    - articulo de METADATA (sin prefijo AERO-/SA-/TABULADOR-)
    - numeros cosechados por la NUEVA regex desde el TEXTO
  Marca como SOSPECHA cualquier numero cosechado que NO sea el articulo propio del
  chunk (posible fuga de referencia cruzada). Cero sospechas = el fix no introduce
  un vector de alucinacion nuevo.

USO (en tu terminal, $0):
  cd /home/leoncio13_/code/paso-cero && ./venv/bin/python tests/probe_noregresion_r1b.py
"""
import os, re, sys
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
# Permite ejecutar la probe desde cualquier cwd: agrega la RAIZ del repo a sys.path.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from dotenv import load_dotenv; load_dotenv(".env")
except Exception:
    pass
import search as S

# Regex IDENTICA a la del fix R1b en validar_groundedness (mantener en sync).
# Solo encabezado estructural '[Art. N': los cross-refs en prosa no usan corchete.
_PAT_ART_TEXTO = re.compile(r"\[\s*art\.?\s*(\d+)", re.I)
_RE_PREF = re.compile(r"^(?:AERO|SA|TABULADOR)-", re.I)

def cosechar(texto: str):
    out = set()
    for m in _PAT_ART_TEXTO.finditer(texto or ""):
        if m.group(1):
            out.add(m.group(1))
    return out

def main():
    ciudades = S.listar_ciudades()
    if not ciudades:
        print("No hay colecciones (META_JSON vacio). Nada que verificar.")
        return 0
    print("=" * 78)
    print(f"PROBE NO-REGRESION R1b — {len(ciudades)} coleccion(es): {ciudades}")
    print("=" * 78)
    total_chunks = 0
    total_reparados = 0      # chunks cuyo numero real solo se obtiene del texto (lo que el fix ARREGLA)
    total_sospechas = 0      # numeros cosechados que NO son el articulo propio (riesgo de fuga)
    for ciudad in ciudades:
        try:
            _idx, regs, _info = S.cargar_indice(ciudad)
        except Exception as e:
            print(f"\n[{ciudad}] ERROR al cargar: {type(e).__name__}: {e}")
            continue
        print(f"\n[{ciudad}] n_chunks={len(regs)}")
        reparados = sospechas = 0
        for i, r in enumerate(regs):
            total_chunks += 1
            art_meta = _RE_PREF.sub("", str(r.get("articulo", "")).strip())
            texto = r.get("texto", "") or ""
            harvest = cosechar(texto)
            # extras = numeros cosechados que NO coinciden con el articulo propio del chunk
            extras = {n for n in harvest if n != art_meta}
            # ¿el articulo propio NO es numerico (relabel) pero el texto SI lo trae? => esto repara el fix
            meta_no_numerica = not art_meta.isdigit()
            if meta_no_numerica and harvest:
                reparados += 1
            if extras:
                sospechas += 1
                snip = re.sub(r"\s+", " ", texto)[:150]
                print(f"   SOSPECHA idx={i} art_meta={art_meta!r} cosechados={sorted(harvest)} extras={sorted(extras)}")
                print(f"            {snip}")
        total_reparados += reparados
        total_sospechas += sospechas
        print(f"   reparados_por_fix={reparados}  sospechas_fuga={sospechas}")
    print("\n" + "=" * 78)
    print(f"RESUMEN: chunks={total_chunks}  reparados_por_fix={total_reparados}  sospechas_fuga={total_sospechas}")
    if total_sospechas == 0:
        print("VEREDICTO: SIN REGRESION — la cosecha solo agrega el articulo PROPIO de cada")
        print("chunk; ningun numero espurio (referencia cruzada) se filtra. El fix es seguro.")
        return 0
    print("VEREDICTO: REVISAR las SOSPECHAS de arriba: la regex podria estar capturando")
    print("una referencia cruzada en vez del encabezado propio (posible fuga de cita).")
    return 1

if __name__ == "__main__":
    sys.exit(main())
