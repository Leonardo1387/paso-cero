# AUDITORIA LIBRERIA JURIDICA — PLATAFORMA B2B DESPACHOS/NOTARIAS
## Fecha: 2026-07-28 | Estado: PLAN MAESTRO (no ejecutar aun)

> Nuevo modelo de negocio Nivel 1: B2B para despachos y notarías.
> El sistema lee DOF + Gaceta Oficial cada dia, detecta instrumentos jurídicos
> relevantes por rama, los envía al despacho. El "cerebro legal" RAG responde
> consultas con citas exactas de artículos + reglas RMF.
> Este documento define la libreria completa necesaria, los gaps, y las
> instrucciones para reorganizar y auditar los FAISS existentes.

---

## PARTE 1 — TAXONOMIA DE RAMAS Y PRODUCTOS

### Ramas a servir (prioridad de arranque)

| Rama              | Producto principal         | Estado corpus | Prioridad |
|-------------------|----------------------------|---------------|-----------|
| FISCAL/TRIBUTARIO | Cerebro fiscal SAT         | PARCIAL       | 1 - CRITICO |
| COMEX/ADUANERO    | Cerebro comex + CartaPorte | COMPLETO      | listo     |
| CORPORATIVO       | Cerebro contratos/notarias | VACIO         | 2 - ALTO  |
| LABORAL           | Cerebro laboral            | PARCIAL       | 3 - ALTO  |
| CONST/AMPARO      | Cerebro amparo/TFJA        | PARCIAL       | 4 - MEDIO |
| CIVIL/MERCANTIL   | Cerebro civil              | PARCIAL       | 5 - MEDIO |
| ADMINISTRATIVO    | Monitor DOF regulatorio    | VACIO         | 6 - MEDIO |
| SEG. SOCIAL       | IMSS/INFONAVIT/ISSSTE      | PARCIAL       | 7 - MEDIO |

---

## PARTE 2 — INVENTARIO ACTUAL (auditoría real al 2026-07-28)

### FAISS índices existentes (no-tránsito)

```
FISCAL-SAT     13,037 chunks | 5 docs
  - Codigo_Fiscal_Federacion   (CFF)
  - Ley_Federal_de_Derechos    (LFD)
  - Ley_IEPS                   (LIEPS)
  - Ley_IVA                    (LIVA)
  - RMF_2026-DOF-28122025      (RMF 2026 base)

LABORAL         4,604 chunks | 3 docs
  - LFT    (Ley Federal del Trabajo)
  - LIFNVT (Ley de Instituciones de Fianzas/Nav. - ALERTA: revisar, podria ser error)
  - LSS    (Ley del Seguro Social)

CONSTITUCION    1,160 chunks | 1 doc
  - Constitucion_Politica

CONSUMIDOR      4,510 chunks | 2 docs
  - CCF    (Codigo Civil Federal)
  - LFPC   (Ley Federal de Proteccion al Consumidor)
```

### PDFs en _parqueo (procesados pero no en indices juridicos)
```
CCF.pdf, LFPC.pdf, LFT.pdf, LSS.pdf, LIFNVT.pdf
NOM-012/014/015/068/087-SCT (reglamentos transito/carreteras)
Reglamentos de transito: CDMX, Cuernavaca, Monterrey, GDL, Federal
```

### COMEX (corpus completo, indice propio via comex pipeline)
- Ley Aduanera + Reglamento, RGCE 2026 + todas las modificaciones
- LIGIE/TIGIE, T-MEC, IMMEX, LCE, RMF 2026 + 1a RM
- LIVA, LIEPS, CFF, LFD (copias tambien en FISCAL-SAT)
- NOMs SCFI (004, 015, 024, 050, 051, 141), Carta Porte 3.1

---

## PARTE 3 — GAPS POR RAMA (lo que FALTA)

### FISCAL/TRIBUTARIO — GAPS CRITICOS
Estos 4 son BLOQUEANTES para el caso de uso del oficio de IVA:

| Ley/Reglamento | Clave | URL diputados.gob.mx | Prioridad |
|----------------|-------|----------------------|-----------|
| Ley del ISR | LISR | https://www.diputados.gob.mx/LeyesBiblio/pdf/LISR.pdf | CRITICO |
| Reglamento de la LISR | RLISR | https://www.diputados.gob.mx/LeyesBiblio/pdf/RLISR.pdf | CRITICO |
| Reglamento del IVA | RLIVA | https://www.diputados.gob.mx/LeyesBiblio/pdf/RLIVA.pdf | CRITICO |
| Reglamento del CFF | RCFF | https://www.diputados.gob.mx/LeyesBiblio/pdf/RCFF.pdf | CRITICO |

Faltantes adicionales FISCAL (segunda ronda):
| Ley/Reglamento | Clave | URL |
|----------------|-------|-----|
| Ley Antilavado (LFPIORPI) | LFPIORPI | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPIORPI.pdf |
| Reglamento LIEPS | RLIEPS | https://www.diputados.gob.mx/LeyesBiblio/pdf/RLIEPS.pdf |
| Ley del SAT (LSAT) | LSAT | https://www.diputados.gob.mx/LeyesBiblio/pdf/LSAT.pdf |
| 1a RM RMF 2026 (version final DOF) | 1aRM_RMF2026 | DOF - ya tenemos versiones anticipadas, confirmar DOF |

### CORPORATIVO — VACIO TOTAL (arranque nuevo cerebro)
| Ley/Reglamento | Clave | URL diputados |
|----------------|-------|---------------|
| Ley General de Sociedades Mercantiles | LGSM | https://www.diputados.gob.mx/LeyesBiblio/pdf/LGSM.pdf |
| Codigo de Comercio | CCom | https://www.diputados.gob.mx/LeyesBiblio/pdf/CCom.pdf |
| Ley del Mercado de Valores | LMV | https://www.diputados.gob.mx/LeyesBiblio/pdf/LMV.pdf |
| Ley de Inversión Extranjera | LIE | https://www.diputados.gob.mx/LeyesBiblio/pdf/LIE.pdf |
| Ley Federal de Protección a la Propiedad Industrial | LFPPI | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPPI.pdf |
| Ley Federal de Competencia Economica | LFCE | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFCE.pdf |
| Ley de Concursos Mercantiles | LCM | https://www.diputados.gob.mx/LeyesBiblio/pdf/LCM.pdf |
| Ley Gral de Soc. Cooperativas | LGSC | https://www.diputados.gob.mx/LeyesBiblio/pdf/LGSC.pdf |
| Ley General de Titulos y Op. de Credito | LGTOC | https://www.diputados.gob.mx/LeyesBiblio/pdf/LGTOC.pdf |
| Ley de Instituciones de Credito | LIC | https://www.diputados.gob.mx/LeyesBiblio/pdf/LIC.pdf |
| Codigo Federal de Procedimientos Civiles | CFPC | https://www.diputados.gob.mx/LeyesBiblio/pdf/CFPC.pdf |

### LABORAL — GAPS
| Ley/Reglamento | Clave | URL |
|----------------|-------|-----|
| Ley del ISSSTE | LISSSTE | https://www.diputados.gob.mx/LeyesBiblio/pdf/LISSSTE.pdf |
| Reglamento IMSS Afiliacion-Clasificacion-Prima | RACERF | DOF (buscar en dof.gob.mx) |
| NOM-035-STPS-2018 (riesgo psicosocial) | NOM035 | DOF 23-10-2018 |
| Ley Federal Trabajadores al Servicio del Estado | LFTSE | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFTSE.pdf |

CONFIRMADO: LIFNVT en el indice LABORAL = Ley del INFONAVIT (Ley del Instituto del
Fondo Nacional de la Vivienda para los Trabajadores). Correctamente clasificado.
421 chunks indexados. NO es error de clasificacion.

### CONSTITUCIONAL/AMPARO — GAPS CRITICOS
| Ley/Reglamento | Clave | URL |
|----------------|-------|-----|
| Ley de Amparo | LA | https://www.diputados.gob.mx/LeyesBiblio/pdf/LA.pdf |
| Ley Federal de Procedimiento Contencioso Administrativo | LFPCA | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPCA.pdf |
| Ley Organica del Poder Judicial de la Federacion | LOPJF | https://www.diputados.gob.mx/LeyesBiblio/pdf/LOPJF.pdf |
| Ley Federal de Procedimiento Administrativo | LFPA | https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPA.pdf |

### ADMINISTRATIVO — VACIO
| Ley/Reglamento | Clave | URL |
|----------------|-------|-----|
| Ley Federal Procedimiento Administrativo | LFPA | ver arriba |
| Ley General de Responsabilidades Administrativas | LGRA | https://www.diputados.gob.mx/LeyesBiblio/pdf/LGRA.pdf |
| Ley Organica Admin. Publica Federal | LOAPF | https://www.diputados.gob.mx/LeyesBiblio/pdf/LOAPF.pdf |
| Ley Federal Anti-corrupcion | (ver LGRA + Ley SNA) | -- |

### CIVIL/MERCANTIL — GAPS
El CCF ya esta en CONSUMIDOR. Falta:
| Ley/Reglamento | Clave | URL |
|----------------|-------|-----|
| Codigo Civil CDMX (distinto al CCF federal) | CCDF | https://data.consejeria.cdmx.gob.mx/portal_old/uploads/leyes/CODIGO_CIVIL_PARA_EL_DF.pdf |
| Codigo de Comercio | CCom | (ver CORPORATIVO) |
| LGTOC | -- | (ver CORPORATIVO) |

### SEGURIDAD SOCIAL — GAPS
| Ley/Reglamento | Clave | URL |
|----------------|-------|-----|
| Ley INFONAVIT | (ver LABORAL) | -- |
| Ley ISSSTE | (ver LABORAL) | -- |
| Regl. IMSS Prestaciones en Especie | -- | DOF |

---

## PARTE 4 — ESTRUCTURA DE CARPETAS PROPUESTA

```
/home/leoncio13_/code/paso-cero/
  corpus/                          <-- NUEVA carpeta maestra
    FISCAL/
      raw_pdfs/
        CFF.pdf (symlink o copia de 01-ocr/input/Codigo_Fiscal_Federacion.pdf)
        LIVA.pdf
        LIEPS.pdf
        LFD.pdf
        RMF_2026.pdf
        LISR.pdf                   <-- DESCARGAR
        RLISR.pdf                  <-- DESCARGAR
        RLIVA.pdf                  <-- DESCARGAR
        RCFF.pdf                   <-- DESCARGAR
        RLIEPS.pdf                 <-- DESCARGAR
        LSAT.pdf                   <-- DESCARGAR
        LFPIORPI.pdf               <-- DESCARGAR
      README.md                    <-- descripcion rama + lista leyes
    COMEX/
      raw_pdfs/                    <-- ya existe en 01-ocr/input/comex/
      README.md
    CORPORATIVO/
      raw_pdfs/
        LGSM.pdf                   <-- DESCARGAR
        CCom.pdf                   <-- DESCARGAR
        LMV.pdf                    <-- DESCARGAR
        LIE.pdf                    <-- DESCARGAR
        LFPPI.pdf                  <-- DESCARGAR
        LFCE.pdf                   <-- DESCARGAR
        LCM.pdf                    <-- DESCARGAR
        LGSC.pdf                   <-- DESCARGAR
        LGTOC.pdf                  <-- DESCARGAR
        LIC.pdf                    <-- DESCARGAR
        CFPC.pdf                   <-- DESCARGAR
      README.md
    LABORAL/
      raw_pdfs/
        LFT.pdf
        LSS.pdf
        LINFONAVIT.pdf             <-- DESCARGAR
        LISSSTE.pdf                <-- DESCARGAR
        LFTSE.pdf                  <-- DESCARGAR
        NOM-035-STPS.pdf           <-- DESCARGAR de DOF
      README.md
    CONSTITUCION_AMPARO/
      raw_pdfs/
        CPEUM.pdf
        LA.pdf                     <-- DESCARGAR (Ley de Amparo)
        LFPCA.pdf                  <-- DESCARGAR
        LOPJF.pdf                  <-- DESCARGAR
        LFPA.pdf                   <-- DESCARGAR
      README.md
    CIVIL_MERCANTIL/
      raw_pdfs/
        CCF.pdf                    <-- ya en _parqueo
        CFPC.pdf                   <-- (compartido con CORPORATIVO, ok duplicar)
        CCom.pdf                   <-- (compartido con CORPORATIVO, ok duplicar)
        LGTOC.pdf                  <-- (compartido con CORPORATIVO, ok duplicar)
      README.md
    ADMINISTRATIVO/
      raw_pdfs/
        LFPA.pdf                   <-- (compartido con CONST_AMPARO, ok)
        LGRA.pdf                   <-- DESCARGAR
        LOAPF.pdf                  <-- DESCARGAR
      README.md
    SEGURIDAD_SOCIAL/
      raw_pdfs/
        LSS.pdf                    <-- copia de LABORAL
        LINFONAVIT.pdf             <-- copia de LABORAL
        LISSSTE.pdf                <-- copia de LABORAL
      README.md

  07-index/
    FISCAL/                        <-- RENOMBRAR FISCAL-SAT -> FISCAL, rebuild
    COMEX/                         <-- ya existe (pipeline comex separado)
    CORPORATIVO/                   <-- NUEVO, construir
    LABORAL/                       <-- REBUILD con docs faltantes
    CONSTITUCION_AMPARO/           <-- REBUILD (= CONSTITUCION + Ley Amparo + LFPCA)
    CIVIL_MERCANTIL/               <-- NUEVO
    ADMINISTRATIVO/                <-- NUEVO
    SEGURIDAD_SOCIAL/              <-- NUEVO (o fold en LABORAL)
    [mantener separados tránsito]:
    CARRETERAS-FEDERAL/
    CARRETERAS-FEDERAL-AEROPUERTO/
    CARRETERAS-FEDERAL-B2B/
    CDMX/ (si existe)
    CUERNAVACA/
    GUADALAJARA/
    GUADALAJARA-MUNICIPAL/
    MONTERREY/
    ZAPOPAN/
    ZAPOPAN-MUNICIPAL/
    DERECHOS-CIUDADANOS/
```

**Regla de duplicacion:** Un PDF puede estar en varias carpetas de rama si esa ley aplica
a esa materia. Por ejemplo LIVA + CFF existen en FISCAL y en COMEX. Esto es CORRECTO
porque cada cerebro/indice debe ser autosuficiente para responder sin cruzar indices.

---

## PARTE 5 — LISTA DE DESCARGA INMEDIATA (en orden de prioridad)

### RONDA 1 — Criticos para el caso de uso fiscal del despacho
Todos de https://www.diputados.gob.mx/LeyesBiblio/pdf/XXXX.pdf

```bash
# Crear carpeta destino
mkdir -p /home/leoncio13_/code/paso-cero/corpus/FISCAL/raw_pdfs

cd /home/leoncio13_/code/paso-cero/corpus/FISCAL/raw_pdfs

# Los 4 criticos
wget -O LISR.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/LISR.pdf"
wget -O RLISR.pdf   "https://www.diputados.gob.mx/LeyesBiblio/pdf/RLISR.pdf"
wget -O RLIVA.pdf   "https://www.diputados.gob.mx/LeyesBiblio/pdf/RLIVA.pdf"
wget -O RCFF.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/RCFF.pdf"

# Verificar que no sean paginas de error (check size > 50KB)
ls -lh *.pdf
```

### RONDA 2 — Completar FISCAL + arrancar CORPORATIVO

```bash
# Fiscales adicionales
wget -O RLIEPS.pdf  "https://www.diputados.gob.mx/LeyesBiblio/pdf/RLIEPS.pdf"
wget -O LSAT.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/LSAT.pdf"
wget -O LFPIORPI.pdf "https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPIORPI.pdf"

# Corporativo/Mercantil
mkdir -p /home/leoncio13_/code/paso-cero/corpus/CORPORATIVO/raw_pdfs
cd /home/leoncio13_/code/paso-cero/corpus/CORPORATIVO/raw_pdfs

wget -O LGSM.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/LGSM.pdf"
wget -O CCom.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/CCom.pdf"
wget -O LGTOC.pdf   "https://www.diputados.gob.mx/LeyesBiblio/pdf/LGTOC.pdf"
wget -O LIE.pdf     "https://www.diputados.gob.mx/LeyesBiblio/pdf/LIE.pdf"
wget -O LFPPI.pdf   "https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPPI.pdf"
wget -O LFCE.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/LFCE.pdf"
wget -O LCM.pdf     "https://www.diputados.gob.mx/LeyesBiblio/pdf/LCM.pdf"
wget -O LMV.pdf     "https://www.diputados.gob.mx/LeyesBiblio/pdf/LMV.pdf"
wget -O LIC.pdf     "https://www.diputados.gob.mx/LeyesBiblio/pdf/LIC.pdf"
wget -O LGSC.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/LGSC.pdf"
wget -O CFPC.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/CFPC.pdf"
```

### RONDA 3 — Laboral completo + Amparo

```bash
# Laboral
mkdir -p /home/leoncio13_/code/paso-cero/corpus/LABORAL/raw_pdfs
cd /home/leoncio13_/code/paso-cero/corpus/LABORAL/raw_pdfs

wget -O LINFONAVIT.pdf "https://www.diputados.gob.mx/LeyesBiblio/pdf/LINFONAVIT.pdf"
wget -O LISSSTE.pdf    "https://www.diputados.gob.mx/LeyesBiblio/pdf/LISSSTE.pdf"
wget -O LFTSE.pdf      "https://www.diputados.gob.mx/LeyesBiblio/pdf/LFTSE.pdf"
# NOM-035 buscar en: https://www.dof.gob.mx/nota_detalle.php?codigo=5560399&fecha=23/10/2018

# Constitucional/Amparo
mkdir -p /home/leoncio13_/code/paso-cero/corpus/CONSTITUCION_AMPARO/raw_pdfs
cd /home/leoncio13_/code/paso-cero/corpus/CONSTITUCION_AMPARO/raw_pdfs

wget -O LA.pdf     "https://www.diputados.gob.mx/LeyesBiblio/pdf/LA.pdf"
wget -O LFPCA.pdf  "https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPCA.pdf"
wget -O LOPJF.pdf  "https://www.diputados.gob.mx/LeyesBiblio/pdf/LOPJF.pdf"
wget -O LFPA.pdf   "https://www.diputados.gob.mx/LeyesBiblio/pdf/LFPA.pdf"
```

---

## PARTE 6 — AUDITORIA DE FAISS EXISTENTES (no-tránsito)

### Qué revisar en cada indice

Para cada indice juridico (no de tránsito), ejecutar este checklist:

**1. Integridad del índice**
```bash
python3 - << 'EOF'
import json, faiss, numpy as np

indices = ['FISCAL-SAT', 'LABORAL', 'CONSTITUCION', 'CONSUMIDOR']
base = '/home/leoncio13_/code/paso-cero/07-index'

for idx in indices:
    info = json.load(open(f'{base}/{idx}/index_info.json'))
    meta = json.load(open(f'{base}/{idx}/metadata.json'))
    index = faiss.read_index(f'{base}/{idx}/faiss_index.bin')
    
    n_faiss = index.ntotal
    n_meta = len(meta)
    match = "OK" if n_faiss == n_meta else f"MISMATCH faiss={n_faiss} meta={n_meta}"
    
    docs = sorted(set(c.get('documento','') for c in meta))
    arts = [c for c in meta if c.get('articulo')]
    pct_arts = len(arts)/n_meta*100 if n_meta else 0
    
    print(f"\n{'='*50}")
    print(f"INDICE: {idx}")
    print(f"  Vectores FAISS / Metadata: {match}")
    print(f"  Total chunks: {n_meta}")
    print(f"  Documentos: {docs}")
    print(f"  Chunks con articulo: {len(arts)} ({pct_arts:.1f}%)")
    print(f"  Fecha indexacion: {info.get('fecha_indexacion','?')}")
    print(f"  Quality gates: {info.get('quality_gates','?')}")
    
    # Revisar si hay chunks vacios o muy cortos
    short = [c for c in meta if len(c.get('texto','')) < 50]
    print(f"  Chunks muy cortos (<50 chars): {len(short)}")
    
    # Revisar textos None
    nulls = [c for c in meta if not c.get('texto')]
    print(f"  Chunks sin texto: {len(nulls)}")

print("\nAUDITORIA COMPLETA")
EOF
```

**2. Test de recuperacion por articulo (spot check)**
```bash
# Ejemplo: buscar Art. 69-B del CFF en FISCAL-SAT
# y Art. 123 en CONSTITUCION
# y Art. 47 de la LFT en LABORAL
python3 scripts/search.py --coleccion FISCAL-SAT --query "articulo 69-B presuncion operaciones inexistentes" --top-k 5
python3 scripts/search.py --coleccion LABORAL --query "liquidacion despido injustificado calculo" --top-k 5
```

**3. ALERTA — LIFNVT en LABORAL**
Verificar que LIFNVT es realmente util para el cerebro laboral:
```bash
python3 -c "
import json
m = json.load(open('/home/leoncio13_/code/paso-cero/07-index/LABORAL/metadata.json'))
lifnvt = [c for c in m if c.get('documento') == 'LIFNVT']
print('LIFNVT total chunks:', len(lifnvt))
print('Primeros 2 textos:')
for c in lifnvt[:2]:
    print('---')
    print(c.get('texto','')[:300])
"
```
Si LIFNVT no es relevante para laboral, remover del corpus y rebuild.

**4. FISCAL-SAT: verificar que RMF 2026 tiene reglas de buz on tributario**
```bash
python3 -c "
import json
m = json.load(open('/home/leoncio13_/code/paso-cero/07-index/FISCAL-SAT/metadata.json'))
rmf = [c for c in m if 'RMF' in c.get('documento','')]
buzon = [c for c in rmf if 'buzon' in c.get('texto','').lower() or '2.1.' in c.get('texto','')]
print('Chunks RMF:', len(rmf))
print('Chunks con buzon tributario:', len(buzon))
for c in buzon[:2]:
    print('---')
    print(c.get('texto','')[:400])
"
```

**5. CONSTITUCION: verificar articulos 14, 16, 31 fraccion IV**
```bash
python3 -c "
import json
m = json.load(open('/home/leoncio13_/code/paso-cero/07-index/CONSTITUCION/metadata.json'))
art14 = [c for c in m if c.get('articulo') in ['14', '14o', '14°']]
art16 = [c for c in m if c.get('articulo') in ['16', '16o', '16°']]
art31 = [c for c in m if c.get('articulo') in ['31', '31o', '31°']]
print(f'Art 14 chunks: {len(art14)}, Art 16 chunks: {len(art16)}, Art 31 chunks: {len(art31)}')
"
```

---

## PARTE 7 — HOJA DE RUTA DE EJECUCION

### FASE 0 (HOY, ~30 min, $0) — Estructura y descarga FISCAL criticos
1. Crear estructura de carpetas corpus/
2. Descargar LISR, RLISR, RLIVA, RCFF de diputados.gob.mx
3. Verificar tamanos (>100KB = ok, <50KB = error/redireccion)
4. Copiar PDFs existentes a sus carpetas de rama

### FASE 1 (~2h, ~$2) — Rebuild FISCAL con 4 nuevos docs
1. Procesar LISR+RLISR+RLIVA+RCFF con el pipeline 01-ocr -> 07-index
2. Rebuild FISCAL-SAT (ahora llamado FISCAL) con los 9 documentos
3. Ejecutar spot checks del Art. 69-B, Art. 1ro LIVA, reglas RMF buzon
4. Target: indice FISCAL con ~25,000+ chunks

### FASE 2 (~3h, ~$3) — Corporativo (nuevo)
1. Descargar Ronda 2 completa
2. Pipeline completo LGSM + CCom + LGTOC + LIE + LFPPI + LFCE + LCM
3. Construir indice CORPORATIVO
4. Spot check: Art. 87 LGSM (liquidacion SA), titulos de credito pagare

### FASE 3 (~1h, ~$1) — Rebuild LABORAL + Amparo
1. Verificar LIFNVT (remover si no es laboral)
2. Agregar LINFONAVIT, LISSSTE, LFTSE
3. Rebuild LABORAL
4. Construir CONSTITUCION_AMPARO con Ley de Amparo + LFPCA

### FASE 4 — Monitor DOF + clasificador por rama
1. Extender dof-pipeline (~/code/dof-pipeline/) para clasificar por rama
2. Tags: FISCAL | COMEX | CORPORATIVO | LABORAL | CONSTITUCIONAL | ADMIN
3. Newsletter diferenciado por suscripcion del despacho

---

## PARTE 8 — CASO DE USO DE REFERENCIA (test maestro)

El siguiente query debe poder responderse perfectamente con el corpus completo:

QUERY:
"Estoy redactando oficio de solicitud de devolucion de saldo a favor de IVA por
 servicios de transporte de mercancias de importacion. Citame articulos exactos
 de LIVA y su Reglamento para fundamentar la tasa aplicable, los articulos del
 CFF y LISR para deducibilidad y materialidad vs 69-B, la regla RMF 2026 para
 formato de envio por buzon tributario, y si por maniobras fisicas de
 carga/descarga se detona algun impuesto local."

CORPUS NECESARIO: LIVA + RLIVA + CFF + RCFF + LISR + RLISR + RMF 2026
TODOS en el indice FISCAL.

RESPUESTA ESPERADA MINIMA:
- LIVA Art. 15 fraccion XV o Art. 1-A (tasa cero vs exento transporte)
- RLIVA arts. relacionados con transporte
- CFF Art. 69-B (presuncion EFOS/EDOS, materialidad)
- LISR Art. 27 fraccion I (deducciones estrictamente indispensables)
- RMF 2026 Regla 2.3.x o 13.x (devoluciones IVA buzon tributario)
- LISR/LIVA impuestos locales: no aplica ISR federal, pero ISIM/IE locales
  no estan en corpus federal (esto es un gap documentado, no un error)

---

## PARTE 9 — NOTAS DE IMPLEMENTACION RAG

### Leyes que se comparten entre ramas (duplicacion intencional)
```
CFF  -> FISCAL, COMEX (ya existe en ambos)
LIVA -> FISCAL, COMEX (ya existe en ambos)
LIEPS -> FISCAL, COMEX (ya existe en ambos)
CCF  -> CONSUMIDOR, CIVIL_MERCANTIL
CFPC -> CORPORATIVO, CIVIL_MERCANTIL
CCom -> CORPORATIVO, CIVIL_MERCANTIL
CPEUM -> CONSTITUCION_AMPARO, DERECHOS_CIUDADANOS
LSS  -> LABORAL, SEG_SOCIAL
```
Esto es CORRECTO e INTENCIONAL. Cada cerebro debe ser autosuficiente.

### Parametros de chunking recomendados para leyes (probado en FISCAL-SAT)
- chunk_size: 1400 chars
- overlap: 160 chars
- strategy: structure_aware (detecta Art., Frac., parrafo)
- metadata obligatorio: documento, articulo, fraccion, tipo_documento, rama

### Sobre versiones vigentes
- diputados.gob.mx actualiza los PDFs cuando hay reforma publicada en DOF
- La pagina muestra "ultima reforma publicada DOF DD-MM-AAAA"
- SIEMPRE verificar esa fecha antes de usar el PDF
- Para RMF y RGCE usar directamente el DOF (son resoluciones anuales con
  modificaciones, no leyes; diputados no las tiene actualizadas)

---

Generado: 2026-07-28
Estado: PLAN — esperando OK para ejecutar por fases
