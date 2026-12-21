"""Aislamiento entre concesionarias y configuracion segura.

Cada cliente (concesionaria) solo puede ver sus propias concesiones, vuelos,
analisis, alertas, reportes y ARCHIVOS. Estas pruebas crean dos clientes
completos y comprueban, URL por URL, que ninguno alcanza los datos del otro.
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from io import StringIO

import cv2
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from alertas.models import Alerta
from analisis.comparador import preparar_comparacion
from analisis.servicio import ejecutar_analisis
from analisis.sintetico import generar_par
from concesiones.models import Concesion, Concesionaria
from vuelos.models import Imagen, Vuelo

from .models import Usuario

MEDIA_TEMPORAL = tempfile.mkdtemp()

# Concesion del segundo cliente: lejos de la concesion de demostracion.
LIMITE_B = [[-69.2485, -12.8005], [-69.2215, -12.8010], [-69.2200, -12.8180], [-69.2490, -12.8290]]


def crear_cliente_completo(ruc, razon_social, usuario, limite, codigo):
    """Un cliente con su concesion, dos vuelos con imagen, un analisis y una alerta confirmada."""
    empresa = Concesionaria.objects.create(ruc=ruc, razon_social=razon_social)
    Usuario.objects.create_user(usuario, password="x", rol=Usuario.Rol.CONCESIONARIO, concesionaria=empresa)
    concesion = Concesion.objects.create(concesionaria=empresa, nombre=f"Concesión de {razon_social}",
                                         codigo_contrato=codigo, limite=limite)
    caja = concesion.caja
    limites = dict(norte=caja["norte"] + 0.0015, sur=caja["sur"] - 0.0015,
                   este=caja["este"] + 0.0015, oeste=caja["oeste"] - 0.0015)
    tecnico = Usuario.objects.get(username="tecnico")
    imagenes = []
    for fecha, img in zip([date(2026, 8, 1), date(2026, 10, 1)], generar_par(300, 300), strict=True):
        vuelo = Vuelo.objects.create(concesion=concesion, operador=tecnico, fecha_vuelo=fecha)
        imagen = Imagen(vuelo=vuelo, ancho_px=300, alto_px=300, **limites)
        imagen.archivo.save(f"{usuario}.png", ContentFile(cv2.imencode(".png", img)[1].tobytes()), save=True)
        imagenes.append(imagen)
    analisis = ejecutar_analisis(concesion, imagenes[0], imagenes[1], Usuario.objects.get(username="analista"))
    alerta = analisis.alertas.first()
    alerta.revisar(Usuario.objects.get(username="analista"), confirmar=True)
    preparar_comparacion(analisis, analisis.alertas.all())  # genera los recortes del comparador
    return concesion


def urls_de_detalle(concesion):
    vuelo = concesion.vuelos.first()
    analisis = concesion.analisis.first()
    alerta = Alerta.objects.filter(concesion=concesion, estado=Alerta.Estado.CONFIRMADA).first()
    return {
        "concesión": reverse("concesiones:detalle", args=[concesion.pk]),
        "reporte resumen": reverse("concesiones:reporte", args=[concesion.pk]) + "?formato=resumen",
        "reporte técnico": reverse("concesiones:reporte", args=[concesion.pk]) + "?formato=tecnico",
        "vuelo": reverse("vuelos:detalle", args=[vuelo.pk]),
        "análisis": reverse("analisis:detalle", args=[analisis.pk]),
        "alerta": reverse("alertas:detalle", args=[alerta.pk]),
    }


def urls_de_archivos(concesion):
    analisis = concesion.analisis.first()
    return {
        "imagen del vuelo": concesion.vuelos.first().imagenes.first().archivo.url,
        "resultado del análisis": analisis.imagen_resultado.url,
        "comparador antes": f"{settings.MEDIA_URL}analisis/comparar/{analisis.pk}_antes.jpg",
        "comparador después": f"{settings.MEDIA_URL}analisis/comparar/{analisis.pk}_despues.jpg",
    }


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class AislamientoEntreClientesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", stdout=StringIO())
        cls.propia = crear_cliente_completo("20111111111", "Cliente A", "cliente_a", Concesion.objects.get().limite,
                                            "A-001")
        cls.ajena = crear_cliente_completo("20222222222", "Cliente B", "cliente_b", LIMITE_B, "B-001")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)

    def setUp(self):
        self.client.force_login(Usuario.objects.get(username="cliente_a"))

    # --- paginas ---------------------------------------------------------------

    def test_el_cliente_abre_sus_propios_detalles(self):
        for nombre, url in urls_de_detalle(self.propia).items():
            with self.subTest(nombre):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_el_cliente_no_abre_ningun_detalle_ajeno(self):
        for nombre, url in urls_de_detalle(self.ajena).items():
            with self.subTest(nombre):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_las_listas_solo_muestran_lo_propio(self):
        listas = {
            "concesiones": (reverse("concesiones:lista"), "concesiones", lambda o: o.concesionaria_id),
            "vuelos": (reverse("vuelos:lista"), "vuelos", lambda o: o.concesion.concesionaria_id),
            "análisis": (reverse("analisis:lista"), "lista", lambda o: o.concesion.concesionaria_id),
            "historial de alertas": (reverse("alertas:historial"), "alertas", lambda o: o.concesion.concesionaria_id),
            "mapa general": (reverse("inicio"), "concesiones", lambda o: o.concesionaria_id),
        }
        for nombre, (url, clave, empresa_de) in listas.items():
            with self.subTest(nombre):
                objetos = list(self.client.get(url).context[clave])
                self.assertTrue(objetos, "la lista no debería estar vacía: la prueba no demostraría nada")
                self.assertEqual({empresa_de(o) for o in objetos}, {self.propia.concesionaria_id})

    def test_filtrar_por_una_concesion_ajena_no_devuelve_nada(self):
        r = self.client.get(reverse("alertas:historial"), {"concesion": self.ajena.pk})
        self.assertEqual(list(r.context["alertas"]), [])
        r = self.client.get(reverse("vuelos:lista"), {"concesion": self.ajena.pk})
        self.assertEqual(list(r.context["vuelos"]), [])

    def test_el_excel_solo_incluye_alertas_propias(self):
        r = self.client.get(reverse("alertas:historial"), {"formato": "excel"})
        hoja = load_workbook(io.BytesIO(r.content)).active
        ids = {fila[0] for fila in hoja.iter_rows(min_row=2, values_only=True)}
        propias = set(Alerta.objects.filter(concesion=self.propia, estado=Alerta.Estado.CONFIRMADA)
                      .values_list("pk", flat=True))
        self.assertTrue(propias)
        self.assertEqual(ids, propias)

    # --- archivos (imagenes de vuelos, resultados y recortes del comparador) ----

    def test_el_cliente_descarga_sus_propios_archivos(self):
        for nombre, url in urls_de_archivos(self.propia).items():
            with self.subTest(nombre):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 200)
                self.assertTrue(b"".join(r.streaming_content))

    def test_el_cliente_no_descarga_archivos_ajenos(self):
        for nombre, url in urls_de_archivos(self.ajena).items():
            with self.subTest(nombre):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_sin_sesion_los_archivos_piden_iniciar_sesion(self):
        self.client.logout()
        for nombre, url in urls_de_archivos(self.propia).items():
            with self.subTest(nombre):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 302)
                self.assertIn(reverse("login"), r["Location"])

    def test_el_personal_interno_descarga_archivos_de_cualquier_cliente(self):
        self.client.force_login(Usuario.objects.get(username="analista"))
        for nombre, url in urls_de_archivos(self.ajena).items():
            with self.subTest(nombre):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_rutas_que_no_son_de_ningun_registro_devuelven_404(self):
        for ruta in ["vuelos/no-existe.png", "analisis/comparar/999999_antes.jpg", "../config/settings.py",
                     "analisis/comparar/abc_antes.jpg"]:
            with self.subTest(ruta):
                self.assertEqual(self.client.get(settings.MEDIA_URL + ruta).status_code, 404)

    def test_los_archivos_solo_se_leen(self):
        url = urls_de_archivos(self.propia)["imagen del vuelo"]
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertEqual(self.client.head(url).status_code, 200)

    def test_los_archivos_nuevos_no_usan_el_nombre_original(self):
        nombre = self.ajena.vuelos.first().imagenes.first().archivo.name
        self.assertNotIn("cliente_b", nombre)


class RutaDeRecortesTests(TestCase):
    """B4: comparador, reporte PDF y vista de archivos comparten una sola definición de la ruta."""

    def test_la_vista_de_archivos_reconoce_los_recortes_del_comparador(self):
        from analisis.comparador import ruta_recorte

        from .archivos import RECORTE_COMPARADOR
        for cual in ("antes", "despues"):
            coincide = RECORTE_COMPARADOR.match(ruta_recorte(42, cual))
            self.assertIsNotNone(coincide, cual)
            self.assertEqual(coincide.group(1), "42")


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class EntradasMalformadasTests(TestCase):
    """Un parametro ?concesion= que no es un numero se ignora en lugar de causar un error 500."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", stdout=StringIO())

    def setUp(self):
        self.client.force_login(Usuario.objects.get(username="tecnico"))

    def test_concesion_no_numerica_se_ignora(self):
        for url in [reverse("vuelos:lista"), reverse("alertas:historial"), reverse("analisis:nuevo")]:
            with self.subTest(url):
                self.assertEqual(self.client.get(url, {"concesion": "abc"}).status_code, 200)


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL)
class DemoSoloEnDesarrolloTests(TestCase):
    @override_settings(DEMO_HABILITADA=False)
    def test_cargar_demo_se_niega_fuera_de_desarrollo(self):
        with self.assertRaises(CommandError):
            call_command("cargar_demo", "--sintetica", stdout=StringIO())
        self.assertFalse(Usuario.objects.exists())

    @override_settings(DEMO_HABILITADA=True)
    def test_el_administrador_de_demo_no_tiene_una_clave_conocida(self):
        salida = StringIO()
        call_command("cargar_demo", "--sintetica", stdout=salida)
        admin = Usuario.objects.get(username="admin")
        self.assertFalse(admin.check_password("demo1234"))
        linea_admin = next(linea for linea in salida.getvalue().splitlines() if "admin (" in linea)
        self.assertNotIn("demo1234", linea_admin)

    @override_settings(DEMO_HABILITADA=True)
    def test_un_administrador_antiguo_con_la_clave_de_demo_recibe_una_nueva(self):
        # Bases creadas antes de este cambio: el admin tenia la clave publica "demo1234".
        Usuario.objects.create_superuser("admin", "", "demo1234")
        call_command("cargar_demo", "--sintetica", stdout=StringIO())
        self.assertFalse(Usuario.objects.get(username="admin").check_password("demo1234"))


class ConfiguracionSeguraTests(TestCase):
    """La configuracion se evalua en un proceso aparte, con un entorno controlado."""

    def cargar_settings(self, **entorno):
        env = {k: v for k, v in os.environ.items() if k not in ("DEBUG", "SECRET_KEY")}
        env.update(entorno, OJO_SIN_DOTENV="1")
        return subprocess.run(
            [sys.executable, "-c", "import config.settings as s; print(s.DEBUG)"],
            cwd=settings.BASE_DIR, env=env, capture_output=True, text=True,
        )

    def test_debug_esta_desactivado_por_defecto(self):
        r = self.cargar_settings(SECRET_KEY="x" * 50)
        self.assertEqual(r.stdout.strip(), "False", r.stderr)

    def test_sin_debug_exige_una_clave_secreta(self):
        r = self.cargar_settings()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("SECRET_KEY", r.stderr)

    def test_en_desarrollo_funciona_sin_clave_secreta(self):
        r = self.cargar_settings(DEBUG="1")
        self.assertEqual(r.stdout.strip(), "True", r.stderr)

    def test_la_clave_de_desarrollo_no_esta_escrita_en_el_codigo(self):
        env = {k: v for k, v in os.environ.items() if k != "SECRET_KEY"}
        env.update(DEBUG="1", OJO_SIN_DOTENV="1")
        r = subprocess.run([sys.executable, "-c", "import config.settings as s; print(s.SECRET_KEY)"],
                           cwd=settings.BASE_DIR, env=env, capture_output=True, text=True)
        clave = r.stdout.strip()
        self.assertGreaterEqual(len(clave), 50, r.stderr)
        codigo = (settings.BASE_DIR / "config" / "settings.py").read_text(encoding="utf-8")
        self.assertNotIn(clave, codigo)

    def check_deploy(self, **entorno):
        env = {k: v for k, v in os.environ.items() if k not in ("DEBUG", "SECRET_KEY", "HTTPS")}
        env.update(entorno, OJO_SIN_DOTENV="1", SECRET_KEY="clave-de-prueba-" + "k" * 50)
        return subprocess.run([sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
                              cwd=settings.BASE_DIR, env=env, capture_output=True, text=True)

    def test_produccion_pasa_check_deploy_sin_advertencias(self):
        r = self.check_deploy()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_sin_https_solo_si_se_pide_explicitamente(self):
        # Para docker compose en una computadora: HTTPS=0 apaga las cookies seguras y la redirección.
        r = subprocess.run(
            [sys.executable, "-c", "import config.settings as s; print(s.SESSION_COOKIE_SECURE, s.SECURE_SSL_REDIRECT)"],
            cwd=settings.BASE_DIR, capture_output=True, text=True,
            env={**{k: v for k, v in os.environ.items() if k != "DEBUG"}, "OJO_SIN_DOTENV": "1",
                 "SECRET_KEY": "x" * 50, "HTTPS": "0"})
        self.assertEqual(r.stdout.strip(), "False False", r.stderr)


# Hasher rapido: aqui se prueba el contador de intentos, no el algoritmo de la contraseña.
@override_settings(LOGIN_MAX_INTENTOS=10, LOGIN_MAX_INTENTOS_POR_IP=30, LOGIN_VENTANA_MINUTOS=15,
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LimiteDeIntentosTests(TestCase):
    """M6: un atacante no puede probar contraseñas sin límite, ni en /login/ ni en /admin/login/."""

    def setUp(self):
        Usuario.objects.create_user("ana", password="clave-correcta-1")

    def intentar(self, clave, usuario="ana", url=None):
        return self.client.post(url or reverse("login"), {"username": usuario, "password": clave})

    def sesion_iniciada(self):
        return "_auth_user_id" in self.client.session

    def test_menos_intentos_que_el_limite_no_bloquean(self):
        for _ in range(9):
            self.intentar("mala")
        self.assertEqual(self.intentar("clave-correcta-1").status_code, 302)
        self.assertTrue(self.sesion_iniciada())

    def test_al_llegar_al_limite_se_bloquea_aunque_la_clave_sea_correcta(self):
        for _ in range(10):
            self.intentar("mala")
        r = self.intentar("clave-correcta-1")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Demasiados intentos")
        self.assertFalse(self.sesion_iniciada())

    def test_el_bloqueo_vence_al_pasar_la_ventana(self):
        from datetime import timedelta

        from django.utils import timezone

        from .models import IntentoAcceso
        for _ in range(10):
            self.intentar("mala")
        IntentoAcceso.objects.update(creado=timezone.now() - timedelta(minutes=16))
        self.assertEqual(self.intentar("clave-correcta-1").status_code, 302)

    def test_un_ingreso_correcto_reinicia_el_contador_del_usuario(self):
        for _ in range(9):
            self.intentar("mala")
        self.assertEqual(self.intentar("clave-correcta-1").status_code, 302)
        self.client.logout()
        for _ in range(9):
            self.intentar("mala")
        self.assertEqual(self.intentar("clave-correcta-1").status_code, 302)

    def test_el_admin_tiene_el_mismo_limite(self):
        Usuario.objects.create_superuser("jefa", "", "clave-de-jefa-1")
        url = reverse("admin:login")
        for _ in range(10):
            self.intentar("mala", usuario="jefa", url=url)
        self.intentar("clave-de-jefa-1", usuario="jefa", url=url)
        self.assertFalse(self.sesion_iniciada())

    def test_probar_una_clave_en_muchas_cuentas_bloquea_la_ip(self):
        for n in range(30):
            self.intentar("clave-comun", usuario=f"usuario{n}")
        self.assertContains(self.intentar("clave-correcta-1"), "Demasiados intentos")

    def test_variantes_del_mismo_usuario_cuentan_como_uno_solo(self):
        # Espacios y formas Unicode equivalentes (NFKC) llegan a authenticate() como "ana":
        # también deben sumar al mismo contador, o el límite por usuario se esquiva.
        for variante in ["ana", "ana ", " ana", "\uff41na", "a\uff4ea", "an\uff41", "ana  ", "  ana", "\uff41\uff4e\uff41", "ana\t"]:
            self.intentar("mala", usuario=variante)
        # El atacante también usa una variante en el intento que acierta.
        r = self.intentar("clave-correcta-1", usuario="ana   ")
        self.assertContains(r, "Demasiados intentos")
        self.assertFalse(self.sesion_iniciada())

    def test_el_usuario_legitimo_entra_desde_una_ip_conocida_aunque_lo_ataquen(self):
        # Ya inició sesión antes desde su IP habitual.
        self.client.post(reverse("login"), {"username": "ana", "password": "clave-correcta-1"}, REMOTE_ADDR="10.0.0.1")
        self.client.logout()
        for _ in range(10):  # un atacante desde otra IP falla 10 veces
            self.client.post(reverse("login"), {"username": "ana", "password": "mala"}, REMOTE_ADDR="10.0.0.66")
        r = self.client.post(reverse("login"), {"username": "ana", "password": "clave-correcta-1"}, REMOTE_ADDR="10.0.0.1")
        self.assertEqual(r.status_code, 302)
        self.client.logout()
        # El atacante sigue bloqueado aunque acierte la clave.
        r = self.client.post(reverse("login"), {"username": "ana", "password": "clave-correcta-1"}, REMOTE_ADDR="10.0.0.66")
        self.assertContains(r, "Demasiados intentos")

    @override_settings(LOGIN_IP_CABECERA="HTTP_X_FORWARDED_FOR")
    def test_detras_del_proxy_no_se_puede_inventar_la_ip(self):
        # La primera entrada de X-Forwarded-For la escribe el cliente; la última, nuestro proxy.
        for i in range(30):
            self.client.post(reverse("login"), {"username": f"usuario{i}", "password": "mala"},
                             HTTP_X_FORWARDED_FOR=f"203.0.113.{i}, 198.51.100.7")
        r = self.client.post(reverse("login"), {"username": "ana", "password": "clave-correcta-1"},
                             HTTP_X_FORWARDED_FOR="203.0.113.99, 198.51.100.7")
        self.assertContains(r, "Demasiados intentos")

    def test_el_mensaje_no_revela_si_el_usuario_existe(self):
        for _ in range(10):
            self.intentar("mala", usuario="no-existe")
        self.assertContains(self.intentar("mala", usuario="no-existe"), "Demasiados intentos")


class FondoDelLoginTests(TestCase):
    def test_el_fondo_del_login_declara_su_fuente(self):
        # La imagen es Sentinel-2 de Copernicus: su licencia pide atribución visible (docs/IMAGENES-Y-LICENCIAS.md).
        r = self.client.get(reverse("login"))
        self.assertContains(r, "Contiene datos Copernicus Sentinel modificados (2024)")


class EstaticosYCacheTests(TestCase):
    """N1 y N3: los usuarios siempre reciben la versión vigente del diseño y de sus datos.

    Estas pruebas corren con la configuración de producción (DEBUG apagado), que exige haber
    ejecutado collectstatic antes: así lo hace la CI.
    """

    @classmethod
    def setUpTestData(cls):
        cls.analista = Usuario.objects.create_user("ana", password="clave-correcta-1", rol=Usuario.Rol.ANALISTA)

    def test_los_estaticos_llevan_el_hash_de_su_contenido(self):
        from django.templatetags.static import static
        self.assertRegex(static("js/mapa.js"), r"/static/js/mapa\.[0-9a-f]{12}\.js$")

    def test_las_plantillas_no_versionan_a_mano(self):
        for carpeta, _, archivos in os.walk(settings.BASE_DIR / "templates"):
            for nombre in archivos:
                with open(os.path.join(carpeta, nombre), encoding="utf-8") as f:
                    self.assertNotIn("?v=", f.read(), f"{nombre}: el hash del nombre reemplaza a ?v=")

    def test_la_app_sirve_sus_estaticos_con_cache_larga(self):
        from django.templatetags.static import static
        r = self.client.get(static("js/mapa.js"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("immutable", r.headers.get("Cache-Control", ""))

    def test_la_version_del_service_worker_cambia_con_los_archivos(self):
        from unittest import mock

        from cuentas import pwa
        uno = self.client.get("/sw.js").content.decode()
        with mock.patch.object(pwa, "static", lambda ruta: f"/static/{ruta}?otro-contenido"):
            otro = self.client.get("/sw.js").content.decode()
        def version(codigo):
            return codigo.split('const VERSION = "')[1].split('"')[0]

        self.assertNotEqual(version(uno), version(otro))

    def test_las_paginas_con_sesion_no_quedan_en_cache(self):
        self.client.force_login(self.analista)
        cache = self.client.get(reverse("inicio")).headers.get("Cache-Control", "")
        self.assertIn("private", cache)
        self.assertIn("no-store", cache)

    def test_se_respeta_la_cache_propia_de_cada_respuesta(self):
        # El service worker define su propia política: el middleware no la pisa.
        self.client.force_login(self.analista)
        self.assertEqual(self.client.get("/sw.js").headers["Cache-Control"], "no-cache")

    @override_settings(DEBUG=True)
    def test_en_desarrollo_el_service_worker_no_guarda_el_diseno(self):
        # Sin hash en los nombres, guardar /static/ dejaría al desarrollador con JS viejo.
        codigo = self.client.get("/sw.js").content.decode()
        self.assertIn("const GUARDAR_DISENO = false;", codigo)
