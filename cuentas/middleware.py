"""Las páginas de un usuario con sesión no se guardan en cachés (N3 de la auditoría).

Son datos privados y cambian (alertas, decisiones): ni un proxy intermedio ni el navegador
deben guardarlas ni mostrar una copia vieja. Las respuestas que ya definen su propia política
de caché (archivos protegidos, service worker) se respetan.
"""
from django.utils.cache import add_never_cache_headers


def sin_cache_con_sesion(get_response):
    def middleware(request):
        respuesta = get_response(request)
        if request.user.is_authenticated and not respuesta.has_header("Cache-Control"):
            add_never_cache_headers(respuesta)
        return respuesta
    return middleware
