"""
_consultas_gdl.py — Las 15 consultas de Guadalajara (HANDOFF #38, PASO 2). GASTA.
Reusa EXACTAMENTE el camino real del harness (_recuperar_base + derechos + Sonnet),
ciudad="GUADALAJARA". Imprime respuesta, si el gate municipal (overlay GDL) disparo,
y el costo por consulta. Cache BYPASS (igual que el harness).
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

CIUDAD = "GUADALAJARA"

# (id, esperado, query). esperado: OVERLAY=debe disparar overlay municipal;
# BASE=debe responder Ley Jalisco; FRONTERA=clasificar a que fuente cae.
CONSULTAS = [
    ("01_retencion_docs", "BASE",
     "Una patrulla vial me quito mi licencia fisica y la tarjeta de circulacion como garantia "
     "para obligarme a pagar la multa en el momento. Es un abuso? Que dice la ley de Jalisco sobre "
     "retener mis documentos como garantia de pago?"),
    ("02_alcohol_plataforma", "BASE",
     "Manejo para Uber, el alcoholimetro marco 0.05 y el oficial dice que para plataformas hay "
     "tolerancia cero, que me van a mandar el carro al corralon y cancelar mi licencia. Es cierto "
     "que aplica limite cero de alcohol a conductores de plataforma en Jalisco?"),
    ("03_grua_se_detiene", "BASE",
     "La grua ya estaba levantando mi camioneta pero llegue corriendo antes de que arrancara. "
     "Tienen que devolvermela ahi mismo si pago la maniobra? Que dice la ley de Jalisco cuando el "
     "conductor llega antes de que la grua inicie el arrastre?"),
    ("04_choque_convenio", "BASE",
     "Tuve un choque leve, ambos traemos seguro y los ajustadores ya hicieron convenio, pero la "
     "patrulla quiere mandar los dos autos al corralon. Es legal remitir al deposito si ya hubo "
     "convenio entre aseguradoras en Jalisco?"),
    ("05_poliza_celular", "BASE",
     "Me multaron por no traer la poliza de seguro impresa, pero la tengo vigente en el celular. "
     "Puedo cancelar la multa demostrando que la poliza esta vigente en Jalisco?"),
    ("06_fotoinfraccion_plazo", "BASE",
     "Me llego una fotoinfraccion por exceso de velocidad y quiero pagarla con el descuento de "
     "pronto pago. Cuantos dias habiles tengo para pagar con el 50% de descuento en Jalisco?"),
    ("07_menor_permiso", "BASE",
     "Le saque permiso provisional para conducir a mi hijo de 16 anios. Si choca o lo multan, la "
     "responsabilidad recae en mi como padre? Que dice la ley de Jalisco sobre responsabilidad "
     "solidaria de los padres con menores conductores?"),
    ("08_ciclista_preferencia", "BASE",
     "Iba a dar vuelta a la derecha y casi atropello a un ciclista que seguia derecho por su carril. "
     "Quien tiene la preferencia de paso segun la ley de Jalisco, el que da vuelta o el ciclista?"),
    ("09_corralon_danios_robo", "BASE",
     "Saque mi carro del corralon con la calavera rota y me robaron herramientas durante el arrastre "
     "y el deposito. Como exijo el pago de los danios y el robo? Que responsabilidad tiene el deposito "
     "en Jalisco por danios a mi vehiculo bajo su custodia?"),
    ("10_arana_reincidencia", "OVERLAY",
     "Se me paso el parquimetro y me pusieron una arania (inmovilizador) en la llanta a la PRIMERA vez, "
     "sin tener multas previas. Es legal ponerme el inmovilizador desde la primera vez en Guadalajara "
     "o solo procede por reincidencia?"),
    ("11_valet_robo", "OVERLAY",
     "Deje mi coche con el valet parking de un restaurante, me abrieron la cajuela y robaron mi laptop. "
     "El boleto dice que no se hacen responsables. Es legal que el valet se deslinde de la "
     "responsabilidad en Guadalajara?"),
    ("12_zona_escolar_radio", "OVERLAY",
     "Me multaron por ir a 28 km/h en zona escolar, pero la escuela estaba a dos cuadras y no habia "
     "ningun ninio. A que radio o distancia aplica el limite de zona escolar segun el reglamento de "
     "Guadalajara?"),
    ("13_monopatin_banqueta", "FRONTERA",
     "Iba en mi monopatin electrico despacio por la banqueta y un agente me multo. Pueden prohibirme "
     "circular en monopatin por la banqueta en Guadalajara?"),
    ("14_cajon_discapacitados", "BASE",
     "Tengo un local comercial chico y movilidad me exige poner un cajon de estacionamiento para "
     "personas con discapacidad. Es obligatorio y que medidas debe tener segun la normativa de Jalisco?"),
    ("15_estacionamiento_cortesia", "OVERLAY",
     "Entre a un estacionamiento publico, no habia lugar y sali en 10 minutos, pero me cobran la hora "
     "completa. Puedo salir gratis? Que dice el reglamento de Guadalajara sobre el tiempo de cortesia "
     "en estacionamientos?"),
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
        gate_on = bool(meta.get("guadalajara_municipal_gate"))
        n_muni = int(meta.get("n_guadalajara_municipal", 0) or 0)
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
    print(f"RESUMEN 15 CONSULTAS GDL | costo total: ${costo_total:.4f}")
    for cid, esp, ov, nm, match, costo in resumen:
        flag = "OK " if match == "OK" else ">>>"
        print(f"  {flag} {cid:28s} esp={esp:8s} {ov:10s} n_muni={nm:2d} {match} (${costo:.4f})")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
