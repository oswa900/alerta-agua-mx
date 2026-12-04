// Alerta de Agua MX: página estática. Lee los JSON de datos/ y dibuja mapa, panel, serie y tablas.
const L = window.L;

// ---------- Formato ----------
const numero = new Intl.NumberFormat("es-MX");
const formatoFecha = new Intl.DateTimeFormat("es-MX", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const aTiempo = (iso) => Date.parse(`${iso}T00:00:00Z`);
const fecha = (iso) => formatoFecha.format(new Date(aTiempo(iso)));
const formatoMes = new Intl.DateTimeFormat("es-MX", { month: "long", timeZone: "UTC" });
const porcentaje = (x, d = 1) => `${x.toLocaleString("es-MX", { minimumFractionDigits: d, maximumFractionDigits: d })}%`;
const personas = (n) =>
  n >= 1e6 ? `${(n / 1e6).toLocaleString("es-MX", { maximumFractionDigits: 1 })} millones` : numero.format(n);
const escapar = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const $ = (id) => document.getElementById(id);
const sinMovimiento = matchMedia("(prefers-reduced-motion: reduce)");
const icono = (id) => `<svg class="icono" aria-hidden="true"><use href="#i-${id}"/></svg>`;

// ---------- Colores (tokens CSS, se releen si cambia el modo claro/oscuro) ----------
let color;
function leerColores() {
  const s = getComputedStyle(document.documentElement);
  const v = (n) => s.getPropertyValue(n).trim();
  color = {
    cat: [0, 1, 2, 3, 4, 5].map((i) => v(`--cat-${i}`)),
    prob: [0, 1, 2, 3, 4].map((i) => v(`--prob-${i}`)),
    cambio: [0, 1, 2, 3, 4].map((i) => v(`--cambio-${i}`)),
    sinDato: v("--sin-dato"),
    superficie: v("--superficie"),
    texto: v("--tinta"),
    reticula: v("--linea"),
    eje: v("--eje"),
  };
}
const muestra = (c) => `<i class="muestra" style="background:${c}"></i>`;

// ---------- Tooltip compartido (series, franja) ----------
const tip = $("tooltip");
function mostrarTip(html, x, y) {
  tip.innerHTML = html;
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  let izq = x + 14;
  let arr = y + 14;
  if (izq + r.width > innerWidth - 8) izq = x - r.width - 14;
  if (arr + r.height > innerHeight - 8) arr = y - r.height - 14;
  tip.style.left = `${izq}px`;
  tip.style.top = `${arr}px`;
}
const ocultarTip = () => (tip.hidden = true);

// ---------- Datos ----------
async function cargar(ruta) {
  const r = await fetch(ruta);
  if (!r.ok) throw new Error(`${ruta}: HTTP ${r.status}`);
  return r.json();
}

let geo, mun, res, pron;
try {
  [geo, mun, res, pron] = await Promise.all(
    ["datos/mapa.geojson", "datos/municipios.json", "datos/resumen.json", "datos/pronostico.json"].map(cargar),
  );
} catch (error) {
  $("meta").textContent = `No se pudieron cargar los datos (${error.message}).`;
  throw error;
}

leerColores();
const CATS = res.categorias;
const NOMBRES = res.nombres_categoria;
const FECHAS = mun.fechas;
const ULTIMO = FECHAS.length - 1;
const UMBRAL = 2; // D1: a partir de aquí es sequía
const porId = new Map(mun.municipios.map((m) => [m.id, m]));
const publicados = pron.horizontes.filter((h) => h.publicado);
const estado = { t: ULTIMO, capa: "observado", seleccionado: null, animacion: null };

const etiquetaCat = (c) => (c === 0 ? "Sin sequía" : `${NOMBRES[c]} (${CATS[c]})`);
const categoriaEn = (m, t) => (m.h[t] === "-" ? null : Number(m.h[t]));
const horizonte = () => publicados.find((h) => `h${h.horizonte}` === estado.capa);
function probSequia(m, h) {
  const p = h?.probabilidades[m.id];
  return p ? p.slice(UMBRAL).reduce((a, b) => a + b, 0) : null;
}
const binProb = (p) => Math.min(4, Math.floor(p * 5));

// ---------- Titular y resumen ----------
// El titular es el hallazgo del último reporte; las cifras van en prosa, no en tarjetas.
const fechaLarga = new Intl.DateTimeFormat("es-MX", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
function pintarEncabezado() {
  const n = res.nacional;
  const c = res.cambios;
  const pob = personas(n.poblacion_sequia);
  $("titular").textContent = `${pob}${n.poblacion_sequia >= 1e6 ? " de" : ""} personas viven en municipios con sequía`;
  let texto =
    `Así lo dice el reporte del Servicio Meteorológico Nacional al ${fechaLarga.format(new Date(aTiempo(res.ultima_fecha)))}: ` +
    `<strong>${numero.format(n.municipios_sequia)} de ${numero.format(n.municipios)} municipios</strong> están en sequía, ` +
    `el ${porcentaje((100 * n.poblacion_sequia) / n.poblacion)} de la población. ` +
    `En ${numero.format(n.municipios_severa)} es severa o peor, y ahí viven ${personas(n.poblacion_severa)}${n.poblacion_severa >= 1e6 ? " de" : ""} personas.`;
  if (c && c.fecha_anterior) {
    texto += ` Desde el ${fecha(c.fecha_anterior)} entraron ${numero.format(c.entraron_a_sequia)} municipios y salieron ${numero.format(c.salieron_de_sequia)}.`;
  }
  $("entrada").innerHTML = texto;
  if (res.atrasado) {
    $("aviso-atraso").hidden = false;
    $("aviso-atraso").textContent = `El SMN lleva ${numero.format(res.dias_desde_reporte)} días sin publicar un reporte nuevo; la situación actual puede ser distinta.`;
  }
  const generado = new Date(res.generado_utc).toLocaleString("es-MX", { dateStyle: "medium", timeStyle: "short" });
  $("meta").textContent = `Datos del SMN-CONAGUA e INEGI, procesados el ${generado}.`;
}

// ---------- Mapa ----------
const mapa = L.map("mapa", { preferCanvas: true, zoomSnap: 0.25, minZoom: 4, maxZoom: 11 });
mapa.attributionControl.setPrefix(false).addAttribution("Sequía: SMN-CONAGUA. Límites: INEGI");
const capasPorId = new Map();

// Capa "cambio en un año": categoría en t contra la misma fecha del año anterior.
const indicePorFecha = new Map(FECHAS.map((f, i) => [f, i]));
function haceUnAnio(t) {
  const f = FECHAS[t];
  const anterior = `${Number(f.slice(0, 4)) - 1}${f.slice(4)}`;
  if (indicePorFecha.has(anterior)) return indicePorFecha.get(anterior);
  // 29 de febrero y fin de mes: la fecha válida más cercana antes de la marca de un año
  let i = t;
  while (i > 0 && FECHAS[i] > anterior) i--;
  return FECHAS[i] <= anterior && aTiempo(anterior) - aTiempo(FECHAS[i]) < 20 * 864e5 ? i : null;
}
function cambioAnual(m, t) {
  const t0 = haceUnAnio(t);
  if (t0 === null) return null;
  const a = categoriaEn(m, t0);
  const b = categoriaEn(m, t);
  return a === null || b === null ? null : { antes: a, ahora: b, t0 };
}
const pasoCambio = (d) => Math.max(-2, Math.min(2, d)) + 2; // 0 mejoró mucho … 4 empeoró mucho
const capaConTiempo = () => estado.capa === "observado" || estado.capa === "cambio";

function relleno(m) {
  if (estado.capa === "cambio") {
    const c = cambioAnual(m, estado.t);
    return c === null ? color.sinDato : color.cambio[pasoCambio(c.ahora - c.antes)];
  }
  if (estado.capa === "observado") {
    const c = categoriaEn(m, estado.t);
    return c === null ? color.sinDato : color.cat[c];
  }
  const p = probSequia(m, horizonte());
  return p === null ? color.sinDato : color.prob[binProb(p)];
}

function estilo(f) {
  const m = porId.get(f.properties.id);
  const sel = f.properties.id === estado.seleccionado;
  return {
    fillColor: m ? relleno(m) : color.sinDato,
    fillOpacity: 1,
    color: sel ? color.texto : color.superficie,
    weight: sel ? 2.5 : 0.4,
  };
}

function contenidoTooltip(id) {
  const m = porId.get(id);
  if (!m) return "";
  let linea;
  if (estado.capa === "observado") {
    const c = categoriaEn(m, estado.t);
    linea = c === null ? "Sin dato válido" : `${muestra(color.cat[c])} ${etiquetaCat(c)}`;
    linea += `<br><span style="color:var(--tinta-2)">${fecha(FECHAS[estado.t])}</span>`;
  } else if (estado.capa === "cambio") {
    const c = cambioAnual(m, estado.t);
    linea =
      c === null
        ? "Sin dato para comparar"
        : `${fecha(FECHAS[c.t0])}: ${muestra(color.cat[c.antes])} ${CATS[c.antes]}<br>${fecha(FECHAS[estado.t])}: ${muestra(color.cat[c.ahora])} ${CATS[c.ahora]}`;
  } else {
    const h = horizonte();
    const p = probSequia(m, h);
    linea = p === null ? "Sin pronóstico" : `Probabilidad de sequía al ${fecha(h.fecha_objetivo)}: <b>${Math.round(p * 100)}%</b>`;
  }
  return `<strong>${escapar(m.n)}</strong><span style="color:var(--tinta-2)">${escapar(m.e)}</span><br>${linea}`;
}

const capa = L.geoJSON(geo, {
  style: estilo,
  onEachFeature(f, l) {
    const id = f.properties.id;
    capasPorId.set(id, l);
    l.bindTooltip(() => contenidoTooltip(id), { sticky: true, direction: "top", offset: [0, -10] });
    l.on({
      mouseover: (e) => {
        e.target.setStyle({ weight: 2, color: color.texto });
        e.target.bringToFront();
      },
      mouseout: (e) => {
        capa.resetStyle(e.target);
        if (estado.seleccionado) capasPorId.get(estado.seleccionado)?.bringToFront();
      },
      click: () => seleccionar(id),
    });
  },
}).addTo(mapa);
mapa.fitBounds(capa.getBounds(), { padding: [8, 8] });

function pintarLeyenda() {
  let html;
  if (estado.capa === "observado") {
    html = [0, 1, 2, 3, 4, 5].map((c) => `<span>${muestra(color.cat[c])}${etiquetaCat(c)}</span>`).join("");
  } else if (estado.capa === "cambio") {
    const nombres = ["Mejoró 2 o más categorías", "Mejoró 1", "Igual", "Empeoró 1", "Empeoró 2 o más"];
    html =
      `<span><b>Contra el ${fecha(FECHAS[haceUnAnio(estado.t)] ?? FECHAS[0])}:</b></span>` +
      nombres.map((n, i) => `<span>${muestra(color.cambio[i])}${n}</span>`).join("");
  } else {
    const rangos = ["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"];
    html =
      `<span><b>Probabilidad de sequía (D1–D4) al ${fecha(horizonte().fecha_objetivo)}:</b></span>` +
      rangos.map((r, i) => `<span>${muestra(color.prob[i])}${r}</span>`).join("") +
      `<span>${muestra(color.sinDato)}Sin pronóstico</span>`;
  }
  $("leyenda").innerHTML = html;
}

// Capas: observado + un botón por horizonte publicado
for (const h of publicados) {
  const b = document.createElement("button");
  b.type = "button";
  b.dataset.capa = `h${h.horizonte}`;
  b.setAttribute("aria-pressed", "false");
  b.textContent = `Probabilidad a ${h.etiqueta}`;
  $("capas").append(b);
}
function ponerCapa(id) {
  estado.capa = id;
  for (const x of $("capas").querySelectorAll("button")) x.setAttribute("aria-pressed", String(x.dataset.capa === id));
  $("tiempo").hidden = !capaConTiempo();
  detener();
  if (!capaConTiempo()) ponerFecha(ULTIMO);
  if (estado.capa === "cambio" && haceUnAnio(estado.t) === null) ponerFecha(ULTIMO);
  capa.setStyle(estilo);
  pintarLeyenda();
  guardarVista();
}
$("capas").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (b) ponerCapa(b.dataset.capa);
});

// La vista (municipio, capa y fecha) vive en el enlace, para poder compartirla.
function guardarVista() {
  const q = new URLSearchParams();
  if (estado.seleccionado) q.set("m", estado.seleccionado);
  if (estado.capa !== "observado") q.set("capa", estado.capa);
  if (capaConTiempo() && estado.t !== ULTIMO) q.set("fecha", FECHAS[estado.t]);
  if (comparados.length) q.set("comparar", comparados.join(","));
  const texto = q.toString().replaceAll("%2C", ","); // las comas se leen igual y el enlace queda legible
  history.replaceState(null, "", texto ? `#${texto}` : location.pathname + location.search);
}
// ---------- Orientación: sección actual en el menú y botón para volver al mapa ----------
const enlacesMenu = new Map(
  [...document.querySelectorAll('.barra-enlaces a[href^="#"]')].map((a) => [a.getAttribute("href").slice(1), a]),
);
const destinos = [...enlacesMenu.keys()].map((id) => document.getElementById(id)).filter(Boolean);
function marcarSeccion() {
  // La sección actual es la última cuyo título ya pasó bajo el menú fijo.
  const limite = document.querySelector(".barra").getBoundingClientRect().bottom + 80;
  let actual = destinos[0];
  for (const d of destinos) if (d.offsetParent && d.getBoundingClientRect().top <= limite) actual = d; // offsetParent: omite secciones ocultas
  // Al final de la página la última sección no alcanza a subir hasta el menú.
  if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4) actual = destinos.filter((d) => d.offsetParent).at(-1);
  for (const [id, a] of enlacesMenu) {
    if (id !== actual.id) {
      a.removeAttribute("aria-current");
    } else if (a.getAttribute("aria-current") !== "location") {
      a.setAttribute("aria-current", "location");
      // En celular el menú se desliza para que la sección actual quede a la vista.
      const lista = a.closest("ul");
      lista.scrollLeft = a.offsetLeft - (lista.clientWidth - a.offsetWidth) / 2;
    }
  }
  $("volver-mapa").hidden = $("mapa-seccion").getBoundingClientRect().bottom > 0;
}
let pendiente = false;
addEventListener(
  "scroll",
  () => {
    if (pendiente) return;
    pendiente = true;
    requestAnimationFrame(() => {
      pendiente = false;
      marcarSeccion();
    });
  },
  { passive: true },
);

$("copiar-enlace").addEventListener("click", async () => {
  guardarVista();
  try {
    await navigator.clipboard.writeText(location.href);
    $("copiado").textContent = "Enlace copiado";
  } catch {
    $("copiado").textContent = "Copia la dirección de la barra del navegador";
  }
  setTimeout(() => ($("copiado").textContent = ""), 2500);
});

// Línea de tiempo
const deslizador = $("deslizador");
deslizador.max = ULTIMO;
deslizador.value = ULTIMO;
function ponerFecha(t) {
  estado.t = t;
  deslizador.value = t;
  $("fecha-mapa").textContent = fecha(FECHAS[t]);
  capa.setStyle(estilo);
  if (estado.capa === "cambio") pintarLeyenda();
}
function detener() {
  clearInterval(estado.animacion);
  estado.animacion = null;
  guardarVista();
  $("reproducir").innerHTML = icono("play");
  $("reproducir").setAttribute("aria-label", "Reproducir la historia desde 2003");
}
deslizador.addEventListener("input", () => ponerFecha(Number(deslizador.value)));
deslizador.addEventListener("change", guardarVista);
$("reproducir").addEventListener("click", () => {
  if (estado.animacion) return detener();
  if (estado.t >= ULTIMO) ponerFecha(estado.capa === "cambio" ? FECHAS.findIndex((_, t) => haceUnAnio(t) !== null) : 0);
  $("reproducir").innerHTML = icono("pausa");
  $("reproducir").setAttribute("aria-label", "Pausar");
  estado.animacion = setInterval(() => (estado.t >= ULTIMO ? detener() : ponerFecha(estado.t + 1)), 90);
});

// ---------- Panel de detalle ----------
// ¿Es normal para la época? Misma fecha del calendario (día 15 o fin de mes) en años anteriores.
function contextoEstacional(m) {
  const ultima = FECHAS[ULTIMO];
  const mes = ultima.slice(5, 7);
  const esFin = Number(ultima.slice(8, 10)) > 15;
  let anios = 0;
  let enSequia = 0;
  for (let t = 0; t < ULTIMO; t++) {
    const f = FECHAS[t];
    if (f.slice(5, 7) !== mes || Number(f.slice(8, 10)) > 15 !== esFin || m.h[t] === "-") continue;
    anios++;
    if (Number(m.h[t]) >= UMBRAL) enSequia++;
  }
  if (!anios) return "";
  const hoy = categoriaEn(m, ULTIMO) >= UMBRAL;
  const raro = hoy ? enSequia / anios < 0.25 : enSequia / anios > 0.75;
  const nota = hoy ? (raro ? "Es poco común para esta época." : "") : raro ? "Lo normal en esta época sería estar en sequía." : "";
  const nombreMes = formatoMes.format(new Date(aTiempo(ultima)));
  const corte = esFin ? `A fines de ${nombreMes}` : `Al 15 de ${nombreMes}`;
  return `${corte} de años anteriores, estuvo en sequía <strong>${enSequia} de ${anios}</strong> años. ${nota}`;
}

function descargarHistoria(m) {
  const filas = ["fecha,categoria"];
  for (let t = 0; t <= ULTIMO; t++) filas.push(`${FECHAS[t]},${m.h[t] === "-" ? "" : CATS[Number(m.h[t])]}`);
  const enlace = document.createElement("a");
  filas.push("");
  enlace.href = URL.createObjectURL(new Blob([filas.join("\n")], { type: "text/csv" }));
  enlace.download = `sequia_${m.id}_${m.n.normalize("NFD").replace(/[^\w]+/g, "_")}.csv`;
  enlace.click();
  URL.revokeObjectURL(enlace.href);
}

// Antes de 2014 hay un reporte al mes y después dos, así que contar reportes sobrepesaría
// los años recientes: cada reporte vale los días hasta el siguiente.
const DIAS = FECHAS.map((f, i) => (i < ULTIMO ? (aTiempo(FECHAS[i + 1]) - aTiempo(f)) / 864e5 : 15));
function tiempoEnSequia(m) {
  let total = 0;
  let seco = 0;
  let largo = { dias: 0, desde: -1, hasta: -1 };
  let actual = { dias: 0, desde: -1 };
  for (let t = 0; t <= ULTIMO; t++) {
    const c = categoriaEn(m, t);
    if (c !== null) total += DIAS[t];
    if (c !== null && c >= UMBRAL) {
      seco += DIAS[t];
      if (actual.desde < 0) actual = { dias: 0, desde: t };
      actual.dias += DIAS[t];
      if (actual.dias > largo.dias) largo = { dias: actual.dias, desde: actual.desde, hasta: t };
    } else actual = { dias: 0, desde: -1 };
  }
  return { fraccion: total ? seco / total : 0, largo };
}
function anios(dias) {
  const meses = Math.max(1, Math.round(dias / 30.44));
  if (meses < 24) return meses === 1 ? "1 mes" : `${meses} meses`;
  return `${(dias / 365.25).toLocaleString("es-MX", { maximumFractionDigits: 1 })} años`;
}

function racha(m) {
  let n = 0;
  for (let t = ULTIMO; t >= 0 && m.h[t] !== "-" && Number(m.h[t]) >= UMBRAL; t--) n++;
  return n;
}

function franja(m, ancho) {
  const alto = 26;
  const t0 = aTiempo(FECHAS[0]);
  const t1 = aTiempo(FECHAS[ULTIMO]) + 15 * 864e5;
  const x = (t) => ((t - t0) / (t1 - t0)) * ancho;
  let rects = "";
  for (let i = 0; i <= ULTIMO; i++) {
    const a = x(aTiempo(FECHAS[i]));
    const b = i < ULTIMO ? x(aTiempo(FECHAS[i + 1])) : ancho;
    const c = categoriaEn(m, i);
    rects += `<rect x="${a.toFixed(2)}" y="0" width="${Math.max(0.6, b - a).toFixed(2)}" height="${alto}" fill="${c === null ? color.sinDato : color.cat[c]}"/>`;
  }
  const primero = Number(FECHAS[0].slice(0, 4));
  const ultimo = Number(FECHAS[ULTIMO].slice(0, 4));
  let marcas = "";
  for (let a = Math.ceil(primero / 5) * 5; a <= ultimo; a += 5) {
    const px = x(Date.UTC(a, 0, 1));
    marcas += `<line x1="${px}" x2="${px}" y1="${alto}" y2="${alto + 4}" stroke="${color.eje}"/><text x="${px}" y="${alto + 15}" text-anchor="middle">${a}</text>`;
  }
  return `<svg class="franja" width="${ancho}" height="46" role="img" aria-label="Historia de sequía de ${escapar(m.n)} desde ${primero}">${rects}${marcas}</svg>`;
}

function indiceEnX(px, ancho) {
  const t0 = aTiempo(FECHAS[0]);
  const t1 = aTiempo(FECHAS[ULTIMO]) + 15 * 864e5;
  const t = t0 + (px / ancho) * (t1 - t0);
  let lo = 0;
  let hi = ULTIMO;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (aTiempo(FECHAS[mid]) <= t) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

function pintarDetalle(m) {
  const c = categoriaEn(m, ULTIMO);
  const r = racha(m);
  const historia = tiempoEnSequia(m);
  let situacion;
  if (r > 0) {
    situacion = `En sequía desde el <strong>${fecha(FECHAS[ULTIMO - r + 1])}</strong> (${r} reportes seguidos).`;
  } else {
    let t = ULTIMO;
    while (t >= 0 && !(m.h[t] !== "-" && Number(m.h[t]) >= UMBRAL)) t--;
    situacion = t >= 0 ? `Última vez en sequía: <strong>${fecha(FECHAS[t])}</strong>.` : "No ha estado en sequía desde 2003.";
  }
  const pronosticos = publicados
    .map((h) => {
      const p = h.probabilidades[m.id];
      if (!p) return "";
      const total = p.slice(UMBRAL).reduce((a, b) => a + b, 0);
      const segmentos = p
        .map((v, i) => (v >= 0.005 ? `<span style="width:${(v * 100).toFixed(1)}%;background:${color.cat[i]}" title="${etiquetaCat(i)}: ${Math.round(v * 100)}%"></span>` : ""))
        .join("");
      return `<div class="barra-prob" role="img" aria-label="Probabilidad por categoría">${segmentos}</div>
        <p class="prob-texto">Al ${fecha(h.fecha_objetivo)} (${h.etiqueta}): <strong>${Math.round(total * 100)}%</strong> de probabilidad de sequía (D1–D4)</p>`;
    })
    .join("");
  const pob = m.p === null ? "sin población propia en el Censo 2020" : `${numero.format(m.p)} habitantes (Censo 2020)`;

  $("detalle").innerHTML = `
    <h2 class="detalle-nombre">${escapar(m.n)}</h2>
    <p class="detalle-sub">${escapar(m.e)}, cuenca ${escapar(m.o)}.<br>${pob}</p>
    <p class="insignia">${muestra(c === null ? color.sinDato : color.cat[c])}${c === null ? "Sin dato válido" : etiquetaCat(c)}</p>
    <p class="dato">${situacion}</p>
    <p class="dato">En sequía el <strong>${porcentaje(100 * historia.fraccion, 0)}</strong> del tiempo desde 2003${
      historia.largo.dias ? `; la más larga duró ${anios(historia.largo.dias)} (${fecha(FECHAS[historia.largo.desde])} a ${fecha(FECHAS[historia.largo.hasta])})` : ""
    }.</p>
    <p class="dato">${contextoEstacional(m)}</p>
    <h3>Historia, ${FECHAS[0].slice(0, 4)}–${FECHAS[ULTIMO].slice(0, 4)}</h3>
    <div id="franja"></div>
    ${pronosticos ? `<h3>Pronóstico</h3>${pronosticos}` : ""}
    <div class="detalle-acciones">
      <button type="button" class="boton" id="descargar-municipio">${icono("descarga")}Descargar su historia (CSV)</button>
      <button type="button" class="boton" id="comparar-este">${icono("comparar")}Comparar con otros</button>
    </div>`;
  $("descargar-municipio").addEventListener("click", () => descargarHistoria(m));
  $("comparar-este").addEventListener("click", () => {
    agregarComparacion(m.id);
    $("t-comparar").scrollIntoView({ behavior: sinMovimiento.matches ? "auto" : "smooth" });
  });
  montarFranja($("franja"), m);
}

function montarFranja(contenedor, m) {
  const ancho = Math.max(220, contenedor.clientWidth);
  contenedor.innerHTML = franja(m, ancho);
  const svg = contenedor.querySelector("svg");
  svg.addEventListener("mousemove", (e) => {
    const i = indiceEnX(e.offsetX, ancho);
    const ci = categoriaEn(m, i);
    mostrarTip(`<strong>${escapar(m.n)}, ${fecha(FECHAS[i])}</strong>${ci === null ? "Sin dato" : `${muestra(color.cat[ci])} ${etiquetaCat(ci)}`}`, e.clientX, e.clientY);
  });
  svg.addEventListener("mouseleave", ocultarTip);
}

function seleccionar(id, { volar = false } = {}) {
  const m = porId.get(id);
  if (!m) return;
  estado.seleccionado = id;
  capa.setStyle(estilo);
  const l = capasPorId.get(id);
  l?.bringToFront();
  if (volar && l) {
    if (sinMovimiento.matches) mapa.fitBounds(l.getBounds(), { maxZoom: 8 });
    else mapa.flyToBounds(l.getBounds(), { maxZoom: 8, duration: 0.6 });
  }
  $("buscador").value = `${m.n}, ${m.e}`;
  guardarVista();
  pintarDetalle(m);
}

// Búsqueda por nombre
const porEtiqueta = new Map();
$("lista-municipios").innerHTML = mun.municipios
  .map((m) => {
    const etiqueta = `${m.n}, ${m.e}`;
    porEtiqueta.set(etiqueta.toLowerCase(), m.id);
    return `<option value="${escapar(etiqueta)}"></option>`;
  })
  .join("");
function buscarId(texto) {
  const q = texto.trim().toLowerCase();
  if (!q) return null;
  if (porEtiqueta.has(q)) return porEtiqueta.get(q);
  for (const [k, v] of porEtiqueta) if (k.startsWith(q)) return v;
  return null;
}
function buscar() {
  const id = buscarId($("buscador").value);
  if (id) seleccionar(id, { volar: true });
}
$("buscador").addEventListener("change", buscar);
$("buscador").addEventListener("keydown", (e) => e.key === "Enter" && buscar());

// Mi ubicación: punto en polígono sobre la geometría simplificada
function enAnillo(anillo, x, y) {
  let dentro = false;
  for (let i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
    const [xi, yi] = anillo[i];
    const [xj, yj] = anillo[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) dentro = !dentro;
  }
  return dentro;
}
function municipioEn(lng, lat) {
  for (const f of geo.features) {
    const g = f.geometry;
    const poligonos = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
    if (poligonos.some((p) => enAnillo(p[0], lng, lat) && !p.slice(1).some((h) => enAnillo(h, lng, lat)))) return f.properties.id;
  }
  return null;
}
$("ubicacion").addEventListener("click", () => {
  const aviso = $("aviso-ubicacion");
  const decir = (t) => ((aviso.hidden = false), (aviso.textContent = t));
  if (!navigator.geolocation) return decir("Tu navegador no permite obtener la ubicación.");
  decir("Buscando tu ubicación…");
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      const id = municipioEn(coords.longitude, coords.latitude);
      if (!id) return decir("Tu ubicación no está dentro de un municipio de México.");
      aviso.hidden = true;
      seleccionar(id, { volar: true });
    },
    () => decir("No se pudo obtener la ubicación (permiso denegado o sin señal)."),
    { enableHighAccuracy: false, timeout: 10000 },
  );
});

// ---------- Comparar municipios ----------
const MAX_COMPARAR = 4;
let comparados = [];
function agregarComparacion(id) {
  const aviso = $("comparar-aviso");
  aviso.hidden = true;
  if (comparados.includes(id)) return;
  if (comparados.length >= MAX_COMPARAR) {
    aviso.textContent = `Caben ${MAX_COMPARAR} municipios. Quita uno para agregar otro.`;
    aviso.hidden = false;
    return;
  }
  comparados.push(id);
  pintarComparacion();
  guardarVista();
}
function pintarComparacion() {
  const nodo = $("comparacion");
  if (!comparados.length) {
    nodo.innerHTML = `<p class="sub">Todavía no hay municipios. Escribe uno arriba o abre uno en el mapa y elige «Comparar con otros».</p>`;
    return;
  }
  nodo.innerHTML = comparados
    .map((id) => {
      const m = porId.get(id);
      const { fraccion, largo } = tiempoEnSequia(m);
      const c = categoriaEn(m, ULTIMO);
      return `<div class="comparado">
        <div class="comparado-cabeza">
          <p><strong>${escapar(m.n)}</strong> <span class="sub">${escapar(m.e)}</span></p>
          <button type="button" class="boton-icono quitar" data-id="${id}" aria-label="Quitar ${escapar(m.n)} de la comparación">${icono("no")}</button>
        </div>
        <div class="comparado-franja" data-id="${id}"></div>
        <p class="sub">Hoy: ${c === null ? "sin dato" : c === 0 ? "sin sequía" : `${NOMBRES[c].toLowerCase()} (${CATS[c]})`}. En sequía el ${porcentaje(100 * fraccion, 0)} del tiempo${
          largo.dias ? `; la más larga duró ${anios(largo.dias)}, hasta el ${fecha(FECHAS[largo.hasta])}` : ""
        }.</p>
      </div>`;
    })
    .join("");
  for (const f of nodo.querySelectorAll(".comparado-franja")) montarFranja(f, porId.get(f.dataset.id));
}
function agregarDesdeBuscador() {
  const id = buscarId($("comparar-buscador").value);
  if (!id) {
    $("comparar-aviso").textContent = "No encontré ese municipio. Elige uno de la lista.";
    $("comparar-aviso").hidden = false;
    return;
  }
  $("comparar-buscador").value = "";
  agregarComparacion(id);
}
$("comparar-agregar").addEventListener("click", agregarDesdeBuscador);
$("comparar-buscador").addEventListener("keydown", (e) => e.key === "Enter" && agregarDesdeBuscador());
$("comparacion").addEventListener("click", (e) => {
  const b = e.target.closest("button.quitar");
  if (!b) return;
  comparados = comparados.filter((x) => x !== b.dataset.id);
  pintarComparacion();
  guardarVista();
  $("comparar-buscador").focus();
});

// ---------- Fotos de presas: la categoría de su municipio en el reporte más cercano anterior ----------
for (const fig of document.querySelectorAll(".foto")) {
  const m = porId.get(fig.dataset.municipio);
  let t = FECHAS.length - 1;
  while (t > 0 && FECHAS[t] > fig.dataset.fecha) t--;
  if (!m) continue;
  const c = categoriaEn(m, t);
  const nombre = c === null ? "sin dato" : c === 0 ? "sin sequía" : `${NOMBRES[c].toLowerCase()} (${CATS[c]})`;
  const dato = fig.querySelector(".foto-dato");
  dato.innerHTML = `${muestra(c === null ? color.sinDato : color.cat[c])} En el reporte del ${fecha(FECHAS[t])}, ${escapar(m.n)} estaba en ${nombre}. `;
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = "boton";
  boton.innerHTML = `${icono("mapa")}Ver ${escapar(m.n)} en el mapa ese día`;
  boton.addEventListener("click", () => {
    if (estado.capa !== "observado") ponerCapa("observado");
    ponerFecha(t);
    $("mapa").scrollIntoView({ behavior: sinMovimiento.matches ? "auto" : "smooth", block: "center" });
    seleccionar(m.id, { volar: true });
  });
  dato.after(boton);
}

// ---------- Serie: área apilada de % de población por categoría (país o entidad) ----------
// Por entidad se calcula aquí, con la historia de cada municipio y su población del Censo 2020.
const seriesEntidad = new Map();
function serieDeEntidad(nombre) {
  if (seriesEntidad.has(nombre)) return seriesEntidad.get(nombre);
  const n = FECHAS.length;
  const pob = [0, 1, 2, 3, 4, 5].map(() => new Float64Array(n));
  const total = new Float64Array(n);
  for (const m of mun.municipios) {
    if (m.e !== nombre || !m.p) continue;
    for (let t = 0; t < n; t++) {
      const ch = m.h[t];
      if (ch === "-") continue;
      pob[Number(ch)][t] += m.p;
      total[t] += m.p;
    }
  }
  const serie = {
    fechas: FECHAS,
    pct_poblacion: pob.map((fila) => Array.from(fila, (v, t) => (total[t] ? Math.round((10000 * v) / total[t]) / 100 : 0))),
  };
  seriesEntidad.set(nombre, serie);
  return serie;
}
let entidadSerie = "";
const serieActual = () => (entidadSerie ? serieDeEntidad(entidadSerie) : res.serie);
const entidades = [...new Set(mun.municipios.map((m) => m.e))].sort((a, b) => a.localeCompare(b, "es"));
$("serie-entidad").insertAdjacentHTML("beforeend", entidades.map((e) => `<option>${escapar(e)}</option>`).join(""));
$("serie-entidad").addEventListener("change", (e) => {
  entidadSerie = e.target.value;
  pintarSerie();
  pintarTablaSerie();
});
function resumirSerie() {
  const s = serieActual();
  const total = s.fechas.map((_, i) => [2, 3, 4, 5].reduce((a, c) => a + s.pct_poblacion[c][i], 0));
  const pico = total.indexOf(Math.max(...total));
  const meses = total.filter((v) => v >= 50).length;
  $("serie-aviso").textContent =
    `${entidadSerie || "México"}: el pico fue el ${fecha(s.fechas[pico])}, con ${porcentaje(total[pico])} de la población en sequía. ` +
    `En ${numero.format(meses)} de ${numero.format(total.length)} reportes, la mitad o más de la población estuvo en sequía.`;
}
const CAPAS_SERIE = [5, 4, 3, 2, 1]; // de abajo hacia arriba: lo más grave en la base
function pintarLeyendaSerie() {
  $("leyenda-serie").innerHTML = [...CAPAS_SERIE].reverse().map((c) => `<span>${muestra(color.cat[c])}${etiquetaCat(c)}</span>`).join("");
}

function pintarSerie() {
  const cont = $("grafica");
  const W = cont.clientWidth;
  const H = cont.clientHeight;
  const m = { l: 44, r: 12, t: 12, b: 26 };
  const s = serieActual();
  resumirSerie();
  const tiempos = s.fechas.map(aTiempo);
  const n = tiempos.length;
  const base = new Array(n).fill(0);
  const bandas = CAPAS_SERIE.map((c) => {
    const y0 = base.slice();
    for (let i = 0; i < n; i++) base[i] += s.pct_poblacion[c][i];
    return { c, y0, y1: base.slice() };
  });
  const maxY = Math.min(100, Math.ceil(Math.max(...base) / 10) * 10 || 10);
  const paso = maxY > 50 ? 20 : 10;
  const x = (t) => m.l + ((t - tiempos[0]) / (tiempos[n - 1] - tiempos[0])) * (W - m.l - m.r);
  const y = (v) => H - m.b - (v / maxY) * (H - m.t - m.b);

  let svg = "";
  for (let v = 0; v <= maxY; v += paso) {
    svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 0 ? color.eje : color.reticula}"/>`;
    svg += `<text x="${m.l - 8}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`;
  }
  const a0 = new Date(tiempos[0]).getUTCFullYear();
  const a1 = new Date(tiempos[n - 1]).getUTCFullYear();
  const cadaAnios = Math.max(1, Math.ceil((a1 - a0) / Math.max(1, Math.floor((W - m.l - m.r) / 70))));
  for (let a = a0 + 1; a <= a1; a += cadaAnios) {
    const px = x(Date.UTC(a, 0, 1));
    svg += `<text x="${px}" y="${H - 6}" text-anchor="middle">${a}</text>`;
  }
  for (const b of bandas) {
    let d = `M${x(tiempos[0])},${y(b.y1[0])}`;
    for (let i = 1; i < n; i++) d += `L${x(tiempos[i]).toFixed(1)},${y(b.y1[i]).toFixed(1)}`;
    for (let i = n - 1; i >= 0; i--) d += `L${x(tiempos[i]).toFixed(1)},${y(b.y0[i]).toFixed(1)}`;
    svg += `<path d="${d}Z" fill="${color.cat[b.c]}" stroke="${color.superficie}" stroke-width="0.5"/>`;
  }
  svg += `<line id="cruz" y1="${m.t}" y2="${H - m.b}" stroke="${color.texto}" stroke-width="1" visibility="hidden"/>`;
  svg += `<rect id="zona" x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${H - m.t - m.b}" fill="transparent"/>`;
  cont.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Porcentaje de la población en cada categoría de sequía, ${a0} a ${a1}">${svg}</svg>`;

  const cruz = cont.querySelector("#cruz");
  const zona = cont.querySelector("#zona");
  zona.addEventListener("mousemove", (e) => {
    const t = tiempos[0] + ((e.offsetX - m.l) / (W - m.l - m.r)) * (tiempos[n - 1] - tiempos[0]);
    let i = 0;
    while (i < n - 1 && Math.abs(tiempos[i + 1] - t) < Math.abs(tiempos[i] - t)) i++;
    const px = x(tiempos[i]);
    cruz.setAttribute("x1", px);
    cruz.setAttribute("x2", px);
    cruz.setAttribute("visibility", "visible");
    const enSequia = [2, 3, 4, 5].reduce((a, c) => a + s.pct_poblacion[c][i], 0);
    const filas = [1, 2, 3, 4, 5]
      .map((c) => `<div class="fila"><span>${muestra(color.cat[c])}${CATS[c]}</span><span>${porcentaje(s.pct_poblacion[c][i])}</span></div>`)
      .join("");
    mostrarTip(`<strong>${fecha(s.fechas[i])}</strong><div class="fila"><span>En sequía (D1–D4)</span><b>${porcentaje(enSequia)}</b></div>${filas}`, e.clientX, e.clientY);
  });
  zona.addEventListener("mouseleave", () => {
    cruz.setAttribute("visibility", "hidden");
    ocultarTip();
  });
}

function pintarTablaSerie() {
  const s = serieActual();
  const desde = Math.max(0, s.fechas.length - 24);
  let html = `<thead><tr><th>Fecha</th>${[1, 2, 3, 4, 5].map((c) => `<th class="num">${CATS[c]}</th>`).join("")}<th class="num">En sequía (D1–D4)</th></tr></thead><tbody>`;
  for (let i = s.fechas.length - 1; i >= desde; i--) {
    const total = [2, 3, 4, 5].reduce((a, c) => a + s.pct_poblacion[c][i], 0);
    html += `<tr><td>${fecha(s.fechas[i])}</td>${[1, 2, 3, 4, 5].map((c) => `<td class="num">${porcentaje(s.pct_poblacion[c][i])}</td>`).join("")}<td class="num"><b>${porcentaje(total)}</b></td></tr>`;
  }
  $("tabla-serie").innerHTML = `${html}</tbody>`;
}

// ---------- Tablas ----------
let grupoTabla = "entidades";
$("agrupar").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  grupoTabla = b.dataset.grupo;
  for (const x of $("agrupar").querySelectorAll("button")) x.setAttribute("aria-pressed", String(x === b));
  pintarTablas();
});
function pintarTablas() {
  const filas = res[grupoTabla];
  const maxPct = Math.max(1, ...filas.map((e) => e.pct_sequia ?? 0));
  $("tabla-entidades").innerHTML =
    `<thead><tr><th>${grupoTabla === "entidades" ? "Entidad" : "Organismo de cuenca"}</th><th class="num">Personas en sequía</th><th class="num">% de la población</th><th class="num">Municipios en sequía</th><th>Peor categoría</th></tr></thead><tbody>` +
    filas
      .map(
        (e) => `<tr><td>${escapar(e.nombre)}</td><td class="num">${numero.format(e.poblacion_sequia)}</td>
        <td class="num"><span class="barra-celda"><i style="width:${(60 * (e.pct_sequia ?? 0)) / maxPct}px"></i>${e.pct_sequia === null ? "–" : porcentaje(e.pct_sequia)}</span></td>
        <td class="num">${numero.format(e.municipios_sequia)} de ${numero.format(e.municipios)}</td>
        <td><span class="insignia" style="font-weight:400;font-size:14px">${muestra(color.cat[e.categoria_max])}${CATS[e.categoria_max]}</span></td></tr>`,
      )
      .join("") +
    "</tbody>";

  pintarRachas();
}

let modoRachas = "curso";
let historico;
$("rachas-modo").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  modoRachas = b.dataset.modo;
  for (const x of $("rachas-modo").querySelectorAll("button")) x.setAttribute("aria-pressed", String(x === b));
  pintarRachas();
});
const insigniaCat = (c) =>
  c === null ? "–" : `<span class="insignia" style="font-weight:400;font-size:14px">${muestra(color.cat[c])}${CATS[c]}</span>`;
function pintarRachas() {
  if (modoRachas === "curso") {
    $("rachas-lead").textContent = "Municipios que llevan más tiempo seguido en sequía (D1 o peor) hasta el último reporte. Haz clic en uno para verlo en el mapa.";
    $("tabla-rachas").innerHTML =
      `<thead><tr><th>Municipio</th><th>En sequía desde</th><th class="num">Reportes seguidos</th><th>Hoy</th></tr></thead><tbody>` +
      (res.rachas.length
        ? res.rachas
            .map(
              (r) => `<tr class="clicable" data-id="${r.id}" tabindex="0"><td><span class="ir-mapa">${icono("ubicacion")}${escapar(r.nombre)}</span><br><span class="sub">${escapar(r.entidad)}</span></td>
            <td>${fecha(r.desde)}</td><td class="num">${numero.format(r.reportes)}</td><td>${insigniaCat(r.categoria)}</td></tr>`,
            )
            .join("")
        : `<tr><td colspan="4">Ningún municipio está en sequía en el último reporte.</td></tr>`) +
      "</tbody>";
    return;
  }
  historico ??= mun.municipios
    .map((m) => ({ m, ...tiempoEnSequia(m) }))
    .sort((a, b) => b.fraccion - a.fraccion || (b.m.p ?? 0) - (a.m.p ?? 0))
    .slice(0, 20);
  $("rachas-lead").textContent = `Municipios que han pasado más tiempo en sequía (D1 o peor) desde ${FECHAS[0].slice(0, 4)}, con su sequía más larga. Haz clic en uno para verlo en el mapa.`;
  $("tabla-rachas").innerHTML =
    `<thead><tr><th>Municipio</th><th class="num">Tiempo en sequía</th><th>La más larga</th><th>Hoy</th></tr></thead><tbody>` +
    historico
      .map(
        ({ m, fraccion, largo }) => `<tr class="clicable" data-id="${m.id}" tabindex="0"><td><span class="ir-mapa">${icono("ubicacion")}${escapar(m.n)}</span><br><span class="sub">${escapar(m.e)}</span></td>
          <td class="num">${porcentaje(100 * fraccion, 0)}</td>
          <td>${anios(largo.dias)}<br><span class="sub">${fecha(FECHAS[largo.desde])} a ${fecha(FECHAS[largo.hasta])}</span></td>
          <td>${insigniaCat(categoriaEn(m, ULTIMO))}</td></tr>`,
      )
      .join("") +
    "</tbody>";
}
function irAMunicipio(e) {
  const fila = e.target.closest("tr[data-id]");
  if (!fila || (e.type === "keydown" && e.key !== "Enter")) return;
  $("mapa").scrollIntoView({ behavior: sinMovimiento.matches ? "auto" : "smooth", block: "center" });
  seleccionar(fila.dataset.id, { volar: true });
}
$("tabla-rachas").addEventListener("click", irAMunicipio);
$("tabla-rachas").addEventListener("keydown", irAMunicipio);

// ---------- Qué cambió ----------
// Último reporte contra el anterior, solo con municipios válidos en ambos (igual que en el pipeline).
const MAX_CAMBIOS = 8;
function pintarCambios() {
  const grupos = { entraron: [], empeoraron: [], salieron: [] };
  for (const m of mun.municipios) {
    const a = categoriaEn(m, ULTIMO - 1);
    const b = categoriaEn(m, ULTIMO);
    if (a === null || b === null || a === b) continue;
    if (a < UMBRAL && b >= UMBRAL) grupos.entraron.push({ m, a, b });
    else if (a >= UMBRAL && b < UMBRAL) grupos.salieron.push({ m, a, b });
    else if (a >= UMBRAL && b > a) grupos.empeoraron.push({ m, a, b });
  }
  const titulos = {
    entraron: ["Entraron a sequía", "Ninguno entró a sequía."],
    empeoraron: ["Ya en sequía y empeoraron", "Ninguno en sequía empeoró."],
    salieron: ["Salieron de sequía", "Ninguno salió de sequía."],
  };
  $("cambios-lead").innerHTML =
    `Del ${fecha(FECHAS[ULTIMO - 1])} al ${fecha(FECHAS[ULTIMO])}, los más poblados primero. ` +
    `Para recibir esto con cada reporte, suscríbete al <a href="feed.xml">feed</a>.`;
  $("cambios").innerHTML = Object.entries(grupos)
    .map(([clave, lista]) => {
      lista.sort((x, y) => (y.m.p ?? 0) - (x.m.p ?? 0));
      const [titulo, vacio] = titulos[clave];
      const resto = lista.length - MAX_CAMBIOS;
      const items = lista
        .slice(0, MAX_CAMBIOS)
        .map(
          ({ m, a, b }) => `<li><button type="button" class="ir-mapa" data-id="${m.id}" title="Ver en el mapa">${icono("ubicacion")}${escapar(m.n)}</button>
            <span class="sub">${escapar(m.e)}. De ${CATS[a] === "Sin sequía" ? "sin sequía" : CATS[a]} a ${CATS[b] === "Sin sequía" ? "sin sequía" : CATS[b]}</span></li>`,
        )
        .join("");
      return `<div><h3>${titulo}: ${numero.format(lista.length)}</h3>${
        lista.length ? `<ul class="lista-cambios">${items}</ul>${resto > 0 ? `<p class="sub">y ${numero.format(resto)} más</p>` : ""}` : `<p class="sub">${vacio}</p>`
      }</div>`;
    })
    .join("");
}
$("cambios").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-id]");
  if (!b) return;
  $("mapa").scrollIntoView({ behavior: sinMovimiento.matches ? "auto" : "smooth", block: "center" });
  seleccionar(b.dataset.id, { volar: true });
});

// ---------- Alerta temprana ----------
// Municipios fuera de sequía hoy, ordenados por probabilidad de estar en sequía en el horizonte.
let horizonteAlerta = publicados[0]?.horizonte;
function pintarAlerta() {
  if (!publicados.length) return;
  $("alerta").hidden = false;
  const h = publicados.find((x) => x.horizonte === horizonteAlerta);
  const candidatos = [];
  let esperadas = 0;
  for (const m of mun.municipios) {
    const c = categoriaEn(m, ULTIMO);
    const p = probSequia(m, h);
    if (c === null || c >= UMBRAL || p === null) continue;
    esperadas += p * (m.p ?? 0);
    candidatos.push({ m, c, p });
  }
  candidatos.sort((a, b) => b.p - a.p || (b.m.p ?? 0) - (a.m.p ?? 0));
  const maximo = candidatos.length ? Math.round(candidatos[0].p * 100) : 0;
  const esperadasTexto = personas(Math.round(esperadas / 1e4) * 1e4);
  $("alerta-lead").textContent =
    `Hoy ${numero.format(candidatos.length)} municipios no están en sequía. Para el ${fecha(h.fecha_objetivo)}, el más expuesto tiene ${maximo}% de probabilidad de entrar, ` +
    `y en conjunto se esperan unas ${esperadasTexto}${esperadas >= 1e6 ? " de" : ""} personas más en sequía (probabilidad por habitantes). ` +
    "El modelo agrupa por categoría, tendencia y temporada, así que muchos municipios comparten probabilidad; entre ellos se ordena por población.";
  const otros = publicados.filter((x) => x !== h);
  $("tabla-alerta").innerHTML =
    `<thead><tr><th>Municipio</th><th>Hoy</th><th class="num">Habitantes</th><th class="num">Probabilidad a ${h.etiqueta}</th>${otros.map((o) => `<th class="num">A ${o.etiqueta}</th>`).join("")}</tr></thead><tbody>` +
    candidatos
      .slice(0, 15)
      .map(({ m, c, p }) => {
        const celda = (v) =>
          v === null ? "–" : `<span class="prob-celda"><i style="width:${Math.round(v * 60)}px;background:${color.prob[binProb(v)]}"></i>${Math.round(v * 100)}%</span>`;
        return `<tr class="clicable" data-id="${m.id}" tabindex="0"><td><span class="ir-mapa">${icono("ubicacion")}${escapar(m.n)}</span><br><span class="sub">${escapar(m.e)}</span></td>
          <td><span class="insignia" style="font-weight:400;font-size:15px">${muestra(color.cat[c])}${c === 0 ? "Sin sequía" : CATS[c]}</span></td>
          <td class="num">${m.p === null ? "–" : numero.format(m.p)}</td><td class="num">${celda(p)}</td>
          ${otros.map((o) => `<td class="num">${celda(probSequia(m, o))}</td>`).join("")}</tr>`;
      })
      .join("") +
    "</tbody>";
  $("alerta-horizonte").innerHTML = publicados
    .map((x) => `<button type="button" data-h="${x.horizonte}" aria-pressed="${x === h}">A ${x.etiqueta}</button>`)
    .join("");
}
$("alerta-horizonte").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  horizonteAlerta = Number(b.dataset.h);
  pintarAlerta();
});
$("tabla-alerta").addEventListener("click", irAMunicipio);
$("tabla-alerta").addEventListener("keydown", irAMunicipio);

// ---------- Evaluación del pronóstico ----------
function pintarEvaluacion() {
  const fmt3 = (v) => v.toLocaleString("es-MX", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  const nombreRef = { persistencia: "Persistencia", climatologia: "Climatología" };
  $("evaluacion").innerHTML = pron.horizontes
    .map((h) => {
      const e = h.evaluacion;
      if (!e.suficiente) return `<article class="tarjeta"><h3>A ${h.etiqueta}</h3><p>${escapar(e.motivo)}</p></article>`;
      const p = e.prueba;
      const filas = [["Modelo elegido", p.modelo], ...Object.entries(p.referencias).map(([k, v]) => [nombreRef[k] ?? k, v])]
        .map(([n, v]) => `<tr><td>${n}</td><td class="num">${fmt3(v.rps)}</td><td class="num">${fmt3(v.brier_sequia)}</td><td class="num">${porcentaje(100 * v.acierto, 0)}</td></tr>`)
        .join("");
      const mejora = Object.entries(e.habilidad_rps)
        .map(([k, v]) => `${v > 0 ? "mejor" : "peor"} que ${(nombreRef[k] ?? k).toLowerCase()} en ${porcentaje(Math.abs(100 * v), 0)}`)
        .join(" y ");
      const candidatos = Object.entries(e.validacion.rps)
        .sort((a, b) => a[1] - b[1])
        .map(([n, v]) => `<tr><td>${n === e.elegido ? `<b>${escapar(n)}</b>` : escapar(n)}</td><td class="num">${fmt3(v)}</td></tr>`)
        .join("");
      return `<article class="tarjeta">
        <h3>A ${h.etiqueta}</h3>
        <p class="estado ${h.publicado ? "si" : "no"}">${h.publicado ? `${icono("ok")}Publicado, para el ${fecha(h.fecha_objetivo)}` : `${icono("no")}No publicado`}</p>
        <p>Modelo: Markov ${escapar(e.elegido)}. En la prueba (${p.origenes} reportes, ${fecha(p.desde)} a ${fecha(p.hasta)}; ${numero.format(p.casos)} pronósticos) fue ${mejora}.</p>
        <div class="tabla-desplazable"><table><thead><tr><th></th><th class="num">RPS</th><th class="num">Brier sequía</th><th class="num">Acierto</th></tr></thead><tbody>${filas}</tbody></table></div>
        ${p.modelo.calibracion ? `<h4 class="calibracion-titulo">¿Las probabilidades se cumplen?</h4>
        <p>Cada punto agrupa los pronósticos con una probabilidad de sequía parecida. Si cae sobre la diagonal, lo pronosticado ocurrió con esa frecuencia.</p>
        <div class="calibracion" data-h="${h.horizonte}"></div>` : ""}
        <details class="como-tabla"><summary>Candidatos comparados en validación (${fecha(e.validacion.desde)} a ${fecha(e.validacion.hasta)})</summary>
          <table><thead><tr><th>Candidato</th><th class="num">RPS</th></tr></thead><tbody>${candidatos}</tbody></table></details>
      </article>`;
    })
    .join("");
  for (const nodo of document.querySelectorAll(".calibracion")) {
    const h = pron.horizontes.find((x) => String(x.horizonte) === nodo.dataset.h);
    pintarCalibracion(nodo, h.evaluacion.prueba.modelo.calibracion);
  }
}

// Diagrama de confiabilidad: probabilidad pronosticada contra frecuencia observada.
function pintarCalibracion(nodo, tramos) {
  const W = Math.max(240, nodo.clientWidth);
  const H = 240;
  const m = { l: 40, r: 20, t: 10, b: 36 };
  const x = (v) => m.l + v * (W - m.l - m.r);
  const y = (v) => H - m.b - v * (H - m.t - m.b);
  let svg = "";
  for (const v of [0, 0.25, 0.5, 0.75, 1]) {
    svg += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 0 ? color.eje : color.reticula}"/>`;
    svg += `<text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v * 100}%</text>`;
    svg += `<text x="${x(v)}" y="${H - m.b + 16}" text-anchor="middle">${v * 100}%</text>`;
  }
  svg += `<text x="${(m.l + W - m.r) / 2}" y="${H - 4}" text-anchor="middle">Probabilidad pronosticada</text>`;
  svg += `<line x1="${x(0)}" y1="${y(0)}" x2="${x(1)}" y2="${y(1)}" stroke="${color.eje}" stroke-dasharray="4 4"/>`;
  svg += `<polyline points="${tramos.map((t) => `${x(t.pronosticada)},${y(t.observada)}`).join(" ")}" fill="none" stroke="${color.prob[3]}" stroke-width="2"/>`;
  svg += tramos
    .map((t, i) => `<circle data-i="${i}" cx="${x(t.pronosticada)}" cy="${y(t.observada)}" r="5" fill="${color.prob[3]}" stroke="${color.superficie}" stroke-width="2"/>`)
    .join("");
  nodo.innerHTML = `<svg width="${W}" height="${H}" role="img" aria-label="Diagrama de calibración del pronóstico">${svg}</svg>`;
  nodo.querySelector("svg").addEventListener("mousemove", (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - r.left;
    let i = 0;
    for (let k = 1; k < tramos.length; k++) if (Math.abs(x(tramos[k].pronosticada) - px) < Math.abs(x(tramos[i].pronosticada) - px)) i = k;
    const t = tramos[i];
    mostrarTip(
      `<strong>Pronosticado entre ${Math.round(t.desde * 100)}% y ${Math.round(t.hasta * 100)}%</strong>` +
        `Hubo sequía en ${porcentaje(100 * t.observada)} de ${numero.format(t.casos)} casos (promedio pronosticado: ${porcentaje(100 * t.pronosticada)}).`,
      e.clientX,
      e.clientY,
    );
  });
  nodo.querySelector("svg").addEventListener("mouseleave", ocultarTip);
}

// ---------- Arranque ----------
function pintarTodo() {
  capa.setStyle(estilo);
  pintarLeyenda();
  pintarLeyendaSerie();
  pintarSerie();
  pintarTablas();
  pintarAlerta();
  pintarEvaluacion();
  if (estado.seleccionado) pintarDetalle(porId.get(estado.seleccionado));
  pintarComparacion();
}
pintarEncabezado();
pintarCambios();
ponerFecha(ULTIMO);
pintarTablaSerie();
pintarTodo();

const vista = new URLSearchParams(location.hash.slice(1));
if (vista.get("capa") === "cambio" || publicados.some((h) => `h${h.horizonte}` === vista.get("capa"))) ponerCapa(vista.get("capa"));
if (capaConTiempo() && FECHAS.includes(vista.get("fecha"))) ponerFecha(FECHAS.indexOf(vista.get("fecha")));
comparados = (vista.get("comparar") ?? "").split(",").filter((id) => porId.has(id)).slice(0, MAX_COMPARAR);
pintarComparacion();
if (porId.has(vista.get("m"))) seleccionar(vista.get("m"), { volar: true });
marcarSeccion();

matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
  leerColores();
  pintarTodo();
});
let espera;
new ResizeObserver(() => {
  clearTimeout(espera);
  espera = setTimeout(() => {
    pintarSerie();
    pintarComparacion();
  }, 120);
}).observe($("grafica"));
