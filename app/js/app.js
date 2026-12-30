// Descubrí Montevideo (guía independiente) — aplicación principal.
// Sin cuentas ni rastreo. La ubicación se usa solo en el dispositivo.
import { TXT, PAGINAS } from "./i18n.js";
import { $, esc, fmt, urlSegura, telSeguro, distancia, normalizar, almacen, debounce, gmapsLugar, gmapsNavegar, wazeNavegar, gmapsRuta, COMO_IR, PLAYAS_OFICIAL, icono, iconoLugar, CATS, abiertoAhora } from "./util.js";
import { crearSeguridad } from "./seguridad.js";
import { ACTIVAS, enZona, zonaDe } from "./zonas.js";
import { agrupar, tiempoHasta, estadoVisita, esTuristico, esFeriado, hora } from "./cerca.js";

const LIMITES = ACTIVAS.reduce((b, z) => b.extend(z.limites), L.latLngBounds(ACTIVAS[0].limites));   // incluye parte del Río de la Plata para poder ver la ciudad encima del panel
const CENTRO = [-34.9065, -56.1998]; // Plaza Independencia
const S = {
  lang: "es", lugares: [], porId: new Map(), geo: null, datosSeg: null, barriosInfo: {}, recorridos: [], paradas: null, metaLugares: null,
  filtros: { cats: new Set(), acc: false, barrio: null }, pos: null, vigia: null, marcaYo: null,
  favs: new Set(almacen.leer("favs", [])), miRec: almacen.leer("mirec", { ids: [], modo: "pie" }),
  ahora: { int: "comer", radio: 1000, abiertos: false, desde: "yo" }, ordenLug: [], colocacion: null, ubic: null,
  pila: [], vista: null, marcadores: new Map(), mostrados: new Map(), activo: null, mini: null, capaRuta: null, capaParadas: null, seg: null, mapa: null, capaLug: null,
};

// ---------- capas de servicios y complementarias (preferencias guardadas solo en el dispositivo) ----------
const SERV = ["comisaria", "hospital", "farmacia", "banio", "supermercado", "cajero", "cambio", "alojamiento", "alquiler_autos", "alquiler_bici", "estacionamiento", "terminal", "info_turistica"];
const TUR = CATS.filter((k) => k !== "servicios");
const CAPAS_INICIALES = { seg: false, paradas: false, serv: Object.fromEntries(SERV.map((k) => [k, false])) };   // todo apagado: al entrar se ve solo el mapa
function leerCapas() {
  const g = almacen.leer("capas");
  if (!g || g.v !== 2) return JSON.parse(JSON.stringify(CAPAS_INICIALES));   // v2: el mapa de denuncias pasó a estar apagado para todos
  return { seg: !!g.seg, paradas: !!g.paradas, serv: Object.fromEntries(SERV.map((k) => [k, !!g.serv?.[k]])) };
}
const guardarCapas = () => almacen.guardar("capas", { v: 2, ...S.capas });
S.capas = leerCapas();

// ---------- idioma ----------
const tr = (k, l = S.lang) => k.split(".").reduce((o, x) => (o == null ? o : o[x]), TXT[l]);
const t = (k, o) => { let v = tr(k); if (v === undefined && S.lang !== "es") v = tr(k, "en"); if (v === undefined) v = tr(k, "es"); return o ? fmt(v, o) : v; };
const nombreDe = (p) => (p.generico && S.lang !== "es" ? t("sub." + p.sub) : null) || (S.lang === "pt" && p.nombre_pt) || (S.lang !== "es" && p.nombre_en) || p.nombre;
// textos de los datos (por qué visitar, recorridos…): vienen en es/en/pt; en francés y chino se muestran en inglés
const deIdioma = (o) => (o ? o[S.lang] || (S.lang !== "es" && S.lang !== "pt" ? o.en : null) || o.es || Object.values(o)[0] : o);
function idiomaInicial() {
  const g = almacen.leer("idioma"); if (g && TXT[g]) return g;
  for (const l of navigator.languages || [navigator.language || "en"]) { const n = String(l).slice(0, 2).toLowerCase(); if (TXT[n]) return n; }
  return "en";   // navegador en un idioma que la guía no tiene: inglés, que entiende más gente que el español
}
// ---------- modo nocturno: sigue al sistema hasta que la persona elige (se guarda solo en el dispositivo) ----------
const temaActual = () => document.documentElement.dataset.tema || (matchMedia("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro");
function aplicarTema(tema, guardar = false) {
  if (tema) document.documentElement.dataset.tema = tema;
  if (guardar) almacen.guardar("tema", tema);
  const oscuro = temaActual() === "oscuro", b = $("btnTema");
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", oscuro ? "#0f1113" : "#f6f7f8");
  if (b) { b.setAttribute("aria-pressed", String(oscuro)); const tx = $("temaTxt"); if (tx) tx.textContent = t(oscuro ? "temaClaroCorto" : "temaOscuroCorto"); }
}
function aplicarIdioma() {
  document.documentElement.lang = S.lang === "zh" ? "zh-Hans" : S.lang;
  document.querySelectorAll("[data-t]").forEach((el) => { const v = t(el.dataset.t); if (typeof v === "string") el.textContent = v; });
  document.querySelectorAll("[data-t-placeholder]").forEach((el) => { el.placeholder = t(el.dataset.tPlaceholder === "buscar" && (window.innerWidth < 430 || lateral()) ? "buscarCorto" : el.dataset.tPlaceholder); });   // en pantallas angostas, el texto corto (no se corta)
  document.querySelectorAll("[data-t-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.tAria)));
  document.querySelectorAll("#menuIdioma [data-lang]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.lang === S.lang)));
  document.title = t("marca") + " · " + t("noOficial");
  if (S.seg) S.seg.setLang(S.lang);
  pintarChips();
  botonPanel(); aplicarTema();
  if (S.colocacion) reiniciarMarcadores();   // los nombres de los iconos cambian con el idioma
  if (S.mini) { const p = S.porId.get(S.mini); if (p) abrirMini(p, { refrescar: true }); }
  if (S.vista) render(S.vista, true);
  actualizarLeyendaSeg();
}

// ---------- formato ----------
const fDist = (m) => (m < 1000 ? t("metros", { n: Math.round(m / 10) * 10 }) : t("km", { n: (m / 1000).toLocaleString(S.lang, { maximumFractionDigits: 1 }) }));
const fDur = (s) => { const m = Math.round(s / 60); return m < 60 ? t("min", { n: m }) : t("h", { h: Math.floor(m / 60), m: m % 60 }); };
const fFecha = (iso) => { try { if (iso.length === 7) return new Date(iso + "-15T12:00:00").toLocaleDateString(S.lang, { month: "long", year: "numeric" }); return new Date(iso + (iso.length === 10 ? "T12:00:00" : "")).toLocaleDateString(S.lang, { day: "numeric", month: "long", year: "numeric" }); } catch { return iso; } };
const subDe = (p) => t("sub." + p.sub) || t("cat." + p.cat);
const distA = (p) => (S.pos ? distancia(S.pos, [p.lat, p.lon]) : null);
function aviso(msg, ms = 2600) { const a = $("aviso"); a.textContent = msg; a.hidden = false; clearTimeout(aviso.t); aviso.t = setTimeout(() => { a.hidden = true; }, ms); }

// ---------- carga ----------
async function cargar(url) { const r = await fetch(url); if (!r.ok) throw new Error(url + " " + r.status); return r.json(); }

// ---------- mapa y lugares ----------
// Los lugares aparecen de a poco según el zoom, sin agrupaciones con números:
//  · lejos (zoom ≤ ZOOM.lejos): el mapa queda limpio (barrios y cartografía);
//  · intermedio: iconos chicos solo de los lugares más relevantes, separados para que no se tapen;
//  · cerca (zoom ≥ ZOOM.cerca): cada lugar que entra sin taparse a otro, con su nombre si hay espacio.
// El orden lo da la relevancia de cada lugar (destacado, tipo, foto y texto curado). Los números se ajustaron probando en el mapa.
const ZOOM = { lejos: 13, cerca: 16, nombres: 17 };
const ESPACIO = { 14: 54, 15: 48, 16: 40, 17: 34, 18: 28 };   // separación mínima entre iconos, en píxeles de pantalla
const espacio = (z) => ESPACIO[Math.min(18, Math.max(14, z))];
const PUNTAJE_MIN = { 14: 40, 15: 22 };                         // en los zooms intermedios solo entran los lugares relevantes
const PESO = { atraccion: 60, museo: 55, playa: 55, mirador: 55, edificio_historico: 50, mercado: 50, teatro: 45, estadio: 40, parque: 40,
  centro_cultural: 35, carnaval: 35, feria: 35, centro_comercial: 30, jardin: 30, galeria: 25, memoria: 25, plaza: 25, biblioteca: 20,
  artesanias: 20, familiar: 20, monumento: 15, parrilla: 12, restaurante: 10, cafe: 10, bar: 8, heladeria: 6, centro_barrial: 0,
  // servicios: solo se ven si la persona encendió su capa, así que van alto
  info_turistica: 70, hospital: 66, comisaria: 64, terminal: 62, alquiler_autos: 58, banio: 56, farmacia: 56, supermercado: 52, cajero: 55, cambio: 54, alojamiento: 53, alquiler_bici: 53, estacionamiento: 52 };
const IC_SERV = { terminal: "bus" };
const puntaje = (p) => (p._pt ??= (p.destacado ? 1000 : 0) + (PESO[p.sub] ?? 10) + (p.foto ? 20 : 0) + (p.porque ? 15 : 0) + (p.validacion === "oficial" ? 4 : 0));
const reducido = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
// Panel al costado en pantallas anchas y en celulares girados (horizontal); en el resto, panel inferior deslizable.
// La misma condición está en app.css: si cambia en un lado, cambiarla en el otro.
const MQ_LATERAL = matchMedia("(min-width: 900px), (orientation: landscape) and (min-width: 560px) and (max-height: 600px)");
const lateral = () => MQ_LATERAL.matches;

function crearMapa() {
  const m = L.map("mapa", { zoomControl: false, maxBounds: LIMITES, minZoom: 11, maxZoom: 19, tap: true }).setView([-34.905, -56.18], 13);
  if (matchMedia("(hover: hover) and (pointer: fine)").matches) L.control.zoom({ position: "bottomright" }).addTo(m);   // en pantallas táctiles se acerca con dos dedos
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, updateWhenZooming: false, keepBuffer: 1,   // menos imágenes: no baja los zooms intermedios ni tanto borde
    attribution: '© <a href="https://www.openstreetmap.org/copyright" rel="noopener" target="_blank">OpenStreetMap</a>' }).addTo(m);
  m.attributionControl.setPosition("bottomleft");   // abajo a la izquierda: no choca con el botón de ubicación
  S.mapa = m; m.attributionControl.setPrefix('<a href="https://leafletjs.com" rel="noopener" target="_blank">Leaflet</a>');
  S.capaLug = L.layerGroup().addTo(m);
  m.on("moveend", anotarCentro);
  m.on("moveend", mostrarLugares);           // también se dispara al terminar cada cambio de zoom
  m.on("zoomend moveend", actualizarParadas);
  m.on("click", () => cerrarMini());         // tocar el mapa vacío cierra la ficha compacta
  if (new URLSearchParams(location.search).has("prueba")) window.__dmvd = { mapa: m, S, zona: (lat, lon) => vigilarZona([lat, lon]), barrioEn };   // solo para las pruebas automáticas
}
function iconoPdi(p) {
  const k = p.cat === "servicios" ? IC_SERV[p.sub] || p.sub : p.cat;
  return L.divIcon({ className: "pdi-mk", iconSize: [26, 26], iconAnchor: [13, 13],
    html: `<span class="pdi c-${p.cat}${p.destacado ? " dest" : ""}">${icono(k)}</span><span class="pdi-nom">${esc(nombreDe(p))}</span>` });
}
function marcador(p) {
  let mk = S.marcadores.get(p.id);
  if (!mk) {
    mk = L.marker([p.lat, p.lon], { icon: iconoPdi(p), title: nombreDe(p), keyboard: true, riseOnHover: true });
    mk.on("click", (e) => seleccionar(p, { teclado: /^key/.test(e.originalEvent?.type || "") }));
    mk.on("add", () => {
      const el = mk.getElement(); if (!el) return;
      el.setAttribute("aria-label", `${nombreDe(p)}, ${subDe(p)}`);
      if (!el._tecla) { el._tecla = true; el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); L.DomEvent.stopPropagation(e); seleccionar(p, { teclado: true }); } }); }
      estiloMarcador(p);
      if (reducido()) return;
      const ic = el.querySelector(".pdi");
      el.classList.add("entra");
      ic.style.transitionDelay = (S.demoraEntrada = Math.min(160, (S.demoraEntrada || 0) + 6)) + "ms";   // aparición escalonada, breve
      requestAnimationFrame(() => requestAnimationFrame(() => { el.classList.remove("entra"); setTimeout(() => { ic.style.transitionDelay = ""; }, 420); }));
    });
    S.marcadores.set(p.id, mk);
  }
  return mk;
}
// Clases del marcador (seleccionado y nombre a la derecha o a la izquierda). Leaflet rehace la clase al volver a agregar el icono.
function estiloMarcador(p) {
  const mk = S.marcadores.get(p.id), el = mk?.getElement(); if (!el) return;
  const u = S.ubic?.get(p.id), sel = S.activo === p.id;
  el.classList.toggle("sel", sel);
  el.classList.toggle("nom-der", sel || u?.nom === "der");
  el.classList.toggle("nom-izq", !sel && u?.nom === "izq");
  el.classList.toggle("dos-lineas", u?.lineas === 2);
}
function filtrados(extra = {}) {
  const f = S.filtros;
  return S.lugares.filter((p) => {
    if (p.cat === "servicios") { if (extra.sinServicios || !S.capas.serv[p.sub]) return false; }   // los servicios dependen de su capa
    else if (f.cats.size ? !f.cats.has(p.cat) : p.sub === "centro_barrial") return false;
    if (f.acc && !(p.acceso && p.acceso.estado === "confirmada")) return false;
    if (f.barrio != null && p.barrio_cod !== f.barrio) return false;
    if (extra.radio && S.pos && distancia(S.pos, [p.lat, p.lon]) > extra.radio) return false;
    return true;
  });
}
// Cambiaron los filtros o las capas: se vuelve a ordenar y a decidir qué entra en cada zoom.
function refrescarMarcadores() {
  S.ordenLug = filtrados().sort((a, b) => puntaje(b) - puntaje(a) || (a.id < b.id ? -1 : 1));
  S.colocacion = new Map();
  mostrarLugares();
}
// Cambió el idioma: los nombres de los iconos se rehacen.
function reiniciarMarcadores() {
  S.capaLug?.clearLayers(); S.marcadores.clear(); S.mostrados.clear(); refrescarMarcadores();
}
// Qué lugares entran en un zoom, para toda la ciudad (así, al mover el mapa, nada aparece ni desaparece de golpe).
function colocar(z) {
  if (S.colocacion.has(z)) return S.colocacion.get(z);
  const ubic = new Map();
  if (z > ZOOM.lejos && !S.ocultarLugares) {
    // si la persona eligió categorías, un barrio o «Accesibles», en el zoom intermedio no se descarta por relevancia: solo se separan
    const filtrando = S.filtros.cats.size > 0 || S.filtros.barrio != null || S.filtros.acc;
    const esp = espacio(z), min = filtrando ? 0 : PUNTAJE_MIN[z] ?? 0, celdas = new Map();
    const celda = (x, y) => Math.floor(x / esp) + "," + Math.floor(y / esp);
    // los destacados (pocos, y los primeros en colocarse) pueden quedar más juntos entre sí, sin llegar a tocarse
    const libre = (pt, d) => {
      const cx = Math.floor(pt.x / esp), cy = Math.floor(pt.y / esp);
      for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++)
        for (const q of celdas.get((cx + i) + "," + (cy + j)) || []) if (Math.abs(q.x - pt.x) < d && Math.abs(q.y - pt.y) < d) return false;
      return true;
    };
    for (const p of S.ordenLug) {
      if (puntaje(p) < min) break;   // están ordenados de mayor a menor
      const pt = S.mapa.project([p.lat, p.lon], z);
      if (!libre(pt, p.destacado ? Math.min(30, esp) : esp)) continue;
      const k = celda(pt.x, pt.y); (celdas.get(k) || celdas.set(k, []).get(k)).push(pt);
      ubic.set(p.id, { pt, nom: null, lineas: 1 });
    }
    if (z >= ZOOM.nombres) ponerNombres(ubic, z);
  }
  S.colocacion.set(z, ubic);
  return ubic;
}
// Nombres discretos: solo donde entran sin tapar otro icono u otro nombre (primero a la derecha, si no a la izquierda).
const medidor = document.createElement("canvas").getContext("2d");
function ponerNombres(ubic, z) {
  medidor.font = "600 12px Inter, system-ui, sans-serif";
  const T = 64, grilla = new Map(), ICONO = 11, ANCHO = 128;
  const celdasDe = (c) => { const r = []; for (let x = Math.floor(c[0] / T); x <= Math.floor(c[2] / T); x++) for (let y = Math.floor(c[1] / T); y <= Math.floor(c[3] / T); y++) r.push(x + "," + y); return r; };
  const agregar = (c) => celdasDe(c).forEach((k) => (grilla.get(k) || grilla.set(k, []).get(k)).push(c));
  const choca = (c, propia) => celdasDe(c).some((k) => (grilla.get(k) || []).some((o) => o !== propia && o[0] < c[2] && o[2] > c[0] && o[1] < c[3] && o[3] > c[1]));
  const iconos = new Map();
  for (const [id, u] of ubic) { const c = [u.pt.x - ICONO, u.pt.y - ICONO, u.pt.x + ICONO, u.pt.y + ICONO]; iconos.set(id, c); agregar(c); }
  const minNom = z === ZOOM.nombres ? 20 : 0;   // en el primer zoom con nombres, solo los lugares más relevantes
  for (const [id, u] of ubic) {
    const p = S.porId.get(id);
    if (puntaje(p) < minNom) break;
    const w0 = medidor.measureText(nombreDe(p)).width;
    const lineas = w0 <= ANCHO ? 1 : w0 <= ANCHO * 1.7 ? 2 : 0; if (!lineas) continue;
    const w = lineas === 1 ? Math.ceil(w0) : ANCHO, h = lineas === 1 ? 16 : 31;
    for (const lado of ["der", "izq"]) {
      const x0 = lado === "der" ? u.pt.x + 13 : u.pt.x - 13 - w;
      const c = [x0 - 3, u.pt.y - h / 2 - 2, x0 + w + 3, u.pt.y + h / 2 + 2];
      if (!choca(c, iconos.get(id))) { agregar(c); u.nom = lado; u.lineas = lineas; break; }
    }
  }
}
// Muestra los iconos que van en la zona visible (con un margen), quitando y agregando solo lo que cambia.
function mostrarLugares() {
  if (!S.mapa || !S.colocacion) return;
  const z = S.mapa.getZoom(); S.ubic = colocar(z);
  const b = S.mapa.getBounds().pad(0.35), quiero = new Set();
  for (const id of S.ubic.keys()) { const p = S.porId.get(id); if (b.contains([p.lat, p.lon])) quiero.add(id); }
  if (S.activo) quiero.add(S.activo);   // el lugar elegido se ve siempre, aunque el zoom no lo mostraría
  for (const [id, mk] of S.mostrados) if (!quiero.has(id)) { S.mostrados.delete(id); quitarMarcador(mk); }
  S.demoraEntrada = 0;
  for (const id of quiero) {
    const p = S.porId.get(id), mk = marcador(p);
    if (S.mostrados.has(id)) { estiloMarcador(p); continue; }
    S.mostrados.set(id, mk);
    clearTimeout(mk._sale);
    if (S.capaLug.hasLayer(mk)) { mk.getElement()?.classList.remove("sale"); estiloMarcador(p); }
    else S.capaLug.addLayer(mk);
  }
  const lejos = z <= ZOOM.lejos && !S.ocultarLugares && S.ordenLug.length > 0;
  $("pistaZoom").hidden = !lejos;
}
function quitarMarcador(mk) {
  const el = mk.getElement();
  if (!el || reducido()) return S.capaLug.removeLayer(mk);
  el.classList.add("sale");
  mk._sale = setTimeout(() => S.capaLug.removeLayer(mk), 200);
}
function resaltar(p) {
  const ant = S.activo; S.activo = p ? p.id : null;
  if (ant && ant !== S.activo) { S.marcadores.get(ant)?.setZIndexOffset(0); const v = S.porId.get(ant); if (v) estiloMarcador(v); }
  if (!S.colocacion) return;
  mostrarLugares();
  if (p) { const mk = marcador(p); mk.setZIndexOffset(1000); estiloMarcador(p); if (ant !== p.id) pulso(mk); }
}
// Resaltado temporal: un anillo que se expande una sola vez.
function pulso(mk) {
  const el = mk.getElement(); if (!el || reducido()) return;
  el.classList.remove("pulso"); void el.offsetWidth; el.classList.add("pulso");
  clearTimeout(mk._pulso); mk._pulso = setTimeout(() => el.classList.remove("pulso"), 900);
}

// ---------- ficha compacta (al tocar un icono del mapa) ----------
function seleccionar(p, { teclado = false } = {}) { resaltar(p); abrirMini(p, { enfocarla: teclado }); }
function abrirMini(p, { enfocarla = false, refrescar = false } = {}) {
  const el = $("miniFicha"), fav = S.favs.has(p.id), d = distA(p);
  const k = p.cat === "servicios" ? IC_SERV[p.sub] || p.sub : p.cat;
  const credito = p.foto ? `<small class="mf-credito">${esc(t("fotoDe", { a: p.foto.autor, l: p.foto.licencia }))}</small>` : "";
  el.innerHTML = `<div class="mf-cab c-${p.cat}">
      <div class="mf-img${p.foto ? "" : " sin-foto"}">${p.foto ? `<img src="${esc(p.foto.src)}" alt="" decoding="async">` : icono(k)}</div>
      <div class="mf-txt"><span class="mf-cat">${icono(k)}${esc(subDe(p))}</span><h2 id="mfTitulo">${esc(nombreDe(p))}</h2>
        <small>${[p.barrio, d != null ? fDist(d) : ""].filter(Boolean).map(esc).join(" · ")}${estadoHorario(p)}</small>${credito}</div>
      <button type="button" class="icono-btn mf-cerrar" data-accion="cerrarMini" aria-label="${esc(t("cerrar"))}">×</button></div>
    <div class="mf-acc">
      <button type="button" class="btn" data-accion="verFicha" data-id="${esc(p.id)}">${esc(t("verFicha"))}</button>
      <a class="btn sec" href="${esc(gmapsNavegar(p, distA(p) > 3000))}" target="_blank" rel="noopener">${icono("llegar")}${esc(t("comoLlegar"))}</a>
      <button type="button" class="btn sec mf-fav" data-accion="fav" data-id="${esc(p.id)}" aria-pressed="${fav}">${icono("corazon")}<span>${esc(t(fav ? "guardado" : "guardar"))}</span></button></div>`;
  S.mini = p.id;
  if (refrescar) return;
  el.hidden = false; el.classList.remove("cierra", "abre"); clearTimeout(el._cierra);
  if (!reducido()) { void el.offsetWidth; el.classList.add("abre"); }
  document.documentElement.classList.add("con-mini");
  if (!lateral() && (estadoPanel === "medio" || estadoPanel === "max")) { S.panelAntesMini ??= estadoPanel; panel("min"); }
  requestAnimationFrame(() => verSobreMini(p));
  if (enfocarla) el.querySelector("[data-accion=verFicha]").focus();
}
// Si la ficha compacta (o el panel) tapa el lugar elegido, el mapa se corre lo justo.
function verSobreMini(p) {
  const m = S.mapa, pt = m.latLngToContainerPoint([p.lat, p.lon]), r = $("miniFicha").getBoundingClientRect(), mr = m.getContainer().getBoundingClientRect();
  const izq = lateral() ? $("panel").getBoundingClientRect().right - mr.left + 24 : 24;
  const arriba = $("chips").getBoundingClientRect().bottom - mr.top + 28, abajo = r.top - mr.top - 28;
  let dx = 0, dy = 0;
  if (pt.y > abajo) dy = pt.y - abajo; else if (pt.y < arriba) dy = pt.y - arriba;
  if (pt.x < izq) dx = pt.x - izq; else if (pt.x > mr.width - 24) dx = pt.x - (mr.width - 24);
  if (dx || dy) m.panBy([dx, dy], { animate: !reducido(), duration: 0.35 });
}
function cerrarMini({ restaurar = true } = {}) {
  if (!S.mini) return;
  S.mini = null;
  const el = $("miniFicha");
  document.documentElement.classList.remove("con-mini");
  if (reducido()) el.hidden = true;
  else { el.classList.remove("abre"); el.classList.add("cierra"); el._cierra = setTimeout(() => { el.hidden = true; el.classList.remove("cierra"); }, 160); }
  if (S.vista?.v !== "lugar") resaltar(null);
  if (restaurar && S.panelAntesMini && !lateral()) panel(S.panelAntesMini);
  S.panelAntesMini = null;
}
// Con el panel al costado (computadora o celular girado) los controles tapan la izquierda del mapa: todo se centra en la parte libre.
const columna = () => (lateral() ? Math.round(document.querySelector(".buscador").getBoundingClientRect().right) + 12 : 0);
const CIUDAD = [-34.905, -56.18];
function ir(punto, zoom, { dy = 0, animar = !reducido(), duracion } = {}) {
  const m = S.mapa, c = m.unproject(m.project(punto, zoom).add([-columna() / 2, dy]), zoom);
  if (animar) m.flyTo(c, zoom, duracion ? { duration: duracion } : {}); else m.setView(c, zoom, { animate: false });
}
// lo que la persona está mirando (centro de la parte libre), para conservarlo al girar el celular
function anotarCentro() { const z = S.mapa.getSize(); if (S.anchoMapa === z.x) S.centroVisto = S.mapa.containerPointToLatLng([z.x / 2 + columna() / 2, z.y / 2]); }
function enfocar(lat, lon, zoom = 16) {
  const m = S.mapa; const z = Math.max(m.getZoom(), zoom);
  // deja visible el punto por encima del panel en celulares
  const panel = !lateral() ? (parseInt(getComputedStyle(document.documentElement).getPropertyValue("--panel-alto")) || 150) : 0;
  ir([lat, lon], z, { dy: panel / 2, duracion: 0.6 });
}

// ---------- chips de categorías ----------
// los bordes se difuminan solo del lado donde quedan más categorías por ver
function bordesChips() {
  const c = $("chips"), max = c.scrollWidth - c.clientWidth;
  c.style.setProperty("--mi", c.scrollLeft > 4 ? "26px" : "0px"); c.style.setProperty("--md", max - c.scrollLeft > 4 ? "26px" : "0px");
}
function pintarChips() {
  const c = $("chips"); requestAnimationFrame(() => panel(estadoPanel));
  const servOn = SERV.some((k) => S.capas.serv[k]);
  c.innerHTML = TUR.map((k) => `<button type="button" class="chip c-${k}" data-cat="${k}" aria-pressed="${S.filtros.cats.has(k)}">${icono(k)}${esc(t("catCorta." + k))}</button>`).join("") +
    `<button type="button" class="chip c-servicios" data-cat="servicios" aria-pressed="${servOn}" title="${esc(t("chipServTitulo"))}">${icono("servicios")}${esc(t("catCorta.servicios"))}</button>` +
    `<button type="button" class="chip c-acc" data-acc="1" aria-pressed="${S.filtros.acc}">${icono("silla")}${esc(t("accesibles"))}</button>`;
  bordesChips();
  if (!c.dataset.bordes) { c.dataset.bordes = "1"; c.addEventListener("scroll", bordesChips, { passive: true }); }
  const vis = catsVisibles();
  $("capasCats").innerHTML = TUR.map((k) => `<label class="interruptor c-${k}"><input type="checkbox" data-capa="${k}" ${vis.has(k) ? "checked" : ""}><span>${icono(k)}${esc(t("cat." + k))}</span></label>`).join("");
  $("capasServ").innerHTML = htmlCapas(true);
}
// Interruptores de capas: los mismos en el panel de capas y en el tutorial, conectados al estado real del mapa.
const ICONO_CAPA = { seg: "grafico", paradas: "bus" };
function infoCapa(clave) {
  if (clave === "seg") return S.seg?.st.error ? t("capaNoDisp") : t("capaDesc.seg");
  if (clave === "paradas") return S.capas.paradas && S.mapa.getZoom() < 16 ? t("acercaParadas") : t("capaDesc.paradas");
  const n = S.lugares.filter((p) => p.cat === "servicios" && p.sub === clave).length;
  return n ? t("enMvd", { n: n.toLocaleString(S.lang) }) : t("capaSinDatos");
}
function estadoCapa(clave) { return clave === "seg" ? S.capas.seg : clave === "paradas" ? S.capas.paradas : !!S.capas.serv[clave]; }
function htmlCapas(conIds = false) {
  const fila = (clave, nombre, desc) => {
    const on = estadoCapa(clave), sinDatos = !["seg", "paradas"].includes(clave) && !S.lugares.some((p) => p.cat === "servicios" && p.sub === clave);
    const id = conIds ? { seg: "chkSeg", paradas: "chkParadas" }[clave] || "" : "";
    return `<label class="capa-sw${sinDatos ? " sin-datos" : ""}" data-capa-fila="${clave}"><span class="ic c-servicios">${icono(ICONO_CAPA[clave] || clave)}</span>
      <span class="txt"><b>${esc(nombre)}</b><small>${esc(desc)}</small><small class="info" aria-live="polite">${esc(infoCapa(clave))}</small></span>
      <span class="estado">${esc(t(on ? "activada" : "desactivada"))}</span>
      <input type="checkbox" role="switch" data-capa-sw="${clave}" ${id ? `id="${id}"` : ""} ${on ? "checked" : ""} ${sinDatos ? "disabled" : ""} aria-label="${esc(nombre)}"></label>`;
  };
  return SERV.map((k) => fila(k, t("capa." + k), t("capaSub." + k))).join("") +
    fila("paradas", t("capa.paradas"), t("capaSub.paradas")) + fila("seg", t("capa.seg"), t("capaSub.seg"));
}
function sincronizarCapas() {
  document.querySelectorAll("[data-capa-fila]").forEach((el) => {
    const k = el.dataset.capaFila, on = estadoCapa(k), inp = el.querySelector("input");
    if (inp.checked !== on) inp.checked = on;
    el.querySelector(".estado").textContent = t(on ? "activada" : "desactivada");
    el.querySelector(".info").textContent = infoCapa(k);
  });
  const servOn = SERV.some((k) => S.capas.serv[k]), ch = document.querySelector('#chips [data-cat="servicios"]');
  if (ch) ch.setAttribute("aria-pressed", String(servOn));
}
function aplicarCapa(clave, on, { desdeTutorial = false } = {}) {
  if (clave === "seg") return setSeg(on, { abrirVista: on && !desdeTutorial });
  if (clave === "paradas") {
    S.capas.paradas = on; guardarCapas();
    if (on && desdeTutorial && S.mapa.getZoom() < 16) ir(CENTRO, 16, { duracion: 0.6 });   // las paradas se ven de cerca
    actualizarParadas(); return sincronizarCapas();
  }
  S.capas.serv[clave] = on; guardarCapas(); refrescarMarcadores();
  if (S.vista && ["lista", "cerca"].includes(S.vista.v)) render(S.vista, true);
  sincronizarCapas();
}
function restablecerCapas() {
  const ini = CAPAS_INICIALES;
  S.filtros.cats = new Set();
  S.capas.serv = { ...ini.serv }; S.capas.paradas = ini.paradas; guardarCapas();
  refrescarMarcadores(); actualizarParadas(); pintarChips();
  if (S.capas.seg !== ini.seg) setSeg(ini.seg); else sincronizarCapas();
  aviso(t("capasRestablecidas"));
}
const POR_DEFECTO = TUR;
const catsVisibles = () => (S.filtros.cats.has("__ninguna") ? new Set() : S.filtros.cats.size ? new Set(S.filtros.cats) : new Set(POR_DEFECTO));
function cambiarCapa(k, on) {
  const v = catsVisibles(); on ? v.add(k) : v.delete(k);
  S.filtros.cats = !v.size ? new Set(["__ninguna"]) : (v.size === POR_DEFECTO.length && POR_DEFECTO.every((x) => v.has(x))) ? new Set() : v;
  cambioFiltros();
}
function cambioFiltros() {
  pintarChips(); refrescarMarcadores();
  if (["inicio", "lista", "cerca"].includes(S.vista?.v) || !S.vista) render(S.vista?.v === "cerca" ? S.vista : { v: "lista" }, true);
}

// ---------- panel (bottom sheet) ----------
const altoVentana = () => Math.round(window.visualViewport?.height || window.innerHeight);
const ALTOS = { oculto: () => 38, min: () => (altoVentana() < 600 ? 112 : 117), medio: () => Math.round(altoVentana() * 0.48), max: () => altoVentana() - Math.ceil($("chips").getBoundingClientRect().bottom + 6) };
let estadoPanel = "min";
// con el panel muy alto (celular), los botones flotantes del mapa se esconden para no quedar debajo del buscador
const marcarPanelAlto = (h) => document.documentElement.classList.toggle("panel-alto", !lateral() && h > altoVentana() * 0.62);
function panel(estado) {
  estadoPanel = estado;
  // panel oculto: queda solo una barra con «Mostrar información» y el mapa se ve entero
  const oculto = estado === "oculto";
  document.documentElement.classList.toggle("panel-oculto", oculto);
  $("panelCuerpo").hidden = oculto;
  botonPanel();
  if (lateral()) document.documentElement.style.setProperty("--panel-top", Math.ceil($("chips").getBoundingClientRect().bottom + 4) + "px");
  const alto = lateral() ? 0 : Math.max(38, Math.min(ALTOS[estado](), ALTOS.max()));
  document.documentElement.style.setProperty("--panel-alto", alto + "px"); marcarPanelAlto(alto);
}
function botonPanel() {
  const b = $("btnPanel"), oculto = estadoPanel === "oculto";
  b.setAttribute("aria-expanded", String(!oculto));
  b.setAttribute("aria-label", t(oculto ? "mostrarInfo" : "ocultarInfo"));
  b.title = t(oculto ? "mostrarInfoTit" : "ocultarInfoTit");
}
function alternarPanel() {
  if (estadoPanel === "oculto") panel(S.panelAntesOculto && S.panelAntesOculto !== "oculto" ? S.panelAntesOculto : "min");
  else { S.panelAntesOculto = estadoPanel; panel("oculto"); }
}
function initArrastre() {
  const asa = $("asa"), pn = $("panel"); let y0 = null, h0 = 0;
  asa.addEventListener("pointerdown", (e) => { y0 = e.clientY; h0 = pn.getBoundingClientRect().height; pn.classList.add("arrastrando"); asa.setPointerCapture(e.pointerId); });
  asa.addEventListener("pointermove", (e) => { if (y0 == null) return; const h = Math.min(ALTOS.max(), Math.max(52, h0 + (y0 - e.clientY))); document.documentElement.style.setProperty("--panel-alto", h + "px"); marcarPanelAlto(h); });
  const fin = (e) => {
    if (y0 == null) return; pn.classList.remove("arrastrando");
    const h = pn.getBoundingClientRect().height, dy = y0 - e.clientY; y0 = null;
    if (Math.abs(dy) < 6) return panel(estadoPanel === "min" || estadoPanel === "oculto" ? "medio" : estadoPanel === "medio" ? "max" : "min");
    const cerca = Object.entries(ALTOS).map(([k, f]) => [k, Math.abs(f() - h)]).sort((a, b) => a[1] - b[1])[0][0];
    if (cerca === "oculto") S.panelAntesOculto = "min";
    panel(cerca);
  };
  asa.addEventListener("pointerup", fin); asa.addEventListener("pointercancel", fin);
  asa.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); panel(estadoPanel === "max" ? "min" : estadoPanel === "min" ? "medio" : "max"); } });
  // auto-ajuste: girar el celular, cambiar el tamaño de la ventana o abrir el teclado recalcula todo
  const ajustar = debounce(() => {
    panel(estadoPanel); bordesChips();
    if (S.mapa) {
      S.mapa.invalidateSize({ pan: false });
      const ancho = S.mapa.getSize().x;   // si cambió el ancho (se giró el celular), se sigue viendo la misma zona
      if (ancho !== S.anchoMapa) { S.anchoMapa = ancho; if (S.centroVisto) ir(S.centroVisto, S.mapa.getZoom(), { animar: false }); }
    }
    const b = $("buscar"); if (b) b.placeholder = t(window.innerWidth < 430 || lateral() ? "buscarCorto" : "buscar");
  }, 120);
  window.addEventListener("resize", ajustar); window.addEventListener("orientationchange", ajustar);
  window.visualViewport?.addEventListener("resize", ajustar);
  MQ_LATERAL.addEventListener?.("change", () => { if (!lateral() && estadoPanel === "medio") estadoPanel = "min"; ajustar(); });
}

// ---------- navegación entre vistas ----------
function abrir(vista, { reemplazar = false } = {}) {
  if (S.vista && !reemplazar) S.pila.push(S.vista);
  if (!lateral() && vista.v !== "inicio" && vista.v !== "lugar" && estadoPanel !== "max" && estadoPanel !== "medio") panel("medio");
  render(vista);
  const h = hashDe(vista); if (h !== null && location.hash !== h) history.replaceState(null, "", h || location.pathname);
}
function volver() { const v = S.pila.pop() || { v: "inicio" }; render(v); history.replaceState(null, "", hashDe(v) || location.pathname); }
function hashDe(v) {
  return { lugar: "#l=" + v.id, recorrido: "#r=" + v.id, barrio: "#b=" + v.cod, inicio: "", favoritos: "#favoritos", mirec: "#mi-recorrido" }[v.v] ??
    (["recorridos", "barrios", "playas", "seguridad", "accesibilidad", "fuentes", "privacidad", "creditos", "info", "cerca", "arma", "ahora", "segcomparar", "segmetodo", "actividades", "transporte", "traductor", "moneda", "lluvia", "crucero", "ayuda", "beneficios"].includes(v.v) ? "#" + v.v : null);
}
function render(vista, silencioso = false) {
  S.vista = vista;
  const fn = VISTAS[vista.v] || VISTAS.inicio;
  const cuerpo = $("panelCuerpo");
  cuerpo.innerHTML = `<div class="vista">${fn(vista)}</div>`;
  if (!silencioso) cuerpo.scrollTop = 0;
  if (vista.v !== "lugar" && !S.mini) resaltar(null);
  if (vista.v !== "recorrido" && vista.v !== "mirec") limpiarRuta();
  if (vista.v !== "actividades") quitarPunto();
  VISTAS_POST[vista.v]?.(vista);
  cuerpo.querySelectorAll(".carrusel").forEach(prepararCarrusel);
  diferirFotos(cuerpo);
  if (!silencioso && (estadoPanel === "min" || estadoPanel === "oculto") && vista.v !== "inicio") panel("medio");
}
// Fotos de listas y carruseles: se bajan recién cuando se ven dentro del panel (con el panel abajo no se baja ninguna:
// ahorra datos móviles y hace que la app abra más rápido con mala señal).
let obsFotos = null;
function diferirFotos(raiz) {
  const fotos = raiz.querySelectorAll("img[data-src]");
  if (!fotos.length) return;
  if (!("IntersectionObserver" in window)) { fotos.forEach((i) => { i.src = i.dataset.src; i.removeAttribute("data-src"); }); return; }
  obsFotos ||= new IntersectionObserver((es) => es.forEach((e) => {
    if (!e.isIntersecting) return;
    const i = e.target; i.src = i.dataset.src; i.removeAttribute("data-src"); obsFotos.unobserve(i);
  }), { root: $("panelCuerpo"), rootMargin: "0px 200px 0px 200px" });
  fotos.forEach((i) => obsFotos.observe(i));
}
// Carruseles: sin barra de desplazamiento visible; con mouse aparecen flechas, en pantallas táctiles se desliza.
function prepararCarrusel(c) {
  if (c.parentElement.classList.contains("carr")) return;
  const w = document.createElement("div"); w.className = "carr"; c.before(w); w.append(c);
  const mk = (dir) => { const b = document.createElement("button"); b.type = "button"; b.className = "carr-btn " + dir; b.setAttribute("aria-label", t(dir === "izq" ? "anterior" : "siguiente")); b.textContent = dir === "izq" ? "‹" : "›";
    b.addEventListener("click", () => c.scrollBy({ left: (dir === "izq" ? -1 : 1) * c.clientWidth * 0.85, behavior: "smooth" })); w.append(b); return b; };
  const izq = mk("izq"), der = mk("der");
  const act = () => { izq.disabled = c.scrollLeft < 4; der.disabled = c.scrollLeft + c.clientWidth >= c.scrollWidth - 4; };
  c.addEventListener("scroll", debounce(act, 60), { passive: true }); requestAnimationFrame(act);
}
const cab = (titulo, conVolver = true) => `<div class="cab">${conVolver ? `<button class="volver" type="button" data-accion="volver" aria-label="${esc(t("volver"))}">${icono("flecha")}</button>` : ""}<h2>${esc(titulo)}</h2></div>`;

function tarjeta(p) {
  const img = p.foto ? `<img data-src="${esc(p.foto.src)}" alt="" decoding="async">` : `<span class="reserva-ic">${iconoLugar(p)}</span>`;
  return `<button type="button" class="tarjeta c-${p.cat}" data-lugar="${esc(p.id)}"><div class="img${p.foto ? "" : " sin-foto"}">${img}</div><div class="txt"><b>${esc(nombreDe(p))}</b><small>${esc(subDe(p))}${p.barrio ? " · " + esc(p.barrio) : ""}</small></div></button>`;
}
function fila(p, { origen = S.pos, ahora = false } = {}) {
  const d = origen ? distancia(origen, [p.lat, p.lon]) : null;
  const img = p.foto ? `<img data-src="${esc(p.foto.src)}" alt="" decoding="async">` : iconoLugar(p);
  const ab = ahora ? abiertoAhora(p.horario) : null;
  return `<li><button type="button" class="fila c-${p.cat}" data-lugar="${esc(p.id)}"><span class="mini${p.foto ? "" : " sin-foto"}">${img}</span><span class="info"><b>${esc(nombreDe(p))}</b><small>${esc(subDe(p))}${p.barrio ? " · " + esc(p.barrio) : ""}</small>${ab != null ? `<small class="estado ${ab ? "abierto" : "cerrado"}">${esc(t(ab ? "abiertoAhora" : "cerradoAhora"))}</small>` : ""}</span>${d != null ? `<span class="dist">${esc(fDist(d))}</span>` : ""}</button></li>`;
}
const relevancia = (p) => (p.destacado ? 4 : 0) + (p.foto ? 1.5 : 0) + (p.porque || p.contexto ? 1 : 0) + (p.validacion === "oficial" ? 0.5 : 0);
// Un mismo lugar puede venir de dos fuentes con nombres casi iguales: si están a menos de 60 m y se llaman igual, se muestra uno.
function sinDuplicados(ls) {
  const vistos = new Map(), out = [];
  [...ls].sort((a, b) => relevancia(b) - relevancia(a)).forEach((p) => {
    const k = normalizar(p.nombre); const prev = vistos.get(k) || [];
    if (prev.some((q) => distancia([q.lat, q.lon], [p.lat, p.lon]) < 60)) return;
    prev.push(p); vistos.set(k, prev); out.push(p);
  });
  return out;
}
const SUBS = (...xs) => (p) => xs.includes(p.sub);
const AHORA = {
  comer: SUBS("restaurante", "parrilla", "mercado"), cafe: SUBS("cafe", "heladeria"), beber: SUBS("bar"),
  cultura: SUBS("museo", "teatro", "centro_cultural", "galeria", "carnaval", "memoria", "biblioteca"),
  aire: SUBS("parque", "jardin", "playa", "mirador", "plaza"), ver: SUBS("monumento", "edificio_historico", "atraccion", "mirador"),
  compras: (p) => p.cat === "compras", experiencias: (p) => p.cat === "experiencias",
};
const vacio = (msg, ic = "pin") => `<div class="estado-vacio">${icono(ic)}<p>${esc(msg)}</p></div>`;

// ---------- vistas ----------
// Accesos del inicio: solo la idea principal («movete tranquilo»). El resto de las funciones está en el menú ☰ (pedido de Tincho, 22/12/2026).
const ATAJOS = [["cerca", "pin"], ["transporte", "auto"], ["crucero", "barco"], ["ayuda", "alerta"]];
const UBER = "https://m.uber.com/ul/?action=setPickup&pickup=my_location";
const uberHasta = (p) => UBER + `&dropoff[latitude]=${p.lat}&dropoff[longitude]=${p.lon}&dropoff[nickname]=${encodeURIComponent(nombreDe(p).slice(0, 60))}`;
// Google Traductor con el texto ya escrito (se abre aparte; esta guía no manda nada a ningún servidor)
const googleTraductor = (texto, a) => `https://translate.google.com/?sl=auto&tl=${a === "zh" ? "zh-CN" : a}&text=${encodeURIComponent(String(texto).slice(0, 500))}&op=translate`;
function hablarEs(texto) {
  try {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(texto), voces = speechSynthesis.getVoices();
    u.lang = "es-UY"; u.voice = voces.find((v) => /^es[-_](UY|AR)/i.test(v.lang)) || voces.find((v) => /^es/i.test(v.lang)) || null; u.rate = 0.9;
    speechSynthesis.speak(u);
  } catch { /* sin voz en este dispositivo */ }
}
function fraseGrande(texto) {
  const d = document.createElement("div"); d.className = "frase-grande"; d.setAttribute("role", "dialog"); d.setAttribute("aria-modal", "true"); d.tabIndex = -1;
  d.innerHTML = `<p lang="es">${esc(texto)}</p><small>${esc(t("trTocaCerrar"))}</small>`;
  const cerrar = () => { d.remove(); document.removeEventListener("keydown", tecla, true); };
  const tecla = (e) => { if (e.key === "Escape") { e.stopPropagation(); cerrar(); } };
  d.addEventListener("click", cerrar); document.addEventListener("keydown", tecla, true);
  document.body.append(d); d.focus();
}
function dictar(btn) {
  const R = window.SpeechRecognition || window.webkitSpeechRecognition; if (!R) return;
  if (dictar.r) { dictar.r.stop(); return; }
  const r = new R(); dictar.r = r;
  r.lang = { es: "es-UY", en: "en-US", pt: "pt-BR", fr: "fr-FR", zh: "zh-CN" }[S.lang] || "en-US"; r.interimResults = false; r.maxAlternatives = 1;
  btn.setAttribute("aria-pressed", "true"); aviso(t("trDictando"), 4000);
  r.onresult = (e) => { const txt = $("trTexto"); if (!txt) return; txt.value = (txt.value ? txt.value + " " : "") + e.results[0][0].transcript; txt.dispatchEvent(new Event("input")); };
  r.onerror = () => aviso(t("trDictadoError"), 4000);
  r.onend = () => { dictar.r = null; btn.setAttribute("aria-pressed", "false"); };
  try { r.start(); } catch { dictar.r = null; btn.setAttribute("aria-pressed", "false"); aviso(t("trDictadoError"), 4000); }
}
const TRANSPORTE = { cabify: "https://cabify.com/uy", taxi141app: "https://apps.apple.com/app/id1524856142", voyEnTaxi: "https://apps.apple.com/app/id939470696",
  aeropuerto: "https://aeropuertodecarrasco.com.uy/", buquebus: "https://www.buquebus.com/", coloniaExpress: "https://www.coloniaexpress.com/" };
const VISTAS = {
  inicio() {
    const dest = S.lugares.filter((p) => p.destacado && p.foto);
    return `<div class="atajos-fila">${ATAJOS.map(([v, ic]) => `<button type="button" class="atajo-r${v === "ayuda" ? " urgente" : ""}" data-ir="${v}"><span class="ic">${icono(ic)}</span><span class="tx">${esc(t("atajo." + v))}</span></button>`).join("")}</div>
      ${chipCrucero()}
      ${S.pos ? `<h3>${esc(t("cerca"))}<button type="button" data-ir="cerca">${esc(t("verTodos"))}</button></h3><div class="carrusel">${sinDuplicados(S.lugares.filter((p) => esTuristico(p, S.turismo) && distA(p) <= 1500)).sort((a, b) => distA(a) - distA(b)).slice(0, 10).map(tarjeta).join("") || `<p class="nota">${esc(t("sinResultados"))}</p>`}</div>` : ""}
      <h3>${esc(t("destacados"))}<button type="button" data-ir="lista">${esc(t("verTodos"))}</button></h3><div class="carrusel">${dest.slice(0, 14).map(tarjeta).join("")}</div>
      ${pie()}`;
  },
  lista(v) {
    let ls = v.ids ? v.ids.map((i) => S.porId.get(i)).filter(Boolean) : filtrados();
    if (S.pos) ls.sort((a, b) => distA(a) - distA(b)); else ls.sort((a, b) => (b.destacado ? 1 : 0) - (a.destacado ? 1 : 0) || (b.foto ? 1 : 0) - (a.foto ? 1 : 0));
    const titulo = v.titulo || (S.filtros.barrio != null ? nombreBarrio(S.filtros.barrio) : S.filtros.cats.size === 1 && !S.filtros.cats.has("__ninguna") ? t("cat." + [...S.filtros.cats][0]) : t("explorar"));
    const extra = S.filtros.barrio != null || S.filtros.cats.size || S.filtros.acc ? `<button class="btn sec" type="button" data-accion="limpiarFiltros">${esc(t("limpiar"))}</button>` : "";
    return cab(titulo) + `<p class="contador-res">${esc(t("resultados", { n: ls.length }))} ${extra}</p>` +
      (ls.length ? `<ul class="lista">${ls.slice(0, 150).map(fila).join("")}</ul>` : vacio(v.q ? t("sinResultadosBusq", { q: v.q }) : t("sinResultados")));
  },
  lugar(v) { const p = S.porId.get(v.id); return p ? fichaLugar(p) : vacio(t("sinResultados")); },
  cerca(v) {
    const botonAhora = `<button class="btn sec ancho ahora-btn" type="button" data-ir="ahora">${icono("reloj")}${esc(t("ahora"))}</button>`;
    const PUNTOS = ACTIVAS.flatMap((z) => z.puntos), punto = PUNTOS.find((x) => x.id === v.desde);
    const enLaZona = !!S.pos && ACTIVAS.some((z) => enZona(z, S.pos)), modo = enLaZona && v.verModo === "todo" ? "todo" : "tur";
    const puntos = `<div class="form-grupo"><b>${esc(t(enLaZona ? "mirarDesdeOtro" : "mirarDesde"))}</b><div class="segmentado puntos">${enLaZona ? `<button type="button" data-desde="" aria-pressed="${!punto}">${esc(t("miUbicacion"))}</button>` : ""}${PUNTOS.map((x) => `<button type="button" data-desde="${x.id}" aria-pressed="${x === punto}">${esc(x.nombre)}</button>`).join("")}</div></div>`;
    const pedir = S.pos ? "" : `<p>${esc(t("cercaIntro"))}</p><button class="btn ancho" type="button" data-accion="ubicacion">${icono("pin")}${esc(t("activarUbic"))}</button><p class="nota">${esc(t("ubicExplica"))}</p>`;
    const fuera = S.pos && !enLaZona ? `<p class="aviso-cierre">${esc(t("fueraDeZona", { z: zonaDe(S.pos)?.nombre || t("otraZona"), c: ACTIVAS.map((z) => z.nombre).join(", "), d: fDist(distancia(S.pos, ACTIVAS[0].centro)) }))}</p>` : "";
    const origen = punto?.en || (enLaZona ? S.pos : null);
    if (!origen) return cab(t("cerca")) + pedir + fuera + puntos + botonAhora;
    const modos = enLaZona ? `<div class="segmentado modos" role="group" aria-label="${esc(t("cerca"))}">${["tur", "todo"].map((k) => `<button type="button" data-vermodo="${k}" aria-pressed="${modo === k}">${esc(t("verModo." + k))}</button>`).join("")}</div>` : "";
    if (modo === "tur") {
      const tipo = v.tipo || "todo", abiertas = v.abiertas || [];
      const bandas = agrupar(sinDuplicados(S.lugares.filter((p) => esTuristico(p, S.turismo))), origen, { tipo, extra: S.turismo });
      return cab(punto ? t("cercaDe", { p: punto.nombre }) : t("cerca")) + (punto ? "" : pedir) + fuera + modos +
        `<div class="segmentado tipos" role="group" aria-label="${esc(t("categorias"))}">${["todo", "ahora", "cultura", "aire"].map((k) => `<button type="button" data-tipotur="${k}" aria-pressed="${k === tipo}">${esc(t("tipoTur." + k))}</button>`).join("")}</div>
        ${esFeriado() ? `<p class="aviso-cierre">${esc(t("hoyFeriado"))}</p>` : ""}
        ${bandas.map(({ id, todos, ver }) => { const abierta = abiertas.includes(id), ls = abierta ? todos : ver;
          return `<section class="banda" data-banda-sec="${id}"><h3>${esc(t("banda." + id))}<span class="cuantos">${todos.length}</span></h3><p class="nota">${esc(t("bandaTxt." + id))}</p>
          ${ls.length ? `<ul class="lista">${ls.map(filaTur).join("")}</ul>` : `<p class="nota">${esc(t("bandaVacia"))}</p>`}
          ${todos.length > ver.length ? `<button type="button" class="btn sec ancho" data-banda="${id}" aria-expanded="${abierta}">${esc(abierta ? t("verMenos") : t("verLosN", { n: todos.length }))}</button>` : ""}</section>`; }).join("")}
        <p class="nota">${esc(t("cercaNota"))}</p>${puntos}${botonAhora}`;
    }
    const r = v.radio || 1000, orden = v.orden || "dist";
    let ls = sinDuplicados(filtrados({ radio: r }));
    ls.sort(orden === "relev" ? (a, b) => relevancia(b) - relevancia(a) || distA(a) - distA(b) : (a, b) => distA(a) - distA(b));
    return cab(t("cerca")) + modos + botonAhora +
      `<div class="form-grupo"><b>${esc(t("radio"))}</b><div class="segmentado" role="group" aria-label="${esc(t("radio"))}">${[500, 1000, 3000, 5000].map((x) => `<button type="button" data-radio="${x}" aria-pressed="${x === r}">${esc(fDist(x))}</button>`).join("")}</div></div>
      <div class="form-grupo"><b>${esc(t("categorias"))}</b><div class="segmentado chips-in">${CATS.map((k) => `<button type="button" class="c-${k}" data-cat="${k}" aria-pressed="${S.filtros.cats.has(k)}">${esc(t("catCorta." + k))}</button>`).join("")}</div></div>
      <div class="form-grupo"><b>${esc(t("ordenar"))}</b><div class="segmentado" role="group">${[["dist", "ordenDist"], ["relev", "ordenRelev"]].map(([k, e]) => `<button type="button" data-corden="${k}" aria-pressed="${k === orden}">${esc(t(e))}</button>`).join("")}</div></div>
      <p class="contador-res">${esc(t("resultados", { n: ls.length }))}${S.filtros.cats.size ? ` <button class="btn sec" type="button" data-accion="limpiarFiltros">${esc(t("limpiar"))}</button>` : ""}</p>${ls.length ? `<ul class="lista">${ls.slice(0, 80).map((p) => fila(p)).join("")}</ul>` : vacio(t("sinResultados"))}
      <div id="paradasCercaVos"></div>`;
  },
  ahora(v) {
    const f = S.ahora; const yo = f.desde === "yo" && S.pos; const origen = yo ? S.pos : CENTRO;
    const hora = new Date().toLocaleTimeString(S.lang, { hour: "2-digit", minute: "2-digit" });
    let ls = sinDuplicados(S.lugares.filter((p) => AHORA[f.int](p) && !p.aviso_cierre && distancia(origen, [p.lat, p.lon]) <= f.radio));
    const conHorario = ls.filter((p) => abiertoAhora(p.horario) != null).length;
    if (f.abiertos) ls = ls.filter((p) => abiertoAhora(p.horario) === true);
    ls.sort((a, b) => distancia(origen, [a.lat, a.lon]) - distancia(origen, [b.lat, b.lon]));
    const op = (grupo, val, et, sel) => `<button type="button" class="opcion" data-ahora="${grupo}" data-val="${val}" aria-pressed="${sel}">${esc(et)}</button>`;
    return cab(t("ahora")) + `<p class="nota">${esc(t("ahoraSub"))} · ${esc(t("horaActual", { h: hora }))}</p>
      <div class="form-grupo"><b>${esc(t("queTenesGanas"))}</b><div class="segmentado">${Object.keys(AHORA).map((k) => op("int", k, t("ahoraInt." + k), f.int === k)).join("")}</div></div>
      <div class="form-grupo"><b>${esc(t("hastaDonde"))}</b><div class="segmentado">${[500, 1000, 3000].map((x) => op("radio", x, fDist(x), f.radio === x)).join("")}</div></div>
      <div class="form-grupo"><b>${esc(t("desdeDonde"))}</b><div class="segmentado">${op("desde", "yo", t("tuUbic"), !!yo)}${op("desde", "centro", t("inicioCentro"), !yo)}</div></div>
      <label class="interruptor"><input type="checkbox" data-accion="soloAbiertos" ${f.abiertos ? "checked" : ""}><span>${esc(t("soloAbiertos"))}</span></label>
      <p class="contador-res">${esc(t("resultados", { n: ls.length }))} · ${esc(t("conHorario", { n: conHorario }))}</p>
      ${ls.length ? `<ul class="lista">${ls.slice(0, 60).map((p) => fila(p, { origen, ahora: true })).join("")}</ul>` : vacio(f.abiertos ? t("sinAbiertos") : t("sinResultados"))}
      <p class="nota">${esc(t("ahoraNota"))}</p>`;
  },
  favoritos(v) {
    let ls = [...S.favs].map((i) => S.porId.get(i)).filter(Boolean);
    const orden = v.orden || "nombre";
    ls.sort(orden === "cat" ? (a, b) => a.cat.localeCompare(b.cat) : orden === "dist" && S.pos ? (a, b) => distA(a) - distA(b) : (a, b) => nombreDe(a).localeCompare(nombreDe(b)));
    if (!ls.length) return cab(t("misLugares")) + vacio(t("vacioFav"), "corazon");
    return cab(t("misLugares")) + `<div class="segmentado" role="group" aria-label="${esc(t("ordenar"))}">${["nombre", "cat"].concat(S.pos ? ["dist"] : []).map((o) =>
      `<button type="button" data-orden="${o}" aria-pressed="${o === orden}">${esc(t({ nombre: "porNombre", cat: "porCat", dist: "porDist" }[o]))}</button>`).join("")}</div>
      <ul class="lista">${ls.map(fila).join("")}</ul><button class="btn sec ancho" type="button" data-accion="favsARec">${icono("ruta")}${esc(t("todosAlRec"))}</button>`;
  },
  recorridos() {
    return cab(t("recorridos")) + `<button class="btn ancho" type="button" data-ir="arma">${icono("ruta")}${esc(t("armaTu"))}</button>
      ${S.miRec.ids.length ? `<p><button class="btn sec ancho" type="button" data-ir="mirec">${esc(t("miRecorrido"))} · ${esc(t("paradas", { n: S.miRec.ids.length }))}</button></p>` : ""}
      <ul class="lista">${S.recorridos.map((r) => `<li><button type="button" class="fila c-tinta" data-rec="${esc(r.id)}"><span class="mini">${fotoRec(r)}</span><span class="info"><b>${esc(deIdioma(r.nombre))}</b><small>${esc(t("paradas", { n: r.lugares.length }))} · ${esc(fDist(r.distancia_m))} · ${esc(t(r.modo === "auto" ? "auto" : "pie"))}</small></span></button></li>`).join("")}</ul>`;
  },
  recorrido(v) {
    const r = S.recorridos.find((x) => x.id === v.id); if (!r) return vacio(t("sinResultados"));
    const ls = r.lugares.map((i) => S.porId.get(i)).filter(Boolean);
    return cab(deIdioma(r.nombre)) + resumenRuta(r.distancia_m, r.duracion_s, r.modo) + pasos(ls, r.tramos, false) +
      `<div class="btn-fila"><button class="btn" type="button" data-accion="editarRec" data-id="${esc(r.id)}">${esc(t("personalizar"))}</button><a class="btn sec" href="${esc(gmapsRuta(ls, r.modo))}" target="_blank" rel="noopener">${esc(t("abrirRuta"))}</a></div>
      <p class="nota">${esc(t("segunMotor"))}</p>`;
  },
  mirec() {
    const ls = S.miRec.ids.map((i) => S.porId.get(i)).filter(Boolean);
    const modo = S.miRec.modo; const calc = S.miRec.calc;
    let h = cab(t("miRecorrido")) + chipCrucero() + `<div class="segmentado" role="group" aria-label="${esc(t("modo"))}">${["pie", "transporte", "auto"].map((m) => `<button type="button" data-modo="${m}" aria-pressed="${m === modo}">${esc(t(m))}</button>`).join("")}</div>`;
    if (!ls.length) return h + vacio(t("vacioRec"), "ruta");
    if (calc && calc.firma === firmaRec()) h += resumenRuta(calc.distancia_m, calc.duracion_s, modo);
    h += pasos(ls, calc && calc.firma === firmaRec() ? calc.tramos : null, true);
    if (S.miRec.error) h += `<p class="nota">${esc(t("rutaError"))}</p>`;
    if (modo === "transporte") h += `<p class="nota">${esc(t("transporteNota"))}</p><div class="btn-fila"><a class="btn" href="${esc(gmapsRuta(ls, modo))}" target="_blank" rel="noopener">${esc(t("abrirRuta"))}</a><a class="btn sec" href="${COMO_IR}" target="_blank" rel="noopener">Cómo Ir</a></div>`;
    else h += `<div class="btn-fila">${ls.length > 1 ? `<button class="btn" type="button" data-accion="calcular">${esc(t("calcular"))}</button>` : ""}<a class="btn sec" href="${esc(gmapsRuta(ls, modo))}" target="_blank" rel="noopener">${esc(t("abrirRuta"))}</a></div><p class="nota">${esc(t("privRuta"))}</p>`;
    return h;
  },
  arma(v) {
    const f = v.form || { tiempo: 4, ints: new Set(["historia"]), modo: "pie", inicio: S.pos ? "ubic" : "centro" };
    S.formArma = f;
    const op = (grupo, val, et, sel) => `<button type="button" class="opcion" data-form="${grupo}" data-val="${val}" aria-pressed="${sel}">${esc(et)}</button>`;
    return cab(t("armaTu")) + `<p class="nota">${esc(t("armaTuSub"))}</p>
      <div class="form-grupo"><b>${esc(t("tiempo"))}</b><div class="segmentado">${[[2, "t2"], [4, "t4"], [8, "t8"]].map(([x, k]) => op("tiempo", x, t(k), f.tiempo === x)).join("")}</div></div>
      <div class="form-grupo"><b>${esc(t("intereses"))}</b><div class="segmentado">${Object.keys(TXT.es.int).map((k) => op("ints", k, t("int." + k), f.ints.has(k))).join("")}</div></div>
      <div class="form-grupo"><b>${esc(t("modo"))}</b><div class="segmentado">${["pie", "transporte", "auto"].map((m) => op("modo", m, t(m), f.modo === m)).join("")}</div></div>
      <div class="form-grupo"><b>${esc(t("inicio"))}</b><div class="segmentado">${op("inicio", "centro", t("inicioCentro"), f.inicio === "centro")}${op("inicio", "puerto", t("inicioPuerto"), f.inicio === "puerto")}${op("inicio", "ubic", t("inicioUbic"), f.inicio === "ubic")}</div></div>
      <button class="btn ancho" type="button" data-accion="generar">${esc(t("generar"))}</button><p class="nota">${esc(t("privRuta"))}</p>`;
  },
  barrios() {
    const prior = Object.keys(S.barriosInfo);
    const otros = Object.values(S.datosSeg.barrios).map((b) => b.nombre).filter((n) => !prior.includes(n)).sort((a, b) => a.localeCompare(b));
    const btn = (n) => `<button type="button" data-barrio="${codBarrio(n)}">${esc(n)}</button>`;
    return cab(t("barrios")) + `<h3>${esc(t("barriosPrior"))}</h3><div class="segmentado">${prior.map(btn).join("")}</div><h3>${esc(t("otrosBarrios"))}</h3><div class="segmentado">${otros.map(btn).join("")}</div>`;
  },
  barrio(v) {
    const b = S.datosSeg.barrios[v.cod]; if (!b) return vacio(t("sinResultados"));
    const info = S.barriosInfo[b.nombre];
    const aqui = S.lugares.filter((p) => p.barrio_cod === Number(v.cod));
    const dest = aqui.filter((p) => p.destacado), comer = aqui.filter((p) => p.cat === "gastronomia" && p.sub !== "heladeria"), verdes = aqui.filter((p) => p.cat === "naturaleza");
    const otrosLug = aqui.filter((p) => !p.destacado && ["turismo", "cultura", "experiencias"].includes(p.cat) && p.sub !== "centro_barrial");
    const recs = S.recorridos.filter((r) => r.lugares.some((i) => S.porId.get(i)?.barrio_cod === Number(v.cod)));
    const sec = (tit, ls, n = 10) => (ls.length ? `<h3>${esc(tit)}</h3><div class="carrusel">${ls.slice(0, n).map(tarjeta).join("")}</div>` : "");
    return cab(b.nombre) + `<h3>${esc(t("sobreBarrio"))}</h3><p>${info ? esc(deIdioma(info)) : `<span class="nota">${esc(t("sinDescBarrio"))}</span>`}</p>
      ${sec(t("destacados"), dest)}${sec(t("cat.turismo") + " · " + t("cat.cultura"), otrosLug.sort((a, b) => (b.foto ? 1 : 0) - (a.foto ? 1 : 0)))}${sec(t("cat.naturaleza"), verdes)}${sec(t("cat.gastronomia"), comer.sort((a, b) => (b.foto ? 1 : 0) - (a.foto ? 1 : 0)), 12)}
      ${recs.length ? `<h3>${esc(t("recEnBarrio"))}</h3><div class="carrusel">${recs.map(tarjetaRec).join("")}</div>` : ""}
      <div class="btn-fila"><button class="btn" type="button" data-accion="verBarrio" data-cod="${esc(v.cod)}">${esc(t("verLugares", { n: aqui.filter((p) => p.cat !== "servicios").length }))}</button>
      <button class="btn sec" type="button" data-accion="segBarrio" data-cod="${esc(v.cod)}">${esc(t("infoSegBarrio"))}</button></div>`;
  },
  playas() {
    const ls = S.lugares.filter((p) => p.sub === "playa").sort((a, b) => (b.foto ? 1 : 0) - (a.foto ? 1 : 0) || nombreDe(a).localeCompare(nombreDe(b)));
    return cab(t("m.playas")) + `<p class="nota">${esc(t("aguaNota"))}</p><p><a class="btn sec ancho" href="${PLAYAS_OFICIAL}" target="_blank" rel="noopener">${icono("agua")}${esc(t("estadoOficial"))}</a></p>
      <p class="nota">${esc(t("aguaRecom"))} ${esc(t("noHabilitadas"))}</p><ul class="lista">${ls.map(filaPlaya).join("")}</ul>${S.playasIM ? `<p class="nota">${esc(t("aguaFuente"))}</p>` : ""}`;
  },
  info() {
    const ls = S.lugares.filter((p) => p.sub === "info_turistica" || p.sub === "terminal");
    return cab(t("m.info")) + `<p class="nota">${esc(t("infoTurNota"))}</p><ul class="lista">${ls.map(fila).join("")}</ul>
      <h3>${esc(t("infoPaginas"))}</h3>
      <div class="trans-grid"><a class="trans-btn" href="https://www.descubrimontevideo.uy/" target="_blank" rel="noopener">${icono("web")}<span><b>Descubrí Montevideo</b><small>Intendencia de Montevideo</small></span></a>
        <a class="trans-btn" href="https://www.gub.uy/ministerio-turismo/" target="_blank" rel="noopener">${icono("web")}<span><b>${esc(t("infoMintur"))}</b><small>gub.uy</small></span></a></div>
      <h3>${esc(t("infoAgencias"))}</h3><p class="nota">${esc(t("infoAgenciasTxt"))}</p>
      <p><a class="btn sec ancho" href="https://www.gub.uy/ministerio-turismo/prestadores-servicios-turisticos" target="_blank" rel="noopener">${icono("web")}${esc(t("infoRegistro"))}</a></p>
      <p><button class="btn sec ancho" type="button" data-ir="beneficios">${esc(t("benefTit"))}</button></p><p><button class="btn sec ancho" type="button" data-ir="moneda">${esc(t("monedaTit"))}</button></p>`;
  },
  accesibilidad() {
    const conf = S.lugares.filter((p) => p.acceso?.estado === "confirmada" && p.cat !== "servicios");
    const banios = S.lugares.filter((p) => p.sub === "banio" && p.acceso?.estado === "confirmada");
    return cab(t("accTitulo")) + `<p>${esc(t("accIntro"))}</p>
      <label class="interruptor"><input type="checkbox" data-accion="toggleAcc" ${S.filtros.acc ? "checked" : ""}><span>${esc(t("soloAccesibles"))}</span></label>
      <ul class="acc-leyenda"><li><span class="etq acc-confirmada">${esc(t("acc.confirmada"))}</span></li><li><span class="etq">${esc(t("acc.no_confirmada"))}</span></li><li><span class="etq acc-barreras">${esc(t("acc.barreras"))}</span></li></ul>
      <p class="nota">${esc(t("accNoConf"))}</p><p class="nota">${esc(t("accSinDatos"))}</p><p class="nota">${esc(t("accFuentes"))}</p>
      <h3>${esc(t("acc.confirmada"))} (${conf.length})</h3><ul class="lista">${conf.sort((a, b) => (b.destacado ? 1 : 0) - (a.destacado ? 1 : 0)).slice(0, 60).map(fila).join("")}</ul>
      ${banios.length ? `<h3>${esc(t("sub.banio"))} · ${esc(t("acc.confirmada"))} (${banios.length})</h3><ul class="lista">${banios.map(fila).join("")}</ul>` : ""}`;
  },
  seguridad() {
    const activa = S.seg.st.activa;
    return cab(t("segTitulo")) + `<label class="interruptor fuerte"><input type="checkbox" data-accion="toggleSeg" ${activa ? "checked" : ""}><span>${esc(t("mostrarCapa"))}</span></label>
      ${activa ? `<label class="interruptor"><input type="checkbox" data-accion="verLugares" ${S.ocultarLugares ? "" : "checked"}><span>${esc(t("verLugaresEncima"))}</span></label>` : ""}
      ${S.seg.panelHTML()}
      <p class="nota">${esc(t("servSeg"))}</p><div class="btn-fila"><a class="btn-911" href="tel:911">${icono("tel")}${esc(t("emergencia"))}</a><button class="btn sec" type="button" data-ir="ayuda">${esc(t("ayudaTit"))}</button></div>`;
  },
  segzona(v) {
    const nombre = S.seg.st.B ? S.seg.nombreZona(v.tipo, v.cod) : v.tipo === "barrio" ? nombreBarrio(v.cod) : "";
    return cab(nombre || t("segTitulo")) + (S.seg.st.activa ? "" : `<p><button type="button" class="btn sec" data-accion="segEnMapa">${esc(t("verEnMapa"))}</button></p>`) + `<div class="ficha-seg">${S.seg.fichaHTML(v.tipo, v.cod)}</div><p><button class="btn sec ancho" type="button" data-ir="ayuda">${esc(t("ayudaTit"))}</button></p>`;
  },
  segcomparar() { return cab(t("segComparar")) + `<div class="ficha-seg">${S.seg.compararHTML()}</div>`; },
  segmetodo() { return cab(t("segMetodo")) + S.seg.metodoHTML(); },
  // ---------- ayuda: ¿te pasó algo? (canales oficiales; un reporte en esta guía no es una denuncia) ----------
  ayuda() {
    return cab(t("ayudaTit")) + `<p class="ayuda-intro">${esc(t("ayudaIntro"))}</p>
      <a class="btn-911 grande" href="tel:911">${icono("tel")}${esc(t("ayuda911"))}</a>
      <h3>${esc(t("ayudaAppTit"))}</h3><p>${esc(t("ayudaAppTxt"))}</p>
      <p><a class="btn sec ancho" href="${AYUDA.app911}" target="_blank" rel="noopener">${icono("web")}${esc(t("ayudaAppBtn"))}</a></p>
      <p class="nota">${esc(t("ayudaAppAndroid"))}</p>
      <h3>${esc(t("ayudaDenTit"))}</h3><p>${esc(t("ayudaDenTxt"))}</p>
      <div class="btn-fila"><a class="btn" href="${AYUDA.denuncia}" target="_blank" rel="noopener">${icono("web")}${esc(t("ayudaDenBtn"))}</a>
      <button class="btn sec" type="button" data-accion="ayudaCapa" data-capa="comisaria">${icono("comisaria")}${esc(t("ayudaComisarias"))}</button></div>
      <h3>${esc(t("ayudaSaludTit"))}</h3>
      <div class="btn-fila"><button class="btn sec" type="button" data-accion="ayudaCapa" data-capa="hospital">${icono("hospital")}${esc(t("ayudaHospitales"))}</button></div>
      <h3>${esc(t("ayudaDocTit"))}</h3><p>${esc(t("ayudaDocTxt"))}</p>
      <p class="nota">${esc(t("ayudaFuente"))}</p>`;
  },
  // ---------- transporte: apps para pedir auto, radio taxi, ómnibus y alquileres ----------
  transporte() {
    const orden = (a, b) => (S.pos ? distA(a) - distA(b) : a.nombre.localeCompare(b.nombre));
    const autos = S.lugares.filter((p) => p.sub === "alquiler_autos").sort(orden), bicis = S.lugares.filter((p) => p.sub === "alquiler_bici").sort(orden);
    const ext = (href, ic, tit, sub, cls = "") => `<a class="trans-btn ${cls}" href="${esc(href)}" target="_blank" rel="noopener">${icono(ic)}<span><b>${esc(tit)}</b><small>${esc(sub)}</small></span></a>`;
    return cab(t("transTit")) + `<h3>${esc(t("transApps"))}</h3>
      <div class="trans-grid">${ext(UBER, "auto", "Uber", t("transAbrirApp"), "uber")}${ext(TRANSPORTE.cabify, "auto", "Cabify", t("transAbrirApp"), "cabify")}</div>
      <p class="nota">${esc(t("transAppsNota"))}</p>
      <h3>${esc(t("transTaxi"))}</h3>
      <a class="btn ancho" href="tel:141">${icono("tel")}${esc(t("transLlamar141"))}</a>
      <div class="trans-grid">${ext(TRANSPORTE.taxi141app, "taxi", "Taxi 141", t("transIphone"))}${ext(TRANSPORTE.voyEnTaxi, "taxi", "Voy en Taxi", t("transIphone"))}</div>
      <p class="nota">${esc(t("transAndroid"))}</p>
      <h3>${esc(t("transBus"))}</h3><p class="nota">${esc(t("transBusTxt"))}</p><p class="nota">${esc(t("transPago"))}</p>
      <div class="trans-grid">${ext(COMO_IR, "bus", t("transComoIr"), t("transOficial"))}<button type="button" class="trans-btn" data-accion="verParadas">${icono("bus")}<span><b>${esc(t("transParadas"))}</b><small>${esc(t("transEnMapa"))}</small></span></button></div>
      <h3>${esc(t("transAeroTit"))}</h3><p class="nota">${esc(t("transAeroTxt"))}</p>
      <div class="trans-grid">${ext(TRANSPORTE.aeropuerto, "web", t("transAeroBtn"), "aeropuertodecarrasco.com.uy")}</div>
      <h3>${esc(t("transBarcoTit"))}</h3><p class="nota">${esc(t("transBarcoTxt"))}</p>
      <div class="trans-grid">${ext(TRANSPORTE.buquebus, "barco", "Buquebus", "buquebus.com")}${ext(TRANSPORTE.coloniaExpress, "barco", "Colonia Express", "coloniaexpress.com")}</div>
      <h3>${esc(t("transAutos"))}</h3>${autos.length ? `<ul class="lista">${autos.map((p) => fila(p)).join("")}</ul>` : `<p class="nota">${esc(t("capaSinDatos"))}</p>`}
      ${bicis.length ? `<h3>${esc(t("transBicis"))}</h3><ul class="lista">${bicis.map((p) => fila(p)).join("")}</ul>` : ""}
      <p class="nota">${esc(t("transFuente"))}</p>`;
  },
  // ---------- traductor: frases útiles (con voz del dispositivo, sin conexión) y texto libre hacia Google Traductor ----------
  traductor() {
    if (!S.frases) { import("./frases.js").then((m) => { S.frases = m; if (S.vista?.v === "traductor") render(S.vista, true); }).catch(() => aviso(t("offline"), 4000)); return cab(t("m.traductor")) + `<p class="nota">${esc(t("cargando"))}</p>`; }
    const k = Math.max(0, S.frases.IDIOMAS.indexOf(S.lang)), destino = S.trA || (S.lang === "es" ? "en" : "es");
    const voz = "speechSynthesis" in window, dictado = !!(window.SpeechRecognition || window.webkitSpeechRecognition) && (!document.featurePolicy || document.featurePolicy.allowsFeature("microphone"));
    const nombresIdioma = { es: "Español", en: "English", pt: "Português", fr: "Français", zh: "中文" };
    return cab(t("m.traductor")) + `<p class="nota">${esc(t("trIntro"))}</p>
      <div class="form-grupo"><label for="trTexto"><b>${esc(t("trEscribi"))}</b></label><textarea id="trTexto" class="tr-texto" rows="3" maxlength="500" lang="${esc(S.lang)}">${esc(S.trTexto || "")}</textarea></div>
      <div class="tr-fila"><label for="trA">${esc(t("trA"))}</label><select id="trA">${Object.entries(nombresIdioma).map(([c, n]) => `<option value="${c}"${c === destino ? " selected" : ""}>${n}</option>`).join("")}</select>
        ${dictado ? `<button type="button" class="btn sec" data-accion="dictar" aria-pressed="false">${icono("mic")}${esc(t("trDictar"))}</button>` : ""}</div>
      <p><a class="btn ancho" id="trLink" href="${esc(googleTraductor(S.trTexto || "", destino))}" target="_blank" rel="noopener">${icono("web")}${esc(t("trBtn"))}</a></p>
      <p class="nota">${esc(t("trNota"))}</p>
      <h3>${esc(t("trFrases"))}</h3>
      <ul class="frases">${S.frases.FRASES.map((f, i) => `<li><div class="fr-tx"><b lang="es">${esc(f[0])}</b>${k ? `<small>${esc(f[k])}</small>` : ""}</div>
        <div class="fr-acc">${voz ? `<button type="button" class="icono-btn" data-accion="hablar" data-i="${i}" aria-label="${esc(t("trEscuchar"))}: ${esc(f[0])}">${icono("parlante")}</button>` : ""}<button type="button" class="icono-btn" data-accion="fraseGrande" data-i="${i}" aria-label="${esc(t("trMostrar"))}: ${esc(f[0])}">${icono("agrandar")}</button></div></li>`).join("")}</ul>
      <h3>${esc(t("trModismos"))}</h3>
      <ul class="consejos">${S.frases.MODISMOS.map((m) => `<li><b lang="es">${esc(m[0])}</b>: ${esc(m[1 + k])}</li>`).join("")}</ul>`;
  },
  // ---------- planes bajo techo (por si llueve) ----------
  lluvia() {
    const grupos = [["lluviaCultura", ["museo", "teatro", "centro_cultural", "galeria", "biblioteca"]], ["lluviaMercados", ["mercado", "centro_comercial"]], ["lluviaCafes", ["cafe"]]];
    const orden = (a, b) => (S.pos ? distA(a) - distA(b) : puntaje(b) - puntaje(a));
    return cab(t("lluviaTit")) + `<p class="nota">${esc(t("lluviaIntro"))}</p>` + grupos.map(([k, subs]) => {
      const ls = S.lugares.filter((p) => subs.includes(p.sub) && p.cat !== "servicios").sort(orden).slice(0, 12);
      return ls.length ? `<h3>${esc(t(k))}</h3><ul class="lista">${ls.map((p) => fila(p)).join("")}</ul>` : "";
    }).join("") + `<p class="nota">${esc(t("lluviaHorarios"))}</p>`;
  },
  // ---------- beneficios para extranjeros (solo lo estable; lo que cambia por temporada, en la página oficial) ----------
  beneficios() {
    return cab(t("benefTit")) + `<p>${esc(t("benefIntro"))}</p>
      <ul class="consejos"><li><b>${esc(t("benefAlojTit"))}</b> ${esc(t("benefAlojTxt"))}</li><li><b>${esc(t("benefOtrosTit"))}</b> ${esc(t("benefOtrosTxt"))}</li></ul>
      <p class="nota">${esc(t("benefTemporada"))} <a href="${AYUDA.beneficiosDecreto}" target="_blank" rel="noopener">${esc(t("benefDecreto"))}</a></p>
      <p><a class="btn ancho" href="${AYUDA.beneficios}" target="_blank" rel="noopener">${icono("web")}${esc(t("benefBtn"))}</a></p>
      <p class="nota">${esc(t("benefNota"))}</p><p><button class="btn sec ancho" type="button" data-ir="moneda">${esc(t("monedaTit"))}</button></p>`;
  },
  // ---------- modo crucero: «tengo X horas» desde el puerto ----------
  crucero() {
    const c = S.crucero, f = S.formCrucero || (S.formCrucero = { ints: new Set(["historia", "gastronomia"]) });
    const op = (k) => `<button type="button" class="opcion" data-form-crucero="${k}" aria-pressed="${f.ints.has(k)}">${esc(t("int." + k))}</button>`;
    return cab(t("cruceroTit")) + `<p>${esc(t("cruceroIntro"))}</p>${chipCrucero()}
      <div class="form-grupo"><label for="horaBordo"><b>${esc(t("cruceroHora"))}</b></label><input type="time" id="horaBordo" class="hora-bordo" value="${esc(c?.hora || "")}" required></div>
      <div class="form-grupo"><b>${esc(t("intereses"))}</b><div class="segmentado">${["historia", "gastronomia", "cultura", "fotografia", "playas"].map(op).join("")}</div></div>
      <button class="btn ancho" type="button" data-accion="generarCrucero">${icono("ruta")}${esc(t("cruceroArmar"))}</button>
      <p class="nota">${esc(t("cruceroNota", { m: CRUCERO_MARGEN }))}</p>`;
  },
  // ---------- actividades al aire libre: agenda oficial de la Intendencia (se renueva sola) + lugares de OpenStreetMap ----------
  actividades(v) {
    const A = S.acts;
    if (!A) return cab(t("actTit")) + `<p class="nota">${esc(t(S.actsError ? "sinResultados" : "cargando"))}</p>`;
    const acts = actividadesVigentes(), deps = A.osm?.lugares || [];
    const grupos = Object.keys(t("actTipo")).map((k) => [k, deps.filter((d) => d.tipo === k)]).filter(([, ls]) => ls.length);
    const fechas = (a) => (a.desde === a.hasta ? fFechaCorta(a.desde) : t("actFechas", { d: fFechaCorta(a.desde), h: fFechaCorta(a.hasta) }));
    return cab(t("actTit")) + `<p>${esc(t("actIntro"))}</p>
      <h3>${esc(t("actTemporada"))}</h3>${t("actIdioma") ? `<p class="nota">${esc(t("actIdioma"))}</p>` : ""}
      ${acts.length ? `<ul class="acts">${acts.map((a) => `<li class="act${v.foco === a.id ? " foco" : ""}" id="act-${esc(a.id)}">
        <div class="act-cab"><b>${esc(a.titulo)}</b>${a.gratis ? `<span class="etq gratis">${esc(t("actGratis"))}</span>` : ""}</div>
        ${a.resumen ? `<p>${esc(a.resumen)}</p>` : ""}
        <small>${esc(fechas(a))}${a.donde ? " · " + esc(t("actDonde", { d: a.donde })) : ""}${a.costo ? " · " + esc(t("actCosto", { c: fNum(a.costo, 0) })) : ""}</small>
        <div class="act-acc">${a.lugar && S.porId.has(a.lugar) ? `<a class="btn sec" href="#l=${esc(a.lugar)}">${icono("pin")}${esc(t("actVerMapa"))}</a>` : ""}<a class="btn sec" href="${esc(a.url)}" target="_blank" rel="noopener">${icono("web")}${esc(t("actWeb"))}</a></div></li>`).join("")}</ul>`
      : `<p class="nota">${esc(t("actNinguna"))}</p>`}
      <p><button class="btn sec ancho" type="button" data-ir="playas">${icono("agua")}${esc(t("m.playas"))}</button></p>
      <h3>${esc(t("actLugares"))}</h3><p class="nota">${esc(t("actLugaresIntro"))}</p>
      ${grupos.length ? grupos.map(([k, ls]) => `<h4>${esc(t("actTipo." + k))}</h4><ul class="deps">${ls.map((d) => `<li class="dep${v.foco === d.id ? " foco" : ""}" id="act-${esc(d.id)}"><span>${esc(d.nombre)}</span>
        <button class="mini-btn" type="button" data-accion="verPunto" data-id="${esc(d.id)}">${icono("pin")}<span class="vh">${esc(t("actVerMapa"))}: ${esc(d.nombre)}</span></button>${d.web ? `<a class="mini-btn" href="${esc(d.web)}" target="_blank" rel="noopener" title="${esc(t("actSitio"))}">${icono("web")}<span class="vh">${esc(t("actSitio"))}: ${esc(d.nombre)}</span></a>` : ""}</li>`).join("")}</ul>`).join("")
      : `<p class="nota">${esc(t("actLugaresNo"))}</p>`}
      <p class="nota">${esc(t("actPrivados"))}</p>
      <p class="nota">${A.agenda ? esc(t("actFuenteAg", { f: fFecha(A.agenda.generado.slice(0, 10)) })) + " " : ""}${A.osm ? esc(t("actFuenteOsm")) : ""}</p>`;
  },
  // ---------- conversor de moneda (cotización oficial del BCU, bajada cada día) ----------
  moneda() {
    const c = S.cotiz;
    if (!c) return cab(t("monedaTit")) + `<p class="nota">${esc(t(S.cotizError ? "monedaSinDatos" : "cargando"))}</p>`;
    const de = S.monedaDe || monedaInicial();
    const vieja = diasDesde(c.fecha) > 5;
    return cab(t("monedaTit")) + `<p>${esc(t("monedaIntro"))}</p>
      <div class="conversor"><label for="montoMoneda"><b>${esc(t("monedaMonto"))}</b></label>
        <div class="conv-fila"><input id="montoMoneda" type="number" inputmode="decimal" min="0" step="any" value="${esc(String(S.montoMoneda ?? 100))}">
        <select id="monedaDe" aria-label="${esc(t("monedaDe"))}">${MONEDAS_APP.map((m) => `<option value="${m}"${m === de ? " selected" : ""}>${esc(t("mon." + m))} (${m})</option>`).join("")}</select></div>
        <ul class="conv-res" id="convRes" aria-live="polite">${filasConversion()}</ul></div>
      <p class="nota">${esc(t("monedaFuente", { f: fFecha(c.fecha) }))}</p>${vieja ? `<p class="aviso-cierre">${esc(t("monedaVieja", { f: fFecha(c.fecha) }))}</p>` : ""}
      <p><button class="btn sec ancho" type="button" data-ir="beneficios">${esc(t("benefTit"))}</button></p>`;
  },
  fuentes() {
    const cuenta = {}; S.lugares.forEach((p) => { cuenta[p.fuente] = (cuenta[p.fuente] || 0) + 1; });
    const m = S.metaLugares;
    return cab(t("fuentesTitulo")) + `<p>${esc(t("fuentesIntro"))}</p><ul class="lista">${Object.entries(cuenta).sort((a, b) => b[1] - a[1]).map(([f, n]) => `<li class="fila">${icono("fuente")}<span class="info"><b>${esc(f)}</b><small>${n}</small></span></li>`).join("")}</ul>
      <h4>${esc(t("fuentesFechas"))}</h4><ul class="consejos">${Object.entries(m.fuentes_fecha || {}).map(([k, v]) => `<li><b>${esc(k)}</b>: ${esc(v.fecha.length === 4 ? v.fecha : fFecha(v.fecha))} · ${esc(t(v.tipo === "oficial" ? "tipoOficial" : "tipoColab"))}${v.nota ? ` <span class="nota">(${esc(v.nota)})</span>` : ""}</li>`).join("")}</ul>
      <h4>${esc(t("licencias"))}</h4><ul class="consejos">${Object.entries(m.fuentes).map(([k, v]) => `<li><b>${esc(k)}:</b> ${esc(v)}</li>`).join("")}</ul>
      <p class="nota">${esc(t("verificado", { f: fFecha(m.generado) }))} · ${m.total}</p>
      <p class="nota">Paradas: Intendencia de Montevideo. Recorridos: OSRM / routing.openstreetmap.de (FOSSGIS). ${esc(t("segTitulo"))}: Ministerio del Interior, INE.
        ${esc(t("agua"))}: Intendencia de Montevideo (datos abiertos)${S.playasIM ? " · " + esc(fFecha(S.playasIM.generado.slice(0, 10))) : ""}. ${esc(t("monedaTit"))}: Banco Central del Uruguay${S.cotiz ? " · " + esc(fFecha(S.cotiz.fecha)) : ""}.
        ${esc(t("actTit"))}: Intendencia de Montevideo (eventos.montevideo.gub.uy)${S.acts?.agenda ? " · " + esc(fFecha(S.acts.agenda.generado.slice(0, 10))) : ""}; © OpenStreetMap.</p>`;
  },
  privacidad() { return cab(t("privTitulo")) + `<div class="texto">${(PAGINAS.privacidad[S.lang] || PAGINAS.privacidad.en).map((p) => `<p>${esc(p)}</p>`).join("")}</div>`; },
  creditos() { return cab(t("creditosTitulo")) + `<div class="texto">${(PAGINAS.creditos[S.lang] || PAGINAS.creditos.en).map((p) => `<p>${esc(p)}</p>`).join("")}</div><p><a class="btn sec" href="https://github.com/Tincho1605/mapa-turistico-mvd" target="_blank" rel="noopener">GitHub</a></p>`; },
};

const VISTAS_POST = {
  traductor() {
    const txt = $("trTexto"), sel = $("trA"); if (!txt) return;
    const act = () => { S.trTexto = txt.value; S.trA = sel.value; $("trLink").href = googleTraductor(txt.value, sel.value); };
    txt.addEventListener("input", act); sel.addEventListener("change", act);
  },
  actividades(v) { if (v.foco) document.getElementById("act-" + v.foco)?.scrollIntoView({ block: "center", behavior: reducido() ? "auto" : "smooth" }); },
  lugar(v) { const p = S.porId.get(v.id); if (!p) return; cerrarMini({ restaurar: false }); resaltar(p); if (!v.sinZoom) enfocar(p.lat, p.lon, v.zoomActual ? S.mapa.getZoom() : 16); cargarParadas().then(() => pintarParadasCerca(p)); },
  recorrido(v) { const r = S.recorridos.find((x) => x.id === v.id); if (r) dibujarRuta(r.lugares.map((i) => S.porId.get(i)).filter(Boolean), r.geometria); },
  mirec() { const ls = S.miRec.ids.map((i) => S.porId.get(i)).filter(Boolean); const c = S.miRec.calc; dibujarRuta(ls, c && c.firma === firmaRec() ? c.geometria : null); },
  barrio(v) { const b = S.datosSeg.barrios[v.cod]; if (b) ir(b.etiqueta, 15, { duracion: 0.6 }); },
  cerca() { pintarParadasCercaVos(); },
};

function pie() {
  return `<nav class="pie-panel">${["info", "accesibilidad", "seguridad", "fuentes", "privacidad", "creditos"].map((k) => `<a href="#${k}">${esc(t("m." + k))}</a>`).join("")}<a href="tel:911">${esc(t("emergencia"))}</a></nav>`;
}
const codBarrio = (n) => Object.keys(S.datosSeg.barrios).find((c) => S.datosSeg.barrios[c].nombre === n);
const nombreBarrio = (c) => S.datosSeg.barrios[c]?.nombre || "";
function fotoRec(r) {   // portada elegida a mano para cada recorrido; si falta, la primera parada con foto
  const p = (r.portada && S.porId.get(r.portada)?.foto ? S.porId.get(r.portada) : null) || r.lugares.map((i) => S.porId.get(i)).find((x) => x && x.foto);
  return p ? `<img data-src="${esc(p.foto.src)}" alt="" decoding="async">` : icono("ruta");
}
function tarjetaRec(r) {
  return `<button type="button" class="tarjeta rec c-tinta" data-rec="${esc(r.id)}"><div class="img">${fotoRec(r)}</div><div class="txt"><b>${esc(deIdioma(r.nombre))}</b><small>${esc(t("paradas", { n: r.lugares.length }))} · ${esc(fDist(r.distancia_m))}</small></div></button>`;
}

// ---------- ficha de lugar ----------
const fechaFuente = (f) => S.metaLugares?.fuentes_fecha?.[f];
function reserva(p, clase = "foto-reserva") {   // diseño de reserva cuando no hay foto confiable (nunca una foto genérica)
  return `<div class="${clase} c-${p.cat}" role="img" aria-label="${esc(subDe(p))}">${iconoLugar(p)}<span>${esc(subDe(p))}</span></div>`;
}
// «Mo-Fr 09:00-18:00; Sa off» → «lun–vie 09:00–18:00 · sáb cerrado» (si no se entiende, se muestra tal cual)
function textoWeb(u) {
  const x = new URL(u), host = x.hostname.replace(/^www\./, "");
  const red = /^(instagram|facebook|twitter|x|tiktok|linktr)\.(com|ee)$/.test(host);
  return red ? host + x.pathname.replace(/\/$/, "").slice(0, 40) : host;
}
function horarioLegible(oh) {
  const D = { Mo: 0, Tu: 1, We: 2, Th: 3, Fr: 4, Sa: 5, Su: 6 }, nom = t("dias");
  if (oh.trim() === "24/7") return "24 h";
  return oh.split(";").map((r) => r.trim()).filter(Boolean).map((r) => r
    .replace(/\b(Mo|Tu|We|Th|Fr|Sa|Su)\b/g, (d) => nom[D[d]]).replace(/\bPH\b/g, t("feriados")).replace(/\b(off|closed)\b/g, t("cerrado")).replace(/-?\b(sunrise|sunset)\b/g, (x) => (x[0] === "-" ? "–" : "") + t(x.endsWith("sunset") ? "atardecer" : "amanecer"))
    .replace(/(\d{2}:\d{2})-(\d{2}:\d{2})/g, "$1–$2").replace(/([a-zá-ú]{3})-([a-zá-ú]{3})/gi, "$1–$2").replace(/,(?=\S)/g, ", ")).join(" · ");
}
function datoHorario(p) {
  const r = p.horario_ref, u = r && urlSegura(r.url), nota = r?.nota && deIdioma(r.nota);
  const fuente = r ? `${u ? `<a href="${esc(u)}" target="_blank" rel="noopener">` : ""}${esc(r.fuente === "propio" ? t("suSitioWeb") : r.fuente)}${u ? "</a>" : ""} · ${esc(fFecha(r.fecha))}` : esc(p.id.startsWith("osm-") ? t("horarioOsm") : t("fuentePrecio", { f: p.fuente }));
  return [p.horario ? esc(horarioLegible(p.horario)) : p.cerrado ? `<b>${esc(t("cerradoPorAhora"))}</b>` : "", nota ? esc(nota) : "", `<small class="nota">${fuente}. ${esc(t("confirmaAntes"))}</small>`].filter(Boolean).join("<br>");
}
// Una línea clara para quien está de paseo: si está abierto, hasta qué hora; si no, cuándo abre.
function lineaVisita(p) {
  const e = estadoVisita(p);
  if (e.k === "abierto") return ["abierto", t("abiertoAhora") + (e.hasta != null ? " · " + t("hastaLas", { h: hora(e.hasta) }) : "")];
  if (e.k === "cerrado") return ["cerrado", t("cerradoCorto") + (e.abre == null ? "" : " · " + (e.en === 0 ? t("abreHoy", { h: hora(e.abre) }) : e.en === 1 ? t("abreManana", { h: hora(e.abre) }) : t("abreDia", { d: t("dias")[e.dia], h: hora(e.abre) })))];
  if (e.k === "temporal") return ["temporal", t(p.cerrado ? "cerradoPorAhora" : "puedeCerrado")];
  if (e.k === "visitas") return ["info", t("conVisitas")];
  if (e.k === "aire") return ["aire", t("alAireLibre")];
  if (e.k === "texto") return ["info", horarioLegible(p.horario).slice(0, 60)];
  return ["nada", t("sinHorario")];
}
function filaTur({ p, m }) {
  const [k, txt] = lineaVisita(p), ti = tiempoHasta(m);
  const img = p.foto ? `<img data-src="${esc(p.foto.src)}" alt="" decoding="async">` : iconoLugar(p);
  const precio = p.precio && p.sub !== "playa" ? " · " + t(p.precio === "gratis" ? "gratis" : "conCosto") : "";
  return `<li><button type="button" class="fila tur c-${p.cat}" data-lugar="${esc(p.id)}"><span class="mini${p.foto ? "" : " sin-foto"}">${img}</span><span class="info"><b>${esc(nombreDe(p))}</b><small>${esc(subDe(p) + (p.barrio ? " · " + p.barrio : "") + precio)}</small><small class="estado ${k}">${esc(txt)}</small></span><span class="dist">${esc(fDist(m))}<small>${icono(ti.modo === "pie" ? "caminar" : "auto")}<span class="solo-lector">${esc(t(ti.modo === "pie" ? "pie" : "auto"))} </span>${esc(t("min", { n: ti.min }))}</small></span></button></li>`;
}
function estadoHorario(p) {
  if (p.cerrado) return `<span class="etq ojo">${esc(t("cerradoPorAhora"))}</span>`;
  const a = abiertoAhora(p.horario);
  return a == null ? "" : `<span class="etq ${a ? "abierto" : "cerrado"}">${esc(t(a ? "abiertoAhora" : "cerradoAhora"))}</span>`;
}
function fichaLugar(p) {
  const fav = S.favs.has(p.id), d = distA(p);
  const dato = (ic, et, val) => `<div class="dato">${icono(ic)}<div><span class="et">${esc(et)}</span>${val}</div></div>`;
  let h = cab(nombreDe(p));
  if (p.foto) {
    const lic = urlSegura(p.foto.licencia_url), pag = urlSegura(p.foto.pagina);
    h += `<figure class="foto"><img src="${esc(p.foto.src)}" alt="${esc(nombreDe(p))}" decoding="async"><figcaption>${pag ? `<a href="${esc(pag)}" target="_blank" rel="noopener">` : ""}${esc(t("fotoDe", { a: p.foto.autor, l: p.foto.licencia }))}${pag ? "</a>" : ""}${lic ? ` · <a href="${esc(lic)}" target="_blank" rel="noopener">${esc(t("licencia"))}</a>` : ""}</figcaption></figure>`;
  } else h += reserva(p);
  const acc = p.acceso?.estado || "no_confirmada";
  h += `<div class="etiquetas"><span class="etq cat c-${p.cat}">${esc(subDe(p))}</span>${p.barrio ? `<button type="button" class="etq" data-barrio="${esc(p.barrio_cod)}">${esc(p.barrio)}</button>` : ""}${p.destacado ? `<span class="etq dest">★ ${esc(t("destacado"))}</span>` : ""}${p.aviso_cierre ? `<span class="etq ojo">${esc(t("puedeCerrado"))}</span>` : estadoHorario(p)}<span class="etq acc-${acc}">${esc(t("acc." + acc))}</span></div>`;
  h += `<div class="acciones">
    <a class="accion" href="${esc(gmapsNavegar(p, distA(p) > 3000))}" target="_blank" rel="noopener">${icono("llegar")}${esc(t("comoLlegar"))}</a>
    <button type="button" class="accion" data-accion="fav" data-id="${esc(p.id)}" aria-pressed="${fav}">${icono("corazon")}${esc(t(fav ? "guardado" : "guardar"))}</button>
    <button type="button" class="accion" data-accion="compartir" data-id="${esc(p.id)}">${icono("compartir")}${esc(t("compartir"))}</button>
    <button type="button" class="accion" data-accion="aRec" data-id="${esc(p.id)}">${icono("mas")}${esc(t("agregarRec"))}</button></div>`;
  if (p.aviso_cierre) h += `<p class="aviso-cierre">${esc(t("avisoCierre"))} <a href="${esc(urlSegura(p.aviso_cierre.url) || "#")}" target="_blank" rel="noopener">Wikipedia</a></p>`;
  // Textos: ¿por qué visitar? (curado), contexto (Wikipedia), descripción de la fuente, o la breve de Wikidata.
  if (p.porque) h += `<div class="porque"><h4>${esc(t("porque"))}</h4><p>${esc(deIdioma(p.porque))}</p></div>`;
  const ctx = p.contexto && deIdioma(p.contexto);
  if (ctx) h += `<div class="contexto"><h4>${esc(t("contexto"))}</h4><p>${esc(ctx.texto)}</p><small class="nota">${esc(t("wikiFuente"))} · <a href="${esc(urlSegura(ctx.url) || "#")}" target="_blank" rel="noopener">${esc(t("leerArticulo"))}</a>${!p.contexto[S.lang] ? " · " + esc(t("enOtroIdioma")) : ""}</small></div>`;
  if (p.desc) h += `<div class="desc"><p>${esc(p.desc.es)}</p><small class="nota">${esc(t("descFuente", { fuente: p.desc_fuente || p.fuente }))}${S.lang !== "es" ? " " + esc(t("textoOriginal")) : ""}</small></div>`;
  if (!p.porque && !ctx && !p.desc) {
    const r = p.datos?.resumen && deIdioma(p.datos.resumen);
    h += r ? `<p class="resumen-wd">${esc(r.charAt(0).toUpperCase() + r.slice(1))}. <small class="nota">(Wikidata)</small></p>` : `<p class="nota">${esc(t("sinDesc"))}</p>`;
  }
  // Datos: solo se muestran los que existen. Web y accesibilidad dicen explícitamente si no están confirmadas.
  h += '<div class="datos">';
  if (p.direccion) h += dato("pin", t("direccion"), `${esc(p.direccion)}<button type="button" class="mini-btn" data-accion="copiar" data-txt="${esc(p.direccion)}">${esc(t("copiarDir"))}</button>`);
  else if (p.direccion_aprox) h += dato("pin", t("direccion"), `${esc(t("dirAprox", { c: p.direccion_aprox }))}<br><small class="nota">${esc(t("dirAproxNota"))}</small>`);
  if (d != null) h += dato("dist", t("distancia"), esc(t("aDist", { d: fDist(d) })));
  if (p.horario || p.horario_ref) h += dato("reloj", t("horario"), datoHorario(p));
  if (p.precio && ["turismo", "cultura", "experiencias", "naturaleza"].includes(p.cat)) h += dato("ticket", t("precio"), `${esc(t(p.precio === "gratis" ? "gratis" : "conCosto"))} <small class="nota">(${esc(t("fuentePrecio", { f: "OpenStreetMap" }))})</small>`);
  const a = p.acceso;
  h += dato("silla", t("accesibilidad"), a ? `<b>${esc(t("acc." + a.estado))}</b>${a.detalle ? `<br>${esc(a.detalle)}` : ""}${a.banio_accesible ? `<br>${esc(t("banioAcc"))}` : ""}<br><small class="nota">${esc(a.fuente)}${a.fecha ? " · " + esc(t("accFecha", { f: a.fecha })) : ""}</small>` : `<span class="sin">${esc(t("acc.no_confirmada"))}</span><br><small class="nota">${esc(t("accNoConf"))}</small>`);
  const web = urlSegura(p.web);
  h += dato("web", t("web"), web ? `<a href="${esc(web)}" target="_blank" rel="noopener nofollow">${esc(textoWeb(web))}</a><br><small class="nota">${esc(t("webSegun", { f: p.web_fuente || p.fuente }))}</small>` : `<span class="sin">${esc(t("sinWeb"))}</span>`);
  const tel = telSeguro(p.tel); if (tel) h += dato("tel", t("telefono"), `<a href="${esc(tel)}">${esc(p.tel)}</a>`);
  if (p.datos?.inicio || p.datos?.arquitectos) h += dato("edificio", t("datosExtra"), [p.datos.inicio ? esc(t("desde", { a: p.datos.inicio })) : "", p.datos.arquitectos ? esc(t("arquitecto", { a: p.datos.arquitectos.join(", ") })) : ""].filter(Boolean).join("<br>") + `<br><small class="nota">Wikidata</small>`);
  if (p.sub === "playa") h += dato("agua", t("agua"), datoAgua(p));
  h += '</div><div id="paradasCerca"></div>';
  const wiki = p.datos?.wiki && deIdioma(p.datos.wiki);
  h += `<div class="btn-fila">${wiki && urlSegura(wiki) && !ctx ? `<a class="btn sec" href="${esc(urlSegura(wiki))}" target="_blank" rel="noopener">${esc(t("leerMas"))}</a>` : ""}<a class="btn sec" href="${esc(gmapsLugar(p))}" target="_blank" rel="noopener">${esc(t("abrirMaps"))}</a><a class="btn sec" href="${esc(wazeNavegar(p))}" target="_blank" rel="noopener">${icono("llegar")}${esc(t("irWaze"))}</a><a class="btn sec" href="${esc(uberHasta(p))}" target="_blank" rel="noopener">${icono("auto")}${esc(t("uberHasta"))}</a></div>`;
  // Origen y confiabilidad del dato
  const ref = urlSegura(p.url_ref), ff = fechaFuente(p.fuente), conf = p.validacion === "oficial";
  h += `<div class="fuente"><span class="etq ${conf ? "conf" : "noconf"}">${esc(t(conf ? "confirmado" : "noConfirmado"))}</span>
    <p>${esc(t("fuente"))}: ${ref ? `<a href="${esc(ref)}" target="_blank" rel="noopener">${esc(p.fuente)}</a>` : esc(p.fuente)}${ff ? ` · ${esc(t("versionFuente", { f: ff.fecha.length === 4 ? ff.fecha : fFecha(ff.fecha) }))}` : ""}<br>${esc(t("consultado", { f: fFecha(p.verificado) }))}${p.ref_porque && urlSegura(p.ref_porque) ? ` · <a href="${esc(urlSegura(p.ref_porque))}" target="_blank" rel="noopener">${esc(t("porque"))}: ref.</a>` : ""}${p.fuentes_extra ? "<br>" + esc(t("masFuentes", { f: [...new Set(p.fuentes_extra.map((x) => x.fuente))].join(", ") })) : ""}</p></div>`;
  return h;
}

// ---------- paradas de ómnibus ----------
async function cargarParadas() {
  if (S.paradas) return S.paradas;
  try { const d = await cargar("data/paradas.json"); S.paradas = d.paradas; S.paradasFecha = d.fecha_fuente; } catch { S.paradas = []; }
  return S.paradas;
}
function paradasCerca(lat, lon, radio = 400, n = 3) {
  const cerca = (S.paradas || []).map((s) => [s, distancia([lat, lon], [s.lat, s.lon])]).filter((x) => x[1] <= radio).sort((a, b) => a[1] - b[1]);
  return agruparParadas(cerca).slice(0, n);
}
// Paradas con el mismo cruce a menos de 120 m suelen ser la misma esquina en sentidos opuestos: se muestran juntas.
function agruparParadas(lista) {
  const grupos = [];
  for (const [s, d] of lista) {
    const k = normalizar(s.calle) + "|" + normalizar(s.esq);
    const g = grupos.find((x) => x.k === k && distancia([x.s.lat, x.s.lon], [s.lat, s.lon]) < 120);
    if (g) { g.n++; s.l.forEach((l) => g.l.add(l)); } else grupos.push({ k, s, d, n: 1, l: new Set(s.l) });
  }
  return grupos.map((g) => ({ ...g, l: [...g.l].sort((a, b) => a.length - b.length || a.localeCompare(b)) }));
}
function htmlParadas(gs) {
  return `<h3>${esc(t("paradasCerca"))}</h3><ul class="lista">${gs.map((g) => `<li class="fila">${icono("bus")}<span class="info"><b>${esc(g.s.calle)}${g.s.esq ? " " + esc(t("y")) + " " + esc(g.s.esq) : ""}</b><small>${g.n > 1 ? esc(t("paradasCruce", { n: g.n })) + " · " : ""}${esc(t("lineas"))}: ${esc(g.l.slice(0, 14).join(", "))}${g.l.length > 14 ? "…" : ""}</small></span><span class="dist">${esc(t("aMetros", { m: Math.round(g.d / 10) * 10 }))}</span></li>`).join("")}</ul>
    <p class="nota">${esc(t("paradasFecha", { f: fFecha(S.paradasFecha || "2023-02-27") }))} <a href="${COMO_IR}" target="_blank" rel="noopener">${esc(t("verComoIr"))}</a></p>`;
}
function pintarParadasCerca(p) {
  const cont = $("paradasCerca"); if (!cont || S.vista?.id !== p.id) return;
  const gs = paradasCerca(p.lat, p.lon); if (gs.length) cont.innerHTML = htmlParadas(gs);
}
async function pintarParadasCercaVos() {
  await cargarParadas(); const cont = $("paradasCercaVos"); if (!cont || !S.pos) return;
  const gs = paradasCerca(S.pos[0], S.pos[1], 500, 4); if (gs.length) cont.innerHTML = htmlParadas(gs);
}
async function actualizarParadas() {
  const on = S.capas.paradas, z = S.mapa.getZoom();
  sincronizarCapas();
  if (!on || z < 16) { if (S.capaParadas) S.capaParadas.clearLayers(); return; }
  await cargarParadas();
  if (!S.capaParadas) S.capaParadas = L.layerGroup().addTo(S.mapa);
  S.capaParadas.clearLayers();
  const b = S.mapa.getBounds().pad(0.1);
  S.paradas.filter((s) => b.contains([s.lat, s.lon])).slice(0, 400).forEach((s) => {
    L.marker([s.lat, s.lon], { icon: L.divIcon({ className: "", html: '<div class="parada-mk"></div>', iconSize: [14, 14] }), title: s.calle })
      .bindPopup(() => { const d = document.createElement("div"); d.innerHTML = `<b>${esc(s.calle)}${s.esq ? " " + esc(t("y")) + " " + esc(s.esq) : ""}</b><br>${esc(t("lineas"))}: ${esc(s.l.join(", "))}<br><small>${esc(t("paradasFecha", { f: fFecha(S.paradasFecha || "2023-02-27") }))}</small><br><a href="${COMO_IR}" target="_blank" rel="noopener">${esc(t("verComoIr"))}</a>`; return d; })
      .addTo(S.capaParadas);
  });
}

// ---------- recorridos ----------
function resumenRuta(dm, ds, modo) {
  return `<div class="resumen"><div><small>${esc(t("distTotal"))}</small><b>${esc(fDist(dm))}</b></div><div><small>${esc(t("tiempoTraslado"))} · ${esc(t(modo === "auto" ? "auto" : "pie"))}</small><b>${esc(fDur(ds))}</b></div></div>`;
}
function pasos(ls, tramos, editable) {
  return `<ol class="pasos">${ls.map((p, i) => `<li class="paso"><span class="n">${i + 1}</span><div><b data-lugar="${esc(p.id)}">${esc(nombreDe(p))}</b><p>${esc(p.porque ? (deIdioma(p.porque)) : subDe(p) + (p.barrio ? " · " + p.barrio : ""))}</p>
    ${tramos && i < ls.length - 1 && tramos[i] ? `<div class="tramo">↓ ${esc(t("tramo", { d: fDist(tramos[i].distancia_m), t: fDur(tramos[i].duracion_s) }))}</div>` : ""}</div>
    ${editable ? `<div class="ctrl"><button type="button" data-accion="subir" data-i="${i}" aria-label="${esc(t("subir"))}" ${i === 0 ? "disabled" : ""}>↑</button><button type="button" data-accion="bajar" data-i="${i}" aria-label="${esc(t("bajar"))}" ${i === ls.length - 1 ? "disabled" : ""}>↓</button><button type="button" data-accion="quitar" data-i="${i}" aria-label="${esc(t("quitar"))}">×</button></div>` : ""}</li>`).join("")}</ol>`;
}
function limpiarRuta() { if (S.capaRuta) { S.mapa.removeLayer(S.capaRuta); S.capaRuta = null; } }
function dibujarRuta(ls, geometria) {
  limpiarRuta(); if (!ls.length) return;
  S.capaRuta = L.layerGroup().addTo(S.mapa);
  if (geometria) L.polyline(geometria, { color: "#0f2a3d", weight: 5, opacity: 0.85 }).addTo(S.capaRuta);
  ls.forEach((p, i) => L.marker([p.lat, p.lon], { zIndexOffset: 1000, icon: L.divIcon({ className: "", html: `<div class="num-parada">${i + 1}</div>`, iconSize: [26, 26] }) })
    .on("click", () => abrir({ v: "lugar", id: p.id })).addTo(S.capaRuta));
  S.mapa.fitBounds(L.latLngBounds(geometria || ls.map((p) => [p.lat, p.lon])).pad(0.15), { paddingTopLeft: [columna(), 0], paddingBottomRight: [0, !lateral() ? window.innerHeight * 0.45 : 0] });
}
const firmaRec = () => S.miRec.modo + ":" + S.miRec.ids.join(",") + (S.miRec.inicio ? ":" + S.miRec.inicio.join(",") : "");
function guardarRec() { const { calc, error, ...resto } = S.miRec; almacen.guardar("mirec", resto); }
async function calcularRuta() {
  const ls = S.miRec.ids.map((i) => S.porId.get(i)).filter(Boolean);
  if (ls.length < 2 || S.miRec.modo === "transporte") return;
  const btn = document.querySelector('[data-accion="calcular"]'); if (btn) { btn.disabled = true; btn.textContent = t("calculando"); }
  const perfil = S.miRec.modo === "auto" ? ["routed-car", "driving"] : ["routed-foot", "foot"];
  const coords = ls.map((p) => `${p.lon.toFixed(5)},${p.lat.toFixed(5)}`).join(";");
  S.miRec.error = false;
  try {
    const ac = new AbortController(); const to = setTimeout(() => ac.abort(), 12000);
    const r = await fetch(`https://routing.openstreetmap.de/${perfil[0]}/route/v1/${perfil[1]}/${coords}?overview=simplified&geometries=geojson&steps=false`, { signal: ac.signal, referrerPolicy: "no-referrer", credentials: "omit" });
    clearTimeout(to);
    const j = await r.json();
    if (j.code !== "Ok" || !j.routes?.[0]) throw new Error("ruta");
    const ro = j.routes[0];
    const geom = ro.geometry.coordinates.filter((c) => Array.isArray(c) && Number.isFinite(c[0]) && Number.isFinite(c[1])).map(([lon, lat]) => [lat, lon]);
    S.miRec.calc = { firma: firmaRec(), distancia_m: Number(ro.distance) || 0, duracion_s: Number(ro.duration) || 0, geometria: geom,
      tramos: ro.legs.map((l) => ({ distancia_m: Number(l.distance) || 0, duracion_s: Number(l.duration) || 0 })) };
  } catch { S.miRec.error = true; }
  if (S.vista?.v === "mirec") render(S.vista, true);
}
const INTERES = {
  historia: (p) => ["edificio_historico", "monumento", "plaza", "museo", "memoria"].includes(p.sub),
  gastronomia: (p) => p.cat === "gastronomia",
  playas: (p) => ["playa", "parque", "jardin", "mirador"].includes(p.sub),
  cultura: (p) => ["museo", "teatro", "centro_cultural", "galeria", "carnaval"].includes(p.sub),
  fotografia: (p) => ["mirador", "monumento", "plaza", "edificio_historico", "playa"].includes(p.sub) || (p.destacado && p.foto),
  economico: (p) => ["plaza", "parque", "playa", "mirador", "monumento", "jardin", "feria"].includes(p.sub) || p.precio === "gratis",
  romantico: (p) => ["mirador", "playa", "jardin"].includes(p.sub) || p.destacado === "rosedal",
  familia: (p) => ["parque", "jardin", "playa", "familiar", "museo"].includes(p.sub),
  poco: (p) => !p.destacado && p.validacion === "oficial" && ["monumento", "museo", "centro_cultural", "memoria", "carnaval"].includes(p.sub) && ![1, 2].includes(p.barrio_cod),
};
function generarRecorrido(f) {
  const inicio = f.inicio === "ubic" && S.pos ? S.pos : f.inicio === "puerto" ? PUERTO : CENTRO;
  const n = f.n || { 2: 4, 4: 6, 8: 9 }[f.tiempo];
  const radio = f.modo === "pie" ? { 2: 2500, 4: 4000, 8: 6000 }[f.tiempo] : 14000;
  const ints = [...f.ints];
  let cand = S.lugares.filter((p) => p.cat !== "servicios" && p.sub !== "centro_barrial" && ints.some((i) => INTERES[i](p)) && distancia(inicio, [p.lat, p.lon]) <= radio);
  const puntaje = (p) => (p.destacado ? 4 : 0) + (p.foto ? 1.5 : 0) + (p.porque ? 1 : 0) + (p.validacion === "oficial" ? 0.5 : 0);
  // no repetir demasiados restaurantes
  const maxPorSub = { restaurante: 2, cafe: 1, bar: 1, heladeria: 1, parrilla: 1 };
  const elegidos = []; let actual = inicio; const usados = {};
  while (elegidos.length < n && cand.length) {
    cand.sort((a, b) => (puntaje(b) - distancia(actual, [b.lat, b.lon]) / (f.modo === "pie" ? 400 : 2500)) - (puntaje(a) - distancia(actual, [a.lat, a.lon]) / (f.modo === "pie" ? 400 : 2500)));
    const p = cand.shift();
    if (maxPorSub[p.sub] !== undefined && (usados[p.sub] || 0) >= maxPorSub[p.sub]) continue;
    if (elegidos.some((e) => distancia([e.lat, e.lon], [p.lat, p.lon]) < 60)) continue;
    usados[p.sub] = (usados[p.sub] || 0) + 1; elegidos.push(p); actual = [p.lat, p.lon];
  }
  return elegidos;
}

// ---------- datos diarios: agua de las playas y cotizaciones (archivos que se bajan cada día de fuentes oficiales) ----------
async function cargarDiarios() {
  const [pl, co, ac, sv] = await Promise.allSettled([cargar("data/playas.json"), cargar("data/cotizaciones.json"), cargar("data/actividades.json"), cargar("data/servicios_osm.json")]);
  if (sv.status === "fulfilled") agregarServiciosOsm(sv.value);
  if (pl.status === "fulfilled") S.playasIM = pl.value;
  if (co.status === "fulfilled") S.cotiz = co.value; else S.cotizError = true;
  if (ac.status === "fulfilled") { S.acts = ac.value; construirIndice(); } else S.actsError = true;   // las actividades también se buscan
  const v = S.vista?.v;
  if (v === "playas" || v === "moneda" || v === "actividades" || (v === "lugar" && S.porId.get(S.vista.id)?.sub === "playa")) render(S.vista, true);
}
// Se suman a los lugares como servicios: se ven en el mapa solo si la persona enciende su capa, y se encuentran en el buscador.
// nombres que pone el script cuando el lugar no tiene nombre en OpenStreetMap: en otros idiomas se muestra el tipo traducido
const NOMBRES_GENERICOS = ["Cajero automático", "Casa de cambio", "Alquiler de bicicletas", "Farmacia", "Supermercado"];
function agregarServiciosOsm(d) {
  const fecha = String(d.generado || "").slice(0, 10), tipos = { n: "node", w: "way", r: "relation" };
  for (const x of d.lugares || []) {
    if (S.porId.has(x.id) || !Number.isFinite(x.lat) || !LIMITES.contains([x.lat, x.lon]) || !SERV.includes(x.sub)) continue;
    const b = barrioEn([x.lat, x.lon]);
    const p = { id: x.id, nombre: x.nombre, cat: "servicios", sub: x.sub, tipo: x.tipo, lat: x.lat, lon: x.lon, web: x.web, tel: x.tel, horario: x.horario, direccion: x.direccion,
      fuente: "OpenStreetMap", url_ref: tipos[x.id[4]] ? `https://www.openstreetmap.org/${tipos[x.id[4]]}/${x.id.slice(5)}` : null, verificado: fecha, validacion: "colaborativa",
      barrio: b?.nombre, barrio_cod: b?.cod, generico: NOMBRES_GENERICOS.some((g) => normalizar(g) === normalizar(x.nombre)) };
    S.lugares.push(p); S.porId.set(p.id, p);
  }
  construirIndice(); refrescarMarcadores(); pintarChips();   // pintarChips rehace el panel de capas: las capas nuevas pasan a estar disponibles
  if (["transporte", "cerca", "lista"].includes(S.vista?.v)) render(S.vista, true);   // si la sección ya estaba abierta, que aparezcan
}
// En qué barrio cae un punto (los polígonos de barrios.json)
function enAnillo([y, x], anillo) {
  let dentro = false;
  for (let i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
    const [xi, yi] = anillo[i], [xj, yj] = anillo[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) dentro = !dentro;
  }
  return dentro;
}
function barrioEn(pt) {
  for (const f of S.geo?.features || []) {
    const g = f.geometry, polis = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
    if (polis.some((pol) => enAnillo(pt, pol[0]) && !pol.slice(1).some((h) => enAnillo(pt, h)))) {
      const cod = String(f.properties.codigo);
      return { cod, nombre: S.datosSeg?.barrios?.[cod]?.nombre || f.properties.nombre || "" };
    }
  }
  return null;
}

// ---------- aviso de precaución por zona (en lugar del mapa de calor, que queda apagado y opcional) ----------
// Con la ubicación activada, si la persona entra a un barrio donde en los últimos 12 meses se denunciaron bastantes más robos
// (rapiñas y hurtos) por km² que en el promedio de Montevideo, se le avisa una vez con el porcentaje.
// Es una comparación de denuncias registradas (Ministerio del Interior), no una probabilidad individual de que le roben a alguien.
const UMBRAL_ZONA = 1.5;   // avisa desde un 50 % más que el promedio de la ciudad
let zonasRiesgo = null;
async function datosZonas() {
  if (zonasRiesgo) return zonasRiesgo;
  const b = await cargar("data/seguridad/barrios.json"), n = b.meta.meses.length, desde = Math.max(0, n - 12);
  const suma = (arr) => { let x = 0; if (arr) for (let i = desde * 15; i < n * 15; i++) x += arr[i] || 0; return x; };
  const z = {}; let tot = 0, km = 0;
  for (const [cod, inf] of Object.entries(b.info)) {
    const c = suma(b.barrios[cod]?.rap) + suma(b.barrios[cod]?.hur);
    z[cod] = { n: c, km2: inf.km2 }; tot += c; km += inf.km2;
  }
  const prom = tot / km;
  for (const x of Object.values(z)) x.ratio = x.km2 > 0 && x.n >= 20 ? x.n / x.km2 / prom : 0;
  zonasRiesgo = { z, desde: b.meta.meses[desde], hasta: b.meta.meses[n - 1] };
  return zonasRiesgo;
}
S.zonasAvisadas = new Set();
async function vigilarZona(pos) {
  if (!S.geo || vigilarZona.ocupado) return;
  vigilarZona.ocupado = true;
  try {
    const b = barrioEn(pos); if (!b || S.zonasAvisadas.has(b.cod)) return;
    const d = await datosZonas(), x = d.z[b.cod];
    if (!x || x.ratio < UMBRAL_ZONA) return;
    S.zonasAvisadas.add(b.cod);
    mostrarAvisoZona(b, Math.round((x.ratio - 1) * 100));
  } catch { /* sin datos de denuncias: no se avisa */ } finally { vigilarZona.ocupado = false; }
}
function mostrarAvisoZona(b, pct) {
  const el = $("avisoZona");
  el.innerHTML = `<span class="az-ic">${icono("alerta")}</span><div class="az-tx"><b>${esc(t("zonaTit"))}</b><p>${esc(t("zonaTxt", { b: b.nombre, p: pct.toLocaleString(S.lang) }))}</p>
    <small>${esc(t("zonaConsejo"))}</small></div>
    <div class="az-acc"><button type="button" class="btn" data-accion="cerrarZona">${esc(t("entendido"))}</button><button type="button" class="btn sec" data-accion="infoZona" data-cod="${esc(b.cod)}">${esc(t("zonaMas"))}</button></div>`;
  el.hidden = false;
}
const diasDesde = (iso) => Math.floor((Date.now() - new Date(iso + "T12:00:00-03:00").getTime()) / 86400000);
// Último muestreo de la Intendencia para una playa (el diario si está, si no el que vino con los lugares). Sin clasificar:
// solo lo medido, con su fecha, las recomendaciones oficiales y el enlace al estado de hoy.
function aguaDe(p) {
  const d = S.playasIM?.playas?.[p.id];
  if (d) return d;
  return p.agua ? { fecha: p.agua.ultimo_muestreo, temp: null, ciano: null, representativa: true } : null;
}
function datoAgua(p) {
  const a = aguaDe(p); let h = "";
  if (a && diasDesde(a.fecha) <= 15) {
    h += esc(t("ultimoMuestreo", { f: fFecha(a.fecha) })) + "<br>";
    if (a.temp != null) h += esc(t("aguaTemp", { t: fNum(a.temp, 1) })) + "<br>";
    if (a.ciano === "Ausencia") h += esc(t("aguaCiano0")) + "<br>";
    else if (a.ciano) h += `<span class="aviso-agua">${esc(t(a.ciano === "Espuma" ? "aguaCiano2" : "aguaCiano1"))}</span><br>`;
    if (a.representativa === false) h += `<small class="nota">${esc(t("aguaLluviaMuestra"))}</small><br>`;
  } else if (a) h += esc(t("aguaViejo")) + "<br>";
  return h + `<small class="nota">${esc(t("aguaRecom"))} ${esc(t("aguaNota"))}</small><br><a href="${PLAYAS_OFICIAL}" target="_blank" rel="noopener">${esc(t("estadoOficial"))}</a>`;
}
// En la lista de playas: temperatura y fecha del último muestreo, si es reciente.
function filaPlaya(p) {
  const a = S.playasIM?.playas?.[p.id], h = fila(p);
  if (!a || diasDesde(a.fecha) > 15) return h;
  const txt = (a.temp != null ? t("aguaMini", { t: fNum(a.temp, 1) }) + " · " : "") + fFechaCorta(a.fecha) + (a.ciano && a.ciano !== "Ausencia" ? " · " + t("aguaCianoCorto") : "");
  return h.replace("</small>", `</small><small class="agua-mini${a.ciano && a.ciano !== "Ausencia" ? " alerta" : ""}">${esc(txt)}</small>`);
}
const fNum = (n, dec = 2) => new Intl.NumberFormat(S.lang, { minimumFractionDigits: 0, maximumFractionDigits: dec }).format(n);
const fFechaCorta = (iso) => { try { return new Date(iso + "T12:00:00").toLocaleDateString(S.lang, { day: "numeric", month: "short" }); } catch { return iso; } };
const MONEDAS_APP = ["UYU", "USD", "ARS", "BRL", "EUR"];
// Moneda de partida según el idioma o la región del navegador (no se guarda).
function monedaInicial() {
  const l = (navigator.language || "").toLowerCase();
  const euro = ["-es", "-fr", "-de", "-it", "-pt", "-nl", "-be", "-at", "-ie", "-fi", "-gr"];
  return l.endsWith("-ar") ? "ARS" : l === "pt-pt" ? "EUR" : l.startsWith("pt") ? "BRL" : l.endsWith("-uy") ? "UYU" : euro.some((x) => l.endsWith(x)) || ["fr", "de", "it"].includes(l) ? "EUR" : "USD";
}
const uyuPor = (m) => (m === "UYU" ? 1 : S.cotiz?.monedas?.[m]?.uyu);
function filasConversion() {
  const de = S.monedaDe || monedaInicial(), monto = Number(S.montoMoneda ?? 100);
  if (!(monto >= 0) || !uyuPor(de)) return `<li class="nota">${esc(t("monedaMontoInv"))}</li>`;
  return MONEDAS_APP.filter((m) => m !== de && uyuPor(m)).map((m) => {
    const v = (monto * uyuPor(de)) / uyuPor(m);
    return `<li><span>${esc(t("mon." + m))}</span><b>${esc(fNum(v, m === "ARS" ? 0 : 2))} ${m}</b></li>`;
  }).join("");
}

// Lugar para hacer deporte (de OpenStreetMap, no forma parte de los lugares de la guía): marca temporal en el mapa.
function verPunto(d) {
  quitarPunto();
  S.marcaPunto = L.marker([d.lat, d.lon], { keyboard: false, zIndexOffset: 1500, icon: L.divIcon({ className: "", html: `<div class="punto-act">${icono("pin")}</div>`, iconSize: [34, 34], iconAnchor: [17, 34] }) })
    .bindTooltip(esc(d.nombre), { permanent: true, direction: "top", offset: [0, -34], className: "tip-act" }).addTo(S.mapa);
  if (!lateral()) panel("min");
  ir([d.lat, d.lon], 16);
}
function quitarPunto() { if (S.marcaPunto) { S.mapa.removeLayer(S.marcaPunto); S.marcaPunto = null; } }

// ---------- modo crucero ----------
// Punto de partida y de vuelta: la zona del puerto frente al Mercado del Puerto (Ciudad Vieja). El barco puede estar más
// adentro del puerto, por eso se deja margen y se recuerda revisar la hora de embarque que da la naviera.
const PUERTO = [-34.905649, -56.211742];
const CRUCERO_MARGEN = 45;                       // minutos de margen antes de la hora de volver a bordo
const AYUDA = {
  denuncia: "https://denuncia.minterior.gub.uy/",                                                   // Denuncia en línea, Ministerio del Interior
  app911: "https://apps.apple.com/uy/app/emergencia-9-1-1/id1190346513",                            // app oficial Emergencia 9-1-1 (iPhone)
  beneficios: "https://www.gub.uy/ministerio-turismo/beneficios",   // la página anterior del comunicado pasó a dar «acceso denegado» (dic. 2026)
  beneficiosDecreto: "https://impo.com.uy/bases/decretos/271-2026",
};
// Minutos que faltan para la hora de volver a bordo (hoy; si ya pasó, negativo).
function faltaCrucero(c = S.crucero) {
  if (!c?.hora) return null;
  const [h, m] = c.hora.split(":").map(Number), ahora = new Date(), lim = new Date(c.fecha + "T00:00:00");
  lim.setHours(h, m, 0, 0);
  return Math.round((lim - ahora) / 60000);
}
const fDuracion = (min) => (min >= 60 ? (min % 60 ? t("horasMin", { h: Math.floor(min / 60), m: String(min % 60).padStart(2, "0") }) : `${min / 60} h`) : t("minutos", { m: min }));
// Aviso fijo con la cuenta regresiva (en el inicio y en el modo crucero).
function chipCrucero() {
  const f = faltaCrucero();
  if (f == null) return "";
  if (f < -60) { S.crucero = null; almacen.guardar("crucero", null); return ""; }   // ya pasó: se borra solo
  const urg = f <= CRUCERO_MARGEN + vueltaPuerto();
  return `<div class="chip-crucero${urg ? " urgente" : ""}" id="chipCrucero" role="status">${icono("reloj")}<span><b>${esc(t("cruceroChip", { h: S.crucero.hora }))}</b>
    <small>${esc(f > 0 ? t("cruceroFalta", { d: fDuracion(f) }) : t("cruceroYa"))}${S.pos && f > 0 ? " · " + esc(t("cruceroVuelta", { m: vueltaPuerto() })) : ""}</small></span>
    <button type="button" class="icono-btn" data-accion="quitarCrucero" aria-label="${esc(t("cruceroQuitar"))}">×</button></div>`;
}
// Minutos aproximados para volver caminando al puerto desde donde está la persona (si compartió la ubicación).
function vueltaPuerto() { return S.pos ? Math.round((distancia(S.pos, PUERTO) * 1.3) / 75) : 0; }   // 4,5 km/h, calles no rectas
// Cada minuto: actualiza la cuenta regresiva y avisa una vez cuando ya conviene volver.
function relojCrucero() {
  clearInterval(S.relojCrucero);
  if (!S.crucero) return;
  const tic = () => {
    const f = faltaCrucero();
    if (f == null || f < -60) { clearInterval(S.relojCrucero); return; }
    const el = $("chipCrucero"); if (el) el.outerHTML = chipCrucero();
    if (!S.crucero.avisado && f <= CRUCERO_MARGEN + vueltaPuerto()) { S.crucero.avisado = true; almacen.guardar("crucero", S.crucero); aviso(t("cruceroVolver"), 10000); }
  };
  tic(); S.relojCrucero = setInterval(tic, 60000);
}
function generarCrucero() {
  const hora = $("horaBordo")?.value;
  if (!hora) { $("horaBordo")?.focus(); return aviso(t("cruceroSinHora"), 4000); }
  const hoy = new Date(), fecha = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, "0")}-${String(hoy.getDate()).padStart(2, "0")}`;
  const c = { hora, fecha }, f = faltaCrucero(c);
  if (f <= 0) return aviso(t("cruceroPaso"), 5000);
  const libre = f - CRUCERO_MARGEN - 25;   // margen + vuelta desde la Ciudad Vieja
  if (libre < 90) return aviso(t("cruceroPoco"), 6000);
  const tiempo = libre >= 8 * 60 ? 8 : libre >= 4 * 60 ? 4 : 2;
  const ints = S.formCrucero?.ints?.size ? S.formCrucero.ints : new Set(["historia"]);
  const paradas = Math.max(3, Math.min(10, Math.round((libre - 20) / 32)));   // unos 30 min por parada, más las caminatas
  const ls = generarRecorrido({ tiempo, ints, modo: "pie", inicio: "puerto", n: paradas });
  if (ls.length < 2) return aviso(t("pocosLugares"), 4000);
  S.crucero = c; almacen.guardar("crucero", c); relojCrucero();
  S.miRec = { ids: ls.map((p) => p.id), modo: "pie" }; guardarRec(); abrir({ v: "mirec" });
  aviso(t("cruceroListo", { d: fDuracion(libre), n: ls.length, m: Math.max(15, Math.round((libre - 20) / ls.length / 5) * 5) }), 7000);
  return calcularRuta();
}

// ---------- ubicación (opcional, solo en el dispositivo) ----------
// Para gastar poca batería: el GPS preciso se usa solo para la primera lectura (y al volver a tocar el botón); después se sigue
// la posición en modo económico (wifi y antenas), y con la pantalla apagada o en otra app se deja de seguir.
const GPS_PRECISO = { enableHighAccuracy: true, maximumAge: 15000, timeout: 20000 };
const GPS_ECONOMICO = { enableHighAccuracy: false, maximumAge: 30000, timeout: 60000 };
function nuevaPosicion(pos) {
  if (S.pos && pos.coords.accuracy > 150) return false;   // lectura muy gruesa: se conserva la anterior (evita avisos de zona equivocados)
  S.pos = [pos.coords.latitude, pos.coords.longitude];
  if (!S.marcaYo) S.marcaYo = L.marker(S.pos, { interactive: false, keyboard: false, zIndexOffset: 2000, icon: L.divIcon({ className: "", html: '<div class="punto-yo"></div>', iconSize: [18, 18] }) }).addTo(S.mapa);
  else S.marcaYo.setLatLng(S.pos);
  vigilarZona(S.pos);
  return true;
}
function seguirPosicion() {
  if (!S.ubicActiva || S.vigia != null || document.hidden) return;
  S.vigia = navigator.geolocation.watchPosition(nuevaPosicion, () => {}, GPS_ECONOMICO);
}
function pausarPosicion() { if (S.vigia != null) { navigator.geolocation.clearWatch(S.vigia); S.vigia = null; } }
document.addEventListener("visibilitychange", () => (document.hidden ? pausarPosicion() : seguirPosicion()));
function pedirUbicacion(alObtener, alFallar) {
  if (!("geolocation" in navigator)) { alFallar?.(); return aviso(t("ubicNoDisp")); }
  if (S.pidiendoUbic) return;
  if (S.ubicActiva && S.pos) {
    ir(S.pos, Math.max(S.mapa.getZoom(), 15)); alObtener?.();
    navigator.geolocation.getCurrentPosition(nuevaPosicion, () => {}, GPS_PRECISO); return;
  }
  S.pidiendoUbic = true;
  navigator.geolocation.getCurrentPosition((pos) => {
    S.pidiendoUbic = false; S.ubicActiva = true;
    $("btnUbic").setAttribute("aria-pressed", "true");
    nuevaPosicion(pos); seguirPosicion();
    if (LIMITES.contains(S.pos)) ir(S.pos, 15);
    alObtener?.();
    if (["inicio", "cerca", "lugar", "ahora"].includes(S.vista?.v)) render(S.vista, true);
  }, () => { S.pidiendoUbic = false; S.ahora.desde = "centro"; aviso(t("ubicDenegada"), 4000); alFallar?.(); if (S.vista?.v === "ahora") render(S.vista, true); }, GPS_PRECISO);
}

// ---------- búsqueda ----------
let indice = [];
function construirIndice() {
  indice = S.lugares.map((p) => ({ tipo: "lugar", id: p.id, txt: normalizar([p.nombre, p.nombre_en, p.nombre_pt, t("sub." + p.sub), p.tipo || "", p.barrio].join(" ")), alias: " " + normalizar(ALIAS_SUB[p.sub] || ""), p }))
    .concat(Object.entries(S.datosSeg.barrios).map(([c, b]) => ({ tipo: "barrio", id: c, txt: normalizar(b.nombre + " " + (ALIAS_BARRIO[normalizar(b.nombre)] || "")), nombre: b.nombre })))
    .concat(S.recorridos.map((r) => ({ tipo: "rec", id: r.id, txt: normalizar(Object.values(r.nombre).join(" ")), nombre: r.nombre })))
    .concat(Object.entries(SECCIONES).map(([v, [ic, claves]]) => ({ tipo: "seccion", id: v, ic, txt: normalizar(t("m." + v) + " " + claves), nombre: t("m." + v) })))
    .concat(SERV.filter((k) => S.lugares.some((p) => p.sub === k)).map((k) => ({ tipo: "capa", id: k, txt: normalizar(t("capa." + k) + " " + t("sub." + k)), alias: " " + normalizar(ALIAS_SUB[k] || ""), nombre: t("capa." + k) })))
    .concat(actividadesVigentes().map((a) => ({ tipo: "act", id: a.id, txt: normalizar([a.titulo, a.resumen, a.donde, t("actCat." + a.categoria)].join(" ")), nombre: a.titulo })))
    .concat((S.acts?.osm?.lugares || []).map((d) => ({ tipo: "dep", id: d.id, txt: normalizar([d.nombre, t("actTipo." + d.tipo), PALABRAS_DEP[d.tipo] || ""].join(" ")), nombre: d.nombre, d })));
}
// Secciones de la app que también aparecen en el buscador: [icono, palabras clave en los tres idiomas]
const SECCIONES = {
  actividades: ["agua", "actividades aire libre deporte deportes kayak canoa surf escalada stand up paddle sup bodyboard vela remo buceo skate nautica nautico outdoor activities sports climbing sailing rowing diving atividades esportes caiaque surfe mergulho"],
  playas: ["agua", "playa playas agua banarse beach beaches swim praia praias"],
  ayuda: ["tel", "ayuda robo robaron denuncia emergencia policia perdi help robbed theft police emergency ajuda roubo policia"],
  crucero: ["ruta", "crucero barco puerto cruise ship port cruzeiro navio porto"],
  lluvia: ["agua", "lluvia bajo techo llueve museos rain indoor chuva coberto"],
  beneficios: ["ticket", "beneficios iva extranjeros tax free devolucion impuestos benefits vat refund tourists beneficios imposto estrangeiros"],
  moneda: ["ticket", "moneda cambio dolar dolares peso pesos real reales euro cotizacion currency exchange dollar moeda cambio dolar"],
  transporte: ["auto", "transporte taxi uber cabify omnibus bus colectivo alquiler auto rent car transport transporte aluguel voiture buenos aires aeropuerto airport aeroporto aeroport flughafen buquebus ferry barco balsa colonia stm boleto ticket 交通 出租车 机场 渡轮"],
  familia: ["mas", "ninos niños familia chicos infantil kids family children criancas crianças familia enfants famille 儿童 亲子"],
  seguridad: ["grafico", "seguridad zonas safety seguranca securite 安全"],
  traductor: ["traducir", "traductor traducir traduccion idioma frases translate translator translation phrases language tradutor traduzir frases traducteur traduire phrases ubersetzer traduttore 翻译 常用语"],
};
// Palabras con las que la gente busca cada tipo de lugar (en los cinco idiomas)
const ALIAS_SUB = {
  bar: "bares pub pubs nightlife noche vida nocturna boliche balada vie nocturne kneipe cerveza beer craft artesanal cerveja biere birra 酒吧", restaurante: "restaurantes comer comida food restaurant restaurants restaurante ristorante 餐厅 饭店",
  cafe: "cafes cafeterias coffee cafe café kaffee caffe 咖啡", heladeria: "helado helados ice cream sorvete glace gelato eis 冰淇淋", parrilla: "asado carne steak steakhouse churrasco grill churrascaria 烤肉",
  farmacia: "farmacias pharmacy pharmacies drugstore chemist farmacia farmacias pharmacie apotheke 药店 药房", supermercado: "supermercados supermarket supermarkets grocery almacen mercado supermercado supermarche supermercato 超市",
  cajero: "cajeros atm cash dinero banco caixa eletronico distributeur geldautomat bancomat 取款机 提款机", cambio: "cambio exchange dolares currency cambio change wechselstube 换钱 兑换",
  alojamiento: "hotel hoteles hostel hostal hostels alojamiento lodging hospedagem pousada hotel auberge albergo 酒店 住宿", alquiler_autos: "rent a car alquiler autos car rental aluguel carro location voiture autovermietung 租车",
  alquiler_bici: "bicicleta bici bike rental aluguel bicicleta velo fahrrad 自行车", banio: "bano baños toilet toilets restroom wc banheiro toilettes bagno 厕所 洗手间", hospital: "hospital emergencia urgencias emergency hopital krankenhaus ospedale 医院",
  comisaria: "policia police comisaria delegacia polizei polizia 警察", museo: "museos museum museums museu musee museo 博物馆", playa: "playas beach beaches praia plage strand spiaggia 海滩 沙滩", parque: "parques park parks parque parc parco 公园",
  estadio: "stadium stadiums stade stadion stadio futbol football soccer futebol fussball calcio 体育场 足球", teatro: "theatre theater teatro theatre 剧院", mercado: "market markets mercado marche markt mercato 市场",
  feria: "feria market flea fair feira marche flohmarkt mercatino 集市", mirador: "mirador viewpoint view mirante belvedere aussicht 观景台", familiar: "ninos niños kids family crianças enfants kinder bambini 儿童",
  terminal: "terminal bus station rodoviaria gare routiere busbahnhof stazione 车站 汽车站",
};
const CJK = /[\u3400-\u9fff]/;
const RELLENO = new Set(["show", "shows", "near", "me", "to", "the", "best", "good", "a", "in", "de", "la", "el", "los", "las", "en", "un", "una", "para", "cerca", "mejor", "mejores", "do", "da", "no", "na", "perto", "melhor", "le", "les", "du", "des", "pres", "meilleur", "der", "die", "das", "il", "di"]);
// otros nombres con los que los visitantes buscan algunos barrios
const ALIAS_BARRIO = { "ciudad vieja": "old town old city casco historico centro historico cidade velha vieille ville altstadt citta vecchia 老城 旧城", centro: "downtown city centre city center centre ville innenstadt 市中心" };
const FAMILIA = ["familiar", "parque", "playa", "jardin", "heladeria", "museo"];
const PALABRAS_DEP = { escalada: "escalada climbing muro", kayak: "kayak canoa paddle sup caiaque", surf: "surf surfe windsurf kitesurf kite", vela: "vela sailing velero", remo: "remo rowing", buceo: "buceo diving mergulho", skate: "skate skatepark patineta", puerto: "puerto deportivo marina yate", tienda: "tienda deportes outdoor shop loja" };
const actividadesVigentes = () => (S.acts?.agenda?.actividades || []).filter((a) => diasDesde(a.hasta) <= 0);
// variantes de una palabra para aceptar plurales simples (bares → bar, museos → museo, hostels → hostel)
// y palabras de otros idiomas que en los nombres de los lugares están en español («mercado do porto» → «mercado del puerto»)
const SINONIMOS = { porto: "puerto", port: "puerto", hafen: "puerto", praca: "plaza", place: "plaza", square: "plaza", piazza: "plaza", rodoviaria: "terminal", velha: "vieja", vieille: "vieja", old: "vieja",
  museu: "museo", musee: "museo", teatre: "teatro", theatre: "teatro", theater: "teatro", igreja: "iglesia", eglise: "iglesia", church: "iglesia", catedral: "catedral", cathedral: "catedral", palacio: "palacio", palace: "palacio" };
const variantes = (w) => [w, SINONIMOS[w], w.length > 4 && w.endsWith("es") ? w.slice(0, -2) : null, w.length > 3 && w.endsWith("s") ? w.slice(0, -1) : null].filter(Boolean);
function buscar(q) {
  const n = normalizar(q).slice(0, 80); if (n.length < 2) return [];
  // palabras de relleno («show», «near», «to», «best»…): se ignoran si queda alguna otra
  const palabras = n.split(" "), utiles = palabras.filter((w) => !RELLENO.has(w));
  const pal = (utiles.length ? utiles : palabras).map(variantes), conEspacio = (txt) => " " + txt;
  return indice.map((it) => {
    // las secciones y los barrios coinciden por el comienzo de una palabra (así «bar» no trae «barco» ni «robaron»)
    // los alias de cada tipo de lugar («atm», «hostel», «nightlife»…) también coinciden solo por el comienzo de una palabra
    const ok = it.tipo === "seccion" ? pal.every((vs) => (vs[0].length <= 2 && !CJK.test(vs[0])) || vs.some((w) => conEspacio(it.txt).includes(" " + w))) && pal.some((vs) => vs[0].length > 2 || CJK.test(vs[0])) : pal.every((vs) => vs.some((w) => (/[a-z0-9]/.test(w) ? conEspacio(it.txt).includes(" " + w) : it.txt.includes(w)) || (it.alias && it.alias.includes(" " + w))));   // por el comienzo de una palabra («taxi» no trae «Sintaxis»); en chino, en cualquier parte
    if (!ok) return null;
    let s = it.txt.startsWith(n) ? 3 : it.txt.includes(" " + n) ? 2 : 1;
    if (it.tipo === "rec" || it.tipo === "act") s += 2;
    if (it.tipo === "barrio") s += it.txt.startsWith(n) && it.txt.length - n.length < 4 ? 3 : 1;   // el barrio, sobre todo si se escribió su nombre completo
    if (it.tipo === "seccion") s += 3;
    if (it.tipo === "capa") s += 4;   // «farmacia» → primero «Farmacias · ver todas en el mapa», después cada una
    if (it.tipo === "lugar" && pal.length === 1 && pal[0].some((w) => normalizar(t("sub." + it.p.sub) || "") === w)) s += 3;   // «bar», «hotel»: el tipo de lugar pesa
    if (it.tipo === "lugar" && it.p.sub === "playa" && it.txt.includes(n)) s += 2;   // «pocitos» → también la playa, arriba
    if (it.p?.destacado) s += 2; if (it.p?.foto) s += 0.5;
    if (it.p?.generico) s -= 2; if (it.p?.cat === "servicios" && !it.p.barrio) s -= 1;   // sin nombre propio o fuera de Montevideo: abajo
    return [it, s];
  }).filter(Boolean).sort((a, b) => b[1] - a[1]).map((x) => x[0]);
}
const sugIcono = (it) => (it.tipo === "lugar" ? iconoLugar(it.p) : icono(it.tipo === "capa" ? it.id : { barrio: "pin", rec: "ruta", act: "reloj", dep: "pin" }[it.tipo] || SECCIONES[it.id]?.[0] || "ruta"));
const sugNombre = (it) => (it.tipo === "lugar" ? nombreDe(it.p) : it.tipo === "rec" ? deIdioma(it.nombre) : it.nombre);
const sugTipo = (it) => (it.tipo === "lugar" ? subDe(it.p) + (it.p.cat === "servicios" && it.p.barrio ? " · " + it.p.barrio : "") : it.tipo === "barrio" ? t("barrios") : it.tipo === "seccion" ? t("busqSeccion") : it.tipo === "capa" ? t("busqCapa") : it.tipo === "act" ? t("busqActividad") : it.tipo === "dep" ? t("actTipo." + it.d.tipo) : t("recorridos"));
function initBuscador() {
  const inp = $("buscar"), ul = $("sugerencias"); let sel = -1, res = [];
  const pintar = () => {
    const q = inp.value.trim(); $("limpiarBusq").hidden = !q;
    if (["paulita", "pauli"].includes(normalizar(q))) {
      ul.hidden = true; inp.setAttribute("aria-expanded", "false");
      if (!S.sorpresaAbierta) { S.sorpresaAbierta = true; import("./sorpresa.js").then((m) => m.mostrar({ reducido: reducido(), alCerrar: () => { S.sorpresaAbierta = false; inp.focus(); } })); }
      return;
    }
    res = buscar(q).slice(0, 8);
    if (!q || q.length < 2) { ul.hidden = true; inp.setAttribute("aria-expanded", "false"); return; }
    ul.innerHTML = res.length ? res.map((it, i) => `<li role="option" id="sug${i}" data-i="${i}" aria-selected="${i === sel}">${sugIcono(it)}<span>${esc(sugNombre(it))}</span><span class="tipo">${esc(sugTipo(it))}</span></li>`).join("")
      : `<li class="vacio">${esc(t("sinResultadosBusq", { q }))}</li>`;
    ul.hidden = false; inp.setAttribute("aria-expanded", "true");
  };
  const elegir = (it) => {
    ul.hidden = true; inp.blur();
    if (it.tipo === "lugar") abrir({ v: "lugar", id: it.id }); else if (it.tipo === "barrio") abrir({ v: "barrio", cod: it.id });
    else if (it.tipo === "seccion" && it.id === "familia") abrir({ v: "lista", ids: S.lugares.filter((p) => FAMILIA.includes(p.sub)).sort((a, b) => puntaje(b) - puntaje(a)).map((p) => p.id), titulo: t("m.familia") });
    else if (it.tipo === "capa") {   // prende la capa y lista los más cercanos (a la persona o al centro del mapa)
      aplicarCapa(it.id, true);
      const c = S.pos || [S.mapa.getCenter().lat, S.mapa.getCenter().lng];
      abrir({ v: "lista", ids: S.lugares.filter((p) => p.sub === it.id).sort((a, b) => distancia(c, [a.lat, a.lon]) - distancia(c, [b.lat, b.lon])).slice(0, 60).map((p) => p.id), titulo: t("capa." + it.id) });
    }
    else if (it.tipo === "seccion") abrir({ v: it.id }); else if (it.tipo === "act") abrir({ v: "actividades", foco: it.id });
    else if (it.tipo === "dep") { abrir({ v: "actividades", foco: it.id }); verPunto(it.d); } else abrir({ v: "recorrido", id: it.id });
  };
  inp.addEventListener("input", debounce(() => { sel = -1; pintar(); }, 120));
  inp.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(-1, Math.min(res.length - 1, sel + (e.key === "ArrowDown" ? 1 : -1))); pintar(); if (sel >= 0) inp.setAttribute("aria-activedescendant", "sug" + sel); }
    else if (e.key === "Enter") { e.preventDefault(); if (sel >= 0 && res[sel]) elegir(res[sel]); else { const todos = buscar(inp.value).filter((x) => x.tipo === "lugar"); ul.hidden = true; abrir({ v: "lista", ids: todos.map((x) => x.id), titulo: "«" + inp.value.trim().slice(0, 40) + "»", q: inp.value.trim().slice(0, 40) }); } }
    else if (e.key === "Escape") { ul.hidden = true; }
  });
  ul.addEventListener("click", (e) => { const li = e.target.closest("li[data-i]"); if (li) elegir(res[Number(li.dataset.i)]); });
  $("limpiarBusq").addEventListener("click", () => { inp.value = ""; pintar(); inp.focus(); });
  document.addEventListener("click", (e) => { if (!e.target.closest(".buscador")) ul.hidden = true; });
}

// ---------- seguridad ----------
function actualizarLeyendaSeg() {
  const l = $("leyendaSeg"); if (!S.seg) return;
  l.hidden = !S.seg.st.activa; if (!S.seg.st.activa) return;
  // caja chica e independiente: en el celular empieza plegada (título y escala); se despliega para ver la explicación
  S.leyAbierta ??= lateral();
  l.classList.toggle("plegada", !S.leyAbierta);
  l.innerHTML = S.seg.leyendaHTML(true) + `<button type="button" class="ley-plegar" data-accion="plegarLeyenda" aria-expanded="${S.leyAbierta}" aria-label="${esc(t(S.leyAbierta ? "leyOcultar" : "leyVer"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></button>`;
}
function setSeg(on, { abrirVista = false } = {}) {
  S.capas.seg = on; guardarCapas();
  const chk = $("chkSeg"); if (chk) chk.checked = on;
  S.seg.activar(on).then(() => { actualizarLeyendaSeg(); sincronizarCapas(); }); actualizarLeyendaSeg(); sincronizarCapas();
  if (on && abrirVista) {
    if (S.vista?.v !== "seguridad") abrir({ v: "seguridad" });
    $("panelCapas").hidden = true;
    if (!lateral()) panel("min");   // en el celular el panel queda bajo para ver el mapa; se desliza para ver los filtros
    // que se vea Montevideo entero en la parte del mapa que deja libre el panel
    const abajo = !lateral() ? (parseInt(getComputedStyle(document.documentElement).getPropertyValue("--panel-alto")) || 150) : 0;
    S.mapa.fitBounds([[-34.93, -56.30], [-34.79, -56.05]], { paddingTopLeft: [10 + columna(), !lateral() ? 170 : 60], paddingBottomRight: [10, abajo + 10], maxZoom: 13, animate: false });
  }
  if (!on) { if (S.ocultarLugares) { S.ocultarLugares = false; refrescarMarcadores(); } if (S.vista?.v === "seguridad") render(S.vista, true); }
}
const toggleSeg = (on) => setSeg(on, { abrirVista: on });

// ---------- acciones (delegación de eventos) ----------
async function compartir(p) {
  const url = location.origin + location.pathname + "#l=" + encodeURIComponent(p.id);
  try { if (navigator.share) { await navigator.share({ title: nombreDe(p), url }); return; } } catch { return; }
  try { await navigator.clipboard.writeText(url); aviso(t("copiado")); } catch { aviso(url, 6000); }
}
function initEventos() {
  document.body.addEventListener("input", (e) => {
    if (e.target.id === "montoMoneda" || e.target.id === "monedaDe") {
      if (e.target.id === "montoMoneda") S.montoMoneda = e.target.value === "" ? NaN : Number(e.target.value);
      else S.monedaDe = e.target.value;
      const r = $("convRes"); if (r) r.innerHTML = filasConversion();
    }
  });
  document.body.addEventListener("click", async (e) => {
    const el = e.target.closest("[data-lugar],[data-accion],[data-ir],[data-rec],[data-barrio],[data-cat],[data-acc],[data-radio],[data-orden],[data-modo],[data-form],[data-form-crucero],[data-seg],[data-corden],[data-ahora],[data-vermodo],[data-tipotur],[data-banda],[data-desde]");
    if (!el || el.matches("input")) return;
    const ds = el.dataset;
    if (ds.cat === "servicios") { const on = !SERV.some((k) => S.capas.serv[k]); SERV.forEach((k) => { S.capas.serv[k] = on; }); guardarCapas(); refrescarMarcadores(); pintarChips(); sincronizarCapas(); if (["lista", "cerca"].includes(S.vista?.v)) render(S.vista, true); return; }
    if (ds.cat) { S.filtros.cats.delete("__ninguna"); S.filtros.cats.has(ds.cat) ? S.filtros.cats.delete(ds.cat) : S.filtros.cats.add(ds.cat); return cambioFiltros(); }
    if (ds.acc) { S.filtros.acc = !S.filtros.acc; return cambioFiltros(); }
    if (ds.seg && S.seg.click(ds)) return;
    if (ds.lugar) return abrir({ v: "lugar", id: ds.lugar });
    if (ds.rec) return abrir({ v: "recorrido", id: ds.rec });
    if (ds.barrio) return abrir({ v: "barrio", cod: String(ds.barrio) });
    if (ds.ir === "ahora" && !S.pos && S.vigia == null && S.ahora.desde === "yo") pedirUbicacion();
    if (ds.ir) { if (ds.ir === "lista") { S.filtros.barrio = null; return abrir({ v: "lista", ids: S.lugares.filter((p) => p.destacado).map((p) => p.id), titulo: t("destacados") }); } return abrir({ v: ds.ir }); }
    if (ds.vermodo) return render({ ...S.vista, v: "cerca", verModo: ds.vermodo, desde: null }, true);
    if (ds.tipotur) return render({ ...S.vista, tipo: ds.tipotur }, true);
    if (ds.banda) { const a = S.vista.abiertas || []; return render({ ...S.vista, abiertas: a.includes(ds.banda) ? a.filter((x) => x !== ds.banda) : [...a, ds.banda] }, true); }
    if (ds.desde !== undefined) {
      const pto = ACTIVAS.flatMap((z) => z.puntos).find((x) => x.id === ds.desde);
      if (pto || S.pos) ir(pto?.en || S.pos, 14);
      return render({ ...S.vista, desde: ds.desde || null, abiertas: [] });
    }
    if (ds.radio) return render({ ...S.vista, v: "cerca", radio: Number(ds.radio) }, true);
    if (ds.corden) return render({ ...S.vista, v: "cerca", orden: ds.corden }, true);
    if (ds.ahora) {
      const v = ds.ahora === "radio" ? Number(ds.val) : ds.val;
      if (ds.ahora === "desde" && v === "yo" && !S.pos) { S.ahora.desde = "yo"; return pedirUbicacion(() => render({ v: "ahora" }, true)); }
      S.ahora[ds.ahora] = v; return render({ v: "ahora" }, true);
    }
    if (ds.orden) return render({ v: "favoritos", orden: ds.orden }, true);
    if (ds.modo) { S.miRec.modo = ds.modo; guardarRec(); return render(S.vista, true); }
    if (ds.formCrucero) {   // intereses del modo crucero: se cambia en el lugar para no perder la hora escrita
      const ints = S.formCrucero.ints, k = ds.formCrucero;
      ints.has(k) ? ints.delete(k) : ints.add(k); if (!ints.size) ints.add(k);
      document.querySelectorAll("[data-form-crucero]").forEach((b) => b.setAttribute("aria-pressed", String(ints.has(b.dataset.formCrucero))));
      return;
    }
    if (ds.form) {
      const f = S.formArma;
      if (ds.form === "ints") { f.ints.has(ds.val) ? f.ints.delete(ds.val) : f.ints.add(ds.val); if (!f.ints.size) f.ints.add(ds.val); }
      else f[ds.form] = ds.form === "tiempo" ? Number(ds.val) : ds.val;
      return render({ v: "arma", form: f }, true);
    }
    const p = ds.id ? S.porId.get(ds.id) : null;
    switch (ds.accion) {
      case "volver": return volver();
      case "ubicacion": return pedirUbicacion(() => { if (S.vista?.v === "inicio") render(S.vista, true); });
      case "limpiarFiltros": S.filtros = { cats: new Set(), acc: false, barrio: null }; return cambioFiltros();
      case "fav": {
        if (!p) return; S.favs.has(p.id) ? S.favs.delete(p.id) : S.favs.add(p.id); almacen.guardar("favs", [...S.favs]); contadorFavs();
        if (S.mini === p.id) { const enMini = !!document.activeElement?.closest("#miniFicha"); abrirMini(p, { refrescar: true }); if (enMini) $("miniFicha").querySelector(".mf-fav").focus(); }
        return render(S.vista, true);
      }
      case "cerrarMini": return cerrarMini();
      case "cerrarZona": $("avisoZona").hidden = true; return;
      case "infoZona": $("avisoZona").hidden = true; return abrir({ v: "segzona", tipo: "barrio", cod: String(ds.cod) });
      case "hablar": return S.frases && hablarEs(S.frases.FRASES[Number(ds.i)]?.[0] || "");
      case "fraseGrande": return S.frases && fraseGrande(S.frases.FRASES[Number(ds.i)]?.[0] || "");
      case "dictar": return dictar(el);
      case "verParadas": aplicarCapa("paradas", true); if (S.mapa.getZoom() < 16) ir(S.pos || CENTRO, 16, { duracion: 0.6 }); if (!lateral()) panel("min"); return;
      case "verPunto": { const d = S.acts?.osm?.lugares?.find((x) => x.id === ds.id); return d && verPunto(d); }
      case "tema": return aplicarTema(temaActual() === "oscuro" ? "claro" : "oscuro", true);
      case "ayudaCapa": {   // enciende la capa pedida y muestra el mapa cerca de la persona (o del centro)
        aplicarCapa(ds.capa, true); panel("min");
        ir(S.pos && LIMITES.contains(S.pos) ? S.pos : CENTRO, 14);
        return aviso(t(ds.capa === "hospital" ? "ayudaHospOk" : "ayudaComOk"), 4000);
      }
      case "generarCrucero": return generarCrucero();
      case "quitarCrucero": S.crucero = null; almacen.guardar("crucero", null); clearInterval(S.relojCrucero); return render(S.vista, true);
      case "plegarPanel": return alternarPanel();
      case "plegarLeyenda": S.leyAbierta = !S.leyAbierta; actualizarLeyendaSeg(); return $("leyendaSeg").querySelector(".ley-plegar")?.focus();
      case "verFicha": if (!p) return; cerrarMini({ restaurar: false }); return abrir({ v: "lugar", id: p.id, zoomActual: true });
      case "acercar": { const z = S.mapa.getSize(); return S.mapa.setZoomAround(L.point(z.x / 2 + columna() / 2, z.y / 2), ZOOM.lejos + 1, { animate: !reducido() }); }
      case "compartir": return p && compartir(p);
      case "copiar": try { await navigator.clipboard.writeText(ds.txt); aviso(t("copiado")); } catch { aviso(ds.txt, 5000); } return;
      case "aRec": if (p && !S.miRec.ids.includes(p.id)) { S.miRec.ids.push(p.id); guardarRec(); } return aviso(t("agregado"));
      case "favsARec": [...S.favs].forEach((i) => { if (!S.miRec.ids.includes(i)) S.miRec.ids.push(i); }); guardarRec(); return abrir({ v: "mirec" });
      case "editarRec": { const r = S.recorridos.find((x) => x.id === ds.id); S.miRec = { ids: [...r.lugares], modo: r.modo }; S.miRec.calc = { firma: firmaRec(), distancia_m: r.distancia_m, duracion_s: r.duracion_s, tramos: r.tramos, geometria: r.geometria }; guardarRec(); return abrir({ v: "mirec" }); }
      case "subir": case "bajar": case "quitar": {
        const i = Number(ds.i), ids = S.miRec.ids;
        if (ds.accion === "quitar") ids.splice(i, 1); else { const j = ds.accion === "subir" ? i - 1 : i + 1; [ids[i], ids[j]] = [ids[j], ids[i]]; }
        guardarRec(); return render(S.vista, true);
      }
      case "calcular": return calcularRuta();
      case "generar": {
        const f = S.formArma;
        if (f.inicio === "ubic" && !S.pos) return pedirUbicacion(() => render({ v: "arma", form: f }, true));
        const ls = generarRecorrido(f);
        if (ls.length < 2) return aviso(t("pocosLugares"), 4000);
        S.miRec = { ids: ls.map((p) => p.id), modo: f.modo }; guardarRec(); abrir({ v: "mirec" });
        return calcularRuta();
      }
      case "verBarrio": S.filtros.barrio = Number(ds.cod); refrescarMarcadores(); { const b = S.datosSeg.barrios[ds.cod]; ir(b.etiqueta, 15); } return abrir({ v: "lista" });
      case "segBarrio": return abrir({ v: "segzona", tipo: "barrio", cod: String(ds.cod) });   // no activa la capa: es información complementaria
      case "segEnMapa": toggleSeg(true); return;
      case "restablecerCapas": return restablecerCapas();
      case "tutorial": return abrirTutorial();
    }
  });
  document.body.addEventListener("change", (e) => {
    const a = e.target.dataset?.accion;
    if (a === "toggleAcc") { S.filtros.acc = e.target.checked; pintarChips(); refrescarMarcadores(); }
    if (a === "toggleSeg") { toggleSeg(e.target.checked); render(S.vista, true); }
    if (e.target.dataset?.segsel && S.seg.cambio(e.target)) return;
    if (e.target.dataset?.capa) return cambiarCapa(e.target.dataset.capa, e.target.checked);
    if (e.target.dataset?.capaSw) return aplicarCapa(e.target.dataset.capaSw, e.target.checked, { desdeTutorial: !!e.target.closest(".tutorial") });
    if (a === "verLugares") { S.ocultarLugares = !e.target.checked; refrescarMarcadores(); }
    if (a === "soloAbiertos") { S.ahora.abiertos = e.target.checked; render({ v: "ahora" }, true); }
  });
  $("btnUbic").addEventListener("click", () => { if (S.vigia == null && !S.pos) abrir({ v: "cerca" }); else pedirUbicacion(); });
  $("btnCapas").addEventListener("click", () => { const p = $("panelCapas"); p.hidden = !p.hidden; $("btnCapas").setAttribute("aria-expanded", String(!p.hidden)); });
  $("btnFavoritos").addEventListener("click", () => { cerrarMenu(); abrir({ v: "favoritos" }); if (!lateral()) panel("medio"); });
  $("btnInicio").addEventListener("click", () => { cerrarMenu(); S.pila = []; S.filtros.barrio = null; abrir({ v: "inicio" }, { reemplazar: true }); panel("min"); ir(CIUDAD, 13); });
  const menu = $("menu"), velo = $("velo");
  function cerrarMenu() { menu.hidden = true; velo.hidden = true; $("btnMenu").setAttribute("aria-expanded", "false"); }
  $("btnMenu").addEventListener("click", () => { menu.hidden = false; velo.hidden = false; $("btnMenu").setAttribute("aria-expanded", "true"); $("cerrarMenu").focus(); });
  $("cerrarMenu").addEventListener("click", cerrarMenu); velo.addEventListener("click", cerrarMenu);
  menu.addEventListener("click", (e) => { if (e.target.closest("a[href^='#'], .menu-tutorial")) { cerrarMenu(); if (!lateral() && estadoPanel !== "max") panel("medio"); } });
  const mi = $("menuIdioma");
  mi.addEventListener("click", (e) => { const b = e.target.closest("[data-lang]"); if (!b) return; S.lang = b.dataset.lang; almacen.guardar("idioma", S.lang); construirIndice(); aplicarIdioma(); });
  document.addEventListener("click", (e) => { if (!e.target.closest("#panelCapas,#btnCapas")) { $("panelCapas").hidden = true; $("btnCapas").setAttribute("aria-expanded", "false"); } });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { if (S.mini && !document.querySelector(".tutorial")) { const enMini = !!document.activeElement?.closest("#miniFicha"); const id = S.mini; cerrarMini(); if (enMini) S.marcadores.get(id)?.getElement()?.focus(); } cerrarMenu(); $("panelCapas").hidden = true; } });
  window.addEventListener("hashchange", () => irAHash());
  window.addEventListener("online", () => aviso("✓", 1200));
  window.addEventListener("offline", () => aviso(t("offline"), 4000));
}
// El tutorial se carga solo cuando se usa, para no hacer más pesada la carga inicial del mapa.
async function abrirTutorial() {
  let m; try { m = await import("./tutorial.js"); } catch { return aviso(t("offline"), 4000); }   // sin conexión y sin la guía guardada
  m.abrir({ lang: S.lang, htmlCapas: () => htmlCapas(false), alCerrar: (estado) => { almacen.guardar("tutorial", estado); },
    pedirUbicacion: (ok, mal) => pedirUbicacion(ok, mal), tienePos: () => !!S.pos, panelMin: () => !lateral() && panel("min"), icono });
}
// La guía de bienvenida aparece solo si en el primer momento la persona no tocó nada: si ya está buscando o moviendo el mapa,
// no se le tapa la pantalla (la puede abrir cuando quiera desde el menú, «¿Cómo se usa?»).
function tutorialSiNoEmpezo() {
  let usado = false;
  const marcar = () => { usado = true; };
  ["pointerdown", "keydown", "wheel", "input", "touchstart"].forEach((ev) => window.addEventListener(ev, marcar, { once: true, capture: true, passive: true }));
  setTimeout(() => { if (!usado && !location.hash && !S.sorpresaAbierta) abrirTutorial(); }, 1500);
}
function contadorFavs() { const c = $("favCont"); c.textContent = S.favs.size; c.hidden = !S.favs.size; }
function irAHash() {
  let h = ""; try { h = decodeURIComponent(location.hash.slice(1)).slice(0, 120); } catch { return; }
  if (!h) return;
  const [k, v] = h.includes("=") ? h.split("=") : [h, null];
  if (k === "l" && S.porId.has(v)) return render({ v: "lugar", id: v });
  if (k === "r" && S.recorridos.some((r) => r.id === v)) return render({ v: "recorrido", id: v });
  if (k === "b" && S.datosSeg.barrios[v]) return render({ v: "barrio", cod: v });
  if (k === "cerca" && ACTIVAS.some((z) => z.puntos.some((x) => x.id === v))) return render({ v: "cerca", desde: v });   // «qué hay cerca de…», para compartir
  const mapa = { "favoritos": "favoritos", "mi-recorrido": "mirec" };
  const vista = mapa[k] || k;
  if (VISTAS[vista]) { if (S.vista) S.pila.push(S.vista); render({ v: vista }); }
}

// ---------- arranque ----------
async function iniciar() {
  S.lang = idiomaInicial();
  aplicarTema(almacen.leer("tema"));
  matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => aplicarTema());
  crearMapa(); initArrastre(); panel("min"); S.anchoMapa = S.mapa.getSize().x; ir(CIUDAD, 13, { animar: false }); initEventos(); aplicarIdioma(); contadorFavs();
  S.crucero = almacen.leer("crucero"); relojCrucero();
  $("panelCuerpo").innerHTML = '<p class="nota">…</p>';
  try {
    const [geo, seg, bi, rec, tur, lug, ...otras] = await Promise.all(["data/barrios.json", "data/datos.json", "data/barrios_info.json", "data/recorridos.json", "data/turismo.json", ...ACTIVAS.map((z) => z.lugares)].map(cargar));
    S.lugares = [lug, ...otras].flatMap((x) => x.lugares).filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon) && LIMITES.contains([p.lat, p.lon]));
    S.metaLugares = lug.meta; S.lugares.forEach((p) => S.porId.set(p.id, p));
    // horarios revisados a mano en fuentes oficiales: reemplazan a los que venían con el lugar
    S.turismo = { revisado: tur.revisado, incluir: new Set(tur.incluir), excluir: new Set(tur.excluir) };
    tur.aire.forEach((id) => { const p = S.porId.get(id); if (p) p.aire = true; });
    for (const [id, h] of Object.entries(tur.horarios)) { const p = S.porId.get(id); if (p) Object.assign(p, { horario: h.horario, horario_ref: h }, h.precio && { precio: h.precio }, h.cerrado && { cerrado: true }, h.visitas && { visitas: true }); }
    S.geo = geo; S.datosSeg = seg; S.barriosInfo = bi; S.recorridos = rec.recorridos;
  } catch (err) {
    $("panelCuerpo").innerHTML = `<div class="estado-vacio">${icono("web")}<p>${esc(t("errorCarga"))}</p><button class="btn" type="button" id="reintentar">${esc(t("reintentar"))}</button></div>`;
    $("reintentar").addEventListener("click", () => location.reload());
    return;
  }
  S.seg = crearSeguridad({ mapa: S.mapa, geoBarrios: S.geo, lang: S.lang, alAbrirZona: (tipo, cod) => abrir({ v: "segzona", tipo, cod }),
    alCambiar: () => { actualizarLeyendaSeg(); if (["seguridad", "segzona", "segcomparar", "segmetodo"].includes(S.vista?.v)) render(S.vista, true); } });
  construirIndice(); initBuscador(); refrescarMarcadores(); pintarChips();
  cargarDiarios();   // agua de las playas y cotizaciones: no frena el arranque
  if (S.capas.seg) setSeg(true);   // configuración inicial: Denuncias activada (o lo que la persona haya guardado)
  if (S.capas.paradas) actualizarParadas();
  render({ v: "inicio" });
  if (location.hash) irAHash();
  else if (!almacen.leer("tutorial")) tutorialSiNoEmpezo();   // primera visita (si llega por un enlace compartido no se le tapa el contenido)
  if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register("sw.js").catch(() => {});
}
iniciar();
