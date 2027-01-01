FROM ghcr.io/ggml-org/llama.cpp@sha256:bddf1c76def9132d79e73935b70f16b073c94c83863561fe082a288874adcc5f AS vision_runtime

FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SO_DATABASE_BACKEND=sqlite \
    SO_DB_PATH=/app/data/store_organizer.sqlite3 \
    SO_CATALOG_PATH=/app/data/articles.json \
    SO_LOOKUP_TIMEOUT=5 \
    STORE_ORGANIZER_DATA_DIR=/app/data

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg poppler-utils tesseract-ocr tesseract-ocr-ita tesseract-ocr-eng libcairo2 fonts-dejavu-core libgomp1 libglib2.0-0t64 \
    && rm -rf /var/lib/apt/lists/*

# Keep the loader and libraries from the same immutable amd64 runtime isolated from Python.
COPY --from=vision_runtime /app/ /opt/store-llama/app/
COPY --from=vision_runtime /usr/lib/x86_64-linux-gnu/ /opt/store-llama/usr/lib/x86_64-linux-gnu/
COPY --from=vision_runtime /usr/share/doc/ /opt/store-llama/licenses/
RUN cd /opt/store-llama && usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 \
    --library-path /opt/store-llama/app:/opt/store-llama/usr/lib/x86_64-linux-gnu app/llama-server --version

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/data.seed && cp -a /app/data/. /app/data.seed/

RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read()" || exit 1

ENTRYPOINT ["python", "/app/docker-entrypoint.py"]
CMD ["gunicorn", "--no-control-socket", "-b", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "240", "wsgi:app"]
