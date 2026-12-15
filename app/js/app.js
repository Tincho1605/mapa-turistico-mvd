/* Mapa de denuncias por barrio – Montevideo (piloto).
   Todo corre en el navegador. La ubicación nunca sale del celular. */
(function () {
  "use strict";

  var T = window.TEXTOS;
  var HORAS = { dia: "06:00–12:59", tarde: "13:00–19:59", noche: "20:00–23:59", madrugada: "00:00–05:59" };
  var RANGO = { dia: [6, 12], tarde: [13, 19], noche: [20, 23], madrugada: [0, 5] };
  var COLOR = { bajo: "#3f9a4b", medio: "url(#pat-medio)", alto: "url(#pat-alto)", insuficiente: "url(#pat-insuf)" };
  var BORDE = { bajo: "#256030", medio: "#8a6510", alto: "#7a1a13", insuficiente: "#5f5f5f" };
  var LIMITES_MVD = L.latLngBounds([-34.96, -56.45], [-34.70, -56.00]);

  var estado = {
    lang: "es", franja: "tarde", capa: "franjas",
    datos: null, geo: null, lugares: [],
    capaBarrios: null, capaPorCodigo: {}, abierto: null,
    vigilancia: null, posicion: null, marcaUbic: null, circuloUbic: null, primeraUbic: true
  };

  // ---------- utilidades ----------
  function guardar(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* sin almacenamiento */ } }
  function leer(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function t(clave) { return T[estado.lang][clave]; }
  function fmt(txt, vars) { return String(txt).replace(/\{(\w+)\}/g, function (_, k) { return vars[k] != null ? vars[k] : ""; }); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function sinTildes(s) { return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
  function $(id) { return document.getElementById(id); }

  function horaMontevideo() {
    try {
      var h = new Intl.DateTimeFormat("en-US", { timeZone: "America/Montevideo", hour: "numeric", hourCycle: "h23" }).format(new Date());
      return parseInt(h, 10) % 24;
    } catch (e) { return new Date().getHours(); }
  }
  function franjaDeHora(h) { return h >= 6 && h <= 12 ? "dia" : (h >= 13 && h <= 19 ? "tarde" : (h >= 20 ? "noche" : "madrugada")); }
  function mesMontevideo() {
    try { return parseInt(new Intl.DateTimeFormat("en-US", { timeZone: "America/Montevideo", month: "numeric" }).format(new Date()), 10); }
    catch (e) { return new Date().getMonth() + 1; }
  }
  function esVerano() { var m = mesMontevideo(); return m === 12 || m <= 3; }
  // las 3 horas seguidas con más casos (perfil horario del barrio)
  function ventanaPico(v) {
    var mejor = 0, ini = 0;
    for (var i = 0; i < 24; i++) { var s = v[i] + v[(i + 1) % 24] + v[(i + 2) % 24]; if (s > mejor) { mejor = s; ini = i; } }
    var total = v.reduce(function (a, b) { return a + b; }, 0) || 1;
    return { desde: ini, hasta: (ini + 3) % 24, pct: Math.round(mejor / total * 100) };
  }
  function enFranja(h, f) { var r = RANGO[f]; return r[0] <= r[1] ? (h >= r[0] && h <= r[1]) : (h >= r[0] || h <= r[1]); }

  function mesAnio(ym) {
    var p = ym.split("-");
    try { return new Intl.DateTimeFormat(estado.lang, { month: "short", year: "numeric" }).format(new Date(+p[0], +p[1] - 1, 15)); }
    catch (e) { return ym; }
  }
  function periodoTexto() { var p = estado.datos.meta.periodo; return mesAnio(p.desde) + " – " + mesAnio(p.hasta); }
  function numero(n) { return new Intl.NumberFormat(estado.lang).format(n); }

  // ---------- idioma ----------
  function elegirIdiomaInicial() {
    var g = leer("idioma");
    if (g && T[g]) return g;
    var n = (navigator.language || "es").slice(0, 2).toLowerCase();
    return T[n] ? n : "es";
  }
  function aplicarIdioma() {
    document.documentElement.lang = estado.lang;
    document.querySelectorAll("[data-t]").forEach(function (el) { var v = t(el.getAttribute("data-t")); if (typeof v === "string") el.textContent = v; });
    document.querySelectorAll("[data-t-placeholder]").forEach(function (el) { el.placeholder = t(el.getAttribute("data-t-placeholder")); });
    document.querySelectorAll("[data-t-aria]").forEach(function (el) { el.setAttribute("aria-label", t(el.getAttribute("data-t-aria"))); });
    $("btnIdioma").textContent = estado.lang.toUpperCase();
    marcarFranjas();
    if (estado.datos) { actualizarLeyenda(); actualizarEstasEn(); if (estado.abierto) abrirFicha(estado.abierto.codigo, estado.abierto.lugar); }
  }

  // ---------- franjas y capa ----------
  function marcarFranjas() {
    var ahora = franjaDeHora(horaMontevideo());
    document.querySelectorAll("[data-franja]").forEach(function (b) {
      var f = b.getAttribute("data-franja");
      b.setAttribute("aria-pressed", String(estado.capa === "franjas" && f === estado.franja));
      b.classList.toggle("es-ahora", f === ahora);
      b.title = HORAS[f] + (f === ahora ? " · " + t("ahora") : "");
    });
    document.querySelector(".franjas").classList.toggle("apagadas", estado.capa !== "franjas");
    $("btnSinHorario").checked = estado.capa === "sin";
  }
  // Color final: robos en la calle en esa franja, pero si el barrio está entre los de más homicidios, va en rojo.
  function nivelDe(codigo) {
    var b = estado.datos.barrios[codigo];
    if (estado.capa === "sin") return b.sin_horario.nivel;
    if (b.homicidios && b.homicidios.nivel === "alto") return "alto";
    return b.franjas[estado.franja].nivel;
  }
  function opacidad() { if (window.DEMO) return 0.62; var z = estado.mapa.getZoom(); return z <= 13 ? 0.45 : (z === 14 ? 0.32 : (z === 15 ? 0.24 : 0.14)); }
  function estilo(f) {
    var n = nivelDe(String(f.properties.codigo));
    return { fillColor: COLOR[n], fillOpacity: opacidad(), color: BORDE[n], weight: estado.mapa.getZoom() >= 15 ? 3 : 2, opacity: 0.9 };
  }
  function repintar() { if (estado.capaBarrios) estado.capaBarrios.setStyle(estilo); actualizarLeyenda(); actualizarEstasEn(); }
  function actualizarLeyenda() {
    $("leyendaGris").hidden = !Object.keys(estado.datos.barrios).some(function (c) { return nivelDe(c) === "insuficiente"; });
  }

  // ---------- mapa ----------
  function crearMapa() {
    var mapa = L.map("mapa", { zoomControl: false, maxBounds: LIMITES_MVD.pad(0.2), minZoom: 11, maxZoom: 18, preferCanvas: false })
      .setView([-34.905, -56.183], 13);
    L.control.zoom({ position: "bottomright" }).addTo(mapa);
    if (window.DEMO) {
      mapa.attributionControl.addAttribution("Demo sin calles · Datos: Ministerio del Interior, INE, ASSE");
    } else {
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · Datos: Ministerio del Interior, INE, ASSE'
      }).addTo(mapa);
    }
    estado.mapa = mapa;
    mapa.getContainer().classList.add("ver-etiquetas");
    mapa.on("zoomend", function () {
      if (estado.capaBarrios) estado.capaBarrios.setStyle(estilo);
      mapa.getContainer().classList.toggle("ver-etiquetas", mapa.getZoom() >= 13);
    });
  }

  function agregarPatrones(svg) {
    if (!svg || svg.querySelector("#pat-medio")) return;
    var ns = "http://www.w3.org/2000/svg";
    var defs = document.createElementNS(ns, "defs");
    defs.innerHTML =
      '<pattern id="pat-medio" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="8" height="8" fill="#e9b52c"/><rect width="3" height="8" fill="#f6d77a"/></pattern>' +
      '<pattern id="pat-alto" width="8" height="8" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="#c8372d"/><path d="M0 0L8 8M8 0L0 8" stroke="#7a1a13" stroke-width="1.4"/></pattern>' +
      '<pattern id="pat-insuf" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#c4c4c4"/><circle cx="3" cy="3" r="1.2" fill="#5f5f5f"/></pattern>';
    svg.insertBefore(defs, svg.firstChild);
  }

  function dibujarBarrios() {
    var renderer = L.svg({ padding: 0.5 });
    estado.capaBarrios = L.geoJSON(estado.geo, {
      renderer: renderer,
      style: estilo,
      onEachFeature: function (f, capa) {
        var cod = String(f.properties.codigo);
        estado.capaPorCodigo[cod] = capa;
        capa.on("click", function () { abrirFicha(cod); });
      }
    }).addTo(estado.mapa);
    agregarPatrones(renderer._container);
    // nombres de barrio
    Object.keys(estado.datos.barrios).forEach(function (cod) {
      var b = estado.datos.barrios[cod];
      L.marker(b.etiqueta, {
        interactive: false, keyboard: false,
        icon: L.divIcon({ className: "etiqueta-barrio", html: "<span>" + esc(b.nombre) + "</span>", iconSize: [0, 0] })
      }).addTo(estado.mapa);
    });
  }

  // comisarías y hospitales públicos (fuentes oficiales); visibles desde zoom 13
  function dibujarServicios() {
    estado.capaServicios = L.layerGroup();
    estado.servicios.forEach(function (sv) {
      var icono = sv.tipo === "hospital"
        ? '<div class="sv-icono sv-hospital" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 6v12M6 12h12"/></svg></div>'
        : '<div class="sv-icono sv-comisaria" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 3l7 3v5c0 4.5-3 8.5-7 10-4-1.5-7-5.5-7-10V6z"/></svg></div>';
      var m = L.marker([sv.lat, sv.lon], { title: sv.nombre, icon: L.divIcon({ className: "", html: icono, iconSize: [26, 26], iconAnchor: [13, 13] }) });
      m.bindPopup(function () {
        return "<strong>" + esc(t(sv.tipo === "hospital" ? "hospitalPublico" : "comisaria")) + " · " + esc(sv.nombre) + "</strong><br>" + esc(sv.direccion) +
          (sv.telefono ? '<br><a href="tel:' + esc(sv.telefono) + '">' + esc(t("llamar")) + " " + esc(sv.telefono) + "</a>" : "") +
          '<br><span class="nota">' + esc(sv.fuente) + "</span>";
      });
      estado.capaServicios.addLayer(m);
    });
    var ajustar = function () {
      var ver = $("chkServicios").checked && estado.mapa.getZoom() >= 13;
      if (ver && !estado.mapa.hasLayer(estado.capaServicios)) estado.capaServicios.addTo(estado.mapa);
      if (!ver && estado.mapa.hasLayer(estado.capaServicios)) estado.mapa.removeLayer(estado.capaServicios);
    };
    estado.mapa.on("zoomend", ajustar); $("chkServicios").addEventListener("change", ajustar); ajustar();
  }

  function dibujarLugares() {
    estado.lugares.forEach(function (l) {
      var m = L.marker([l.lat, l.lon], {
        title: l.nombre, alt: l.nombre,
        icon: L.divIcon({ className: "", html: '<div class="lugar-icono"></div>', iconSize: [18, 18], iconAnchor: [9, 9] })
      }).addTo(estado.mapa);
      m.bindTooltip(esc(l.nombre), { direction: "top", offset: [0, -10] });
      m.on("click", function () { abrirFicha(String(l.codigo_barrio), l); });
    });
  }

  // ---------- ficha del barrio ----------
  function graficoHoras(valores) {
    var max = Math.max.apply(null, valores) || 1, w = 24 * 12, h = 80, barras = "";
    valores.forEach(function (v, i) {
      var alto = Math.max(2, Math.round(v / max * (h - 4)));
      var activo = estado.capa === "franjas" && enFranja(i, estado.franja);
      barras += '<rect x="' + (i * 12 + 1) + '" y="' + (h - alto) + '" width="10" height="' + alto + '" rx="1.5" fill="' + (activo ? "#1d3557" : "#aeb7c2") + '"/>';
    });
    var pico = valores.indexOf(Math.max.apply(null, valores));
    return { svg: '<svg class="grafico" viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="none" role="img" aria-label="' +
      esc(fmt(t("pico"), { h: pico, p: "" })) + '">' + barras + "</svg>", pico: pico };
  }

  function consejosPara(tipo) {
    var c = t("consejos");
    if (estado.capa === "sin") return (c[tipo] || []).concat([c.autos]).slice(0, 3);
    var lista = [];
    if (tipo === "arrebato") lista.push(c.arrebato[0], c.moto);
    else if (tipo === "rapina_transeunte") lista.push(c.rapina_transeunte[0], c.rapina_transeunte[1]);
    if (estado.franja === "noche" || estado.franja === "madrugada") lista.push(c.noche);
    else lista.push(c.arrebato[1]);
    return lista.slice(0, 3);
  }

  function abrirFicha(codigo, lugar) {
    var b = estado.datos.barrios[codigo]; if (!b) return;
    estado.abierto = { codigo: codigo, lugar: lugar || null };
    var sin = estado.capa === "sin";
    var info = sin ? b.sin_horario : b.franjas[estado.franja];
    var nivel = nivelDe(codigo);
    var hom = b.homicidios ? b.homicidios.nivel : null;
    $("fichaNombre").textContent = b.nombre;
    $("fichaSub").textContent = lugar ? lugar.nombre : "";
    var cuando = sin ? t("nivelCuandoSin") : t("cuando")[estado.franja] + " · " + HORAS[estado.franja];
    var html = '<div class="nivel-grande"><span class="muestra ' + nivel + '"></span><div><strong>' + esc(t(nivel)) +
      '</strong><span class="cuando">' + esc(cuando) + "</span></div></div>";
    if (!sin && hom) {
      html += '<ul class="dos-datos"><li><span>' + esc(t("robosCalle")) + "</span><b>" + esc(t(info.nivel)) + "</b></li>" +
        "<li><span>" + esc(t("homicidiosZona")) + "</span><b>" + esc(t(hom)) + "</b></li></ul>";
      if (hom === "alto" && info.nivel !== "alto") html += '<p class="nota">' + esc(t("rojoPorHomicidios")) + "</p>";
    }
    if (info.tipo_top) html += '<p class="linea">' + esc(fmt(t("comun"), { tipo: t("tiposCortos")[info.tipo_top] })) + "</p>";
    if (!sin) {
      var gr = graficoHoras(b.por_hora);
      var vp = ventanaPico(b.por_hora);
      html += gr.svg + '<div class="ejes"><span>0 h</span><span>6 h</span><span>12 h</span><span>18 h</span><span>23 h</span></div>' +
        '<p class="nota">' + esc(vp.pct < 17 ? t("ventanaPareja") : fmt(t("ventana"), { desde: vp.desde, hasta: vp.hasta, pct: vp.pct })) + "</p>";
    }
    var consejos = consejosPara(info.tipo_top);
    if (!sin && hom === "alto") consejos = [t("consejos").homicidios].concat(consejos.slice(0, 1));
    html += '<div class="bloque"><h3>' + esc(t("consejosTitulo")) + '</h3><ul class="consejos">' +
      consejos.map(function (c) { return "<li>" + esc(c) + "</li>"; }).join("") + "</ul></div>";
    if (esVerano() && b.verano_pct >= 10) html += '<p class="aviso-verano">' + esc(fmt(t("veranoBarrio"), { pct: b.verano_pct })) + "</p>";
    html += '<p class="pie-ficha">' + esc(fmt(t("datosDe"), { periodo: periodoTexto() })) + "</p>";
    $("fichaCuerpo").innerHTML = html;
    $("ficha").hidden = false;
    resaltar(codigo);
  }
  var resaltado = null;
  function resaltar(codigo) {
    if (resaltado) estado.capaBarrios.resetStyle(resaltado);
    resaltado = codigo ? estado.capaPorCodigo[codigo] : null;
    if (resaltado) { resaltado.setStyle({ weight: 5, color: "#1d3557", opacity: 1 }); resaltado.bringToFront(); }
  }
  function cerrarFicha() { $("ficha").hidden = true; estado.abierto = null; resaltar(null); }

  // ---------- buscador ----------
  function indiceBusqueda() {
    var items = [];
    Object.keys(estado.datos.barrios).forEach(function (cod) {
      var b = estado.datos.barrios[cod];
      items.push({ tipo: "barrio", nombre: b.nombre, clave: sinTildes(b.nombre), codigo: cod });
    });
    estado.lugares.forEach(function (l) { items.push({ tipo: "lugar", nombre: l.nombre, clave: sinTildes(l.nombre), lugar: l, codigo: String(l.codigo_barrio) }); });
    (estado.servicios || []).forEach(function (sv) {
      var nom = sv.tipo === "comisaria" ? t("comisaria") + " " + sv.nombre : sv.nombre;
      items.push({ tipo: "servicio", nombre: nom, clave: sinTildes(nom + " " + sv.direccion), servicio: sv });
    });
    return items;
  }
  function buscar(q) {
    var lista = $("resultados"); q = sinTildes(q.trim());
    if (!q) { lista.hidden = true; lista.innerHTML = ""; return; }
    var r = estado.indice.filter(function (i) { return i.clave.indexOf(q) !== -1; })
      .sort(function (a, b) { return (a.clave.indexOf(q) - b.clave.indexOf(q)) || a.nombre.localeCompare(b.nombre); }).slice(0, 8);
    lista.innerHTML = r.length ? r.map(function (i, n) {
      return '<li><button type="button" data-i="' + n + '"><span>' + esc(i.nombre) + '</span><span class="tipo">' + esc(t(i.tipo === "barrio" ? "tipoBarrio" : (i.tipo === "lugar" ? "tipoLugar" : "tipoServicio"))) + "</span></button></li>";
    }).join("") : '<li class="nota" style="padding:10px">' + esc(t("sinResultados")) + "</li>";
    lista.hidden = false;
    lista.querySelectorAll("button").forEach(function (btn) {
      btn.addEventListener("click", function () { elegir(r[+btn.getAttribute("data-i")]); });
    });
  }
  function elegir(i) {
    $("resultados").hidden = true; $("buscar").value = i.nombre; $("buscar").blur();
    if (i.tipo === "servicio") {
      $("chkServicios").checked = true; estado.mapa.setView([i.servicio.lat, i.servicio.lon], 16);
      setTimeout(function () { estado.capaServicios.eachLayer(function (m) { var p = m.getLatLng(); if (p.lat === i.servicio.lat && p.lng === i.servicio.lon) m.openPopup(); }); }, 400);
      return;
    }
    if (i.tipo === "lugar") estado.mapa.setView([i.lugar.lat, i.lugar.lon], 16);
    else estado.mapa.fitBounds(estado.capaPorCodigo[i.codigo].getBounds(), { maxZoom: 15, padding: [20, 20] });
    abrirFicha(i.codigo, i.tipo === "lugar" ? i.lugar : null);
  }

  // ---------- ubicación (solo en el celular) ----------
  function puntoEnAnillo(lon, lat, anillo) {
    var dentro = false;
    for (var i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
      var xi = anillo[i][0], yi = anillo[i][1], xj = anillo[j][0], yj = anillo[j][1];
      if (((yi > lat) !== (yj > lat)) && (lon < (xj - xi) * (lat - yi) / (yj - yi) + xi)) dentro = !dentro;
    }
    return dentro;
  }
  function barrioEn(lat, lon) {
    var fs = estado.geo.features;
    for (var k = 0; k < fs.length; k++) {
      var g = fs[k].geometry, polis = g.type === "Polygon" ? [g.coordinates] : g.coordinates;
      for (var p = 0; p < polis.length; p++) {
        if (puntoEnAnillo(lon, lat, polis[p][0])) {
          var hueco = false;
          for (var h = 1; h < polis[p].length; h++) if (puntoEnAnillo(lon, lat, polis[p][h])) hueco = true;
          if (!hueco) return String(fs[k].properties.codigo);
        }
      }
    }
    return null;
  }
  function actualizarEstasEn() {
    var caja = $("estasEn");
    if (!estado.posicion) { caja.hidden = true; return; }
    var cod = barrioEn(estado.posicion.lat, estado.posicion.lng);
    if (!cod) {
      var dentro = LIMITES_MVD.contains(estado.posicion);
      caja.innerHTML = '<span class="punto"></span><strong>' + esc(t(dentro ? "estasRural" : "estasFuera")) + "</strong>";
      caja.hidden = false; caja.onclick = null; return;
    }
    var b = estado.datos.barrios[cod], n = nivelDe(cod);
    caja.innerHTML = '<span class="punto"></span><span><strong>' + esc(fmt(t("estasEn"), { barrio: b.nombre })) + "</strong><br>" +
      esc(t(n)) + '</span><span class="muestra ' + n + '"></span>';
    caja.hidden = false;
    caja.onclick = function () { abrirFicha(cod); };
  }
  function avisar(msg) {
    var a = $("aviso"); a.textContent = msg; a.hidden = false;
    clearTimeout(avisar.t); avisar.t = setTimeout(function () { a.hidden = true; }, 5000);
  }
  function ubicacionDemo() {
    if (estado.marcaUbic) { estado.mapa.setView(estado.posicion, Math.max(estado.mapa.getZoom(), 15)); return; }
    var ll = L.latLng(-34.9068, -56.2045);
    estado.posicion = ll;
    estado.marcaUbic = L.marker(ll, { draggable: true, keyboard: true, title: "Ubicación simulada",
      icon: L.divIcon({ className: "", html: '<div class="punto-demo"></div>', iconSize: [26, 26], iconAnchor: [13, 13] }) }).addTo(estado.mapa);
    estado.marcaUbic.on("drag dragend", function (e) { estado.posicion = e.target.getLatLng(); actualizarEstasEn(); });
    $("btnUbicacion").classList.add("activo");
    estado.mapa.setView(ll, 14);
    actualizarEstasEn();
    avisar(t("demoUbic"));
  }
  function iniciarUbicacion() {
    if (window.DEMO) { ubicacionDemo(); return; }
    if (!("geolocation" in navigator)) { avisar(t("ubicNoDisponible")); return; }
    if (estado.vigilancia !== null) { if (estado.posicion) estado.mapa.setView(estado.posicion, Math.max(estado.mapa.getZoom(), 15)); return; }
    estado.primeraUbic = true;
    estado.vigilancia = navigator.geolocation.watchPosition(function (pos) {
      var ll = L.latLng(pos.coords.latitude, pos.coords.longitude);
      estado.posicion = ll;
      if (!estado.marcaUbic) {
        estado.circuloUbic = L.circle(ll, { radius: pos.coords.accuracy, color: "#2a73f2", weight: 1, fillColor: "#2a73f2", fillOpacity: 0.12, interactive: false }).addTo(estado.mapa);
        estado.marcaUbic = L.circleMarker(ll, { radius: 8, color: "#ffffff", weight: 3, fillColor: "#2a73f2", fillOpacity: 1, interactive: false }).addTo(estado.mapa);
      } else { estado.marcaUbic.setLatLng(ll); estado.circuloUbic.setLatLng(ll).setRadius(pos.coords.accuracy); }
      $("btnUbicacion").classList.add("activo");
      if (estado.primeraUbic) { estado.primeraUbic = false; if (LIMITES_MVD.contains(ll)) estado.mapa.setView(ll, 15); }
      actualizarEstasEn();
    }, function () {
      if (estado.vigilancia !== null) navigator.geolocation.clearWatch(estado.vigilancia);
      estado.vigilancia = null; $("btnUbicacion").classList.remove("activo");
      avisar(t("ubicDenegada"));
    }, { enableHighAccuracy: true, maximumAge: 15000, timeout: 20000 });
  }

  // ---------- "Cómo se calcula" ----------
  function abrirMetodo() {
    var m = t("metodo"), meta = estado.datos.meta;
    var sc = meta.sin_clasificar_excluidas.franjas + meta.sin_clasificar_excluidas.sin_horario;
    var gen = meta.generado.split("-");
    var generado = new Intl.DateTimeFormat(estado.lang, { day: "numeric", month: "long", year: "numeric" }).format(new Date(+gen[0], +gen[1] - 1, +gen[2]));
    var secc = [
      [m.fuente, m.fuenteTxt],
      [m.periodo, fmt(m.periodoTxt, { desde: mesAnio(meta.periodo.desde), hasta: mesAnio(meta.periodo.hasta), generado: generado })],
      [m.licencia, m.licenciaTxt],
      [m.cuenta, m.cuentaTxt],
      [m.pinta, fmt(m.pintaTxt, { min: meta.criterios.min_casos })],
      [m.homicidios, fmt(m.homicidiosTxt, { pct: meta.homicidios ? meta.homicidios.pct_ajuste_de_cuentas : "" })]
    ];
    var html = secc.map(function (s) { return "<h3>" + esc(s[0]) + "</h3><p>" + esc(s[1]) + "</p>"; }).join("");
    html += "<h3>" + esc(m.limites) + "</h3><ul>" + m.limitesLista.map(function (x) { return "<li>" + esc(fmt(x, { sc: numero(sc) })) + "</li>"; }).join("") + "</ul>";
    html += "<h3>" + esc(m.privacidad) + "</h3><p>" + esc(m.privacidadTxt) + "</p>";
    html += '<p style="font-weight:700;color:#4a525c">' + esc(t("disclaimer")) + "</p>";
    $("metodoCuerpo").innerHTML = html;
    $("metodo").hidden = false; $("metodo").querySelector(".volver").focus();
  }

  // ---------- eventos ----------
  function conectar() {
    $("btnIdioma").addEventListener("click", function () {
      var orden = ["es", "en", "pt"]; estado.lang = orden[(orden.indexOf(estado.lang) + 1) % 3]; guardar("idioma", estado.lang); aplicarIdioma();
    });
    document.querySelectorAll("[data-franja]").forEach(function (b) {
      b.addEventListener("click", function () {
        estado.franja = b.getAttribute("data-franja"); estado.capa = "franjas"; marcarFranjas(); repintar();
        if (estado.abierto) abrirFicha(estado.abierto.codigo, estado.abierto.lugar);
      });
    });
    $("btnSinHorario").addEventListener("change", function () {
      estado.capa = $("btnSinHorario").checked ? "sin" : "franjas"; marcarFranjas(); repintar();
      if (estado.abierto) abrirFicha(estado.abierto.codigo, estado.abierto.lugar);
    });
    $("buscar").addEventListener("input", function (e) { buscar(e.target.value); });
    $("buscar").addEventListener("keydown", function (e) {
      if (e.key === "Enter") { var b = $("resultados").querySelector("button"); if (b) b.click(); }
      if (e.key === "Escape") { $("resultados").hidden = true; }
    });
    document.addEventListener("click", function (e) { if (!e.target.closest(".buscador")) $("resultados").hidden = true; });
    $("btnUbicacion").addEventListener("click", iniciarUbicacion);
    $("btnMetodo").addEventListener("click", abrirMetodo);
    document.querySelectorAll("[data-cerrar]").forEach(function (b) {
      b.addEventListener("click", function () { var id = b.getAttribute("data-cerrar"); if (id === "ficha") cerrarFicha(); else $(id).hidden = true; });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      if (!$("metodo").hidden) $("metodo").hidden = true; else if (!$("ficha").hidden) cerrarFicha();
    });
    $("bvPermitir").addEventListener("click", function () { guardar("bienvenida", "1"); $("bienvenida").hidden = true; iniciarUbicacion(); });
    $("bvAhoraNo").addEventListener("click", function () { guardar("bienvenida", "1"); $("bienvenida").hidden = true; });
  }

  // ---------- inicio ----------
  function cargar(url) { return fetch(url).then(function (r) { if (!r.ok) throw new Error(url + " " + r.status); return r.json(); }); }

  estado.lang = elegirIdiomaInicial();
  estado.franja = franjaDeHora(horaMontevideo());
  crearMapa();
  conectar();
  aplicarIdioma();
  if (!leer("bienvenida")) $("bienvenida").hidden = false;

  Promise.all([cargar("data/datos.json"), cargar("data/barrios.geojson"), cargar("data/lugares.json"), cargar("data/servicios.json")]).then(function (r) {
    estado.datos = r[0]; estado.geo = r[1]; estado.lugares = r[2]; estado.servicios = r[3];
    estado.indice = indiceBusqueda();
    dibujarBarrios();
    dibujarLugares();
    dibujarServicios();
    actualizarLeyenda();
    actualizarEstasEn();
  }).catch(function (e) {
    avisar("Error al cargar los datos / Data loading error");
    console.error(e);
  });
})();
