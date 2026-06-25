"""
tts_client.py — Wrapper minimo de OpenAI TTS-1 para Paso Cero.

Genera un MP3 a partir de texto en espanol usando openai.audio.speech.
Solo se invoca en el path MISS del cache (nunca en HIT).

Politica de almacenamiento:
  - Archivos en data/cache_audio/<hash16>.mp3
  - Nombre determinista por hash SHA-256 del texto (idempotente: si el
    archivo ya existe se devuelve directo, sin llamar a la API).
  - LRU basado en mtime manejado externamente (FastAPI/mantenimiento).

Dependencias: openai>=2.0 (ya en venv), OPENAI_API_KEY como argumento
(no como variable de entorno global, para que el api_key venga de la
session de Streamlit igual que lo hace Anthropic).
"""

import hashlib
import pathlib
from typing import Optional

# ---------------------------------------------------------------------------
# Configuracion
# ---------------------------------------------------------------------------
_AUDIO_DIR  = pathlib.Path(__file__).parent / "data" / "cache_audio"
TTS_MODEL   = "tts-1"
TTS_VOZ     = "onyx"   # masculino, voz de autoridad, bueno en espanol
TTS_MAX_CHARS = 4096   # limite de OpenAI TTS

# ---------------------------------------------------------------------------
# Helpers privados
# ---------------------------------------------------------------------------

def _preparar_texto_voz(respuesta: str) -> str:
    """
    Limpia la respuesta antes de mandarla a TTS:
    - Elimina la linea FUENTE: (demasiado tecnica para leer en voz alta;
      la pantalla la muestra igual).
    - Elimina notas entre corchetes [Nota: ...].
    - Trunca a TTS_MAX_CHARS.
    El texto en pantalla se muestra SIEMPRE completo e intacto.
    """
    lineas = []
    for linea in respuesta.splitlines():
        l = linea.strip()
        if l.upper().startswith("FUENTE:"):
            continue
        if l.startswith("[Nota:") or l.startswith("[nota:") or l.startswith("[NOTA:"):
            continue
        lineas.append(linea)
    return "\n".join(lineas).strip()[:TTS_MAX_CHARS]


def _ruta_mp3(texto_voz: str) -> pathlib.Path:
    """Ruta determinista: hash SHA-256 del texto voz -> nombre de archivo."""
    _AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(texto_voz.encode("utf-8")).hexdigest()[:20]
    return _AUDIO_DIR / f"{digest}.mp3"


# ---------------------------------------------------------------------------
# API publica
# ---------------------------------------------------------------------------

def ruta_mp3_esperada(respuesta: str) -> Optional[str]:
    """Ruta del mp3 que generaria `respuesta`, SIN generarlo ni llamar a la API.
    Permite devolver audio_url al instante (el archivo puede no existir todavia)."""
    texto_voz = _preparar_texto_voz(respuesta)
    if not texto_voz:
        return None
    return str(_ruta_mp3(texto_voz))


def generar_audio(respuesta: str, api_key: str) -> Optional[str]:
    """
    Genera el MP3 para `respuesta` usando TTS-1 de OpenAI.

    Retorna la ruta absoluta del archivo MP3 (str), o None si falla.

    Comportamiento:
    - Si el archivo ya existe (mismo hash de texto) lo devuelve directo.
      Costo: $0 (idempotente).
    - Si no existe, llama a la API de OpenAI, guarda el binario y retorna
      la ruta. Costo: ~1.05 centavos USD por respuesta tipica (~700 chars).
    - Si la API falla por cualquier razon, retorna None silenciosamente
      para no bloquear el pipeline (la app sigue funcionando en modo texto).
    """
    try:
        import openai
    except ImportError:
        print("[TTS] ERROR: openai no instalado en venv")
        return None

    if not api_key:
        print("[TTS] ERROR: api_key vacio")
        return None

    texto_voz = _preparar_texto_voz(respuesta)
    if not texto_voz:
        return None

    ruta = _ruta_mp3(texto_voz)

    # HIT de disco: archivo ya existe, cero costo
    if ruta.exists():
        print(f"[TTS] HIT disco: {ruta.name}")
        return str(ruta)

    # MISS: llamar a la API
    try:
        client = openai.OpenAI(api_key=api_key)
        response = client.audio.speech.create(
            model=TTS_MODEL,
            voice=TTS_VOZ,
            input=texto_voz,
            response_format="mp3",
        )
        ruta.write_bytes(response.read())
        print(f"[TTS] Generado: {ruta.name} ({ruta.stat().st_size:,} bytes)")
        return str(ruta)
    except Exception as e:
        print(f"[TTS] ERROR generando audio: {e}")
        return None


def ruta_audio_dir() -> pathlib.Path:
    """Expone el directorio de audio para limpieza/estadisticas externas."""
    return _AUDIO_DIR
