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
# Sin torch (reemplazado por onnxruntime via optimum — 80MB vs 600MB)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements-prod.txt

# Pre-descargar el modelo de embeddings en build time en formato ONNX
# (queda en la imagen, no se descarga en cada startup; pesa ~80MB vs 600MB de torch)
RUN python -c "\
from sentence_transformers import SentenceTransformer; \
try: \
    m = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2', backend='onnx'); \
    print('Modelo ONNX descargado OK'); \
except Exception as e: \
    print(f'ONNX fallo, usando torch: {e}'); \
    m = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2'); \
    print('Modelo torch descargado OK'); \
"

# Copiar el codigo del proyecto
COPY . .

# Copiar el build del frontend al directorio que servira FastAPI
# (el dist ya existe en el repo; se sirve como archivos estaticos)
RUN mkdir -p /app/frontend/dist

# Puerto que expone Railway (la variable PORT la inyecta Railway automaticamente)
EXPOSE 8000

# Comando de inicio
CMD uvicorn api:app --host 0.0.0.0 --port ${PORT:-8000}
