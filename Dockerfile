# Usamos la versión de Python que tienes en local, en su variante 'slim' para que la imagen sea ligera.
FROM python:3.13-slim

# Evita que Python escriba archivos .pyc en el disco (ahorra espacio y mejora rendimiento)
ENV PYTHONDONTWRITEBYTECODE=1

# Evita que Python haga buffer en la salida estándar, permitiendo ver los logs en tiempo real en Docker
ENV PYTHONUNBUFFERED=1

# Establecemos el directorio de trabajo dentro del contenedor
WORKDIR /app

# Copiamos el archivo de requerimientos primero para aprovechar la caché de Docker
COPY requirements.txt /app/

# Instalamos las dependencias (gunicorn incluido en requirements.txt) sin guardar la caché de pip
RUN pip install --no-cache-dir -r requirements.txt

# Copiamos el resto del código del proyecto al contenedor
COPY . /app/

# Exponemos el puerto 8000 internamente
EXPOSE 8002

# Ejecuta collectstatic para reunir los archivos antes de arrancar
# SECRET_KEY ficticia: collectstatic no la usa y así el build no depende del .env
RUN SECRET_KEY=solo-para-collectstatic python manage.py collectstatic --noinput

# Comando para levantar la aplicación con Gunicorn
# IMPORTANTE: Cambia "nombre_de_tu_proyecto" por la carpeta donde está tu archivo wsgi.py
CMD ["gunicorn", "pokedex.wsgi:application", "--bind", "0.0.0.0:8002", "--workers", "3"]