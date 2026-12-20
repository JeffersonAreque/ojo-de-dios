"""RF-08: correo al concesionario cuando el analista confirma una alerta de su concesión."""
import logging

from django.core.mail import EmailMessage, get_connection

log = logging.getLogger(__name__)


def enviar_aviso_por_correo(alerta, correos):
    """Un correo por destinatario, para no mostrar unas direcciones a otras.

    Se llama después de guardar la confirmación. Si el servidor de correo falla, la alerta ya está
    confirmada y el aviso dentro del sistema ya existe: solo se registra el error.
    """
    asunto = f"Ojo de Dios: alerta confirmada en {alerta.concesion.nombre}"
    hectareas = f"{alerta.area_ha:.2f}".replace(".", ",")  # coma decimal, como en la app y en el Excel
    cuerpo = (
        "Hola:\n\n"
        f"El equipo de análisis de Ojo de Dios confirmó una pérdida de bosque en «{alerta.concesion.nombre}».\n\n"
        f"- Tipo de cambio: {alerta.get_tipo_cambio_display()}\n"
        f"- Gravedad: {alerta.get_gravedad_display()}\n"
        f"- Área: {hectareas} ha\n"
        f"- Fecha de detección: {alerta.fecha_deteccion:%d/%m/%Y}\n"
        f"- Ubicación: {alerta.latitud:.5f}, {alerta.longitud:.5f} ({alerta.ubicacion_texto})\n\n"
        "Entre a Ojo de Dios y abra «Avisos» para ver las imágenes de antes y después y descargar el reporte.\n\n"
        "Este es un mensaje automático.\n"
    )
    try:
        get_connection().send_messages([EmailMessage(asunto, cuerpo, to=[c]) for c in correos])
    except OSError:  # incluye smtplib.SMTPException y los errores de conexión
        log.exception("No se pudo enviar el correo de la alerta %s", alerta.pk)
