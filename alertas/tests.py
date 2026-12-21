import shutil
import tempfile
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from concesiones.models import Concesionaria
from cuentas.models import Usuario

from .models import Alerta, Aviso

MEDIA_TEMPORAL = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class FlujoAlertasTests(TestCase):
    """Recorre el caso de uso CU-01 con los datos de demostracion."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", "--analizar", stdout=StringIO())

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAL, ignore_errors=True)

    def entrar(self, usuario):
        self.client.force_login(Usuario.objects.get(username=usuario))

    def test_el_analisis_crea_alertas_pendientes(self):
        self.assertTrue(Alerta.objects.exists())
        self.assertFalse(Alerta.objects.exclude(estado=Alerta.Estado.PENDIENTE).exists())

    def test_el_cliente_de_la_demo_tiene_correo_para_ver_el_aviso_en_la_consola(self):
        cliente = Usuario.objects.get(username="cliente")
        cliente.email = ""
        cliente.save()
        call_command("cargar_demo", "--sintetica", stdout=StringIO())  # una base de demo anterior a RF-08 se completa
        self.assertTrue(Usuario.objects.get(username="cliente").email.endswith(".example"))

    def test_concesionario_no_ve_alertas_sin_confirmar(self):
        alerta = Alerta.objects.first()
        self.entrar("cliente")
        self.assertEqual(self.client.get(reverse("alertas:detalle", args=[alerta.pk])).status_code, 404)

    def test_analista_confirma_y_el_concesionario_la_ve(self):
        alerta = Alerta.objects.first()
        self.entrar("analista")
        self.client.post(reverse("alertas:detalle", args=[alerta.pk]), {"decision": "confirmar"})
        alerta.refresh_from_db()
        self.assertEqual(alerta.estado, Alerta.Estado.CONFIRMADA)
        self.assertEqual(alerta.revisado_por.username, "analista")

        self.entrar("cliente")
        self.assertEqual(self.client.get(reverse("alertas:detalle", args=[alerta.pk])).status_code, 200)

    def test_descartada_no_llega_al_concesionario(self):
        alerta = Alerta.objects.first()
        self.entrar("analista")
        self.client.post(reverse("alertas:detalle", args=[alerta.pk]), {"decision": "descartar"})
        self.entrar("cliente")
        respuesta = self.client.get(reverse("alertas:historial"))
        self.assertNotIn(alerta, respuesta.context["alertas"])

    def test_concesionario_no_puede_revisar(self):
        alerta = Alerta.objects.first()
        alerta.revisar(Usuario.objects.get(username="analista"), True)
        self.entrar("cliente")
        r = self.client.post(reverse("alertas:detalle", args=[alerta.pk]), {"decision": "descartar"})
        self.assertEqual(r.status_code, 403)

    def test_permisos_por_rol(self):
        self.entrar("cliente")
        self.assertEqual(self.client.get(reverse("vuelos:nuevo")).status_code, 403)
        self.assertEqual(self.client.get(reverse("analisis:nuevo")).status_code, 403)
        self.entrar("tecnico")
        self.assertEqual(self.client.get(reverse("vuelos:nuevo")).status_code, 200)
        self.assertEqual(self.client.get(reverse("concesiones:nueva")).status_code, 403)

    def test_comparador_recorta_las_dos_fechas_al_mismo_tamano(self):
        from django.core.files.storage import default_storage
        from PIL import Image

        from analisis.comparador import preparar_comparacion
        from analisis.models import Analisis

        analisis = Analisis.objects.first()
        comp = preparar_comparacion(analisis, Alerta.objects.filter(analisis=analisis))
        self.assertIsNotNone(comp)
        tamanos = set()
        for clave in ("antes", "despues"):
            nombre = f"analisis/comparar/{analisis.pk}_{clave}.jpg"
            with default_storage.open(nombre) as f:
                tamanos.add(Image.open(f).size)
        self.assertEqual(tamanos, {(comp["ancho"], comp["alto"])})
        self.assertEqual(len(comp["alertas"]), Alerta.objects.filter(analisis=analisis).count())

    def test_paginas_muestran_el_comparador(self):
        from analisis.models import Analisis
        analisis = Analisis.objects.first()
        self.entrar("analista")
        self.assertContains(self.client.get(reverse("analisis:detalle", args=[analisis.pk])), "data-comparador")
        self.assertContains(self.client.get(reverse("concesiones:detalle", args=[analisis.concesion_id])), "data-comparador")

    def test_panel_del_negocio(self):
        from cuentas.negocio import resumen_negocio
        r = resumen_negocio()
        self.assertEqual(r["n_clientes"], len(r["clientes"]))
        self.assertEqual(r["mrr"], sum(f["mensual"] for f in r["clientes"]))
        self.assertEqual(r["anual"], r["mrr"] * 12)
        admin = Usuario.objects.create_superuser("jefe", "jefe@example.com", "x")
        self.client.force_login(admin)
        respuesta = self.client.get(reverse("negocio"))
        self.assertContains(respuesta, "Panel del negocio")
        self.assertContains(respuesta, "Ingresos por plan")
        self.assertContains(self.client.get(reverse("admin:index")), "Volver al sistema")
        for url in ("alertas_alerta", "analisis_analisis", "concesiones_concesionaria",
                    "concesiones_concesion", "vuelos_vuelo", "cuentas_usuario"):
            self.assertEqual(self.client.get(reverse(f"admin:{url}_changelist")).status_code, 200, url)

    def test_solo_el_administrador_ve_el_negocio(self):
        for usuario in ("analista", "tecnico", "cliente"):
            self.entrar(usuario)
            self.assertEqual(self.client.get(reverse("negocio")).status_code, 403, usuario)

    def test_reporte_pdf_de_la_concesion(self):
        from analisis.models import Analisis
        analisis = Analisis.objects.first()
        alerta = Alerta.objects.filter(analisis=analisis).first()
        self.entrar("analista")
        self.client.post(reverse("alertas:detalle", args=[alerta.pk]), {"decision": "confirmar"})

        self.entrar("cliente")
        for formato in ("resumen", "tecnico"):
            respuesta = self.client.get(reverse("concesiones:reporte", args=[analisis.concesion_id]), {"formato": formato})
            self.assertEqual(respuesta.status_code, 200, formato)
            self.assertEqual(respuesta["Content-Type"], "application/pdf")
            self.assertTrue(respuesta.content.startswith(b"%PDF"))

    def preparar_informe_satelital(self, descripcion_fuente=""):
        from analisis.models import Analisis
        from concesiones.reporte_datos import preparar_informe
        analisis = Analisis.objects.first()
        Alerta.objects.filter(analisis=analisis).first().revisar(Usuario.objects.get(username="analista"), confirmar=True)
        imagen = analisis.imagen_despues
        imagen.fuente = imagen.Fuente.SATELITE
        imagen.save()
        imagen.vuelo.dron = descripcion_fuente
        imagen.vuelo.save()
        return imagen, dict(preparar_informe(analisis.concesion, Usuario.objects.get(username="analista")).metodologia)

    def test_el_informe_declara_la_resolucion_real_de_la_imagen(self):
        # M8: antes decía "Sentinel-2 L2A, 10 m por píxel" para cualquier imagen satelital.
        from analisis.detector import Limites
        imagen, metodo = self.preparar_informe_satelital()
        resolucion = Limites(imagen.norte, imagen.sur, imagen.este, imagen.oeste).ancho_m / imagen.ancho_px
        self.assertIn(f"{resolucion:.1f}".replace(".", ",") + " m por píxel", metodo["Resolución"])
        self.assertNotIn("Sentinel", metodo["Fuente de imágenes"])

    def test_el_informe_nombra_la_fuente_registrada_en_el_vuelo(self):
        _, metodo = self.preparar_informe_satelital("Sentinel-2 L2A")
        self.assertIn("Sentinel-2 L2A", metodo["Fuente de imágenes"])

    def test_el_pdf_trata_como_texto_lo_que_escriben_los_usuarios(self):
        # ReportLab interpreta marcado: un "<" suelto rompía el PDF y un <img> haría que el
        # servidor pidiera una URL ajena. Todo campo de formulario debe llegar como texto.
        from analisis.models import Analisis
        analisis = Analisis.objects.first()
        Alerta.objects.filter(analisis=analisis).first().revisar(Usuario.objects.get(username="analista"), confirmar=True)
        malicioso = "<img src='http://127.0.0.1:9/x'/><b>a&b"  # cabe en los campos de 50 caracteres
        concesion = analisis.concesion
        concesion.nombre = concesion.codigo_contrato = concesion.sector = malicioso
        concesion.save()
        concesion.concesionaria.razon_social = malicioso
        concesion.concesionaria.save()
        vuelo = analisis.imagen_despues.vuelo
        vuelo.dron = malicioso
        vuelo.save()
        Usuario.objects.filter(username="analista").update(first_name=malicioso)
        self.entrar("cliente")
        for formato in ("resumen", "tecnico"):
            respuesta = self.client.get(reverse("concesiones:reporte", args=[concesion.pk]), {"formato": formato})
            self.assertEqual(respuesta.status_code, 200, formato)
            self.assertTrue(respuesta.content.startswith(b"%PDF"), formato)

    def test_no_se_repite_un_analisis_de_las_mismas_fechas(self):
        from analisis.forms import AnalisisForm
        from analisis.models import Analisis
        previo = Analisis.objects.first()
        form = AnalisisForm({"imagen_antes": previo.imagen_antes_id, "imagen_despues": previo.imagen_despues_id},
                            concesion=previo.concesion)
        self.assertFalse(form.is_valid())
        self.assertIn(f"Análisis #{previo.pk}", str(form.errors))

    def test_preparar_demo_borra_lo_de_prueba(self):
        from concesiones.models import Concesion
        call_command("preparar_demo", stdout=StringIO())  # vista previa: no cambia nada
        self.assertTrue(Concesion.objects.filter(codigo_contrato="17-TAM/C-ECO-DEMO-01").exists())
        from unittest import mock
        # Los archivos en disco no vuelven atras entre pruebas: aqui no se borran de verdad.
        with mock.patch("concesiones.management.commands.preparar_demo.default_storage.delete"):
            call_command("preparar_demo", "--confirmar", stdout=StringIO())
        self.assertFalse(Concesion.objects.filter(codigo_contrato="17-TAM/C-ECO-DEMO-01").exists())
        self.assertFalse(Usuario.objects.filter(username="cliente", is_active=True).exists())

    def test_preparar_demo_usa_un_nombre_claramente_ficticio(self):
        # El repositorio es público: el código no debe llevar el nombre de una persona real.
        Usuario.objects.create_user("josee", password="x", rol=Usuario.Rol.ANALISTA)
        salida = StringIO()
        from unittest import mock
        with mock.patch("concesiones.management.commands.preparar_demo.default_storage.delete"):
            call_command("preparar_demo", "--confirmar", stdout=salida)
        self.assertEqual(Usuario.objects.get(username="josee").get_full_name(), "Usuario Ficticio De Ejemplo")
        self.assertIn("Usuario Ficticio De Ejemplo", salida.getvalue())

    def test_app_instalable(self):
        manifest = self.client.get(reverse("manifest")).json()
        self.assertEqual(manifest["display"], "standalone")
        self.assertTrue(any(i["sizes"] == "512x512" for i in manifest["icons"]))
        sw = self.client.get(reverse("service_worker"))
        self.assertEqual(sw["Content-Type"], "application/javascript")
        self.assertEqual(self.client.get(reverse("sin_conexion")).status_code, 200)


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class HistorialDeRevisionTests(TestCase):
    """M4: cada decisión del analista queda registrada, no se pisa y se puede corregir dejando rastro."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", "--analizar", stdout=StringIO())

    def setUp(self):
        self.analista = Usuario.objects.get(username="analista")
        self.alerta = Alerta.objects.first()

    def test_cada_decision_queda_en_el_historial(self):
        self.alerta.revisar(self.analista, confirmar=True, comentario="Claro nuevo visible")
        revision = self.alerta.revisiones.get()
        self.assertEqual((revision.estado_nuevo, revision.revisado_por, revision.comentario),
                         (Alerta.Estado.CONFIRMADA, self.analista, "Claro nuevo visible"))
        self.assertEqual(revision.estado_anterior, Alerta.Estado.PENDIENTE)

    def test_dos_analistas_no_pueden_decidir_la_misma_alerta_a_la_vez(self):
        from alertas.models import AlertaYaRevisada
        copia_de_otro_analista = Alerta.objects.get(pk=self.alerta.pk)  # abrió la página antes
        self.alerta.revisar(self.analista, confirmar=True)
        with self.assertRaises(AlertaYaRevisada):
            copia_de_otro_analista.revisar(self.analista, confirmar=False)
        self.alerta.refresh_from_db()
        self.assertEqual(self.alerta.estado, Alerta.Estado.CONFIRMADA)
        self.assertEqual(self.alerta.revisiones.count(), 1)

    def test_corregir_exige_un_comentario(self):
        self.alerta.revisar(self.analista, confirmar=True)
        self.client.force_login(self.analista)
        self.client.post(reverse("alertas:detalle", args=[self.alerta.pk]), {"accion": "corregir", "comentario": " ",
                                                                          "estado_visto": "confirmada"})
        self.alerta.refresh_from_db()
        self.assertEqual(self.alerta.estado, Alerta.Estado.CONFIRMADA)

    def test_una_correccion_cambia_el_estado_y_conserva_la_decision_anterior(self):
        self.alerta.revisar(self.analista, confirmar=True)
        self.client.force_login(self.analista)
        self.client.post(reverse("alertas:detalle", args=[self.alerta.pk]),
                         {"accion": "corregir", "comentario": "Era la sombra de una nube", "estado_visto": "confirmada"})
        self.alerta.refresh_from_db()
        self.assertEqual(self.alerta.estado, Alerta.Estado.DESCARTADA)
        self.assertEqual(list(self.alerta.revisiones.order_by("fecha").values_list("estado_nuevo", flat=True)),
                         [Alerta.Estado.CONFIRMADA, Alerta.Estado.DESCARTADA])

    def test_una_correccion_sobre_un_estado_que_ya_cambio_se_rechaza(self):
        from alertas.models import AlertaYaRevisada
        self.alerta.revisar(self.analista, confirmar=True)
        self.alerta.corregir(self.analista, "Primera corrección", estado_visto=Alerta.Estado.CONFIRMADA)
        with self.assertRaises(AlertaYaRevisada):  # el segundo analista vio "confirmada", que ya no es cierto
            self.alerta.corregir(self.analista, "Segunda corrección", estado_visto=Alerta.Estado.CONFIRMADA)
        self.assertEqual(self.alerta.revisiones.count(), 2)

    def test_el_tecnico_no_puede_corregir(self):
        self.alerta.revisar(self.analista, confirmar=True)
        self.client.force_login(Usuario.objects.get(username="tecnico"))
        r = self.client.post(reverse("alertas:detalle", args=[self.alerta.pk]),
                             {"accion": "corregir", "comentario": "x"})
        self.assertEqual(r.status_code, 403)

    def test_el_historial_se_muestra_al_personal_y_no_al_cliente(self):
        self.alerta.revisar(self.analista, confirmar=True)
        url = reverse("alertas:detalle", args=[self.alerta.pk])
        self.client.force_login(self.analista)
        self.assertContains(self.client.get(url), "Historial de revisión")
        self.client.force_login(Usuario.objects.get(username="cliente"))
        self.assertNotContains(self.client.get(url), "Historial de revisión")

    def test_el_admin_no_puede_cambiar_la_decision_sin_dejar_rastro(self):
        from django.contrib import admin as admin_site
        from django.test import RequestFactory
        modelo_admin = admin_site.site._registry[Alerta]
        request = RequestFactory().get("/")
        request.user = Usuario.objects.create_superuser("jefe2", "", "x")
        campos = modelo_admin.get_readonly_fields(request, self.alerta)
        for campo in ("estado", "revisado_por", "fecha_revision", "comentario"):
            self.assertIn(campo, campos)


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class RetoquesDeInterfazTests(TestCase):
    """Etapa 4: lo que la interfaz dice tiene que ser cierto y útil."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", "--analizar", stdout=StringIO())

    def entrar(self, usuario):
        self.client.force_login(Usuario.objects.get(username=usuario))

    def test_el_cliente_ve_cuando_fue_el_ultimo_analisis(self):
        from analisis.models import Analisis
        analisis = Analisis.objects.get()
        self.entrar("cliente")
        r = self.client.get(reverse("inicio"))
        self.assertContains(r, "Último análisis")
        self.assertContains(r, f"{analisis.imagen_despues.vuelo.fecha_vuelo:%d/%m/%Y}")

    def test_el_cliente_sabe_que_el_ultimo_analisis_sigue_en_revision(self):
        # Con alertas pendientes no se le puede decir "sin alertas": el analista aún no decidió.
        self.entrar("cliente")
        r = self.client.get(reverse("inicio"))
        self.assertContains(r, "en revisión")
        self.assertNotContains(r, "Sin alertas en lo analizado")
        self.assertNotContains(r, "zonas en revisión")  # RF-003: ni siquiera cuántas

    def test_el_cliente_sin_analisis_sabe_que_aun_no_se_analizo(self):
        from concesiones.models import Concesion, Concesionaria
        empresa = Concesionaria.objects.create(ruc="20999999991", razon_social="Nueva")
        Usuario.objects.create_user("nuevo", password="x", rol=Usuario.Rol.CONCESIONARIO, concesionaria=empresa)
        Concesion.objects.create(concesionaria=empresa, nombre="Recién registrada", codigo_contrato="N-1",
                                 limite=[[-69.30, -12.80], [-69.29, -12.80], [-69.29, -12.81]])
        self.entrar("nuevo")
        r = self.client.get(reverse("inicio"))
        self.assertContains(r, "Todavía no se analizó ninguna imagen")
        self.assertNotContains(r, "Sin alertas por ahora")

    def test_los_botones_antes_despues_muestran_la_fecha_completa(self):
        alerta = Alerta.objects.first()
        self.entrar("analista")
        r = self.client.get(reverse("alertas:detalle", args=[alerta.pk]))
        self.assertContains(r, f"Ver antes ({alerta.analisis.imagen_antes.vuelo.fecha_vuelo:%d/%m/%Y})")
        self.assertContains(r, f"Ver después ({alerta.analisis.imagen_despues.vuelo.fecha_vuelo:%d/%m/%Y})")

    def test_la_interfaz_promete_solo_el_aviso_que_existe(self):
        # A4 y RF-08: al confirmar se avisa en el sistema y por correo; al descartar, a nadie.
        alerta = Alerta.objects.first()
        self.entrar("analista")
        r = self.client.get(reverse("alertas:detalle", args=[alerta.pk]))
        self.assertContains(r, "se le avisa dentro del sistema y por correo")
        r = self.client.post(reverse("alertas:detalle", args=[alerta.pk]), {"decision": "descartar"}, follow=True)
        self.assertContains(r, "el concesionario no la verá")

    def test_con_sesion_iniciada_el_login_lleva_al_inicio(self):
        self.entrar("analista")
        self.assertRedirects(self.client.get(reverse("login")), reverse("inicio"))

    def test_con_sesion_iniciada_el_login_ignora_next(self):
        # Si redirigiera a "next", otro sitio sabría si su visitante tiene sesión aquí con
        # <img src=".../login/?next=/static/icono.png"> (advertencia de la documentación de Django).
        self.entrar("analista")
        r = self.client.get(reverse("login"), {"next": "/static/img/icono-192.png"})
        self.assertRedirects(r, reverse("inicio"))


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class AvisosAlConcesionarioTests(TestCase):
    """RF-08: al confirmar una alerta, el concesionario recibe un aviso en el sistema y un correo."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", "--analizar", stdout=StringIO())
        cls.cliente = Usuario.objects.get(username="cliente")
        cls.cliente.email = "carla@ejemplo.test"
        cls.cliente.save()
        otra = Concesionaria.objects.create(ruc="20999999999", razon_social="Otra empresa")
        cls.ajeno = Usuario.objects.create_user("ajeno", email="ajeno@ejemplo.test", password="x",
                                                rol=Usuario.Rol.CONCESIONARIO, concesionaria=otra)

    def setUp(self):
        self.alerta = Alerta.objects.filter(estado=Alerta.Estado.PENDIENTE).order_by("-area_m2").first()

    def decidir(self, decision):
        self.client.force_login(Usuario.objects.get(username="analista"))
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("alertas:detalle", args=[self.alerta.pk]), {"decision": decision})

    def test_confirmar_deja_un_aviso_sin_leer_al_cliente(self):
        self.decidir("confirmar")
        self.client.force_login(self.cliente)
        r = self.client.get(reverse("inicio"))
        self.assertEqual(r.context["avisos_sin_leer"], 1)
        self.assertContains(r, "alerta nueva")
        self.assertContains(self.client.get(reverse("alertas:avisos")), reverse("alertas:detalle", args=[self.alerta.pk]))

    def test_confirmar_envia_un_correo_solo_al_cliente_de_esa_concesion(self):
        self.decidir("confirmar")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["carla@ejemplo.test"])
        self.assertIn(self.alerta.concesion.nombre, mail.outbox[0].subject)
        cuerpo = mail.outbox[0].body
        self.assertIn(f"{self.alerta.area_ha:.2f} ha".replace(".", ","), cuerpo)  # coma decimal, como en la app
        self.assertIn(f"«{self.alerta.concesion.nombre}»", cuerpo)
        self.assertNotIn("concesión Concesión", cuerpo)

    def test_descartar_no_avisa_a_nadie(self):
        self.decidir("descartar")
        self.assertFalse(Aviso.objects.exists())
        self.assertEqual(mail.outbox, [])

    def test_abrir_la_alerta_marca_el_aviso_como_leido(self):
        self.decidir("confirmar")
        self.client.force_login(self.cliente)
        self.client.get(reverse("alertas:detalle", args=[self.alerta.pk]))
        self.assertEqual(self.client.get(reverse("inicio")).context["avisos_sin_leer"], 0)

    def test_marcar_todos_como_leidos(self):
        self.decidir("confirmar")
        self.client.force_login(self.cliente)
        self.client.post(reverse("alertas:avisos"))
        self.assertFalse(Aviso.objects.filter(usuario=self.cliente, leido__isnull=True).exists())

    def test_otra_concesionaria_no_recibe_ni_ve_el_aviso(self):
        self.decidir("confirmar")
        self.client.force_login(self.ajeno)
        self.assertEqual(self.client.get(reverse("inicio")).context["avisos_sin_leer"], 0)
        self.assertNotContains(self.client.get(reverse("alertas:avisos")),
                               reverse("alertas:detalle", args=[self.alerta.pk]))
        self.client.post(reverse("alertas:avisos"))  # marcar "todos" no toca los avisos de otros
        self.assertTrue(Aviso.objects.filter(usuario=self.cliente, leido__isnull=True).exists())

    def test_cada_usuario_de_la_empresa_tiene_su_propio_aviso(self):
        colega = Usuario.objects.create_user("colega", password="x", rol=Usuario.Rol.CONCESIONARIO,
                                             concesionaria=self.cliente.concesionaria)
        self.decidir("confirmar")
        self.client.force_login(colega)
        self.client.get(reverse("alertas:detalle", args=[self.alerta.pk]))  # el colega la lee
        self.assertEqual(len(self.client.get(reverse("alertas:avisos")).context["avisos"]), 1)
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("inicio")).context["avisos_sin_leer"], 1)  # el cliente, no

    def test_si_se_corrige_a_descartada_el_aviso_desaparece(self):
        self.decidir("confirmar")
        self.alerta.refresh_from_db()
        self.alerta.corregir(Usuario.objects.get(username="analista"), "Era sombra de nube",
                             estado_visto=Alerta.Estado.CONFIRMADA)
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("inicio")).context["avisos_sin_leer"], 0)
        self.assertNotContains(self.client.get(reverse("alertas:avisos")),
                               reverse("alertas:detalle", args=[self.alerta.pk]))

    def test_un_correo_que_falla_no_impide_confirmar(self):
        with override_settings(EMAIL_BACKEND="alertas.tests.BackendQueFalla"), \
                self.assertLogs("alertas.avisos", "ERROR") as registro:
            self.decidir("confirmar")
        self.assertIn(f"alerta {self.alerta.pk}", registro.output[0])
        self.alerta.refresh_from_db()
        self.assertEqual(self.alerta.estado, Alerta.Estado.CONFIRMADA)
        self.assertTrue(Aviso.objects.filter(usuario=self.cliente).exists())


class BackendQueFalla:
    def __init__(self, *args, **kwargs):
        pass

    def send_messages(self, mensajes):
        raise ConnectionRefusedError("servidor de correo caído")



@override_settings(MEDIA_ROOT=MEDIA_TEMPORAL, DEMO_HABILITADA=True)
class RedisenoDeInterfazTests(TestCase):
    """Punto 7: menú con la sección correcta, panel de detecciones filtrable y estados vacíos útiles."""

    @classmethod
    def setUpTestData(cls):
        call_command("cargar_demo", "--sintetica", "--analizar", stdout=StringIO())

    def entrar(self, usuario):
        self.client.force_login(Usuario.objects.get(username=usuario))

    def enlace_del_menu(self, respuesta, url):
        import re
        html = respuesta.content.decode()
        nav = html[html.index("<nav"):html.index("</nav>")]
        return re.search(rf'<a [^>]*href="{re.escape(url)}"[^>]*>', nav).group(0)

    def test_en_avisos_se_resalta_avisos_y_no_alertas(self):
        self.entrar("cliente")
        r = self.client.get(reverse("alertas:avisos"))
        self.assertIn('aria-current="page"', self.enlace_del_menu(r, reverse("alertas:avisos")))
        self.assertNotIn('aria-current="page"', self.enlace_del_menu(r, reverse("alertas:historial")))

    def test_en_el_historial_se_resalta_alertas(self):
        self.entrar("analista")
        r = self.client.get(reverse("alertas:historial"))
        self.assertIn('aria-current="page"', self.enlace_del_menu(r, reverse("alertas:historial")))

    def test_el_panel_de_detecciones_se_filtra_por_gravedad_con_conteos(self):
        from analisis.models import Analisis
        analisis = Analisis.objects.get()
        self.entrar("tecnico")
        r = self.client.get(reverse("analisis:detalle", args=[analisis.pk]))
        for gravedad in ("alta", "media", "baja"):
            n = analisis.alertas.filter(gravedad=gravedad).count()
            self.assertContains(r, f'data-filtro="{gravedad}"')
            self.assertContains(r, f'data-gravedad="{gravedad}"', count=n)
            self.assertContains(r, f'<span class="cuenta">{n}</span>', html=False)

    def test_cada_deteccion_es_un_enlace_que_se_alcanza_con_el_teclado(self):
        from analisis.models import Analisis
        analisis = Analisis.objects.get()
        self.entrar("tecnico")
        r = self.client.get(reverse("analisis:detalle", args=[analisis.pk]))
        for alerta in analisis.alertas.all():
            self.assertContains(r, f'href="{reverse("alertas:detalle", args=[alerta.pk])}"')

    def test_historial_vacio_por_filtros_ofrece_quitarlos(self):
        self.entrar("analista")
        r = self.client.get(reverse("alertas:historial"), {"estado": "confirmada"})
        self.assertContains(r, "Ninguna alerta coincide con estos filtros")
        self.assertContains(r, f'href="{reverse("alertas:historial")}"')

    def test_historial_sin_alertas_le_dice_al_tecnico_que_hacer(self):
        Alerta.objects.all().delete()
        self.entrar("tecnico")
        r = self.client.get(reverse("alertas:historial"))
        self.assertContains(r, "Todavía no hay alertas")
        self.assertContains(r, f'href="{reverse("analisis:nuevo")}"')

    def test_lista_de_vuelos_vacia_lleva_a_registrar_el_primero(self):
        from analisis.models import Analisis
        from vuelos.models import Imagen, Vuelo
        Alerta.objects.all().delete()
        Analisis.objects.all().delete()
        Imagen.objects.all().delete()
        Vuelo.objects.all().delete()
        self.entrar("tecnico")
        r = self.client.get(reverse("vuelos:lista"))
        self.assertContains(r, "Registra el primer vuelo")
        self.assertContains(r, f'href="{reverse("vuelos:nuevo")}"')
