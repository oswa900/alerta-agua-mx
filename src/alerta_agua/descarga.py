"""Descarga del Monitor de Sequía (SMN) y de los límites municipales de INEGI."""

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import config

ENCABEZADOS = {"User-Agent": "alerta-agua-mx/0.1 (monitor de sequia con datos abiertos)"}


class DescargaInvalida(RuntimeError):
    """La fuente respondió, pero no con el archivo esperado."""


def _get(url: str, intentos: int = 3, espera: float = 5.0) -> requests.Response:
    for intento in range(1, intentos + 1):
        try:
            respuesta = requests.get(url, headers=ENCABEZADOS, timeout=180)
            respuesta.raise_for_status()
            return respuesta
        except requests.RequestException:
            if intento == intentos:
                raise
            time.sleep(espera * intento)
    raise AssertionError("inalcanzable")


def verificar_xlsx(contenido: bytes) -> None:
    """Un xlsx es un zip: si no empieza con 'PK' es una página de error o de bloqueo."""
    if not contenido.startswith(b"PK"):
        inicio = contenido[:200].decode("utf-8", "replace")
        raise DescargaInvalida(f"El SMN no devolvió un xlsx. Inicio de la respuesta: {inicio!r}")


def verificar_geojson(datos: dict, entidad: int) -> None:
    if datos.get("type") != "FeatureCollection" or not datos.get("features"):
        raise DescargaInvalida(f"INEGI no devolvió municipios para la entidad {entidad:02d}")


def descargar_monitor(destino: Path) -> dict:
    """Descarga MunicipiosSequia.xlsx y devuelve sus metadatos (tamaño, sha256, hora)."""
    respuesta = _get(config.URL_MONITOR)
    verificar_xlsx(respuesta.content)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(respuesta.content)
    meta = {
        "url": config.URL_MONITOR,
        "bytes": len(respuesta.content),
        "sha256": hashlib.sha256(respuesta.content).hexdigest(),
        "descargado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    destino.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def descargar_inegi(carpeta: Path, forzar: bool = False) -> int:
    """Descarga los municipios de las 32 entidades (geometría + población 2020).

    Los límites cambian poco, así que lo ya descargado se reutiliza.
    Devuelve cuántas entidades se descargaron en esta llamada.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    nuevas = 0
    for entidad in range(1, config.N_ENTIDADES + 1):
        ruta = carpeta / f"mgem_{entidad:02d}.json"
        if ruta.exists() and not forzar:
            continue
        respuesta = _get(config.URL_INEGI_MUN.format(ent=entidad))
        verificar_geojson(respuesta.json(), entidad)
        ruta.write_bytes(respuesta.content)
        nuevas += 1
    return nuevas
