globalThis.location={href:"https://x.test/"};
const u = await import(new URL("../app/js/util.js", import.meta.url));
const D=(s)=>new Date(s);
const casos=[
 ["24/7","2026-12-15T03:00",true],
 ["Mo-Fr 09:00-18:00","2026-12-15T10:00",true],   // martes
 ["Mo-Fr 09:00-18:00","2026-12-19T10:00",false],  // sábado
 ["Mo-Fr 09:00-18:00; Sa 10:00-14:00","2026-12-19T11:00",true],
 ["Tu-Su 12:00-15:00,20:00-24:00","2026-12-14T13:00",false], // lunes
 ["Tu-Su 12:00-15:00,20:00-24:00","2026-12-16T21:30",true],
 ["Fr-Sa 20:00-04:00","2026-12-20T02:00",true],   // domingo madrugada tras sábado
 ["Fr-Sa 20:00-04:00","2026-12-21T02:00",false],  // lunes madrugada
 ["Mo-Su 08:00-23:00; Su off","2026-12-20T10:00",false],
 ["Mo-Fr 09:00-18:00; PH off","2026-12-15T10:00",true],
 ["Mo-Fr 09:00-18:00 \"cita previa\"","2026-12-15T10:00",null],
 ["sunrise-sunset","2026-12-15T10:00",null],
 ["Sa-Mo 10:00-12:00","2026-12-14T11:00",true],   // rango que da la vuelta (sábado a lunes)
 ["","2026-12-15T10:00",null],
];
let ok=0; for (const [oh,f,esp] of casos){const r=u.abiertoAhora(oh,D(f)); const b=r===esp; ok+=b; if(!b) console.log("FALLA",oh,f,r,esp);}
const urls=[[undefined,null],["undefined",null],["",null],["/x",null],["www.foo.com",null],["javascript:alert(1)",null],["https://museo.org.uy/",  "https://museo.org.uy/"],["http://a.b",  "http://a.b/"]];
for (const [x,esp] of urls){const r=u.urlSegura(x); const b=r===esp; ok+=b; if(!b) console.log("FALLA url",x,r);}
const total = casos.length + urls.length; console.log(`util.js (horarios y enlaces): ${ok}/${total} OK`); if (ok !== total) process.exit(1);

// Todos los textos que el HTML pide por clave (data-t, data-t-aria, data-t-placeholder) existen como texto en los tres idiomas.
// (Así se detectó que la clave «m» de los metros pisaba los títulos del menú.)
const { TXT } = await import(new URL("../app/js/i18n.js", import.meta.url));
const fs = await import("fs");
const html = fs.readFileSync(new URL("../app/index.html", import.meta.url), "utf8");
const claves = [...html.matchAll(/data-t(?:-aria|-placeholder)?="([^"]+)"/g)].map((m) => m[1]);
const get = (o, k) => k.split(".").reduce((x, y) => (x == null ? x : x[y]), o);
const faltan = [];
for (const l of ["es", "en", "pt"]) for (const k of new Set(claves.concat(["buscarCorto", "metros"]))) if (typeof get(TXT[l], k) !== "string") faltan.push(l + ":" + k);
console.log(`textos del HTML en es/en/pt: ${faltan.length ? "FALTAN " + faltan.join(", ") : "todos presentes"}`);
if (faltan.length) process.exit(1);

// barrios.json (lo que lee la app) y barrios.geojson (versiones viejas instaladas) tienen que ser iguales
{ const { readFileSync } = await import("node:fs"); const d = new URL("../app/data/", import.meta.url);
  if (readFileSync(new URL("barrios.json", d), "utf8") !== readFileSync(new URL("barrios.geojson", d), "utf8")) { console.error("FALLA barrios.json y barrios.geojson son distintos"); process.exit(1); }
  console.log("barrios.json y barrios.geojson: iguales"); }
