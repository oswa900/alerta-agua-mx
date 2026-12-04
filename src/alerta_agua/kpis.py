"""Indicadores de sequía. Las agregaciones se calculan dos veces (DuckDB y pandas)
y el proceso se detiene si no coinciden."""

from importlib import resources

import duckdb
import numpy as np
import pandas as pd

from . import config
from .sequia import Monitor

PARAMETROS = {"sequia": config.UMBRAL_SEQUIA, "severa": config.UMBRAL_SEVERA}
GRUPOS = {"entidad": "entidad", "organismo": "organismo"}


class DiscrepanciaKPI(RuntimeError):
    """DuckDB y pandas dieron resultados distintos."""


def tabla_larga(monitor: Monitor, municipios_inegi: pd.DataFrame) -> pd.DataFrame:
    """Una fila por municipio y fecha, sin las celdas rechazadas. Población 0 si no hay dato."""
    n_mun, n_fechas = monitor.codigos.shape
    largo = pd.DataFrame(
        {
            "cvegeo": np.repeat(monitor.municipios["cvegeo"].to_numpy(), n_fechas),
            "fecha": np.tile(monitor.fechas.to_numpy(), n_mun),
            "categoria": monitor.codigos.ravel(),
        }
    )
    largo = largo[largo["categoria"] != config.SIN_DATO]
    info = monitor.municipios[["cvegeo", "entidad", "organismo"]].merge(
        municipios_inegi[["cvegeo", "poblacion"]], on="cvegeo", how="left"
    )
    info["poblacion"] = info["poblacion"].fillna(0).astype("int64")
    return largo.merge(info, on="cvegeo", how="left").reset_index(drop=True)


def _sql(nombre: str) -> str:
    return resources.files("alerta_agua").joinpath("sql", nombre).read_text(encoding="utf-8")


def _duckdb(largo: pd.DataFrame) -> dict[str, pd.DataFrame]:
    con = duckdb.connect()
    con.register("largo", largo)
    salida = {"serie": con.execute(_sql("serie_nacional.sql"), PARAMETROS).df()}
    for nombre, columna in GRUPOS.items():
        salida[nombre] = con.execute(_sql("por_grupo.sql").format(grupo=columna), PARAMETROS).df()
    con.close()
    return salida


def _pandas(largo: pd.DataFrame) -> dict[str, pd.DataFrame]:
    d = largo.assign(
        sequia=largo["categoria"] >= config.UMBRAL_SEQUIA,
        severa=largo["categoria"] >= config.UMBRAL_SEVERA,
    )
    for c in range(config.N_CAT):
        d[f"pob_{c}"] = d["poblacion"].where(d["categoria"] == c, 0)
    serie = (
        d.groupby("fecha")
        .agg(
            municipios=("cvegeo", "size"),
            municipios_sequia=("sequia", "sum"),
            municipios_severa=("severa", "sum"),
            poblacion=("poblacion", "sum"),
            **{f"pob_{c}": (f"pob_{c}", "sum") for c in range(config.N_CAT)},
        )
        .reset_index()
    )
    ultimo = d[d["fecha"] == d["fecha"].max()].assign(
        pob_sequia=lambda x: x["poblacion"].where(x["sequia"], 0),
        pob_severa=lambda x: x["poblacion"].where(x["severa"], 0),
    )
    salida = {"serie": serie}
    for nombre, columna in GRUPOS.items():
        salida[nombre] = (
            ultimo.groupby(columna)
            .agg(
                municipios=("cvegeo", "size"),
                municipios_sequia=("sequia", "sum"),
                poblacion=("poblacion", "sum"),
                poblacion_sequia=("pob_sequia", "sum"),
                poblacion_severa=("pob_severa", "sum"),
                categoria_max=("categoria", "max"),
            )
            .rename_axis("grupo")
            .reset_index()
            .sort_values("grupo")
        )
    return salida


def _normalizar(tabla: pd.DataFrame) -> pd.DataFrame:
    tabla = tabla.reset_index(drop=True).copy()
    if "fecha" in tabla:
        tabla["fecha"] = pd.to_datetime(tabla["fecha"]).dt.strftime("%Y-%m-%d")
    for columna in tabla.columns:
        if columna not in ("fecha", "grupo"):
            tabla[columna] = tabla[columna].astype("int64")
        else:
            tabla[columna] = tabla[columna].astype(str)
    return tabla


def calcular(largo: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Calcula con DuckDB, verifica contra pandas y devuelve el resultado verificado."""
    por_sql = {k: _normalizar(v) for k, v in _duckdb(largo).items()}
    por_pandas = {k: _normalizar(v) for k, v in _pandas(largo).items()}
    for nombre, tabla in por_sql.items():
        try:
            pd.testing.assert_frame_equal(tabla, por_pandas[nombre])
        except AssertionError as error:
            raise DiscrepanciaKPI(f"DuckDB y pandas no coinciden en '{nombre}':\n{error}") from error
    return por_sql


def cambios(monitor: Monitor) -> dict:
    """Comparación del último reporte contra el anterior, solo con municipios válidos en ambos."""
    if len(monitor.fechas) < 2:
        return {}
    antes, ahora = monitor.codigos[:, -2], monitor.codigos[:, -1]
    validos = (antes != config.SIN_DATO) & (ahora != config.SIN_DATO)
    a, b = antes[validos], ahora[validos]
    u = config.UMBRAL_SEQUIA
    return {
        "fecha_anterior": monitor.fechas[-2].date().isoformat(),
        "entraron_a_sequia": int(((a < u) & (b >= u)).sum()),
        "salieron_de_sequia": int(((a >= u) & (b < u)).sum()),
        "empeoraron": int((b > a).sum()),
        "mejoraron": int((b < a).sum()),
    }


def rachas(monitor: Monitor) -> np.ndarray:
    """Reportes consecutivos en sequía (D1 o peor) que terminan en la fecha más reciente.

    Un dato rechazado corta la racha: no se sabe si siguió en sequía.
    """
    en_sequia = monitor.codigos >= config.UMBRAL_SEQUIA
    invertido = en_sequia[:, ::-1]
    return np.where(invertido.all(axis=1), invertido.shape[1], invertido.argmin(axis=1))
