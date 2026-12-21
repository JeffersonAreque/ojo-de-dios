import shutil
import tempfile
from datetime import date
from io import BytesIO, StringIO
from pathlib import Path
from unittest import mock

from django.core import mail
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import load_workbook

from alertas.models import Alerta, Aviso
from analisis.models import Analisis
from cuentas.models import Usuario
from vuelos.models import Imagen, Vuelo

from .models import Concesion, Concesionaria

MEDIA_TEMPORAL = tempfile.mkdtemp()

# Límites del recorte real (concesiones/demo_sentinel2/LEEME.md)
OESTE, ESTE, NORTE, SUR = -69.9152, -69.8648, -12.9698, -13.0201


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class DemoConImagenesRealesTests(TestCase):
    """La demo de la exposición: 4 actores ficticios e imágenes reales de Sentinel-2."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)

    def test_por_defecto_deja_la_base_lista_para_la_demo_en_vivo(self):
        # El administrador crea la concesión y el técnico sube los vuelos durante la demo.
        call_command("cargar_demo", stdout=StringIO())
        self.assertEqual(set(Usuario.objects.values_list("username", flat=True)),
                         {"admin", "analista", "tecnico", "cliente"})
        self.assertFalse(Concesion.objects.exists())
        self.assertFalse(Imagen.objects.exists())

    def test_la_empresa_y_el_cliente_son_claramente_ficticios(self):
        call_command("cargar_demo", stdout=StringIO())
        empresa = Concesionaria.objects.get()
        self.assertIn("ficticia", empresa.razon_social)
        self.assertEqual(Usuario.objects.get(username="cliente").concesionaria, empresa)

    def test_completa_carga_la_zona_real_con_tres_vuelos_georreferenciados(self):
        call_command("cargar_demo", "--completa", stdout=StringIO())
        concesion = Concesion.objects.get()
        self.assertEqual(concesion.nombre, "Zona de estudio (imágenes reales Sentinel-2)")
        imagenes = list(Imagen.objects.order_by("vuelo__fecha_vuelo"))
        self.assertEqual([i.vuelo.fecha_vuelo.year for i in imagenes], [2022, 2023, 2024])
        for imagen in imagenes:
            with self.subTest(imagen.vuelo.fecha_vuelo):
                self.assertEqual(imagen.fuente, Imagen.Fuente.SATELITE)
                self.assertTrue(imagen.archivo.name.endswith(".png"))  # el navegador no muestra GeoTIFF
                self.assertAlmostEqual(imagen.oeste, OESTE, places=3)
                self.assertAlmostEqual(imagen.este, ESTE, places=3)
                self.assertAlmostEqual(imagen.norte, NORTE, places=3)
                self.assertAlmostEqual(imagen.sur, SUR, places=3)
                self.assertAlmostEqual(imagen.resolucion_m, 10, delta=1)
        # la concesión queda dentro de las imágenes, para que el análisis la cubra entera
        caja = concesion.caja
        self.assertTrue(OESTE < caja["oeste"] < caja["este"] < ESTE and SUR < caja["sur"] < caja["norte"] < NORTE)

    def test_analizar_compara_2022_con_2023_y_encuentra_perdida_real(self):
        call_command("cargar_demo", "--analizar", stdout=StringIO())
        analisis = Analisis.objects.get()
        self.assertEqual((analisis.imagen_antes.vuelo.fecha_vuelo.year, analisis.imagen_despues.vuelo.fecha_vuelo.year),
                         (2022, 2023))
        self.assertGreater(analisis.alertas.count(), 10)
        self.assertGreater(analisis.area_perdida_ha, 30)
        self.assertLess(analisis.cobertura_despues_pct, analisis.cobertura_antes_pct)
        self.assertFalse(analisis.alertas.exclude(estado=Alerta.Estado.PENDIENTE).exists())

    def test_es_repetible(self):
        call_command("cargar_demo", "--completa", stdout=StringIO())
        call_command("cargar_demo", "--completa", stdout=StringIO())
        self.assertEqual(Concesion.objects.count(), 1)
        self.assertEqual(Imagen.objects.count(), 3)


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class PrepararExposicionTests(TestCase):
    """preparar_exposicion deja la demo en su punto de partida, cuantas veces haga falta."""

    NOMBRE = "Zona de estudio (imágenes reales Sentinel-2)"

    def preparar(self):
        salida = StringIO()
        with self.captureOnCommitCallbacks(execute=True):
            call_command("preparar_exposicion", stdout=salida)
        return salida.getvalue()

    def comprobar_punto_de_partida(self):
        concesion = Concesion.objects.get(nombre=self.NOMBRE)
        self.assertGreaterEqual(len(concesion.limite), 5)
        self.assertEqual(list(concesion.vuelos.order_by("fecha_vuelo").values_list("fecha_vuelo", flat=True)),
                         [date(2022, 8, 24), date(2023, 8, 29)])
        for vuelo in concesion.vuelos.all():
            self.assertTrue(Path(vuelo.imagenes.get().archivo.path).exists())
        self.assertFalse(concesion.analisis.exists())
        self.assertFalse(concesion.alertas.exists())
        return concesion

    def hacer_la_demo(self, concesion):
        """Analiza por la web y confirma una alerta, como en la exposición."""
        antes, despues = Imagen.objects.filter(vuelo__concesion=concesion).order_by("vuelo__fecha_vuelo")
        self.client.force_login(Usuario.objects.get(username="tecnico"))
        self.client.post(reverse("analisis:nuevo"), {
            "concesion": concesion.pk, "imagen_antes": antes.pk, "imagen_despues": despues.pk})
        alerta = Alerta.objects.filter(concesion=concesion).order_by("-area_m2").first()
        self.client.force_login(Usuario.objects.get(username="analista"))
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("alertas:detalle", args=[alerta.pk]), {"decision": "confirmar"})
        return alerta

    def test_desde_una_base_vacia_deja_todo_listo(self):
        self.preparar()
        self.assertEqual(set(Usuario.objects.values_list("username", flat=True)),
                         {"admin", "analista", "tecnico", "cliente"})
        concesion = self.comprobar_punto_de_partida()
        self.assertEqual(Usuario.objects.get(username="cliente").concesionaria, concesion.concesionaria)

    def test_despues_de_la_demo_vuelve_al_punto_de_partida_y_borra_sus_archivos(self):
        self.preparar()
        anterior = Concesion.objects.get()
        self.hacer_la_demo(anterior)
        self.assertTrue(Aviso.objects.exists())
        archivos = [Path(i.archivo.path) for i in Imagen.objects.all()]
        archivos.append(Path(Analisis.objects.get().imagen_resultado.path))
        self.preparar()
        self.comprobar_punto_de_partida()
        self.assertFalse(Aviso.objects.exists())
        self.assertFalse(Concesion.objects.filter(pk=anterior.pk).exists())
        self.assertEqual([a for a in archivos if a.exists()], [])

    def test_no_cambia_contrasenas_ni_cierra_sesiones(self):
        self.preparar()
        # Incluso si el admin usa la clave de la demo: cargar_demo se la cambiaría; este comando, no.
        admin = Usuario.objects.get(username="admin")
        admin.set_password("demo1234")
        admin.save()
        cliente = Usuario.objects.get(username="cliente")
        cliente.set_password("otra-clave-mia")
        cliente.save()
        claves = dict(Usuario.objects.values_list("username", "password"))
        self.client.force_login(admin)
        salida = self.preparar()
        self.assertEqual(dict(Usuario.objects.values_list("username", "password")), claves)
        self.assertEqual(self.client.get(reverse("inicio")).status_code, 200)
        self.assertNotIn("generada", salida)

    def test_reemplaza_la_concesion_registrada_a_mano_con_otro_codigo(self):
        self.preparar()
        Concesion.objects.update(codigo_contrato="ESCRITO-A-MANO")
        self.preparar()
        self.comprobar_punto_de_partida()

    def test_no_toca_otras_concesiones(self):
        call_command("cargar_demo", "--sintetica", "--analizar", stdout=StringIO())
        otra = Concesion.objects.get()
        antes = (Vuelo.objects.count(), Analisis.objects.count(), Alerta.objects.count())
        self.preparar()
        self.preparar()
        self.assertEqual((otra.vuelos.count(), otra.analisis.count(), otra.alertas.count()), antes)

    def test_si_algo_falla_conserva_la_demo_anterior(self):
        self.preparar()
        anterior = Concesion.objects.get()
        fallo = mock.patch("concesiones.management.commands.cargar_demo.convertir_a_png", side_effect=OSError("disco"))
        with fallo, self.assertRaises(OSError):
            self.preparar()
        self.assertEqual(self.comprobar_punto_de_partida(), anterior)

    @override_settings(DEMO_HABILITADA=False)
    def test_en_produccion_se_niega(self):
        with self.assertRaisesMessage(CommandError, "solo se prepara en desarrollo"):
            self.preparar()

    def test_el_sistema_se_presenta_como_sylvara(self):
        self.preparar()
        concesion = Concesion.objects.get()
        anonimo = [reverse("login"), reverse("sin_conexion"), reverse("manifest")]
        for url in anonimo:
            with self.subTest(url):
                self.assertContains(self.client.get(url), "Sylvara")
                self.assertNotContains(self.client.get(url), "Ojo de Dios")
        self.hacer_la_demo(concesion)
        correo = mail.outbox[0]
        for texto in (correo.subject, correo.body, correo.from_email):
            self.assertIn("Sylvara", texto)
            self.assertNotIn("Ojo de Dios", texto)
        self.client.force_login(Usuario.objects.get(username="admin"))
        for url in (reverse("inicio"), reverse("admin:index")):
            with self.subTest(url):
                self.assertContains(self.client.get(url), "Sylvara")
                self.assertNotContains(self.client.get(url), "Ojo de Dios")
        with mock.patch("reportlab.rl_config.pageCompression", 0):
            for formato in ("resumen", "tecnico"):
                with self.subTest(formato):
                    pdf = self.client.get(reverse("concesiones:reporte", args=[concesion.pk]), {"formato": formato}).content
                    self.assertIn(b"Sylvara", pdf)
                    self.assertNotIn(b"Ojo de Dios", pdf)
        excel = self.client.get(reverse("alertas:historial"), {"formato": "excel"}).content
        self.assertEqual(load_workbook(BytesIO(excel)).properties.creator, "Sylvara")
