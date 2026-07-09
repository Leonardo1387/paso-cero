"""
_canary_nuevas_ciudades.py — Canary de las 3 ciudades nuevas: GDL, Cuernavaca, Monterrey.
GASTA ~$0.03-0.05 por consulta (Sonnet real, cache BYPASS).

Criterio PASS (sin gold definido aun):
  1. Respuesta sustantiva: len >= 200 caracteres.
  2. No contiene frases de abstension ("no se encontraron", "no tengo informacion",
     "no puedo responder", "no encontre documentos").
  3. Contiene al menos una referencia legal ("art", "reglamento", "ley", "fraccion",
     "capitulo", "titulo", "inciso", "parrafo").

Estos son CRITERIOS DE CALIDAD MINIMA, no gold answers. Revisa las respuestas
manualmente para validar groundedness antes de declarar produccion.

USO
  ./venv/bin/python scripts/_canary_nuevas_ciudades.py --si          # todas (25 queries, ~$0.75-$1.25)
  ./venv/bin/python scripts/_canary_nuevas_ciudades.py --si --ciudad GDL
  ./venv/bin/python scripts/_canary_nuevas_ciudades.py --si --ciudad CVA
  ./venv/bin/python scripts/_canary_nuevas_ciudades.py --si --ciudad MTY
  ./venv/bin/python scripts/_canary_nuevas_ciudades.py --si --max 3   # primeras 3 de cada ciudad
"""
import argparse
import os
import sys
import time as _t
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass


# ---------------------------------------------------------------------------
# QUERIES
# ---------------------------------------------------------------------------

CONSULTAS_GDL = [
    ("GDL-01", "scooter_banqueta",
     "Vengo en mi scooter electrico por la banqueta del centro de Guadalajara despacio porque "
     "hay mucha gente, pero un agente de movilidad me detuvo y me quiere multar diciendo que no "
     "puedo usar la acera. Que dice el reglamento municipal sobre si los microvehiculos pueden "
     "circular por la banqueta y en que casos nos obligan a bajarnos y caminar?"),

    ("GDL-02", "arana_primera_multa",
     "Me pusieron la arana inmovilizadora en Guadalajara porque se me vencio el tiempo del "
     "parquimetro. Es la primera vez que me pasa esto y no tengo ninguna otra infraccion "
     "registrada. Es legal que me inmovilicen el coche con la arana desde la primera multa "
     "segun las reglas de Guadalajara?"),

    ("GDL-03", "valet_robo_responsabilidad",
     "Deje mi carro con el servicio de Valet Parking de un restaurante en Guadalajara y cuando "
     "me lo entregaron vi que me robaron mi tablet de la guantera. El negocio tiene un letrero "
     "enorme que dice que no se hacen responsables por robos parciales o totales de pertenencias. "
     "El reglamento de Guadalajara realmente les permite deslindarse de esa responsabilidad si "
     "les deje mis llaves y existe un inventario?"),

    ("GDL-04", "permiso_estacionamiento_frente_casa",
     "Vivo en una calle de Guadalajara donde cobran estacionamiento con la aplicacion de "
     "parquimetros, pero mi casa no tiene cochera y tengo que dejar mi carro afuera todo el dia. "
     "Existe alguna forma de tramitar un permiso municipal temporal para estacionarme en la via "
     "publica frente a mi domicilio sin tener que pagar la tarifa de la app?"),

    ("GDL-05", "plaza_comercial_boleto_sellado",
     "Fui a una plaza comercial en Guadalajara a comprar unas cosas y tarde menos de dos horas. "
     "Al pagar el estacionamiento, me cobraron la tarifa completa sin ningun descuento a pesar "
     "de que llevaba mi boleto sellado por la tienda. Que regla especial establece el reglamento "
     "para los estacionamientos de centros comerciales respecto a las primeras dos horas con "
     "boleto sellado?"),

    ("GDL-06", "boleto_perdido_estacionamiento",
     "Perdi el boleto de un estacionamiento publico en Guadalajara. El encargado me quiere cobrar "
     "una multa carisima por extravio ademas del tiempo que estuvo el carro adentro. Que dice el "
     "reglamento municipal sobre como se calcula el costo por perder el boleto y que documentos "
     "me deben exigir para poder retirar mi coche?"),

    ("GDL-07", "velocidad_zona_hospital",
     "Iba manejando por una calle secundaria en Guadalajara cerca de un hospital y un oficial de "
     "movilidad me paro diciendo que iba a exceso de velocidad por circular a 25 kilometros por "
     "hora. Cual es la velocidad maxima permitida en Guadalajara en entornos escolares y zonas "
     "de equipamiento de salud segun la ultima reforma?"),

    ("GDL-08", "cajones_discapacidad_locales",
     "Quiero abrir un pequenio local comercial en Guadalajara y habilitar un estacionamiento "
     "exclusivo para mis clientes. El reglamento de movilidad me obliga a destinar un porcentaje "
     "especifico de cajones para personas con discapacidad o movilidad limitada y que pintura o "
     "color se debe usar para balizarlos?"),
]

CONSULTAS_CVA = [
    ("CVA-01", "alcoholimetro_sin_ticket",
     "Me detuvieron en un operativo de alcoholemia en Cuernavaca y sople. El oficial me dice que "
     "di positivo pero el aparato no arrojo ningun ticket impreso ni me lo firmo un medico. Que "
     "procedimiento oficial exige el reglamento de Cuernavaca cuando se usan instrumentos de "
     "medicion y que documentos deben entregarme para que la prueba sea valida?"),

    ("CVA-02", "inspeccion_preventiva_sin_infraccion",
     "Un policia vial en Cuernavaca me paro solo para revisarme los papeles de rutina, pero yo "
     "no cometi ninguna infraccion de transito. Tiene el oficial la facultad de detener la marcha "
     "de mi vehiculo unicamente para hacer una inspeccion preventiva de documentos segun las "
     "reglas de transito locales?"),

    ("CVA-03", "retencion_licencia_garantia",
     "Iba manejando mi coche particular por Cuernavaca y me infraccionaron por pasarme un alto. "
     "El oficial me quito mi licencia de conducir fisica y me dijo que se la queda de garantia "
     "para que vaya a pagar. Es legal que los agentes retengan la licencia de manejo o la placa "
     "para asegurar el pago de una multa en este municipio?"),

    ("CVA-04", "chaleco_repartidor",
     "Trabajo haciendo entregas de comida en mi moto en Cuernavaca. Un agente me detuvo y me "
     "quiere multar porque no traigo el chaleco fluorescente con el numero de placa impreso atras "
     "ni la calcomanias en el casco. Es obligatorio portar este chaleco y casco rotulado para los "
     "repartidores en Cuernavaca o hay alguna excepcion para los que somos particulares de paso?"),

    ("CVA-05", "preferencia_1x1_interseccion",
     "Llegue a un cruce en una colonia de Cuernavaca donde no hay semaforo ni senal de alto. Yo "
     "venia del lado izquierdo y choque contra un carro que venia por mi derecha porque ninguno "
     "de los dos freno. Como funciona legalmente la preferencia de paso bajo el programa 1X1 en "
     "intersecciones sin senalamiento en Cuernavaca?"),

    ("CVA-06", "recurso_impugnar_multa",
     "Me pusieron una multa de transito en Cuernavaca que considero completamente injusta y "
     "abusiva. Que recurso legal puedo interponer para impugnar la boleta de infraccion ante las "
     "autoridades municipales y de cuantos dias habiles dispongo para presentarlo?"),

    ("CVA-07", "grua_estacionamiento_legal_contingencia",
     "Deje mi carro bien estacionado en una calle permitida de Cuernavaca, pero cuando regrese "
     "ya no estaba porque hubo una contingencia vial de emergencia y se lo llevaron con grua al "
     "deposito. Tengo que pagar el costo de la grua y el corralon si mi carro estaba estacionado "
     "de manera legal antes de que ocurriera la contingencia?"),

    ("CVA-08", "velocidad_zona_escolar",
     "Iba conduciendo mi carro a las 2 de la tarde frente a una escuela en Cuernavaca a 25 "
     "kilometros por hora y me pararon para multarme por exceso de velocidad. Cual es el limite "
     "maximo de velocidad permitido en zonas escolares en este municipio y en que horarios "
     "especificos se debe respetar?"),
]

CONSULTAS_MTY = [
    ("MTY-01", "documentos_nuevos_cancelar_multa",
     "Me pusieron una multa de transito en Monterrey porque no traia la tarjeta de circulacion "
     "ni la licencia vigentes al momento de la detencion. Ya fui a tramitar mis papeles nuevos. "
     "Hay algun plazo legal para presentar mi documentacion vigente ante la Autoridad Municipal "
     "y que me cancelen el cobro de la multa?"),

    ("MTY-02", "retencion_docs_foraneo",
     "Un oficial de transito de Monterrey me detuvo por cometer una infraccion menor. Como mi "
     "carro trae placas de otro estado de la Republica, me retiro mi licencia de conducir y la "
     "tarjeta de circulacion fisicas alegando que es obligatorio para conductores foraneos. En "
     "que casos especificos permite el reglamento que el oficial retenga mis documentos personales?"),

    ("MTY-03", "queja_abuso_autoridad",
     "Quiero meter una inconformidad formal contra un agente de transito de Monterrey por un "
     "abuso de autoridad durante una parada vial. Ante que autoridad del municipio debo presentar "
     "mi queja y cuantos dias naturales tengo para interponerla antes de que se tenga por aceptada "
     "la sancion?"),

    ("MTY-04", "camioneta_redilas_longitud",
     "Tengo una camioneta de redilas grande que mide 7 metros de largo y la dejo estacionada por "
     "las noches afuera de mi casa en una zona habitacional de Monterrey. Los vecinos se quejan "
     "de que estorba. Existe alguna restriccion de longitud maxima en el reglamento municipal "
     "para estacionar vehiculos en areas residenciales?"),

    ("MTY-05", "television_copiloto_sancion",
     "Iba manejando por una avenida de Monterrey y el oficial me detuvo para multarme porque mi "
     "acompaniante llevaba una pantalla de television encendida en el tablero del asiento del "
     "copiloto. Esta prohibido por el reglamento de Monterrey conducir con un televisor encendido "
     "en el vehiculo y de cuantas cuotas de salario es la sancion?"),

    ("MTY-06", "carro_extranjero_no_ciudadano",
     "Vengo de visita a Monterrey desde Estados Unidos manejando mi carro con placas extranjeras "
     "y con mi permiso de importacion temporal vigente. El oficial me detuvo y me quiere quitar "
     "el carro alegando que yo no puedo manejarlo porque no soy ciudadano mexicano. Quienes estan "
     "autorizados legalmente para conducir un vehiculo extranjero en el municipio segun las normas "
     "de transito locales?"),

    ("MTY-07", "remolque_desunido_corralon",
     "Deje el remolque de mi lancha estacionado sobre la calle en Monterrey para liberar espacio "
     "en mi cochera, pero se lo llevo la grua al corralon porque no estaba acoplado a mi camioneta. "
     "Prohibe el reglamento de Monterrey estacionar remolques desunidos en la via publica?"),

    ("MTY-08", "arresto_ebriedad_conmutacion",
     "Me detuvieron en Monterrey conduciendo en estado de ebriedad y me quieren aplicar un arresto "
     "administrativo inconmutable de varias horas. Tengo derecho a solicitar que se conmute el "
     "arresto por servicio a la comunidad y cuantas horas iniciales son obligatorias y no "
     "conmutables segun el reglamento municipal?"),
]

# Ciudad canonical para el despachador
_CIUDAD_MAP = {
    "GDL": "GUADALAJARA",
    "CVA": "CUERNAVACA",
    "MTY": "MONTERREY",
}


# ---------------------------------------------------------------------------
# Criterio PASS minimo (sin gold)
# ---------------------------------------------------------------------------
_ABSTENCIONES = [
    "no se encontraron", "no tengo informacion", "no puedo responder",
    "no encontre documentos", "no hay informacion", "no dispongo de informacion",
    "no tengo acceso", "lamentablemente no",
]
_REFS_LEGALES = [
    "art", "reglamento", "ley ", "fraccion", "capitulo", "titulo",
    "inciso", "parrafo", "art.", "artic",
]

def _norm(t: str) -> str:
    t = (t or "").lower()
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t


def _pass_fail(resp: str):
    rn = _norm(resp)
    if len(resp) < 200:
        return False, "respuesta muy corta (<200 chars)"
    for a in _ABSTENCIONES:
        if a in rn:
            return False, f"frase de abstension: '{a}'"
    if not any(r in rn for r in _REFS_LEGALES):
        return False, "sin referencia legal (art/reglamento/ley/fraccion)"
    return True, "ok"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--si", action="store_true", help="correr sin confirmar (cuesta dinero)")
    ap.add_argument("--ciudad", default="ALL", help="GDL | CVA | MTY | ALL")
    ap.add_argument("--max", type=int, default=99, help="maximo de consultas por ciudad")
    args = ap.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("ERROR: falta ANTHROPIC_API_KEY")
        return 2

    ciudad_filter = args.ciudad.upper()
    grupos = []
    if ciudad_filter in ("GDL", "ALL"):
        grupos.append(("GDL", "GUADALAJARA", CONSULTAS_GDL[: args.max]))
    if ciudad_filter in ("CVA", "ALL"):
        grupos.append(("CVA", "CUERNAVACA", CONSULTAS_CVA[: args.max]))
    if ciudad_filter in ("MTY", "ALL"):
        grupos.append(("MTY", "MONTERREY", CONSULTAS_MTY[: args.max]))

    total_queries = sum(len(g[2]) for g in grupos)

    print("=" * 72)
    print(f"CANARY NUEVAS CIUDADES — {total_queries} consulta(s). Sonnet real, cache BYPASS.")
    print(f"Gasto estimado: ~${0.04 * total_queries:.2f}")
    print("=" * 72)

    if not args.si:
        print(">> Agrega --si para ejecutar. (Se aborta para no gastar sin confirmar.)")
        return 0

    import search as srch

    def _recuperar_base(query, ciudad):
        try:
            from router import aeropuerto as _aero
            if ciudad.upper().startswith("CARRETERAS-FEDERAL") and _aero.gate(query) and _aero.existe():
                return _aero.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import guadalajara as _gdl
            if ciudad.upper().startswith("GUADALAJARA") and _gdl.gate(query) and _gdl.existe():
                return _gdl.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import zapopan as _zap
            if ciudad.upper().startswith("ZAPOPAN") and _zap.gate(query) and _zap.existe():
                return _zap.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import servicios_auxiliares as _sa
            if ciudad.upper().startswith("CARRETERAS-FEDERAL") and _sa.gate(query) and _sa.existe():
                return _sa.recuperar_aumentado(query, api_key=api_key, ciudad=ciudad, top_k=12)
        except Exception:
            pass
        try:
            from router import retriever_router
            chunks, meta = retriever_router.buscar_con_router(query, api_key=api_key, ciudad=ciudad)
            if chunks:
                return chunks, meta
        except Exception as e:
            print(f"  [router fallo: {type(e).__name__}: {e}; fallback hibrido]")
        return srch.buscar_con_evaluacion(
            query=query, top_k=12, filtro_ciudad=ciudad, verbose=False, api_key=api_key
        )

    def recuperar(query, ciudad):
        chunks, meta = _recuperar_base(query, ciudad)
        try:
            from router import derechos as _der
            ya_aumentado = bool(meta.get("aeropuerto_gate")) or (
                "servicios" in str(meta.get("estrategia", ""))
                or "servaux" in str(meta.get("estrategia", ""))
            )
            if not ya_aumentado and _der.aplica(ciudad) and _der.existe() and _der.gate(query):
                chunks, meta = _der.aumentar(query, chunks, meta, api_key=api_key, ciudad=ciudad)
        except Exception as e:
            print(f"  [derechos fallo: {type(e).__name__}: {e}]")
        return chunks, meta

    costo_total = 0.0
    n_pass = 0
    n_total = 0
    resumen = []

    for prefix, ciudad_canon, consultas in grupos:
        print(f"\n{'=' * 72}")
        print(f"CIUDAD: {prefix} ({ciudad_canon}) — {len(consultas)} consulta(s)")
        print("=" * 72)
        for cid, nombre, query in consultas:
            n_total += 1
            print(f"\n--- [{cid}] {nombre} ---")
            chunks, meta = recuperar(query, ciudad_canon)
            resp, uso = "", {}
            for intento in range(3):
                resp, uso = srch.generar_respuesta(query, chunks, api_key=api_key, meta_loop=meta)
                costo = float(uso.get("costo_usd", 0.0) or 0.0)
                if costo > 0 or (resp and "no se encontraron fragmentos" not in resp.lower()):
                    break
                print(f"  [retry generacion intento {intento+1} costo $0; reintentando]")
                _t.sleep(3 * (intento + 1))
            costo = float(uso.get("costo_usd", 0.0) or 0.0)
            costo_total += costo
            ok, motivo = _pass_fail(resp)
            n_pass += int(ok)
            resumen.append((cid, nombre, ok, motivo, costo))
            print(f"  costo: ${costo:.4f}")
            print(f"  >>> {'PASS ✅' if ok else f'FAIL ❌  ({motivo})'}")
            print("  RESPUESTA:")
            for ln in resp.splitlines():
                print("    " + ln)

    print("\n" + "=" * 72)
    print(f"RESUMEN FINAL: {n_pass}/{n_total} PASS  |  costo total: ${costo_total:.4f}")
    for cid, nombre, ok, motivo, costo in resumen:
        flag = "✅" if ok else "❌"
        razon = "" if ok else f"  <- {motivo}"
        print(f"  {flag} {cid:8s} {nombre:35s}  ${costo:.4f}{razon}")
    print("=" * 72)
    return 0 if n_pass == n_total else 1


if __name__ == "__main__":
    sys.exit(main())
