# Imagen de producción de Ojo de Dios: Django + gunicorn, estáticos servidos por WhiteNoise.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencias primero (capa que se reutiliza mientras requirements.lock no cambie),
# exactamente las versiones y hashes del bloqueo, solo en binario.
COPY requirements.lock .
RUN pip install --require-hashes --only-binary ":all:" -r requirements.lock

# Solo lo que la app necesita, carpeta por carpeta (nada de .env, .git ni datos locales).
COPY manage.py ./
COPY config ./config
COPY cuentas ./cuentas
COPY concesiones ./concesiones
COPY vuelos ./vuelos
COPY analisis ./analisis
COPY alertas ./alertas
COPY templates ./templates
COPY static ./static

# Estáticos con el hash del contenido en el nombre. settings exige SECRET_KEY sin DEBUG:
# aquí se usa una clave aleatoria de un solo uso que no queda en la imagen.
RUN SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')" \
    python manage.py collectstatic --noinput

# La app no corre como root. media/ es donde se guardan las imágenes subidas (montar un volumen).
RUN useradd --create-home --uid 1000 ojo && mkdir -p /app/media && chown ojo /app/media
USER ojo

EXPOSE 8000
# El análisis de imágenes corre dentro de la petición: de ahí el timeout de 120 s.
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120", "--access-logfile", "-"]
