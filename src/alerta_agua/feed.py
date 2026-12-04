"""Feed Atom con un resumen por reporte, para seguir el monitor desde un lector de feeds."""

from xml.sax.saxutils import escape

import numpy as np
import pandas as pd

from . import config
from .sequia import Monitor

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MAX_NOMBRES = 10


def _fecha(f: pd.Timestamp) -> str:
    return f"{f.day} {MESES[f.month - 1]} {f.year}"


def _lista(indices: np.ndarray, municipios: pd.DataFrame) -> str:
    """Los municipios más poblados primero; el resto solo se cuenta."""
    pob = municipios["poblacion"].fillna(0).to_numpy()
    orden = indices[np.argsort(-pob[indices], kind="stable")]
    nombres = [f"{municipios.at[i, 'nombre']} ({municipios.at[i, 'entidad']})" for i in orden[:MAX_NOMBRES]]
    resto = len(orden) - len(nombres)
    return ", ".join(nombres) + (f" y {resto} más" if resto else "")


def entrada(monitor: Monitor, municipios: pd.DataFrame, t: int) -> dict:
    """Resumen del reporte t comparado con el t-1, solo con municipios válidos en ambos."""
    ahora = monitor.codigos[:, t]
    antes = monitor.codigos[:, t - 1]
    u = config.UMBRAL_SEQUIA
    validos = (ahora != config.SIN_DATO) & (antes != config.SIN_DATO)
    entraron = np.flatnonzero(validos & (antes < u) & (ahora >= u))
    salieron = np.flatnonzero(validos & (antes >= u) & (ahora < u))
    en_sequia = int((ahora >= u).sum())
    f = monitor.fechas[t]
    parrafos = [f"{en_sequia:,} de {len(ahora):,} municipios en sequía (D1 a D4)."]
    if len(entraron):
        parrafos.append(f"Entraron a sequía {len(entraron):,}: {_lista(entraron, municipios)}.")
    if len(salieron):
        parrafos.append(f"Salieron de sequía {len(salieron):,}: {_lista(salieron, municipios)}.")
    if not len(entraron) and not len(salieron):
        parrafos.append("Ningún municipio entró ni salió de sequía respecto al reporte anterior.")
    return {
        "fecha": f.date().isoformat(),
        "titulo": f"Reporte al {_fecha(f)}: {en_sequia:,} municipios en sequía",
        "parrafos": parrafos,
    }


def atom(monitor: Monitor, municipios: pd.DataFrame, n: int = 12) -> str:
    entradas = [entrada(monitor, municipios, t) for t in range(len(monitor.fechas) - 1, 0, -1)][:n]
    base = config.URL_SITIO
    xml = [
        '<?xml version="1.0" encoding="utf-8"?>',
        # Sin esto el navegador muestra el XML en crudo a quien abre el enlace desde la página.
        '<?xml-stylesheet type="text/css" href="feed.css"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="es-MX">',
        "<title>Alerta de Agua MX: reportes de sequía</title>",
        f'<link href="{base}"/>',
        f'<link rel="self" href="{base}feed.xml"/>',
        f"<id>{base}</id>",
        f"<updated>{entradas[0]['fecha'] if entradas else '2003-01-31'}T00:00:00Z</updated>",
        "<author><name>Alerta de Agua MX</name></author>",
    ]
    for e in entradas:
        enlace = f"{base}#fecha={e['fecha']}"
        contenido = "".join(f"<p>{escape(p)}</p>" for p in e["parrafos"])
        xml += [
            "<entry>",
            f"<title>{escape(e['titulo'])}</title>",
            f'<link href="{escape(enlace)}"/>',
            f"<id>{base}reporte/{e['fecha']}</id>",
            f"<updated>{e['fecha']}T00:00:00Z</updated>",
            # xhtml en lugar de html escapado: así la hoja de estilo ve párrafos de verdad.
            f'<content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml">{contenido}</div></content>',
            "</entry>",
        ]
    xml.append("</feed>")
    return "\n".join(xml) + "\n"
