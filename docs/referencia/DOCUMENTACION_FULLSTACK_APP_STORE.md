# DOCUMENTACIÓN TÉCNICA PARA EMPAQUETADO DE APP STORE
## Sistema "Paso Cero" - Abogado Vial RAG Agéntico

**Fecha de corte:** 12 de Junio, 2026  
**Target de deployment:** App Store iOS + Google Play Store  
**Stack objetivo:** Aplicación móvil nativa con backend en Railway

---

## RESUMEN EJECUTIVO

**Paso Cero** es un sistema RAG (Retrieval-Augmented Generation) agéntico especializado en reglamentos de tránsito de México. El sistema combina búsqueda híbrida (vectorial + BM25), transformación de consultas, reranking con IA, evaluación de suficiencia y generación con Claude Sonnet.

**Estado actual:** Backend funcional completo con API REST, interfaz web Streamlit operativa, sistema de autenticación y caché implementados. **Lo que falta:** aplicación móvil nativa para iOS/Android.

---

## ARQUITECTURA DEL SISTEMA ACTUAL

### Backend Completo (✅ IMPLEMENTADO)

**Stack de producción:**
- **API REST:** FastAPI en `api.py` (puerto 8000)
- **Base de datos:** SQLite para caché semántico (`data/cache.db`)
- **Autenticación:** Supabase con bypass en desarrollo
- **TTS:** OpenAI TTS-1 modelo "onyx" para audio
- **Embeddings:** paraphrase-multilingual-MiniLM-L12-v2 (local, $0)
- **LLM:** Claude Sonnet-4 (Anthropic) para generación final
- **Búsqueda:** FAISS + BM25 con fusión RRF ponderada

**Endpoints principales:**
```
GET  /salud              # healthcheck
POST /consulta           # query texto -> respuesta + audio_url opcional  
POST /consulta/voz       # audio (multipart) -> STT -> query -> respuesta + audio_url
GET  /usage              # estadísticas de uso del usuario
```

### Flujo de Una Consulta

```
1. Caché semántico 
2. Miss → Transformación de consulta 
3. Recuperación híbrida: 
4. Reranker (Claude Haiku)
5. Evaluador de suficiencia (Haiku)
6. Generación final (Claude Sonnet-4) 
7. Verificación determinista post-generación
8. Guardrails de groundedness
9. TTS opcional (OpenAI tts-1 onyx) → MP3 cacheado
```

### Modelo de Negocio Implementado

**Planes tarifarios:**
- **Gratis:** 5 consultas
- **Básico:** $50 MXN/mes → 20 consultas
- **Pro:** $175 MXN/mes → 80 consultas



**Sistema de pagos objetivo:** IAP (In-App Purchases) Apple/Google - NO Stripe dentro de la app

---

## ESTRUCTURA DEL PROYECTO

### Archivos principales del backend

```
paso-cero/
├── api.py                    # FastAPI server principal
├── app.py                    # Interfaz Streamlit (desarrollo)
├── search.py                 # Motor RAG agéntico (núcleo del sistema)
├── cache_db.py               # Persistencia SQLite del caché semántico
├── auth.py                   # Autenticación Supabase + conteo queries
├── tts_client.py             # Cliente OpenAI TTS-1
├── telemetria_cobertura.py   # Métricas de cobertura ($0, aditiva)
├── requirements.txt          # Dependencias Python (generado)
├── supabase_schema.sql       # Schema completo Supabase listo para pegar
├── .env                      # Variables de entorno (template abajo)
├── router/
│   ├── verificador_caso.py   # Lógica legal determinista
│   ├── reglas_caso.json      # Reglas de casos viales
│   ├── catalogo_articulos.json
│   ├── lexico_coloquial.json
│   └── mapa_reglamento.json
├── data/
│   ├── cache.db              # SQLite caché semántico (persiste reinicios)
│   └── cache_audio/          # MP3s TTS cacheados
├── 07-index/embeddings/      # Índice FAISS + metadatos (876 chunks)
└── venv/                     # Virtual environment Python 3.12
```

### Variables de entorno requeridas (.env)

```bash
# APIs externas (OBLIGATORIAS para producción)
ANTHROPIC_API_KEY=sk-ant-api03-xxx    # Claude (núcleo del sistema)
OPENAI_API_KEY=sk-xxx                 # TTS + Whisper (audio)

# Supabase (auth + usuarios)
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=eyJxxx           # service_role key

# Config sistema
REG_VERSION=v2.1                      # versión índice (invalidación caché)
MODO_BYPASS=true                      # dev mode (salta auth Supabase)
```

---

## ENDPOINTS API DETALLADOS

### POST /consulta
**Request:**
```json
{
    "query": "¿Qué pasa si un menor de edad conduce sin licencia?",
    "ciudad": "cdmx",
    "generar_audio": true,
    "temperature": 0.0
}
```

**Response:**
```json
{
    "respuesta": "Según el Art. 44 del Reglamento...",
    "audio_url": "/static/audio/abc123.mp3",
    "meta": {
        "chunks_usados": 6,
        "fue_cache": false,
        "tiempo_busqueda": 2.1,
        "costo_estimado": 0.023,
        "modelo_generativo": "claude-sonnet-4-6"
    },
    "queries_restantes": 19
}
```

### POST /consulta/voz
**Request:** `multipart/form-data`
- `audio`: archivo WAV/MP3/M4A
- `ciudad`: "cdmx" | "gdl" (default: "cdmx")
- `generar_audio`: boolean (default: true)

**Response:** mismo formato que /consulta

### Manejo de errores
- `401`: Token JWT inválido o expirado
- `429`: Queries agotadas para el plan del usuario
- `500`: Error interno (LLM, TTS, etc.)
- `422`: Parámetros inválidos

---

## AUTENTICACIÓN Y USUARIOS

### Sistema Supabase

**Tabla `usuarios`:**
```sql
id              UUID PRIMARY KEY    -- vincula con auth.users
email           TEXT NOT NULL
plan            TEXT DEFAULT 'gratis'    -- 'gratis'|'basico'|'pro'  
queries_usadas  INTEGER DEFAULT 0
queries_limite  INTEGER DEFAULT 5      -- 5|20|80 según plan
created_at      TIMESTAMPTZ
updated_at      TIMESTAMPTZ
```

**Flujo de autenticación:**
1. Usuario se registra/logea con Supabase Auth
2. Trigger automático crea fila en `usuarios` con plan 'gratis'
3. Cada request incluye `Authorization: Bearer <jwt>`
4. Backend valida JWT y consulta/actualiza queries

**Row Level Security:** habilitado, cada usuario ve solo su fila

---

## DEPLOYMENT BACKEND (Railway)

### Setup actual
- **URL objetivo:** `https://paso-cero-production.up.railway.app`
- **Runtime:** Python 3.12
- **Comando inicio:** `uvicorn api:app --host 0.0.0.0 --port $PORT`
- **Variables Railway:** todas las del .env + `PORT` (auto)

### Assets estáticos
El endpoint `/static/audio/{filename}` sirve archivos desde `data/cache_audio/` para URLs de TTS.

---

## STACK MÓVIL REQUERIDO

### Tecnologías recomendadas

**OPCIÓN A: React Native + Expo**
- Desarrollo único para iOS/Android
- Integración nativa con IAP (expo-in-app-purchases)
- Soporte WebRTC para grabación de audio
- Networking con axios/fetch para llamadas API

**OPCIÓN B: Flutter**
- Desarrollo único para iOS/Android  
- Plugin in_app_purchase para IAP
- Plugin flutter_sound para audio
- HTTP client nativo

**OPCIÓN C: Nativo (Swift + Kotlin)**
- Máximo control y performance
- Integración IAP nativa
- Audio APIs nativas (AVFoundation + MediaRecorder)
- Doble esfuerzo desarrollo

### Funcionalidades core móviles

**Pantallas principales:**
1. **Splash/Login:** Supabase Auth
2. **Home/Chat:** Input texto + botón grabación
3. **Resultado:** Respuesta + audio playback
4. **Planes:** Upgrade básico/pro con IAP
5. **Perfil:** Queries restantes, historial

**Integraciones requeridas:**
- **Supabase Auth:** registro/login/logout
- **Audio:** grabación micrófono + playback respuestas
- **HTTP:** llamadas al backend Railway
- **IAP:** compras planes básico/pro
- **Notificaciones push:** opcional (recordatorios, promociones)

---

## TESTING Y CALIDAD

### Test suites existentes
```
tests/
├── _eval_recuperacion_temp0.out     # Evaluación retrieval (121 casos)
├── _eval_generacion_temp0.out       # Evaluación generación (12 casos)
├── banco_verificacion_cero.py       # Tests unitarios verificador
├── banco_format_enforcer_cero.py    # Tests formato respuestas
└── probe_*.py                       # Herramientas debug ($0)
```

**Métricas de calidad actual:**
- **Retrieval:** 8/8 clases A-H resueltas (0 blind spots)
- **Generación:** Temp=0 para determinismo
- **Groundedness:** Verificación post-gen $0 con router/
- **Coverage:** Telemetría aditiva sin tocar el núcleo

---

## CONSIDERACIONES TÉCNICAS MÓVILES

### Audio
- **Grabación:** PCM/WAV preferible, MP3/M4A aceptable
- **Límites:** archivo <25MB, duración <5min
- **Whisper:** transcripción automática en backend
- **Playback:** streaming desde URLs `/static/audio/`

### Performance
- **Latencia típica:** 2-4 segundos por consulta
- **Caché hits:** ~70% respuesta instantánea
- **Offline:** no soportado (requiere LLMs cloud)
- **Retry logic:** implementar para timeouts de red

### Monetización
- **IAP Apple/Google:** único método de pago permitido
- **Receipt validation:** backend debe validar receipts
- **Planes:** cambio inmediato, no prorrateado
- **Restore purchases:** para cambios de dispositivo

---

## DELIVERABLES ESPERADOS

### Fase 1: Setup proyecto (1-2 días)
- [ ] Proyecto móvil configurado (RN/Flutter/Nativo)
- [ ] Conexión exitosa a API Railway
- [ ] Auth Supabase integrado
- [ ] Build iOS/Android base

### Fase 2: UI core (3-5 días)  
- [ ] Pantalla login/registro
- [ ] Chat interface texto
- [ ] Pantalla resultado con audio playback
- [ ] Navegación básica

### Fase 3: Audio (2-3 días)
- [ ] Grabación micrófono
- [ ] Upload a /consulta/voz  
- [ ] Playback respuestas TTS
- [ ] Manejo errores audio

### Fase 4: Monetización (2-4 días)
- [ ] Pantalla planes/pricing
- [ ] IAP integración iOS/Android
- [ ] Receipt validation
- [ ] Restore purchases

### Fase 5: Polish (2-3 días)
- [ ] Loading states
- [ ] Error handling UX
- [ ] Iconografía y splash
- [ ] Optimizaciones performance

### Fase 6: App Store (1-3 días)
- [ ] Metadata y screenshots
- [ ] Compliance review
- [ ] Submission iOS/Android
- [ ] Release management

**Total estimado:** 11-20 días laborables

---

## ARCHIVOS DE CONFIGURACIÓN ADICIONALES

### requirements.txt (generado del venv actual)
Ver archivo `requirements.txt` - incluye todas las dependencias exactas del entorno de producción.

### Supabase Schema
Ver archivo `supabase_schema.sql` - contiene el schema completo de base de datos listo para ejecutar.

---

## CONTACTO Y SOPORTE

Para dudas técnicas durante el desarrollo, el código fuente está completamente documentado en los headers de cada archivo Python. Los archivos `HANDOFF_*.md` contienen contexto específico de debugging y estado del sistema.

**Repositorio de conocimiento:**
- `ARQUITECTURA_BACKEND_para_asesor.md`: arquitectura técnica completa
- `router/`: lógica legal determinista
- `07-index/embeddings/`: índice vectorial y metadatos
- `tests/`: casos de prueba y herramientas de evaluación