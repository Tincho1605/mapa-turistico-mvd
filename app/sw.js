// Service worker: guarda la interfaz y los datos para abrir rápido y sin conexión.
// No guarda las imágenes del mapa (política de uso de OpenStreetMap) ni pedidos a terceros.
const VERSION = "dmvd-exp-1";
const BASE = ["./", "index.html", "css/app.css", "js/app.js", "js/util.js", "js/i18n.js", "js/i18n_seguridad.js", "js/seguridad.js", "js/tutorial.js", "js/frases.js", "js/viaje.js",
  "vendor/leaflet/leaflet.js", "vendor/leaflet/leaflet.css",
  "fonts/inter-latin.woff2", "manifest.webmanifest", "img/icono-192.png",
  "data/lugares.json", "data/barrios.geojson", "data/datos.json", "data/barrios_info.json", "data/recorridos.json",
  "data/playas.json", "data/actividades.json", "data/servicios_osm.json", "data/cotizaciones.json"];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(VERSION).then((c) => c.addAll(BASE)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return; // terceros: directo a la red
  // datos: red primero (para tener lo último) y caché si no hay conexión; el resto: caché primero
  const esDato = u.pathname.includes("/data/");
  e.respondWith((async () => {
    const c = await caches.open(VERSION);
    if (esDato) {
      try { const r = await fetch(e.request); if (r.ok) c.put(e.request, r.clone()); return r; }
      catch { return (await c.match(e.request)) || Response.error(); }
    }
    const hit = await c.match(e.request);
    if (hit) return hit;
    const r = await fetch(e.request);
    if (r.ok && (u.pathname.includes("/img/") || u.pathname.endsWith(".js") || u.pathname.endsWith(".css"))) c.put(e.request, r.clone());
    return r;
  })());
});
