"""
populate_cache_faq.py - Fase 7.3: Pre-poblacion del Cache Semantico
====================================================================
Ejecutar UNA VEZ despues de cada deploy para garantizar que las preguntas
mas frecuentes esten en cache desde el arranque del servidor Streamlit.

Sin pre-poblacion, el cache empieza vacio en cada restart y las primeras
N consultas siempre van al pipeline completo, con riesgo de fallo por
API saturada o timeout. Con este script, esas preguntas tienen respuesta
garantizada incluso si la API de Anthropic tiene problemas.

Las respuestas se guardan en 07-index/cache_semantico.json y search.py
las carga automaticamente al iniciar (ver funcion cache_cargar_desde_disco).

Uso:
  python populate_cache_faq.py                   # usa ANTHROPIC_API_KEY del .env
  python populate_cache_faq.py --ciudad CDMX
  python populate_cache_faq.py --dry-run         # muestra las preguntas sin ejecutar
  python populate_cache_faq.py --forzar          # re-genera respuestas ya cacheadas

Estimado de costo: ~$0.05-0.10 USD (25 preguntas x pipeline completo)
Tiempo estimado:   ~3-5 minutos
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent

# ---------------------------------------------------------------------------
# Preguntas frecuentes del abogado vial CDMX
# Organizadas por categoria: estas cubren el 80% del trafico real del sistema.
# ---------------------------------------------------------------------------
FAQS_CDMX = [
    # Categoria 1: Licencia
    "no traigo mi licencia, me van a llevar al corralon?",
    "me detuvieron sin licencia, que me puede pasar?",
    "cuanto es la multa por no portar licencia de conducir?",

    # Categoria 2: Placas foraneas
    "tengo placas de otro estado, me pueden multar en CDMX?",
    "cuanto es la multa por traer placas foraneas?",
    "me quitaron la placa delantera por ser de fuera, es legal?",

    # Categoria 3: Corralon y grua
    "me llevaron al corralon, como recupero mi carro?",
    "cuanto tiempo tienen para soltar mi vehiculo del deposito?",
    "cuanto cuesta sacar el carro del corralon?",

    # Categoria 4: Araña / cepo / inmovilizador
    "me pusieron la araña, que hago?",
    "cuanto tiempo me pueden tener con el cepo puesto?",
    "me pusieron el inmovilizador en zona de parquimetro, que hago?",

    # Categoria 5: Alcoholimetro
    "cuanto es el limite de alcohol para manejar en CDMX?",
    "me detuvieron en alcoholimetro, que pasa si marco positivo?",

    # Categoria 6: Velocidad
    "cual es la velocidad maxima permitida en zona urbana?",
    "a cuantos kilometros puedo ir en vialidad primaria?",

    # Categoria 7: Multas y pagos
    "donde pago una multa de transito en CDMX?",
    "hay descuento si pago la multa rapido?",
    "cuanto tiempo tengo para pagar la multa?",

    # Categoria 8: Cinturon y menores
    "me multaron por no traer cinturon, cuanto es?",
    "puedo llevar a mi bebe en el asiento delantero?",

    # Categoria 9: Verificacion
    "me pararon por no tener verificacion, que me pasa?",
    "cuanto es la multa por circular sin verificacion vigente?",

    # Categoria 10: Semaforo y senales
    "me pusieron infraccion por pasarme el rojo, cuanto es?",
    "me pusieron una fotomulta, como la impugno?",
]


def _cargar_env():
    env_path = BASE_DIR / ".env"
    if env_path.exists():
        for linea in env_path.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _cache_disco_path() -> Path:
    return BASE_DIR / "07-index" / "cache_semantico.json"


def cargar_cache_disco() -> list:
    """Carga el cache persistente desde disco (si existe)."""
    p = _cache_disco_path()
    if not p.exists():
        return []
    try:
        with open(p, "r", encoding="utf-8") as f:
            datos = json.load(f)
        # Quitar los vectores numpy (no se pueden serializar/deserializar facilmente)
        # El cache en disco guarda todo EXCEPTO el campo 'vector' que se recalcula en RAM
        return datos
    except Exception:
        return []


def guardar_cache_disco(entradas: list) -> None:
    """Persiste el cache en disco sin los vectores (se recalculan al cargar en RAM)."""
    p = _cache_disco_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    # Serializar sin el campo 'vector' (numpy array no es JSON-serializable)
    entradas_sin_vector = [
        {k: v for k, v in e.items() if k != "vector"}
        for e in entradas
    ]
    with open(p, "w", encoding="utf-8") as f:
        json.dump(entradas_sin_vector, f, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(
        description="Pre-pobla el cache semantico con las FAQs del abogado vial"
    )
    parser.add_argument("--ciudad",   default="CDMX",
                        help="Ciudad a usar en el filtro (default: CDMX)")
    parser.add_argument("--top-k",   type=int, default=8,
                        help="Top-K para cada consulta (default: 8)")
    parser.add_argument("--dry-run", action="store_true", default=False,
                        help="Solo muestra las preguntas sin ejecutar el pipeline")
    parser.add_argument("--forzar",  action="store_true", default=False,
                        help="Re-genera respuestas aunque ya esten en cache")
    parser.add_argument("--pausa",   type=float, default=2.0,
                        help="Segundos de pausa entre preguntas para no saturar API (default: 2)")
    args = parser.parse_args()

    _cargar_env()

    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))

    try:
        import search as search_mod
    except Exception as e:
        print(f"[ERROR] No se pudo importar search.py: {e}")
        sys.exit(1)

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        print("[ERROR] ANTHROPIC_API_KEY no configurada. Agrega al .env o exporta la variable.")
        sys.exit(1)

    faqs = FAQS_CDMX
    print("=" * 65)
    print("  POPULATE CACHE FAQ — Fase 7.3 (Pre-poblacion del cache)")
    print(f"  Ciudad: {args.ciudad}  |  Top-K: {args.top_k}  |  FAQs: {len(faqs)}")
    print("=" * 65)

    if args.dry_run:
        print("\n  Modo DRY-RUN — preguntas que se cachearian:\n")
        for i, q in enumerate(faqs, 1):
            print(f"  {i:2d}. {q}")
        print(f"\n  Total: {len(faqs)} preguntas")
        sys.exit(0)

    # Cargar cache existente desde disco
    cache_disco = cargar_cache_disco()
    queries_en_cache = {e.get("query", "") for e in cache_disco}
    print(f"  Cache en disco: {len(cache_disco)} entradas previas")

    nuevas_entradas = []
    errores = 0

    for i, pregunta in enumerate(faqs, 1):
        print(f"\n  [{i:2d}/{len(faqs)}] {pregunta[:70]}")

        if not args.forzar and pregunta in queries_en_cache:
            print(f"         [SKIP] ya en cache")
            continue

        try:
            t0 = time.time()

            # Pipeline completo
            resultados, meta_loop = search_mod.buscar_con_evaluacion(
                query=pregunta,
                top_k=args.top_k,
                filtro_ciudad=args.ciudad,
                verbose=False,
                api_key=api_key,
            )

            respuesta, uso = search_mod.generar_respuesta(
                query=pregunta,
                chunks=resultados,
                api_key=api_key,
                modelo_llm="claude-sonnet-4-6",
                meta_loop=meta_loop,
            )

            t1 = time.time()
            dur = round(t1 - t0, 1)

            if uso.get("guardrail_interceptado"):
                print(f"         [GUARDRAIL] respuesta bloqueada, no se cachea")
                continue

            if meta_loop.get("bloqueado"):
                print(f"         [BLOQUEADO] contexto insuficiente, no se cachea")
                continue

            # Guardar en cache de search_mod (en RAM)
            search_mod.cache_guardar(pregunta, resultados, meta_loop, respuesta, uso)

            # Recoger la entrada que acaba de guardarse (ultima del cache en RAM)
            if search_mod._CACHE_SEMANTICO:
                nuevas_entradas.append(search_mod._CACHE_SEMANTICO[-1])

            suficiente = meta_loop.get("suficiente", True)
            iteraciones = meta_loop.get("iteraciones", 1)
            tokens_in = uso.get("input_tokens", 0)
            tokens_out = uso.get("output_tokens", 0)
            costo = uso.get("costo_usd", 0.0)

            print(f"         OK  {dur}s | iter={iteraciones} | "
                  f"suf={'si' if suficiente else 'no'} | "
                  f"tokens={tokens_in}in/{tokens_out}out | ${costo:.4f}")

        except KeyboardInterrupt:
            print("\n  [INTERRUMPIDO] Guardando cache parcial...")
            break
        except Exception as exc:
            print(f"         [ERROR] {type(exc).__name__}: {str(exc)[:80]}")
            errores += 1

        # Pausa entre consultas para no saturar la API
        if i < len(faqs):
            time.sleep(args.pausa)

    # Persistir en disco
    todas_entradas = cache_disco + nuevas_entradas
    # Deduplicar por query
    dedup: dict = {}
    for e in todas_entradas:
        q = e.get("query", "")
        if q:
            dedup[q] = e
    entradas_finales = list(dedup.values())

    guardar_cache_disco(entradas_finales)

    print("\n" + "=" * 65)
    print(f"  Cache guardado: {len(entradas_finales)} entradas en {_cache_disco_path().name}")
    print(f"  Nuevas esta ejecucion: {len(nuevas_entradas)}  |  Errores: {errores}")
    print("=" * 65)
    print("\n  PROXIMO PASO:")
    print("  Al iniciar Streamlit, search.py cargara este cache automaticamente.")
    print("  Las FAQs tendran respuesta instantanea sin llamar a la API.")


if __name__ == "__main__":
    main()
