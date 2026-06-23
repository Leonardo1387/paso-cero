# Dockerfile para Railway — Backend FastAPI + Frontend React servido estatico
# Python 3.12 slim, sin CUDA, con torch CPU

FROM python:3.12-slim

# Evitar prompts interactivos en apt
ENV DEBIAN_FRONTEND=noninteractive

# Herramientas de sistema minimas (para pdfplumber/pillow)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copiar requirements primero (cache de Docker: si no cambian, no reinstala)
COPY requirements-prod.txt .

# Instalar dependencias Python
# torch CPU-only — no instalar desde PyPI (trae CUDA, ~3GB); usar el whl ligero
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch==2.5.1+cpu --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r requirements-prod.txt

# Pre-descargar el modelo de embeddings en build time
# (queda en la imagen, no se descarga en cada startup)
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')"

# Copiar el codigo del proyecto
COPY . .

# Copiar el build del frontend al directorio que servira FastAPI
# (el dist ya existe en el repo; se sirve como archivos estaticos)
RUN mkdir -p /app/frontend/dist

# Puerto que expone Railway (la variable PORT la inyecta Railway automaticamente)
EXPOSE 8000

# Comando de inicio
CMD uvicorn api:app --host 0.0.0.0 --port ${PORT:-8000}
