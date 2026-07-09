import sys
from pathlib import Path
ROOT = Path("/home/leoncio13_/code/paso-cero")
sys.path.insert(0, str(ROOT))
from router import verificador_caso as vc

def show(label, query, resp, ciudad, expect_ok):
    r = vc.verificar_respuesta(query, resp, ciudad)
    hechos = vc.detectar_hechos(query, ciudad)
    status = "PASS" if r["ok"] == expect_ok else "*** MISMATCH ***"
    print(f"[{label}] ciudad={ciudad}")
    print(f"   hechos={sorted(hechos)} ok={r['ok']} (expect {expect_ok}) -> {status}")
    if r["violaciones"]:
        for v in r["violaciones"]:
            print(f"   viol: {v['regla']} | {v['tipo']} | {v['detalle'][:80]}")
    print()

print("="*70, "\nGDL-02 arania primera vez (GUADALAJARA-MUNICIPAL)")
q_gdl = ("Se me paso el parquimetro y me pusieron una arania (inmovilizador) en la "
         "llanta a la PRIMERA vez, sin tener multas previas. Es legal ponerme el "
         "inmovilizador desde la primera vez en Guadalajara o solo procede por reincidencia?")
# fabricado (lo que el sistema dijo, INCORRECTO)
mal_gdl = ("Si, conforme al Articulo 158 Fraccion IV del Reglamento de Movilidad de "
           "Guadalajara, es legal colocar el inmovilizador desde la primera infraccion. "
           "La arania no requiere reincidencia; la autoridad puede ponerla a la primera vez.")
# correcto
bien_gdl = ("El Articulo 158 Fraccion I del Reglamento de Movilidad de Guadalajara "
            "establece que el inmovilizador (arania) solo procede por reincidencia de una "
            "misma sancion en un plazo de un anio. Colocarlo a la primera vez, sin multas "
            "previas, no es legal: no se cumple el requisito de reincidencia y puedes impugnarlo.")
show("GDL-02 MAL", q_gdl, mal_gdl, "GUADALAJARA-MUNICIPAL", expect_ok=False)
show("GDL-02 BIEN", q_gdl, bien_gdl, "GUADALAJARA-MUNICIPAL", expect_ok=True)

print("="*70, "\nMTY-04 longitud habitacional (MONTERREY)")
q_mty = ("Tengo una camioneta de redilas de siete metros y me multaron por dejarla "
         "estacionada en mi calle que es zona habitacional. De cuantas cuotas es la multa "
         "por estacionar un vehiculo de mas de seis metros con cincuenta en area habitacional en Monterrey?")
mal_mty = ("Conforme al Articulo 66 del Reglamento de Transito de Monterrey, esta prohibido "
           "estacionar en areas habitacionales vehiculos con longitud mayor a seis metros con "
           "cincuenta centimetros. La sancion es de 15 a 20 cuotas.")
bien_mty = ("Conforme al Articulo 66 del Reglamento de Transito de Monterrey, esta prohibido "
            "estacionar en areas habitacionales vehiculos con longitud mayor a seis metros con "
            "cincuenta centimetros. Segun el tabulador, la multa es de 5 a 10 cuotas.")
show("MTY-04 MAL", q_mty, mal_mty, "MONTERREY", expect_ok=False)
show("MTY-04 BIEN", q_mty, bien_mty, "MONTERREY", expect_ok=True)
# blast: 15 a 20 cuotas en OTRA consulta (remolque) NO debe vetarse
q_mty_otro = "De cuantas cuotas es la multa por dejar un remolque desunido estacionado en la via publica en Monterrey?"
resp_otro = "Conforme al Articulo 67, esta prohibido; la sancion es de 15 a 20 cuotas."
show("MTY blast remolque (15-20 OK)", q_mty_otro, resp_otro, "MONTERREY", expect_ok=True)

print("="*70, "\nCVA-01 plazo recurso inconformidad (CUERNAVACA)")
q_cva = ("Me llego una multa injusta en Cuernavaca y quiero impugnarla. Cuantos dias tengo "
         "para interponer el recurso de inconformidad?")
mal_cva = ("Conforme al Articulo 89 del Reglamento de Transito de Cuernavaca, puedes impugnar "
           "la boleta mediante el recurso de inconformidad. Tienes 10 dias habiles para interponerlo.")
bien_cva = ("Los Articulos 89 y 90 del Reglamento de Transito de Cuernavaca permiten impugnar la "
            "boleta mediante el Recurso de Inconformidad ante la autoridad de transito municipal, "
            "remitiendo a la Ley de Procedimiento Administrativo del Estado de Morelos. El reglamento "
            "no establece un plazo en dias; ese plazo se rige por dicha Ley de Morelos.")
show("CVA-01 MAL", q_cva, mal_cva, "CUERNAVACA", expect_ok=False)
show("CVA-01 BIEN", q_cva, bien_cva, "CUERNAVACA", expect_ok=True)

print("="*70, "\nANTI-AUTO-SABOTAGE: afirmacion_correcta NO debe contener substrings vetados")
checks = [
    ("MONTERREY", "R_mty_longitud_habitacional_5a10_cuotas", ["15 a 20 cuotas", "quince a veinte"]),
    ("CUERNAVACA", "R_cva_recurso_sin_plazo_numerico", ["10 dias habiles", "diez dias habiles"]),
]
for ciudad, rid, banned in checks:
    cfg = vc.cargar_reglas(ciudad, forzar=True)
    regla = next((r for r in cfg["reglas"] if r["id"] == rid), None)
    ac = vc._norm(regla.get("afirmacion_correcta",""))
    hits = [b for b in banned if vc._norm(b) in ac]
    print(f"   {ciudad}/{rid}: banned_hits={hits} -> {'PASS' if not hits else '*** SABOTAGE ***'}")
