# HANDOFF — Fixes 13q Streamlit (sesión nueva). Diseño hecho, código NO aplicado.

Fecha diseño: 17-jun-2026. Basado SOLO en las 13 queries reportadas y verificado contra el corpus
real ($0). Ignora handoffs anteriores: este es autocontenido.

> Lee primero `DIAGNOSTICO_13q_streamlit.md` (mismo directorio). Aquí van SÓLO las ediciones, con
> anclas de texto copy-paste, probes $0 y reglas de no-regresión.

## REGLAS DE LA SESIÓN (presupuesto crítico ~$14)
- Aplicar código/JSON = **$0**. Sólo la confirmación end-to-end con Sonnet cuesta (~$0.02–0.03/caso).
- Editar por **ancla de texto** (NO por nº de línea; search.py se mueve). `python -c "import ast,search"`
  o `python -m py_compile search.py` tras cada edición ($0).
- Correr probes $0 ANTES de pedir cualquier corrida pagada. Pídele al usuario que corra los probes
  en SU terminal (=$0 Anthropic) y pegue la salida.
- **NO romper** las 7 que ya pasan: Q3, Q4, Q5, Q6, Q10, Q12, Q13.
- Orden recomendado por impacto/seguridad: **FIX A → FIX D → FIX C → FIX B.**

---

## FIX A — TONO: siempre calma y respeto (search.py, SYSTEM_PROMPT)  [CRÍTICO, $0, global]

PROBLEMA: el prompt arranca "Sé brutal y directo." y genera consejos confrontativos
("díselo en voz alta y graba el momento", "exige"). El usuario lo marcó inaceptable: el consejo
SIEMPRE debe ser mantener la calma y hablar con respeto al oficial, aunque el oficial no tenga razón.

### Edición A.1 — suavizar el encabezado
ANCLA (search.py, ~línea 974):
```
    "Eres un abogado vial de emergencia. El conductor está en pánico frente a un agente. "
    "Tienes 15 segundos para darle la respuesta. Sé brutal y directo.\n\n"
```
REEMPLAZO:
```
    "Eres un abogado vial de emergencia. El conductor está en pánico frente a un agente. "
    "Tienes 15 segundos para darle la respuesta. Sé claro, directo y sereno.\n\n"
```

### Edición A.2 — añadir REGLA DE TONO dura dentro de "REGLAS DURAS:"
ANCLA (dentro del bloque "REGLAS DURAS:", justo después de la línea de la lista taxativa del Art.67;
elige una línea estable como ancla, p.ej. la que empieza con "- PROHIBIDO repetir la respuesta"):
```
    "- PROHIBIDO repetir la respuesta ni añadir aclaraciones después de la FUENTE.\n"
```
INSERTAR INMEDIATAMENTE DESPUÉS:
```
    "- TONO OBLIGATORIO (regla inquebrantable): el consejo de '¿qué hacer ahora?' SIEMPRE debe ser "
    "mantener la calma y dirigirse al oficial con respeto, AUNQUE el oficial no tenga la razón. "
    "PROHIBIDO sugerir confrontar, retar, gritar, hablar 'en voz alta/grave', grabar de forma "
    "provocadora, humillar o amenazar al agente. El usuario puede conocer sus derechos y pedir el "
    "folio/identificación con educación; nunca lo incites a un enfrentamiento. Si procede documentar, "
    "dilo como 'puedes registrar los datos con calma', no como una provocación.\n"
```

VERIFICACIÓN A ($0): re-correr Q7 por probe $0 si existe runner local sin Sonnet, o inspección visual.
La confirmación real (que Sonnet ya no diga "voz alta/graba") cuesta ~$0.03 — pedir OK antes.
NO-REGRESIÓN: el resto del formato (VEREDICTO, viñetas, FUENTE) intacto.

---

## FIX D — RECUPERACIÓN CDMX: mapear "cinturón" al Art.37 (deber de uso)  [$0, sólo JSON]

PROBLEMA Q11: el sistema citó Art.40 Frac.II inc.k ("cinturones para cada ocupante" = EQUIPAMIENTO),
no el deber de USARLO. El correcto es **Art.37 Frac.II inc.b** (CDMX): "Asegurarse que todos los
pasajeros utilicen correctamente el cinturón de seguridad, además de colocarse el propio" → sanción
"5, 7 o 10 veces la UMA + 1 punto" (Art.37 Frac.II incisos a,b,d,e). El léxico CDMX
(`router/lexico_coloquial.json`, sólo 4 conceptos) NO tiene "cinturón".

ARCHIVO: `router/lexico_coloquial.json`  (este es el léxico de CDMX/default; formato confirmado).
Añadir al array `conceptos` un nuevo objeto (mismo formato que los existentes):
```
    {
      "concepto": "cinturon_uso",
      "triggers": ["cinturon", "cinturón", "sin cinturon", "me (quite|saque) el cinturon",
                   "no (traia|llevaba|tenia) (el |puesto el )?cinturon", "no me puse el cinturon"],
      "articulos": ["37"]
    }
```
NOTA: usar SOLO Art.37 (deber de uso). NO añadir Art.40 (equipamiento) para no reintroducir el ruido
que causó el fallo. Si el chunker normaliza acentos, dejar ambos "cinturon"/"cinturón" en triggers.

VERIFICACIÓN D ($0): probe de recuperación pura (sin Sonnet) sobre la query Q11
("estaba en un semáforo… me quité el cinturón… policía me quiere infraccionar"), ciudad=CDMX,
y confirmar que **Art.37 aparece en el pool recuperado** (idealmente top-12). Plantilla en §PROBES.
NO-REGRESIÓN: correr Q10 (sin licencia) y Q12 (celular) por el mismo probe → su artículo no cambia.

---

## FIX C — GATE UBER: ampliar disparadores + priorizar pool AERO  [$0 aplicar, probe $0]

PROBLEMA: (Q8) consulta Uber/amparo sin la palabra "aeropuerto" → gate no dispara → va a federal puro,
que no tiene el amparo → bloqueo. (Q9) gate dispara pero el merge mete artículos federales de ruido;
Sonnet cita Art.33 federal (fuera de contexto) → bloqueo.

ARCHIVO: `router/aeropuerto.py`.

### Edición C.1 — ampliar `_TRIGGERS` a la intención Uber (manteniéndolo cerrado para el resto)
ANCLA:
```
_TRIGGERS = [r"\baeropuerto\b", r"\baeroportuari"]
```
REEMPLAZO (añade intención plataforma+amparo; sigue sin disparar para queries de tránsito normal):
```
_TRIGGERS = [
    r"\baeropuerto\b", r"\baeroportuari",
    r"\buber\b", r"\bdidi\b", r"\bplataforma\b",
    r"\bamparo\b", r"\bdesacato\b", r"\bsuspension definitiva\b",
    r"permiso federal de pasaje", r"servicio de pasaje",
]
```
PITFALL: "plataforma" puede ser ambiguo (plataforma de un camión). Si en pruebas dispara de más,
quitar `\bplataforma\b` y quedarse con uber/didi/amparo/desacato. Verificar con el probe de
no-contaminación (§PROBES) que queries federales normales NO disparen el gate.

### Edición C.2 — evitar que el generador cite ruido federal cuando el gate disparó
En `recuperar_aumentado` (ancla `aero = _fetch_aeropuerto(query)` y el merge siguiente), cuando hay
señal Uber fuerte (amparo/desacato/permiso de pasaje), **priorizar AERO y recortar el ruido federal**.
Opción mínima de bajo riesgo: subir el peso/score de los chunks AERO ya está (rerank_score ~9.8) y
ponerlos primero (ya van primero). El fallo de Q9 fue que el generador igual citó Art.33 federal
presente en el pool. Mitigación $0 sin tocar core: en el merge, **limitar los fed_chunks a top-N
pequeño (p.ej. 4) cuando hay señal Uber**, para que el grueso del contexto sea AERO. Ancla:
```
    for it in (aero + (fed_chunks or [])):                 # aeropuerto PRIMERO (prioridad)
```
Cambiar a (recorte condicional del ruido federal cuando hay señal Uber clara):
```
    _senal_uber = bool(re.search(r"uber|didi|amparo|desacato|permiso federal", _norm(query)))
    _fed = (fed_chunks or [])[:4] if _senal_uber else (fed_chunks or [])
    for it in (aero + _fed):                               # aeropuerto PRIMERO (prioridad)
```
(El módulo ya importa `re` y define `_norm`.) Esto reduce la probabilidad de que Sonnet cite un
artículo federal de ruido sin quitar el respaldo federal legítimo.

VERIFICACIÓN C ($0): probe `tests/_probe_aeropuerto_gate.py` (si existe) para gate+no-contaminación;
además un probe nuevo que confirme que Q8 ("desacato… ultimátum…") AHORA dispara el gate y trae AERO-67.
La confirmación de que Q8/Q9 RESPONDEN bien end-to-end cuesta Sonnet (~$0.05 las dos) — pedir OK.
NO-REGRESIÓN: Q7 (con "aeropuerto") sigue disparando y respondiendo; queries federales normales
(Q1–Q6) NO disparan el gate (probe de no-contaminación).

---

## FIX B — FALSO POSITIVO Capa 2 (juez Haiku): ventana art-aware  [$0 aplicar, probe $0]

PROBLEMA Q1/Q2: respuestas CORRECTAS y grounded bloqueadas porque el resumen que ve el juez Haiku
(`_ctx_resumen`) decapita el dato decisivo. Ejemplos verificados contra corpus:
- Q1: Art.86 Frac.II = "30 a 40 veces… autotransporte federal" ✓ existe; juez no lo confirmó.
- Q2: Art.49 Frac.I = "tres linternas… tres dispositivos reflectantes portátiles… 180 metros" ✓
  literal, pero vive después del char 600 del chunk → el recorte `[:600]` lo cortó.

ARCHIVO: `search.py`, dentro de `validar_groundedness` (def en ~3764). ANCLA del resumen del juez:
```
        _ctx_resumen = "\n".join(
            f"[{i+1}] Art.{c.get('chunk', {}).get('articulo', '?')}: "
            + c.get("chunk", {}).get("texto", "")[:600].replace("\n", " ")
            for i, c in enumerate(chunks[:12])
        )
```
FIX (art-aware): garantizar que los chunks de los artículos que la RESPUESTA cita entren al resumen
COMPLETOS (recortados en frontera de oración, no a mata-carácter), aunque estén en posición >12.
Reemplazo sugerido:
```
        # Art-aware: prioriza los chunks de los articulos que la respuesta CITA, para
        # que el juez vea el monto/condicion decisivo aunque viva mas alla de [:600] o pos>12.
        def _recorte_oracion(t: str, n: int) -> str:
            t = (t or "").replace("\n", " ")
            if len(t) <= n:
                return t
            corte = t[:n]
            pmax = max(corte.rfind(". "), corte.rfind("; "))
            return (corte[:pmax + 1] if pmax > int(n * 0.6) else corte) + " […]"
        _arts_citados = arts_en_respuesta if 'arts_en_respuesta' in dir() else set()
        _prior = [c for c in chunks
                  if str(c.get("chunk", {}).get("articulo", "")).strip() in _arts_citados]
        _resto = [c for c in chunks if c not in _prior]
        _orden = (_prior + _resto)[:12]
        _ctx_resumen = "\n".join(
            f"[{i+1}] Art.{c.get('chunk', {}).get('articulo', '?')}: "
            + _recorte_oracion(c.get("chunk", {}).get("texto", ""), 900)
            for i, c in enumerate(_orden)
        )
```
NOTA: `arts_en_respuesta` ya se calcula antes en la misma función (set de artículos citados). Verificar
que esté en scope en ese punto; si no, mover su cálculo arriba o recomputar con el mismo regex
`re.findall(r"(?:art(?:iculo)?\.?\s*)(\d+)", respuesta_n, re.I)`.
PITFALL: no subir a "todo el pool × texto completo" — mete ruido y degrada al juez (y sube tokens).
12 chunks con prioridad a los citados y recorte en oración a ~900 chars es el punto medido.

VERIFICACIÓN B ($0): si existe `tests/_probe_4_bloqueadas.py`, adaptarlo para Q1/Q2 (reconstruir el
`_ctx_resumen` nuevo y confirmar "monto/dato VISIBLE para Haiku = True"). Sólo cuando dé True, correr
Q1/Q2 en vivo (~$0.04) para confirmar que el juez ya las deja pasar — pedir OK.
NO-REGRESIÓN: Q9 debe SEGUIR bloqueada (citó Art.33 fuera de contexto = bloqueo correcto). Confirmar
que el fix B no convierte ese true-positive en falso permitir: como Art.33 NO está en `arts_en_contexto`,
la Capa 1 lo bloquea antes de llegar al juez. OK.

---

## §PROBES — plantillas $0 (sin Sonnet) para correr en terminal del usuario

> Todos usan SOLO el retriever/router (Haiku barato o nada). Cero Sonnet. Pegar salida en sesión nueva.

### Probe recuperación (FIX D y C) — ¿qué artículos trae el pool?
```python
# tests/_probe_recuperacion_13q.py
import os, sys; sys.path.insert(0, os.getcwd())
from router import retriever_router as RR
CASOS = [
    ("CDMX", "me quité el cinturón en el semáforo para agarrar algo, el policía me quiere infraccionar"),  # esperado: Art.37
    ("CARRETERAS-FEDERAL", "soy conductor de uber, juez dio ultimátum de desacato a la guardia nacional"),  # esperado: gate->AERO-67
]
for ciudad, q in CASOS:
    chunks, meta = RR.buscar_con_router(q, api_key=os.environ.get("ANTHROPIC_API_KEY",""), ciudad=ciudad)
    arts = [str(c.get("chunk",{}).get("articulo","")) for c in (chunks or [])]
    print(f"\n[{ciudad}] {q[:50]}")
    print("  estrategia:", meta.get("estrategia"), "| gate:", meta.get("aeropuerto_gate"))
    print("  arts pool:", arts[:15])
```
(Para probar el gate de FIX C usar el despachador real de app.py `_recuperar`, no RR directo, porque
el gate vive en app.py. Adaptar el import a `from app import _recuperar` si está expuesto.)

### Probe no-contaminación (FIX C) — queries federales normales NO disparan gate
```python
from router import aeropuerto as A
for q in ["humo negro y válvula de escape en mi tráiler", "no traigo tarjeta de circulación",
          "equipo de emergencia para carretera federal"]:
    assert not A.gate(q), f"FALSO DISPARO: {q}"
print("OK: ninguna federal normal dispara el gate")
```

---

## CHECKLIST
- [ ] FIX A.1 + A.2 (tono) aplicado, py_compile OK.
- [ ] FIX D (léxico cinturón→Art.37) aplicado, JSON válido.
- [ ] FIX C.1 + C.2 (gate Uber) aplicado, py_compile OK.
- [ ] FIX B (ventana art-aware juez) aplicado, py_compile OK.
- [ ] Probes $0 verdes (recuperación + no-contaminación) — pegados por el usuario.
- [ ] (Opcional, pagado, con OK) corrida en vivo Q1,Q2,Q7,Q8,Q9,Q11 para confirmar end-to-end (~$0.15).
- [ ] git commit por fix (mensajes separados) sólo tras verde.

## NO TOCAR (verdades verificadas contra corpus en esta sesión)
- Q3,Q4,Q5,Q6,Q10,Q12,Q13 PASAN y están bien encuadradas. No re-trabajar.
- El bloqueo de Q9 por citar Art.33 es técnicamente correcto (Art.33 no está en contexto); FIX C ataca
  la CAUSA (ruido en el pool), no el guardrail.
- El rechazo honesto de Q6 ("no contiene ese dato") es el comportamiento ideal. No "arreglarlo".
- Corpus: federal=669 chunks, CDMX=embeddings/ 876 chunks, AERO=35 (32 amparo + 3 tabulador).
