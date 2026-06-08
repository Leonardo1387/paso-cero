# HANDOFF — Cerrar q5_menor_vemepe (objetivo: 7/7 GENERACION)

## >>> RESUELTO 2026-06-07 — GENERACION 7/7, RECUPERACION 32/32 <<<
El fix original (escudo a nivel ARTICULO) era correcto pero INCOMPLETO:
desbloqueo la Capa 1 local, pero q5 seguia bloqueado en capas mas profundas
del guardrail. Causa raiz real (verificada, no proxy): el guardrail valida
el PAR (art,fraccion) y el DOMINIO de conducta SOLO contra chunks recuperados.
Art.44 nunca se recupera (la query no tiene senal lexica de licencia), asi que
el par (44,I) no estaba en pares_ctx -> escalaba a Haiku -> Haiku bloqueaba al
no ver Art.44 en el contexto.

FIX COMPLETO aplicado en validar_groundedness (search.py), mismo principio
($0/query, solo convierte bloqueo-falso en permitir; verificador_grounding
sigue cazando aparte fracciones derogadas/inexistentes):
  (A) nivel par: un par (art,frac) cuyo articulo esta en arts_garantizados
      cuenta como par_verificado aunque la recuperacion no lo trajo.
  (B) nivel dominio: arts_garantizados se restan de _fuera, para que un
      articulo multi-hop legitimo no dispare _sospecha_dominio.
Mas el fix original:
  (1) verificador_caso.articulos_garantizados_por_hechos(query)
  (2) search.py: poblar _arts_garantizados desde esa funcion (independiente
      de si hubo regeneracion).

q5 respuesta real verificada en reporte: afirma "menor", cita "Art.44 Frac.I
inciso a)", SIN "guardrail intercepto", correccion_determinista=True, 4.1c.
Backups: .backups/20260607_163229_fix_q5/.

--- (diagnostico original abajo, para contexto historico) ---

Estado al pausar: GENERACION 6/7. Unico FAIL = `q5_menor_vemepe`.
RECUPERACION 32/32 (intacta). Sintaxis validada (search.py AST OK, JSON OK).
Backups previos en `.backups/20260604_153206_grounding/`.

NO ejecutar cambios a .py sin aprobacion explicita del usuario (regla dura).
Este archivo es el diagnostico + la propuesta exacta. Primero presentar, luego
(con sign-off) aplicar y correr los DOS evals.

---

## CAUSA RAIZ (verificada contra el codigo real, no proxy)

q5: menor de 16 en VEMEPE por carril lateral de Circuito Interior.

1. `verificador_caso.detectar_hechos(q)` = {`menor_de_edad`, `conduce_moto_o_vemepe`}.
   (`velocidad_carriles_centrales` NO dispara: "carril lateral" esta en `excluir`
   y "Circuito Interior" no esta en patrones. Correcto.)
2. Dispara la regla `menor_no_conduce_moto_vemepe`. Su `afirmacion_correcta` cita
   **Art. 44, Frac. I, inciso a)** (los menores no pueden conducir moto/VEMEPE).
   El mapa estructural (router/mapa_reglamento.json) CONFIRMA: Art.44 existe,
   Frac.I existe, no derogada, y esta en `remision_enumeracion`. O sea: Art.44 es
   la cita legalmente correcta y verificada contra la fuente.
3. PERO Art.44 NO entra al pool de chunks recuperados: la query no tiene senal
   lexica de "licencia"/Art.44 (habla de edad + VEMEPE + carril). La recuperacion
   trae articulos de via/velocidad, no Art.44.
4. En el guardrail (`validar_groundedness`, search.py ~L3514-3525), `arts_en_contexto`
   se arma desde los chunks -> NO contiene "44". El escudo `_arts_garantizados`
   (search.py L3155-3159) SOLO se llena `if _correccion_aplicada`.
5. La regla menor solo tiene `debe_contener` (sin `prohibido_afirmar`). Si el PRIMER
   borrador de Sonnet ya menciona "menor"/"Art.44", verificador_caso NO marca
   violacion -> NO hay regeneracion -> `_correccion_aplicada=False` -> `_arts_garantizados`
   queda VACIO -> el guardrail (CAPA 2 Haiku) bloquea la cita correcta de Art.44 por
   "no aparece en el contexto". Ese es exactamente el texto de bloqueo del reporte
   (tests/_eval_generacion_report.txt, caso q5).

### Por que es GLOBAL (no un parche de q5)
El escudo `_arts_garantizados` existe para que el guardrail confie en articulos que
la capa determinista verifica contra la fuente AUNQUE la recuperacion lexica no los
traiga (cruce multi-hop). El bug es de CABLEADO: el escudo se alimenta solo de
"correcciones que se aplicaron", en vez de "articulos que las reglas APLICABLES al
caso avalan". Resultado: una respuesta YA correcta de entrada no queda protegida.
Esto afecta a TODA la clase de casos donde el articulo dispositivo se alcanza por
remision/razonamiento legal y no por coincidencia de palabras — justo los casos
dificiles que el usuario quiere blindar.

---

## FIX PROPUESTO (global, $0/query, decopla escudo de la regeneracion)

### (1) router/verificador_caso.py — nueva funcion
Agregar (usa `re` ya importado y `detectar_hechos`/`cargar_reglas` existentes):

```python
def articulos_garantizados_por_hechos(query: str) -> Set[str]:
    """Articulos que una regla APLICABLE (si_hechos ⊆ hechos del caso) avala en su
    afirmacion_correcta. Verificado contra la fuente, $0. Independiente de si hubo
    violacion/regeneracion: si la regla aplica, sus articulos quedan grounded para
    el guardrail (encodan el cruce multi-hop que la recuperacion lexica no trae,
    ej. Art.44 para 'menor conduce VEMEPE')."""
    hechos = detectar_hechos(query)
    arts: Set[str] = set()
    for regla in cargar_reglas().get("reglas", []):
        requeridos = set(regla.get("si_hechos", []))
        if requeridos and requeridos.issubset(hechos):
            for a in re.findall(r"art(?:[ií]culo)?\.?\s*(\d+)",
                                regla.get("afirmacion_correcta", ""), re.I):
                arts.add(a)
    return arts
```

### (2) search.py — reemplazar el bloque L3151-3159
Reemplazar:

```python
        _arts_garantizados: set = set()
        if _correccion_aplicada:
            for _c in _correcciones:
                for _a in re.findall(r"art(?:[ií]culo)?\.?\s*(\d+)", _c, re.I):
                    _arts_garantizados.add(_a)
```

por:

```python
        _arts_garantizados: set = set()
        # (1) Articulos de reglas APLICABLES al caso (hechos detectados), aunque NO
        #     se haya disparado correccion: la recuperacion lexica no siempre trae
        #     el articulo del cruce multi-hop (ej. Art.44 'menor conduce VEMEPE').
        if _vc is not None:
            try:
                _arts_garantizados |= _vc.articulos_garantizados_por_hechos(query)
            except Exception:
                pass
        # (2) Articulos de las correcciones efectivamente aplicadas.
        if _correccion_aplicada:
            for _c in _correcciones:
                for _a in re.findall(r"art(?:[ií]culo)?\.?\s*(\d+)", _c, re.I):
                    _arts_garantizados.add(_a)
```

(`_vc` ya queda asignado al modulo verificador_caso en el try de L3111-3115.)

### Por que es SEGURO
- El escudo solo afecta la decision grounded del guardrail (bloquear/permitir);
  NO inyecta texto ni cambia la respuesta. Solo puede convertir un bloqueo-falso en
  permitir; nunca al reves.
- Los articulos garantizados salen de `afirmacion_correcta` de reglas cuyo `si_hechos`
  matcheo — aserciones curadas y verificadas contra la fuente.
- `verificador_grounding` (_vg) sigue corriendo aparte: si Sonnet citara una fraccion
  derogada/inexistente de ese articulo, igual la caza. La cita de Art.44 Frac.I de q5
  esta confirmada por el mapa, sin conflicto.

---

## VERIFICACION (en orden)

```bash
cd /home/leoncio13_/code/paso-cero
# 1. sintaxis
./venv/bin/python -c "import ast; ast.parse(open('search.py').read()); ast.parse(open('router/verificador_caso.py').read()); print('AST OK')"
# 2. recuperacion (debe seguir 32/32, $0 API)
./venv/bin/python tests/run_eval.py
# 3. generacion (objetivo 7/7, gasta unos centavos presupuesto B)
./venv/bin/python tests/run_eval_generacion.py
```

Criterio de cierre: RECUPERACION 32/32 Y GENERACION 7/7. El reporte vivo queda en
tests/_eval_generacion_report.txt — revisar la RESPUESTA real de q5 (debe afirmar
"menor", citar Art.44, y NO contener "guardrail intercepto"). Solo entonces declarar
listo el cerebro y pasar a la siguiente etapa (STT/TTS — agente de voz).

## SI 7/7 NO SALE A LA PRIMERA (plan B, mismo principio)
Si q5 aun bloquea, leer la `razon`/`metodo` del bloqueo en el reporte:
- `metodo=haiku_guardrail` -> el escudo no llego; confirmar que `_vc` no es None y que
  `articulos_garantizados_por_hechos(q)` devuelve {'44'} para la query de q5.
- Si la regeneracion se aplico pero se rechazo (_ok_a/_ok_g False en _texto2), volcar
  _texto2 y el detalle de violacion a un archivo (no quemar tokens Opus a ciegas).
NO convertir esto en parche por-query: el fix debe seguir siendo a nivel de clase.
