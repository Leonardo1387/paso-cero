"""
pipeline.py - Abogado Vial local RAG pipeline
============================================
MVP local de escritorio para reglamentos, multas y documentos viales.

Fases MVP:
  1. Validacion local de carpetas de entrada.
  2. Descubrimiento local de PDFs y validacion basica de formato.
  3. Triage documental + extraccion/parsing + conversion a txt/md/json.
  4. Limpieza, normalizacion y deduplicacion practica.
  5. Chunking legal semantico por articulos/secciones + enriquecimiento.
  6. Quality gates locales de metadata, trazabilidad y texto minimo.
  7. Indice vectorial FAISS listo para busqueda hibrida en search.py.

Uso:
  source venv/bin/activate
  python pipeline.py --ciudad CDMX
  python pipeline.py --fase 3 --ciudad CDMX
  python pipeline.py --fase 7 --ciudad CDMX
  python pipeline.py --inventario
"""

import os
import re
import sys
import json
import uuid
import hashlib
import logging
import argparse
import unicodedata
import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

import numpy as np
import pandas as pd
import PyPDF2
import pdfplumber

# Imports opcionales: solo se usan si tesseract esta instalado en el sistema
try:
    import pytesseract
    from pdf2image import convert_from_path
    TESSERACT_DISPONIBLE = True
except ImportError:
    TESSERACT_DISPONIBLE = False

# Imports opcionales para Fase 7: sentence-transformers + faiss
try:
    from sentence_transformers import SentenceTransformer
    import faiss
    FASE7_DISPONIBLE = True
except ImportError:
    FASE7_DISPONIBLE = False

# ============================================================
# CONFIGURACION GLOBAL
# ============================================================

BASE_DIR = Path(__file__).parent

# Parametros de chunking legal. El limite es tecnico, pero el corte intenta
# preservar articulos, fracciones y paginas antes de caer a corte por longitud.
CHUNK_SIZE    = 1400
CHUNK_OVERLAP = 160
MIN_CHUNK_CHARS = 80

# Fase 7 - Modelo multilingue (reemplaza all-MiniLM-L6-v2)
# paraphrase-multilingual-MiniLM-L12-v2: mismo API, mismas 384 dims,
# entrenado en 50+ idiomas -> scores 0.50-0.70 en corpus espanol
EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIM   = 384   # dimension fija del modelo elegido
INDEX_BATCH     = 32    # chunks por batch al encodear (balance RAM/velocidad)

# ============================================================
# CONFIGURACION LLM LOCAL - Etiquetado semantico (Fase 4)
# ============================================================
# Por defecto el MVP usa diccionario estatico para no bloquearse si Ollama/LM Studio
# no esta levantado. Activalo con: export LLM_TAGS_HABILITADO=1
LLM_TAGS_HABILITADO = os.environ.get("LLM_TAGS_HABILITADO", "").strip().lower() in {"1", "true", "yes"}

# Modelo activo en Ollama. LM Studio ignora este campo.
# Cambia segun el modelo que tengas cargado: "llama3", "mistral", "phi3", etc.
# Tambien puedes exportar la variable de entorno: export LLM_LOCAL_MODEL=mistral
LLM_LOCAL_MODEL = os.environ.get("LLM_LOCAL_MODEL", "llama3.2:latest")

# Servidores compatibles con OpenAI API. Se prueban en orden hasta que uno responda.
LLM_LOCAL_URLS = [
    "http://localhost:11434/v1/chat/completions",  # Ollama
    "http://localhost:1234/v1/chat/completions",   # LM Studio
]

LLM_LOCAL_TIMEOUT = int(os.environ.get("LLM_LOCAL_TIMEOUT", "3"))

DIRS = {
    "ocr_input":        BASE_DIR / "01-ocr/input",
    "ocr_output":       BASE_DIR / "01-ocr/output/extracted",
    "consolidate_in":   BASE_DIR / "02-consolidate/input/extracted",
    "consolidate_txt":  BASE_DIR / "02-consolidate/output/clean/txt",
    "consolidate_md":   BASE_DIR / "02-consolidate/output/clean/md",
    "consolidate_json": BASE_DIR / "02-consolidate/output/clean/json",
    "normalize_in":     BASE_DIR / "03-clean-normalize/input/clean",
    "normalize_txt":    BASE_DIR / "03-clean-normalize/output/normalized/txt",
    "normalize_md":     BASE_DIR / "03-clean-normalize/output/normalized/md",
    "normalize_json":   BASE_DIR / "03-clean-normalize/output/normalized/json",
    "chunks_out":       BASE_DIR / "04-chunk-enrich/output/chunks",
    "metadata":         BASE_DIR / "04-chunk-enrich/metadata",
    "quality_out":      BASE_DIR / "05-quality-gates/output/validated",
    "central_repo":     BASE_DIR / "06-centralize/repo",
    "index_out":        BASE_DIR / "07-index/embeddings",
}

PDF_MAGIC = b"%PDF"
TIPOS_DOCUMENTO = ("reglamento", "multa", "formato", "anexo", "desconocido")
REQUIRED_CHUNK_FIELDS = (
    "id", "documento", "tipo_documento", "ciudad", "num_chunk",
    "total_chunks", "source_path", "hash_contenido", "texto",
)

# ============================================================
# RAG CONTEXTUAL: Mapeo de vocabulario juridico -> tags ciudadanos
# ============================================================
# Arquitectura: el texto original del reglamento nunca se toca.
# Los tags se inyectan SOLO en el texto que FAISS vectoriza,
# resolviendo el "vocabulary mismatch" entre lenguaje ciudadano
# y lenguaje juridico del PDF.
# Clave: texto_embedding = texto_original + " " + tags
#        texto_citacion  = texto_original  (intacto para citas legales)
# ============================================================

TAGS_CONTEXTUALES = {
    # Bienes publicos e infraestructura
    "bienes publicos":              ["arbol", "poste", "banqueta", "semaforo", "guarnicion", "camellon", "infraestructura", "bardas", "glorieta"],
    "dominio publico":              ["arbol", "poste", "banqueta", "semaforo", "guarnicion", "infraestructura"],
    "danos materiales":             ["choque", "colision", "accidente", "golpe", "raspada"],
    "infraestructura vial":         ["arbol", "poste", "semaforo", "banqueta", "guarnicion", "camellon", "glorieta"],
    # Animales
    "animales":                     ["perro", "gato", "mascota", "animal", "fauna", "mascota en auto"],
    "transporte de animales":       ["perro", "gato", "mascota", "jaula", "transportin"],
    # Telefonia y distractores
    "telefono celular":             ["celular", "whatsapp", "redes sociales", "distractor", "audifonos", "mensaje", "instagram"],
    "dispositivo de comunicacion":  ["celular", "telefono", "whatsapp", "redes sociales", "audifonos"],
    "dispositivos electronicos":    ["celular", "telefono", "tablet", "audifonos", "distractor"],
    # Menores y seguridad infantil
    "menores de doce":              ["bebe", "silla infantil", "copiloto", "nino", "infante", "asiento trasero"],
    "sistema de retencion infantil":["bebe", "silla infantil", "copiloto", "sillita", "portabebe"],
    "asiento delantero":            ["copiloto", "bebe", "menor", "nino", "pasajero delantero"],
    # Condiciones medicas
    "razones medicas":              ["enfermedad", "lupus", "receta medica", "doctor", "incapacidad", "discapacidad"],
    "discapacidad":                 ["silla de ruedas", "muletas", "discapacitado", "incapacitado", "enfermedad"],
    "medico":                       ["receta", "doctor", "enfermedad", "lupus", "clinica", "hospital"],
    # Alcohol y conduccion
    "alcoholimetro":                ["borracho", "alcohol", "aliento", "ebrio", "drink", "bebida"],
    "estado de ebriedad":           ["borracho", "ebrio", "alcohol", "aliento", "intoxicado"],
    # Velocidad
    "limite de velocidad":          ["rapido", "exceso", "velocidad maxima", "km/h", "kilometros por hora"],
    "zona escolar":                 ["escuela", "colegio", "ninos", "infantes", "salida escolar"],
    # Estacionamiento
    "estacionamiento prohibido":    ["doble fila", "parada prohibida", "zona restringida", "no estacionarse"],
    "zona de carga y descarga":     ["estacionarse momento", "parar un momento", "descarga rapida"],
    # Documentos
    "licencia de conducir":         ["licencia", "permiso manejar", "carnet", "brevete"],
    "tarjeta de circulacion":       ["tarjeta", "papeles del carro", "documentos vehiculo"],
    "verificacion vehicular":       ["verificacion", "holograma", "engomado", "revision"],
    # Motocicletas
    "motocicleta":                  ["moto", "motociclista", "casco", "motociclismo"],
    "casco":                        ["moto", "motocicleta", "proteccion", "accidente moto"],
    # Semaforos y senales
    "senales de transito":          ["alto", "semaforo", "luz roja", "pare", "ceda el paso"],
    "luz roja":                     ["semaforo rojo", "alto", "infraccion semaforo", "pasarse el rojo"],
    # Peatones y ciclistas
    "peaton":                       ["peatonal", "paso de cebra", "cruce peatonal", "acera"],
    "ciclista":                     ["bicicleta", "ciclovial", "carril bici", "ciclovia"],
    # Seguros y responsabilidad
    "seguro obligatorio":           ["seguro del carro", "poliza", "accidente sin seguro"],
    "responsabilidad civil":        ["pagar danos", "accidente terceros", "responsable choque"],
    # Remolques y carga
    "remolque":                     ["trailer", "carga pesada", "camion", "dimension vehiculo"],
    "carga":                        ["mercancia", "flete", "transporte carga", "camion carga"],
}


def _llamar_llm_local(texto: str) -> list:
    """
    Envia el fragmento al servidor LLM local (Ollama o LM Studio) y
    devuelve una lista de tags ciudadanos generados por el modelo.

    Protocolo: OpenAI-compatible /v1/chat/completions (POST JSON).
    Retorna [] si ningun servidor responde o si la respuesta no contiene JSON valido.
    """
    import urllib.request
    import urllib.error

    SYSTEM_PROMPT = (
        "Eres un asistente que ayuda a conectar el lenguaje juridico con el lenguaje ciudadano. "
        "Lee el fragmento de reglamento de transito y devuelve UNICAMENTE un array JSON "
        "con 5 a 10 palabras o frases CORTAS (maximo 4 palabras cada una) que un ciudadano "
        "comun usaria al buscar informacion sobre ese tema: palabras coloquiales, sinonimos "
        "cotidianos, ejemplos medicos o del dia a dia. "
        "SOLO el array JSON, sin explicaciones ni texto adicional. "
        "Ejemplo de formato: [\"celular al manejar\", \"multa semaforo\", \"silla bebe auto\"]"
    )

    # Truncar a 800 chars para no saturar el contexto de modelos pequenos
    texto_truncado = texto[:800] if len(texto) > 800 else texto

    payload = json.dumps({
        "model": LLM_LOCAL_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": texto_truncado},
        ],
        "temperature": 0.3,
        "max_tokens":  200,
        "stream":      False,
    }).encode("utf-8")

    for url in LLM_LOCAL_URLS:
        try:
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=LLM_LOCAL_TIMEOUT) as resp:
                body = json.loads(resp.read().decode("utf-8"))

            content = body["choices"][0]["message"]["content"].strip()

            # Extraer el array JSON aunque venga rodeado de texto o markdown
            match = re.search(r"\[.*?\]", content, re.DOTALL)
            if not match:
                log.debug("LLM local: respuesta sin array JSON detectable: %s", content[:120])
                return []

            tags_raw = json.loads(match.group(0))
            if not isinstance(tags_raw, list):
                return []

            # Normalizar: solo strings no vacios, sin duplicados, max 10
            tags_limpios = list(dict.fromkeys(
                str(t).strip().lower() for t in tags_raw if str(t).strip()
            ))
            return tags_limpios[:10]

        except urllib.error.URLError:
            # Servidor no disponible -> probar siguiente URL
            continue
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            log.debug("LLM local (%s): error parseando respuesta: %s", url, e)
            return []
        except Exception as e:
            log.debug("LLM local (%s): error inesperado: %s", url, e)
            continue

    return []   # Ningun servidor respondio


def inferir_tags_contextuales(texto: str) -> list:
    """
    Genera tags ciudadanos para un chunk de ley.

    Estrategia en dos niveles:
      1. LLM local (Ollama / LM Studio): etiquetado contextual dinamico,
         costo cero, generado especificamente para el fragmento.
      2. Diccionario estatico (fallback): rapido, offline, sin servidor.

    El texto original del reglamento nunca se modifica.
    Los tags se inyectan solo en el texto que FAISS vectoriza.
    """
    if LLM_TAGS_HABILITADO:
        tags_llm = _llamar_llm_local(texto)
        if tags_llm:
            return tags_llm
        # LLM no disponible: aviso una sola vez (nivel DEBUG para no saturar el log)
        log.debug("LLM local no disponible o sin respuesta valida -> usando diccionario estatico")

    # --- Fallback: diccionario estatico ---
    texto_lower = texto.lower()
    tags_encontrados = set()
    for concepto_juridico, tags_ciudadanos in TAGS_CONTEXTUALES.items():
        if concepto_juridico in texto_lower:
            tags_encontrados.update(tags_ciudadanos)
    return sorted(tags_encontrados)


# Terminologia unificada: izquierda = variante, derecha = termino oficial
TERMINOLOGIA_UNIFICADA = {
    "Quality":          "Calidad",
    "quality":          "calidad",
    "infractions":      "infracciones",
    "infraction":       "infraccion",
    "speed":            "velocidad",
    "driver":           "conductor",
    "drivers":          "conductores",
    "vehicle":          "vehiculo",
    "vehicles":         "vehiculos",
    "highway":          "autopista",
    "traffic":          "transito",
    "pedestrian":       "peaton",
    "pedestrians":      "peatones",
    # NO mapear "fine"/"fines": la palabra ESPAÑOLA "fines" (propositos/objetivos)
    # es comunisima en corpus legal ("fines no lucrativos", "para los fines de esta Ley")
    # y quedaba corrompida a "multas" (213+ casos en FISCAL). El ingles "fine/fines"
    # no aparece en reglamentos mexicanos. Ver HANDOFF #75 §1 (2b).
    "license":          "licencia",
    "penalty":          "sancion",
    "penalties":        "sanciones",
}

LOG_FILE = BASE_DIR / "pipeline.log"

# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ]
)
log = logging.getLogger("paso-cero")


# ============================================================
# UTILIDADES
# ============================================================

def md5_hash(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()

def ts() -> str:
    return datetime.datetime.now().isoformat()

def ensure_dirs():
    for d in DIRS.values():
        d.mkdir(parents=True, exist_ok=True)

def separador(titulo: str):
    linea = "=" * 60
    log.info(linea)
    log.info("  %s", titulo)
    log.info(linea)


def validar_pdf_basico(pdf_path: Path) -> Tuple[bool, str]:
    """Valida lo minimo para un MVP local: extension, existencia y firma PDF."""
    if not pdf_path.exists() or not pdf_path.is_file():
        return False, "archivo no existe"
    if pdf_path.suffix.lower() != ".pdf":
        return False, "extension no es .pdf"
    if pdf_path.stat().st_size < 32:
        return False, "archivo demasiado pequeno"
    try:
        with open(pdf_path, "rb") as f:
            header = f.read(4)
        if header != PDF_MAGIC:
            return False, "firma PDF invalida"
    except OSError as exc:
        return False, f"no se pudo leer: {exc}"
    return True, "ok"


def clasificar_documento(nombre: str, texto_muestra: str = "") -> str:
    """
    Triage ligero para enrutar documentos sin gastar LLM.
    El objetivo del MVP es distinguir reglamentos de multas/formatos.
    """
    haystack = f"{nombre} {texto_muestra[:2500]}".lower()
    reglas = [
        ("multa", ("boleta", "infraccion", "folio", "placa", "agente", "sancion")),
        ("formato", ("formato", "solicitud", "recurso", "escrito", "plantilla")),
        ("reglamento", ("reglamento", "articulo", "fraccion", "capitulo", "transito")),
        ("anexo", ("anexo", "tabla", "catalogo", "tarifa")),
    ]
    puntajes = {
        tipo: sum(1 for token in tokens if token in haystack)
        for tipo, tokens in reglas
    }
    tipo, score = max(puntajes.items(), key=lambda item: item[1])
    return tipo if score > 0 else "desconocido"


def _metadata_base_pdf(pdf_path: Path, tipo_documento: str, ciudad: str) -> Dict[str, Any]:
    return {
        "archivo_origen": pdf_path.name,
        "source_path": str(pdf_path.resolve()),
        "tipo_documento": tipo_documento,
        "ciudad": ciudad.strip().upper() if ciudad else "",
        "fecha_ingesta": ts(),
    }


def extraer_jerarquia_legal(texto: str) -> Dict[str, str]:
    """
    Extrae senales legales del INICIO del chunk para trazabilidad y contexto.

    CAMBIO CRITICO (Fase 5.1 - Fix corrupcion por referencia cruzada):
    El patron de articulo ahora usa regex ESTRICTO que SOLO detecta headers
    de articulo ("Articulo 67.-") revisando las primeras 5 lineas del chunk.

    El patron anterior `r"\\bart(?:i|i)culo\\s+(\\d+)"` coincidia con
    referencias cruzadas del cuerpo del texto (ej. "conforme al articulo 67")
    y contaminaba el campo 'articulo' con el numero del articulo mencionado,
    no del articulo que CONTIENE el chunk.

    El nuevo patron requiere ".-" como terminador (Articulo 67.-) para
    distinguir headers reales de menciones en cuerpo de texto.
    """
    articulo = ""
    fraccion = ""
    capitulo = ""

    # Capitulo: buscar en todo el texto (aparece generalmente al inicio de seccion)
    m_cap = re.search(r"\bcapitulo\s+([^\n]{1,80})", texto, re.IGNORECASE)
    if m_cap:
        capitulo = re.sub(r"\s+", " ", m_cap.group(0)).strip()

    # Articulo: SOLO detectar headers en las primeras 5 lineas del chunk.
    # Requiere ".-" al final para distinguir header real de referencia cruzada.
    # Formatos aceptados: "Articulo 67.-", "Artículo 67.-", "Art. 67.-"
    lineas_inicio = texto.strip().splitlines()[:5]
    for linea in lineas_inicio:
        m_art = re.match(
            r"^\s*Art(?:i|í)culo\s+(\d+[A-Za-z]?)\s*[\.\-]",
            linea, re.IGNORECASE
        )
        if m_art:
            articulo = m_art.group(1)
            break

    # Fraccion: buscar en todo el texto (puede haber multiples fracciones por chunk)
    # Se toma la primera mencionada para el campo de trazabilidad.
    m_frac = re.search(r"\bfracci(?:o|ó)n\s+([IVXLCDM]+|\d+)", texto, re.IGNORECASE)
    if m_frac:
        fraccion = m_frac.group(1)

    return {"capitulo": capitulo, "articulo": articulo, "fraccion": fraccion}


# ============================================================
# FASE B: LINAJE ESTRUCTURAL JERÁRQUICO (herencia por posición)
# ============================================================
# Fix de CEGUERA DE METADATA: el chunk perdía su identidad cuando el nombre
# del concepto vive en un encabezado de Libro/Título/Capítulo/Sección que NO
# se repite en el párrafo (RESICO, padrón de importadores, etc.).
# Barrido lineal POR DOCUMENTO con PILA DE ENCABEZADOS: cada chunk hereda su
# linaje estructural por POSICIÓN (offset), determinista y $0 (sin LLM).
# El linaje va ANTEPUESTO al texto (lo ve BM25) y al contexto_global (FAISS).
# ============================================================

# Niveles jerárquicos (menor = más alto en la jerarquía)
_NIVEL_ENCABEZADO = {"LIBRO": 0, "TITULO": 1, "CAPITULO": 2, "SECCION": 3}

_NUM_ROMANO_ENC = r"[IVXLCDM]+"
_NUM_PALABRA_ENC = (
    r"(?:PRIMERO|PRIMERA|SEGUNDO|SEGUNDA|TERCERO|TERCERA|CUARTO|CUARTA|"
    r"QUINTO|QUINTA|SEXTO|SEXTA|S[ÉE]PTIMO|S[ÉE]PTIMA|OCTAVO|OCTAVA|"
    r"NOVENO|NOVENA|D[ÉE]CIMO|D[ÉE]CIMA|UND[ÉE]CIMO|DUOD[ÉE]CIMO|"
    r"VIG[ÉE]SIMO|TRIG[ÉE]SIMO|CUADRAG[ÉE]SIMO|QUINCUAG[ÉE]SIMO|"
    r"SEXAG[ÉE]SIMO|SEPTUAG[ÉE]SIMO|OCTOG[ÉE]SIMO|NONAG[ÉE]SIMO|"
    r"CENT[ÉE]SIMO|UNO|DOS|TRES|CUATRO|CINCO|SEIS|SIETE|OCHO|NUEVE|DIEZ|"
    r"[ÚU]NICO|[ÚU]NICA|PRELIMINAR)"
)
_NUM_DECIMAL_ENC = r"\d{1,2}(?:\.\d{1,3})+"

_PAT_ENCABEZADO_STRUCT = re.compile(
    rf"^(LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N)[\s\xa0]+"
    rf"({_NUM_PALABRA_ENC}|{_NUM_ROMANO_ENC}|{_NUM_DECIMAL_ENC})"
    rf"((?:[\s\xa0]+BIS)?)\.?[\s\xa0]*(.*)$",
    re.IGNORECASE,
)

# Líneas-ruido que NUNCA son títulos: SOLO anotaciones DOF/estructurales.
# La prosa de continuación ya se descarta con el check islower() del título
# (los títulos legales canónicos arrancan en mayúscula: "DEL RÉGIMEN...",
# "DE LAS DEDUCCIONES...", "DISPOSICIONES GENERALES").
_TITULO_RECHAZO = re.compile(
    r"^(?:denominaci[oó]n|adicionad|reformad|derogad|fe\s+de\s+erratas|"
    r"art[ií]culo|cap[ií]tulo|secci[oó]n|t[ií]tulo|libro|transitori|"
    r"fracci[oó]n|p[aá]rrafo|DOF\s+\d)",
    re.IGNORECASE,
)

# Corte del título in-line cuando el reflow pegó anotaciones posteriores
_CORTE_TITULO_INLINE = re.compile(
    r"\s+(?=(?:Secci[oó]n\s+(?:adicionada|reformada)|Cap[ií]tulo\s+(?:adicionado|reformado)|"
    r"T[ií]tulo\s+(?:adicionado|reformado)|Denominaci[oó]n|Art[ií]culo\s+\d|"
    r"Adicionad|Reformad|Derogad|DOF\s+\d{2}-\d{2}-\d{4}))",
    re.IGNORECASE,
)


def _normalizar_palabra_clave(palabra: str) -> str:
    p = unicodedata.normalize("NFKD", palabra.upper())
    p = "".join(c for c in p if not unicodedata.combining(c))
    return p


def detectar_encabezados_estructurales(texto: str) -> List[Tuple[int, int, str, str]]:
    """Barrido lineal del documento completo. Retorna eventos ordenados:
    [(offset_linea, nivel, etiqueta, titulo), ...].

    Reglas anti-falsos-positivos (verificadas contra LISR/LIE/RGCE/CdC reales):
    - El encabezado DEBE iniciar la línea (tras strip de espacios/\xa0).
    - Exige numeral (romano, palabra o decimal RGCE) tras la palabra clave.
    - Si hay resto in-line: debe empezar en mayúscula (título) — descarta
      referencias cruzadas ("Sección II de este Capítulo." → resto minúscula).
    - Si el resto está vacío: busca el título en las siguientes ≤3 líneas no
      vacías, rechazando anotaciones DOF ("Sección adicionada DOF ...") y
      prosa que arranca con artículo/preposición.
    - Se corta el título in-line si el reflow pegó anotaciones ("... CONFIANZA
      Sección adicionada DOF 12-11-2021 ...").
    """
    eventos: List[Tuple[int, int, str, str]] = []
    lineas = texto.split("\n")
    pos = 0
    for li, linea_cruda in enumerate(lineas):
        offset_linea = pos
        pos += len(linea_cruda) + 1
        linea_norm = linea_cruda.replace("\xa0", " ").strip()
        if not linea_norm or len(linea_norm) > 250:
            continue
        m = _PAT_ENCABEZADO_STRUCT.match(linea_norm)
        if not m:
            continue
        palabra = _normalizar_palabra_clave(m.group(1))
        nivel = _NIVEL_ENCABEZADO.get(palabra)
        if nivel is None:
            continue
        # Etiqueta canónica: "TÍTULO IV", "CAPÍTULO 1.3", "SECCIÓN I BIS"
        bis = (m.group(3) or "").replace("\xa0", " ").strip()
        etiqueta = f"{palabra[:1].upper() + palabra[1:].lower()} {m.group(2)}"
        if bis:
            etiqueta = f"{etiqueta} {bis.upper()}"

        resto = _CORTE_TITULO_INLINE.split(m.group(4).strip(), 1)[0].strip()
        titulo = ""
        if resto:
            if resto[0].islower() or _TITULO_RECHAZO.match(resto):
                continue  # referencia cruzada, no encabezado
            titulo = resto.rstrip(".").strip()
        else:
            # Título en las líneas siguientes (patrón diputados: "TITULO X\nNOMBRE")
            for j in range(li + 1, min(li + 4, len(lineas))):
                cand = lineas[j].replace("\xa0", " ").strip()
                if not cand:
                    continue
                if (len(cand) > 110 or cand[0].islower()
                        or _TITULO_RECHAZO.match(cand)
                        or _PAT_ENCABEZADO_STRUCT.match(cand)):
                    break
                titulo = cand.rstrip(".").strip()
                break
        if titulo and len(titulo) > 110:
            titulo = titulo[:107].rstrip() + "..."
        eventos.append((offset_linea, nivel, etiqueta, titulo))
    return eventos


def construir_snapshots_linaje(
    eventos: List[Tuple[int, int, str, str]]
) -> Tuple[List[int], List[Tuple[Tuple[int, str, str], ...]]]:
    """Convierte eventos de encabezado en snapshots de la PILA por posición.
    Al aparecer un encabezado de nivel L, se sacan de la pila todos los de
    nivel >= L y se apila el nuevo (semántica de lectura de una ley).
    Retorna (offsets, snapshots) para bisect."""
    offsets: List[int] = []
    snapshots: List[Tuple[Tuple[int, str, str], ...]] = []
    pila: List[Tuple[int, str, str]] = []
    for off, nivel, etiqueta, titulo in sorted(eventos, key=lambda e: e[0]):
        while pila and pila[-1][0] >= nivel:
            pila.pop()
        pila.append((nivel, etiqueta, titulo))
        offsets.append(off)
        snapshots.append(tuple(pila))
    return offsets, snapshots


def linaje_en_offset(
    offsets: List[int],
    snapshots: List[Tuple[Tuple[int, str, str], ...]],
    offset: int,
) -> Tuple[Tuple[int, str, str], ...]:
    """Linaje vigente en `offset` (bisect sobre los snapshots)."""
    if not offsets:
        return ()
    import bisect
    i = bisect.bisect_right(offsets, offset) - 1
    if i < 0:
        return ()
    return snapshots[i]


def formatear_linaje(linaje: Tuple[Tuple[int, str, str], ...], max_niveles: int = 3) -> str:
    """'TÍTULO IV — ... > CAPÍTULO II — ... > SECCIÓN IV — DEL RÉGIMEN ...'"""
    partes = []
    for _nivel, etiqueta, titulo in linaje[-max_niveles:]:
        partes.append(f"{etiqueta} — {titulo}" if titulo else etiqueta)
    return " > ".join(partes)


def jerarquia_desde_linaje(
    linaje: Tuple[Tuple[int, str, str], ...]
) -> Dict[str, str]:
    """Extrae campos titulo/capitulo/seccion del linaje para metadata."""
    out = {"titulo": "", "capitulo": "", "seccion": ""}
    claves = {1: "titulo", 2: "capitulo", 3: "seccion"}
    for nivel, etiqueta, titulo in linaje:
        clave = claves.get(nivel)
        if clave:
            out[clave] = f"{etiqueta} — {titulo}" if titulo else etiqueta
    return out


def _dividir_respetando_fronteras(texto: str, max_chars: int, separadores: List[str]) -> List[str]:
    """
    Division recursiva que respeta fronteras semanticas (Fase 5.1).

    Intenta dividir en el orden de separadores proporcionados.
    Solo cae al siguiente separador si el actual no produce partes
    suficientemente pequenas. NUNCA corta a mitad de palabra.

    Separadores tipicos: ["\n\n", "\n", ". ", "? ", "! ", " "]
    """
    texto = texto.strip()
    if not texto:
        return []
    if len(texto) <= max_chars:
        return [texto]

    if not separadores:
        # Ultimo recurso: cortar en el ultimo espacio antes del limite
        corte = texto.rfind(" ", 0, max_chars)
        if corte == -1:
            corte = max_chars  # raro: palabra unica muy larga
        partes = [texto[:corte].strip()]
        resto = texto[corte:].strip()
        if resto:
            partes.extend(_dividir_respetando_fronteras(resto, max_chars, []))
        return [p for p in partes if p]

    sep = separadores[0]
    separadores_resto = separadores[1:]

    # Dividir por el separador actual
    piezas = texto.split(sep)
    if len(piezas) == 1:
        # El separador no esta presente: bajar al siguiente nivel
        return _dividir_respetando_fronteras(texto, max_chars, separadores_resto)

    fragmentos: List[str] = []
    acumulado = ""

    for pieza in piezas:
        pieza = pieza.strip()
        if not pieza:
            continue

        # Reconstruir la pieza con su separador (para conservar el punto final, etc.)
        pieza_con_sep = pieza + (sep.rstrip() if sep.strip() else "")

        candidato = (acumulado + "\n\n" + pieza_con_sep).strip() if acumulado else pieza_con_sep

        if len(candidato) <= max_chars:
            acumulado = candidato
        else:
            if acumulado:
                fragmentos.append(acumulado)
            # Si la pieza por si sola cabe, la usamos como nuevo acumulado
            if len(pieza_con_sep) <= max_chars:
                acumulado = pieza_con_sep
            else:
                # La pieza sola es demasiado grande: dividir recursivamente
                sub = _dividir_respetando_fronteras(pieza_con_sep, max_chars, separadores_resto)
                if sub:
                    # El primero puede unirse al siguiente si cabe; los demas van directos
                    fragmentos.extend(sub[:-1])
                    acumulado = sub[-1] if sub else ""
                else:
                    acumulado = ""

    if acumulado:
        fragmentos.append(acumulado)

    return [f for f in fragmentos if f.strip()]


def _aplicar_overlap(partes: List[str], overlap: int) -> List[str]:
    """
    Inyecta superposicion (overlap) entre fragmentos consecutivos.

    El final del fragmento N se antepone al inicio del fragmento N+1,
    respetando la frontera de palabra mas cercana al limite de overlap.
    Esto evita perder contexto cuando una regla legal se extiende entre chunks.
    """
    if len(partes) <= 1 or overlap <= 0:
        return partes

    resultado = [partes[0]]
    for i in range(1, len(partes)):
        cola_anterior = partes[i - 1]
        # Tomar los ultimos `overlap` chars desde una frontera de palabra/oracion
        if len(cola_anterior) > overlap:
            # Buscar primer espacio despues del punto de corte para no romper palabras
            inicio_cola = len(cola_anterior) - overlap
            espacio = cola_anterior.find(" ", inicio_cola)
            if espacio != -1 and espacio < len(cola_anterior) - 1:
                inicio_cola = espacio + 1
            cola = cola_anterior[inicio_cola:].strip()
        else:
            cola = cola_anterior.strip()

        fragmento_con_overlap = (cola + "\n\n" + partes[i]).strip() if cola else partes[i]
        resultado.append(fragmento_con_overlap)

    return resultado


# Separadores en orden de prioridad semantica (Fase 5.1 - Division Recursiva)
_SEPARADORES_RECURSIVOS = ["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " "]


def _partir_texto_largo(texto: str, max_chars: int = CHUNK_SIZE) -> List[str]:
    """
    Division recursiva semantica (Fase 5.1 - RecursiveCharacterTextSplitter).
    Usado como fallback en chunking_legal_semantico (articulos sin estructura
    de incisos+sanciones).
    """
    texto = texto.strip()
    if not texto:
        return []
    if len(texto) <= max_chars:
        return [texto]

    partes = _dividir_respetando_fronteras(texto, max_chars, _SEPARADORES_RECURSIVOS)
    partes = _aplicar_overlap(partes, CHUNK_OVERLAP)
    return [p for p in partes if len(p.strip()) >= MIN_CHUNK_CHARS]


# ============================================================
# STRUCTURE-AWARE CHUNKER (Fase 5.1 Bug 11 fix — Mayo 2026)
# ============================================================
# Resuelve el problema de que CHUNK_SIZE=1400 separaba prohibicion
# (inciso e: celular) de su sancion (30-35 UMA) por 900+ chars.
# Genera un chunk por grupo [incisos + su sancion] con CCH al inicio.
# ============================================================

_PAT_FRAC_SA = re.compile(
    r"^((?:XIX Bis|XIV Bis|XI{0,3}V?|X{0,3}(?:IX|IV|V?I{0,3}))\.)\s*(.*)$",
    re.IGNORECASE | re.MULTILINE,
)
_PAT_INCISO_SA = re.compile(r"^([a-z])[\)\.]\s+(.+)$", re.MULTILINE)
_PAT_SANCION_SA = re.compile(
    r"^(?:"
    r"Los conductores[^\n]*(?:infrinjan|cumplan|incumplan|no cumplan|contravengan)"
    r"|Por infringir"
    r"|En caso de infringir"
    r"|El incumplimiento"
    r"|Ser[aá]n sancionados"
    r"|Quienes infrinjan"
    r"|La persona que infrinja"
    r")",
    re.IGNORECASE | re.MULTILINE,
)
_PAT_PAGEBREAK_SA   = re.compile(r"\n? *## Pagina \d+\n?")
_PAT_INCISO_START_SA   = re.compile(r"^[a-z][\)\.]")
_PAT_FRACCION_START_SA = re.compile(
    r"^(?:XIX Bis|XIV Bis|XI{0,3}V?|X{0,3}(?:IX|IV|V?I{0,3}))\.", re.IGNORECASE
)
_PAT_ART_START_SA = re.compile(r"^Art(?:i|í)culo\s+\d+", re.IGNORECASE)
_PAT_SANCION_NUEVA_SA = re.compile(
    r"^(?:Los conductores[^\n]*(?:infrinjan|cumplan|incumplan|no cumplan)"
    r"|Por infringir|En caso de infringir|El incumplimiento"
    r"|Quienes infrinjan|La persona que infrinja)",
    re.IGNORECASE,
)


def _sa_limpiar(texto: str) -> str:
    """Elimina page-break markers y une lineas de continuation del PDF."""
    texto = _PAT_PAGEBREAK_SA.sub("\n", texto)
    lineas = texto.split("\n")
    resultado: List[str] = []
    for linea in lineas:
        if not resultado:
            resultado.append(linea)
            continue
        es_nuevo = (
            _PAT_INCISO_START_SA.match(linea)
            or _PAT_FRACCION_START_SA.match(linea)
            or _PAT_ART_START_SA.match(linea)
            or _PAT_SANCION_NUEVA_SA.match(linea)
            or linea.startswith("---")
            or not linea.strip()
        )
        if es_nuevo:
            resultado.append(linea)
        else:
            prev = resultado[-1]
            resultado[-1] = (prev[:-1] + linea) if prev.endswith("-") else (prev + " " + linea)
    return "\n".join(resultado)


def _sa_extraer_letras(texto_sancion: str) -> List[str]:
    return sorted({m.group(1) for m in re.finditer(r"\b([a-z])\)", texto_sancion)})


def _sa_parsear_bloques(frac_body: str) -> List[Dict[str, Any]]:
    limpio = _sa_limpiar(frac_body)
    lineas = limpio.split("\n")
    bloques: List[Dict[str, Any]] = []
    acum: List[str] = []
    tipo_actual = "texto"
    letra_actual: Optional[str] = None

    def flush():
        nonlocal acum, tipo_actual, letra_actual
        t = " ".join(l.strip() for l in acum if l.strip())
        if t.strip():
            b: Dict[str, Any] = {"type": tipo_actual, "texto": t.strip()}
            if tipo_actual == "inciso" and letra_actual:
                b["letra"] = letra_actual
            if tipo_actual == "sancion":
                b["letras_ref"] = _sa_extraer_letras(t)
            bloques.append(b)
        acum.clear()
        letra_actual = None

    for linea in lineas:
        m_inc = _PAT_INCISO_SA.match(linea)
        m_san = _PAT_SANCION_SA.match(linea)
        if m_inc:
            flush()
            tipo_actual = "inciso"
            letra_actual = m_inc.group(1).lower()
            acum.append(linea)
        elif m_san:
            flush()
            tipo_actual = "sancion"
            acum.append(linea)
        else:
            acum.append(linea)
    flush()
    return bloques


def _sa_cch(art_num: str, frac_label: str, letras: List[str], frac_desc: str) -> str:
    """Genera el Contextual Chunk Header (CCH)."""
    partes = [f"Art. {art_num}"]
    if frac_label:
        partes.append(f"Frac. {frac_label}")
    if letras:
        partes.append(f"Incisos {', '.join(sorted(letras))}")
    header = "[" + " | ".join(partes) + "]"
    desc = frac_desc.strip()[:200]
    if desc:
        header += f" — {desc}"
    return header


def _sa_trocear(texto: str, art_num: str, frac: str) -> List[Dict[str, Any]]:
    """Divide texto en chunks respetando CHUNK_SIZE.
    PASO 2a (#74): usa _dividir_respetando_fronteras — recurre a separadores finos
    (\\n\\n -> \\n -> '. ' -> ... -> palabra) para que un párrafo denso mayor a
    CHUNK_SIZE NO se emita entero (bug que cortaba a media frase en Ley de Derechos)."""
    if len(texto) <= CHUNK_SIZE:
        if len(texto.strip()) >= MIN_CHUNK_CHARS:
            return [{"texto": texto.strip(), "art": art_num, "frac": frac}]
        return []
    partes = _dividir_respetando_fronteras(texto, CHUNK_SIZE, _SEPARADORES_RECURSIVOS)
    return [
        {"texto": p.strip(), "art": art_num, "frac": frac}
        for p in partes
        if len(p.strip()) >= MIN_CHUNK_CHARS
    ]


def _chunk_articulo_structure_aware(art_num: str, art_text: str) -> List[Dict[str, Any]]:
    """
    Chunker consciente de la estructura legal para un articulo.
    Genera chunks {texto, art, frac} para conversion en chunking_legal_semantico_v2.
    """
    art_text_limpio = _sa_limpiar(art_text.strip())
    if not art_text_limpio:
        return []

    frac_matches = list(_PAT_FRAC_SA.finditer(art_text_limpio))

    if not frac_matches:
        cch = _sa_cch(art_num, "", [], "norma")
        texto = f"{cch}\n\n{art_text_limpio}"
        return _sa_trocear(texto, art_num, "")

    preambulo = art_text_limpio[: frac_matches[0].start()].strip()
    chunks_internos: List[Dict[str, Any]] = []

    for fi, frac_match in enumerate(frac_matches):
        frac_label    = frac_match.group(1).rstrip(".")
        frac_desc_lnea = frac_match.group(2).strip()
        frac_inicio   = frac_match.start()
        frac_fin      = (frac_matches[fi + 1].start()
                         if fi + 1 < len(frac_matches) else len(art_text_limpio))
        frac_body     = art_text_limpio[frac_inicio:frac_fin].strip()

        bloques   = _sa_parsear_bloques(frac_body)
        incisos   = [b for b in bloques if b["type"] == "inciso"]
        sanciones = [b for b in bloques if b["type"] == "sancion"]

        frac_desc_cch = frac_desc_lnea or next(
            (b["texto"][:80] for b in bloques if b["type"] == "texto"), ""
        )
        art_header    = f"Artículo {art_num}.-"
        preambulo_ctx = f"{art_header} {preambulo}\n\n" if preambulo else f"{art_header}\n\n"

        if not incisos or not sanciones:
            cch   = _sa_cch(art_num, frac_label, [], frac_desc_cch)
            texto = f"{cch}\n\n{preambulo_ctx}{frac_body}"
            chunks_internos.extend(_sa_trocear(texto, art_num, frac_label))
            continue

        tiene_refs = any(sb.get("letras_ref") for sb in sanciones)
        if not tiene_refs:
            cch   = _sa_cch(art_num, frac_label, [], frac_desc_cch)
            texto = f"{cch}\n\n{preambulo_ctx}{frac_body}"
            chunks_internos.extend(_sa_trocear(texto, art_num, frac_label))
            continue

        mapa_incisos: Dict[str, str] = {b["letra"]: b["texto"] for b in incisos}
        letras_ya: set = set()
        frac_match_line = frac_match.group(0).strip()

        for san_bloque in sanciones:
            letras_ref = san_bloque.get("letras_ref", [])
            if letras_ref:
                grupo_letras = [l for l in letras_ref if l in mapa_incisos]
                letras_ya.update(grupo_letras)
            else:
                grupo_letras = sorted(l for l in mapa_incisos if l not in letras_ya)

            if not grupo_letras:
                if chunks_internos:
                    chunks_internos[-1]["texto"] += f"\n\n{san_bloque['texto']}"
                else:
                    cch   = _sa_cch(art_num, frac_label, [], frac_desc_cch)
                    texto = f"{cch}\n\n{preambulo_ctx}{frac_match_line}\n\n{san_bloque['texto']}"
                    chunks_internos.extend(_sa_trocear(texto, art_num, frac_label))
                continue

            incisos_texto = "\n".join(
                f"{l}) {mapa_incisos[l]}"
                for l in sorted(grupo_letras)
                if l in mapa_incisos
            )
            cch   = _sa_cch(art_num, frac_label, sorted(grupo_letras), frac_desc_cch)
            cuerpo = (
                f"{preambulo_ctx}"
                f"{frac_match_line}\n\n"
                f"{incisos_texto}\n\n"
                f"{san_bloque['texto']}"
            )
            texto = f"{cch}\n\n{cuerpo}"
            chunks_internos.extend(_sa_trocear(texto, art_num, frac_label))

    if not chunks_internos:
        cch = _sa_cch(art_num, "", [], "norma")
        texto = f"{cch}\n\n{art_text_limpio}"
        chunks_internos.extend(_sa_trocear(texto, art_num, ""))

    return chunks_internos


# --- PASO 2a (#74): helpers de calidad de chunk ---
_PAT_TRANSITORIO = re.compile(r"(?im)^\s*(?:art(?:i|í)culo\s+)?transitori", re.MULTILINE)
# Cuerpo que, quitado el CCH/contexto, es sólo "(Se deroga)" / "Derogado" / "Se deroga."
_PAT_BASURA_DEROGA = re.compile(
    r"^[\(\[]?\s*(?:se\s+)?deroga(?:do|da)?\.?\s*[\)\]]?$", re.IGNORECASE
)


def _es_chunk_basura(texto: str) -> bool:
    """True si el chunk, ignorando el CCH ([Art. N | ...]) y el contexto, no tiene
    contenido normativo real (sólo '(Se deroga)'/'Derogado' o < MIN_CHUNK_CHARS útiles)."""
    # Quitar líneas de header contextual: CCH "[...]" y "Artículo N.-" pelón.
    cuerpo_lineas = []
    for ln in texto.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("[") and s.rstrip().endswith("]"):
            continue
        if re.match(r"^Art(?:i|í)culo\s+[\w.\-]+\.?-?$", s, re.IGNORECASE):
            continue
        cuerpo_lineas.append(s)
    cuerpo = " ".join(cuerpo_lineas).strip()
    cuerpo = re.sub(r"^Art(?:i|í)culo\s+[\w.\-]+\s*\.?-?\s*", "", cuerpo, flags=re.IGNORECASE)
    cuerpo = cuerpo.strip()
    if _PAT_BASURA_DEROGA.match(cuerpo):
        return True
    if len(cuerpo) < MIN_CHUNK_CHARS and "deroga" in cuerpo.lower():
        return True
    return False


def chunking_legal_semantico_v2(texto: str) -> List[Dict[str, Any]]:
    """
    Fase 5.1 Bug 11 fix: chunker structure-aware.
    Detecta articulos y genera chunks que mantienen inciso+sancion juntos.
    FASE B: herencia de linaje estructural por posición (pila de encabezados).
    Fallback a chunking_legal_semantico si no hay articulos detectables.
    """
    texto = texto.strip()
    if not texto:
        return []

    # FASE B: linaje estructural del documento completo (una vez, $0)
    _ev = detectar_encabezados_estructurales(texto)
    _off_l, _snap_l = construir_snapshots_linaje(_ev)

    # PASO 2a (#74): captura sufijos completos de artículo: "5o.-E", "4o.-C",
    # "69-B", "27 Bis" — sin tragarse la primera palabra del cuerpo del artículo.
    pat_art = re.compile(
        r"(?im)^Art(?:i|í)culo\s+(\d+[oO°]?\.?(?:-[A-Za-z])?(?:\s+(?:Bis|Ter|Qu[aá]ter))?)[^\n]*",
        re.MULTILINE,
    )
    art_matches = list(pat_art.finditer(texto))

    if not art_matches:
        return chunking_legal_semantico(texto)

    chunks: List[Dict[str, Any]] = []

    for i, m in enumerate(art_matches):
        art_num  = m.group(1)
        inicio   = m.start()
        fin      = art_matches[i + 1].start() if i + 1 < len(art_matches) else len(texto)
        art_text = texto[inicio:fin].strip()

        internos = _chunk_articulo_structure_aware(art_num, art_text)

        cursor = inicio
        for ci in internos:
            t = ci["texto"]
            loc = texto.find(t[:40].strip(), cursor, min(fin, cursor + len(t) + 200))
            if loc == -1:
                loc = cursor
            loc_fin = min(loc + len(t), len(texto))
            cursor  = loc_fin

            jerarquia = {"articulo": art_num, "fraccion": ci.get("frac", ""), "capitulo": ""}

            # FASE B: linaje por posición (Capítulo/Sección heredados del encabezado)
            linaje = linaje_en_offset(_off_l, _snap_l, loc)
            jerq_linaje = jerarquia_desde_linaje(linaje)
            jerarquia.update(jerq_linaje)
            if not jerarquia.get("capitulo"):
                jerq_extraida = extraer_jerarquia_legal(t)
                if jerq_extraida.get("capitulo"):
                    jerarquia["capitulo"] = jerq_extraida["capitulo"]

            # PASO 2a (#74): DROP de chunks basura tipo "(Se deroga)" / "Se deroga"
            # que solo aportan ruido (el diagnóstico halló 392 en FISCAL-SAT).
            if _es_chunk_basura(t):
                continue

            # PASO 2a (#74): etiquetar transitorios para no confundirlos con
            # articulado vigente en el grounding.
            es_transitorio = bool(_PAT_TRANSITORIO.search(t))

            chunks.append({
                "texto":             t,
                "offset_inicio":     loc,
                "offset_fin":        loc_fin,
                "chunking_strategy": "structure_aware",
                "jerarquia":         jerarquia,
                "linaje_str":        formatear_linaje(linaje),
                # nivel más profundo: el que se EMBEBE (ventana 128 tokens)
                "linaje_corto":      formatear_linaje(linaje, max_niveles=1),
                "tipo":              "transitorio" if es_transitorio else "articulo",
            })

    return chunks


def chunking_legal_semantico(texto: str) -> List[Dict[str, Any]]:
    """
    Chunker legacy (Fase 5.1 - RecursiveCharacterTextSplitter).
    Usado como fallback si no se detectan articulos.
    """
    texto = texto.strip()
    if not texto:
        return []

    patrones_articulo = list(re.finditer(
        r"(?im)^\s*(art(?:i|í)culo\s+\d+[A-Za-z]?[^\n]*\.?)",
        texto,
    ))
    segmentos = []

    if patrones_articulo:
        for i, match in enumerate(patrones_articulo):
            inicio = match.start()
            fin = patrones_articulo[i + 1].start() if i + 1 < len(patrones_articulo) else len(texto)
            segmentos.append((inicio, fin, texto[inicio:fin].strip(), "articulo"))
    else:
        pagina_matches = list(re.finditer(r"(?im)^---\s*Pagina\s+\d+\s*---\s*$", texto))
        if pagina_matches:
            for i, match in enumerate(pagina_matches):
                inicio = match.start()
                fin = pagina_matches[i + 1].start() if i + 1 < len(pagina_matches) else len(texto)
                segmentos.append((inicio, fin, texto[inicio:fin].strip(), "pagina"))
        else:
            segmentos.append((0, len(texto), texto, "recursivo"))

    chunks = []
    for inicio, fin, segmento, estrategia in segmentos:
        subpartes = _partir_texto_largo(segmento)
        cursor = inicio
        for sub in subpartes:
            local_inicio = texto.find(sub[:40], cursor, fin)
            if local_inicio == -1:
                local_inicio = cursor
            local_fin = min(local_inicio + len(sub), len(texto))
            cursor = local_fin
            if len(sub.strip()) < MIN_CHUNK_CHARS:
                continue
            jerarquia = extraer_jerarquia_legal(sub)
            chunks.append({
                "texto": sub,
                "offset_inicio": local_inicio,
                "offset_fin": local_fin,
                "chunking_strategy": estrategia,
                "jerarquia": jerarquia,
            })
    return chunks



# ============================================================
# FASES 1-2: VALIDACION LOCAL Y DESCUBRIMIENTO DE FUENTES
# ============================================================

def fase_1_validar_entrada_local() -> Dict[str, Any]:
    """Fase 1 MVP: valida que existan carpetas locales requeridas."""
    separador("FASE 1: VALIDACION LOCAL DE CARPETAS")
    ensure_dirs()
    requeridas = [DIRS["ocr_input"], DIRS["ocr_output"], DIRS["index_out"]]
    faltantes = [str(d) for d in requeridas if not d.exists()]
    if faltantes:
        log.error("Carpetas faltantes: %s", faltantes)
        return {"ok": False, "faltantes": faltantes}
    log.info("Carpetas locales listas.")
    return {"ok": True, "faltantes": []}


def fase_2_descubrir_pdfs_locales() -> List[Dict[str, Any]]:
    """Fase 2 MVP: inventario local de PDFs y validacion basica de formato."""
    separador("FASE 2: DESCUBRIMIENTO LOCAL DE PDFS")

    pdfs = list(DIRS["ocr_input"].glob("*.pdf"))
    if not pdfs:
        log.warning("No se encontraron PDFs en 01-ocr/input/")
        log.warning("Coloca tu PDF del reglamento en: %s", DIRS["ocr_input"])
        return []

    inventario = []
    for pdf_path in pdfs:
        ok, razon = validar_pdf_basico(pdf_path)
        item = {
            "path": str(pdf_path),
            "archivo": pdf_path.name,
            "bytes": pdf_path.stat().st_size if pdf_path.exists() else 0,
            "valido": ok,
            "razon": razon,
        }
        inventario.append(item)
        log.info("  [%s] %s (%s)", "OK" if ok else "ERROR", pdf_path.name, razon)

    return inventario


# ============================================================
# FASE 3: TRIAGE + OCR/PARSING + CONVERSION
# ============================================================

def fase_3_triage_extraer_convertir(ciudad: str = "") -> List[Path]:
    """
    Fase 3 real: clasifica cada PDF, extrae texto y consolida txt/md/json.
    """
    separador("FASE 3: TRIAGE, EXTRACCION Y CONVERSION")

    inventario = fase_2_descubrir_pdfs_locales()
    pdfs_validos = [Path(i["path"]) for i in inventario if i.get("valido")]
    if not pdfs_validos:
        log.warning("No hay PDFs validos para procesar.")
        return []

    archivos_extraidos = []

    for pdf_path in pdfs_validos:
        log.info("Procesando: %s", pdf_path.name)
        resultado = _extraer_pdf(pdf_path)

        if resultado is None:
            log.error("No se pudo extraer texto de: %s", pdf_path.name)
            continue

        texto_muestra = "\n".join(p.get("texto", "") for p in resultado.get("paginas", [])[:3])
        tipo_documento = clasificar_documento(pdf_path.name, texto_muestra)
        resultado.update(_metadata_base_pdf(pdf_path, tipo_documento, ciudad))

        out_name = pdf_path.stem + ".json"
        out_path = DIRS["ocr_output"] / out_name
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(resultado, f, ensure_ascii=False, indent=2)

        total_chars = sum(len(p["texto"]) for p in resultado["paginas"])
        log.info("  Paginas: %d | Caracteres: %d | Guardado: %s",
                 len(resultado["paginas"]), total_chars, out_path)
        log.info("  Triage: %s", tipo_documento)
        archivos_extraidos.append(out_path)

    archivos_convertidos = fase_3_consolidar_convertidos()
    log.info("Fase 3 completada. Extraidos: %d | Convertidos: %d",
             len(archivos_extraidos), len(archivos_convertidos))
    return archivos_convertidos


def fase_1_ocr() -> List[Path]:
    """Compatibilidad: nombre antiguo, ahora ejecuta la Fase 3 real."""
    return fase_3_triage_extraer_convertir()


def _extraer_pdf(pdf_path: Path) -> Optional[Dict]:
    """
    Extrae texto de un PDF usando cadena de 3 estrategias:
      1. pdfplumber  -> PDFs nativos con texto y tablas
      2. pytesseract -> OCR para PDFs escaneados
      3. PyPDF2      -> fallback final
    """
    paginas_resultado = []
    metadatos_pdf = {}

    # Estrategia 1: pdfplumber
    try:
        with pdfplumber.open(str(pdf_path)) as pdf:
            metadatos_pdf = dict(pdf.metadata) if pdf.metadata else {}

            for num_pag, page in enumerate(pdf.pages, start=1):
                texto = page.extract_text() or ""
                tablas = page.extract_tables() or []

                texto_tablas = ""
                for tabla in tablas:
                    for fila in tabla:
                        fila_limpia = [str(c) if c else "" for c in fila]
                        texto_tablas += " | ".join(fila_limpia) + "\n"

                texto_final = texto
                if texto_tablas:
                    texto_final += "\n[TABLAS]\n" + texto_tablas

                paginas_resultado.append({
                    "num_pagina": num_pag,
                    "texto": texto_final.strip(),
                    "tiene_tablas": len(tablas) > 0,
                    "num_tablas": len(tablas),
                    "chars": len(texto_final.strip()),
                    "extractor": "pdfplumber",
                })

    except Exception as e:
        log.warning("pdfplumber fallo (%s), continuando con fallbacks...", e)

    chars_totales = sum(p["chars"] for p in paginas_resultado)
    es_escaneado = (len(paginas_resultado) > 0 and chars_totales < 50)

    # Estrategia 2: pytesseract
    if (len(paginas_resultado) == 0 or es_escaneado):
        if not TESSERACT_DISPONIBLE:
            log.warning("PDF '%s' parece escaneado pero pytesseract no disponible.", pdf_path.name)
            log.warning("sudo apt install tesseract-ocr tesseract-ocr-spa poppler-utils")
        else:
            try:
                pytesseract.get_tesseract_version()
                tesseract_ok = True
            except pytesseract.TesseractNotFoundError:
                tesseract_ok = False
                log.warning("Binario 'tesseract' no encontrado.")

            if tesseract_ok:
                log.info("  PDF escaneado detectado -> usando pytesseract...")
                try:
                    imagenes = convert_from_path(str(pdf_path), dpi=300, fmt="jpeg")
                    paginas_resultado = []

                    for num_pag, imagen in enumerate(imagenes, start=1):
                        texto_ocr = pytesseract.image_to_string(
                            imagen, lang="spa", config="--psm 6 --oem 3",
                        )
                        paginas_resultado.append({
                            "num_pagina": num_pag,
                            "texto": texto_ocr.strip(),
                            "tiene_tablas": False,
                            "num_tablas": 0,
                            "chars": len(texto_ocr.strip()),
                            "extractor": "pytesseract-spa",
                        })

                    es_escaneado = True
                    log.info("  pytesseract: %d paginas", len(paginas_resultado))

                except Exception as e_ocr:
                    log.error("pytesseract fallo: %s", e_ocr)

    # Estrategia 3: PyPDF2
    if len(paginas_resultado) == 0:
        log.warning("Usando PyPDF2 como fallback para: %s", pdf_path.name)
        try:
            with open(pdf_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                if not metadatos_pdf and reader.metadata:
                    metadatos_pdf = dict(reader.metadata)

                for num_pag, page in enumerate(reader.pages, start=1):
                    texto = page.extract_text() or ""
                    paginas_resultado.append({
                        "num_pagina": num_pag,
                        "texto": texto.strip(),
                        "tiene_tablas": False,
                        "num_tablas": 0,
                        "chars": len(texto.strip()),
                        "extractor": "PyPDF2",
                    })

        except Exception as e2:
            log.error("PyPDF2 tambien fallo: %s", e2)
            return None

    if not paginas_resultado:
        return None

    extractor_usado = paginas_resultado[0]["extractor"]
    es_escaneado = extractor_usado == "pytesseract-spa"

    return {
        "archivo_origen": pdf_path.name,
        "ruta_completa": str(pdf_path.resolve()),
        "es_escaneado": es_escaneado,
        "metadatos_pdf": {k: str(v) for k, v in metadatos_pdf.items()},
        "total_paginas": len(paginas_resultado),
        "total_chars": sum(p["chars"] for p in paginas_resultado),
        "extractor_principal": extractor_usado,
        "fecha_extraccion": ts(),
        "paginas": paginas_resultado,
    }


# ============================================================
# FASE 2: CONSOLIDACION Y CONVERSION DE FORMATOS
# ============================================================

def fase_3_consolidar_convertidos() -> List[Path]:
    separador("FASE 3B: CONSOLIDACION Y CONVERSION DE FORMATOS")

    jsons_entrada = list(DIRS["ocr_output"].glob("*.json"))
    if not jsons_entrada:
        log.warning("No hay archivos en 01-ocr/output/extracted/. Ejecuta Fase 1 primero.")
        return []

    archivos_generados = []

    for json_path in jsons_entrada:
        with open(json_path, "r", encoding="utf-8") as f:
            doc = json.load(f)

        nombre_base = json_path.stem
        log.info("Consolidando: %s (%d paginas)", nombre_base, doc["total_paginas"])
        tipo_documento = doc.get("tipo_documento", "desconocido")
        ciudad = doc.get("ciudad", "")
        source_path = doc.get("source_path") or doc.get("ruta_completa", "")

        # TXT
        txt_path = DIRS["consolidate_txt"] / f"{nombre_base}.txt"
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(f"DOCUMENTO: {doc['archivo_origen']}\n")
            f.write(f"TIPO DOCUMENTO: {tipo_documento}\n")
            f.write(f"CIUDAD: {ciudad}\n")
            f.write(f"RUTA ORIGEN: {source_path}\n")
            f.write(f"FECHA EXTRACCION: {doc['fecha_extraccion']}\n")
            f.write(f"TOTAL PAGINAS: {doc['total_paginas']}\n")
            f.write("=" * 60 + "\n\n")
            for pag in doc["paginas"]:
                f.write(f"--- Pagina {pag['num_pagina']} ---\n")
                f.write(pag["texto"] + "\n\n")
        archivos_generados.append(txt_path)
        log.info("  TXT: %s", txt_path)

        # MD
        md_path = DIRS["consolidate_md"] / f"{nombre_base}.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(f"# {doc['archivo_origen']}\n\n")
            f.write(f"> Tipo documento: {tipo_documento}  \n")
            f.write(f"> Ciudad: {ciudad}  \n")
            f.write(f"> Ruta origen: {source_path}  \n")
            f.write(f"> Extraido: {doc['fecha_extraccion']}  \n")
            f.write(f"> Paginas: {doc['total_paginas']}  \n")
            f.write(f"> Escaneado: {'Si' if doc['es_escaneado'] else 'No'}  \n\n")
            f.write("---\n\n")
            for pag in doc["paginas"]:
                f.write(f"## Pagina {pag['num_pagina']}\n\n")
                f.write(pag["texto"] + "\n\n")
        archivos_generados.append(md_path)
        log.info("  MD : %s", md_path)

        # JSON compacto
        json_out_path = DIRS["consolidate_json"] / f"{nombre_base}.json"
        doc_compacto = {
            "archivo_origen": doc["archivo_origen"],
            "source_path": source_path,
            "tipo_documento": tipo_documento,
            "ciudad": ciudad,
            "total_paginas": doc["total_paginas"],
            "total_chars": doc["total_chars"],
            "es_escaneado": doc["es_escaneado"],
            "extractor": doc["extractor_principal"],
            "fecha_extraccion": doc["fecha_extraccion"],
            "metadatos_pdf": doc["metadatos_pdf"],
            "paginas": [
                {"num": p["num_pagina"], "chars": p["chars"],
                 "tiene_tablas": p["tiene_tablas"], "texto": p["texto"]}
                for p in doc["paginas"]
            ],
        }
        with open(json_out_path, "w", encoding="utf-8") as f:
            json.dump(doc_compacto, f, ensure_ascii=False, indent=2)
        archivos_generados.append(json_out_path)
        log.info("  JSON: %s", json_out_path)

    log.info("Fase 3B completada. Archivos generados: %d", len(archivos_generados))
    return archivos_generados


def fase_2_consolidar() -> List[Path]:
    """Compatibilidad: la conversion ahora pertenece a Fase 3."""
    return fase_3_consolidar_convertidos()


# ============================================================
# FASE 4: LIMPIEZA Y NORMALIZACION
# ============================================================

# --- PASO 2a (#74): limpieza estructural de ruido de PDF legal ---
# Headers repetidos por página, pies "N de M", marcadores de página y sellos
# incrustados que el diagnóstico del #74 encontró contaminando 48-63% de los chunks.
_RUIDO_CAMARA_LINEA = re.compile(
    r"(?im)^.*C[ÁA]MARA\s+DE\s+DIPUTADOS\s+DEL\s+H\.?\s+CONGRESO\s+DE\s+LA\s+UNI[ÓO]N.*$"
)
_RUIDO_SECRETARIA = re.compile(
    r"(?im)^\s*Secretar[ií]a\s+(?:General|de\s+Servicios\s+Parlamentarios)\s*$"
)
# Marcadores de página "--- Pagina 12 ---" / "## Pagina 12"
_RUIDO_PAGINA_MARK = re.compile(r"(?im)^\s*(?:-{2,}\s*|#{1,3}\s*)P[áa]gina\s+\d+\s*-*\s*$")
# Pie de página "1 de 128", "12 de 300"
_RUIDO_PIE_PAGINA = re.compile(r"(?im)^\s*\d+\s+de\s+\d+\s*$")
# Pie de página vertical/columnar "Página\n\n76\n\nde\n\n98" (tablas extraídas por
# columnas parten el pie en 1 palabra/linea). "Página N de M" es SIEMPRE pie -> seguro
# borrarlo aunque haya saltos de linea intermedios.
_RUIDO_PIE_VERTICAL = re.compile(r"(?i)\bP[áa]gina\s+\d+\s+de\s+\d+\b")
# Sello de promulgación "Al margen un sello con el Escudo Nacional... República."
_RUIDO_SELLO = re.compile(
    r"Al margen un sello con el Escudo Nacional.*?(?:Presidencia de la Rep[úu]blica|Estados Unidos Mexicanos)\.?",
    re.IGNORECASE | re.DOTALL,
)
# NO borrar: metadata legal útil (reformas/adiciones).
_METADATA_LEGAL = re.compile(
    r"(?i)(reformad|adicionad|derogad|reforma\s+DOF|fe\s+de\s+erratas)"
)
# Contenido normativo que jamás debe tratarse como running-header aunque se repita.
_ES_CONTENIDO = re.compile(
    r"(?i)^\s*(?:art(?:i|í)culo|fracci|transitori|cap[ií]tulo|t[ií]tulo|secci)"
)


def _quitar_running_headers(texto: str) -> str:
    """Elimina encabezados/pies de página que se REPITEN idénticos en muchas
    páginas (título del documento corriendo arriba, etc.). Genérico: cualquier
    línea corta que aparezca >=4 veces y no sea contenido/metadata legal."""
    from collections import Counter
    lineas = texto.splitlines()
    strip = [l.strip() for l in lineas]
    cont = Counter(s for s in strip if s)

    def es_running(s: str) -> bool:
        if not s or len(s) > 90:
            return False
        if cont[s] < 4:
            return False
        if _ES_CONTENIDO.match(s):
            return False
        if _METADATA_LEGAL.search(s):
            return False
        # Debe parecer un encabezado (sin puntuación de oración interna larga)
        return True

    return "\n".join(l for l, s in zip(lineas, strip) if not es_running(s))


def _limpiar_ruido_estructural(texto: str) -> str:
    """Borra ruido estructural del PDF (headers/pies/sellos/marcadores de página)
    preservando metadata legal como 'Artículo reformado DOF...'. Todo $0."""
    texto = _RUIDO_SELLO.sub("", texto)
    texto = _RUIDO_CAMARA_LINEA.sub("", texto)
    texto = _RUIDO_SECRETARIA.sub("", texto)
    texto = _RUIDO_PAGINA_MARK.sub("", texto)
    texto = _RUIDO_PIE_VERTICAL.sub("", texto)
    texto = _RUIDO_PIE_PAGINA.sub("", texto)
    texto = _quitar_running_headers(texto)
    return texto


def fase_4_limpiar_normalizar() -> Dict[str, Any]:
    separador("FASE 4: LIMPIEZA Y NORMALIZACION")

    txts_entrada = list(DIRS["consolidate_txt"].glob("*.txt"))
    if not txts_entrada:
        log.warning("No hay TXTs en 02-consolidate/output/clean/txt/.")
        return {"procesados": 0, "duplicados": 0, "archivos": []}

    registros = []
    for txt_path in txts_entrada:
        with open(txt_path, "r", encoding="utf-8") as f:
            contenido = f.read()
        json_meta_path = DIRS["consolidate_json"] / f"{txt_path.stem}.json"
        meta = {}
        if json_meta_path.exists():
            with open(json_meta_path, "r", encoding="utf-8") as mf:
                meta = json.load(mf)
        registros.append({
            "archivo": txt_path.name,
            "ruta": str(txt_path),
            "contenido_raw": contenido,
            "chars_raw": len(contenido),
            "source_path": meta.get("source_path", ""),
            "tipo_documento": meta.get("tipo_documento", "desconocido"),
            "ciudad": meta.get("ciudad", ""),
        })

    df = pd.DataFrame(registros)
    log.info("Archivos cargados: %d", len(df))

    df["contenido_nfc"] = df["contenido_raw"].apply(
        lambda t: unicodedata.normalize("NFC", t)
    )

    def limpiar_texto(texto: str) -> str:
        texto = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", texto)
        # --- PASO 2a (#74): limpieza ESTRUCTURAL antes de chunkear ---
        # Elimina ruido incrustado por página que contamina los chunks. NO toca
        # metadata legal util ("Articulo reformado DOF...", "Parrafo reformado DOF...").
        texto = _limpiar_ruido_estructural(texto)
        texto = re.sub(r"[ \t]+", " ", texto)
        texto = re.sub(r"\n{3,}", "\n\n", texto)
        lineas = [l.rstrip() for l in texto.splitlines()]
        return "\n".join(lineas).strip()

    df["contenido_limpio"] = df["contenido_nfc"].apply(limpiar_texto)

    def unificar_terminos(texto: str) -> str:
        for variante, oficial in TERMINOLOGIA_UNIFICADA.items():
            texto = re.sub(r"\b" + re.escape(variante) + r"\b", oficial, texto)
        return texto

    df["contenido_normalizado"] = df["contenido_limpio"].apply(unificar_terminos)

    df["hash_md5"] = df["contenido_normalizado"].apply(md5_hash)
    total_antes = len(df)
    df_deduplicado = df.drop_duplicates(subset=["hash_md5"]).copy()
    duplicados = total_antes - len(df_deduplicado)

    log.info("Deduplicacion: %d -> %d (removidos: %d)", total_antes, len(df_deduplicado), duplicados)

    archivos_guardados = []
    for _, fila in df_deduplicado.iterrows():
        nombre_base = Path(fila["archivo"]).stem

        out_txt = DIRS["normalize_txt"] / f"{nombre_base}_norm.txt"
        with open(out_txt, "w", encoding="utf-8") as f:
            f.write(fila["contenido_normalizado"])
        archivos_guardados.append(str(out_txt))

        out_json = DIRS["normalize_json"] / f"{nombre_base}_norm.json"
        auditoria = {
            "archivo_origen": fila["archivo"],
            "source_path": fila.get("source_path", ""),
            "tipo_documento": fila.get("tipo_documento", "desconocido"),
            "ciudad": fila.get("ciudad", ""),
            "hash_md5": fila["hash_md5"],
            "chars_raw": int(fila["chars_raw"]),
            "chars_normalizados": len(fila["contenido_normalizado"]),
            "fecha_normalizacion": ts(),
        }
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(auditoria, f, ensure_ascii=False, indent=2)
        archivos_guardados.append(str(out_json))

    reporte_path = BASE_DIR / "03-clean-normalize" / "reporte_normalizacion.csv"
    df_deduplicado[["archivo", "tipo_documento", "ciudad", "chars_raw", "hash_md5"]].to_csv(
        reporte_path, index=False, encoding="utf-8"
    )
    log.info("Fase 4 completada.")
    return {"procesados": len(df_deduplicado), "duplicados_removidos": duplicados}


def fase_3_limpiar_normalizar() -> Dict[str, Any]:
    """Compatibilidad: la limpieza ahora pertenece a Fase 4."""
    return fase_4_limpiar_normalizar()


# ============================================================
# FASE 5: CHUNKING LEGAL Y ENRIQUECIMIENTO
# ============================================================

def fase_5_chunk_enrich(ciudad: str = "") -> Dict[str, Any]:
    """
    Fase 5 real: chunking semantico legal por articulos/secciones.
    Inyecta contexto global y metadatos necesarios para citas.
    """
    separador("FASE 5: CHUNKING LEGAL Y ENRIQUECIMIENTO")

    ciudad_normalizada = ciudad.strip().upper() if ciudad else ""

    schema_path = DIRS["metadata"] / "schema.json"
    if schema_path.exists():
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)
    else:
        schema = {
            "owner": "Equipo Paso Cero",
            "version": "1.0",
            "sensitivity": "interno",
            "tags": ["reglamento", "transito"],
            "process": "RAG-PasoCero",
            "department": "Legal",
            "language": "es",
        }

    txts_normalizados = list(DIRS["normalize_txt"].glob("*_norm.txt"))
    if not txts_normalizados:
        log.warning("No hay TXTs normalizados. Ejecuta Fases 1-3 primero.")
        return {"total_chunks": 0}

    for old_chunk in DIRS["chunks_out"].glob("*.json"):
        old_chunk.unlink()

    todos_los_chunks = []
    total_chunks_global = 0

    for txt_path in txts_normalizados:
        with open(txt_path, "r", encoding="utf-8") as f:
            texto_completo = f.read()

        nombre_doc = txt_path.stem.replace("_norm", "")
        meta_path = DIRS["normalize_json"] / f"{nombre_doc}_norm.json"
        meta_doc = {}
        if meta_path.exists():
            with open(meta_path, "r", encoding="utf-8") as mf:
                meta_doc = json.load(mf)

        tipo_documento = meta_doc.get("tipo_documento", "desconocido")
        source_path = meta_doc.get("source_path", "")
        ciudad_doc = ciudad_normalizada or str(meta_doc.get("ciudad", "")).strip().upper()
        total_chars = len(texto_completo)

        log.info("Chunking legal: %s | tipo=%s | %d chars | ciudad='%s'",
                 nombre_doc, tipo_documento, total_chars, ciudad_doc)

        chunks_raw = chunking_legal_semantico_v2(texto_completo)  # Bug 11 fix: structure-aware

        total_chunks_doc = len(chunks_raw)
        log.info("  Chunks generados: %d", total_chunks_doc)

        for num_chunk, chunk_raw in enumerate(chunks_raw, start=1):
            chunk_id = str(uuid.uuid4())
            texto_chunk = chunk_raw["texto"]
            jerarquia = chunk_raw.get("jerarquia", {})

            # FASE B: linaje estructural heredado por posición.
            # CRÍTICO: el modelo de embedding ve solo 128 tokens (max_seq_length).
            # Un header largo empuja el cuerpo del artículo fuera de la ventana y
            # HUNDE el recall FAISS (medido: CORPORATIVO 8/11 → 3/11 con header
            # largo). Por eso al texto va SOLO el nivel MÁS PROFUNDO del linaje
            # (el que porta el nombre del concepto: "SECCIÓN IV — DEL RÉGIMEN
            # SIMPLIFICADO DE CONFIANZA"); la cadena completa vive en metadata
            # (titulo/capitulo/seccion, NO embebida) y contexto_global se mantiene
            # compacto como antes. BM25 (que solo indexa r["texto"]) ve el header
            # corto — mismo patrón que el CCH "[Art. N | ...]".
            linaje_corto = chunk_raw.get("linaje_corto", "")
            if linaje_corto:
                header_linaje = f"[{linaje_corto}]"
                if not texto_chunk.lstrip().startswith(header_linaje):
                    texto_chunk = f"{header_linaje}\n\n{texto_chunk}"

            contexto_global = (
                f"Documento: {nombre_doc}\n"
                f"Tipo: {tipo_documento}\n"
                f"Ciudad: {ciudad_doc}\n"
                f"Capitulo: {jerarquia.get('capitulo', '')}\n"
                f"Articulo: {jerarquia.get('articulo', '')}\n"
                f"Fraccion: {jerarquia.get('fraccion', '')}"
            ).strip()
            texto_para_embedding = f"{contexto_global}\n\n{texto_chunk}"

            chunk_enriquecido = {
                # Identificacion
                "id":               chunk_id,
                "hash_contenido":   md5_hash(texto_chunk),
                "source_path":       source_path,
                # Posicion
                "documento":        nombre_doc,
                "tipo_documento":   tipo_documento,
                "num_chunk":        num_chunk,
                "total_chunks":     total_chunks_doc,
                "offset_inicio":    chunk_raw["offset_inicio"],
                "offset_fin":       chunk_raw["offset_fin"],
                "chars":            len(texto_chunk),
                "chunking_strategy": chunk_raw.get("chunking_strategy", "recursivo"),
                # Parametros
                "chunk_size_config":    CHUNK_SIZE,
                "chunk_overlap_config": CHUNK_OVERLAP,
                # Jerarquia legal (FASE B: con herencia de linaje estructural)
                "titulo":        jerarquia.get("titulo", ""),
                "capitulo":        jerarquia.get("capitulo", ""),
                "seccion":       jerarquia.get("seccion", ""),
                "articulo":        jerarquia.get("articulo", ""),
                "fraccion":        jerarquia.get("fraccion", ""),
                "tipo":            chunk_raw.get("tipo", "articulo"),
                "contexto_global": contexto_global,
                # Metadatos del proyecto
                "owner":        schema.get("owner", ""),
                "version":      schema.get("version", "1.0"),
                "sensitivity":  schema.get("sensitivity", "interno"),
                "tags":         schema.get("tags", []),
                "process":      schema.get("process", ""),
                "department":   schema.get("department", ""),
                "language":     schema.get("language", "es"),
                # Metadato de ciudad (Fase 5 multi-coleccion)
                "ciudad":       ciudad_doc,
                # RAG Contextual: tags semanticos ciudadanos (Fase 4 enriquecida)
                # Texto original intacto para citas legales.
                # Los tags resuelven vocabulary mismatch en FAISS.
                "tags_contextuales": inferir_tags_contextuales(texto_para_embedding),
                # Auditoria
                "fecha_creacion": ts(),
                # Contenido (texto original del reglamento, nunca modificado)
                "texto": texto_chunk,
                "texto_embedding": texto_para_embedding,
            }

            out_path = DIRS["chunks_out"] / f"{chunk_id}.json"
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(chunk_enriquecido, f, ensure_ascii=False, indent=2)

            entrada_indice = {k: v for k, v in chunk_enriquecido.items() if k != "texto"}
            entrada_indice["archivo_chunk"] = out_path.name
            todos_los_chunks.append(entrada_indice)

        total_chunks_global += total_chunks_doc

    indice_path = DIRS["chunks_out"] / "chunks_index.json"
    with open(indice_path, "w", encoding="utf-8") as f:
        json.dump({
            "total_chunks":     total_chunks_global,
            "chunk_size":       CHUNK_SIZE,
            "chunk_overlap":    CHUNK_OVERLAP,
            "ciudad":           ciudad_normalizada,
            "fecha_generacion": ts(),
            "chunks":           todos_los_chunks,
        }, f, ensure_ascii=False, indent=2)

    log.info("Fase 5 completada. Total chunks: %d | ciudad: '%s'",
             total_chunks_global, ciudad_normalizada)
    return {"total_chunks": total_chunks_global, "ciudad": ciudad_normalizada}


def fase_4_chunk_enrich(ciudad: str = "") -> Dict[str, Any]:
    """Compatibilidad: el chunking ahora pertenece a Fase 5."""
    return fase_5_chunk_enrich(ciudad=ciudad)


# ============================================================
# FASE 6: QUALITY GATES LOCALES
# ============================================================

def fase_6_quality_gates() -> Dict[str, Any]:
    """
    Fase 6 MVP: valida chunks antes de indexar.
    No implementa RBAC/ABAC corporativo; verifica trazabilidad local,
    campos minimos y texto util para evitar indexar basura.
    """
    separador("FASE 6: QUALITY GATES LOCALES")

    chunks = sorted(DIRS["chunks_out"].glob("*.json"))
    chunks = [p for p in chunks if p.name != "chunks_index.json"]
    if not chunks:
        log.error("No hay chunks para validar.")
        return {"ok": False, "validados": 0, "rechazados": 0, "errores": ["sin chunks"]}

    validados = []
    errores = []

    for chunk_path in chunks:
        try:
            with open(chunk_path, "r", encoding="utf-8") as f:
                chunk = json.load(f)
        except Exception as exc:
            errores.append({"archivo": chunk_path.name, "error": f"json invalido: {exc}"})
            continue

        faltantes = [
            campo for campo in REQUIRED_CHUNK_FIELDS
            if campo not in chunk or chunk.get(campo) in ("", None, [])
        ]
        texto = str(chunk.get("texto", "")).strip()
        if len(texto) < MIN_CHUNK_CHARS:
            faltantes.append("texto_minimo")

        if faltantes:
            errores.append({"archivo": chunk_path.name, "error": "faltantes", "campos": faltantes})
            continue

        validados.append({
            "id": chunk["id"],
            "archivo_chunk": chunk_path.name,
            "documento": chunk["documento"],
            "tipo_documento": chunk["tipo_documento"],
            "ciudad": chunk["ciudad"],
            "source_path": chunk["source_path"],
            "hash_contenido": chunk["hash_contenido"],
        })

    DIRS["quality_out"].mkdir(parents=True, exist_ok=True)
    reporte_path = DIRS["quality_out"] / "quality_report.json"
    reporte = {
        "ok": len(errores) == 0,
        "validados": len(validados),
        "rechazados": len(errores),
        "fecha_validacion": ts(),
        "errores": errores,
        "chunks": validados,
    }
    with open(reporte_path, "w", encoding="utf-8") as f:
        json.dump(reporte, f, ensure_ascii=False, indent=2)

    if errores:
        log.error("Quality gates fallaron: %d chunk(s) rechazados. Ver %s",
                  len(errores), reporte_path)
    else:
        log.info("Quality gates OK: %d chunk(s) validados.", len(validados))
    return reporte


# ============================================================
# FASE 7: CONSTRUCCION DEL INDICE RAG (EMBEDDINGS + FAISS)
# ============================================================

# ---------------------------------------------------------------------------
# Cambio 6 (Fase 4.3): Glosario de normalizacion aplicado al corpus.
# Mapea vocabulario juridico del reglamento a sus equivalentes coloquiales
# para que el texto de embedding incluya AMBAS terminologias.
# El texto ORIGINAL del reglamento nunca se modifica — la normalizacion
# solo afecta al texto_embedding que ve FAISS y BM25.
# ---------------------------------------------------------------------------
_GLOSARIO_NORMALIZACION: Dict[str, List[str]] = {
    # Remision/deposito
    "remision al deposito":     ["corralon", "grua", "arrastre"],
    "deposito vehicular":       ["corralon", "deposito", "grua"],
    "inmovilizacion":           ["araña", "cepo", "inmovilizador"],
    "arrastre":                 ["grua", "corralon", "remision"],
    # Documentos
    "licencia de conducir":     ["licencia", "permiso manejar", "carnet"],
    "tarjeta de circulacion":   ["papeles del carro", "documentos vehiculo"],
    "verificacion vehicular":   ["verificacion", "holograma", "engomado"],
    # Matriculas y placas
    "matricula":                ["placa", "placas"],
    "entidad federativa":       ["foraneas", "fuera", "otro estado", "otra entidad"],
    # Sanciones
    "multa":                    ["infraccion", "sancion monetaria"],
    "sancion":                  ["multa", "infraccion", "penalizacion"],
    "puntos de penalizacion":   ["puntos licencia", "suspension licencia"],
    # Alcohol
    "alcoholimetro":            ["borracho", "ebrio", "alcohol", "bebido"],
    "estado de ebriedad":       ["borracho", "ebrio", "intoxicado"],
    # Velocidad
    "limite de velocidad":      ["exceso velocidad", "ir rapido", "velocidad maxima"],
    # Estacionamiento
    "estacionamiento prohibido": ["doble fila", "parada prohibida", "no estacionarse"],
    "zona de parquimetro":      ["parquimetro", "zona estacionamiento controlado"],
    # Seguridad
    "cinturon de seguridad":    ["cinturon", "belt", "seguridad pasajero"],
    "sistema de retencion infantil": ["silla de bebe", "silla infantil", "sillita nino"],
    # Infraestructura
    "bienes del dominio publico": ["arbol", "poste", "semaforo", "banqueta", "guarnicion"],
    # Fotomultas
    "infraccion electronica":   ["fotomulta", "camara de transito", "foto infraccion"],
}


def _normalizar_texto_corpus(texto: str) -> str:
    """
    Cambio 6 — Fase 4.3: Enriquece el texto con vocabulario coloquial adicional.

    NO modifica el texto original. Agrega al FINAL del texto una seccion
    '[Terminologia equivalente: ...]' con los sinonimos coloquiales de cada
    termino juridico detectado. Esto permite que BM25 (busqueda exacta de
    keywords) encuentre el chunk tanto con vocabulario juridico como coloquial.

    Solo se activa si se detecta al menos un termino del glosario en el texto.
    """
    texto_lower = texto.lower()
    sinonimos_detectados: List[str] = []
    for termino_juridico, sinonimos_coloquiales in _GLOSARIO_NORMALIZACION.items():
        if termino_juridico in texto_lower:
            sinonimos_detectados.extend(sinonimos_coloquiales)
    if not sinonimos_detectados:
        return texto
    # Deduplicar y agregar al final del texto de embedding
    unicos = list(dict.fromkeys(sinonimos_detectados))
    return texto + "\n[Terminologia equivalente: " + ", ".join(unicos[:20]) + "]"


def fase_7_indexar(ciudad: str = "") -> Dict[str, Any]:
    """
    Fase 7 - Construccion del indice vectorial RAG.
    Preserva chunks de otras ciudades en el indice (modo append-aware).
    Usa paraphrase-multilingual-MiniLM-L12-v2 para soporte multilingue.
    """
    separador("FASE 7: CONSTRUCCION DEL INDICE RAG (EMBEDDINGS + FAISS)")


    if not FASE7_DISPONIBLE:
        log.error("sentence-transformers o faiss-cpu no instalados.")
        log.error("Ejecuta: pip install sentence-transformers faiss-cpu")
        return {"total_vectores": 0, "error": "dependencias faltantes"}

    quality = fase_6_quality_gates()
    if not quality.get("ok"):
        return {
            "total_vectores": 0,
            "error": "quality gates fallaron",
            "rechazados": quality.get("rechazados", 0),
        }

    indice_path = DIRS["chunks_out"] / "chunks_index.json"
    if not indice_path.exists():
        log.error("No se encontro chunks_index.json. Ejecuta Fase 5 primero.")
        return {"total_vectores": 0, "error": "chunks_index.json no existe"}

    with open(indice_path, "r", encoding="utf-8") as f:
        indice_maestro = json.load(f)

    ciudad_normalizada = ciudad.strip().upper() if ciudad else ""
    chunks_meta = indice_maestro["chunks"]

    # Modelo B (multi-ciudad): cada ciudad escribe en SU carpeta dedicada
    # (07-index/<CIUDAD>/), resuelta por la MISMA fuente de verdad que LEE search.py
    # y el router (router.ciudades.paths_ciudad). CDMX sin carpeta dedicada resuelve
    # a 07-index/embeddings/ -> escritura byte-identica al comportamiento previo.
    from router import ciudades as _ciudades
    index_out = Path(str(_ciudades.paths_ciudad(ciudad)["index_dir"]))

    # Cargar metadatos existentes (en Modelo B la carpeta es de UNA sola ciudad;
    # el filtro por ciudad de abajo deja un rebuild limpio de esa misma ciudad)
    meta_path = index_out / "metadata.json"
    registros_existentes = []
    if meta_path.exists():
        with open(meta_path, "r", encoding="utf-8") as f:
            registros_existentes = json.load(f)
        # Eliminar registros de la misma ciudad que vamos a re-indexar
        if ciudad_normalizada:
            registros_existentes = [
                r for r in registros_existentes
                if r.get("ciudad", "").upper() != ciudad_normalizada
            ]
            log.info("Registros de otras ciudades conservados: %d", len(registros_existentes))

    # Cargar textos nuevos de la ciudad actual
    registros_nuevos = []
    textos_nuevos = []

    for meta in chunks_meta:
        archivo_chunk = DIRS["chunks_out"] / meta["archivo_chunk"]
        if not archivo_chunk.exists():
            continue

        with open(archivo_chunk, "r", encoding="utf-8") as f:
            chunk_data = json.load(f)
        texto = chunk_data.get("texto", "").strip()
        if not texto:
            log.warning("Chunk vacio omitido: %s", meta["archivo_chunk"])
            continue

        tags_ctx = chunk_data.get("tags_contextuales", [])
        texto_embedding = chunk_data.get("texto_embedding", texto)
        if tags_ctx:
            texto_embedding = texto_embedding + "\n\n[Conceptos relacionados: " + ", ".join(tags_ctx) + "]"
        # Cambio 6: enriquecer con glosario de normalizacion (Fase 4.3)
        texto_embedding = _normalizar_texto_corpus(texto_embedding)

        registro = {
            "id":            chunk_data.get("id", ""),
            "documento":     chunk_data.get("documento", ""),
            "tipo_documento": chunk_data.get("tipo_documento", "desconocido"),
            "source_path":    chunk_data.get("source_path", ""),
            "ciudad":        chunk_data.get("ciudad", ciudad_normalizada),
            "num_chunk":     chunk_data.get("num_chunk", 0),
            "total_chunks":  chunk_data.get("total_chunks", 0),
            "offset_inicio": chunk_data.get("offset_inicio", 0),
            "offset_fin":    chunk_data.get("offset_fin", 0),
            "chars":         chunk_data.get("chars", len(texto)),
            "chunking_strategy": chunk_data.get("chunking_strategy", ""),
            "titulo":      chunk_data.get("titulo", ""),
            "capitulo":      chunk_data.get("capitulo", ""),
            "seccion":     chunk_data.get("seccion", ""),
            "articulo":      chunk_data.get("articulo", ""),
            "fraccion":      chunk_data.get("fraccion", ""),
            # BUG #75 §1.2: propagar 'tipo' (articulo/transitorio) a metadata para
            # habilitar filtro de transitorios en retrieval. Se genera en Fase 5.
            "tipo":          chunk_data.get("tipo", "articulo"),
            "contexto_global": chunk_data.get("contexto_global", ""),
            "owner":         chunk_data.get("owner", ""),
            "version":       chunk_data.get("version", "1.0"),
            "sensitivity":   chunk_data.get("sensitivity", "interno"),
            "tags":          chunk_data.get("tags", []),
            "tags_contextuales": tags_ctx,
            "language":      chunk_data.get("language", "es"),
            "fecha_creacion": chunk_data.get("fecha_creacion", ""),
            # CRITICO: texto original del reglamento, nunca los tags
            "texto":         texto,
        }
        # METADATA JURIDICA EXTENDIDA (jurisprudencia/tesis): propagar SOLO si el
        # chunk la trae (converter jsonl_to_pipeline_input.py). Aditivo: los chunks
        # de ley/vial no tienen estas claves -> registro identico al previo para ellos.
        for _campo_juris in ("organo", "registro", "clave", "epoca", "sala",
                             "materia", "fechaPublicacion"):
            if chunk_data.get(_campo_juris):
                registro[_campo_juris] = chunk_data[_campo_juris]
        registros_nuevos.append(registro)
        textos_nuevos.append(texto_embedding)  # FAISS vectoriza texto+tags

    if not textos_nuevos and not registros_existentes:
        log.error("No hay textos validos para indexar.")
        return {"total_vectores": 0, "error": "sin textos validos"}

    log.info("Chunks nuevos a encodear: %d | Chunks existentes: %d",
             len(textos_nuevos), len(registros_existentes))

    # Encodear chunks existentes (re-encodear todo para consistencia del indice)
    todos_registros = registros_existentes + registros_nuevos

    # Para cada registro, reconstruir texto_embedding con sus tags contextuales
    def _texto_embedding(r: dict) -> str:
        tags = r.get("tags_contextuales", [])
        base = r.get("contexto_global", "").strip()
        texto_base = f"{base}\n\n{r['texto']}".strip() if base else r["texto"]
        if tags:
            texto_base = texto_base + "\n\n[Conceptos relacionados: " + ", ".join(tags) + "]"
        # Cambio 6: enriquecer con glosario de normalizacion (Fase 4.3)
        return _normalizar_texto_corpus(texto_base)

    todos_textos = [_texto_embedding(r) for r in todos_registros]

    log.info("Cargando modelo '%s'...", EMBEDDING_MODEL)
    modelo = SentenceTransformer(EMBEDDING_MODEL)
    log.info("Modelo cargado. Encodeando %d textos...", len(todos_textos))

    vectores = modelo.encode(
        todos_textos,
        batch_size=INDEX_BATCH,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")

    log.info("Embeddings: shape=%s dtype=%s", vectores.shape, vectores.dtype)

    # Construir indice FAISS
    index = faiss.IndexFlatIP(EMBEDDING_DIM)
    index.add(vectores)
    log.info("Indice FAISS: %d vectores | IndexFlatIP | dim=%d", index.ntotal, EMBEDDING_DIM)

    # Persistir
    index_out.mkdir(parents=True, exist_ok=True)

    faiss_path = index_out / "faiss_index.bin"
    faiss.write_index(index, str(faiss_path))
    log.info("Indice FAISS guardado: %s (%.1f KB)", faiss_path, faiss_path.stat().st_size / 1024)

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(todos_registros, f, ensure_ascii=False, indent=2)
    log.info("Metadatos guardados: %d registros", len(todos_registros))

    ciudades_en_indice = sorted(set(r.get("ciudad", "") for r in todos_registros if r.get("ciudad")))

    info = {
        "modelo_embedding":  EMBEDDING_MODEL,
        "dimension":         EMBEDDING_DIM,
        "tipo_indice":       "IndexFlatIP",
        "normalizacion":     "L2 (coseno)",
        "total_vectores":    index.ntotal,
        "total_documentos":  len(set(r["documento"] for r in todos_registros)),
        "ciudades":          ciudades_en_indice,
        "chunk_size_config": CHUNK_SIZE,
        "overlap_config":    CHUNK_OVERLAP,
        "quality_gates":     "ok",
        "busqueda_hibrida":  "FAISS vectorial + BM25 en search.py",
        "cache_semantico":   "pendiente",
        "faiss_bin":         str(faiss_path),
        "metadata_json":     str(meta_path),
        "fecha_indexacion":  ts(),
    }
    info_path = index_out / "index_info.json"
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)

    log.info("Fase 7 completada.")
    log.info("  Modelo    : %s", EMBEDDING_MODEL)
    log.info("  Vectores  : %d", index.ntotal)
    log.info("  Ciudades  : %s", ciudades_en_indice)
    return info


# ============================================================
# INVENTARIO
# ============================================================

def mostrar_inventario():
    separador("INVENTARIO DEL PIPELINE")
    etapas = [
        ("01-ocr/input",             DIRS["ocr_input"],        ["*.pdf"]),
        ("01-ocr/output/extracted",  DIRS["ocr_output"],       ["*.json"]),
        ("02-consolidate/txt",       DIRS["consolidate_txt"],  ["*.txt"]),
        ("03-normalize/txt",         DIRS["normalize_txt"],    ["*.txt"]),
        ("04-chunk-enrich/chunks",   DIRS["chunks_out"],       ["*.json"]),
        ("07-index/embeddings",      DIRS["index_out"],        ["*.bin", "*.json"]),
    ]
    for nombre, ruta, globs in etapas:
        archivos = []
        for g in globs:
            archivos.extend(ruta.glob(g))
        estado = "OK" if archivos else "VACIO"
        log.info("  [%-8s] %-40s -> %d archivo(s)", estado, nombre, len(archivos))


# ============================================================
# ENTRY POINT
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="Pipeline RAG Paso Cero - Multi-ciudad"
    )
    parser.add_argument("--fase", type=int, choices=[1, 2, 3, 4, 5, 6, 7],
                        help="Ejecutar solo una fase especifica")
    parser.add_argument("--ciudad", type=str, default="",
                        help="Nombre de la ciudad/coleccion (ej: CDMX, EdoMex)")
    parser.add_argument("--inventario", action="store_true",
                        help="Mostrar inventario de archivos")
    args = parser.parse_args()

    ensure_dirs()

    if args.inventario:
        mostrar_inventario()
        return

    ciudad = args.ciudad

    if args.fase == 1:
        fase_1_validar_entrada_local()
    elif args.fase == 2:
        fase_2_descubrir_pdfs_locales()
    elif args.fase == 3:
        fase_3_triage_extraer_convertir(ciudad=ciudad)
    elif args.fase == 4:
        fase_4_limpiar_normalizar()
    elif args.fase == 5:
        fase_5_chunk_enrich(ciudad=ciudad)
    elif args.fase == 6:
        fase_6_quality_gates()
    elif args.fase == 7:
        fase_7_indexar(ciudad=ciudad)
    else:
        log.info("Iniciando pipeline completo MVP (Fases 1-7) para ciudad='%s'...", ciudad)
        fase_1_validar_entrada_local()
        fase_3_triage_extraer_convertir(ciudad=ciudad)
        fase_4_limpiar_normalizar()
        fase_5_chunk_enrich(ciudad=ciudad)
        fase_7_indexar(ciudad=ciudad)
        log.info("Pipeline completado.")
        mostrar_inventario()


if __name__ == "__main__":
    main()
