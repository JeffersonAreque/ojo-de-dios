from django.apps import AppConfig


class CuentasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "cuentas"
    verbose_name = "Usuarios y roles"

    def ready(self):
        from . import acceso  # noqa: F401  (registra las señales del límite de intentos)
