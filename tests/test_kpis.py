import pytest

from alerta_agua import kpis
from alerta_agua.sequia import validar


@pytest.fixture
def largo(crudo, inegi):
    return kpis.tabla_larga(validar(crudo), inegi)


def test_poblacion_sin_dato_cuenta_como_cero(largo):
    assert (largo.loc[largo["cvegeo"] == "02002", "poblacion"] == 0).all()


def test_serie_nacional_ultima_fecha(largo):
    serie = kpis.calcular(largo)["serie"]
    ultima = serie.iloc[-1]
    # 01001 D1 (1000), 01002 D2 (200), 02001 sin sequía (30), 02002 D3 (sin población)
    assert ultima["fecha"] == "2014-12-31"
    assert ultima["municipios_sequia"] == 3
    assert ultima["municipios_severa"] == 2
    assert ultima["poblacion"] == 1230
    assert [ultima[f"pob_{c}"] for c in range(6)] == [30, 0, 1000, 200, 0, 0]


def test_agrupado_por_entidad(largo):
    entidades = kpis.calcular(largo)["entidad"].set_index("grupo")
    ags = entidades.loc["Aguascalientes"]
    assert (ags["municipios"], ags["municipios_sequia"], ags["poblacion_sequia"], ags["poblacion_severa"]) == (2, 2, 1200, 200)
    assert entidades.loc["Baja California", "categoria_max"] == 4


def test_discrepancia_entre_motores_detiene(largo, monkeypatch):
    original = kpis._pandas

    def alterado(tabla):
        salida = original(tabla)
        salida["serie"].loc[0, "pob_0"] += 1
        return salida

    monkeypatch.setattr(kpis, "_pandas", alterado)
    with pytest.raises(kpis.DiscrepanciaKPI):
        kpis.calcular(largo)


def test_cambios_contra_reporte_anterior(crudo):
    c = kpis.cambios(validar(crudo))
    # 01001: D0 -> D1 (entra); 02002: D1 -> D3 (empeora, sigue en sequía)
    assert c["entraron_a_sequia"] == 1
    assert c["salieron_de_sequia"] == 0
    assert c["empeoraron"] == 2
    assert c["mejoraron"] == 0


def test_rachas(crudo):
    r = kpis.rachas(validar(crudo))
    assert r.tolist() == [1, 36, 0, 36]


def test_dato_rechazado_corta_la_racha(crudo, fechas_cortas):
    crudo.loc[1, fechas_cortas[-3]] = "X"
    assert kpis.rachas(validar(crudo))[1] == 2
