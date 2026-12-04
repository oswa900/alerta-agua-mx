# Diseño

Decisiones del proyecto y su razón. Para usarlo, ver el [README](../README.md).

## Fuentes

### Monitor de Sequía de México

`MunicipiosSequia.xlsx`, hoja `MUNICIPIOS`: una fila por municipio con 9 columnas de metadatos (clave, entidad, organismo y consejo de cuenca) y una columna por fecha de reporte.

- Del 31 de enero de 2003 a enero de 2014 el reporte es mensual (fin de mes). Desde el 15 de febrero de 2014 es quincenal (día 15 y fin de mes).
- Cada celda está vacía (sin sequía) o tiene D0, D1, D2, D3 o D4. Se codifican como 0 a 5.
- D0 («anormalmente seco») **no** cuenta como sequía. Los indicadores de «en sequía» usan D1 o peor y los de «severa», D2 o peor.
- El nombre del organismo de cuenca viene con la codificación dañada en el archivo (`Pac�fico`), así que se usa la clave romana (`CLV_OC`) y un diccionario propio.

### INEGI

`wscatgeo/v2/geo/mgem/{entidad}` devuelve un GeoJSON por entidad con polígonos en grados (WGS84) y población del Censo 2020. Se descargan las 32 entidades una vez y se guardan en `cache/inegi/` (~100 MB).

Para la página, los polígonos se simplifican (tolerancia 0.004°, ~400 m) y las coordenadas se redondean a 3 decimales. Queda un GeoJSON de 2.5 MB (580 KB comprimido).

### Presas

El objetivo original incluía el almacenamiento diario de las ~210 presas principales. Lo que se encontró el 3 de diciembre de 2026:

- `sinav30.conagua.gob.mx` (API de presas del SINA) y `sih.conagua.gob.mx` (Sistema de Información Hidrológica) están detrás de Incapsula: redirigen y luego responden 403 con una página de desafío.
- La API CKAN de `datos.gob.mx` responde 403 («Access Denied»).
- No apareció una copia oficial descargable. Solo hay PDFs semanales estatales (p. ej. Tamaulipas) y notas de prensa.

Saltarse un firewall antibots no es aceptable, así que las presas quedan fuera hasta encontrar una fuente oficial descargable. El diseño permite agregarlas: se cruzarían con municipios mediante organismo y consejo de cuenca, que ya vienen en el archivo de sequía.

## Validación

| Regla | Qué pasa si falla |
|---|---|
| Existen las columnas `CVE_CONCATENADA`, `CVE_ENT`, `CVE_MUN`, `NOMBRE_MUN`, `ENTIDAD`, `CLV_OC` | Error de formato: se detiene |
| Hay columnas de fecha, sin repetir y en orden | Error de formato: se detiene |
| La clave tiene 5 dígitos y es igual a `CVE_ENT` + `CVE_MUN` | Fila rechazada: «clave inconsistente» |
| La clave no se repite | Fila rechazada: «clave duplicada» |
| La celda está vacía o es D0-D4 (sin importar espacios ni mayúsculas) | Celda rechazada: «categoría desconocida» |
| Se rechaza como máximo 1% de las celdas | Se detiene: probablemente cambió el formato |

Una celda rechazada no cuenta en los indicadores, corta la racha del municipio y no se usa para entrenar el pronóstico. Las claves numéricas (p. ej. `1001`) se rellenan con ceros antes de validar.

Además, las claves del SMN se cruzan con las de INEGI. En la primera ejecución coincidieron las 2,478.

## Indicadores

Todos usan la población del Censo 2020 (0 si el municipio no tiene dato propio).

- **Serie nacional** (cada fecha): municipios en sequía y en sequía severa, y población por categoría.
- **Por entidad y por organismo de cuenca** (último reporte): municipios, municipios en sequía, población total, en sequía y en sequía severa, y la peor categoría.
- **Cambios** (último reporte contra el anterior, solo municipios válidos en ambos): entraron a sequía, salieron, empeoraron y mejoraron de categoría.
- **Rachas:** reportes consecutivos en sequía que terminan en el último reporte.

La serie y las agrupaciones se calculan en DuckDB (`sql/serie_nacional.sql`, `sql/por_grupo.sql`) y en pandas. Si `assert_frame_equal` encuentra cualquier diferencia, el proceso se detiene.

## Pronóstico

### Qué se pronostica

La distribución de probabilidad de la categoría de cada municipio dentro de *h* reportes quincenales: h = 2 (~1 mes) y h = 6 (~3 meses). Solo se usa el periodo quincenal (desde 2014), para que «un paso» signifique siempre lo mismo.

### Modelos

Son cadenas de Markov jerárquicas. Cada nivel añade variables al anterior y, en cada celda, mezcla sus frecuencias con las del nivel anterior. El peso del nivel anterior equivale a 50 observaciones:

```
p(celda) = (conteos + 50 · p(nivel anterior)) / (n + 50)
```

El primer nivel usa suavizado de Laplace. Variables disponibles:

- **estado:** categoría actual (6 valores).
- **tendencia:** mejoró, igual o empeoró contra el reporte anterior.
- **temporada:** lluvias (mayo a octubre) o secas.
- **mes:** mes del año.
- **organismo:** organismo de cuenca (13 valores).

Candidatos, del más simple al más complejo: solo estado; + tendencia; + tendencia y temporada; + tendencia y cuenca; + tendencia, mes y cuenca.

### Referencias

- **Persistencia:** probabilidad 1 a la categoría actual («todo sigue igual»).
- **Climatología:** frecuencia de cada categoría en ese municipio en el mismo mes del año, con suavizado.

### Protocolo

1. **Prueba:** los últimos 48 orígenes con destino conocido (~2 años).
2. **Validación:** los 48 orígenes anteriores, terminando *h* reportes antes de la prueba para que ningún destino de validación caiga dentro de ella.
3. En cada origen *t0* se entrena solo con transiciones cuyo destino (*t + h*) ya se conocía en *t0*. La prueba `test_sin_fuga_de_informacion` lo verifica, y falla si se introduce a propósito una fuga de un solo reporte.
4. En validación se elige el candidato con menor RPS; si hay empate, el más simple.
5. En prueba, el elegido debe tener menor RPS que persistencia y que climatología. Si no, ese horizonte no se publica, y la página muestra la evaluación sin probabilidades.
6. Si se publica, se reentrena con toda la historia y se pronostica desde el último reporte.

Métricas: **RPS** (Ranked Probability Score; considera el orden de las categorías, así que fallar por tres categorías cuesta más que por una), **Brier** del evento «en sequía (D1 o peor)» y **acierto** de la categoría más probable.

### Lo que se probó y no funcionó

La primera versión era un solo modelo con mes y cuenca, comparado contra persistencia, climatología y la cadena simple. A ~1 mes perdía 1.4% en RPS contra la cadena simple, y aumentar el suavizado no lo arreglaba. A ~3 meses ganaba en la ventana de prueba, pero perdía en la ventana anterior, o sea que no era estable. Con eso se pasó al protocolo de validación y prueba con varios candidatos.

Advertencia honesta: la lista de candidatos se definió después de ver ese primer resultado en la ventana de prueba. El riesgo de haber ajustado la lista a esa ventana es bajo, porque son cinco modelos simples y la elección se hace en otra ventana, pero existe. La forma de medirlo es seguir publicando la evaluación con cada reporte nuevo, que el modelo nunca vio.

## Página

- Sin build: `index.html`, `estilo.css` y `app.js` (módulo ES). Leaflet 1.9.4 desde unpkg con SRI.
- El mapa no usa teselas de fondo: solo los municipios, con el renderer canvas de Leaflet.
- Datos: `municipios.json` guarda la historia de cada municipio como texto de un carácter por reporte (`"0012345…"`, `-` si se rechazó). Son 1.3 MB (190 KB comprimido) para toda la historia, y permiten mover la línea de tiempo sin volver a descargar nada.
- Colores: las categorías usan una rampa naranja de un solo tono y la probabilidad una azul, ambas validadas como rampas ordinales en modo claro y oscuro (diferencia de luminosidad entre pasos y contraste con el fondo). «Sin sequía» es gris neutro. Toda leyenda lleva texto, nunca solo color.
- El tiempo en sequía de un municipio se pondera por días, no por reportes: antes de 2014 el SMN publicaba uno al mes y después dos, así que contar reportes daría el doble de peso a los años recientes. Cada reporte vale los días hasta el siguiente (15 el último).
- «Mi ubicación» busca el municipio con punto-en-polígono en el navegador; la ubicación no sale del equipo.

### Identidad visual

La primera versión de la portada se veía como cualquier tablero: una etiqueta naranja arriba, una pregunta como titular y una tira de cifras grandes. La rehice con estas reglas:

- **El mapa es la portada.** Lo primero que se ve es México sobre el mar, coloreado por sequía, junto al buscador. Nada de cifras sueltas en tarjetas.
- **El titular es el hallazgo del último reporte** («21.2 millones de personas viven en municipios con sequía») y se recalcula con cada actualización. El resto de los indicadores va en un párrafo, con las cifras clave en negritas.
- **Colores de carta topográfica:** papel gris verdoso (`#f3f5f2`), tinta azul pizarra (`#17212b`), mar azul pálido (`#dce8ef`) y azul hidrográfico (`#1c5d99`) para lo que se puede tocar. El naranja queda reservado para los datos de sequía, así que nunca compite con un botón.
- **Una sola familia tipográfica:** Archivo, que tiene eje de anchura. El titular va ancho y pesado (112 %, 800); las tablas usan la versión estrecha (85 %) para que quepan más columnas sin bajar el tamaño.
- **Sin adornos de plantilla:** sin etiquetas en mayúsculas sobre los títulos, sin separadores de punto medio, sin líneas finas entre secciones ni tarjetas con sombra. La única animación es la de la línea de tiempo, que la persona inicia.

### Imágenes

- Las fotos son de presas reales en sequía, con licencia libre, y cada una dice qué categoría tenía su municipio en el reporte anterior más cercano a la fecha de la imagen. Una tercera candidata (Presa Xolo, 2014) se descartó porque su municipio no estaba en sequía ese día: la foto contradecía los datos que la acompañaban.
- Nada de fotos genéricas de tierra agrietada: ilustran la palabra «sequía» pero no dicen nada de México ni de estos datos.
- `compartir.png` (1200×630) se dibuja con Pillow en cada actualización: el titular del último reporte y el mapa con los mismos colores de la página, en Archivo.
