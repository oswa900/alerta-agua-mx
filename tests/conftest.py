"""Datos pequeños y sintéticos para las pruebas: no se descarga nada."""

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from alerta_agua import config
from alerta_agua.sequia import Monitor


def fechas_reporte(desde_anio: int, hasta_anio: int, mensual_hasta: int | None = None) -> list[datetime]:
    """Fin de mes (mensual) hasta `mensual_hasta`, y luego día 15 + fin de mes, como el SMN."""
    fechas = []
    for anio in range(desde_anio, hasta_anio + 1):
        for mes in range(1, 13):
            fin = (pd.Timestamp(anio, mes, 1) + pd.offsets.MonthEnd(0)).to_pydatetime()
            if mensual_hasta is None or anio > mensual_hasta:
                fechas.append(datetime(anio, mes, 15))
            fechas.append(fin)
    return fechas


def tabla_smn(filas: list[tuple[str, str, str, list]], fechas: list[datetime]) -> pd.DataFrame:
    """Simula la hoja MUNICIPIOS: (clave, entidad, organismo, valores por fecha)."""
    registros = []
    for clave, entidad, oc, valores in filas:
        registro = {
            "CVE_CONCATENADA": clave,
            "CVE_ENT": clave[:2],
            "CVE_MUN": clave[2:],
            "NOMBRE_MUN": f"Municipio {clave}",
            "ENTIDAD": entidad,
            "ORG_CUENCA*": "x",
            "CLV_OC": oc,
            "CON_CUENCA": "x",
            "CVE_CONC": 1,
        }
        registro.update(dict(zip(fechas, valores)))
        registros.append(registro)
    return pd.DataFrame(registros)


@pytest.fixture
def fechas_cortas() -> list[datetime]:
    return fechas_reporte(2013, 2014, mensual_hasta=2013)  # 12 mensuales + 24 quincenales


@pytest.fixture
def crudo(fechas_cortas) -> pd.DataFrame:
    n = len(fechas_cortas)
    return tabla_smn(
        [
            ("01001", "Aguascalientes", "VIII", [None] * (n - 2) + ["D0", "D1"]),
            ("01002", "Aguascalientes", "VIII", ["D2"] * n),
            ("02001", "Baja California", "I", [None] * n),
            ("02002", "Baja California", "I", ["D1"] * (n - 1) + [" d3 "]),
        ],
        fechas_cortas,
    )


@pytest.fixture
def inegi() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "cvegeo": ["01001", "01002", "02001", "02002"],
            "nombre": ["Uno", "Dos", "Tres", "Cuatro"],
            "poblacion": pd.array([1000, 200, 30, None], dtype="Int64"),
        }
    )


def monitor_markov(n_municipios: int = 60, desde: int = 2010, hasta: int = 2021, semilla: int = 7) -> Monitor:
    """Sequía sintética con estacionalidad: en lluvias tiende a mejorar y en secas a empeorar."""
    rng = np.random.default_rng(semilla)
    fechas = pd.DatetimeIndex(fechas_reporte(desde, hasta))
    codigos = np.zeros((n_municipios, len(fechas)), dtype=np.int8)
    codigos[:, 0] = rng.integers(0, config.N_CAT, n_municipios)
    for t in range(1, len(fechas)):
        lluvias = 5 <= fechas[t].month <= 10
        paso = rng.random(n_municipios)
        cambio = np.where(paso < 0.35, -1 if lluvias else 1, 0)
        codigos[:, t] = np.clip(codigos[:, t - 1] + cambio, 0, config.N_CAT - 1)
    municipios = pd.DataFrame(
        {
            "cvegeo": [f"{i:05d}" for i in range(1, n_municipios + 1)],
            "nombre_smn": "x",
            "entidad": "E",
            "clv_oc": ["I", "II"] * (n_municipios // 2),
        }
    )
    municipios["organismo"] = municipios["clv_oc"].map(config.ORGANISMOS)
    return Monitor(municipios, fechas, codigos, pd.DataFrame(columns=["cvegeo", "fecha", "valor", "motivo"]), {})
