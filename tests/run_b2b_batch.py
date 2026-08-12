"""
Simulacion del pipeline B2B de la app para las consultas transportistas.
Llama a los mismos entry-points que app.py con es_b2b=True + ciudad=CARRETERAS-FEDERAL.
"""
import os, sys, json, textwrap
from pathlib import Path

BASE = Path(__file__).parent.parent
sys.path.insert(0, str(BASE))

# Cargar .env
try:
    from dotenv import load_dotenv
    load_dotenv(BASE / ".env", override=False)
except ImportError:
    pass

API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
CIUDAD  = "CARRETERAS-FEDERAL"
ES_B2B  = True
TOP_K   = 12
MODELO  = "claude-sonnet-4-6"
ANCHO   = 90

CONSULTAS = [
    ("Q01-bitacora-digital",
     "Me paró la Guardia Nacional y me quieren multar porque dicen que mi bitácora electrónica no vale si no la firmo en físico cada vez que me paro a comer o por una descompostura del motor. Yo la traigo bien llena en la aplicación del celular, pero el oficial me dice que digital no vale y que me va a meter una multota si no le saco el libro impreso. ¿Es de a fuerzas que tenga que ir firmada a mano en papel o la puedo traer digital sin broncas?"),
    ("Q02-eje-retractil",
     "Traigo un full doble semi con un eje retráctil levantado porque vengo vacío de regreso. En la báscula de la federal me quieren pesar y cobrar la multa contando ese eje que viene arriba como si viniera rodando en el piso. ¿Me pueden contar un eje levantado para calcular el peso máximo de mi camión?"),
    ("Q03-eslinga-correctiva",
     "Venía en la de cuota y un inspector de la SCT me detuvo en un operativo. Vio que una de mis eslingas de amarre se aflojó tantito con el movimiento del camino. Yo le dije que me dejara apretar la eslinga ahí mismo con mi rachet para seguir derecho, pero me quiere clavar la multa a fuerzas sin darme chance de corregir. ¿Tengo derecho a apretar mis bandas antes de que me sancionen?"),
    ("Q04-freno-corralonero",
     "Un federal me metió al corralón mi tracto porque según él traía una manguera de aire de los frenos un poco floja y una cámara desajustada. Mi camión tiene 10 frenos en total y solo fallaba uno. ¿Es legal que me quiten todo el camión y lo manden al depósito por una sola cámara desajustada?"),
    ("Q05-defensa-trasera-GN",
     "Me detuvieron en un operativo de revisión a media carretera y el oficial de la Guardia Nacional se puso a medir con cinta métrica la altura de mi parachoques trasero. Dice que está muy alta y que me va a multar por violar la norma de defensas traseras. ¿La Guardia Nacional me puede andar revisando o midiendo la defensa trasera cuando ando circulando en tránsito ordinario por la carretera?"),
    ("Q06-deflector-longitud",
     "Traigo un tractocamión con su tumba-viento aerodinámico arriba de la cabina. Un oficial me paró en la autopista federal y con un flexómetro me midió el largo total del camión incluyendo el copete de viento, y dice que por esos centímetros ya me pasé de las dimensiones permitidas de la ruta. ¿Los deflectores de viento cuentan para la longitud máxima de mi camión o se consideran parte de la estructura?"),
    ("Q07-faro-fundido-multa",
     "Se me fundió un faro delantero manejando de noche en la autopista y me paró una patrulla federal. El oficial me quiere aplicar una multa enorme de autotransporte federal de carga, pero yo le digo que mi camión es particular y que para mí el castigo debe ser menor según el reglamento. ¿De cuánto es legalmente la multa por traer un faro delantero fundido si mi vehículo es de autotransporte federal comparado con uno particular?"),
    ("Q08-remolque-fallido",
     "Me pararon en un punto de revisión físico-mecánica de la SCT. Resulta que una de las cajas de arrastre de mi doble semi no pasó la inspección de luces y me la quieren detener. Yo les dije que me dejen desenganchar mi tractocamión en regla para llevarme la otra caja que sí anda bien, pero el inspector dice que no, que se van a llevar todo el conjunto al corralón. ¿Me pueden retener el tractocamión si el que falla es solo uno de los remolques?"),
    ("Q09-caja-sellada",
     "Vengo manejando una caja seca completamente cerrada y sellada con los candados del cliente desde la planta. En un retén de la Guardia Nacional me están exigiendo que rompa los sellos de seguridad para abrir la caja y checar si la carga viene bien estibada y sujeta por dentro. Si rompo los sellos el cliente no me va a recibir la mercancía. ¿Me pueden obligar a abrir una caja sellada si por fuera no tiene ningún golpe ni abultamiento?"),
    ("Q10-municipio-federal",
     "Iba transitando con mi camión de carga pesada por un tramo de carretera federal libre que cruza por la zona urbana de un municipio, y un policía de tránsito municipal me paró y me quiere multar por exceso de dimensiones en su territorio. ¿Un municipio tiene la autoridad para multar al autotransporte federal en un tramo de carretera federal si no hay un convenio de entrega publicado por la SICT?"),
    ("Q11-horas-accidente",
     "Me quedé atorado casi seis horas en la autopista federal porque hubo un choque muy fuerte adelante que bloqueó toda la circulación. Cuando por fin abrieron el paso y pude avanzar, me paró la Guardia Nacional, me revisó la bitácora y me quiere multar porque excedí las 14 horas máximas de manejo diario. ¿Hay alguna excepción en la ley que me perdone la multa por pasarme de horas si el retraso fue por un accidente vial ajeno a mí?"),
    ("Q12-grua-cobro-excesivo",
     "Tuve un percance en carretera federal y una empresa de grúas autorizada por la SCT me cobró un dineral que no corresponde al tabulador oficial por el arrastre y por tener mi tractocamión en su corralón. Fui a quejarme al Centro SCT de mi estado pero me ignoraron. ¿Qué oficina o dirección de la SICT federal tiene la obligación de vigilar a los corralones y grúas privadas y sancionarlos o quitarles el permiso por cobros excesivos?"),
]


def sep(char="=", n=ANCHO):
    return char * n


def run():
    import search as S
    from app import _recuperar, _limpiar_prefijos_coleccion

    resultados_batch = []
    for codigo, consulta in CONSULTAS:
        print(f"\n{sep()}")
        print(f"  {codigo}")
        print(f"  {textwrap.fill(consulta, width=ANCHO-2)}")
        print(sep("-"))

        try:
            chunks, meta = _recuperar(
                S,
                query=consulta,
                top_k=TOP_K,
                ciudad=CIUDAD,
                api_key=API_KEY,
                es_b2b=ES_B2B,
            )

            respuesta, uso = S.generar_respuesta(
                query=consulta,
                chunks=chunks,
                api_key=API_KEY,
                modelo_llm=MODELO,
                meta_loop=meta,
            )
            respuesta = _limpiar_prefijos_coleccion(respuesta)

            print(f"\n  FUENTES ({len(chunks)} chunks | estrategia={meta.get('estrategia','?')} | b2b={meta.get('b2b_gate',False)}):")
            seen_docs = {}
            for c in chunks:
                ch = c.get("chunk", c) if isinstance(c, dict) else c
                doc = ch.get("documento", ch.get("source_path","?"))[:40]
                art = ch.get("articulo","?")
                seen_docs.setdefault(doc, []).append(art)
            for doc, arts in seen_docs.items():
                print(f"    [{doc}] arts: {', '.join(arts[:6])}")

            print(f"\n  RESPUESTA:")
            for ln in respuesta.split("\n"):
                print("  " + textwrap.fill(ln, width=ANCHO-2, subsequent_indent="  ") if ln.strip() else "")

            print(f"\n  TOKENS: {uso.get('input_tokens',0)} in / {uso.get('output_tokens',0)} out | ${uso.get('costo_usd',0):.5f} USD")

            resultados_batch.append({
                "codigo": codigo,
                "consulta": consulta[:120],
                "n_chunks": len(chunks),
                "b2b_gate": meta.get("b2b_gate", False),
                "estrategia": meta.get("estrategia","?"),
                "docs": list(seen_docs.keys()),
                "respuesta_extracto": respuesta[:600],
                "uso": uso,
            })

        except Exception as ex:
            import traceback
            print(f"  ERROR: {ex}")
            traceback.print_exc()
            resultados_batch.append({"codigo": codigo, "error": str(ex)})

    # Resumen final
    print(f"\n\n{sep('#')}")
    print("  RESUMEN BATCH B2B")
    print(sep("#"))
    total_usd = sum(r.get("uso",{}).get("costo_usd",0) for r in resultados_batch)
    ok = sum(1 for r in resultados_batch if "error" not in r)
    print(f"  Queries OK: {ok}/{len(CONSULTAS)}  |  Costo total: ${total_usd:.4f} USD")
    for r in resultados_batch:
        st = "OK" if "error" not in r else f"ERROR: {r['error'][:50]}"
        b2b = "B2B" if r.get("b2b_gate") else "---"
        print(f"  {r['codigo']}: [{b2b}] {st}")

    # Guardar JSON
    out = BASE / "tests" / "b2b_batch_results.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(resultados_batch, f, ensure_ascii=False, indent=2)
    print(f"\n  Resultados guardados en: {out}")


if __name__ == "__main__":
    run()
