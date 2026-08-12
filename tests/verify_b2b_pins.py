import sys, os
BASE="/home/leoncio13_/code/paso-cero"
sys.path.insert(0, BASE); os.chdir(BASE)
import router.federal_b2b as FB

QUERIES = {
 "Q01": ("Me paro la Guardia Nacional y me quieren multar porque dicen que mi bitacora "
         "electronica no vale si no la firmo en fisico. La traigo en la aplicacion del celular. "
         "Es de a fuerzas papel firmado a mano o la puedo traer digital?"),
 "Q05": ("un oficial de la Guardia Nacional midio con cinta metrica la altura de mi parachoques "
         "trasero y me quiere multar por la norma de defensas traseras. Me puede revisar la "
         "defensa trasera cuando circulo en transito por la carretera?"),
 "Q07": ("Se me fundio un faro delantero de noche y me paro una patrulla federal. De cuanto es la "
         "multa por faro fundido si mi vehiculo es autotransporte federal de carga comparado con "
         "uno particular?"),
 "Q03_control": ("una eslinga de amarre se aflojo. Tengo derecho a apretar mis bandas con mi rachet "
                 "antes de que me sancionen?"),  # NO debe disparar pines
}

WANT = {"Q01":"NOM087-4.3", "Q05":"NOM014-7.5", "Q07":("53","54")}

for code,q in QUERIES.items():
    merged, meta = FB.recuperar_aumentado(q, api_key="", ciudad="CARRETERAS-FEDERAL", top_k=16)
    arts=[it.get("chunk",{}).get("articulo","") for it in merged]
    pins=[it.get("chunk",{}).get("articulo","") for it in merged if it.get("_pin")]
    print(f"\n===== {code} =====")
    print(" n_pins_fed:", meta.get("n_pins_fed"), "| pin chunks:", pins)
    print(" top12 articulos:", arts[:12])
    if code in WANT:
        w=WANT[code]
        if isinstance(w,tuple):
            ok=all(x in arts for x in w)
            print(f" WANT {w} present?:", {x:(x in arts) for x in w}, "->", "PASS" if ok else "FAIL")
        else:
            print(f" WANT {w} present?:", w in arts, "->", "PASS" if w in arts else "FAIL")
    if code=="Q03_control":
        print(" pines disparados (debe ser []):", pins, "->", "PASS" if not pins else "FAIL contaminacion")
