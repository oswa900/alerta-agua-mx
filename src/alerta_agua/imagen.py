"""Imagen para compartir (og:image): el mapa del último reporte con su titular.

Se dibuja con Pillow y la misma tipografía de la página (Archivo, OFL), así que la vista previa
que muestran WhatsApp o las redes cambia con cada reporte.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ANCHO, ALTO = 1200, 630
ESCALA = 2  # se dibuja al doble y se reduce: bordes suaves sin depender de antialiasing de Pillow
FUENTE = Path(__file__).parent / "fuentes" / "Archivo.ttf"

PAPEL = "#f3f5f2"
TINTA = "#17212b"
TINTA_2 = "#55616b"
MAR = "#dce8ef"
AGUA = "#1c5d99"
CATEGORIA = ["#e4e8e5", "#f0a860", "#e07b2e", "#bf561a", "#8e3a10", "#5a2208"]
SIN_DATO = "#c9cfcb"

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def personas(n: int) -> str:
    if n >= 1e6:
        return f"{n / 1e6:.1f} millones de"
    return f"{n:,}"


def _fuente(tamano: int, peso: int, anchura: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FUENTE), tamano * ESCALA)
    f.set_variation_by_axes([peso, anchura])  # ejes de Archivo: peso, anchura
    return f


def _partir(texto: str, fuente, ancho: int, dibujo: ImageDraw.ImageDraw) -> list[str]:
    lineas, actual = [], ""
    for palabra in texto.split():
        prueba = f"{actual} {palabra}".strip()
        if dibujo.textlength(prueba, font=fuente) <= ancho or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = palabra
    return lineas + [actual]


def _anillos(geometria: dict):
    if geometria["type"] == "Polygon":
        yield geometria["coordinates"][0]
    elif geometria["type"] == "MultiPolygon":
        for poligono in geometria["coordinates"]:
            yield poligono[0]


def compartir(ruta: Path, mapa: dict, categoria_por_id: dict[str, int | None],
              poblacion_sequia: int, fecha) -> None:
    s = ESCALA
    img = Image.new("RGB", (ANCHO * s, ALTO * s), PAPEL)
    d = ImageDraw.Draw(img)

    # Mapa a la derecha, sobre el mar, hasta los bordes.
    x0 = 560
    d.rectangle([x0 * s, 0, ANCHO * s, ALTO * s], fill=MAR)
    coslat = math.cos(math.radians(23.5))
    anillos = [(f["properties"]["id"], a) for f in mapa["features"] for a in _anillos(f["geometry"])]
    xs = [p[0] * coslat for _, a in anillos for p in a]
    ys = [p[1] for _, a in anillos for p in a]
    x_min, x_max, y_min, y_max = min(xs), max(xs), min(ys), max(ys)
    margen = 28
    caja_w, caja_h = ANCHO - x0 - 2 * margen, ALTO - 2 * margen
    k = min(caja_w / (x_max - x_min), caja_h / (y_max - y_min))
    ox = x0 + margen + (caja_w - k * (x_max - x_min)) / 2
    oy = margen + (caja_h - k * (y_max - y_min)) / 2
    for cvegeo, anillo in anillos:
        c = categoria_por_id.get(cvegeo)
        puntos = [((ox + k * (lon * coslat - x_min)) * s, (oy + k * (y_max - lat)) * s) for lon, lat in anillo]
        if len(puntos) >= 3:
            d.polygon(puntos, fill=SIN_DATO if c is None else CATEGORIA[c], outline=PAPEL)

    # Texto a la izquierda.
    izq, ancho_texto = 56, x0 - 56 - 40
    marca = _fuente(22, 700, 100)
    d.ellipse([izq * s, 60 * s, (izq + 14) * s, 74 * s], fill=AGUA)
    d.text(((izq + 24) * s, 56 * s), "Alerta de Agua MX", font=marca, fill=TINTA)

    titular = f"{personas(poblacion_sequia)} personas viven en municipios con sequía"
    for tamano in (60, 54, 48, 42):
        grande = _fuente(tamano, 800, 112)
        lineas = _partir(titular, grande, ancho_texto * s, d)
        if len(lineas) <= 5:
            break
    y = 150
    for linea in lineas:
        d.text((izq * s, y * s), linea, font=grande, fill=TINTA)
        y += int(tamano * 1.06)

    pie = _fuente(22, 400, 100)
    texto_fecha = f"Monitor de Sequía del SMN, reporte al {fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}"
    y += 24
    for linea in _partir(texto_fecha, pie, ancho_texto * s, d):
        d.text((izq * s, y * s), linea, font=pie, fill=TINTA_2)
        y += 30

    img.resize((ANCHO, ALTO), Image.LANCZOS).save(ruta, optimize=True)
