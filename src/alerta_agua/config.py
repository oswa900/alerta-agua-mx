"""Constantes del proyecto: fuentes, rutas y categorías del Monitor de Sequía."""

from pathlib import Path

URL_MONITOR = (
    "https://smn.conagua.gob.mx/tools/RESOURCES/"
    "Monitor%20de%20Sequia%20en%20Mexico/MunicipiosSequia.xlsx"
)
PAGINA_MONITOR = (
    "https://smn.conagua.gob.mx/es/climatologia/monitor-de-sequia/monitor-de-sequia-en-mexico"
)
URL_SITIO = "https://oswa900.github.io/alerta-agua-mx/"
URL_INEGI_MUN = "https://gaia.inegi.org.mx/wscatgeo/v2/geo/mgem/{ent:02d}"
N_ENTIDADES = 32

CACHE = Path("cache")
SALIDA = Path("salida")
WEB = Path(__file__).resolve().parents[2] / "web"  # plantilla del sitio, junto al código

# Código numérico = índice. En el archivo del SMN una celda vacía significa "sin sequía".
CATEGORIAS = ["Sin sequía", "D0", "D1", "D2", "D3", "D4"]
NOMBRES_CATEGORIA = [
    "Sin sequía",
    "Anormalmente seco",
    "Sequía moderada",
    "Sequía severa",
    "Sequía extrema",
    "Sequía excepcional",
]
N_CAT = len(CATEGORIAS)
SIN_DATO = -1  # celda rechazada en la validación

# D0 no es sequía: el SMN lo define como "anormalmente seco".
UMBRAL_SEQUIA = 2  # D1 o peor
UMBRAL_SEVERA = 3  # D2 o peor

# El SMN publica cada ~15 días; con más de este atraso la página avisa.
DIAS_ATRASO_AVISO = 25

# Si se rechaza más de esta fracción de celdas, el archivo probablemente cambió de formato.
MAX_FRACCION_RECHAZO = 0.01

# Nombres de los 13 organismos de cuenca por su clave. El archivo trae el nombre
# con la codificación dañada, así que se usa la clave romana.
ORGANISMOS = {
    "I": "Península de Baja California",
    "II": "Noroeste",
    "III": "Pacífico Norte",
    "IV": "Balsas",
    "V": "Pacífico Sur",
    "VI": "Río Bravo",
    "VII": "Cuencas Centrales del Norte",
    "VIII": "Lerma-Santiago-Pacífico",
    "IX": "Golfo Norte",
    "X": "Golfo Centro",
    "XI": "Frontera Sur",
    "XII": "Península de Yucatán",
    "XIII": "Aguas del Valle de México",
}
