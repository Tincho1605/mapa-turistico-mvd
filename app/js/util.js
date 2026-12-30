// Utilidades comunes. Todo texto que viene de datos se escapa antes de ir al HTML.
export const $ = (id) => document.getElementById(id);

const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ESC[c]);
export const fmt = (s, o = {}) => String(s).replace(/\{(\w+)\}/g, (_, k) => (o[k] ?? ""));

// Solo se aceptan enlaces http(s) y tel: (evita javascript:, data:, etc.)
// Solo URLs absolutas: un valor vacío o relativo NO se resuelve contra el dominio de la app
// (antes «undefined» terminaba mostrando el propio sitio como si fuera la web del lugar).
export function urlSegura(u) {
  if (typeof u !== "string" || !/^https?:\/\//i.test(u.trim())) return null;
  try {
    const x = new URL(u.trim());
    return ["https:", "http:"].includes(x.protocol) && x.hostname.includes(".") ? x.href : null;
  } catch { return null; }
}

// Horario publicado en OpenStreetMap (opening_hours). Entiende la forma más común
// («Mo-Fr 09:00-18:00; Sa 10:00-14:00», «24/7», «Tu-Su 12:00-15:00,20:00-24:00», «Su off»).
// Devuelve true / false, o null si el horario usa algo que no sabemos leer con seguridad.
const DIAS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];
export function leerHorario(oh) {
  if (typeof oh !== "string" || !oh.trim() || oh.length > 300 || /["()]|sunrise|sunset|week|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b|SH|\+|easter|\[/i.test(oh)) return null;
  if (oh.trim() === "24/7") return Array.from({ length: 7 }, () => [[0, 1440]]);
  const sem = Array.from({ length: 7 }, () => null);
  for (let regla of oh.split(";").map((x) => x.trim()).filter(Boolean)) {
    regla = regla.replace(/\s*,?\s*PH(\s+(off|closed))?\b/g, "").replace(/^,/, "").trim();   // los feriados se ignoran
    if (!regla) continue;
    const m = regla.match(/^((?:[A-Z][a-z](?:-[A-Z][a-z])?)(?:\s*,\s*[A-Z][a-z](?:-[A-Z][a-z])?)*)?\s*(.*)$/);
    if (!m) return null;
    let dias = [0, 1, 2, 3, 4, 5, 6];
    if (m[1]) {
      dias = [];
      for (const parte of m[1].split(",").map((x) => x.trim())) {
        const [a, b] = parte.split("-").map((x) => DIAS.indexOf(x));
        if (a < 0 || (b !== undefined && b < 0)) return null;
        if (b === undefined) dias.push(a); else for (let i = a; ; i = (i + 1) % 7) { dias.push(i); if (i === b) break; }
      }
    }
    const resto = m[2].trim();
    let tramos;
    if (/^(off|closed)$/i.test(resto)) tramos = [];
    else if (resto === "24/7" || resto === "00:00-24:00") tramos = [[0, 1440]];
    else {
      tramos = [];
      for (const r of resto.split(",").map((x) => x.trim())) {
        const t = r.match(/^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$/);
        if (!t) return null;
        const ini = +t[1] * 60 + +t[2]; let fin = +t[3] * 60 + +t[4];
        if (ini > 1440 || fin > 1440 + 600) return null;
        if (fin <= ini) fin += 1440;                       // pasa la medianoche
        tramos.push([ini, fin]);
      }
    }
    dias.forEach((d) => { sem[d] = tramos; });
  }
  return sem.map((x) => x || []);
}
export function abiertoAhora(oh, fecha = new Date()) {
  const sem = leerHorario(oh); if (!sem) return null;
  const d = (fecha.getDay() + 6) % 7, min = fecha.getHours() * 60 + fecha.getMinutes();
  if (sem[d].some(([a, b]) => min >= a && min < b)) return true;
  const ant = sem[(d + 6) % 7];
  return ant.some(([a, b]) => b > 1440 && min + 1440 < b);
}
export const telSeguro = (t) => { const n = String(t || "").replace(/[^\d+]/g, ""); return n.length >= 7 ? "tel:" + n : null; };

export function distancia(a, b) {
  const R = 6371000, p = Math.PI / 180;
  const dLat = (b[0] - a[0]) * p, dLon = (b[1] - a[1]) * p;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[0] * p) * Math.cos(b[0] * p) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

export function normalizar(s) {
  return String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9\u3400-\u9fff ]/g, " ").replace(/\s+/g, " ").trim();
}

export const almacen = {
  leer(k, def = null) { try { const v = localStorage.getItem("dmvd:" + k); return v == null ? def : JSON.parse(v); } catch { return def; } },
  guardar(k, v) { try { localStorage.setItem("dmvd:" + k, JSON.stringify(v)); } catch { /* sin almacenamiento */ } },
};

export function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }

export const gmapsLugar = (p) => `https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lon}`;
// navegación paso a paso en la app de Google Maps o Waze (si no están instaladas, abren la web)
export const gmapsNavegar = (p, lejos = false) => `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lon}${lejos ? "" : "&travelmode=walking"}`;   // si queda lejos, Google Maps elige cómo ir
export const wazeNavegar = (p) => `https://waze.com/ul?ll=${p.lat},${p.lon}&navigate=yes`;
export const gmapsRuta = (puntos, modo) => {
  const m = { pie: "walking", auto: "driving", transporte: "transit" }[modo] || "walking";
  const pts = puntos.map((p) => `${p.lat},${p.lon}`);
  const dest = pts.pop();
  let u = `https://www.google.com/maps/dir/?api=1&travelmode=${m}&destination=${dest}`;
  if (pts.length) { u += `&origin=${pts.shift()}`; if (pts.length) u += `&waypoints=${pts.slice(0, 8).join("|")}`; }
  return u;
};
export const COMO_IR = "https://m.montevideo.gub.uy/comoir/";
export const PLAYAS_OFICIAL = "https://montevideo.gub.uy/tipo/area-tematica/ambiente/gestion-ambiental/playas";

// Iconos (trazos simples, 24×24)
const P = {
  turismo: "M3 21h18M5 21v-9M9.7 21v-9M14.3 21v-9M19 21v-9M2.5 9.5 12 4l9.5 5.5z",
  cultura: "M4 4h16v7a8 8 0 0 1-16 0zM9 9h.01M15 9h.01M9 13.5c1.6 1.4 4.4 1.4 6 0",
  gastronomia: "M7 3v8M4.5 3v4.5a2.5 2.5 0 0 0 5 0V3M7 11v10M17.5 3c-2 0-3.5 3-3.5 6.5S15.5 13 17.5 13v8",
  naturaleza: "M12 21v-5M12 16 6 15l2.5-4L5 10l7-7 7 7-3.5 1 2.5 4z",
  compras: "M5 8h14l-1.2 13H6.2zM9 8V6.5a3 3 0 0 1 6 0V8",
  experiencias: "M12 3l2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 16.4l-5.2 2.8 1-5.9L3.5 9.2l5.9-.8z",
  servicios: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7.5h.01",
  hospital: "M12 5v14M5 12h14", comisaria: "M12 3l7 3v5c0 4.5-3 8.5-7 10-4-1.5-7-5.5-7-10V6z",
  banio: "M8 4.5a1.5 1.5 0 1 0 0 .01M16 4.5a1.5 1.5 0 1 0 0 .01M6 9h4l-.5 6H9v5H7v-5h-.5zM14 9h4l1 7h-1.5v4h-3v-4H13z",
  playa: "M3 18c2 0 2-1.5 4-1.5s2 1.5 4 1.5 2-1.5 4-1.5 2 1.5 4 1.5 2-1.5 2-1.5M12 15V6M12 6c-4 0-7 2-7 4h14c0-2-3-4-7-4z",
  bus: "M6 17V6a3 3 0 0 1 3-3h6a3 3 0 0 1 3 3v11zM6 12h12M8 20v-3M16 20v-3M8.5 14.5h.01M15.5 14.5h.01",
  info_turistica: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7.5h.01",
  estacionamiento: "M6 21V3h7a5 5 0 0 1 0 10H6",
  pin: "M12 21s-7-6.1-7-11.5a7 7 0 0 1 14 0C19 14.9 12 21 12 21zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  reloj: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  ticket: "M3 8a2 2 0 0 0 0 4v4h18v-4a2 2 0 0 1 0-4V4H3zM14 4v12",
  silla: "M10 5a1.5 1.5 0 1 0 0-.01M10 8v6h5l2 5M8 11a5 5 0 1 0 6.5 6",
  web: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
  tel: "M6 3h3l2 5-2 1a11 11 0 0 0 6 6l1-2 5 2v3a2 2 0 0 1-2 2A17 17 0 0 1 4 5a2 2 0 0 1 2-2z",
  dist: "M4 20 20 4M14 4h6v6",
  corazon: "M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z",
  flecha: "M15 5l-7 7 7 7", ruta: "M6 19a2 2 0 1 0 0-.01M18 5a2 2 0 1 0 0-.01M6 17V9a3 3 0 0 1 3-3h3M18 7v8a3 3 0 0 1-3 3h-3",
  compartir: "M18 8a3 3 0 1 0 0-.01M6 12a3 3 0 1 0 0-.01M18 16a3 3 0 1 0 0-.01M8.6 13.5l6.8 3M15.4 7.5l-6.8 3",
  llegar: "M3 11l18-8-8 18-2-8z", mas: "M12 5v14M5 12h14", agua: "M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z",
  edificio: "M4 21V5l8-3 8 3v16M9 21v-4h6v4M8 9h.01M12 9h.01M16 9h.01M8 13h.01M12 13h.01M16 13h.01",
  caminar: "M13 5.5a1.6 1.6 0 1 0 0-3.2 1.6 1.6 0 0 0 0 3.2zM9 21l2.2-6L9 12.5l1-5 3 1.5 1.5 2.5 3 1M9.5 8 7 9.5V13M12.5 14l1.5 3v4",
  auto: "M5 16V11l2-5h10l2 5v5M3 16h18v3h-3v-1H6v1H3zM7.5 13.5h.01M16.5 13.5h.01M5 11h14",
  taxi: "M5 16V11l2-5h10l2 5v5M3 16h18v3h-3v-1H6v1H3zM7.5 13.5h.01M16.5 13.5h.01M10 3h4v3h-4z",
  barco: "M3 17c2 1.5 4 1.5 6 0s4-1.5 6 0 4 1.5 6 0M5 14l-1-4h16l-1 4M8 10V6h8v4M12 3v3",
  ola: "M3 15c2.5 0 2.5-2 5-2s2.5 2 5 2 2.5-2 5-2 2.5 2 3 2M3 19c2.5 0 2.5-2 5-2s2.5 2 5 2 2.5-2 5-2 2.5 2 3 2M14 10a4 4 0 0 0-8 0",
  paraguas: "M12 3a9 9 0 0 1 9 9H3a9 9 0 0 1 9-9zM12 12v6a2 2 0 0 0 4 0",
  cambio: "M7 7h12l-3-3M17 17H5l3 3M12 10v4",
  alerta: "M12 4 2.5 20h19zM12 10v4.5M12 17.5h.01",
  cajero: "M3 6h18v12H3zM3 10h18M7 15h3",
  farmacia: "M10 4h4v6h6v4h-6v6h-4v-6H4v-4h6z",
  traducir: "M4 5h9M8.5 3v2M6 5c.8 3.5 3 6 6 7.5M11 5c-.8 3.5-3 6-6 7.5M13 21l4-10 4 10M14.5 17.5h5",
  mic: "M12 3a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3zM5 11a7 7 0 0 0 14 0M12 18v3",
  parlante: "M4 9h4l5-4v14l-5-4H4zM16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12",
  agrandar: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
  supermercado: "M3 4h2l2.4 11h10.2L20 8H6.2M9 20a1 1 0 1 0 0-2 1 1 0 0 0 0 2zm8 0a1 1 0 1 0 0-2 1 1 0 0 0 0 2z",
  alojamiento: "M3 19V6M3 15h18v4M21 15v-3a3 3 0 0 0-3-3h-7v6M7 11.5a1.5 1.5 0 1 0 0-.01",
  alquiler_autos: "M5 16V11l2-5h10l2 5v5M3 16h18v3h-3v-1H6v1H3zM7.5 13.5h.01M16.5 13.5h.01M5 11h14",
  alquiler_bici: "M6 17a3.5 3.5 0 1 0 0-.01M18 17a3.5 3.5 0 1 0 0-.01M6 17l4-8h5l3 8M10 9l-1-3H7M15 9l-2 8",
  fuente: "M4 4h12l4 4v12H4zM8 12h8M8 16h5", grafico: "M4 20V11M10 20V5M16 20v-8M21 20H3", buscar: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM21 21l-5-5",
};
export const icono = (k, cls = "") => `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${P[k] || P.pin}"/></svg>`;
export const iconoLugar = (p) => icono(P[p.sub] ? p.sub : p.cat);
export const CATS = ["turismo", "cultura", "gastronomia", "naturaleza", "compras", "experiencias", "servicios"];
