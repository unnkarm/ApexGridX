FROM python:3.15-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CACHE_DIR=/var/cache/apexgrid

RUN mkdir -p /var/cache/apexgrid && useradd -m -u 10001 apexgrid && chown -R apexgrid:apexgrid /var/cache/apexgrid

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

USER apexgrid

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"

CMD ["sh", "-c", "python migrate.py && uvicorn main:app --host 0.0.0.0 --port 8000 --workers 2"]
