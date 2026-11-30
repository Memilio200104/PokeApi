# Imagen ligera con la misma versión de Python que en local
FROM python:3.13-slim

# Sin archivos .pyc y con logs en tiempo real en Docker
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencias primero para aprovechar la caché de capas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código (el .env queda fuera por .dockerignore; llega con env_file)
COPY . .

# SECRET_KEY ficticia: collectstatic no la usa y así el build no depende de secretos
RUN SECRET_KEY=solo-para-collectstatic python manage.py collectstatic --noinput

# Usuario sin privilegios para ejecutar la aplicación
RUN useradd --create-home --uid 1000 app
USER app

EXPOSE 8002

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8002/health/', timeout=4).status == 200 else 1)"

CMD ["gunicorn", "pokedex.wsgi:application", "--bind", "0.0.0.0:8002", "--workers", "3", "--timeout", "60", "--access-logfile", "-"]
