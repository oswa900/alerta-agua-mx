"""Municipios de INEGI: población (Censo 2020) y geometría simplificada para el mapa."""

import json
from pathlib import Path

import pandas as pd
from shapely.geometry import mapping, shape


def cargar_inegi(carpeta: Path) -> tuple[pd.DataFrame, list[dict]]:
    """Lee los GeoJSON por entidad. Devuelve la tabla de municipios y sus features."""
    filas, features = [], []
    for ruta in sorted(carpeta.glob("mgem_*.json")):
        for feature in json.loads(ruta.read_text(encoding="utf-8"))["features"]:
            p = feature["properties"]
            pob = p.get("pob_total")
            filas.append(
                {
                    "cvegeo": p["cvegeo"],
                    "nombre": p["nomgeo"],
                    # Los municipios creados después del Censo 2020 no tienen población propia:
                    # su gente sigue contada en el municipio del que se separaron.
                    "poblacion": int(pob) if pob not in (None, "") else None,
                }
            )
            features.append(feature)
    if not filas:
        raise FileNotFoundError(f"No hay archivos mgem_*.json en {carpeta}")
    tabla = pd.DataFrame(filas).drop_duplicates("cvegeo")
    tabla["poblacion"] = tabla["poblacion"].astype("Int64")
    return tabla, features


def cruzar(claves_smn: pd.Series, claves_inegi: pd.Series) -> dict:
    smn, inegi = set(claves_smn), set(claves_inegi)
    return {"solo_smn": sorted(smn - inegi), "solo_inegi": sorted(inegi - smn)}


def _redondear(coordenadas, decimales: int):
    if isinstance(coordenadas[0], (int, float)):
        return [round(coordenadas[0], decimales), round(coordenadas[1], decimales)]
    return [_redondear(c, decimales) for c in coordenadas]


def simplificar(features: list[dict], tolerancia: float = 0.004, decimales: int = 3) -> dict:
    """GeoJSON ligero para el navegador: polígonos simplificados (grados) y coordenadas redondeadas.

    Con 3 decimales el error es de ~100 m, invisible a la escala de un municipio.
    """
    salida = []
    for feature in features:
        original = shape(feature["geometry"])
        geometria = original.simplify(tolerancia, preserve_topology=True)
        if geometria.is_empty:
            geometria = original
        geo = mapping(geometria)
        salida.append(
            {
                "type": "Feature",
                "properties": {"id": feature["properties"]["cvegeo"]},
                "geometry": {"type": geo["type"], "coordinates": _redondear(geo["coordinates"], decimales)},
            }
        )
    return {"type": "FeatureCollection", "features": salida}
