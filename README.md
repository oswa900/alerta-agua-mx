# Alerta de Agua MX

[![CI](https://github.com/oswa900/alerta-agua-mx/actions/workflows/ci.yml/badge.svg)](https://github.com/oswa900/alerta-agua-mx/actions/workflows/ci.yml)
[![Actualización](https://github.com/oswa900/alerta-agua-mx/actions/workflows/actualizar.yml/badge.svg)](https://github.com/oswa900/alerta-agua-mx/actions/workflows/actualizar.yml)

**¿Tu municipio está en sequía? ¿Desde cuándo? ¿Es normal para la época? ¿Va a seguir así?** Alerta de Agua MX responde esas preguntas para los 2,478 municipios de México, con la historia completa desde 2003 y un pronóstico a uno y tres meses. Se actualiza sola cada día con datos abiertos del Servicio Meteorológico Nacional (SMN-CONAGUA) y de INEGI.

**Página:** https://oswa900.github.io/alerta-agua-mx/

![Portada: el titular con las personas en sequía junto al mapa de México coloreado por categoría de sequía](docs/capturas/portada.png)

## Por qué existe

La sequía en México no es algo excepcional. En abril de 2011 llegó a municipios donde vive el 88.6% de la población. En 2022 Monterrey tuvo cortes de agua con sus presas casi vacías. En el reporte del 15 de noviembre de 2026, 21.2 millones de personas viven en municipios con sequía.

Los datos para seguirla son públicos: el SMN publica el Monitor de Sequía dos veces al mes. El problema es cómo salen: una hoja de cálculo de 2,478 filas y más de 400 columnas, sin mapa, sin buscador y sin contexto. Para saber si tu municipio está en sequía hay que encontrar su fila, ir hasta la última columna y descifrar un código del 0 al 5. Si quieres saber si eso es normal o si va a empeorar, no hay dónde verlo.

Este proyecto convierte ese archivo en una página que se usa desde el celular, y cuida que lo que muestra sea correcto: valida cada dato, calcula las cifras dos veces por caminos distintos y solo publica el pronóstico si demuestra que es mejor que suponer que todo sigue igual.

## Para quién es

| Si eres… | Te sirve para… |
|---|---|
| **Cualquier persona** | Buscar tu municipio (o usar tu ubicación) y ver si está en sequía, desde cuándo, si es normal para la época y qué tan probable es que siga. |
| **Periodista** | Ver qué municipios entraron o salieron de sequía en el último reporte, suscribirte al feed, descargar los datos y compartir un enlace a una vista exacta (municipio, fecha y capa). |
| **Protección civil, organismos de agua o productores** | Ver qué municipios que hoy no están en sequía tienen más probabilidad de entrar en los próximos meses, y cuánta gente vive ahí. |
| **Estudiante o investigador** | Descargar toda la historia en CSV y revisar las reglas de validación y la evaluación del pronóstico, documentadas en [docs/DISENO.md](docs/DISENO.md). |

## Qué puedes hacer

### Buscar tu municipio

Escribe su nombre o usa «Mi ubicación» (la ubicación no sale de tu equipo). Verás su categoría actual, desde cuándo está así, cuánto tiempo ha pasado en sequía desde 2003, si es normal para esta época del año, una franja con toda su historia y el pronóstico. Puedes descargar su historia en CSV.

![Panel de Monterrey junto al mapa acercado a su municipio](docs/capturas/municipio.png)

### Ver qué cambió en el último reporte

Los municipios que entraron a sequía, los que empeoraron y los que salieron, los más poblados primero. Cada uno se abre en el mapa con un clic. Lo mismo llega por [feed Atom](https://oswa900.github.io/alerta-agua-mx/feed.xml) con cada reporte nuevo.

![Tres listas: entraron a sequía, empeoraron y salieron de sequía](docs/capturas/cambios.png)

### Comparar municipios

Hasta cuatro historias alineadas en el tiempo, para ver si las sequías llegan juntas. La comparación queda guardada en el enlace.

![Franjas de historia de Monterrey, Hermosillo y Mexicali una debajo de otra](docs/capturas/comparar.png)

### Ver cómo se ve en las presas

Imágenes de presas en sequía, cada una con la categoría que tenía su municipio ese día y un botón para verlo en el mapa en esa fecha.

![Presa El Palote casi vacía y la Presa La Boca vista por satélite](docs/capturas/presas.jpg)

### Revisar qué tan confiable es el pronóstico

La página muestra contra qué se comparó el pronóstico, cuánto mejor fue y si sus probabilidades se cumplen: cuando dice 30%, ¿pasa cerca de 30% de las veces?

![Tablas de evaluación y diagramas de calibración del pronóstico a uno y tres meses](docs/capturas/pronostico.png)

### Usarla en el celular, de día o de noche

Funciona desde 320 px de ancho y sigue el modo claro u oscuro del sistema.

<p align="center"><img src="docs/capturas/movil.png" width="560" alt="La página en un celular, en modo claro y en modo oscuro"></p>

### Compartirla

Cada actualización genera la vista previa que aparece al mandar el enlace por WhatsApp o redes, con el dato del último reporte.

![Vista previa para compartir: titular y mapa del último reporte](docs/capturas/compartir.png)

<details>
<summary><strong>Lista completa de funciones</strong></summary>

- **El mapa abre la página**, con el dato principal del último reporte como titular. Tiene línea de tiempo desde 2003 (se puede reproducir), una capa de cambio en un año y capas de probabilidad a ~1 y ~3 meses.
- **Panel por municipio:** categoría actual, racha, tiempo en sequía desde 2003, su sequía más larga, si es normal para la época, historia completa, pronóstico y descarga de su historia en CSV. Se llega por búsqueda, por clic o con «Mi ubicación».
- **Qué cambió desde el reporte anterior:** municipios que entraron a sequía, que empeoraron y que salieron, los más poblados primero.
- **Feed Atom** (`feed.xml`) con un resumen de cada reporte, para seguir el monitor desde un lector de feeds.
- **Comparar municipios:** hasta cuatro historias alineadas en el tiempo.
- **Así se ve en las presas:** dos imágenes de presas en sequía (El Palote en León y La Boca en Monterrey), cada una con la categoría que tenía su municipio ese día y un botón para verlo en el mapa en esa fecha.
- **Vista previa al compartir:** `compartir.png` se genera en cada actualización con el mapa y el titular del último reporte.
- **Alerta temprana:** municipios que hoy no están en sequía, ordenados por probabilidad de entrar, y cuánta gente se espera que entre.
- **Historia por entidad:** la gráfica de población por categoría para todo el país o para cualquier estado, con su pico histórico.
- **Tablas por entidad y por organismo de cuenca**, las sequías más largas en curso y los municipios con más tiempo en sequía desde 2003.
- **Evaluación del pronóstico** con su diagrama de calibración: si dice 30%, ¿ocurre cerca de 30% de las veces?
- **Enlaces que guardan la vista** (municipio, capa, fecha y comparación), p. ej. `#m=19039&fecha=2011-04-30` o `#comparar=19039,26030`.
- Aviso junto al titular si el SMN lleva más de 25 días sin publicar.

</details>

## Estado

Funciona con datos reales: descarga, validación, cruce con INEGI, KPIs, pronóstico, página y actualización diaria con GitHub Actions.

Resultado del procesamiento del reporte del **15 de noviembre de 2026**:

- **21.2 millones de personas** (16.8% de la población) viven en municipios en sequía (D1 a D4); 4.1 millones en sequía severa o peor.
- **521 municipios** en sequía. Contra el 31 de octubre, 17 entraron y 126 salieron.
- Tabasco tiene a 95% de su población en sequía y Quintana Roo a 81%. En Sonora, Puerto Peñasco suma 52 reportes seguidos en sequía (desde el 30 de septiembre de 2024).
- El pico histórico de la serie es abril de 2011, con 88.6% de la población en sequía.
- Validación: 0 celdas rechazadas y las 2,478 claves coinciden con INEGI.

Pronóstico, evaluado en los últimos ~2 años (48 reportes por horizonte, 118,944 pronósticos):

| Horizonte | Modelo elegido en validación | RPS vs persistencia | RPS vs climatología | Acierto de la categoría |
|---|---|---|---|---|
| ~1 mes | Markov + tendencia + temporada | 18% mejor | 65% mejor | 82% (persistencia: 82%) |
| ~3 meses | Markov + tendencia + temporada | 23% mejor | 40% mejor | 74% (persistencia: 72%) |

A un mes, el modelo acierta la categoría igual que «todo sigue igual». Su ventaja está en dar probabilidades bien calibradas: dice cuándo un cambio es probable en lugar de apostar todo a una sola categoría.

## Fuentes

| Fuente | Qué aporta | Acceso |
|---|---|---|
| [Monitor de Sequía de México](https://smn.conagua.gob.mx/es/climatologia/monitor-de-sequia/monitor-de-sequia-en-mexico) (SMN-CONAGUA) | `MunicipiosSequia.xlsx`: categoría por municipio y fecha desde 2003 (quincenal desde 2014) | Descarga directa |
| INEGI, servicio del Catálogo Único de Claves Geoestadísticas | Límites municipales (Marco Geoestadístico, dic. 2025) y población (Censo 2020) | `gaia.inegi.org.mx/wscatgeo/v2/geo/mgem/{entidad}` |

**Presas: pendiente.** El almacenamiento diario de presas de CONAGUA (SINA y SIH) está detrás de un firewall antibots que responde 403 a clientes automáticos, y no encontré una copia oficial descargable. No se intentó saltar el bloqueo. Ver [docs/DISENO.md](docs/DISENO.md#presas).

## Cómo funciona

```
descargar ──> validar ──> cruzar con INEGI ──> KPIs (DuckDB = pandas) ──> pronóstico (validación → prueba) ──> sitio estático
```

- **Validación con motivos.** Cada fila o celda rechazada queda en `rechazos.csv` con su motivo: clave inconsistente o duplicada, o categoría desconocida. Si se rechaza más de 1% de las celdas, el proceso se detiene, porque probablemente el archivo cambió de formato. Las reglas están en [docs/DISENO.md](docs/DISENO.md#validacion).
- **KPIs verificados.** Las agregaciones se calculan en SQL con DuckDB (`src/alerta_agua/sql/`) y otra vez en pandas. Si no coinciden, el proceso se detiene.
- **Pronóstico honesto.** Hay cinco cadenas de Markov candidatas, de la más simple a la más detallada. Se elige una en una ventana de validación (2022-2024) y se prueba en otra posterior (2024-2026) contra persistencia y climatología, entrenando siempre solo con lo que se sabía en cada fecha. Una prueba automática verifica que no haya fuga de información.
- **Página sin servidor.** HTML, CSS y JS sin paso de build; Leaflet desde CDN con SRI. Tipografía Archivo, modo oscuro, paletas validadas para daltonismo, controles de 44 px, foco visible para teclado y sin animaciones si el sistema pide reducir movimiento.

## Uso local

Requiere Python 3.11 o 3.12.

```bash
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m alerta_agua descargar  # ~2 MB del SMN + ~100 MB de INEGI (solo la primera vez)
python -m alerta_agua procesar   # ~30 s; escribe salida/sitio/
python -m http.server -d salida/sitio 8000
pytest
```

## Estructura

```
src/alerta_agua/
  descarga.py     SMN e INEGI, con detección de páginas de bloqueo
  sequia.py       lectura y validación del xlsx
  geo.py          población, cruce de claves, simplificación de polígonos
  kpis.py, sql/   indicadores (DuckDB + verificación en pandas), cambios y rachas
  pronostico.py   cadenas de Markov, referencias, métricas, validación y prueba
  sitio.py        JSON/CSV para la página
  feed.py         feed Atom con un resumen por reporte
  imagen.py       imagen para compartir (og:image) con Pillow
  fuentes/        Archivo (SIL OFL 1.1), para la imagen
web/              página estática (index.html, estilo.css, app.js)
tests/            pytest con datos sintéticos (sin red)
docs/DISENO.md    decisiones, reglas de validación, modelo y limitaciones
```

## Despliegue

`actualizar.yml` corre cada día a las 09:00 (hora de la Ciudad de México), en cada cambio a `src/` o `web/`, y a mano desde la pestaña Actions. Descarga, procesa y publica en GitHub Pages; para un fork, activa *Settings → Pages → Source: GitHub Actions*. Si el SMN responde con una página de error, el paso falla con un mensaje claro y el sitio anterior sigue publicado.

GitHub desactiva los workflows programados después de 60 días sin actividad en el repositorio; se reactivan desde la pestaña Actions.

## Limitaciones

- A un municipio se le asigna una sola categoría aunque la sequía cubra solo parte de su territorio.
- La población es la del Censo 2020 para todos los años. Los 9 municipios creados después del censo no tienen población propia (sus habitantes siguen contados en el municipio de origen), así que el total nacional cuadra pero el reparto entre ellos no.
- Sequía meteorológica no es lo mismo que falta de agua en la llave: el abasto depende también de presas, acuíferos e infraestructura.
- El pronóstico usa solo la historia de la sequía, no pronósticos de lluvia. Es una probabilidad, no un aviso oficial.
- El SMN puede corregir reportes pasados; el sitio siempre refleja el archivo más reciente.

## Licencia

MIT. Los datos pertenecen a sus fuentes (SMN-CONAGUA e INEGI). Este proyecto es independiente y no está afiliado a esas instituciones.

Imágenes de `web/img/`, de Wikimedia Commons:
- Presa El Palote: foto de Juan Carlos Fonseca Mata, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Versión reducida, con la misma licencia.
- Presa La Boca: Unión Europea, imágenes Copernicus Sentinel-2, uso libre con atribución. Recortada.

La tipografía Archivo se distribuye con la [SIL Open Font License 1.1](src/alerta_agua/fuentes/OFL.txt).
