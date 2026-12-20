"""Que analisis puede ver cada usuario: los de las concesiones que le corresponden."""
from cuentas.permisos import concesiones_visibles

from .models import Analisis


def analisis_visibles(usuario):
    return Analisis.objects.filter(concesion__in=concesiones_visibles(usuario)).select_related(
        "concesion", "imagen_antes__vuelo", "imagen_despues__vuelo", "ejecutado_por"
    )
