import json

import numpy as np
import pytest

from alerta_agua import descarga, geo, kpis, sitio
from alerta_agua.sequia import validar


def _feature(cvegeo, pob):
    anillo = [[-100.0, 20.0], [-99.00001, 20.0], [-99.0, 20.50001], [-99.5, 20.5], [-100.0, 21.0], [-100.0, 20.0]]
    return {
        "type": "Feature",
        "properties": {"cvegeo": cvegeo, "nomgeo": f"Mun {cvegeo}", "pob_total": pob},
        "geometry": {"type": "Polygon", "coordinates": [anillo]},
    }


@pytest.fixture
def carpeta_inegi(tmp_path):
    datos = {"type": "FeatureCollection", "features": [_feature("01001", "1000"), _feature("01002", None)]}
    (tmp_path / "mgem_01.json").write_text(json.dumps(datos), encoding="utf-8")
    return tmp_path


def test_cargar_inegi_respeta_poblacion_faltante(carpeta_inegi):
    tabla, features = geo.cargar_inegi(carpeta_inegi)
    assert tabla["poblacion"].tolist()[0] == 1000
    assert tabla["poblacion"].isna().tolist() == [False, True]
    assert len(features) == 2


def test_simplificar_conserva_ids_y_redondea(carpeta_inegi):
    _, features = geo.cargar_inegi(carpeta_inegi)
    salida = geo.simplificar(features)
    assert [f["properties"]["id"] for f in salida["features"]] == ["01001", "01002"]
    x, y = salida["features"][0]["geometry"]["coordinates"][0][1]
    assert (x, y) == (-99.0, 20.0)


def test_cruce_de_claves():
    assert geo.cruzar(["1", "2"], ["2", "3"]) == {"solo_smn": ["1"], "solo_inegi": ["3"]}


def test_detecta_pagina_de_bloqueo_en_lugar_de_xlsx():
    with pytest.raises(descarga.DescargaInvalida):
        descarga.verificar_xlsx(b"<html>Request unsuccessful. Incapsula incident</html>")
    descarga.verificar_xlsx(b"PK\x03\x04resto")


def test_geojson_vacio_es_invalido():
    with pytest.raises(descarga.DescargaInvalida):
        descarga.verificar_geojson({"type": "FeatureCollection", "features": []}, 1)


def test_construir_sitio(crudo, inegi, tmp_path, carpeta_inegi):
    monitor = validar(crudo)
    _, features = geo.cargar_inegi(carpeta_inegi)
    indicadores = kpis.calcular(kpis.tabla_larga(monitor, inegi))
    pron = {"horizontes": []}
    destino = tmp_path / "sitio"
    sitio.construir(destino, monitor, inegi, geo.simplificar(features), indicadores, kpis.cambios(monitor),
                    kpis.rachas(monitor), pron, {"ok": True}, {"sha256": "abc"})

    assert (destino / "index.html").exists() and (destino / "app.js").exists()
    from PIL import Image
    assert Image.open(destino / "compartir.png").size == (1200, 630)
    mun = json.loads((destino / "datos" / "municipios.json").read_text(encoding="utf-8"))
    assert len(mun["fechas"]) == 36
    m4 = mun["municipios"][3]
    assert m4["p"] is None and m4["h"].endswith("24") and len(m4["h"]) == 36

    res = json.loads((destino / "datos" / "resumen.json").read_text(encoding="utf-8"))
    assert res["nacional"]["poblacion_sequia"] == 1200
    assert res["nacional"]["municipios_por_categoria"] == [1, 0, 1, 1, 1, 0]
    assert res["rachas"][0]["reportes"] == 36
    assert res["atrasado"] and res["dias_desde_reporte"] > 365  # la prueba usa datos de 2014
    assert np.isclose(sum(s[-1] for s in res["serie"]["pct_poblacion"]), 100)

    csv = (destino / "datos" / "sequia_municipal.csv").read_text(encoding="utf-8").splitlines()
    assert csv[0].startswith("cvegeo,municipio,entidad,2013-01-31")
    assert csv[1].endswith(",D0,D1")


def test_feed_atom(crudo, inegi, tmp_path, carpeta_inegi):
    import xml.etree.ElementTree as ET
    from alerta_agua import feed

    monitor = validar(crudo)
    municipios = sitio._municipios(monitor, inegi)
    ultima = feed.entrada(monitor, municipios, len(monitor.fechas) - 1)
    # 01001 pasa de D0 a D1: entra a sequía. 02002 sigue en sequía (D1 -> D3).
    assert ultima["parrafos"][1].startswith("Entraron a sequía 1:")
    assert "Salieron" not in " ".join(ultima["parrafos"])

    raiz = ET.fromstring(feed.atom(monitor, municipios, n=5))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    entradas = raiz.findall("a:entry", ns)
    assert len(entradas) == 5
    assert entradas[0].find("a:id", ns).text.endswith("reporte/2014-12-31")
    parrafos = entradas[0].findall("a:content/{http://www.w3.org/1999/xhtml}div/{http://www.w3.org/1999/xhtml}p", ns)
    assert parrafos[0].text.startswith("3 de 4 municipios")
