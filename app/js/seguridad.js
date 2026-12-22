// Capa opcional «Información de seguridad»: mapa coroplético de denuncias del Ministerio del Interior.
// Apagada por defecto. Los datos (tablas ya agregadas, sin casos individuales) se descargan solo al usarla.
// Nunca etiqueta zonas como seguras o peligrosas: solo «menor / mayor concentración de denuncias».
import { TXT_SEG } from "./i18n_seguridad.js";
import { esc, fmt } from "./util.js";

const DEL_BARRIO = ["rap", "hur", "les"];
const FR = ["madrugada", "manana", "tarde", "noche", "sinhora"];
const DI = ["habil", "sabado", "domingo"];
const PRESETS = [3, 6, 12, 24, 60];
const MIN = { barrio: 10, secc: 3 };     // menos casos que esto: «pocos casos para comparar» (gris)
const DEF = { delito: "rap", periodo: 12, desde: null, hasta: null, franja: "todo", dias: "todos", medida: "km2" };
const FILL = { "-1": "url(#sg-gris)", 0: "#3f9a4b", 1: "url(#sg-n1)", 2: "url(#sg-n2)", 3: "url(#sg-n3)" };
const BORDE = { "-1": "#6b6b6b", 0: "#256030", 1: "#8a6a10", 2: "#8f4510", 3: "#7a1a13" };
const MAX_COMP = 4;

export function crearSeguridad({ mapa, geoBarrios, lang, alAbrirZona, alCambiar }) {
  const st = { lang, activa: false, B: null, S: null, geoS: null, carga: null, error: false, f: { ...DEF }, comparar: [], capa: null, capaTipo: null, rend: null, escala: null };
  const get = (o, k) => k.split(".").reduce((x, y) => (x == null ? x : x[y]), o);
  const t = (k, o) => { let v = get(TXT_SEG[st.lang] || TXT_SEG.en, k); if (v === undefined && st.lang !== "es") v = get(TXT_SEG.en, k); if (v === undefined) v = get(TXT_SEG.es, k); return o ? fmt(v, o) : v; };
  const nf = (n, d = 0) => Number(n).toLocaleString(st.lang, { maximumFractionDigits: d, minimumFractionDigits: d });

  // ---------- datos ----------
  function cargar() {
    if (st.B) return Promise.resolve();
    if (!st.carga) {
      st.carga = Promise.all(["data/seguridad/barrios.json", "data/seguridad/seccionales.json", "data/seguridad/seccionales.geojson"]
        .map((u) => fetch(u).then((r) => { if (!r.ok) throw new Error(u); return r.json(); })))
        .then(([b, s, g]) => { st.B = b; st.S = s; st.geoS = g; st.error = false; })
        .catch(() => { st.error = true; st.carga = null; });
    }
    return st.carga;
  }
  const meses = () => st.B.meta.meses;
  function rango() {
    const n = meses().length;
    if (st.f.periodo === "pers") {
      let a = meses().indexOf(st.f.desde), b = meses().indexOf(st.f.hasta);
      if (a < 0) a = n - 12; if (b < 0) b = n - 1; if (a > b) [a, b] = [b, a];
      return [a, b];
    }
    return [Math.max(0, n - st.f.periodo), n - 1];
  }
  const anterior = ([a, b]) => { const l = b - a + 1; return a - l >= 0 ? [a - l, a - 1] : null; };
  const esHom = () => st.f.delito === "hom";
  const claves = () => (st.f.delito === "todos" ? DEL_BARRIO : [st.f.delito]);
  // tabla = [mes*15 + franja*3 + día]
  function suma(arr, [a, b], fr = st.f.franja, di = st.f.dias) {
    if (!arr) return 0;
    const frs = fr === "todo" ? [0, 1, 2, 3, 4] : [FR.indexOf(fr)];
    const dis = di === "todos" ? [0, 1, 2] : [DI.indexOf(di)];
    let s = 0;
    for (let m = a; m <= b; m++) for (const f of frs) for (const d of dis) s += arr[m * 15 + f * 3 + d];
    return s;
  }
  function conteo(tipo, cod, r, o = {}) {
    if (!r) return null;
    if (tipo === "secc") return suma(st.S.seccionales[cod]?.hom, r, o.fr, o.di);
    return (o.claves || claves()).reduce((s, k) => s + suma(st.B.barrios[cod]?.[k], r, o.fr, o.di), 0);
  }
  const ciudad = (k, r, o = {}) => (k === "hom" ? Object.values(st.S.seccionales).reduce((s, x) => s + suma(x.hom, r, o.fr, o.di), 0) : suma(st.B.ciudad[k], r, o.fr, o.di));
  const tasaHab = (n, r, cod) => n / ((r[1] - r[0] + 1) / 12) / st.B.info[cod].pob2023 * 1000;
  function medida(tipo, cod, n, r) {
    if (st.f.medida === "cantidad") return n;
    if (st.f.medida === "hab" && tipo === "barrio") return tasaHab(n, r, cod);
    return n / (tipo === "secc" ? st.S.seccionales[cod].km2 : st.B.info[cod].km2);
  }
  function calcular() {
    const tipo = esHom() ? "secc" : "barrio", r = rango();
    if (tipo === "secc" && st.f.medida === "hab") st.f.medida = "km2";
    const cods = Object.keys(tipo === "secc" ? st.S.seccionales : st.B.info);
    const val = {};
    cods.forEach((c) => { const n = conteo(tipo, c, r); val[c] = { n, v: medida(tipo, c, n, r) }; });
    const min = MIN[tipo];
    const vs = cods.filter((c) => val[c].n >= min).map((c) => val[c].v).sort((a, b) => a - b);
    const q = (p) => { if (!vs.length) return 0; const i = (vs.length - 1) * p, lo = Math.floor(i), hi = Math.ceil(i); return vs[lo] + (vs[hi] - vs[lo]) * (i - lo); };
    const cortes = [q(0.25), q(0.5), q(0.75)];
    cods.forEach((c) => { const x = val[c]; x.nivel = x.n < min ? -1 : x.v <= cortes[0] ? 0 : x.v <= cortes[1] ? 1 : x.v <= cortes[2] ? 2 : 3; });
    st.escala = { tipo, r, val, cortes, min, max: vs[vs.length - 1] || 0 };
    return st.escala;
  }

  // ---------- mapa ----------
  function estilo(f) {
    const x = st.escala?.val[String(f.properties.codigo)], n = x ? x.nivel : -1, z = mapa.getZoom();
    return { fillColor: FILL[n], fillOpacity: z <= 13 ? 0.44 : z === 14 ? 0.36 : 0.26, color: BORDE[n], weight: 1, opacity: 0.5 };   // colores suaves y transparentes: el mapa se sigue leyendo
  }
  function patrones(svg) {
    if (!svg || svg.querySelector("#sg-n1")) return;
    const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
    // contenido fijo (no viene de datos): tramas para distinguir los niveles sin depender del color
    defs.innerHTML =
      '<pattern id="sg-n1" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="#e9c43a"/><circle cx="4" cy="4" r="1.1" fill="#a7870f"/></pattern>' +
      '<pattern id="sg-n2" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#e5802b"/><rect width="2" height="7" fill="#b65a12"/></pattern>' +
      '<pattern id="sg-n3" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="#c8372d"/><path d="M0 0L8 8M8 0L0 8" stroke="#7a1a13" stroke-width="1.4"/></pattern>' +
      '<pattern id="sg-gris" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#cfcfcf"/><circle cx="3" cy="3" r="1.1" fill="#6b6b6b"/></pattern>';
    svg.insertBefore(defs, svg.firstChild);
  }
  const nombreZona = (tipo, cod) => (tipo === "secc" ? st.S.seccionales[cod]?.nombre : st.B.info[cod]?.nombre) || "";
  function etiquetaValor(tipo, x) {
    return `${nombreZona(tipo, x.cod)}: ${t("denuncias", { n: nf(x.n) })}` + (st.f.medida !== "cantidad" ? ` · ${fmtMed(x.v)} ${t("medCorta." + st.f.medida)}` : "");
  }
  function dibujar() {
    if (!st.activa || !st.B) return;
    const { tipo } = calcular();
    if (st.capa && st.capaTipo !== tipo) { mapa.removeLayer(st.capa); st.capa = null; }
    if (!st.capa) {
      if (!mapa.getPane("seguridad")) { mapa.createPane("seguridad"); mapa.getPane("seguridad").style.zIndex = 350; }
      st.rend = st.rend || L.svg({ padding: 0.5, pane: "seguridad" });
      st.capa = L.geoJSON(tipo === "secc" ? st.geoS : geoBarrios, { pane: "seguridad", renderer: st.rend, style: estilo, className: "zona-seg",
        onEachFeature: (f, c) => {
          const cod = String(f.properties.codigo);
          c.on("click", () => alAbrirZona(tipo, cod));
          c.bindTooltip(() => esc(etiquetaValor(tipo, { cod, ...st.escala.val[cod] })), { sticky: true, direction: "top" });
        } }).addTo(mapa);
      st.capaTipo = tipo; patrones(st.rend._container);
    } else st.capa.setStyle(estilo);
  }
  mapa.on("zoomend", () => st.capa && st.capa.setStyle(estilo));
  function activar(si) {
    st.activa = si;
    if (!si) { if (st.capa) { mapa.removeLayer(st.capa); st.capa = null; } return Promise.resolve(); }
    return cargar().then(() => { dibujar(); alCambiar(); });
  }

  // ---------- formato ----------
  const fmtMed = (v) => (st.f.medida === "cantidad" ? nf(v) : nf(v, v < 10 ? 1 : 0));
  function fechaLarga(iso) { try { return new Date(iso + "T12:00:00").toLocaleDateString(st.lang, { day: "numeric", month: "long", year: "numeric" }); } catch { return iso; } }
  function finDeMes(m) { const [a, mm] = m.split("-").map(Number); const d = new Date(Date.UTC(a, mm, 0)); return d.toISOString().slice(0, 10); }
  const periodoTxt = (r) => t("periodoExacto", { d: fechaLarga(meses()[r[0]] + "-01"), h: fechaLarga(finDeMes(meses()[r[1]])) });
  const mesCorto = (m) => { const [a, mm] = m.split("-"); return t("mesesCortos")[Number(mm) - 1] + " " + a.slice(2); };
  function variacion(n, p) {
    if (p == null) return `<span class="nota">${esc(t("sinAnterior"))}</span>`;
    if (p === 0) return n === 0 ? esc(t("igual")) : "—";
    const pct = Math.round((n / p - 1) * 100);
    return pct === 0 ? esc(t("igual")) : `<span class="${pct > 0 ? "sube" : "baja"}">${esc(t(pct > 0 ? "mas" : "menos", { p: Math.abs(pct) }))}</span>`;
  }
  const filtrosTxt = () => [t("fr." + st.f.franja), t("di." + st.f.dias)].join(" · ");

  // ---------- gráficos (SVG sin estilos en línea) ----------
  function columnas(vals, etq, titulo) {
    const W = 320, H = 110, max = Math.max(1, ...vals), n = vals.length, w = W / n;
    const bars = vals.map((v, i) => { const h = Math.round((v / max) * (H - 30)); return `<rect class="b" x="${(i * w + w * 0.12).toFixed(1)}" y="${H - 16 - h}" width="${(w * 0.76).toFixed(1)}" height="${h}"><title>${esc(etq[i])}: ${nf(v)}</title></rect>`; }).join("");
    const lab = [0, Math.floor((n - 1) / 2), n - 1].filter((v, i, a) => a.indexOf(v) === i)
      .map((i) => `<text x="${(i * w + w / 2).toFixed(1)}" y="${H - 3}" text-anchor="${i === 0 ? "start" : i === n - 1 ? "end" : "middle"}">${esc(etq[i])}</text>`).join("");
    return `<svg class="graf" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(titulo)}"><text x="0" y="10" class="max">${esc(nf(max))}</text>${bars}${lab}</svg>`;
  }
  function filas(items, titulo, dec = 0) {   // barras horizontales: [[etiqueta, valor]]
    const W = 320, fh = 22, max = Math.max(1e-9, ...items.map((x) => x[1]));
    if (dec && max < 1) dec = 2;
    const h = items.length * fh;
    const cuerpo = items.map(([e, v], i) => { const y = i * fh, w = Math.round((v / max) * 150); return `<text x="0" y="${y + 15}">${esc(e)}</text><rect class="b" x="128" y="${y + 5}" width="${w}" height="12"/><text x="${134 + w}" y="${y + 15}" class="v">${esc(nf(v, dec))}</text>`; }).join("");
    return `<svg class="graf filas" viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(titulo)}">${cuerpo}</svg>`;
  }
  function serie(tipo, cod, r, o = {}) {  // por mes, o por trimestre si el período es largo
    const largo = r[1] - r[0] + 1 > 24, out = [], etq = [];
    for (let m = r[0]; m <= r[1]; m += largo ? 3 : 1) {
      const b = Math.min(r[1], m + (largo ? 2 : 0));
      out.push(cod === "__ciudad" ? (o.k ? ciudad(o.k, [m, b], o) : 0) : conteo(tipo, cod, [m, b], o)); etq.push(mesCorto(meses()[m]));
    }
    return { vals: out, etq, largo };
  }

  // ---------- leyenda ----------
  function leyendaHTML(compacta = true) {
    if (!st.B || !st.escala) return `<p>${esc(st.error ? t("errorCarga") : t("cargando"))}</p>`;
    const e = st.escala, c = e.cortes, u = t("medCorta." + st.f.medida);
    const rangos = [`≤ ${fmtMed(c[0])}`, `${fmtMed(c[0])} – ${fmtMed(c[1])}`, `${fmtMed(c[1])} – ${fmtMed(c[2])}`, `> ${fmtMed(c[2])}`];
    const items = [0, 1, 2, 3].map((n) => `<li><span class="muestra n${n}"></span><span>${esc(t("niv")[n])}${compacta ? "" : ` <small>(${esc(rangos[n])} ${esc(u)})</small>`}</span></li>`).join("") +
      `<li><span class="muestra gris"></span><span>${esc(t("pocos", { n: e.min }))}</span></li>`;
    const tit = `${t("del." + st.f.delito)} · ${st.f.periodo === "pers" ? t("personalizado") : st.f.periodo >= 24 ? t("ultimosAnios", { n: st.f.periodo / 12 }) : t("ultimos", { n: st.f.periodo })}`;
    if (compacta) return `<button type="button" class="ley-tit" data-ir="seguridad">${esc(tit)} <span aria-hidden="true">›</span></button>
      <div class="escala-mini" role="img" aria-label="${esc(t("niv").join(", "))}"><span>${esc(t("menor"))}</span><i class="muestra n0"></i><i class="muestra n1"></i><i class="muestra n2"></i><i class="muestra n3"></i><span>${esc(t("mayor"))}</span><i class="muestra gris"></i></div>
      <small class="ley-sub">${esc(t("concDen"))} · ${esc(t("medCorta." + st.f.medida))}</small><small class="ley-aviso">${esc(t("avisoCorto"))}</small>`;
    return `<ul class="niveles">${items}</ul>`;
  }

  // ---------- panel de filtros ----------
  const seg = (k, v, et, sel, extra = "") => `<button type="button" data-seg="${k}" data-val="${v}" aria-pressed="${sel}" ${extra}>${esc(et)}</button>`;
  function panelHTML() {
    let h = `<div class="seg-aviso"><p>${esc(t("aviso"))}</p><p><b>${esc(t("ausencia"))}</b></p></div>`;
    if (st.error) return h + `<p class="nota">${esc(t("errorCarga"))}</p><button type="button" class="btn" data-seg="reintentar" data-val="1">${esc(t("reintentar"))}</button>`;
    if (!st.B) { cargar().then(alCambiar); return h + `<p class="nota">${esc(t("cargando"))}</p>`; }
    if (!st.escala) calcular();
    const r = rango(), ant = anterior(r), f = st.f, n = meses().length;
    h += `<div class="form-grupo"><b>${esc(t("delito"))}</b><div class="segmentado">${["rap", "hur", "les", "hom", "todos"].map((k) => seg("delito", k, t("del." + k), f.delito === k)).join("")}</div>
      ${esHom() ? `<p class="nota">${esc(t("homSecc"))}</p>` : ""}</div>`;
    h += `<div class="form-grupo"><b>${esc(t("periodo"))}</b><div class="segmentado">${PRESETS.map((p) => seg("periodo", p, p >= 24 ? t("ultimosAnios", { n: p / 12 }) : t("ultimos", { n: p }), f.periodo === p)).join("")}${seg("periodo", "pers", t("personalizado"), f.periodo === "pers")}</div>`;
    if (f.periodo === "pers") {
      const op = (sel) => meses().map((m) => `<option value="${m}" ${m === sel ? "selected" : ""}>${esc(mesCorto(m))}</option>`).join("");
      h += `<div class="meses-sel"><label>${esc(t("desde"))} <select data-segsel="desde">${op(meses()[r[0]])}</select></label><label>${esc(t("hasta"))} <select data-segsel="hasta">${op(meses()[r[1]])}</select></label></div>`;
    }
    h += `<p class="periodo-exacto">${esc(periodoTxt(r))}</p></div>`;
    h += `<div class="form-grupo"><b>${esc(t("franja"))}</b><div class="segmentado">${["todo", "madrugada", "manana", "tarde", "noche"].map((k) => seg("franja", k, t("fr." + k), f.franja === k)).join("")}</div>
      ${f.franja !== "todo" && ["hur", "todos"].includes(f.delito) ? `<p class="nota">${esc(t("hurSinHora", { p: nf(st.B.meta.con_hora_pct.hur, 0) }))}</p>` : ""}</div>`;
    h += `<div class="form-grupo"><b>${esc(t("dias"))}</b><div class="segmentado">${["todos", "habil", "sabado", "domingo"].map((k) => seg("dias", k, t("di." + k), f.dias === k)).join("")}</div></div>`;
    h += `<div class="form-grupo"><b>${esc(t("medida"))}</b><div class="segmentado">${["km2", "cantidad", "hab"].map((k) => seg("medida", k, t("med." + k), f.medida === k, esHom() && k === "hab" ? "disabled" : "")).join("")}</div>
      ${esHom() ? `<p class="nota">${esc(t("habNoHom"))}</p>` : ""}</div>`;
    h += `<button type="button" class="btn sec" data-seg="reset" data-val="1">${esc(t("restablecer"))}</button>`;
    h += `<h4>${esc(t("medida"))}: ${esc(t("med." + f.medida))}</h4>${leyendaHTML(false)}<p class="nota">${esc(t("escalaNota"))}</p><p class="nota">${esc(t("tocaZona"))}</p>`;
    // total de la ciudad con los mismos filtros
    const ks = esHom() ? ["hom"] : claves();
    const tot = ks.reduce((s, k) => s + ciudad(k, r), 0), totA = ant ? ks.reduce((s, k) => s + ciudad(k, ant), 0) : null;
    h += `<div class="seg-total"><b>Montevideo: ${esc(t("denuncias", { n: nf(tot) }))}</b> <span class="nota">${esc(t("enPeriodo"))}</span><br>${ant ? variacion(tot, totA) + " " + esc(t("vsAnterior", { s: "", n: nf(totA) }).trim()) : variacion(tot, null)}</div>`;
    h += `<div class="btn-fila"><button type="button" class="btn" data-ir="segcomparar">${esc(t("comparar"))}</button><button type="button" class="btn sec" data-ir="segmetodo">${esc(t("metodo"))}</button></div>`;
    // violencia doméstica: solo total de la ciudad
    const vd = ciudad("vd", r, { fr: "todo", di: "todos" }), vdA = ant ? ciudad("vd", ant, { fr: "todo", di: "todos" }) : null, sv = serie(null, "__ciudad", r, { k: "vd", fr: "todo", di: "todos" });
    h += `<h4>${esc(t("vdTitulo"))}</h4><p>${esc(t("denuncias", { n: nf(vd) }))} ${esc(t("enPeriodo"))} · ${variacion(vd, vdA)}</p>${columnas(sv.vals, sv.etq, t("vdTitulo"))}
      <p class="nota">${esc(t("vdNota"))}</p><p class="ayuda-vd">${esc(t("vdAyuda"))}</p>`;
    h += `<h4>${esc(t("datosFuente"))}</h4><ul class="consejos"><li>${esc(t("ultimoDisp", { f: fechaLarga(st.B.meta.disponible.ultimo_dia) }))}</li><li>${esc(t("versionFuente", { f: fechaLarga(st.B.meta.version_fuente.denuncias) }))}</li><li>${esc(t("frecuencia"))}</li><li>${esc(t("noTiempoReal"))}</li></ul>
      <p class="nota"><a href="${esc(st.B.meta.url)}" target="_blank" rel="noopener">catalogodatos.gub.uy</a> · <a href="${esc(st.B.meta.manual)}" target="_blank" rel="noopener">Manual del Ministerio del Interior</a></p>`;
    return h;
  }

  // ---------- ficha de una zona ----------
  function fichaHTML(tipo, cod) {
    if (st.error) return `<p class="nota">${esc(t("errorCarga"))}</p><button type="button" class="btn" data-seg="reintentar" data-val="1">${esc(t("reintentar"))}</button>`;
    if (!st.B) { cargar().then(alCambiar); return `<p class="nota">${esc(t("cargando"))}</p>`; }
    const r = rango(), ant = anterior(r), secc = tipo === "secc";
    if (secc ? !st.S.seccionales[cod] : !st.B.info[cod]) return `<p class="nota">—</p>`;
    let h = `<p class="nota">${esc(t(secc ? "fichaSecc" : "fichaBarrio"))}${secc && st.S.seccionales[cod].comisaria ? " · " + esc(t("comisaria", { c: st.S.seccionales[cod].comisaria })) : ""}</p>`;
    h += `<p class="periodo-exacto">${esc(periodoTxt(r))}<br><small>${esc(filtrosTxt())}</small></p>`;
    const ks = secc ? ["hom"] : DEL_BARRIO;
    const fila = (k) => { const o = { claves: [k] }; const n = secc ? conteo("secc", cod, r) : conteo("barrio", cod, r, o), p = ant ? (secc ? conteo("secc", cod, ant) : conteo("barrio", cod, ant, o)) : null;
      const sel = secc || claves().includes(k);
      return `<tr class="${sel ? "sel" : ""}"><td>${esc(t("del." + k))}</td><td>${nf(n)}</td><td>${p == null ? "—" : nf(p)}</td><td>${variacion(n, p)}</td></tr>`; };
    h += `<h4>${esc(t("resumen"))}</h4><table class="tabla-seg"><thead><tr><th>${esc(t("tipo"))}</th><th>${esc(t("cantidad"))}</th><th>${esc(t("anterior"))}</th><th>${esc(t("variacion"))}</th></tr></thead><tbody>${ks.map(fila).join("")}</tbody></table>`;
    const o = secc ? {} : { claves: esHom() ? DEL_BARRIO : claves() };
    const nombreSel = secc ? t("del.hom") : esHom() ? t("del.todos") : t("del." + st.f.delito);
    const total = conteo(tipo, cod, r, o);
    const sv = serie(tipo, cod, r, o);
    h += `<h4>${esc(t("evolucion"))} · ${esc(nombreSel)} <small>(${esc(t(sv.largo ? "evolTrim" : "evolMes"))})</small></h4>${columnas(sv.vals, sv.etq, t("evolucion"))}`;
    const porFr = FR.map((fr) => [t("fr." + fr), conteo(tipo, cod, r, { ...o, fr })]).filter((x, i) => i < 4 || x[1] > 0);
    h += `<h4>${esc(t("porHorario"))}</h4>${filas(porFr, t("porHorario"))}`;
    if (!secc && (o.claves || []).includes("hur") && st.f.franja === "todo") h += `<p class="nota">${esc(t("hurSinHora", { p: nf(st.B.meta.con_hora_pct.hur) }))}</p>`;
    const nSem = (r[1] - r[0] + 1) * 30.44 / 7;
    const porDi = [["di.habil", 0, 5], ["di.sabado", 1, 1], ["di.domingo", 2, 1]].map(([k, i, d]) => [t(k), conteo(tipo, cod, r, { ...o, di: DI[i] }) / (nSem * d)]);
    h += `<h4>${esc(t("porDia"))}</h4>${filas(porDi, t("porDia"), 1)}`;
    if (!secc) {
      const pob = st.B.info[cod].pob2023;
      h += `<h4>${esc(t("tasa"))}</h4><p>${esc(t("tasaTxt", { v: nf(tasaHab(total, r, cod), 1), p: nf(pob) }))}</p><p class="nota">${esc(t("tasaAviso"))}</p>`;
      const sub = st.B.info[cod].subtipos_12m || {};
      const ksub = (o.claves || []).filter((k) => sub[k]);
      if (ksub.length) h += `<h4>${esc(t("subtipos"))}</h4>` + ksub.map((k) => `<p class="nota">${esc(t("del." + k))}</p>` +
        filas(Object.entries(sub[k]).sort((a, b) => b[1] - a[1]).slice(0, 6), t("subtipos"))).join("");
      const en = st.comparar.includes(cod);
      h += `<div class="btn-fila"><button type="button" class="btn sec" data-seg="comp" data-val="${esc(cod)}" aria-pressed="${en}">${esc(t(en ? "quitarComp" : "agregarComp"))}</button>${st.comparar.length >= 2 ? `<button type="button" class="btn sec" data-ir="segcomparar">${esc(t("comparar"))} (${st.comparar.length})</button>` : ""}</div>`;
    }
    if (total < 30) h += `<p class="nota">${esc(t("pocosEventos"))}</p>`;
    h += `<div class="seg-aviso chico"><p>${esc(t("ausencia"))} ${esc(t("aviso"))}</p></div>`;
    h += `<p class="fuente">${esc(t("fuente"))}: ${esc(t("fuenteTxt"))}<br>${esc(t("actualizado", { f: fechaLarga(st.B.meta.disponible.ultimo_dia), v: fechaLarga((secc ? st.S : st.B).meta.version_fuente[secc ? "homicidios" : "denuncias"]) }))}</p>`;
    return h;
  }

  // ---------- comparación ----------
  function compararHTML() {
    if (!st.B) { cargar().then(alCambiar); return `<p class="nota">${esc(t("cargando"))}</p>`; }
    const r = rango(), ant = anterior(r), cs = st.comparar;
    const opciones = Object.entries(st.B.info).filter(([c]) => !cs.includes(c)).sort((a, b) => a[1].nombre.localeCompare(b[1].nombre))
      .map(([c, i]) => `<option value="${esc(c)}">${esc(i.nombre)}</option>`).join("");
    let h = `<p class="nota">${esc(t("compElegir"))} · ${esc(periodoTxt(r))} · ${esc(filtrosTxt())}</p>
      <div class="comp-chips">${cs.map((c) => `<button type="button" class="etq" data-seg="quitarComp" data-val="${esc(c)}">${esc(st.B.info[c].nombre)} ×</button>`).join("")}</div>
      ${cs.length < MAX_COMP ? `<select data-segsel="comparar" aria-label="${esc(t("compAgregar"))}"><option value="">${esc(t("compAgregar"))}</option>${opciones}</select>` : ""}`;
    if (cs.length < 2) return h + `<p class="nota">${esc(t("compVacio"))}</p>`;
    const celda = (c, k) => { const n = conteo("barrio", c, r, { claves: [k] }), p = ant ? conteo("barrio", c, ant, { claves: [k] }) : null; return `<td>${nf(n)}<br><small>${variacion(n, p)}</small></td>`; };
    h += `<h4>${esc(t("compAbs"))}</h4><div class="tabla-scroll"><table class="tabla-seg"><thead><tr><th></th>${DEL_BARRIO.map((k) => `<th>${esc(t("del." + k))}</th>`).join("")}</tr></thead><tbody>${cs.map((c) => `<tr><td>${esc(st.B.info[c].nombre)}</td>${DEL_BARRIO.map((k) => celda(c, k)).join("")}</tr>`).join("")}</tbody></table></div>`;
    h += `<h4>${esc(t("compTasa"))}</h4><div class="tabla-scroll"><table class="tabla-seg tasa"><thead><tr><th></th>${DEL_BARRIO.map((k) => `<th>${esc(t("del." + k))}</th>`).join("")}</tr></thead><tbody>${cs.map((c) => `<tr><td>${esc(st.B.info[c].nombre)}</td>${DEL_BARRIO.map((k) => `<td>${nf(tasaHab(conteo("barrio", c, r, { claves: [k] }), r, c), 1)}</td>`).join("")}</tr>`).join("")}</tbody></table></div><p class="nota">${esc(t("tasaAviso"))}</p>`;
    const ks = esHom() ? DEL_BARRIO : claves(), nombreSel = esHom() ? t("del.todos") : t("del." + st.f.delito);
    h += `<h4>${esc(t("compEvol", { d: nombreSel }))}</h4>` + cs.map((c) => { const s = serie("barrio", c, r, { claves: ks }); return `<p class="nota">${esc(st.B.info[c].nombre)}</p>${columnas(s.vals, s.etq, st.B.info[c].nombre)}`; }).join("");
    h += `<h4>${esc(t("compHorario", { d: nombreSel }))}</h4>` + cs.map((c) => {
      const tot = conteo("barrio", c, r, { claves: ks, fr: "todo" }) || 1;
      return `<p class="nota">${esc(st.B.info[c].nombre)} (%)</p>${filas(FR.slice(0, 4).map((fr) => [t("fr." + fr), (conteo("barrio", c, r, { claves: ks, fr }) / tot) * 100]), st.B.info[c].nombre, 0)}`;
    }).join("");
    return h + `<p class="nota">${esc(t("compNoRanking"))}</p>`;
  }

  function metodoHTML() {
    const sb = st.B ? Object.values(st.B.meta.sin_barrio).reduce((a, b) => a + b, 0) : "—";
    return `<div class="texto">${t("metodoTxt").map((p) => `<p>${esc(fmt(p, { sb: typeof sb === "number" ? nf(sb) : sb }))}</p>`).join("")}</div>` +
      (st.B ? `<p class="nota">${esc(t("ultimoDisp", { f: fechaLarga(st.B.meta.disponible.ultimo_dia) }))} · ${esc(t("versionFuente", { f: fechaLarga(st.B.meta.version_fuente.denuncias) }))}</p>` : "");
  }

  // ---------- eventos (los llama app.js) ----------
  function click(ds) {
    const k = ds.seg, v = ds.val;
    if (!k) return false;
    if (k === "reintentar") { cargar().then(() => { dibujar(); alCambiar(); }); alCambiar(); return true; }
    if (k === "reset") st.f = { ...DEF };
    else if (k === "periodo") {
      st.f.periodo = v === "pers" ? "pers" : Number(v);
      if (v === "pers" && !st.f.desde) { const n = meses().length; st.f.desde = meses()[n - 12]; st.f.hasta = meses()[n - 1]; }
    } else if (k === "comp") { st.comparar = st.comparar.includes(v) ? st.comparar.filter((c) => c !== v) : st.comparar.concat(v).slice(-MAX_COMP); alCambiar(); return true; }
    else if (k === "quitarComp") { st.comparar = st.comparar.filter((c) => c !== v); alCambiar(); return true; }
    else if (k === "delito") {
      // las seccionales incluyen zonas rurales grandes: para homicidios se usa la cantidad por defecto
      if (v === "hom" && st.f.delito !== "hom") st.f.medida = "cantidad";
      else if (v !== "hom" && st.f.delito === "hom") st.f.medida = "km2";
      st.f.delito = v;
    } else if (["franja", "dias", "medida"].includes(k)) st.f[k] = v;
    else return false;
    dibujar(); alCambiar(); return true;
  }
  function cambio(el) {
    const k = el.dataset.segsel; if (!k) return false;
    if (k === "comparar") { if (el.value && !st.comparar.includes(el.value)) st.comparar = st.comparar.concat(el.value).slice(-MAX_COMP); alCambiar(); return true; }
    if (k === "desde" || k === "hasta") { st.f[k] = el.value; dibujar(); alCambiar(); return true; }
    return false;
  }

  return { st, activar, cargar, click, cambio, panelHTML, fichaHTML, compararHTML, metodoHTML, leyendaHTML, nombreZona,
    setLang: (l) => { st.lang = l; } };
}
