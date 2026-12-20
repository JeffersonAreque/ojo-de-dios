"""Que alertas puede ver cada usuario. Las vistas de todas las apps consultan desde aqui."""
from cuentas.permisos import concesiones_visibles

from .models import Alerta


def alertas_visibles(usuario):
    """El concesionario solo recibe alertas ya confirmadas por el analista (RF-003)."""
    qs = Alerta.objects.filter(concesion__in=concesiones_visibles(usuario)).select_related(
        "concesion", "analisis__imagen_despues__vuelo", "revisado_por"
    )
    if usuario.es_concesionario:
        qs = qs.filter(estado=Alerta.Estado.CONFIRMADA)
    return qs
