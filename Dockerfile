FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SO_DATABASE_BACKEND=sqlite \
    SO_DB_PATH=/app/data/store_organizer.sqlite3 \
    SO_CATALOG_PATH=/app/data/articles.json \
    SO_LOOKUP_TIMEOUT=5 \
    STORE_ORGANIZER_DATA_DIR=/app/data

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ita tesseract-ocr-eng libgomp1 libglib2.0-0t64 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/data.seed && cp -a /app/data/. /app/data.seed/

RUN useradd --create-home --uid 10001 appuser && chown -R appuser:appuser /app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).read()" || exit 1

ENTRYPOINT ["python", "/app/docker-entrypoint.py"]
CMD ["gunicorn", "--no-control-socket", "-b", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "60", "wsgi:app"]
