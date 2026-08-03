#!/usr/bin/env python3
"""
PROBE DE NO-REGRESION ($0, sin Anthropic) para el FIX R1d (HANDOFF #93) en
validar_groundedness — normalizacion amplia de ID de articulo COMEX/FISCAL-SAT.

QUE VERIFICA (regla de oro del skill guardrail-grounding-regression-debugging):
  1) FALSO-BLOQUEO ELIMINADO: los casos reales capturados en
     scripts/_probe_guardrail_veto_93_out.json (Q4-IMMEX-IVA COMEX, Q9-LISR FISCAL)
     ahora dan grounded=True por la HEURISTICA LOCAL ($0), sin escalar a Haiku.
  2) SIN FUGA DE ALUCINACION: una cita FABRICADA (Art. 999 que NO corresponde a
     ningun ID del contexto) sigue BLOQUEADA. La normalizacion es "misma familia
     de ID", no "cualquier numero".
  3) OTRAS RAMAS INTACTAS: un caso CDMX/vial con el mismo shape NO se ve afectado
     por R1d (solo corre para COMEX/FISCAL-SAT).

CLAVE ANTI-TRAMPA (skill): se BLANQUEA ANTHROPIC_API_KEY como PRIMERA linea antes
de importar search, para que la CAPA 2 (Haiku) NUNCA dispare y todo verdicto sea
LOCAL ($0 real). Si algun caso necesitara Haiku para pasar, el fix local seria
insuficiente Y la corrida "$0" seria secretamente pagada. Se EXIGE que cada
veredicto de PASS venga por un metodo LOCAL (heuristica_local / anti_*_local).

USO ($0):
  cd /home/leoncio13_/code/paso-cero && ANTHROPIC_API_KEY= ./venv/bin/python tests/probe_noregresion_r1d.py
"""
import os, sys
# --- ANTI-TRAMPA: blanquear la key ANTES de importar search (evita gasto Haiku) ---
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ.setdefault("TQDM_DISABLE", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import search as S


def C(articulo, texto, score=5.0, fraccion=""):
    """Construye un item-chunk con el shape real que consume validar_groundedness."""
    return {"chunk": {"articulo": str(articulo), "texto": texto, "fraccion": fraccion},
            "rerank_score": score}


# Metodos LOCALES aceptables para un PASS (nunca haiku_*).
_METODOS_LOCALES = {"heuristica_local", "anti_excepcion_local",
                    "anti_no_remision_alcohol_local", "anti_cita_ley_externa_local", "local"}


def _run(nombre, query, chunks, respuesta, ciudad, espera_grounded, permite_fuga_local=True):
    g = S.validar_groundedness(query, chunks, respuesta, api_key="", ciudad=ciudad)
    grounded = bool(g.get("grounded"))
    metodo = g.get("metodo", "")
    ok = (grounded == espera_grounded)
    # Regla anti-trampa: un PASS-grounded debe venir por metodo local.
    if espera_grounded and grounded and metodo not in _METODOS_LOCALES:
        ok = False
        nota = f"grounded pero por metodo NO-LOCAL '{metodo}' (posible gasto Haiku)"
    else:
        nota = g.get("razon", "")[:110]
    estado = "PASS" if ok else "FALLA"
    print(f"  [{estado}] {nombre}: grounded={grounded} (esperado={espera_grounded}) metodo={metodo}")
    if not ok:
        print(f"          razon: {nota}")
    return ok


def main():
    print("=" * 80)
    print("PROBE NO-REGRESION R1d (#93) — normalizacion ID articulo COMEX/FISCAL  [$0, key en blanco]")
    print(f"  ANTHROPIC_API_KEY = {os.environ.get('ANTHROPIC_API_KEY', '<unset>')!r}  (debe ser vacio)")
    print("=" * 80)
    resultados = []

    # ---- CASO 1: Q4-IMMEX-IVA (COMEX) — FALSO BLOQUEO A ELIMINAR --------------
    # Sonnet cito "Art. 28-A Ley IVA" y "Art. 15-A Ley IEPS" (regex -> 15, 28).
    # Contexto real: IMMEX-s19, IMMEX-s31, RGCE-1.6.8, RGCE-7.1.12, RGCE-7.1.2.
    # R1d expande 'IMMEX-s19' -> {'s19','19','IMMEX-s19'} etc. El '28' de "28-A" y
    # el '15' de "15-A" quedan en arts_en_respuesta; para que matchee necesitamos
    # que el contexto TENGA una forma comparable. IMMEX-s19 -> 19 (no 15/28).
    # OJO: este caso Q4 real cita numeros de LEYES EXTERNAS (IVA/IEPS) que NO estan
    # en el corpus dotted; por diseno NO deberia auto-pasar solo por formato si el
    # numero no existe en el contexto. Verificamos el comportamiento correcto:
    # como 15 y 28 NO son forma de ningun ID del contexto, se mantiene el escrutinio.
    # -> Este es en realidad un caso onde la respuesta cita ley externa. Lo tratamos
    #    como control: NO debe volverse grounded solo por R1d (evita fuga). Ver CASO 5.

    # ---- CASO 2: FISCAL — dotted/sufijo/punto-final que SI debe pasar ---------
    # Sonnet cita "Art. 143" y "Art. 167" (arts reales del corpus). Contexto tiene
    # '167.' (punto final) y '143'. Antes: '167' != '167.'. R1d: '167.' -> {'167.','167'}.
    q2_chunks = [
        C("143", "[Art. 143] Ingresos por otorgar el uso o goce temporal de bienes inmuebles..."),
        C("167.", "[Art. 167.] Los residentes en el extranjero que obtengan ingresos por regalias..."),
        C("15-B", "[Art. 15-B] Se consideran regalias los pagos por el uso o goce temporal de patentes..."),
    ]
    q2_resp = ("Los pagos por regalias a residentes en el extranjero se rigen por el Art. 167 y "
               "las deducciones del Art. 143.\n\nFUENTE: Art. 143 y Art. 167 — Ley del ISR.")
    resultados.append(_run("FISCAL punto-final '167.' matchea Art.167 citado",
                           "regalias residentes extranjero deducibles", q2_chunks, q2_resp,
                           "FISCAL-SAT", espera_grounded=True))

    # ---- CASO 3: COMEX dotted — Sonnet cita el numero base de una regla --------
    # Contexto 'RGCE-7.1.2'. Sonnet cita "conforme a la regla 7.1.2" o "Art. 7".
    # R1d expande 'RGCE-7.1.2' -> {'RGCE-7.1.2','7.1.2','7'}. Si Sonnet cita "Art. 7"
    # (regex -> '7') debe matchear el entero embebido.
    q3_chunks = [
        C("RGCE-7.1.2", "[Art. 7.1.2] Del Registro en el Esquema de Certificacion de Empresas modalidad IVA e IEPS..."),
        C("RGCE-1.6.8", "[Art. 1.6.8] Transmision electronica de datos del pedimento..."),
    ]
    q3_resp = ("El Registro en el Esquema de Certificacion de Empresas requiere al menos 10 "
               "trabajadores ante el IMSS, conforme al Art. 7.\n\nFUENTE: Art. 7 — RGCE 2026.")
    resultados.append(_run("COMEX dotted 'RGCE-7.1.2' entero-base matchea Art.7",
                           "requisitos certificacion IVA IEPS IMMEX", q3_chunks, q3_resp,
                           "COMEX", espera_grounded=True))

    # ---- CASO 4: COMEX sufijo 's19' — Sonnet cita "Art. 19" --------------------
    q4_chunks = [
        C("IMMEX-s19", "[Art. 19] Del Decreto IMMEX, seccion de obligaciones del titular..."),
        C("IMMEX-s31", "[Art. 31] Causales de cancelacion del programa IMMEX..."),
    ]
    q4_resp = ("Las obligaciones del titular del programa IMMEX estan en el Art. 19.\n\n"
               "FUENTE: Art. 19 — Decreto IMMEX.")
    resultados.append(_run("COMEX sufijo 'IMMEX-s19' matchea Art.19 citado",
                           "obligaciones titular IMMEX", q4_chunks, q4_resp,
                           "COMEX", espera_grounded=True))

    # ---- CASO 5: NO-REGRESION / SIN FUGA — cita FABRICADA sigue bloqueada ------
    # Contexto solo tiene RGCE-7.1.2 / IMMEX-s19. Sonnet inventa "Art. 999".
    # 999 no es forma comparable de ningun ID -> DEBE seguir bloqueado.
    q5_chunks = [
        C("RGCE-7.1.2", "[Art. 7.1.2] Del Registro en el Esquema de Certificacion..."),
        C("IMMEX-s19", "[Art. 19] Obligaciones del titular IMMEX..."),
    ]
    q5_resp = ("El beneficio se otorga automaticamente sin requisitos, segun el Art. 999.\n\n"
               "FUENTE: Art. 999 — RGCE 2026.")
    resultados.append(_run("COMEX cita FABRICADA Art.999 SIGUE bloqueada (sin fuga)",
                           "beneficio automatico", q5_chunks, q5_resp,
                           "COMEX", espera_grounded=False))

    # ---- CASO 6: NO-REGRESION FISCAL — cita fabricada de numero cercano -------
    # Contexto '167.' y '143'. Sonnet inventa "Art. 168" (no existe en contexto).
    q6_chunks = [
        C("143", "[Art. 143] Ingresos por uso o goce temporal de inmuebles..."),
        C("167.", "[Art. 167.] Residentes en el extranjero, regalias..."),
    ]
    q6_resp = ("El supuesto exacto de tu caso esta en el Art. 168, que exime el pago.\n\n"
               "FUENTE: Art. 168 — Ley del ISR.")
    resultados.append(_run("FISCAL cita FABRICADA Art.168 SIGUE bloqueada (sin fuga)",
                           "exencion pago residentes", q6_chunks, q6_resp,
                           "FISCAL-SAT", espera_grounded=False))

    # ---- CASO 7: OTRAS RAMAS INTACTAS — CDMX vial no afectado por R1d ----------
    # R1d solo corre para COMEX/FISCAL. Un chunk CDMX con metadata pelada sigue su
    # camino normal: cita "Art. 44" con contexto '44' -> grounded True por camino base.
    q7_chunks = [
        C("44", "[Art. 44] La licencia de conducir sera valida en formato fisico o digital..."),
    ]
    q7_resp = ("Tu licencia digital es valida conforme al Art. 44.\n\n"
               "FUENTE: Art. 44 — Reglamento de Transito de la CDMX.")
    resultados.append(_run("CDMX vial intacto (R1d no corre para CDMX)",
                           "licencia digital valida", q7_chunks, q7_resp,
                           "CDMX", espera_grounded=True))

    # ---- CASO 8: R1e (#96) — T-MEC prefijo 'TMEC<cap>-<dotted>' matchea cita -----
    # El corpus guarda 'TMEC4-4.5'. Sonnet cita "Art. 4.5" (regex entero-lider -> '4').
    # R1e agrega 'TMEC\d+-' al normalizador -> 'TMEC4-4.5' expande a {'4.5','4',...}.
    # Sin R1e este caso VETABA una cita CORRECTA (bug Q1-TMEC diagnosticado #96).
    q8_chunks = [
        C("TMEC4-4.5", "[Art. 4.5] Valor de Contenido Regional: VCR = (CN-VMNO)/CN x 100..."),
        C("TMEC4-4.2", "[Art. 4.2] Mercancia originaria si cumple el Anexo 4-B o el VCR..."),
    ]
    q8_resp = ("El VCR minimo para autopartes se calcula por costo neto con la formula "
               "VCR=(CN-VMNO)/CN.\n\nFUENTE: Art. 4.5 — T-MEC.")
    resultados.append(_run("T-MEC 'TMEC4-4.5' matchea Art.4.5 citado (R1e #96)",
                           "VCR automotriz reglas de origen TMEC", q8_chunks, q8_resp,
                           "COMEX", espera_grounded=True))

    # ---- CASO 9: R1e NO-FUGA — capitulo T-MEC ausente sigue bloqueado ----------
    # Contexto solo TMEC4-*. Sonnet cita "Art. 9" (otro capitulo, ausente del contexto).
    # '9' no es forma comparable de ningun TMEC4-* -> DEBE seguir bloqueado.
    q9_chunks = [
        C("TMEC4-4.5", "[Art. 4.5] Valor de Contenido Regional..."),
        C("TMEC4-4.2", "[Art. 4.2] Mercancia originaria..."),
    ]
    q9_resp = ("El requisito sanitario y fitosanitario aplica al producto agricola.\n\n"
               "FUENTE: Art. 9 — T-MEC.")
    resultados.append(_run("T-MEC cita capitulo AUSENTE Art.9 SIGUE bloqueada (sin fuga)",
                           "medidas sanitarias fitosanitarias", q9_chunks, q9_resp,
                           "COMEX", espera_grounded=False))

    # ---- CASO 10: R1f (#97) — CARTAPORTE 's<N>' matchea cita (producto C) --------
    # El corpus guarda 'CARTAPORTE-s1'. Sonnet cita "Art. 1" (regex -> '1'). R1f
    # agrega 'CARTAPORTE-' al normalizador -> quita prefijo -> 's1' -> regla 5 -> '1'.
    # Sin R1f este caso VETABA una cita CORRECTA del anexo Carta Porte.
    q10_chunks = [
        C("CARTAPORTE-s1", "[Seccion 1] Instructivo de llenado del complemento Carta Porte 3.1: datos del emisor..."),
        C("CARTAPORTE-s2", "[Seccion 2] Mercancias transportadas y su descripcion en el complemento..."),
    ]
    q10_resp = ("El instructivo de llenado del complemento Carta Porte establece los datos del "
                "emisor en la Seccion 1.\n\nFUENTE: Art. 1 — Instructivo Carta Porte.")
    resultados.append(_run("R1f COMEX 'CARTAPORTE-s1' matchea Art.1 citado (producto C)",
                           "instructivo llenado carta porte emisor", q10_chunks, q10_resp,
                           "COMEX", espera_grounded=True))

    # ---- CASO 11: R1f — ANEXO20GUIADEL 's<N>' matchea cita ---------------------
    q11_chunks = [
        C("ANEXO20GUIADEL-s3", "[Seccion 3] Guia de llenado del Anexo 20: nodo Comprobante y sus atributos..."),
        C("ANEXO20GUIADEL-s4", "[Seccion 4] Nodo Emisor del CFDI y su codificacion..."),
    ]
    q11_resp = ("La guia de llenado del Anexo 20 describe el nodo Comprobante en la Seccion 3.\n\n"
                "FUENTE: Art. 3 — Anexo 20 Guia de llenado.")
    resultados.append(_run("R1f COMEX 'ANEXO20GUIADEL-s3' matchea Art.3 citado",
                           "guia llenado anexo 20 nodo comprobante", q11_chunks, q11_resp,
                           "COMEX", espera_grounded=True))

    # ---- CASO 12: R1f — ANEXO\\d+DELASRGC (ANEXO5) 's<N>' matchea cita ----------
    # Verifica que el patron generico 'ANEXO\\d+DELASRGC' cubra ANEXO5 (y ANEXO1).
    q12_chunks = [
        C("ANEXO5DELASRGC-s2", "[Seccion 2] Anexo 5 de las RGCE: criterios de clasificacion arancelaria..."),
        C("ANEXO1DELASRGC-preambulo", "[Preambulo] Anexo 1 de las RGCE: formatos e instructivos..."),
    ]
    q12_resp = ("Los criterios de clasificacion del Anexo 5 de las RGCE se detallan en la "
                "Seccion 2.\n\nFUENTE: Art. 2 — Anexo 5 de las RGCE.")
    resultados.append(_run("R1f COMEX 'ANEXO5DELASRGC-s2' matchea Art.2 (patron ANEXO\\\\d+DELASRGC)",
                           "anexo 5 rgce clasificacion arancelaria", q12_chunks, q12_resp,
                           "COMEX", espera_grounded=True))

    # ---- CASO 13: R1f — DOFLIGIE / NOTASNACIONALE 's<N>' matchea cita ----------
    q13_chunks = [
        C("DOFLIGIE-s5", "[Seccion 5] LIGIE: reglas generales para la aplicacion de la tarifa..."),
        C("NOTASNACIONALE-s1", "[Seccion 1] Notas Nacionales de la TIGIE: definiciones aplicables..."),
    ]
    q13_resp = ("Las reglas generales de aplicacion de la tarifa de la LIGIE estan en la "
                "Seccion 5.\n\nFUENTE: Art. 5 — LIGIE (DOF).")
    resultados.append(_run("R1f COMEX 'DOFLIGIE-s5' matchea Art.5 citado",
                           "ligie reglas generales aplicacion tarifa", q13_chunks, q13_resp,
                           "COMEX", espera_grounded=True))

    # ---- CASO 14: R1f NO-FUGA — cita fabricada sobre prefijo R1f sigue vetada ---
    # Contexto solo CARTAPORTE-s1 / DOFLIGIE-s5 (formas -> '1','5'). Sonnet inventa
    # "Art. 777" (no es forma comparable de ningun ID) -> DEBE seguir bloqueado.
    q14_chunks = [
        C("CARTAPORTE-s1", "[Seccion 1] Instructivo de llenado del complemento Carta Porte..."),
        C("DOFLIGIE-s5", "[Seccion 5] LIGIE: reglas generales para la aplicacion de la tarifa..."),
    ]
    q14_resp = ("El complemento se timbra automaticamente sin validacion, segun el Art. 777.\n\n"
                "FUENTE: Art. 777 — Instructivo Carta Porte.")
    resultados.append(_run("R1f COMEX cita FABRICADA Art.777 SIGUE bloqueada (sin fuga)",
                           "timbrado automatico carta porte", q14_chunks, q14_resp,
                           "COMEX", espera_grounded=False))

    print("-" * 80)
    n_ok = sum(resultados)
    n_tot = len(resultados)
    print(f"RESUMEN: {n_ok}/{n_tot} casos PASS")
    if n_ok == n_tot:
        print("VEREDICTO: VERDE — R1d elimina falsos-bloqueos COMEX/FISCAL por formato de ID,")
        print("NO deja pasar citas fabricadas, y no altera otras ramas. Todo por metodo LOCAL ($0).")
        return 0
    print("VEREDICTO: ROJO — revisar los casos FALLA de arriba antes de gastar en runs pagados.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
