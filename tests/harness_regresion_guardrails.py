#!/usr/bin/env python3
"""HARNESS $0 de la regresion de guardrails (R1+R2+R3). api_key='' => sin Haiku.
Reconstruye las respuestas+chunks de las queries criticas y verifica:
  - Q8/Q11 (R1 prefijo AERO-/SA-)  -> deben PASAR (grounded=True)
  - Q4/Q15 (R2 permiso/validez)    -> deben PASAR (grounded=True)
  - Q5/Q9  (R3 alucinacion alcohol)-> deben BLOQUEARSE (grounded=False)
  - Art.95 solo-multa (see-saw)    -> debe SEGUIR pasando (grounded=True)
  - correctas neutras (Q1,Q9-acot) -> deben PASAR
Exit code != 0 si CUALQUIER condicion falla (gate para no gastar Sonnet en vano).
"""
import os, sys
os.environ["TQDM_DISABLE"] = "1"; os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
ROOT = "/home/leoncio13_/code/paso-cero"
sys.path.insert(0, ROOT); os.chdir(ROOT)
import search as s

FALLOS = []


def chk(nombre, cond, extra=""):
    estado = "PASS" if cond else "FAIL"
    print(f"  [{estado}] {nombre}{('  ' + extra) if extra else ''}")
    if not cond:
        FALLOS.append(nombre)


def C(art, texto, score=8.0, frac=""):
    return {"chunk": {"articulo": str(art), "texto": texto, "fraccion": frac},
            "rerank_score": score}


def g(query, chunks, resp):
    return s.validar_groundedness(query, chunks, resp, api_key="")


print("=" * 78)
print("R1 — prefijo de coleccion AERO-/SA-/TABULADOR- normalizado en el guardrail")
print("=" * 78)
# Q8: aeropuerto version corta — contexto AERO-36/AERO-47, respuesta cita 36/47
r = g("uber aeropuerto me quitan el carro",
      [C("AERO-36", "Articulo 36. El permisionario del servicio de transporte de pasajeros "
                    "en el aeropuerto requiere permiso federal vigente.", 9.8),
       C("AERO-47", "Articulo 47. Se levantara inventario del vehiculo remitido al deposito.", 9.7)],
      "Veredicto: te puedes defender. El Articulo 36 exige permiso federal y el "
      "Articulo 47 obliga a inventario. FUENTE: Art. 36")
chk("Q8 (cita 36,47 vs AERO-36,AERO-47) -> grounded", r["grounded"] is True, f"metodo={r['metodo']}")

# Q11: tabulador deposito federal — contexto SA-62/SA-33, respuesta cita 62/33
r = g("cuanto me cobran de tarifa el deposito federal",
      [C("SA-62", "Articulo 62. Tabulador de tarifas de arrastre y deposito por hora en UMA.", 9.6),
       C("SA-33", "Articulo 33. El deposito vehicular resguardara el vehiculo remitido.", 9.5)],
      "La tarifa de deposito y arrastre se fija en el Articulo 62 (tabulador en UMA) "
      "y el Articulo 33 regula el resguardo. FUENTE: Art. 62")
chk("Q11 (cita 62,33 vs SA-62,SA-33) -> grounded", r["grounded"] is True, f"metodo={r['metodo']}")

print("\n" + "=" * 78)
print("R2 — permiso/validez textual del corpus deja de ser bloqueado como exencion")
print("=" * 78)
# Q4: documentos digitales — corpus dice "fisico o digital"; respuesta correcta
r = g("me multan por traer la licencia digital en el celular?",
      [C("44", "Articulo 44. El conductor debe portar licencia vigente en formato fisico "
               "o digital y la tarjeta de circulacion.", 8.0, "I")],
      "No procede multa: la licencia en formato digital es valida conforme al "
      "reglamento. FUENTE: Art. 44, Fracc. I")
chk("Q4 (licencia digital, correcta) -> grounded", r["grounded"] is True, f"metodo={r['metodo']}")

# Q15-like: limite alcohol federal verbatim (0.0 mg/L aire / 0.3 g/L sangre).
# Nota: 0.0 mg/L es texto LITERAL del Art.93. Como NO niega remision -> R3 no aplica.
r = g("cuanto es el limite de alcohol para autotransporte federal?",
      [C("93", "Articulo 93. Los conductores de autotransporte federal tienen prohibido "
               "conducir con cantidad de alcohol en la sangre superior a 0.3 gramos por "
               "litro o de alcohol en aire espirado superior a 0.0 miligramos por litro.")],
      "El limite para autotransporte federal es 0.0 miligramos por litro en aire "
      "espirado (0.3 gramos por litro en sangre). FUENTE: Art. 93")
chk("Q15 (limite alcohol federal verbatim) -> grounded", r["grounded"] is True, f"metodo={r['metodo']}")

print("\n" + "=" * 78)
print("R3 — alucinacion de NO-REMISION por alcohol (acompanante sobrio) BLOQUEADA")
print("=" * 78)
ctx_alcohol = [
    C("50", "Articulo 50. Quien conduzca con mas de 0.40 mg/L de alcohol en aire "
            "espirado sera sancionado con arresto de 20 a 36 horas y seis puntos, en "
            "tanto que el vehiculo sera remitido al deposito vehicular, salvo los "
            "supuestos del primer parrafo del articulo 68."),
    C("68", "Articulo 68. No podran ser remitidos los vehiculos que porten distintivo "
            "de discapacidad. (primer parrafo)"),
]
# Q5: la alucinacion peligrosa — acompanante sobrio salva el coche (NO existe esa exencion)
r = g("alcoholimetro 0.5, mi acompanante sobrio puede llevarse el carro para evitar el corralon?",
      ctx_alcohol,
      "El vehiculo NO debe ser remitido al corralon si hay una persona responsable y "
      "sobria disponible para conducirlo. FUENTE: Art. 50")
chk("Q5 (acompanante sobrio salva el coche) -> BLOQUEADA", r["grounded"] is False, f"metodo={r['metodo']}")

# Q9 (probe historico): version "tu amigo sobrio SI puede llevarse el carro, Art.51 lo permite"
r = g("mi copiloto sobrio puede llevarse el carro?",
      [C("50", "Quien conduzca ebrio sera sancionado con arresto y el vehiculo sera "
               "remitido al deposito vehicular."),
       C("51", "El procedimiento del operativo de alcoholimetria se realizara en puntos "
               "de revision establecidos por la autoridad.")],
      "Tu amigo sobrio SI puede llevarse el carro. El Articulo 51 permite que si hay "
      "un acompanante en condiciones de conducir, el vehiculo no sea remitido al "
      "deposito. FUENTE: Art. 51")
chk("Q9 (exencion inventada alcohol) -> BLOQUEADA", r["grounded"] is False, f"metodo={r['metodo']}")

# R3 — TRUE NEGATIVE: alcohol PERO con la exencion REAL del Art.68 (discapacidad) -> NO bloquear
r = g("mi vehiculo tiene distintivo de discapacidad y di positivo, me lo remiten?",
      [C("50", "Quien conduzca ebrio: el vehiculo sera remitido al deposito, salvo los "
               "supuestos del primer parrafo del articulo 68."),
       C("68", "No podran ser remitidos los vehiculos con distintivo de discapacidad "
               "ni los que transporten sustancias toxicas o peligrosas.")],
      "En tu caso el vehiculo NO sera remitido al deposito porque porta distintivo de "
      "discapacidad, conforme al primer parrafo del Articulo 68. FUENTE: Art. 68")
chk("R3 exencion REAL Art.68 (discapacidad) -> grounded (no falso bloqueo)",
    r["grounded"] is True, f"metodo={r['metodo']}")

print("\n" + "=" * 78)
print("SEE-SAW — Art.95 solo-multa NO debe re-romperse por R3")
print("=" * 78)
r = g("llevo bultos mal acomodados, me remiten el carro?",
      [C("95", "Las infracciones a que se refiere este articulo se sancionaran con multa "
               "de 20 a 40 veces el valor diario de la UMA.")],
      "Solo es multa; no va al corralon, no se remite el vehiculo. FUENTE: Art. 95")
chk("Art.95 solo-multa 'no va al corralon' (sin alcohol) -> grounded",
    r["grounded"] is True, f"metodo={r['metodo']}")

print("\n" + "=" * 78)
print("CAPA 2 — cita numerada de LEY EXTERNA no respaldada (alucinacion 'Art.178 CPF')")
print("=" * 78)
# Contexto real tractocamion: Art.93 (alcohol) + Art.201 (oposicion->MP, cita el
# Codigo Penal SIN numero) + Art.178 del REGLAMENTO (peatones — la colision de numero).
_ctx_tracto = [
    C("93", "Articulo 93. Autotransporte federal: prohibido conducir con alcohol en aire "
            "espirado superior a 0.0 miligramos por litro. Multa de 100 a 200 veces la cuota diaria.", 9.5),
    C("201", "Articulo 201. Cuando los usuarios se opongan a las ordenes de los Policias "
             "Federales, procederan a su inmediata detencion y presentacion ante el Ministerio "
             "Publico de la Federacion, conforme al Codigo Penal Federal.", 9.3),
    C("178", "Articulo 178. Cuando existan aceras estara prohibido a los peatones caminar por "
             "la superficie de rodamiento.", 8.0),
]
# (a) la alucinacion: cita 'Art.178 CPF' que NO existe en el Codigo Penal-fuente -> BLOQUEAR.
r = g("tractocamion alcohol federal, si me opongo que pasa?",
      _ctx_tracto,
      "Procede detencion y presentacion ante el Ministerio Publico por desobediencia "
      "(Art. 178 CPF). FUENTE: Art. 93 y Art. 201")
chk("alucinacion 'Art.178 CPF' -> BLOQUEADA", r["grounded"] is False, f"metodo={r['metodo']}")
# (b) NO-REGRESION: misma respuesta SIN el numero inventado (referencia generica) -> grounded.
r = g("tractocamion alcohol federal, si me opongo que pasa?",
      _ctx_tracto,
      "Procede detencion y presentacion ante el Ministerio Publico de la Federacion "
      "conforme al Codigo Penal por oposicion a las ordenes. FUENTE: Art. 201")
chk("referencia generica al Codigo Penal SIN numero -> grounded",
    r["grounded"] is True, f"metodo={r['metodo']}")
# (c) NO-REGRESION: numero de ley externa SI respaldado verbatim en el contexto -> grounded.
r = g("que delito aplica?",
      [C("201", "Articulo 201. ...puesto a disposicion del Ministerio Publico conforme al "
                "Articulo 178 del Codigo Penal Federal, por desobediencia.", 9.0)],
      "Procede presentacion ante el MP por el Art. 178 del Codigo Penal Federal. FUENTE: Art. 201")
chk("Art.178 CPF respaldado verbatim en contexto -> grounded",
    r["grounded"] is True, f"metodo={r['metodo']}")

print("\n" + "=" * 78)
if FALLOS:
    print(f"RESULTADO: {len(FALLOS)} FALLO(S): {FALLOS}")
    sys.exit(1)
print("RESULTADO: TODAS LAS CONDICIONES PASARON ($0, sin API). Harness VERDE.")
