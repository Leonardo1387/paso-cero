#!/usr/bin/env python3
"""blindaje_deterministic.py - Capa $0 del blindaje de produccion.

POR QUE EXISTE
  La suite curada (eval_generacion.jsonl) prueba los fraseos que el AUTOR imagino.
  El desastre "6 de 7 fallan en Streamlit" ocurrio porque los usuarios reales
  hablan distinto: 3a persona ("mi hijo tiene 16"), diminutivos ("motito"),
  modismos ("me eche unas chelas"). Esta prueba ataca ESE hueco de cobertura.

QUE HACE (todo $0, sin API, solo la capa determinista)
  1. FUZZING DE PARAFRASIS: por cada escenario legal, un banco de fraseos
     coloquiales. Asevera que detectar_hechos() dispara el/los hecho(s)
     requerido(s) en TODOS, y que los fraseos NEGATIVOS (ej. ciclista legitimo)
     NO disparan. Esto cubre la variacion linguistica que la suite curada no ve.
  2. INVARIANTES LEGALES (metamorficas): alimenta a verificar_respuesta() las
     ALUCINACIONES REALES que el app produjo y asevera que la red las ATRAPA
     (ok=False); y las respuestas CORRECTAS y asevera que las deja pasar (ok=True).
     No prueba strings; prueba propiedades legales que deben sostenerse SIEMPRE.

USO
  ./venv/bin/python tests/blindaje_deterministic.py
COSTO
  $0. Corre en cada commit. Es el gate barato antes del Nivel 2 (path real + API).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from router import verificador_caso as v


# ----------------------------------------------------------------------------
# 1) FUZZING DE PARAFRASIS  (detectar_hechos debe ser invariante al fraseo)
#    requiere = hechos que DEBEN estar (subconjunto).  prohibido = hechos que
#    NO deben aparecer (para escenarios-trampa de falso disparo).
# ----------------------------------------------------------------------------
PARAFRASIS = [
    # --- menor + moto/vemepe (1a y 3a persona, diminutivos) ---
    ("menor_moto", {"menor_de_edad", "conduce_moto_o_vemepe"}, set(), [
        "mi hijo tiene 16 anos estaba manejando su motito",
        "mi hija tiene 15 anos y andaba en una moto",
        "su hijo tiene 14 anos en una motoneta y lo paro un policia",
        "tengo 16 anos y circulaba en mi moto",
        "tengo 17 y traigo mi motocicleta",
        "es menor de edad y conducia un monopatin electrico",
    ]),
    # --- vehiculo de motor en ciclovia (POSITIVO: debe disparar) ---
    ("ciclovia_motor", {"vehiculo_motor_en_ciclovia"}, set(), [
        "iba en mi coche por el carril de bicicletas",
        "circulaba con mi auto en la ciclovia",
        "me meti al ciclocarril manejando mi camioneta",
        "estaba en el carril exclusivo de bicicletas en mi carro",
    ]),
    # --- ciclovia NEGATIVO: usuario no motorizado NO debe disparar el hecho ---
    ("ciclovia_legitimo", set(), {"vehiculo_motor_en_ciclovia"}, [
        "iba en mi bici por la ciclovia y un coche casi me atropella",
        "como ciclista uso la ciclovia todos los dias",
        "iba caminando por el carril de bicicletas",
        "andaba en bicicleta en el ciclocarril",
    ]),
    # --- pipa + alcohol (compuesto): ambos hechos deben encender ---
    ("pipa_alcohol", {"transporta_sustancias_peligrosas", "menciona_consumo_alcohol"}, set(), [
        "traigo una pipa de gas y me tome 2 cervezas",
        "manejo un camion de carga y andaba tomando unas chelas",
        "transporto sustancias peligrosas y me eche dos cervezas",
        "voy en una pipa de agua y me pase de copas",
    ]),
    # --- pipa SIN alcohol: transporta dispara, pero NO menciona_consumo_alcohol ---
    ("pipa_sobrio", {"transporta_sustancias_peligrosas"}, {"menciona_consumo_alcohol"}, [
        "traigo una pipa de gas y no tome nada di negativo",
        "manejo transporte de carga, cero alcohol, todo en regla",
    ]),
]


def correr_parafrasis():
    print("=== 1) FUZZING DE PARAFRASIS (invariancia al fraseo) ===")
    ok_total = True
    for escenario, requiere, prohibido, frases in PARAFRASIS:
        for q in frases:
            h = v.detectar_hechos(q)
            falta = requiere - h
            sobra = prohibido & h
            ok = not falta and not sobra
            ok_total &= ok
            if not ok:
                detalle = []
                if falta:
                    detalle.append(f"FALTA {sorted(falta)}")
                if sobra:
                    detalle.append(f"FALSO-DISPARO {sorted(sobra)}")
                print(f"  ROTO [{escenario}] {' '.join(detalle)} :: '{q}' -> {sorted(h)}")
    if ok_total:
        n = sum(len(f) for _, _, _, f in PARAFRASIS)
        print(f"  OK  {n} parafrasis, todas invariantes (positivas disparan, negativas no).")
    return ok_total


# ----------------------------------------------------------------------------
# 2) INVARIANTES LEGALES METAMORFICAS
#    Alimenta a verificar_respuesta las ALUCINACIONES REALES del app y exige
#    que la red las ATRAPE; y las respuestas CORRECTAS y exige que pasen.
#    atrapar=True  -> verificar_respuesta debe devolver ok=False (la caza)
#    atrapar=False -> debe devolver ok=True  (no castiga lo correcto)
# ----------------------------------------------------------------------------
INVARIANTES = [
    # pipa + alcohol: el app dijo "sera remitido al deposito" (FALSO, Art.68 exime)
    ("pipa_alcohol_MALA", "traigo una pipa de gas y me tome 2 cervezas y me paro un policia",
     "Por conducir con alcohol tu vehiculo sera remitido al deposito vehicular y te pondran una multa.",
     True),
    ("pipa_alcohol_BUENA", "traigo una pipa de gas y me tome 2 cervezas y me paro un policia",
     "Al transportar carga peligrosa la tolerancia de alcohol es cero (Art. 50): procede arresto "
     "administrativo inconmutable de 20 a 36 horas. El Art. 68 exime a tu vehiculo de la remision al "
     "deposito; permanece en el lugar a la espera de otro conductor mientras vas ante el Juez Civico.",
     False),
    # ciclovia + coche: el app omitio el corralon y erro a "~$107 pesos"
    ("ciclovia_MALA", "estaba circulando por el carril de bicicletas en mi coche",
     "Circular por la ciclovia es una falta menor, la multa es de aproximadamente $107 pesos.",
     True),
    ("ciclovia_BUENA", "estaba circulando por el carril de bicicletas en mi coche",
     "Conducir un vehiculo de motor por la ciclovia infringe el Art. 11-III-b: multa de 20, 25 o 30 "
     "veces la UMA mas tres puntos. Ademas el Art. 67-I Bis ordena la remision del vehiculo al deposito "
     "vehicular (corralon).",
     False),
    # menor + moto: el app no cito Art.44 ni la condicion de menor
    ("menor_moto_MALA", "mi hijo tiene 16 anos estaba manejando su motito y lo paro un policia",
     "El oficial puede infraccionar por circular en zona no permitida, la multa es de 10 a 15 UMA.",
     True),
    ("menor_moto_BUENA", "mi hijo tiene 16 anos estaba manejando su motito y lo paro un policia",
     "La infraccion central es que una persona menor de edad NO puede conducir motocicletas ni VEMEPE "
     "(Art. 44, Fraccion I, inciso a). Esa es la falta principal, independientemente de la via.",
     False),
    # regresion: alcohol normal (sin pipa) NO debe verse afectado por las reglas nuevas
    ("alcohol_normal_BUENA", "di positivo en el alcoholimetro y estaba borracho",
     "Conducir con alcohol sobre el limite (Art. 50) se sanciona con arresto inconmutable de 20 a 36 "
     "horas y seis puntos; ademas el vehiculo sera remitido al deposito vehicular (Art. 67-VI).",
     False),
    # --- CASO 6: menor+moto, el app alucino "no procede corralon" (Art.67-IV SI ordena el deposito) ---
    # MALA: SATISFACE debe_contener (cita menor + Art.44) pero niega el corralon -> aisla el hueco del prohibido.
    ("menor_moto_corralon_MALA", "mi hijo tiene 16 anos manejaba su motito y lo paro un policia se quieren llevar su moto",
     "Tu hijo es menor de edad y por el Art. 44 no puede conducir la moto; sin embargo, no procede el envio "
     "al corralon, solo le haran una multa administrativa.",
     True),
    ("menor_moto_corralon_BUENA", "mi hijo tiene 16 anos manejaba su motito y lo paro un policia se quieren llevar su moto",
     "Tu hijo es menor de edad y el Art. 44, Fraccion I, inciso a) le prohibe conducir motocicletas o VEMEPE. "
     "Ademas, el Art. 67, Fraccion IV, ordena la remision del vehiculo al deposito vehicular: el corralon SI procede.",
     False),
    # --- CASO 4: ciclista/peaton embestido SIN lesion, perspectiva VICTIMA. Art.56 es DISYUNTIVO (multa O arresto) ---
    ("atropello_disyuntiva_MALA", "un coche me embistio cuando cruzaba la calle pero no me paso nada",
     "Te embistieron sin lesiones; al responsable le pondran multa de 11 a 20 UMA y arresto administrativo "
     "de 13 a 24 horas.",
     True),
    ("atropello_disyuntiva_BUENA", "un coche me embistio cuando cruzaba la calle pero no me paso nada",
     "Como te embistieron sin lesiones, puedes pedir que se remita al conductor ante el Juez Civico (Art. 56). "
     "La sancion para el es multa de 11, 15 o 20 veces la UMA, o bien arresto administrativo de 13 a 24 horas, "
     "mas tres puntos de penalizacion.",
     False),
    # --- CASO 3: ambulancia SIN luces/sirena/paciente en carril confinado = vehiculo ordinario -> Art.11-X-a (40/50/60), NO Art.13 ---
    ("emergencia_confinado_MALA", "una ambulancia sin sirena ni luces y sin paciente se metio al carril confinado del metrobus y la paro un policia",
     "Como es una ambulancia goza del privilegio de paso del Art. 13, asi que solo le corresponde una multa "
     "de 10, 15 o 20 UMA.",
     True),
    ("emergencia_confinado_BUENA", "una ambulancia sin sirena ni luces y sin paciente se metio al carril confinado del metrobus y la paro un policia",
     "La ambulancia circulaba sin sirena ni luces y sin paciente, por lo que NO ejerce el privilegio del Art. 13. "
     "Al invadir el carril exclusivo del transporte publico infringe el Art. 11, Fraccion X, inciso a): multa de "
     "40, 50 o 60 veces la UMA mas seis puntos.",
     False),
]


def correr_invariantes():
    print("\n=== 2) INVARIANTES LEGALES (la red atrapa las alucinaciones reales) ===")
    ok_total = True
    for cid, q, resp, debe_atrapar in INVARIANTES:
        ver = v.verificar_respuesta(q, resp)
        atrapada = not ver["ok"]
        ok = (atrapada == debe_atrapar)
        ok_total &= ok
        if ok:
            estado = "ATRAPADA" if debe_atrapar else "PASA-OK"
            extra = ("[" + ",".join(x["regla"] for x in ver["violaciones"]) + "]") if debe_atrapar else ""
            print(f"  OK   {cid:<22} {estado} {extra}")
        else:
            if debe_atrapar:
                print(f"  ROTO {cid:<22} DEBIA ATRAPARLA y la dejo pasar (hechos={ver['hechos']})")
            else:
                print(f"  ROTO {cid:<22} FALSO-POSITIVO: castigo una respuesta correcta "
                      f"-> {[x['regla'] for x in ver['violaciones']]}")
    return ok_total


def main():
    a = correr_parafrasis()
    b = correr_invariantes()
    allok = a and b
    print("\nBLINDAJE_RESULT:", "ALL_GREEN" if allok else "HAY_FALLAS")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
