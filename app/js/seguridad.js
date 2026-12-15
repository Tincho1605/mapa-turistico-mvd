// Capa opcional "Información de seguridad": denuncias históricas por barrio (heredada del piloto).
// Apagada por defecto. Nunca etiqueta barrios como seguros o peligrosos.
import { TXT_SEG } from "./i18n_seguridad.js";
import { esc, fmt } from "./util.js";

const HORAS = { dia: "06:00–12:59", tarde: "13:00–19:59", noche: "20:00–23:59", madrugada: "00:00–05:59" };
const RANGO = { dia: [6, 12], tarde: [13, 19], noche: [20, 23], madrugada: [0, 5] };
const COLOR = { bajo: "#3f9a4b", medio: "url(#pat-medio)", alto: "url(#pat-alto)", insuficiente: "url(#pat-insuf)" };
const BORDE = { bajo: "#256030", medio: "#8a6510", alto: "#7a1a13", insuficiente: "#5f5f5f" };

export function horaMontevideo() {
  try { return Number(new Intl.DateTimeFormat("en-GB", { timeZone: "America/Montevideo", hour: "2-digit", hour12: false }).format(new Date())) % 24; }
  catch { return new Date().getHours(); }
}
const franjaDeHora = (h) => (h <= 5 ? "madrugada" : h <= 12 ? "dia" : h <= 19 ? "tarde" : "noche");
const enFranja = (h, f) => h >= RANGO[f][0] && h <= RANGO[f][1];

export function crearSeguridad({ mapa, datos, geo, lang, alAbrirBarrio }) {
  const st = { lang, franja: franjaDeHora(horaMontevideo()), capa: null, activa: false };
  const T = () => TXT_SEG[st.lang] || TXT_SEG.es;
  const t = (k) => { const v = T()[k]; return v === undefined ? TXT_SEG.es[k] : v; };

  function nivelDe(cod) {
    const b = datos.barrios[cod];
    if (b.homicidios && b.homicidios.nivel === "alto") return "alto";
    return b.franjas[st.franja].nivel;
  }
  function estilo(f) {
    const n = nivelDe(String(f.properties.codigo));
    const z = mapa.getZoom();
    return { fillColor: COLOR[n], fillOpacity: z <= 13 ? 0.42 : z === 14 ? 0.3 : 0.18, color: BORDE[n], weight: 1.5, opacity: 0.8 };
  }
  function patrones(svg) {
    if (!svg || svg.querySelector("#pat-medio")) return;
    const ns = "http://www.w3.org/2000/svg";
    const defs = document.createElementNS(ns, "defs");
    // contenido estático (sin datos externos)
    defs.innerHTML =
      '<pattern id="pat-medio" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#e9b52c"/><rect width="3" height="8" fill="#f6d77a"/></pattern>' +
      '<pattern id="pat-alto" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="#c8372d"/><path d="M0 0L8 8M8 0L0 8" stroke="#7a1a13" stroke-width="1.4"/></pattern>' +
      '<pattern id="pat-insuf" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#c4c4c4"/><circle cx="3" cy="3" r="1.2" fill="#5f5f5f"/></pattern>';
    svg.insertBefore(defs, svg.firstChild);
  }
  function activar(si) {
    st.activa = si;
    if (si && !st.capa) {
      mapa.createPane("seguridad"); mapa.getPane("seguridad").style.zIndex = 350;
      const renderer = L.svg({ padding: 0.5, pane: "seguridad" });
      st.capa = L.geoJSON(geo, { pane: "seguridad", renderer, style: estilo,
        onEachFeature: (f, c) => c.on("click", () => alAbrirBarrio(String(f.properties.codigo))) });
      st.capa.addTo(mapa); patrones(renderer._container);
      mapa.on("zoomend", () => st.capa && st.capa.setStyle(estilo));
      return;
    }
    if (si) st.capa.addTo(mapa); else if (st.capa) mapa.removeLayer(st.capa);
  }
  function setFranja(f) { st.franja = f; if (st.capa) st.capa.setStyle(estilo); }
  const periodo = () => { const p = datos.meta.periodo; return p.desde_texto && p.hasta_texto ? p.desde_texto + " – " + p.hasta_texto : (p.desde + " – " + p.hasta); };

  function leyendaHTML() {
    const ahora = franjaDeHora(horaMontevideo());
    return '<div class="franjas" role="group">' + ["dia", "tarde", "noche", "madrugada"].map((f) =>
      `<button type="button" data-franja="${f}" aria-pressed="${f === st.franja}" title="${HORAS[f]}">${esc(t(f))}${f === ahora ? " •" : ""}</button>`).join("") +
      "</div><ul>" + ["bajo", "medio", "alto", "insuficiente"].map((n) => `<li><span class="muestra ${n}"></span>${esc(t(n))}</li>`).join("") +
      `</ul><p class="nota sin-margen">${esc(t("disclaimer"))}</p>`;
  }

  function graficoHoras(v) {
    const max = Math.max(...v) || 1, h = 80;
    const barras = v.map((x, i) => {
      const alto = Math.max(2, Math.round(x / max * (h - 4)));
      return `<rect x="${i * 12 + 1}" y="${h - alto}" width="10" height="${alto}" rx="1.5" fill="${enFranja(i, st.franja) ? "#0f2a3d" : "#aeb7c2"}"/>`;
    }).join("");
    return `<svg class="grafico" viewBox="0 0 288 ${h}" preserveAspectRatio="none" role="img" aria-label="${esc(t("porHora"))}">${barras}</svg>`;
  }
  function ventanaPico(v) {
    let mejor = 0, ini = 0; const tot = v.reduce((a, b) => a + b, 0) || 1;
    for (let i = 0; i < 24; i++) { const s = v[i] + v[(i + 1) % 24] + v[(i + 2) % 24]; if (s > mejor) { mejor = s; ini = i; } }
    return { desde: ini, hasta: (ini + 3) % 24, pct: Math.round(mejor / tot * 100) };
  }
  function consejos(tipo, hom) {
    const c = t("consejos"); const l = [];
    if (hom === "alto") l.push(c.homicidios);
    if (tipo === "arrebato") l.push(c.arrebato[0], c.moto); else if (tipo === "rapina_transeunte") l.push(c.rapina_transeunte[0], c.rapina_transeunte[1]);
    l.push(st.franja === "noche" || st.franja === "madrugada" ? c.noche : c.arrebato[1]);
    return l.slice(0, 3);
  }
  // HTML de la ficha de seguridad de un barrio
  function fichaBarrio(cod) {
    const b = datos.barrios[cod]; if (!b) return "";
    const info = b.franjas[st.franja], nivel = nivelDe(cod), hom = b.homicidios ? b.homicidios.nivel : null;
    let h = `<div class="nivel-grande"><span class="muestra ${nivel}"></span><div><strong>${esc(t(nivel))}</strong><span class="cuando">${esc(t("cuando")[st.franja])} · ${HORAS[st.franja]}</span></div></div>`;
    if (hom) {
      h += `<ul class="dos-datos"><li><span>${esc(t("robosCalle"))}</span><b>${esc(t(info.nivel))}</b></li><li><span>${esc(t("homicidiosZona"))}</span><b>${esc(t(hom))}</b></li></ul>`;
      if (hom === "alto" && info.nivel !== "alto") h += `<p class="nota">${esc(t("rojoPorHomicidios"))}</p>`;
    }
    if (info.tipo_top) h += `<p>${esc(fmt(t("comun"), { tipo: t("tiposCortos")[info.tipo_top] }))}</p>`;
    const vp = ventanaPico(b.por_hora);
    h += graficoHoras(b.por_hora) + '<div class="ejes"><span>0 h</span><span>6 h</span><span>12 h</span><span>18 h</span><span>23 h</span></div>';
    h += `<p class="nota">${esc(vp.pct < 17 ? t("ventanaPareja") : fmt(t("ventana"), vp))}</p>`;
    h += `<h4>${esc(t("consejosTitulo"))}</h4><ul class="consejos">${consejos(info.tipo_top, hom).map((c) => `<li>${esc(c)}</li>`).join("")}</ul>`;
    h += `<p class="aviso-seg">${esc(t("disclaimer"))}</p><p class="nota">${esc(fmt(t("datosDe"), { periodo: periodo() }))}</p>`;
    return h;
  }
  function metodoHTML() {
    const m = t("metodo"), meta = datos.meta;
    const p = (k) => `<h4>${esc(m[k])}</h4><p class="nota">${esc(fmt(m[k + "Txt"], { desde: meta.periodo.desde_texto || meta.periodo.desde, hasta: meta.periodo.hasta_texto || meta.periodo.hasta,
      generado: meta.generado, min: meta.min_casos || 20, pct: meta.homicidios ? meta.homicidios.pct_ajuste_de_cuentas : "" }))}</p>`;
    return p("fuente") + p("periodo") + p("cuenta") + p("pinta") + p("homicidios") +
      `<h4>${esc(m.limites)}</h4><ul class="consejos">${m.limitesLista.map((x) => `<li>${esc(fmt(x, { sc: meta.sin_clasificar_excluidas || "" }))}</li>`).join("")}</ul>`;
  }
  return { activar, setFranja, leyendaHTML, fichaBarrio, metodoHTML, periodo, st, setLang: (l) => { st.lang = l; } };
}
