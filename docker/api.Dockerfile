# API + AI pipeline in one image: the API spawns ai/main.py as a subprocess per video.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 ffmpeg curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install CPU-only torch FIRST from the PyTorch index (the default PyPI wheel pulls CUDA, ~2 GB+).
# Requirements then see torch already satisfied and don't replace it.
# For GPU hosts, drop the --index-url line and let pip pick the CUDA wheel.
COPY ai/requirements.txt ai/requirements.txt
RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r ai/requirements.txt \
    && pip uninstall -y opencv-python \
    && pip install "opencv-python-headless>=4.8.0"

COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY ai/ ai/
COPY backend/ backend/

RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data/uploads \
    && chown -R app:app /data /app
USER app

ENV ENVIRONMENT=production \
    HOST=0.0.0.0 \
    PORT=8000 \
    AI_PYTHON=python \
    UPLOADS_DIR=/data/uploads \
    SHOW_WINDOW=false \
    YOLO_CONFIG_DIR=/tmp/ultralytics

WORKDIR /app/backend
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers"]
