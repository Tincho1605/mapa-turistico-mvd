// «Cerca de mí» para turistas: qué lugares vale la pena visitar y a qué distancia están. Sin DOM, para poder probarlo solo.
import { leerHorario, abiertoAhora, distancia } from "./util.js";

// Tres grupos por distancia en línea recta (en metros). «Cerca» = hasta unos 20 minutos a pie.
export const BANDAS = [{ id: "cerca", hasta: 1200 }, { id: "media", hasta: 5000 }, { id: "lejos", hasta: Infinity }];
export const bandaDe = (m) => BANDAS.find((b) => m <= b.hasta).id;

// Tiempo aproximado: las calles no son rectas (×1,3). A pie 4,5 km/h; en auto 22 km/h en la ciudad y 30 km/h en trayectos largos.
export function tiempoHasta(m) {
  if (m <= 2000) return { modo: "pie", min: Math.max(1, Math.round((m * 1.3) / 75)) };
  const min = (m * 1.3) / (m <= 5000 ? 367 : 500);
  return { modo: "auto", min: Math.max(5, Math.round(min / 5) * 5) };
}

const SIEMPRE = new Set(["museo", "edificio_historico", "jardin", "playa", "familiar", "mirador"]);
const SI_SE_DESTACA = new Set(["monumento", "plaza", "atraccion", "parque", "teatro", "centro_cultural", "memoria", "carnaval", "mercado", "feria", "estadio", "galeria"]);
const CULTURA = new Set(["museo", "teatro", "centro_cultural", "memoria", "carnaval", "galeria", "edificio_historico"]);
const AIRE = new Set(["monumento", "plaza", "parque", "playa", "mirador", "jardin", "memoria", "atraccion"]);
const ABIERTOS = new Set(["monumento", "plaza", "parque", "playa"]);   // espacios públicos sin puerta
export function esTuristico(p, extra) {
  if (extra?.excluir?.has(p.id)) return false;
  if (p.destacado || extra?.incluir?.has(p.id)) return true;
  return SIEMPRE.has(p.sub) || (SI_SE_DESTACA.has(p.sub) && !!(p.foto || p.porque || p.contexto || p.wikidata));
}
export const TIPOS = {
  todo: () => true,
  ahora: (p, f) => ["abierto", "aire"].includes(estadoVisita(p, f).k),
  cultura: (p) => CULTURA.has(p.sub),
  aire: (p) => AIRE.has(p.sub),
};
const interes = (p) => (p.destacado ? 8 : 0) + (p.foto ? 3 : 0) + (p.porque || p.contexto ? 2 : 0) + (p.horario ? 1 : 0) + (p.sub === "monumento" ? -2 : 0) - (p.cerrado || p.aviso_cierre ? 20 : 0);

// Cómo está el lugar en este momento, según el horario publicado. k: abierto · cerrado · temporal · aire · texto · visitas · nada
export function estadoVisita(p, fecha = new Date()) {
  if (p.cerrado || p.aviso_cierre) return { k: "temporal" };
  if (p.visitas) return { k: "visitas" };
  const sem = leerHorario(p.horario);
  if (!sem) return { k: p.horario ? "texto" : ABIERTOS.has(p.sub) || p.aire ? "aire" : "nada" };
  const d = (fecha.getDay() + 6) % 7, min = fecha.getHours() * 60 + fecha.getMinutes();
  if (abiertoAhora(p.horario, fecha)) {
    if (sem.every((x) => x.length === 1 && x[0][0] === 0 && x[0][1] >= 1440)) return { k: "abierto" };
    const hoy = sem[d].find(([a, b]) => min >= a && min < b), ayer = sem[(d + 6) % 7].find(([, b]) => b > 1440 && min + 1440 < b);
    return { k: "abierto", hasta: (hoy || ayer)[1] % 1440 };
  }
  for (let i = 0; i < 8; i++) {
    const t = sem[(d + i) % 7].map(([a]) => a).filter((a) => i > 0 || a > min).sort((a, b) => a - b)[0];
    if (t !== undefined) return { k: "cerrado", en: i, dia: (d + i) % 7, abre: t };
  }
  return { k: "cerrado" };
}
export const hora = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
// Feriados no laborables fijos de Uruguay: ese día muchos lugares cierran aunque su horario diga otra cosa.
export const esFeriado = (f = new Date()) => ["1-1", "5-1", "7-18", "8-25", "12-25"].includes(`${f.getMonth() + 1}-${f.getDate()}`);

// Grupos listos para mostrar: en cada uno, `ver` son los más interesantes (ordenados por distancia) y `todos`, la lista entera.
export function agrupar(lugares, origen, { tipo = "todo", extra, cuantos = 6, fecha = new Date() } = {}) {
  const g = { cerca: [], media: [], lejos: [] };
  for (const p of lugares) {
    if (!esTuristico(p, extra) || !TIPOS[tipo](p, fecha)) continue;
    const m = distancia(origen, [p.lat, p.lon]); g[bandaDe(m)].push({ p, m });
  }
  return BANDAS.map(({ id }) => {
    const todos = g[id].sort((a, b) => a.m - b.m);
    const ver = [...todos].sort((a, b) => interes(b.p) - interes(a.p) || a.m - b.m).slice(0, cuantos).sort((a, b) => a.m - b.m);
    return { id, todos, ver };
  });
}
