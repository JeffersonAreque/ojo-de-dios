"""Ejecutor de pruebas del proyecto.

El cliente de pruebas de Django habla http: con la redireccion a https de produccion, cada
peticion de prueba recibiria un 301. Se apaga solo esa redireccion; la configuracion HTTPS
completa se verifica aparte con `check --deploy` (ConfiguracionSeguraTests).
"""
from django.conf import settings
from django.test.runner import DiscoverRunner


class Ejecutor(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        settings.SECURE_SSL_REDIRECT = False
