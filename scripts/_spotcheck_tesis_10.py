#!/usr/bin/env python3
"""_spotcheck_tesis_10.py -- GASTA (Haiku QE/reranker/evaluador + Sonnet).

Bateria de 10 consultas de JURISPRUDENCIA (5 FISCAL-SAT + 5 COMEX) que el abogado
formulo el 2026-08-06. TODAS piden tesis/criterios de SCJN/TFJA/TCC. Su proposito es
validar de PUNTA A PUNTA el fix de "tesis=0 en pool_final" (sesion EVAL 2026-08-06):
  - Bug 2 (root cause, corregido): las tesis (score RRF x PESO_TESIS ~=0.02) eran
    aniquiladas por la membresia DETERMINISTA del reranker escudo (score-ley ~0.9).
    Fix: CUOTA_TESIS=2 slots reservados, reinsertados post-reranker (search.py).
  - Bug 1 (ya resuelto por patron): la respuesta se genera con generar_respuesta(),
    NO se lee de meta["respuesta"]. Este script usa el patron correcto (linea gen).

Verifica por query: n_chunks_tesis>=1 (idealmente 2) y que Sonnet CITE la tesis como
CRITERIO sin inventar claves. Replica EXACTO el camino de app_legal.py Modulo A
(buscar_con_evaluacion -> generar_respuesta).

Correr (tras OK de gasto):
  cd ~/code/paso-cero && venv/bin/python scripts/_spotcheck_tesis_10.py
Salida JSON: scripts/_diag_tesis_10_out.json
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
 # ---------------- FISCAL-SAT (5) ----------------
 ("F1-EFOS-materialidad", "FISCAL-SAT",
  "Estoy preparando un recurso de revocacion por un credito fiscal donde el SAT rechazo nuestras "
  "deducciones alegando que el proveedor es un EFO. Con base en el Codigo Fiscal de la Federacion y "
  "citando explicitamente los criterios jurisprudenciales recientes de la SCJN o del TFJA sobre la "
  "'materialidad de las operaciones', que pruebas documentales son indispensables para desvirtuar la "
  "presuncion del articulo 69-B?"),
 ("F2-congelamiento-cuentas", "FISCAL-SAT",
  "Estoy redactando un amparo indirecto contra un embargo precautorio de cuentas bancarias realizado "
  "durante una visita domiciliaria. Con base en el CFF, su reglamento y las tesis o jurisprudencias del "
  "Tribunal Federal de Justicia Administrativa (TFJA) aplicables, que criterios demuestran que la "
  "autoridad violo el principio de excepcionalidad y proporcionalidad de esta medida?"),
 ("F3-CSD-sellos", "FISCAL-SAT",
  "Estoy elaborando un caso de aclaracion por restriccion temporal de Certificados de Sello Digital. "
  "Con base en el CFF, la RMF vigente y los precedentes judiciales sobre la temporalidad y garantia de "
  "audiencia previa, cual es el plazo fatal para que restablezcan los sellos y que tesis me amparan "
  "ante la omision del SAT?"),
 ("F4-IVA-buenafe", "FISCAL-SAT",
  "Estoy armando un expediente para solicitar la devolucion de un saldo a favor de IVA negado por "
  "inconsistencias en la DIOT del proveedor. Con base en la Ley del IVA y la jurisprudencia de la SCJN "
  "sobre el principio de buena fe y las obligaciones de terceros, que argumentos sustentan que los "
  "errores de mi proveedor no deben anular mi derecho a la devolucion?"),
 ("F5-resp-solidaria", "FISCAL-SAT",
  "Estoy asesorando a un socio liquidador al que el SAT le quiere fincar responsabilidad solidaria por "
  "una empresa cerrada en 2023. Con base en el CFF y las tesis aisladas aplicables sobre la carga de la "
  "prueba en responsabilidad solidaria, que requisitos procesales exactos debio agotar el SAT antes de "
  "atacar su patrimonio personal?"),
 # ---------------- COMEX (5) ----------------
 ("C1-PAMA-caducidad", "COMEX",
  "Estoy redactando alegatos para desvirtuar un PAMA por supuesta subvaluacion en aduana. Con base en "
  "la Ley Aduanera, las RGCE y las jurisprudencias aplicables sobre la inmediatez, plazos o caducidad "
  "en el PAMA, que plazo exacto tengo para presentar pruebas y que tesis exigen la liberacion de la "
  "mercancia embargada?"),
 ("C2-IMMEX-certificacion", "COMEX",
  "Estoy en auditoria preventiva para una maquiladora con retornos fuera de tiempo, proxima a renovar "
  "su Certificacion IVA/IEPS. Con base en la Ley Aduanera, el Anexo 24 y los criterios de los "
  "tribunales colegiados sobre la cancelacion de programas de fomento, cuales son las causales exactas "
  "de cancelacion y como me defiendo legalmente antes del inicio de facultades?"),
 ("C3-origen-TMEC", "COMEX",
  "Estoy elaborando un dictamen tecnico para un cuestionario de verificacion de origen de EE. UU. sobre "
  "autopartes exportadas. Con base en el T-MEC, las Reglamentaciones Uniformes y las tesis sobre las "
  "facultades de comprobacion en origen de la autoridad aduanera, que porcentaje de VCR es exigible y "
  "que defensas judiciales existen ante un rechazo arbitrario?"),
 ("C4-clasif-NOMs", "COMEX",
  "Estamos por importar suplementos alimenticios y tenemos duda arancelaria. Con base en la LIGIE, la "
  "Ley Aduanera y las Normas Oficiales Mexicanas (NOMs) de informacion comercial y sanitaria aplicables "
  "(como la NOM-051 o similares), que regulaciones no arancelarias debo cumplir forzosamente y que "
  "articulo rige el procedimiento de consulta arancelaria para evitar multas?"),
 ("C5-regularizacion-maquinaria", "COMEX",
  "Estoy tramitando la regularizacion de maquinaria industrial extranjera sin pedimentos originales. "
  "Con base en la Ley Aduanera, las RGCE y las Normas Oficiales Mexicanas (NOMs) de seguridad o "
  "informacion comercial exigibles para maquinaria, cual es el procedimiento exacto para pagar "
  "contribuciones hoy y cumplir con la normatividad sin caer en presuncion de contrabando?"),
]


def _es_tesis(ch: dict) -> bool:
    reg = ch.get("chunk") if isinstance(ch, dict) and "chunk" in ch else ch
    return bool(
        (isinstance(ch, dict) and ch.get("_es_tesis"))
        or (isinstance(reg, dict) and str(reg.get("tipo", "")).strip().lower() == "tesis")
    )


def main():
    resultados = []
    total_cost = 0.0
    for tag, rama, q in QUERIES:
        print("\n" + "#" * 100)
        print(f"# {tag} [{rama}]")
        print("#" * 100)
        t0 = time.time()
        chunks, meta = S.buscar_con_evaluacion(query=q, filtro_ciudad=rama, verbose=False, api_key=API)
        # Bug 1: la respuesta NO esta en meta -> generarla explicitamente.
        resp, uso = S.generar_respuesta(query=q, chunks=chunks, api_key=API, modelo_llm=MODELO, meta_loop=meta)
        dt = time.time() - t0
        c = uso.get("costo_usd", 0.0); total_cost += c
        n_tesis = sum(_es_tesis(ch) for ch in (chunks or []))
        claves_tesis = sorted({
            ((ch.get("chunk") or ch).get("clave", "") if isinstance(ch, dict) else "")
            for ch in (chunks or []) if _es_tesis(ch)
        })
        docs = sorted({(ch.get("chunk") or ch).get("documento", "") if isinstance(ch, dict) else "" for ch in (chunks or [])})
        arts = sorted({str((ch.get("chunk") or ch).get("articulo", "")) for ch in (chunks or []) if isinstance(ch, dict)})
        print(f"[latencia {dt:.1f}s | costo ~${c:.4f} | chunks {len(chunks or [])} | TESIS={n_tesis} | "
              f"suficiente={meta.get('suficiente')} bloqueado={meta.get('bloqueado')} iter={meta.get('iteraciones')}]")
        print(f"[claves tesis en pool: {claves_tesis}]")
        print(f"[docs recuperados: {docs}]")
        print("-" * 100)
        print(resp)
        resultados.append({
            "tag": tag, "rama": rama, "query": q, "respuesta": resp,
            "costo_usd": c, "latencia_s": round(dt, 1), "n_chunks": len(chunks or []),
            "n_chunks_tesis": n_tesis, "claves_tesis": claves_tesis,
            "docs_recuperados": docs, "articulos": arts,
            "suficiente": meta.get("suficiente"), "bloqueado": meta.get("bloqueado"),
            "iteraciones": meta.get("iteraciones"), "categoria": meta.get("categoria"),
        })
    out = "/home/leoncio13_/code/paso-cero/scripts/_diag_tesis_10_out.json"
    total_tesis = sum(r["n_chunks_tesis"] for r in resultados)
    con_tesis = sum(1 for r in resultados if r["n_chunks_tesis"] > 0)
    json.dump({"resultados": resultados, "costo_total": round(total_cost, 4),
               "queries_con_tesis": con_tesis, "total_chunks_tesis": total_tesis},
              open(out, "w"), ensure_ascii=False, indent=2)
    print("\n" + "=" * 100)
    print(f"RESUMEN: {con_tesis}/10 queries con >=1 tesis en pool | {total_tesis} chunks-tesis totales")
    print(f"COSTO TOTAL ~${total_cost:.4f}")
    print(f"Guardado: {out}")


if __name__ == "__main__":
    main()
