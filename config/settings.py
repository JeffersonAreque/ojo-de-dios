import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
# OJO_SIN_DOTENV=1 permite a las pruebas evaluar la configuracion sin el .env local.
if not os.getenv("OJO_SIN_DOTENV"):
    load_dotenv(BASE_DIR / ".env")

# Seguro por defecto: sin DEBUG=1 explicito, el sistema corre como en produccion.
DEBUG = os.getenv("DEBUG", "0") == "1"
SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            "Falta SECRET_KEY. Defínela en .env (o usa DEBUG=1 solo en tu computadora). Para generar una: "
            "python -c \"from django.core.management.utils import get_random_secret_key as k; print(k())\"")
    # Desarrollo sin clave: se genera una al azar y se guarda en un archivo ignorado por git,
    # para que las sesiones sobrevivan a los reinicios del servidor de desarrollo.
    _archivo_clave = BASE_DIR / ".clave-desarrollo"
    if not _archivo_clave.exists():
        from django.core.management.utils import get_random_secret_key
        _archivo_clave.write_text(get_random_secret_key(), encoding="utf-8")
    SECRET_KEY = _archivo_clave.read_text(encoding="utf-8").strip()

ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
# Para abrir el sistema desde el celular con HTTPS (necesario para instalar la app) se puede usar un
# tunel temporal de Cloudflare: cloudflared tunnel --url http://localhost:8000
# Es opcional (TUNEL_CLOUDFLARE=1) porque publica en internet un servidor de desarrollo.
if DEBUG and os.getenv("TUNEL_CLOUDFLARE") == "1":
    ALLOWED_HOSTS += [".trycloudflare.com"]
    CSRF_TRUSTED_ORIGINS = ["https://*.trycloudflare.com"]

# HTTPS en produccion: cookies solo por HTTPS, redireccion de http a https y HSTS.
# HTTPS=0 lo apaga a proposito (docker compose en una computadora, sin certificado).
HTTPS = not DEBUG and os.getenv("HTTPS", "1") != "0"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = HTTPS
if HTTPS:
    SECURE_HSTS_SECONDS = int(os.getenv("HSTS_SEGUNDOS", str(60 * 60 * 24 * 365)))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# Detras de un proxy que termina el HTTPS (nginx, Caddy, balanceador), Django recibe http: esta
# cabecera le dice que el pedido original era seguro. Activarla solo si el proxy la sobrescribe.
if os.getenv("PROXY_HTTPS") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# security.W021 pide HSTS "preload": es una inscripcion manual y dificil de revertir en
# hstspreload.org, que decide el dueno del dominio, no la configuracion por defecto.
SILENCED_SYSTEM_CHECKS = ["security.W021"]
TEST_RUNNER = "config.pruebas.Ejecutor"

# Los datos de demostracion (usuarios con clave conocida) solo se cargan en desarrollo.
DEMO_HABILITADA = DEBUG

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "cuentas",
    "concesiones",
    "vuelos",
    "analisis",
    "alertas",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Sirve /static/ desde el propio proceso (sin nginx), comprimido y con caché larga.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "cuentas.middleware.sin_cache_con_sesion",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "alertas.context_processors.pendientes",
                "alertas.context_processors.avisos",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("DB_NAME", "ojodedios"),
        "USER": os.getenv("DB_USER", "postgres"),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "localhost"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }
}

AUTH_USER_MODEL = "cuentas.Usuario"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "es-pe"
TIME_ZONE = "America/Lima"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # destino de collectstatic
# En producción cada archivo lleva el hash de su contenido en el nombre (mapa.3f2a….js): al cambiar
# el archivo cambia la URL, y navegador y service worker lo piden de nuevo. Sin "?v=" a mano.
# Exige ejecutar collectstatic antes de arrancar (o de correr las pruebas sin DEBUG).
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
                    else "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Límite de intentos de inicio de sesión (cuentas/acceso.py)
LOGIN_MAX_INTENTOS = 10          # fallos seguidos de un mismo usuario
LOGIN_MAX_INTENTOS_POR_IP = 30   # fallos desde una misma IP, con cualquier usuario
LOGIN_VENTANA_MINUTOS = 15
# Detrás de UN proxy inverso, la cabecera donde agrega la IP del cliente (p. ej. "HTTP_X_FORWARDED_FOR").
# Se usa su última entrada, la que escribe el proxy. Sin proxy debe quedar vacía: un cliente que
# habla directo con la app podría escribir la cabecera a su gusto.
LOGIN_IP_CABECERA = os.getenv("LOGIN_IP_CABECERA") or None

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "inicio"
LOGOUT_REDIRECT_URL = "login"

# Parametros del analisis de cambio (ver analisis/detector.py)
ANALISIS_AREA_MINIMA_M2 = float(os.getenv("ANALISIS_AREA_MINIMA_M2", "300"))
# Perimetro alrededor de la concesion que tambien se vigila (metros)
ANALISIS_MARGEN_M = float(os.getenv("ANALISIS_MARGEN_M", "500"))

# Precio mensual de cada plan en soles (Guía 3: modelo de negocio).
# Enterprise es "desde": se usa el precio base para estimar el ingreso.
PRECIOS_PLAN = {"basico": 1500, "pro": 3000, "enterprise": 5500}

# RF-08: correo al concesionario al confirmar una alerta. Por defecto se escribe en la consola del
# servidor (sin servicios externos ni pagos). Para enviarlo de verdad basta con configurar SMTP:
# EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend y EMAIL_HOST, EMAIL_PORT, etc.
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "25"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "") == "1"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Ojo de Dios <alertas@ojo-de-dios.invalid>")
