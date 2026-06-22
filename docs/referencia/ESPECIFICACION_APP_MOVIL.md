# ESPECIFICACIÓN TÉCNICA - APP MÓVIL
## Sistema de Consultas Jurídicas

**Fecha:** Junio 2026  
**Objetivo:** Desarrollar aplicación móvil nativa para iOS y Android que consuma backend existente

---

## ESTADO ACTUAL

### Backend Implementado ✅
- **API REST funcional** con endpoints para consultas
- **Sistema de autenticación** Supabase configurado  
- **Base de datos** para usuarios y conteo de consultas
- **Procesamiento de audio** (speech-to-text y text-to-speech)
- **Sistema de planes** (gratuito, básico, premium)
- **Deployed en Railway** y operativo

### Frontend Web Implementado ✅  
- **Interfaz Streamlit** para pruebas y desarrollo
- **Integración completa** con todos los endpoints del backend
- **Funcionalidad de audio** probada y operativa

---

## REQUERIMIENTOS DE LA APP MÓVIL

### Funcionalidades Core
1. **Autenticación de usuarios**
   - Registro y login via Supabase Auth
   - Manejo de sesiones

2. **Consultas de texto**
   - Input de texto libre
   - Envío al backend y display de respuesta

3. **Consultas de voz**  
   - Grabación de audio desde micrófono
   - Envío al backend para procesamiento
   - Reproducción de respuesta en audio

4. **Sistema de pagos**
   - Integración con In-App Purchases (iOS/Android)
   - Manejo de planes de suscripción
   - Validación de receipts

5. **Gestión de cuenta**
   - Visualización de plan actual
   - Contador de consultas disponibles
   - Historial básico (opcional)

### Especificaciones Técnicas

**Backend API:**
- Base URL: proporcionada al inicio del proyecto
- Autenticación: Bearer JWT tokens
- Endpoints documentados disponibles

**Audio:**
- Formatos soportados: WAV, MP3, M4A
- Límite de archivo: 25MB, 5 minutos máximo
- Respuestas en MP3 para reproducción

**Plataformas objetivo:**
- iOS 14.0+
- Android API 24+ (Android 7.0+)

---

## DELIVERABLES ESPERADOS

### Aplicación móvil completa con:
- [x] UI/UX nativa para ambas plataformas
- [x] Integración con backend existente
- [x] Manejo completo de audio (grabación y reproducción)
- [x] Sistema de pagos IAP funcional
- [x] Manejo de errores y estados de carga
- [x] Build preparado para App Store submission

### Documentación:
- [x] README con instrucciones de build
- [x] Guía de deployment a App Stores
- [x] Documentación de integración con backend

---

## INFORMACIÓN QUE SE PROPORCIONARÁ

Al desarrollador seleccionado se le dará acceso a:
- URLs y credenciales de desarrollo del backend
- Documentación completa de endpoints API
- Assets gráficos (logos, iconos, colores)
- Credenciales de desarrollo para Supabase
- Cuentas de desarrollador Apple/Google (si es necesario)

---

## CRITERIOS DE EVALUACIÓN

### Propuesta debe incluir:
- **Tecnología propuesta** (React Native, Flutter, nativo, etc.)
- **Cronograma detallado** con hitos
- **Experiencia previa** con proyectos similares (audio + IAP)
- **Presupuesto desglosado** por fase
- **Proceso de testing** y QA
- **Estrategia de App Store submission**

### Experiencia requerida:
- Desarrollo móvil con publicación exitosa en App Stores
- Integración con APIs REST y autenticación JWT
- Implementación de In-App Purchases
- Manejo de audio en aplicaciones móviles
- Experiencia con Supabase (preferible)

---

## ENTREGABLES POR FASE

**Fase 1 - Setup (20%)**
- Proyecto configurado y conectado al backend
- Pantalla de login funcional

**Fase 2 - Core Features (40%)**  
- Consultas de texto operativas
- Audio grabación y reproducción

**Fase 3 - Monetización (25%)**
- IAP integrado y funcional
- Manejo de planes de usuario

**Fase 4 - Finalización (15%)**
- Testing completo
- Preparación para App Store
- Documentación de entrega

---

## PRÓXIMOS PASOS

1. **Evaluación de propuestas** técnicas y comerciales
2. **Selección de desarrollador** y firma de acuerdos
3. **Kick-off meeting** con acceso a sistemas de desarrollo
4. **Desarrollo iterativo** con revisiones semanales
5. **Testing y deployment** en ambas tiendas

---

*Este documento contiene únicamente especificaciones técnicas públicas. Los detalles de implementación interna y configuraciones se proporcionarán al desarrollador seleccionado bajo acuerdo de confidencialidad.*