# HANDOFF — ROUTER_SYSTEM neutral por-ciudad (fuga global cerrada)

Fecha: Jun 16, 2026. Estado: DONE + verificado $0. NO re-revisar lo de abajo.

## Problema
`router/retriever_router.py` `ROUTER_SYSTEM` era un prompt COMPARTIDO con CDMX
hardcodeado: "Reglamento de la Ciudad de Mexico" + reglas Art.37/38 (moto/bici) +
Art.10 (semaforo). Al consultar CARRETERAS-FEDERAL, Haiku heredaba articulos CDMX
inexistentes en ese corpus = fuga global.

## Fix aplicado (3 ediciones core + 1 dato, todo $0)
1. retriever_router.py: `ROUTER_SYSTEM` -> `ROUTER_SYSTEM_BASE` neutral con
   placeholders `{jurisdiccion}` y `{reglas_especificas}`. Sin ciudad, sin numeros.
   `ROUTER_SYSTEM = ROUTER_SYSTEM_BASE` queda como alias compat.
2. Nueva fn `_router_system_para(estado)` ($0): lee jurisdiccion de
   `estado["catalogo"]["_meta"]["ciudad"]` y reglas opcionales de
   `_meta.reglas_router` (string o lista de bullets).
3. `_router_haiku`: `system=ROUTER_SYSTEM` -> `system=_router_system_para(_estado_actual())`.
4. router/catalogo_articulos.json (CDMX): se movio el texto EXACTO de las reglas
   Art.37/38 + Art.10 a `_meta.reglas_router`. JSON valido, 70 articulos intactos.

## Como agregar reglas a una ciudad nueva
Soltar `"reglas_router": "- bullet1\n- bullet2\n"` en `_meta` de su
`catalogo_articulos.json`. Sin reglas_router => prompt limpio sin sesgo. Cero codigo.

## Verificacion (probe $0, sin API)
- CDMX: cuerpo (reglas+cola) BYTE-IDENTICO al prompt original; jurisdiccion + Art.37/38/10 presentes.
- CARRETERAS-FEDERAL: jurisdiccion correcta; CERO fuga de Art.37/38/10/moto/semaforo/CDMX.
- AST-parse OK, lint OK, import en venv OK.
