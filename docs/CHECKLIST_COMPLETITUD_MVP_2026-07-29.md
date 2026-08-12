# Checklist de completitud por rama del MVP — 2026-07-29 (PASO 1, HANDOFF #73)

MVP = 3 ramas cruzándose: COMEX + FISCAL + LABORAL. Estado del corpus/ tras Paso 1.
$0. Marca lo que FALTA por rama.

## RAMA FISCAL — corpus/FISCAL/raw_pdfs/ (12 PDFs)
Leyes:   CFF ✓ · LIVA ✓ · LIEPS ✓ · LFD ✓ · LISR ✓ · RMF_2026 ✓ · LFPIORPI ✓
Reglam.: RCFF ✓ (DOF 02-04-2014) · RLIVA ✓ (25-09-2014) · RLIEPS ✓ (04-12-2006)
         RLISR ✓ (Nuevo Regl 08-10-2015 / últ.ref 06-05-2016) ← PENDIENTE #73 RESUELTO
         LSAT ✓ (últ.ref 04-12-2018)
FALTA:   (nada crítico para el ejemplo IVA-transporte + CSD 17-H Bis)
Nota:    RLISR vigente ya colocado; el ejemplo de deducibilidad NO citará arts. derogados.

## RAMA COMEX — corpus/COMEX/raw_pdfs/ (18 PDFs núcleo + T-MEC/ 66 PDFs)
Núcleo:  Ley_Aduanera ✓ · Reglamento_Ley_Aduanera ✓ · LCE ✓ · LCPAF ✓ · LIGIE_DOF ✓
         LIGIE_TIGIE ✓ · RGCE_2026 ✓ (+compilado) · IMMEX ✓ · Decreto_IMMEX_2020 ✓
         Carta_Porte_31 ✓ · (compartidas: CFF, LIVA, LIEPS, LFD, RMF_2026) ✓
T-MEC:   34 capítulos (00–22, 24–34) + 8 cartas MX-US + anexos I–IV + 6 tariff schedules
         + protocolos + verificación aduanera + ambiental = 66 PDFs ✓
FALTA:   ⚠ Cap. 23 T-MEC (LABORAL del tratado) NO está en Downloads → NO se copió.
         ⚠ T-MEC.pdf monolítico presente = riesgo doble conteo (ver DEDUP doc §2).
Índice:  07-index/COMEX/ NO existe aún → se crea en Paso 2b (GASTA, pedir OK).

## RAMA LABORAL — corpus/LABORAL/raw_pdfs/ (6 PDFs)
Leyes:   LFT ✓ · LFTSE ✓ · LSS ✓ · LISSSTE ✓ · LINFONAVIT ✓
NOM:     NOM-035-STPS-2018 ✓ (DOF 23-10-2018) ← colocada en Paso 1
FALTA:   (nada para el cruce fiscal-laboral REPSE/CSD del MVP)
Índice:  ya indexada previamente (4,604 chunks). NOM-035 requiere reindex parcial (Paso 2b).

## RESUMEN DE FALTANTES (para pedir al usuario)
1. Cap. 23 T-MEC (Laboral) en español — opcional para MVP, refuerza cruce laboral-comercio.
2. Decisión: excluir T-MEC.pdf monolítico del reindex COMEX (recomendado).
Todo lo crítico del MVP (FISCAL/COMEX/LABORAL) está COMPLETO tras Paso 1.
