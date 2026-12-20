"""Crea el historial de las alertas que ya estaban revisadas antes de que existiera RevisionAlerta.

Solo agrega filas (no cambia ni borra nada). La reversa borra exactamente las filas
que esta migracion creo, reconocibles porque reproducen la unica decision conocida.
"""
from django.db import migrations
from django.utils import timezone


def crear_historial(apps, schema_editor):
    Alerta = apps.get_model("alertas", "Alerta")
    RevisionAlerta = apps.get_model("alertas", "RevisionAlerta")
    revisadas = Alerta.objects.exclude(estado="pendiente").exclude(revisado_por=None).filter(revisiones=None)
    RevisionAlerta.objects.bulk_create([
        RevisionAlerta(alerta=a, estado_anterior="pendiente", estado_nuevo=a.estado, revisado_por_id=a.revisado_por_id,
                       comentario=a.comentario, fecha=a.fecha_revision or timezone.now())
        for a in revisadas
    ])


def borrar_historial(apps, schema_editor):
    RevisionAlerta = apps.get_model("alertas", "RevisionAlerta")
    # Alertas con una sola revision desde "pendiente": las que creo esta migracion.
    for r in RevisionAlerta.objects.filter(estado_anterior="pendiente"):
        if r.alerta.revisiones.count() == 1:
            r.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("alertas", "0004_historial_de_revision"),
    ]

    operations = [
        migrations.RunPython(crear_historial, borrar_historial),
    ]
