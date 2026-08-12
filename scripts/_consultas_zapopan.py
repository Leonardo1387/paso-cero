"""
_consultas_zapopan.py — Las 15 consultas de ZAPOPAN (termometro del piloto). GASTA.

Clon EXACTO de scripts/_consultas_gdl.py pero ciudad="ZAPOPAN". Reusa el camino
real del despachador (_recuperar_base + derechos + Sonnet), cache BYPASS.

MODELO DE NEGOCIO (identico a Guadalajara, confirmado por el usuario):
  BASE  = Ley de Movilidad y Transporte del Estado de Jalisco (rige ~90%:
          velocidad, alcohol, licencias, placas, grua, documentos, Policia Vial
          estatal, responsabilidad de menores, alcoholimetro plataformas).
  OVERLAY = Reglamento MUNICIPAL de Zapopan (coleccion interna ZAPOPAN-MUNICIPAL),
          nicho gateado por vocabulario: Guardian Vial municipal, aranas/
          inmovilizadores, corralon municipal, cursos de descuento, cierre vial
          por evento, cajones azules de discapacidad municipales, valet, etc.

Este script NO se puede correr hasta que exista el corpus de Zapopan
(07-index/ZAPOPAN/ + 07-index/ZAPOPAN-MUNICIPAL/ + router/zapopan.py). Ver el
HANDOFF de construccion. Mientras no exista, _gdl-style existe()==False y el
overlay es no-op (caeria todo a BASE Jalisco o a abstension).

esperado: OVERLAY=debe disparar overlay municipal Zapopan; BASE=Ley Jalisco;
FRONTERA=clasificar a que fuente cae (no se penaliza).
"""
import os
import sys
import time as _t
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

CIUDAD = "ZAPOPAN"

CONSULTAS = [
    ("01_multa_parabrisas_ausente", "BASE",
     "Me estacione rapido para entrar a una tienda en Zapopan y cuando regrese ya tenia una "
     "multa pegada en el parabrisas. El oficial de movilidad ni me espero ni me la entrego en "
     "la mano, la dejo en el vidrio sin que yo estuviera presente. Es legal que me dejen la "
     "infraccion asi nomas en el parabrisas sin que yo este?"),
    ("02_guardian_vial_facultad", "OVERLAY",
     "Me paro un chavo con uniforme de 'Guardian Vial' de Zapopan y me quiere multar por exceso "
     "de velocidad en una avenida principal. Yo se que las multas de transito solo las puede hacer "
     "la Policia Vial del Estado. De verdad un guardian del municipio tiene la facultad de pararme "
     "y levantarme una infraccion o se esta pasando de listo?"),
    ("03_titular_direccion_cancela", "OVERLAY",
     "Me pusieron una multa de movilidad del municipio de Zapopan que considero injusta. En las "
     "oficinas me dijeron que ya no se puede hacer nada, pero un amigo dice que el jefe de la "
     "Direccion si tiene el poder de quitarmela si hablo directo con el. Es verdad que el Titular "
     "de la Direccion de Movilidad de Zapopan es el unico que puede cancelar mi multa?"),
    ("04_arana_carga_mal_estacionado", "OVERLAY",
     "Tengo un camion de carga pesada y lo deje estacionado descargando mercancia en una zona "
     "prohibida en el centro de Zapopan. Cuando sali vi que los agentes de movilidad le habian "
     "puesto una arania inmovilizadora a la llanta del camion. Tienen la facultad de inmovilizar "
     "vehiculos de carga solo por estar mal estacionados segun el reglamento municipal?"),
    ("05_objetos_apartar_lugar_corralon", "OVERLAY",
     "Deje unos botes y unas cajas afuera de mi casa para apartar lugar de estacionamiento en la "
     "calle, pero paso una camioneta del ayuntamiento de Zapopan y se llevaron todo. Pueden quitar "
     "mis cosas de la calle y mandarlas al corralon municipal sin avisarme?"),
    ("06_cursos_descuento_multa", "OVERLAY",
     "Me pusieron una infraccion de transito en Zapopan y el golpe economico me va a doler. Me "
     "entere que hay unos cursos que da el municipio para que te bajen el costo de la multa. Que "
     "cursos son esos y como aplico para que me descuenten un porcentaje del cobro?"),
    ("07_cierre_vial_evento", "OVERLAY",
     "Queremos cerrar parcialmente nuestra calle en el municipio para una fiesta patronal y un "
     "mercadito el fin de semana, pero los vecinos dicen que nos va a caer movilidad y nos va a "
     "multar. Tenemos que pedirle permiso a la Direccion de Movilidad de Zapopan para un cierre "
     "vial por un evento religioso o cultural y como se tramita?"),
    ("08_cajon_azul_discapacidad_permiso", "OVERLAY",
     "Tengo a mi abuelito que apenas puede caminar y batallamos para estacionarnos. Queremos usar "
     "los cajones azules de discapacitados en Zapopan, pero mi carro tiene placas normales y da "
     "miedo que nos multen. Donde o como tramito el permiso oficial ante el municipio para que no "
     "me quiten el carro por pararme en zona exclusiva?"),
    ("09_insultar_guardian_detenido", "OVERLAY",
     "Me puse a discutir muy feo con un Guardian Vial de Zapopan que me queria poner una multa "
     "injusta. El oficial se ofendio, llamo a una patrulla y me llevaron detenido argumentando que "
     "lo insulte. De verdad me pueden meter a la carcel o poner a disposicion del juez solo por "
     "gritarle o insultar a un agente de movilidad del municipio?"),
    ("10_retencion_licencia_garantia", "BASE",
     "Me paro una patrulla de la Policia Vial y el oficial me quito mi licencia fisica y la tarjeta "
     "de circulacion de mi carro particular. Dice que se las va a quedar de garantia para obligarme "
     "a ir a pagar a la recaudadora. De verdad la policia del Estado me las puede retener legalmente "
     "o es un abuso de autoridad?"),
    ("11_sin_verificacion_grua", "BASE",
     "Me detuvieron en un operativo de movilidad del Estado de Jalisco porque mi carro no trae el "
     "holograma de la verificacion vehicular de este anio. El oficial dice que por no traerla me va "
     "a retirar el coche de la circulacion con grua. De verdad es medida de seguridad que te quiten "
     "el carro e ir al corralon si no has verificado o solo es multa economica?"),
    ("12_negarse_alcoholimetro", "BASE",
     "Me paro un operativo del alcoholimetro de la Policia Vial y me rehuse a soplar en el aparato "
     "porque se me hace antihigienico. El perito dice que por oponerme a la prueba de aliento "
     "alcoholico me va a detener de todos modos y se va a llevar mi camioneta. Que sancion me toca "
     "si me niego a soplar en el alcoholimetro segun la ley de Jalisco?"),
    ("13_uber_alcohol_tolerancia_cero", "BASE",
     "Manejo un carro registrado en Uber y me pararon en un operativo vial en Jalisco. Di positivo "
     "con 0.05 de alcohol, que es poquisimo porque solo me tome una cerveza. El policia me quiere "
     "cancelar la licencia y quitar el coche diciendo que para nosotros es tolerancia cero. Si "
     "aplica la suspension y retiro del carro con esa cantidad tan baja solo por ser chofer de "
     "aplicacion?"),
    ("14_menor_permiso_responsabilidad", "BASE",
     "Le preste mi carro a mi hijo de 16 anios que trae su permiso provisional vigente de Jalisco y "
     "choco fuerte contra otro auto. El otro conductor me esta cobrando a mi todos los gastos porque "
     "dice que yo soy el responsable legal al ser el dueno del carro y papa del menor. La ley de "
     "movilidad del estado me hace responsable a mi de los danos que cause mi hijo con su permiso "
     "provisional?"),
    ("15_choque_convenio_seguros", "BASE",
     "Chocamos levemente mi coche y otro en una avenida. No hay heridos, los dos traemos seguro, "
     "licencia vigente y ya nos arreglamos firmando un convenio con los ajustadores. Pero llego una "
     "patrulla de la Policia Vial y el oficial dice que como el ya intervino, a fuerza nos tiene que "
     "levantar multa y mandar los dos coches al corralon con grua. Es legal que nos quiten los autos "
     "si ya nos pusimos de acuerdo con los seguros?"),
]


def main():
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("ERROR: falta ANTHROPIC_API_KEY")
        return 2

    import search as s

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
        return s.buscar_con_evaluacion(query=query, top_k=12, filtro_ciudad=ciudad, verbose=False, api_key=api_key)

    def recuperar(query, ciudad):
        chunks, meta = _recuperar_base(query, ciudad)
        try:
            from router import derechos as _der
            ya_aumentado = bool(meta.get("aeropuerto_gate")) or \
                           ("servicios" in str(meta.get("estrategia", "")) or
                            "servaux" in str(meta.get("estrategia", "")))
            if (not ya_aumentado and _der.aplica(ciudad) and _der.existe() and _der.gate(query)):
                chunks, meta = _der.aumentar(query, chunks, meta, api_key=api_key, ciudad=ciudad)
        except Exception as e:
            print(f"  [derechos fallo: {type(e).__name__}: {e}]")
        return chunks, meta

    costo_total = 0.0
    resumen = []
    for cid, esperado, query in CONSULTAS:
        print("\n" + "=" * 72)
        print(f"--- [{cid}]  esperado={esperado} ---")
        chunks, meta = recuperar(query, CIUDAD)
        gate_on = bool(meta.get("zapopan_municipal_gate"))
        n_muni = int(meta.get("n_zapopan_municipal", 0) or 0)
        resp, uso = "", {}
        for _intento in range(3):
            resp, uso = s.generar_respuesta(query, chunks, api_key=api_key, meta_loop=meta)
            costo = float(uso.get("costo_usd", 0.0) or 0.0)
            if costo > 0 or (resp and "no se encontraron fragmentos" not in resp.lower()):
                break
            print(f"  [retry generacion {_intento+1} costo $0; reintento]")
            _t.sleep(3 * (_intento + 1))
        costo = float(uso.get("costo_usd", 0.0) or 0.0)
        costo_total += costo
        overlay_txt = "OVERLAY-ON" if gate_on else "base-only"
        match = "OK" if (
            (esperado == "OVERLAY" and gate_on) or
            (esperado == "BASE" and not gate_on) or
            (esperado == "FRONTERA")
        ) else "REVISAR"
        resumen.append((cid, esperado, overlay_txt, n_muni, match, costo))
        print(f"  gate_municipal: {overlay_txt} (n_muni={n_muni}) | esperado={esperado} -> {match}")
        print(f"  costo: ${costo:.4f} | estrategia={meta.get('estrategia','')}")
        print("  RESPUESTA:")
        for ln in resp.splitlines():
            print("    " + ln)

    print("\n" + "=" * 72)
    print(f"RESUMEN 15 CONSULTAS ZAPOPAN | costo total: ${costo_total:.4f}")
    for cid, esp, ov, nm, match, costo in resumen:
        flag = "OK " if match == "OK" else ">>>"
        print(f"  {flag} {cid:32s} esp={esp:8s} {ov:10s} n_muni={nm:2d} {match} (${costo:.4f})")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
