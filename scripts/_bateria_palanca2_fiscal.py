#!/usr/bin/env python3
"""_bateria_palanca2_fiscal.py — BATERIA PAGADA e2e (handoff FISCAL #4 §5 OPCION B).

Corre las 11 consultas FISCAL-SAT del handoff #3 §6 por el PATH DE PRODUCCION escudo
EXACTO (replica app_legal.consultar_rag verbatim): buscar_con_evaluacion (con Palanca 2
ACTIVA + traduccion Haiku ON, key de produccion) -> generar_respuesta (Claude Sonnet).

Verifica por query:
  - RESPONDE sustantivo (no declina)  -> heuristica de decline + longitud
  - CITA LEY como fundamento          -> regex 'Articulo N' de un doc-ley
No usa juris (TAREA C no implementada). Imprime reporte compacto + guarda verbatim a
tests/reporte_palanca2_fiscal.txt (regla AGENTS.md #6: evidencia embebida).

GASTA (~$0.10-0.30). Autorizado por el usuario (A+B).
Uso: ./venv/bin/python scripts/_bateria_palanca2_fiscal.py
"""
import os, re, sys, time, json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
try:
    from dotenv import load_dotenv
    load_dotenv(BASE / ".env", override=True)
except ImportError:
    pass

API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
if not API_KEY:
    print("ERROR: ANTHROPIC_API_KEY vacia (.env). No puedo correr la bateria pagada.")
    sys.exit(1)

import search as search_mod
RAMA = "FISCAL-SAT"
MODELO = "claude-sonnet-4-6"

# Las 11 consultas del handoff #3 §6 (mismas que _diag_ranking_fiscal.py).
QUERIES = [
    ("V1", "Estoy redactando un amparo indirecto contra un embargo precautorio del SAT"),
    ("V2", "cuales son las obligaciones del regimen simplificado de confianza"),
    ("V3", "Estoy preparando un recurso de revocacion por un credito fiscal"),
    ("N1", "Estoy redactando un dictamen corporativo-fiscal para una fusion de empresas, donde la "
           "sociedad absorbida tiene perdidas fiscales millonarias pendientes de amortizar, pero "
           "habra un cambio de control accionario. Con base en la Ley del ISR y el CFF, en que casos "
           "especificos la autoridad presume que el cambio de socios tiene como unico fin la "
           "amortizacion de perdidas y que excepciones proceden para no perder el derecho a amortizarlas?"),
    ("N2", "Estoy elaborando una solicitud de devolucion de saldos a favor para una empresa "
           "constructora que acumulo IVA durante su periodo preoperativo, el cual el SAT se niega a "
           "devolver argumentando que aun no hay actos o actividades gravadas. Con base en la Ley del "
           "IVA, su Reglamento y los criterios aplicables del Tribunal Federal de Justicia "
           "Administrativa, que alternativas tiene el contribuyente para recuperar o acreditar ese IVA "
           "y que hitos marcan legalmente el fin del periodo preoperativo?"),
    ("N3", "Estoy preparando un amparo indirecto para proteger el patrimonio de un accionista "
           "minoritario al que el SAT le determino responsabilidad solidaria por adeudos fiscales de "
           "la persona moral. Con base en el Codigo Fiscal de la Federacion, que porcentaje exacto de "
           "participacion accionaria y que grado de control efectivo sobre la administracion de la "
           "sociedad debe demostrar forzosamente la autoridad para que proceda esta responsabilidad solidaria?"),
    ("N4", "Estoy armando el soporte documental para una demanda de nulidad, ya que el SAT nos rechazo "
           "la deduccion de cuentas por cobrar con mas de un ano de antiguedad que resultaron "
           "incobrables. Con base en la Ley del ISR y la Resolucion Miscelanea Fiscal (RMF) vigente, "
           "cual es el procedimiento exacto de aviso de deduccion que se le debe dar al deudor y que "
           "acciones extrajudiciales o judiciales exige la ley para demostrar la 'imposibilidad "
           "practica de cobro' dependiendo del monto adeudado?"),
    ("N5", "Estoy contestando una resolucion definitiva donde la autoridad, en ejercicio de sus "
           "facultades de comprobacion, desconocio los efectos fiscales de una reestructura corporativa "
           "argumentando que carece de 'razon de negocios' y genera un beneficio fiscal indebido. Con "
           "base en el articulo 5-A del CFF, que formalidades procesales (como la opinion del organo "
           "colegiado) debio agotar obligatoriamente la autoridad antes de emitir la resolucion y que "
           "elementos financieros sirven para demostrar la existencia de un beneficio economico cuantificable?"),
    ("N6", "Estoy redactando la contestacion a una auditoria donde el SAT rechaza la deduccion por "
           "pagos a residentes en el extranjero por concepto de asistencia tecnica, argumentando que no "
           "se materializo el servicio. Con base en la Ley del ISR, el CFF y las reglas sobre los "
           "Tratados para Evitar la Doble Tributacion, que requisitos documentales exactos se exigen "
           "para acreditar la prestacion real del servicio y validar la aplicacion de una tasa de "
           "retencion reducida o nula?"),
    ("N7", "Estoy formulando un recurso de revocacion contra una multa impuesta a mi cliente, un "
           "despacho contable, por supuestamente no revelar un esquema reportable general. Con base en "
           "el Titulo Sexto del Codigo Fiscal de la Federacion y la Resolucion Miscelanea Fiscal "
           "vigente, que caracteristicas o filtros tecnicos obligan a revelar un esquema y que "
           "argumentos legales sirven para clasificar la estrategia implementada como un esquema "
           "personalizado no sujeto a reporte masivo?"),
    ("N8", "Estoy armando un alegato contra un credito fiscal donde el SAT exige el pago de retenciones "
           "de IVA omitidas por la contratacion de servicios especializados de mantenimiento. Con base "
           "en la Ley del IVA, la Ley Federal del Trabajo y la normatividad aplicable al REPSE, cuales "
           "son los supuestos estrictos en los que el contratante esta obligado a verificar el "
           "cumplimiento fiscal del contratista para acreditar el IVA y que elementos contractuales "
           "desvirtuan la presuncion de que se puso personal a disposicion del cliente?"),
    # P1 (HANDOFF FISCAL _10 §4.A) — replay de la consulta 5 que estampó una FUENTE
    # numérica huérfana ('Art. 80 Ley ISR') grounded solo por la tesis del pool.
    # Debe seguir RESPONDIENDO (grounded por clave-aware) y la respuesta NO debe
    # estampar una 'FUENTE: Art. N' cuyo N no esté en el contexto (poda P1).
    ("P1", "Estoy elaborando los conceptos de impugnacion para un juicio de nulidad, ya que el "
           "SAT rechazo la deduccion de gastos fuertes en estrategias de marketing digital y "
           "viaticos, alegando que no son estrictamente indispensables. Que criterio de la SCJN "
           "puedo invocar y como acredito la vinculacion causal con la generacion de ingresos?"),
]

# Heuristica de decline: frases tipicas de "no tengo informacion suficiente".
DECLINE_PATS = [
    r"no (cuento|dispongo|tengo) con (informaci|element|fundament)",
    r"no (puedo|es posible) (responder|proporcionar|brindar)",
    r"no (se|puede) (encontr|localiz|identific)",
    r"informaci[oó]n (disponible )?(es )?insuficiente",
    r"no (aparece|figura|se localiza) en (el|los) (context|fragment|document)",
    r"fuera del (alcance|contexto|corpus)",
    r"te sugiero consultar (a|con) un",
]
CITA_LEY_PAT = re.compile(r"[Aa]rt[íi]culo\s+\d+", re.UNICODE)

def clasifica(respuesta: str):
    r = (respuesta or "").strip()
    low = r.lower()
    declino = any(re.search(p, low) for p in DECLINE_PATS) and len(r) < 900
    cita_ley = bool(CITA_LEY_PAT.search(r))
    sustantivo = len(r) >= 400 and not declino
    return sustantivo, cita_ley, declino

def main():
    print("=" * 100)
    print(f"BATERIA PALANCA 2 — FISCAL-SAT e2e (Sonnet, key produccion). "
          f"PALANCA2_LEY_CRUDA_ESCUDO={getattr(search_mod,'PALANCA2_LEY_CRUDA_ESCUDO', '??')}")
    print("=" * 100)

    rep = []
    costo_total = 0.0
    n_ok = 0
    resumen = []
    for cid, q in QUERIES:
        print(f"\n[{cid}] {q[:80]}...")
        t0 = time.time()
        try:
            chunks, meta = search_mod.buscar_con_evaluacion(
                query=q, top_k=12, filtro_ciudad=RAMA, verbose=False, api_key=API_KEY)
            if meta.get("respuesta_directa"):
                respuesta = meta["respuesta_directa"]; uso = {}
            else:
                respuesta, uso = search_mod.generar_respuesta(
                    query=q, chunks=chunks, api_key=API_KEY,
                    modelo_llm=MODELO, meta_loop=meta)
        except Exception as e:
            import traceback
            print(f"   !! EXCEPCION: {type(e).__name__}: {e}")
            traceback.print_exc()
            resumen.append((cid, "EXCEPCION", 0.0))
            rep.append(f"[{cid}] EXCEPCION: {type(e).__name__}: {e}\nQUERY: {q}\n")
            continue
        dt = round(time.time() - t0, 1)
        costo = float(uso.get("costo_usd", 0.0) or 0.0)
        costo_total += costo
        sustantivo, cita_ley, declino = clasifica(respuesta)
        ok = sustantivo and cita_ley
        n_ok += int(ok)
        veredicto = "VERDE" if ok else ("DECLINA" if declino else "AMARILLO(sin-cita-ley)" if sustantivo else "ROJO")
        # docs/arts en top del pool para trazabilidad
        top = []
        for c in chunks[:6]:
            ch = c.get("chunk", {})
            top.append(f"{str(ch.get('documento',''))[:22]}:{ch.get('articulo','')}")
        print(f"   -> {veredicto} | sustantivo={sustantivo} cita_ley={cita_ley} declino={declino} "
              f"| {len(respuesta)}c ${costo:.4f} {dt}s")
        print(f"      top: {' '.join(top)}")
        resumen.append((cid, veredicto, costo))
        rep.append("=" * 90)
        rep.append(f"[{cid}] {veredicto} | costo=${costo:.4f} tok={uso.get('input_tokens',0)}+{uso.get('output_tokens',0)} | {dt}s")
        rep.append(f"QUERY: {q}")
        rep.append(f"TOP CHUNKS: {' '.join(top)}")
        rep.append(f"n_chunks={meta.get('n_chunks', len(chunks))} suficiente={meta.get('suficiente')} iter={meta.get('iteraciones', meta.get('intento'))}")
        rep.append("RESPUESTA:")
        rep.append(respuesta or "(vacia)")
        rep.append("")

    print("\n" + "=" * 100)
    print("RESUMEN")
    print("=" * 100)
    for cid, v, c in resumen:
        print(f"  {cid:4s} -> {v:22s} ${c:.4f}")
    print(f"\n  VERDES: {n_ok}/{len(QUERIES)}  |  COSTO TOTAL: ${costo_total:.4f}")

    out = BASE / "tests" / "reporte_palanca2_fiscal.txt"
    header = (f"BATERIA PALANCA 2 FISCAL-SAT | PALANCA2_LEY_CRUDA_ESCUDO="
              f"{getattr(search_mod,'PALANCA2_LEY_CRUDA_ESCUDO','??')} | VERDES {n_ok}/{len(QUERIES)} "
              f"| COSTO ${costo_total:.4f}\n\n")
    out.write_text(header + "\n".join(rep) + f"\n\nCOSTO TOTAL: ${costo_total:.4f}\n", encoding="utf-8")
    print(f"\nReporte verbatim -> {out}")

if __name__ == "__main__":
    main()
