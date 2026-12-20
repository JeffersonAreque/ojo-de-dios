import uuid

import cv2
import numpy as np
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction

from alertas.models import Alerta
from concesiones.geo import METROS_POR_GRADO, metros_por_grado_lon

from .detector import ErrorAnalisis, Limites, comparar
from .models import Analisis


def _leer(imagen):
    imagen.archivo.open("rb")
    datos = np.frombuffer(imagen.archivo.read(), np.uint8)
    imagen.archivo.close()
    img = cv2.imdecode(datos, cv2.IMREAD_COLOR)
    if img is None:
        raise ErrorAnalisis(f"No se pudo leer la imagen {imagen.pk}.")
    return img


def _limites(imagen):
    return Limites(imagen.norte, imagen.sur, imagen.este, imagen.oeste)


def zona_vigilada(concesion):
    """Caja de la concesion ampliada con el perimetro de vigilancia (por defecto 500 m)."""
    caja = concesion.caja
    lat_media = (caja["norte"] + caja["sur"]) / 2
    margen = settings.ANALISIS_MARGEN_M
    dlat = margen / METROS_POR_GRADO
    dlon = margen / metros_por_grado_lon(lat_media)
    return Limites(caja["norte"] + dlat, caja["sur"] - dlat, caja["este"] + dlon, caja["oeste"] - dlon)


MESES_SECOS = range(5, 11)  # Madre de Dios: seca de mayo a octubre, lluvias de noviembre a abril


def temporada(fecha):
    return "seca" if fecha.month in MESES_SECOS else "de lluvias"


def aviso_de_temporada(fecha_antes, fecha_despues):
    """Texto de advertencia si las fechas caen en temporadas distintas, o None."""
    antes, despues = temporada(fecha_antes), temporada(fecha_despues)
    if antes == despues:
        return None
    return (f"Las fechas están en temporadas distintas (antes: temporada {antes}; después: temporada {despues}). "
            "El color del bosque cambia entre temporadas: revisa cada zona con más cuidado.")


def ejecutar_analisis(concesion, imagen_antes, imagen_despues, usuario):
    """Compara dos imagenes de la concesion y registra las alertas pendientes."""
    analisis = Analisis(
        concesion=concesion,
        imagen_antes=imagen_antes,
        imagen_despues=imagen_despues,
        ejecutado_por=usuario,
    )
    try:
        resultado = comparar(
            _leer(imagen_antes), _limites(imagen_antes),
            _leer(imagen_despues), _limites(imagen_despues),
            area_minima_m2=settings.ANALISIS_AREA_MINIMA_M2,
            zona=zona_vigilada(concesion),
        )
    except ErrorAnalisis as e:
        analisis.estado = Analisis.Estado.ERROR
        analisis.mensaje = str(e)
        analisis.save()
        return analisis

    with transaction.atomic():
        analisis.cobertura_antes_pct = resultado.cobertura_antes_pct
        analisis.cobertura_despues_pct = resultado.cobertura_despues_pct
        analisis.area_perdida_m2 = resultado.area_perdida_m2
        partes = [f"{len(resultado.detecciones)} zona(s) con pérdida de cobertura. "
                  f"Umbral ExG antes/después: {resultado.umbral[0]} / {resultado.umbral[1]}."]
        if resultado.nubes_pct:
            partes.append(f"Las nubes tapan el {resultado.nubes_pct:.1f} % de la zona: ahí no se buscaron cambios.")
        aviso = aviso_de_temporada(imagen_antes.vuelo.fecha_vuelo, imagen_despues.vuelo.fecha_vuelo)
        if aviso:
            partes.append(aviso)
        analisis.mensaje = " ".join(partes)
        ok, png = cv2.imencode(".png", resultado.imagen_resultado)
        analisis.save()
        if ok:
            analisis.imagen_resultado.save(f"{uuid.uuid4().hex}.png", ContentFile(png.tobytes()), save=True)

        Alerta.objects.bulk_create([
            Alerta(
                analisis=analisis,
                concesion=concesion,
                latitud=d.latitud,
                longitud=d.longitud,
                poligono=d.poligono,
                area_m2=d.area_m2,
                tipo_cambio=d.tipo_cambio,
                gravedad=d.gravedad,
                dentro_concesion=concesion.contiene(d.latitud, d.longitud),
            )
            for d in resultado.detecciones
        ])
    return analisis
