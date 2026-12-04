"""Pronóstico probabilístico de la categoría de sequía por municipio.

Los modelos son cadenas de Markov jerárquicas: la probabilidad de cada categoría
dentro de h reportes depende del estado actual y, según el candidato, de la
tendencia (¿empeoró o mejoró en el último reporte?), la temporada (lluvias o
secas), el mes o el organismo de cuenca. Cada nivel añade variables al anterior
y, cuando un caso tiene pocos datos, se suaviza hacia el nivel anterior.

Protocolo, para no engañarse:
  1. Validación: los candidatos se comparan en una ventana de ~2 años ANTERIOR
     a la de prueba, y se elige el de menor RPS (el más simple si empatan).
  2. Prueba: el elegido se evalúa en los últimos ~2 años contra persistencia y
     climatología. Solo se publica si gana a ambas.
En los dos pasos se entrena únicamente con lo que se sabía en cada origen.
"""

from dataclasses import dataclass, fields

import numpy as np
import pandas as pd

from . import config
from .sequia import Monitor, inicio_quincenal, siguientes_fechas

K = config.N_CAT
HORIZONTES = {2: "~1 mes", 6: "~3 meses"}  # en reportes quincenales
SUAVIZADO = 50.0  # peso del nivel anterior, en observaciones equivalentes
ORIGENES = 48  # orígenes por ventana: ~2 años de reportes quincenales
MIN_REPORTES_ENTRENAMIENTO = 96  # ~4 años de historia quincenal antes del primer origen
MESES_LLUVIA = range(4, 10)  # mayo a octubre (meses 0-11)

CANDIDATOS: dict[str, tuple[tuple[str, ...], ...]] = {
    "Markov por categoría": (("estado",),),
    "+ tendencia": (("estado",), ("estado", "tendencia")),
    "+ tendencia y temporada": (("estado",), ("estado", "tendencia"), ("estado", "tendencia", "temporada")),
    "+ tendencia y cuenca": (("estado",), ("estado", "tendencia"), ("estado", "tendencia", "organismo")),
    "+ tendencia, mes y cuenca": (
        ("estado",), ("estado", "tendencia"), ("estado", "tendencia", "mes"),
        ("estado", "tendencia", "mes", "organismo"),
    ),
}


@dataclass
class Transiciones:
    """Una fila por (municipio, origen t): variables en t y categoría observada en t+h."""

    municipio: np.ndarray
    origen: np.ndarray  # índice de la fecha de origen
    organismo: np.ndarray
    mes: np.ndarray  # 0-11, mes de la fecha de origen
    estado: np.ndarray  # 0-5
    tendencia: np.ndarray  # 0 mejoró, 1 igual, 2 empeoró
    destino: np.ndarray  # 0-5

    @property
    def temporada(self) -> np.ndarray:
        return np.isin(self.mes, MESES_LLUVIA).astype(np.int64)

    def filtrar(self, mascara: np.ndarray) -> "Transiciones":
        return Transiciones(*(getattr(self, f.name)[mascara] for f in fields(self)))


def estado_actual(codigos: np.ndarray, t: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Estado, tendencia y validez de cada municipio en el índice t."""
    ahora, antes = codigos[:, t], codigos[:, t - 1]
    valido = (ahora != config.SIN_DATO) & (antes != config.SIN_DATO)
    tendencia = np.sign(ahora.astype(np.int16) - antes) + 1
    return ahora.clip(0).astype(np.int64), tendencia.clip(0, 2).astype(np.int64), valido


def construir_transiciones(codigos: np.ndarray, fechas: pd.DatetimeIndex, organismo: np.ndarray,
                           h: int, inicio: int) -> Transiciones:
    partes = []
    for t in range(max(inicio, 1), codigos.shape[1] - h):
        estado, tendencia, valido = estado_actual(codigos, t)
        destino = codigos[:, t + h]
        valido &= destino != config.SIN_DATO
        idx = np.flatnonzero(valido)
        partes.append((idx, np.full(len(idx), t), estado[idx], tendencia[idx], destino[idx]))
    if not partes:
        vacio = np.array([], dtype=np.int64)
        return Transiciones(vacio, vacio, vacio, vacio, vacio, vacio, vacio)
    mun, orig, est, ten, dest = (np.concatenate(x).astype(np.int64) for x in zip(*partes))
    meses = fechas.month.to_numpy()[orig] - 1
    return Transiciones(mun, orig, organismo[mun], meses, est, ten, dest)


def _frecuencias(indice: np.ndarray, destino: np.ndarray, celdas: int) -> np.ndarray:
    conteo = np.bincount(indice * K + destino, minlength=celdas * K)
    return conteo.reshape(celdas, K).astype(float)


@dataclass
class ModeloMarkov:
    niveles: tuple[tuple[str, ...], ...]
    tamanos: dict[str, int]
    tabla: np.ndarray  # (celdas del último nivel, K)

    @classmethod
    def ajustar(cls, tr: Transiciones, niveles, n_organismos: int,
                suavizado: float = SUAVIZADO) -> "ModeloMarkov":
        tamanos = {"estado": K, "tendencia": 3, "temporada": 2, "mes": 12, "organismo": n_organismos}
        anterior, p = (), None
        for nivel in niveles:
            nuevas = nivel[len(anterior):]
            if nivel[: len(anterior)] != anterior or not nuevas:
                raise ValueError(f"Cada nivel debe extender al anterior: {anterior} -> {nivel}")
            celdas = int(np.prod([tamanos[v] for v in nivel]))
            indice = np.ravel_multi_index([getattr(tr, v) for v in nivel], [tamanos[v] for v in nivel])
            c = _frecuencias(indice, tr.destino, celdas)
            if p is None:
                p = (c + 1) / (c.sum(1, keepdims=True) + K)
            else:
                # Orden C: las variables nuevas van al final, así que el padre es celda // tamaño nuevo.
                padre = np.arange(celdas) // int(np.prod([tamanos[v] for v in nuevas]))
                p = (c + suavizado * p[padre]) / (c.sum(1, keepdims=True) + suavizado)
            anterior = nivel
        return cls(tuple(niveles), tamanos, p)

    def predecir(self, tr: Transiciones) -> np.ndarray:
        variables = self.niveles[-1]
        indice = np.ravel_multi_index([getattr(tr, v) for v in variables], [self.tamanos[v] for v in variables])
        return self.tabla[indice]


# --- Referencias simples -----------------------------------------------------------

def persistencia(estado: np.ndarray) -> np.ndarray:
    """'Todo sigue igual': probabilidad 1 a la categoría actual."""
    return np.eye(K)[estado]


def climatologia(entrenamiento: Transiciones, meses_destino_ent: np.ndarray, n_municipios: int,
                 municipio: np.ndarray, mes_destino: np.ndarray) -> np.ndarray:
    """Frecuencia histórica de cada categoría en ese municipio y ese mes del año."""
    c = _frecuencias(entrenamiento.municipio * 12 + meses_destino_ent, entrenamiento.destino, n_municipios * 12)
    p = (c + 0.5) / (c.sum(1, keepdims=True) + 0.5 * K)
    return p[municipio * 12 + mes_destino]


# --- Métricas -----------------------------------------------------------------------

def rps(prob: np.ndarray, observado: np.ndarray) -> float:
    """Ranked Probability Score medio (0 = perfecto). Penaliza más fallar por varias categorías."""
    acumulada = prob.cumsum(1)
    real = np.eye(K)[observado].cumsum(1)
    return float(((acumulada - real) ** 2).sum(1).mean() / (K - 1))


def brier_sequia(prob: np.ndarray, observado: np.ndarray) -> float:
    """Error cuadrático de la probabilidad del evento 'en sequía (D1 o peor)'."""
    p = prob[:, config.UMBRAL_SEQUIA:].sum(1)
    o = (observado >= config.UMBRAL_SEQUIA).astype(float)
    return float(((p - o) ** 2).mean())


def acierto(prob: np.ndarray, observado: np.ndarray) -> float:
    return float((prob.argmax(1) == observado).mean())


def calibracion(prob: np.ndarray, observado: np.ndarray, intervalos: int = 10) -> list[dict]:
    """Diagrama de confiabilidad del evento 'en sequía': por cada rango de probabilidad
    pronosticada, la frecuencia con que de verdad hubo sequía."""
    p = prob[:, config.UMBRAL_SEQUIA:].sum(1)
    o = observado >= config.UMBRAL_SEQUIA
    rango = np.minimum((p * intervalos).astype(int), intervalos - 1)
    salida = []
    for i in range(intervalos):
        dentro = rango == i
        if dentro.any():
            salida.append({
                "desde": i / intervalos,
                "hasta": (i + 1) / intervalos,
                "pronosticada": round(float(p[dentro].mean()), 4),
                "observada": round(float(o[dentro].mean()), 4),
                "casos": int(dentro.sum()),
            })
    return salida


def _metricas(prob: np.ndarray, y: np.ndarray) -> dict:
    return {"rps": rps(prob, y), "brier_sequia": brier_sequia(prob, y), "acierto": acierto(prob, y),
            "calibracion": calibracion(prob, y)}


# --- Evaluación con origen móvil ------------------------------------------------------

def _organismos(monitor: Monitor) -> tuple[np.ndarray, int]:
    nombres = sorted(monitor.municipios["organismo"].unique())
    mapa = {n: i for i, n in enumerate(nombres)}
    return monitor.municipios["organismo"].map(mapa).to_numpy(np.int64), len(nombres)


def _evaluar(monitor: Monitor, tr: Transiciones, h: int, n_org: int, origenes: range,
             candidatos: dict, con_referencias: bool) -> tuple[dict, int]:
    """Pronostica cada origen entrenando solo con transiciones cuyo destino (t + h) ya se
    conocía en ese origen. Devuelve métricas por modelo y el número de casos."""
    meses = monitor.fechas.month.to_numpy()
    meses_dest = meses[tr.origen + h] - 1
    n_mun = len(monitor.municipios)
    probs: dict[str, list] = {n: [] for n in candidatos}
    if con_referencias:
        probs.update(persistencia=[], climatologia=[])
    observado = []
    for t0 in origenes:
        entrenar = tr.origen + h <= t0
        prueba = tr.origen == t0
        ent, pr = tr.filtrar(entrenar), tr.filtrar(prueba)
        for nombre, niveles in candidatos.items():
            probs[nombre].append(ModeloMarkov.ajustar(ent, niveles, n_org).predecir(pr))
        if con_referencias:
            probs["persistencia"].append(persistencia(pr.estado))
            probs["climatologia"].append(
                climatologia(ent, meses_dest[entrenar], n_mun, pr.municipio, meses_dest[prueba])
            )
        observado.append(pr.destino)
    y = np.concatenate(observado)
    return {n: _metricas(np.concatenate(p), y) for n, p in probs.items()}, int(len(y))


def evaluar(monitor: Monitor, h: int, origenes: int = ORIGENES,
            min_entrenamiento: int = MIN_REPORTES_ENTRENAMIENTO) -> dict:
    inicio = inicio_quincenal(monitor.fechas)
    organismo, n_org = _organismos(monitor)
    tr = construir_transiciones(monitor.codigos, monitor.fechas, organismo, h, inicio)
    ultimo = len(monitor.fechas) - h - 1  # último origen con destino conocido
    prueba = range(ultimo - origenes + 1, ultimo + 1)
    # La validación termina h reportes antes de la prueba: así ningún destino usado
    # para elegir el modelo cae dentro de la ventana de prueba.
    validacion = range(prueba.start - h - origenes, prueba.start - h)
    if validacion.start < inicio + min_entrenamiento:
        return {"horizonte": h, "suficiente": False, "motivo": "historia quincenal insuficiente"}

    fecha = lambda i: monitor.fechas[i].date().isoformat()  # noqa: E731
    val, _ = _evaluar(monitor, tr, h, n_org, validacion, CANDIDATOS, con_referencias=False)
    orden = list(CANDIDATOS)  # del más simple al más complejo
    elegido = min(orden, key=lambda n: (round(val[n]["rps"], 5), orden.index(n)))

    pru, casos = _evaluar(monitor, tr, h, n_org, prueba, {elegido: CANDIDATOS[elegido]}, con_referencias=True)
    modelo = pru.pop(elegido)
    habilidad = {n: 1 - modelo["rps"] / m["rps"] for n, m in pru.items()}
    return {
        "horizonte": h,
        "suficiente": True,
        "validacion": {"desde": fecha(validacion.start), "hasta": fecha(validacion.stop - 1),
                       "rps": {n: m["rps"] for n, m in val.items()}},
        "elegido": elegido,
        "prueba": {"desde": fecha(prueba.start), "hasta": fecha(prueba.stop - 1), "origenes": len(prueba),
                   "casos": casos, "modelo": modelo, "referencias": pru},
        "habilidad_rps": habilidad,
        "publicable": all(v > 0 for v in habilidad.values()),
    }


def pronosticar(monitor: Monitor, h: int, niveles) -> dict:
    """Entrena con toda la historia y pronostica h reportes después del último."""
    inicio = inicio_quincenal(monitor.fechas)
    organismo, n_org = _organismos(monitor)
    tr = construir_transiciones(monitor.codigos, monitor.fechas, organismo, h, inicio)
    modelo = ModeloMarkov.ajustar(tr, niveles, n_org)
    t = len(monitor.fechas) - 1
    estado, tendencia, valido = estado_actual(monitor.codigos, t)
    n = len(estado)
    actual = Transiciones(np.arange(n), np.full(n, t), organismo, np.full(n, monitor.fechas[t].month - 1),
                          estado, tendencia, np.zeros(n, dtype=np.int64))
    prob = modelo.predecir(actual)
    claves = monitor.municipios["cvegeo"].to_numpy()
    return {
        "fecha_objetivo": siguientes_fechas(monitor.fechas[-1], h)[-1].date().isoformat(),
        "probabilidades": {claves[i]: [round(float(x), 3) for x in prob[i]] for i in np.flatnonzero(valido)},
    }


def ejecutar(monitor: Monitor) -> dict:
    """Evalúa cada horizonte; solo se incluyen probabilidades de los que pasan la prueba."""
    resultado = {"horizontes": []}
    for h, etiqueta in HORIZONTES.items():
        prueba = evaluar(monitor, h)
        entrada = {"horizonte": h, "etiqueta": etiqueta, "evaluacion": prueba,
                   "publicado": bool(prueba.get("publicable"))}
        if entrada["publicado"]:
            entrada.update(pronosticar(monitor, h, CANDIDATOS[prueba["elegido"]]))
        resultado["horizontes"].append(entrada)
    return resultado

