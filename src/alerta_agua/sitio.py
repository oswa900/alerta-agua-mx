"""Arma el sitio estático: copia web/ y escribe los datos que la página carga."""

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import config, feed, imagen
from .sequia import Monitor

LETRAS = np.array(list("012345"))


def _escribir_json(ruta: Path, datos) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _historia(codigos: np.ndarray) -> list[str]:
    """Cada municipio como texto de un carácter por reporte: '0'-'5', o '-' si se rechazó."""
    letras = np.where(codigos == config.SIN_DATO, "-", LETRAS[codigos.clip(0)])
    return ["".join(fila) for fila in letras]


def _municipios(monitor: Monitor, inegi: pd.DataFrame) -> pd.DataFrame:
    tabla = monitor.municipios.merge(inegi, on="cvegeo", how="left")
    tabla["nombre"] = tabla["nombre"].fillna(tabla["nombre_smn"])
    return tabla


def _grupo(tabla: pd.DataFrame) -> list[dict]:
    filas = []
    for r in tabla.itertuples():
        filas.append(
            {
                "nombre": r.grupo,
                "municipios": r.municipios,
                "municipios_sequia": r.municipios_sequia,
                "poblacion": r.poblacion,
                "poblacion_sequia": r.poblacion_sequia,
                "poblacion_severa": r.poblacion_severa,
                "pct_sequia": round(100 * r.poblacion_sequia / r.poblacion, 1) if r.poblacion else None,
                "categoria_max": r.categoria_max,
            }
        )
    return sorted(filas, key=lambda f: -(f["pct_sequia"] or 0))


def resumen(monitor: Monitor, municipios: pd.DataFrame, indicadores: dict, cambios: dict,
            rachas: np.ndarray, meta_fuente: dict) -> dict:
    serie = indicadores["serie"]
    ultimo = serie.iloc[-1]
    pob_cat = [int(ultimo[f"pob_{c}"]) for c in range(config.N_CAT)]
    pob_sequia = sum(pob_cat[config.UMBRAL_SEQUIA:])
    actual = monitor.codigos[:, -1]

    orden = np.argsort(-rachas, kind="stable")[:20]
    top_rachas = [
        {
            "id": municipios.at[i, "cvegeo"],
            "nombre": municipios.at[i, "nombre"],
            "entidad": municipios.at[i, "entidad"],
            "reportes": int(rachas[i]),
            "desde": monitor.fechas[len(monitor.fechas) - int(rachas[i])].date().isoformat(),
            "categoria": int(actual[i]),
        }
        for i in orden
        if rachas[i] > 0
    ]
    total = serie["poblacion"].replace(0, np.nan)
    ahora = datetime.now(timezone.utc)
    atraso = (ahora.date() - monitor.fechas[-1].date()).days
    return {
        "generado_utc": ahora.isoformat(timespec="seconds"),
        "dias_desde_reporte": atraso,
        "atrasado": atraso > config.DIAS_ATRASO_AVISO,
        "fuente": {**meta_fuente, "pagina": config.PAGINA_MONITOR},
        "categorias": config.CATEGORIAS,
        "nombres_categoria": config.NOMBRES_CATEGORIA,
        "ultima_fecha": monitor.fechas[-1].date().isoformat(),
        "nacional": {
            "poblacion": int(ultimo["poblacion"]),
            "poblacion_por_categoria": pob_cat,
            "poblacion_sequia": pob_sequia,
            "poblacion_severa": sum(pob_cat[config.UMBRAL_SEVERA:]),
            "municipios": int(ultimo["municipios"]),
            "municipios_por_categoria": [int((actual == c).sum()) for c in range(config.N_CAT)],
            "municipios_sequia": int(ultimo["municipios_sequia"]),
            "municipios_severa": int(ultimo["municipios_severa"]),
        },
        "cambios": cambios,
        "serie": {
            "fechas": serie["fecha"].tolist(),
            # % de la población en cada categoría, una lista por categoría
            "pct_poblacion": [
                (100 * serie[f"pob_{c}"] / total).round(2).fillna(0).tolist() for c in range(config.N_CAT)
            ],
            "municipios_sequia": serie["municipios_sequia"].tolist(),
        },
        "entidades": _grupo(indicadores["entidad"]),
        "organismos": _grupo(indicadores["organismo"]),
        "rachas": top_rachas,
    }


def construir(destino: Path, monitor: Monitor, inegi: pd.DataFrame, mapa: dict, indicadores: dict,
              cambios: dict, rachas: np.ndarray, pronostico: dict, validacion: dict, meta_fuente: dict) -> None:
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(config.WEB, destino)
    datos = destino / "datos"
    datos.mkdir()

    municipios = _municipios(monitor, inegi)
    historias = _historia(monitor.codigos)
    _escribir_json(datos / "mapa.geojson", mapa)
    _escribir_json(
        datos / "municipios.json",
        {
            "fechas": [f.date().isoformat() for f in monitor.fechas],
            "municipios": [
                {
                    "id": r.cvegeo,
                    "n": r.nombre,
                    "e": r.entidad,
                    "o": r.organismo,
                    "p": None if pd.isna(r.poblacion) else int(r.poblacion),
                    "h": historias[i],
                }
                for i, r in enumerate(municipios.itertuples())
            ],
        },
    )
    datos_resumen = resumen(monitor, municipios, indicadores, cambios, rachas, meta_fuente)
    _escribir_json(datos / "resumen.json", datos_resumen)
    ultimo = monitor.codigos[:, -1]
    imagen.compartir(
        destino / "compartir.png", mapa,
        {cve: (None if c == config.SIN_DATO else int(c)) for cve, c in zip(municipios["cvegeo"], ultimo)},
        datos_resumen["nacional"]["poblacion_sequia"], monitor.fechas[-1],
    )
    _escribir_json(datos / "pronostico.json", pronostico)
    _escribir_json(datos / "validacion.json", validacion)

    ancho = pd.DataFrame(
        np.where(monitor.codigos == config.SIN_DATO, "",
                 np.array(config.CATEGORIAS)[monitor.codigos.clip(0)]),
        columns=[f.date().isoformat() for f in monitor.fechas],
    )
    ancho.insert(0, "cvegeo", municipios["cvegeo"])
    ancho.insert(1, "municipio", municipios["nombre"])
    ancho.insert(2, "entidad", municipios["entidad"])
    ancho.to_csv(datos / "sequia_municipal.csv", index=False, encoding="utf-8")
    monitor.rechazos.to_csv(datos / "rechazos.csv", index=False, encoding="utf-8")
    (destino / "feed.xml").write_text(feed.atom(monitor, municipios), encoding="utf-8", newline="\n")
