"""Archivos subidos (media/) servidos solo a quien puede ver la concesion dueña.

Las imagenes de los vuelos, los resultados de analisis y los recortes del
comparador son datos del cliente. No se publican como archivos estaticos: cada
peticion busca a que concesion pertenece el archivo y aplica la misma regla de
visibilidad que las paginas (cuentas.permisos.concesiones_visibles). Un archivo
que no pertenece a ningun registro, o que el usuario no puede ver, da 404 sin
revelar si existe.
"""
import re

from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe

from analisis.comparador import CARPETA_RECORTES
from analisis.models import Analisis
from vuelos.models import Imagen

from .permisos import concesiones_visibles

# Recortes que genera analisis/comparador.py: analisis/comparar/<pk>_antes.jpg
RECORTE_COMPARADOR = re.compile(rf"^{re.escape(CARPETA_RECORTES)}/(\d+)_(antes|despues)\.jpg$")


def concesion_del_archivo(ruta):
    """Id de la concesion a la que pertenece el archivo, o None si ningun registro lo usa."""
    duenos = [
        Imagen.objects.filter(archivo=ruta).values_list("vuelo__concesion_id", flat=True),
        Analisis.objects.filter(imagen_resultado=ruta).values_list("concesion_id", flat=True),
    ]
    recorte = RECORTE_COMPARADOR.match(ruta)
    if recorte:
        duenos.append(Analisis.objects.filter(pk=recorte[1]).values_list("concesion_id", flat=True))
    for consulta in duenos:
        concesion_id = consulta.first()
        if concesion_id is not None:
            return concesion_id
    return None


@require_safe  # solo GET y HEAD: los archivos se leen, nunca se modifican por esta ruta
@login_required
def servir_archivo(request, ruta):
    concesion_id = concesion_del_archivo(ruta)
    if concesion_id is None or not concesiones_visibles(request.user).filter(pk=concesion_id).exists():
        raise Http404
    try:
        archivo = default_storage.open(ruta)
    except FileNotFoundError:
        raise Http404 from None
    respuesta = FileResponse(archivo)
    # Datos de un cliente: que ningun proxy o cache compartida los guarde.
    respuesta["Cache-Control"] = "private, max-age=3600"
    return respuesta
