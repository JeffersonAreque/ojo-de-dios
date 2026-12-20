from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from cuentas.acceso import FormularioIngreso, FormularioIngresoAdmin
from cuentas.archivos import servir_archivo
from cuentas.pwa import manifest, service_worker, sin_conexion
from cuentas.views import inicio, negocio

admin.site.site_header = "Ojo de Dios · Datos del sistema"
admin.site.site_title = "Ojo de Dios"
admin.site.index_title = "Datos del sistema"
admin.site.enable_nav_sidebar = False
# El login del admin tiene el mismo límite de intentos que el del sistema.
admin.site.login_form = FormularioIngresoAdmin

urlpatterns = [
    path("", inicio, name="inicio"),
    path("negocio/", negocio, name="negocio"),
    path("manifest.webmanifest", manifest, name="manifest"),
    path("sw.js", service_worker, name="service_worker"),
    path("sin-conexion/", sin_conexion, name="sin_conexion"),
    path("login/", auth_views.LoginView.as_view(authentication_form=FormularioIngreso, redirect_authenticated_user=True), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("concesiones/", include("concesiones.urls")),
    path("vuelos/", include("vuelos.urls")),
    path("analisis/", include("analisis.urls")),
    path("alertas/", include("alertas.urls")),
    path("admin/", admin.site.urls),
    # Archivos de los clientes: siempre a traves de la vista con permisos (nunca como estaticos).
    path("media/<path:ruta>", servir_archivo, name="archivo"),
]
