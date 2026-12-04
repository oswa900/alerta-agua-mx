from datetime import datetime

import openpyxl
import pandas as pd
import pytest

from alerta_agua import config
from alerta_agua.sequia import (
    CalidadInsuficiente,
    FormatoInvalido,
    inicio_quincenal,
    leer_monitor,
    siguientes_fechas,
    validar,
)
from conftest import tabla_smn


def test_celdas_vacias_son_sin_sequia_y_categorias_se_normalizan(crudo):
    m = validar(crudo)
    assert m.codigos.shape == (4, 36)
    assert list(m.codigos[0, -3:]) == [0, 1, 2]  # vacío, D0, D1
    assert m.codigos[3, -1] == 4  # " d3 " -> D3
    assert (m.codigos[2] == 0).all()
    assert m.rechazos.empty
    assert m.resumen["ultima_fecha"] == "2014-12-31"


def test_organismo_se_toma_de_la_clave_romana(crudo):
    m = validar(crudo)
    assert m.municipios.loc[2, "organismo"] == "Península de Baja California"


def test_categoria_desconocida_se_rechaza_con_motivo(crudo, fechas_cortas):
    crudo.loc[1, fechas_cortas[5]] = "D9"
    m = validar(crudo)
    assert m.codigos[1, 5] == config.SIN_DATO
    rechazo = m.rechazos.iloc[0]
    assert (rechazo["cvegeo"], rechazo["valor"], rechazo["motivo"]) == ("01002", "D9", "categoría desconocida")
    assert rechazo["fecha"] == fechas_cortas[5].date().isoformat()


def test_demasiados_rechazos_detienen_el_proceso(crudo, fechas_cortas):
    crudo[fechas_cortas[0]] = "???"
    with pytest.raises(CalidadInsuficiente):
        validar(crudo)


def test_claves_inconsistentes_y_duplicadas_se_rechazan(crudo):
    crudo.loc[0, "CVE_MUN"] = "999"
    crudo = pd.concat([crudo, crudo.iloc[[1]]], ignore_index=True)
    m = validar(crudo)
    assert list(m.municipios["cvegeo"]) == ["01002", "02001", "02002"]
    motivos = sorted(m.rechazos["motivo"])
    assert motivos[0] == "clave duplicada"
    assert motivos[1].startswith("clave inconsistente")


def test_claves_numericas_recuperan_ceros(crudo):
    crudo["CVE_CONCATENADA"] = crudo["CVE_CONCATENADA"].astype(int)
    crudo["CVE_ENT"] = crudo["CVE_ENT"].astype(int)
    assert validar(crudo).municipios["cvegeo"].tolist()[0] == "01001"


def test_fechas_desordenadas_son_error_de_formato():
    fechas = [datetime(2020, 2, 15), datetime(2020, 1, 31)]
    with pytest.raises(FormatoInvalido):
        validar(tabla_smn([("01001", "A", "I", [None, None])], fechas))


def test_falta_columna_requerida(crudo):
    with pytest.raises(FormatoInvalido):
        validar(crudo.drop(columns="CLV_OC"))


def test_lee_el_xlsx_como_lo_publica_el_smn(crudo, tmp_path):
    libro = openpyxl.Workbook()
    hoja = libro.active
    hoja.title = "MUNICIPIOS"
    hoja.append(list(crudo.columns))
    for fila in crudo.itertuples(index=False):
        hoja.append([None if pd.isna(v) else v for v in fila])
    libro.create_sheet("NOTAS")
    ruta = tmp_path / "MunicipiosSequia.xlsx"
    libro.save(ruta)
    m = leer_monitor(ruta)
    assert m.codigos.tolist() == validar(crudo).codigos.tolist()


def test_inicio_quincenal(fechas_cortas):
    assert inicio_quincenal(pd.DatetimeIndex(fechas_cortas)) == 12


def test_siguientes_fechas_alternan_15_y_fin_de_mes():
    pasos = siguientes_fechas(pd.Timestamp("2026-11-15"), 4)
    assert [p.date().isoformat() for p in pasos] == ["2026-11-30", "2026-12-15", "2026-12-31", "2027-01-15"]
