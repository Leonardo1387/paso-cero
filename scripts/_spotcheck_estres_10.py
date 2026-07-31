#!/usr/bin/env python3
"""_spotcheck_estres_10.py -- GASTA (Haiku QE/reranker/evaluador + Sonnet).
Corre las 10 consultas de estres nuevas por su rama y guarda diagnostico en JSON.
Replica EXACTO el camino de app.py (buscar_con_evaluacion -> generar_respuesta).
"""
import os, sys, time, json
sys.path.insert(0, "/home/leoncio13_/code/paso-cero")
from dotenv import load_dotenv
load_dotenv("/home/leoncio13_/code/paso-cero/.env")
API = os.getenv("ANTHROPIC_API_KEY", "")
assert API, "sin ANTHROPIC_API_KEY"
import search as S

MODELO = "claude-sonnet-4-6"

QUERIES = [
 ("Q1-TMEC-origen-auto", "COMEX",
  "Actuando como clasificador arancelario, revisa el Capitulo 4 de Reglas de Origen del T-MEC. "
  "Detalla cuales son las condiciones de salto arancelario o el requisito de Valor de Contenido "
  "Regional (VCR) para que una mercancia automotriz sea considerada originaria de Norteamerica."),
 ("Q2-VUCEM-sellos", "COMEX",
  "Un cliente bloqueo sus sellos digitales al intentar firmar un pedimento. Basandote en el manual "
  "de creacion de sellos digitales de VUCEM y el manual de contingencias, redacta el paso a paso "
  "exacto que debe seguir el capturista privado para generar nuevos sellos y recuperar el acceso al portal."),
 ("Q3-cartaporte-nodos", "COMEX",
  "Segun el Instructivo del Complemento Carta Porte para Autotransporte y las actualizaciones de las "
  "RGCE para 2026, cuales son los nodos o campos obligatorios que, de omitirse en un traslado de "
  "mercancia de importacion por carretera federal, generarian una infraccion aduanera y fiscal?"),
 ("Q4-IMMEX-IVA", "COMEX",
  "Analiza el Decreto IMMEX y la Ley del IVA. Explicame cuales son los requisitos actuales para que "
  "una empresa maquiladora con programa IMMEX pueda aplicar el credito fiscal del 100% del IVA en sus "
  "importaciones temporales."),
 ("Q5-NOM-etiquetado", "COMEX",
  "Vamos a importar alimentos preenvasados. Consulta la NOM-051-SCFI-SSA1-2010 y la NOM-050. Enumera "
  "los 5 elementos graficos y de informacion comercial minimos que deben venir impresos en la etiqueta "
  "para evitar que la mercancia sea retenida en la aduana."),
 ("Q6-NotasNacionales-VI", "COMEX",
  "Revisa las Notas Nacionales de la TIGIE correspondientes a la Seccion VI de la Tarifa. Cuales son "
  "los criterios especificos que dicta la autoridad mexicana para diferenciar la clasificacion de un "
  "producto quimico puro frente a una mezcla en esta seccion?"),
 ("Q7-Anexo20-CFDI", "FISCAL-SAT",
  "Un proveedor nos emitio una factura con errores. Basandote estrictamente en la Guia de llenado del "
  "CFDI (Anexo 20), cual es la regla de validacion para el campo UsoCFDI y en que casos el SAT permite "
  "la cancelacion del comprobante sin aceptacion del receptor?"),
 ("Q8-RMF2026-anticipada", "FISCAL-SAT",
  "Analiza la primera Resolucion de Modificaciones a la RMF 2026 en su cuarta version anticipada. "
  "Identifica y resume las modificaciones mas relevantes que impacten directamente las obligaciones de "
  "reporte para los contribuyentes en materia de comercio exterior frente a la version del ano anterior."),
 ("Q9-LISR-residentes-ext", "FISCAL-SAT",
  "De acuerdo con la Ley del ISR y su Reglamento, cuales son los requisitos de deducibilidad para los "
  "pagos realizados a residentes en el extranjero por concepto de asistencia tecnica o regalias?"),
 ("Q10-CFF-revocacion", "FISCAL-SAT",
  "El SAT nos notifico una multa por no llevar la contabilidad conforme al Codigo Fiscal de la "
  "Federacion. Cruza la informacion del Codigo Fiscal de la Federacion y su Reglamento e indicame "
  "cuales son los plazos y medios de defensa legales (recurso de revocacion) que tiene el "
  "contribuyente para impugnar esta resolucion."),
]

def main():
    resultados = []
    total_cost = 0.0
    for tag, rama, q in QUERIES:
        print("\n" + "#" * 100)
        print(f"# {tag} [{rama}]")
        print("#" * 100)
        t0 = time.time()
        chunks, meta = S.buscar_con_evaluacion(query=q, filtro_ciudad=rama, verbose=False, api_key=API)
        if meta.get("respuesta_directa"):
            resp = meta["respuesta_directa"]; uso = {"costo_usd": 0.0}
        else:
            resp, uso = S.generar_respuesta(query=q, chunks=chunks, api_key=API, modelo_llm=MODELO, meta_loop=meta)
        dt = time.time() - t0
        c = uso.get("costo_usd", 0.0); total_cost += c
        docs = sorted({(ch.get("chunk") or ch).get("documento", "") if isinstance(ch, dict) else "" for ch in (chunks or [])})
        arts = sorted({str((ch.get("chunk") or ch).get("articulo", "")) for ch in (chunks or []) if isinstance(ch, dict)})
        print(f"[latencia {dt:.1f}s | costo ~${c:.4f} | chunks {len(chunks or [])} | suficiente={meta.get('suficiente')} bloqueado={meta.get('bloqueado')} iter={meta.get('iteraciones')}]")
        print(f"[docs recuperados: {docs}]")
        print("-" * 100)
        print(resp)
        resultados.append({
            "tag": tag, "rama": rama, "query": q, "respuesta": resp,
            "costo_usd": c, "latencia_s": round(dt, 1), "n_chunks": len(chunks or []),
            "docs_recuperados": docs, "articulos": arts,
            "suficiente": meta.get("suficiente"), "bloqueado": meta.get("bloqueado"),
            "iteraciones": meta.get("iteraciones"), "categoria": meta.get("categoria"),
        })
    out = "/home/leoncio13_/code/paso-cero/scripts/_diag_estres_10_out.json"
    json.dump({"resultados": resultados, "costo_total": round(total_cost, 4)},
              open(out, "w"), ensure_ascii=False, indent=2)
    print("\n" + "=" * 100)
    print(f"COSTO TOTAL ~${total_cost:.4f}")
    print(f"Guardado: {out}")

if __name__ == "__main__":
    main()
