# DIAGNOSTICO — query "sin licencia + placas foraneas" (guardado para no re-investigar)

## Estado: NINGUN archivo core fue modificado. App intacta, como paso produccion.

## El hallazgo de una linea
La app Streamlit corre el path ROUTER por defecto (app.py linea 70:
ESTRATEGIA_RAG default = "router"). La red de seguridad que SI trae Art.62 y
Art.67 vive en el path HIBRIDO (search.py), NO en el router. Por eso la app
en vivo falla esta query y el hibrido (que tu validabas) la pasaba.
=> Las pruebas de produccion corrieron en un path distinto al que usa la app.

## Por que el router falla esta query
router/catalogo_articulos.json tiene:
- titulos TODOS en blanco ("titulo": "")
- terminos = bolsa de palabras auto-extraidas, sin curar
- Art.62: sus terminos son de PAGO; NO tiene "foraneas/de fuera/otra entidad/
  placa delantera". Haiku no conecta "placas son de fuera" -> Art.62.
- Art.67: tiene "remision/deposito/arrastre" pero NO "corralon/grua".
Resultado: el router elige 44/45/46 y se pierde 62 y 67. Como Haiku no es
deterministico => "una si y una no".

## Los hechos del usuario ESTABAN CORRECTOS (verificado en el indice, verbatim)
1. Multa no portar licencia particular = 10/15/20 UMA (Art.44-I). La app lo dio OK.
2. "Retiran placa delantera o retienen licencia/tarjeta" = Art.62 parrafo placas
   foraneas. La app NO lo trajo.
3. "Es corralon" = Art.67-IV remite al deposito por Art.44-I incisos a) y b)
   (= no portar licencia). La app NO lo trajo.

## El hibrido tampoco esta 100% resuelto
En 2 corridas del path hibrido sobre esta query: corrida 1 trajo CERO Art.62;
corrida 2 si lo trajo. El reranker Haiku es no-deterministico (lost-in-the-middle
+ 12 chunks de Art.67 inundan el pool con score 0.95).

## FIX recomendado (barato, sin tocar search.py)
Opcion preferida: arreglar el ROUTER (es la mejor arquitectura para 70 arts).
A) Red determinista keyword->articulo en el router (reusar regex de search.py
   lineas 2275-2286): "placas de fuera"->62+64, "sin licencia"->44+67,
   "corralon"->67. ADITIVO, $0/query, mata el "una si y una no".
B) Reconstruir catalogo: titulos reales + disparadores coloquiales por articulo.
C) Cadena de consecuencias: licencia->{44,62,67}, foraneas->{45,62,64}.
Alternativa rapida: flip ESTRATEGIA_RAG=hibrido (pero requiere estabilizar reranker).

## Limpieza pendiente (lo que pediste hace tiempo)
Coexisten DOS motores de retrieval (router + hibrido) + muchos _diag_*.py +
varios validadores. Esa dualidad es lo que causo la confusion. Colapsar a UN
solo path es la limpieza correcta.

═══════════════════════════════════════════════════════════════════════
## RESUELTO (sesion siguiente) — Red determinista concepto-coloquial. 32/32 PASS.
═══════════════════════════════════════════════════════════════════════
Se implemento la Opcion A.A del FIX recomendado, generalizada a nivel CONCEPTO
(no parche por-palabra). Los 3 FAIL (lic_foraneas, placas_foraneas, contramano)
eran EL MISMO bug: brecha de vocabulario ciudadano<->ley, verificada verbatim:
  - "placas de fuera/otro estado/foraneas" vs ley "otra entidad federativa o pais" (Art 62/64)
  - "corralon/grua"                         vs ley "remision al deposito/arrastre" (Art 67)
  - "sentido contrario/contramano"          -> Art 8-IV existe pero se diluye entre 6/10/11/13/30

SOLUCION (aditiva, $0/query, sin tocar search.py ni app.py):
  1. NUEVO router/lexico_coloquial.json — { concepto: {triggers:[regex], articulos:[canon]} }.
     Single source of truth, editable por el experto legal sin tocar codigo.
  2. EDIT router/retriever_router.py — _red_coloquial(query) pliega al union con
     PRIORIDAD ALTA: arts_final = dedup(router + coloquial + bm25); coloquial recibe
     bonus de score y va al frente del interleave => garantizado en Top-8 de Sonnet.

RESULTADO: tests/run_eval.py = 32/32 PASS (antes 29/32). Cero regresion (la red es
union aditiva: nunca quita un articulo ya recuperado, imposible romper un PASS).
Para agregar mas jerga en el futuro: SOLO editar lexico_coloquial.json (no codigo).
