from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from alertas.models import Alerta
from alertas.selectores import alertas_visibles
from cuentas.models import Usuario
from cuentas.permisos import concesiones_visibles, rol_requerido

from .comparador import preparar_comparacion
from .forms import AnalisisForm
from .models import Analisis
from .selectores import analisis_visibles
from .servicio import ejecutar_analisis


@login_required
def lista(request):
    return render(request, "analisis/lista.html", {"lista": analisis_visibles(request.user)})


@rol_requerido(Usuario.Rol.TECNICO, Usuario.Rol.ANALISTA)
def nuevo(request):
    concesiones = concesiones_visibles(request.user)
    concesion = None
    elegida = request.GET.get("concesion") or request.POST.get("concesion") or ""
    if elegida.isdecimal():  # un valor no numérico se ignora y se vuelve a mostrar el selector
        concesion = get_object_or_404(concesiones, pk=elegida)

    form = AnalisisForm(request.POST or None, concesion=concesion) if concesion else None
    if form and form.is_valid():
        analisis = ejecutar_analisis(
            concesion, form.cleaned_data["imagen_antes"], form.cleaned_data["imagen_despues"], request.user
        )
        if analisis.estado == Analisis.Estado.ERROR:
            messages.error(request, analisis.mensaje)
        else:
            messages.success(request, analisis.mensaje)
        return redirect("analisis:detalle", pk=analisis.pk)

    return render(request, "analisis/form.html", {"concesiones": concesiones, "concesion": concesion, "form": form})


@login_required
def detalle(request, pk):
    analisis = get_object_or_404(analisis_visibles(request.user), pk=pk)
    alertas = alertas_visibles(request.user).filter(analisis=analisis).order_by("-area_m2")
    return render(request, "analisis/detalle.html", {
        "analisis": analisis,
        "comp": preparar_comparacion(analisis, alertas),
        "alertas": alertas,
        "por_gravedad": [(valor, nombre, alertas.filter(gravedad=valor).count())
                         for valor, nombre in reversed(Alerta.Gravedad.choices)],  # de más a menos grave
    })
