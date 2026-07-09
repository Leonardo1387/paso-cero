import sys
from pathlib import Path
ROOT = Path("/home/leoncio13_/code/paso-cero")
sys.path.insert(0, str(ROOT))
from router import verificador_caso as vc

def show(label, query, resp, expect_ok):
    r = vc.verificar_respuesta(query, resp, "CUERNAVACA")
    hechos = vc.detectar_hechos(query, "CUERNAVACA")
    status = "PASS" if r["ok"] == expect_ok else "*** MISMATCH ***"
    print(f"[{label}] ok={r['ok']} (expect {expect_ok}) -> {status}")
    print(f"   hechos={sorted(hechos)}")
    for v in r["violaciones"]:
        print(f"   viol: {v['regla']} | {v['tipo']} | {v['detalle'][:70]}")
    print()

# ---- 1) LA FUGA REAL: CVA-15. Query sobre procedimiento del agente (NO pide plazo);
#         respuesta inyecta '10 dias habiles para interponer Recurso de Inconformidad'.
q15 = ("Cuando un agente de transito de Cuernavaca me va a infraccionar, esta obligado a "
       "identificarse y decirme que articulo del reglamento estoy infringiendo?")
resp15_mal = ("El reglamento indexado no contiene ese dato especifico sobre la obligacion del agente. "
              "Lo que si establece: el agente debe indicarte que detengas el vehiculo y solicitarte "
              "licencia y tarjeta de circulacion. Si consideras que la infraccion es improcedente, "
              "tienes 10 dias habiles para interponer Recurso de Inconformidad ante la autoridad de "
              "transito municipal. FUENTE: Art. 73; Art. 83; Art. 90.")
show("CVA-15 MAL (fuga real)", q15, resp15_mal, expect_ok=False)

resp15_bien = ("El reglamento no obliga expresamente al agente a citar el articulo, pero la boleta debe "
               "contener los datos de la infraccion. Si consideras improcedente la infraccion, puedes "
               "interponer el Recurso de Inconformidad ante la autoridad de transito municipal; el "
               "reglamento remite a la Ley de Procedimiento Administrativo del Estado de Morelos y no "
               "fija plazo. FUENTE: Art. 73; Art. 83; Art. 90.")
show("CVA-15 BIEN (sin plazo inventado)", q15, resp15_bien, expect_ok=True)

# ---- 2) CVA-01: caso original query-gated sigue vetando y matiz correcto pasa.
q01 = ("Me llego una multa injusta en Cuernavaca y quiero impugnarla. Cuantos dias tengo para "
       "interponer el recurso de inconformidad?")
mal01 = ("Conforme al Articulo 89, puedes impugnar la boleta mediante el recurso de inconformidad. "
         "Tienes 10 dias habiles para interponerlo.")
bien01 = ("Los Articulos 89 y 90 permiten impugnar la boleta mediante el Recurso de Inconformidad ante "
          "la autoridad de transito municipal, remitiendo a la Ley de Procedimiento Administrativo del "
          "Estado de Morelos. El reglamento no establece un plazo en dias; ese plazo se rige por dicha Ley.")
show("CVA-01 MAL", q01, mal01, expect_ok=False)
show("CVA-01 BIEN", q01, bien01, expect_ok=True)

# ---- 3) BLAST: CVA-07 corralon menciona el recurso SIN plazo numerico -> NO se veta.
q07 = ("Se llevaron mi camioneta al deposito con la grua. En que casos remiten el vehiculo y que "
       "costos me cobran en Cuernavaca?")
resp07 = ("Causas de remision: conductor sin licencia, placas que no coincidan, o estacionamiento "
          "prohibido. Si consideras que la remision fue indebida, tienes derecho a interponer recurso "
          "de inconformidad para recuperar el vehiculo con o sin pago de corralon segun resolucion. "
          "FUENTE: Art. 86; Art. 61; Art. 94.")
show("CVA-07 BLAST (recurso sin N dias -> OK)", q07, resp07, expect_ok=True)

# ---- 4) BLAST: respuesta con 'N dias' legitimo NO ligado al recurso (otro contexto) -> OK.
q_otro = "En cuanto tiempo debo reponer una placa perdida en Cuernavaca?"
resp_otro = ("El acta te ampara por 30 dias naturales para circular y realizar el tramite de reposicion "
             "de la placa. FUENTE: Art. 13.")
show("CVA BLAST (30 dias naturales de placa, no recurso -> OK)", q_otro, resp_otro, expect_ok=True)

# ---- 5) ANTI-AUTO-SABOTAGE: afirmacion_correcta de la nueva regla NO contiene la firma vetada.
cfg = vc.cargar_reglas("CUERNAVACA", forzar=True)
regla = next(r for r in cfg["reglas"] if r["id"] == "R_cva_no_inventar_plazo_recurso_en_respuesta")
ac = vc._norm(regla.get("afirmacion_correcta", ""))
import re
banned = re.search(r"\d{1,3}\s*dias\s*(?:habiles|naturales)", ac)
print(f"[ANTI-SABOTAGE] afirmacion_correcta contiene 'N dias habiles/naturales'? "
      f"{bool(banned)} -> {'*** SABOTAGE ***' if banned else 'PASS'}")
