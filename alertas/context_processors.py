from .models import Alerta, Aviso


def pendientes(request):
    usuario = getattr(request, "user", None)
    if not usuario or not usuario.is_authenticated or not usuario.es_analista:
        return {}
    return {"alertas_pendientes": Alerta.objects.filter(estado=Alerta.Estado.PENDIENTE).count()}


def avisos(request):
    """RF-08: cuántos avisos sin leer tiene el concesionario (contador del menú y aviso en pantalla)."""
    usuario = getattr(request, "user", None)
    if not usuario or not usuario.is_authenticated or not usuario.es_concesionario:
        return {}
    return {"avisos_sin_leer": Aviso.objects.filter(usuario=usuario, leido__isnull=True,
                                                    alerta__estado=Alerta.Estado.CONFIRMADA).count()}
