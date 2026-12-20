"""Que vuelos puede ver cada usuario: los de las concesiones que le corresponden."""
from cuentas.permisos import concesiones_visibles

from .models import Vuelo


def vuelos_visibles(usuario):
    return Vuelo.objects.filter(concesion__in=concesiones_visibles(usuario)).select_related("concesion", "operador")
