# 0003. Guardar polígonos en JSON, sin PostGIS

- **Estado:** aceptada
- **Fecha:** 2026-12 (se registra una decisión tomada al construir el MVP)

## Contexto

Cada concesión tiene un polígono. Las operaciones que se necesitan son pocas: calcular su área, saber si un punto está dentro, pasar a UTM y dibujarlo en el mapa. El equipo trabaja en Windows, donde instalar PostGIS y GDAL es la parte más frágil de la configuración.

## Decisión

Los polígonos se guardan como JSON `[[lon, lat], …]` en PostgreSQL, y las operaciones geográficas se hacen en `concesiones/geo.py`.

## Alternativas

- **PostGIS con GeoDjango.** Da índices espaciales y consultas como «alertas dentro de este polígono». Exige GDAL en cada máquina y en la imagen Docker.
- **Shapely.** Simplificaría `geo.py`, pero agrega una dependencia nativa para unas pocas funciones.

## Consecuencias

- La instalación es un `pip install` y la imagen Docker es pequeña.
- No hay consultas espaciales en la base. Con pocas concesiones por cliente no hace falta.
- Si el volumen crece, o hacen falta intersecciones entre concesiones, se migra a PostGIS. Las pantallas no cambian, porque solo usan las funciones de `geo.py`.
