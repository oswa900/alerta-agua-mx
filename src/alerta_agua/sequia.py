"""Lectura y validación del archivo MunicipiosSequia.xlsx del SMN.

El archivo tiene una fila por municipio, columnas de metadatos y una columna por
fecha de reporte. Cada celda es vacía (sin sequía) o una categoría D0-D4.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

COLUMNAS_REQUERIDAS = ["CVE_CONCATENADA", "CVE_ENT", "CVE_MUN", "NOMBRE_MUN", "ENTIDAD", "CLV_OC"]
COLUMNAS_META = COLUMNAS_REQUERIDAS + ["ORG_CUENCA*", "CON_CUENCA", "CVE_CONC"]
CODIGO = {"": 0, "D0": 1, "D1": 2, "D2": 3, "D3": 4, "D4": 5}
CLAVE = re.compile(r"^\d{5}$")


class FormatoInvalido(ValueError):
    """El archivo no tiene la estructura esperada."""


class CalidadInsuficiente(ValueError):
    """Se rechazaron demasiados datos como para confiar en el resultado."""


@dataclass
class Monitor:
    municipios: pd.DataFrame  # cvegeo, nombre_smn, entidad, clv_oc, organismo
    fechas: pd.DatetimeIndex
    codigos: np.ndarray  # int8 (municipios x fechas); 0-5 o SIN_DATO
    rechazos: pd.DataFrame  # cvegeo, fecha, valor, motivo
    resumen: dict


def leer_monitor(ruta: Path) -> Monitor:
    crudo = pd.read_excel(ruta, sheet_name="MUNICIPIOS", dtype=object)
    return validar(crudo)


def _texto(valor) -> str:
    if valor is None or (isinstance(valor, float) and np.isnan(valor)):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return str(valor).strip()


def _es_fecha(columna) -> bool:
    return isinstance(columna, (datetime, date, pd.Timestamp))


def validar(crudo: pd.DataFrame) -> Monitor:
    faltan = [c for c in COLUMNAS_REQUERIDAS if c not in crudo.columns]
    if faltan:
        raise FormatoInvalido(f"Faltan columnas: {faltan}")

    columnas_fecha = [c for c in crudo.columns if _es_fecha(c)]
    if not columnas_fecha:
        raise FormatoInvalido("No hay columnas de fecha")
    fechas = pd.DatetimeIndex(pd.to_datetime(columnas_fecha)).normalize()
    if fechas.has_duplicates or not fechas.is_monotonic_increasing:
        raise FormatoInvalido("Las fechas de reporte están repetidas o desordenadas")
    ignoradas = [str(c) for c in crudo.columns if c not in columnas_fecha and c not in COLUMNAS_META]

    rechazos: list[dict] = []
    filas_validas: list[int] = []
    vistas: set[str] = set()
    for i, fila in crudo.iterrows():
        cve = _texto(fila["CVE_CONCATENADA"]).zfill(5)
        esperada = _texto(fila["CVE_ENT"]).zfill(2) + _texto(fila["CVE_MUN"]).zfill(3)
        motivo = None
        if not CLAVE.match(cve) or cve != esperada:
            motivo = f"clave inconsistente (CVE_ENT+CVE_MUN = {esperada})"
        elif cve in vistas:
            motivo = "clave duplicada"
        if motivo:
            rechazos.append({"cvegeo": cve, "fecha": None, "valor": None, "motivo": motivo})
            continue
        vistas.add(cve)
        filas_validas.append(i)

    tabla = crudo.loc[filas_validas]
    claves = [_texto(c).zfill(5) for c in tabla["CVE_CONCATENADA"]]
    valores = tabla[columnas_fecha].to_numpy(dtype=object)
    codigos = np.full(valores.shape, config.SIN_DATO, dtype=np.int8)
    for (r, c), valor in np.ndenumerate(valores):
        texto = _texto(valor).upper()
        codigo = CODIGO.get(texto)
        if codigo is None:
            rechazos.append(
                {
                    "cvegeo": claves[r],
                    "fecha": fechas[c].date().isoformat(),
                    "valor": texto,
                    "motivo": "categoría desconocida",
                }
            )
        else:
            codigos[r, c] = codigo

    municipios = pd.DataFrame(
        {
            "cvegeo": claves,
            "nombre_smn": [_texto(v) for v in tabla["NOMBRE_MUN"]],
            "entidad": [_texto(v) for v in tabla["ENTIDAD"]],
            "clv_oc": [_texto(v) for v in tabla["CLV_OC"]],
        }
    )
    municipios["organismo"] = municipios["clv_oc"].map(config.ORGANISMOS).fillna(municipios["clv_oc"])

    celdas = codigos.size
    celdas_rechazadas = int((codigos == config.SIN_DATO).sum())
    resumen = {
        "filas_leidas": len(crudo),
        "municipios_validos": len(municipios),
        "filas_rechazadas": len(crudo) - len(municipios),
        "fechas": len(fechas),
        "primera_fecha": fechas[0].date().isoformat(),
        "ultima_fecha": fechas[-1].date().isoformat(),
        "celdas": celdas,
        "celdas_rechazadas": celdas_rechazadas,
        "columnas_ignoradas": ignoradas,
    }
    if not len(municipios):
        raise CalidadInsuficiente("Ningún municipio pasó la validación")
    if celdas_rechazadas > config.MAX_FRACCION_RECHAZO * celdas:
        raise CalidadInsuficiente(
            f"Se rechazaron {celdas_rechazadas} de {celdas} celdas; ¿cambió el formato del archivo?"
        )
    return Monitor(
        municipios=municipios,
        fechas=fechas,
        codigos=codigos,
        rechazos=pd.DataFrame(rechazos, columns=["cvegeo", "fecha", "valor", "motivo"]),
        resumen=resumen,
    )


def inicio_quincenal(fechas: pd.DatetimeIndex) -> int:
    """Índice de la primera fecha del periodo quincenal (antes de 2014 el reporte era mensual)."""
    dias_15 = np.flatnonzero(fechas.day == 15)
    if not len(dias_15):
        raise FormatoInvalido("No hay reportes quincenales")
    return int(dias_15[0])


def siguientes_fechas(ultima: pd.Timestamp, pasos: int) -> list[pd.Timestamp]:
    """Fechas de los próximos reportes: el SMN publica con corte al día 15 y al fin de mes."""
    fechas = []
    actual = ultima
    for _ in range(pasos):
        if actual.day == 15:
            actual = actual + pd.offsets.MonthEnd(0)
        else:
            actual = (actual + pd.offsets.MonthBegin(1)).replace(day=15)
        fechas.append(actual)
    return fechas
