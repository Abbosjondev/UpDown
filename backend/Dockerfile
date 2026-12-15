FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --create-home --uid 1000 app && mkdir -p /app/staticfiles /data && chown -R app:app /app /data
USER app

EXPOSE 8000
# Standart buyruq: web server. worker/beat docker-compose.yml da o'z buyrug'ini beradi.
# gthread: har so'rov alohida oqimda (DRF sinxron; ommaviy tekshiruv tarmoq kutadi). Webhook (async view) ham ishlaydi.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "16", \
     "--timeout", "60", "--graceful-timeout", "30", "--access-logfile", "-", "--forwarded-allow-ips", "*"]
