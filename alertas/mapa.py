"""Alertas en el formato que dibuja static/js/mapa.js."""


def alertas_geojson(alertas):
    return [
        {
            "id": a.pk,
            "lat": a.latitud,
            "lon": a.longitud,
            "poligono": a.poligono,
            "gravedad": a.gravedad,
            "estado": a.estado,
            "tipo": a.get_tipo_cambio_display(),
            "area": a.area_m2,
            "fecha": a.fecha_deteccion.strftime("%d/%m/%Y"),
            "concesion": a.concesion.nombre,
        }
        for a in alertas
    ]
