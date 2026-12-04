import numpy as np
import pytest

from alerta_agua import pronostico as p
from conftest import monitor_markov


def test_rps_perfecto_y_peor_caso():
    observado = np.array([0, 5])
    assert p.rps(np.eye(6)[observado], observado) == 0
    assert p.rps(np.eye(6)[[5, 0]], observado) == pytest.approx(1)


def test_brier_del_evento_sequia():
    prob = np.array([[0.5, 0.5, 0, 0, 0, 0]])
    assert p.brier_sequia(prob, np.array([2])) == pytest.approx(1)  # dijo 0% y hubo sequía
    assert p.brier_sequia(prob, np.array([0])) == pytest.approx(0)


def test_calibracion_agrupa_por_probabilidad_pronosticada():
    prob = np.zeros((4, 6))
    prob[:2, 0] = 1  # 0% de sequía, y no la hubo
    prob[2:, 2] = 1  # 100% de sequía; la hubo una de dos veces
    tramos = p.calibracion(prob, np.array([0, 0, 2, 0]))
    assert [(t["pronosticada"], t["observada"], t["casos"]) for t in tramos] == [(0, 0, 2), (1, 0.5, 2)]


@pytest.fixture(scope="module")
def monitor():
    return monitor_markov()


@pytest.fixture(scope="module")
def transiciones(monitor):
    org = np.array([0, 1] * 30)
    return p.construir_transiciones(monitor.codigos, monitor.fechas, org, 2, inicio=0)


@pytest.mark.parametrize("nombre", list(p.CANDIDATOS))
def test_cada_candidato_da_probabilidades_validas(transiciones, nombre):
    modelo = p.ModeloMarkov.ajustar(transiciones, p.CANDIDATOS[nombre], n_organismos=2)
    prob = modelo.predecir(transiciones)
    assert prob.shape == (len(transiciones.destino), 6)
    assert np.allclose(prob.sum(1), 1)
    assert (prob > 0).all()


def test_niveles_deben_extender_al_anterior(transiciones):
    with pytest.raises(ValueError):
        p.ModeloMarkov.ajustar(transiciones, (("estado",), ("tendencia",)), n_organismos=2)


def test_transiciones_tienen_destino_h_reportes_despues(monitor, transiciones):
    fila = 123
    t, mun = transiciones.origen[fila], transiciones.municipio[fila]
    assert transiciones.destino[fila] == monitor.codigos[mun, t + 2]
    assert transiciones.estado[fila] == monitor.codigos[mun, t]


def test_evaluacion_elige_temporada_y_gana_a_referencias(monitor):
    e = p.evaluar(monitor, h=2, origenes=12, min_entrenamiento=48)
    assert e["suficiente"]
    assert "temporada" in e["elegido"] or "mes" in e["elegido"]
    assert e["publicable"]
    assert all(v > 0 for v in e["habilidad_rps"].values())


def test_sin_fuga_de_informacion(monitor, monkeypatch):
    """Cada modelo del backtest se entrena solo con destinos conocidos en su origen."""
    vistos = []
    ajustar, predecir = p.ModeloMarkov.ajustar.__func__, p.ModeloMarkov.predecir

    def ajustar_espia(cls, tr, *args, **kwargs):
        modelo = ajustar(cls, tr, *args, **kwargs)
        modelo._ultimo_destino = int((tr.origen + 2).max())
        return modelo

    def predecir_espia(self, tr):
        vistos.append((self._ultimo_destino, int(tr.origen.min())))
        return predecir(self, tr)

    monkeypatch.setattr(p.ModeloMarkov, "ajustar", classmethod(ajustar_espia))
    monkeypatch.setattr(p.ModeloMarkov, "predecir", predecir_espia)
    p.evaluar(monitor, h=2, origenes=6, min_entrenamiento=48)
    assert vistos
    assert all(destino <= origen for destino, origen in vistos)


def test_historia_insuficiente_no_publica(monitor):
    e = p.evaluar(monitor, h=2, origenes=48, min_entrenamiento=500)
    assert e == {"horizonte": 2, "suficiente": False, "motivo": "historia quincenal insuficiente"}


def test_pronostico_final(monitor):
    salida = p.pronosticar(monitor, 2, p.CANDIDATOS["+ tendencia y temporada"])
    assert salida["fecha_objetivo"] == "2022-01-31"  # 31 dic 2021 + 2 reportes
    assert len(salida["probabilidades"]) == 60
    assert all(abs(sum(v) - 1) < 0.01 for v in salida["probabilidades"].values())
