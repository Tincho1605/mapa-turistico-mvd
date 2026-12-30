"""Auditoría visual automática: recorre todas las pantallas en celular (360 px) y escritorio, en es/en/pt, y busca
textos cortados, botones chicos o superpuestos, botones de solo ícono sin nombre, contraste bajo, letra muy chica
y desborde horizontal. Uso: python3 tests/auditoria_visual.py http://127.0.0.1:8790/ [--json salida.json]"""
import json, sys, collections
from playwright.sync_api import sync_playwright

URL = sys.argv[1].rstrip("/") + "/?prueba"
APP = __file__.rsplit("/tests/", 1)[0] + "/app"
PNG = open(APP + "/img/icono-192.png", "rb").read()
L = json.load(open(APP + "/data/lugares.json"))["lugares"]
con_todo = next(p for p in L if p.get("foto") and p.get("contexto") and p.get("horario"))
sin_foto = next(p for p in L if not p.get("foto") and p["cat"] == "gastronomia" and p.get("horario"))
VISTAS = ["", "#l=" + con_todo["id"], "#l=" + sin_foto["id"], "#recorridos", "#r=ciudad_vieja", "#arma", "#mi-recorrido", "#barrios", "#b=1",
          "#playas", "#info", "#accesibilidad", "#seguridad", "#segcomparar", "#segmetodo", "#fuentes", "#privacidad", "#creditos", "#favoritos", "#cerca", "#cerca=ciudad-vieja", "#ahora", "#ayuda", "#lluvia", "#beneficios", "#crucero", "#moneda", "#actividades", "#transporte", "#segzona", "#l=osm-r7130760"]

JS = r"""() => {
  const out = [];
  // visible de verdad: dentro de la pantalla y el punto central no está tapado (ni recortado por un contenedor con scroll)
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    if (!(r.width > 0 && r.height > 0 && s.visibility !== "hidden" && s.display !== "none" && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth)) return false;
    const x = Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(innerHeight - 1, Math.max(0, r.top + Math.min(r.height / 2, 8)));
    const h = document.elementFromPoint(x, y); return !!h && (h === el || el.contains(h) || h.contains(el)); };
  const nombre = (el) => (el.getAttribute("aria-label") || el.getAttribute("title") || el.innerText || "").trim().replace(/\s+/g, " ").slice(0, 50);
  const zona = (el) => el.closest("#panelCuerpo") ? "panel" : el.closest("#menu") ? "menu" : el.closest("#panelCapas") ? "capas" : el.closest(".tutorial") ? "tutorial" : el.closest("#leyendaSeg") ? "leyenda" : el.closest(".barra,.buscador,#chips") ? "barra" : el.closest("#mapa") ? "mapa" : "otro";
  // 1. texto cortado
  for (const el of document.querySelectorAll("button, a, h1, h2, h3, h4, .etq, .chip, label, b, small, p, span, td, th, li")) {
    if (!vis(el) || el.closest(".leaflet-marker-pane, .carrusel, svg")) continue;
    const s = getComputedStyle(el);
    const corta = (s.overflow !== "visible" || s.textOverflow === "ellipsis" || s.webkitLineClamp !== "none") && (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 2);
    if (corta && el.innerText.trim() && !el.matches(".solo-lector")) out.push({ tipo: "texto cortado", zona: zona(el), el: el.tagName.toLowerCase() + "." + el.className, txt: nombre(el) });
  }
  // texto que se sale de su botón sin cortarse (desborde visible)
  for (const el of document.querySelectorAll("button, a.btn, .chip, .accion, .opcion")) {
    if (!vis(el)) continue; const r = el.getBoundingClientRect();
    for (const n of el.querySelectorAll("*")) { const q = n.getBoundingClientRect(); if (q.width && (q.right > r.right + 1 || q.left < r.left - 1)) { out.push({ tipo: "contenido fuera del botón", zona: zona(el), txt: nombre(el) }); break; } }
  }
  // 2. objetivos táctiles chicos
  for (const el of document.querySelectorAll("button, a.btn, a.accion, .chip, input[type=checkbox], select, [role=switch]")) {
    if (!vis(el) || el.closest(".leaflet-control-attribution, [aria-hidden=true]")) continue; const r = el.getBoundingClientRect();
    const t = el.matches("input[type=checkbox]") ? el.closest("label")?.getBoundingClientRect() || r : r;
    if (t.height < 39.5 || t.width < 39.5) out.push({ tipo: "botón chico", zona: zona(el), txt: nombre(el), tam: Math.round(t.width) + "×" + Math.round(t.height) });
  }
  // 3. botones de solo ícono sin nombre accesible
  for (const el of document.querySelectorAll("button, a")) {
    if (!vis(el)) continue;
    if (!(el.innerText || "").trim() && !el.getAttribute("aria-label") && !el.getAttribute("title") && !el.querySelector("img[alt]:not([alt=''])")) out.push({ tipo: "ícono sin nombre", zona: zona(el), el: el.outerHTML.slice(0, 90) });
  }
  // 4. superposición de controles
  const recorte = (e) => { const r = e.getBoundingClientRect(); let t = r.top, bo = r.bottom, l = r.left, ri = r.right;
    for (let p = e.parentElement; p; p = p.parentElement) { const cs = getComputedStyle(p); if (cs.overflowY !== "visible" || cs.overflowX !== "visible") { const k = p.getBoundingClientRect(); t = Math.max(t, k.top); bo = Math.min(bo, k.bottom); l = Math.max(l, k.left); ri = Math.min(ri, k.right); } }
    return { top: t, bottom: bo, left: l, right: ri }; };
  const ctr = [...document.querySelectorAll("button:not(.carr-btn), a.btn, .chip, .fab, .accion, .leaflet-control-zoom a, #leyendaSeg, .icono-btn")].filter(vis);   // las flechas de los carruseles van encima a propósito
  for (let i = 0; i < ctr.length; i++) for (let j = i + 1; j < ctr.length; j++) {
    const a = ctr[i], b = ctr[j]; if (a.contains(b) || b.contains(a)) continue;
    const r = recorte(a), q = recorte(b);   // solo la parte que se ve (lo que sale de una lista con desplazamiento no se ve ni se toca)
    const ix = Math.min(r.right, q.right) - Math.max(r.left, q.left), iy = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
    if (ix > 3 && iy > 3) {
      const ea = document.elementFromPoint((Math.max(r.left, q.left) + Math.min(r.right, q.right)) / 2, (Math.max(r.top, q.top) + Math.min(r.bottom, q.bottom)) / 2);
      out.push({ tipo: "controles superpuestos", zona: zona(a) + "/" + zona(b), txt: nombre(a) + " ⟂ " + nombre(b) });
    }
  }
  // 5. contraste y tamaño de letra
  const lum = (c) => { const m = c.match(/[\d.]+/g).map(Number); const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return [0.2126 * f(m[0]) + 0.7152 * f(m[1]) + 0.0722 * f(m[2]), m[3] ?? 1]; };
  const fondo = (el) => { for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e); if (s.backgroundImage !== "none") return null; const c = s.backgroundColor; const m = c.match(/[\d.]+/g); if (m && (m[3] === undefined || Number(m[3]) > 0.9)) return c; } return "rgb(255,255,255)"; };
  const vistos = new Set();
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el) || el.closest("svg, .leaflet-tile-pane, .leaflet-marker-pane, .leaflet-overlay-pane, .leaflet-seguridad-pane, .pdi-mk")) continue;
    const txt = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).map((n) => n.textContent.trim()).join(" ");
    if (!txt) continue;
    const s = getComputedStyle(el), fs = parseFloat(s.fontSize), bg = fondo(el);
    if (fs < 12 && !el.closest(".leaflet-control-attribution, figcaption")) out.push({ tipo: "letra chica", zona: zona(el), txt: txt.slice(0, 40), tam: fs });
    if (!bg) continue;
    const [l1, a1] = lum(s.color), [l2] = lum(bg); if (a1 < 0.9) continue;
    const cr = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05), grande = fs >= 18.5 || (fs >= 14 && Number(s.fontWeight) >= 700);
    const k = s.color + bg; if (cr < (grande ? 3 : 4.5) && !vistos.has(k + txt.slice(0, 10))) { vistos.add(k + txt.slice(0, 10)); out.push({ tipo: "contraste bajo", zona: zona(el), txt: txt.slice(0, 40), cr: cr.toFixed(2), color: s.color, fondo: bg }); }
  }
  // texto que se sale de la barra superior (no se corta: se sale) y títulos vacíos
  const barra = document.querySelector(".barra")?.getBoundingClientRect();
  if (barra) for (const el of document.querySelectorAll(".barra b, .barra small, .barra span")) { const r = el.getBoundingClientRect(); if (r.width && r.height && (r.top < barra.top - 1 || r.bottom > barra.bottom + 1)) out.push({ tipo: "texto fuera de la barra", zona: "barra", txt: el.innerText.slice(0, 40) }); }
  for (const h of document.querySelectorAll("#panelCuerpo .cab h2, .tut-caja h2")) if (vis(h.parentElement) && !h.innerText.trim()) out.push({ tipo: "título vacío", zona: zona(h), txt: location.hash });
  if (document.documentElement.scrollWidth > innerWidth) out.push({ tipo: "desborde horizontal", zona: "página", txt: document.documentElement.scrollWidth + " > " + innerWidth });
  return out;
}"""

def nuevo(b, w, h, lang):
    ctx = b.new_context(viewport={"width": w, "height": h}, locale={"es": "es-UY", "en": "en-US", "pt": "pt-BR", "fr": "fr-FR", "zh": "zh-CN"}[lang], timezone_id="America/Montevideo",
                        has_touch=w < 900 or h < 600, is_mobile=w < 900 or h < 600)
    ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
    ctx.add_init_script("try{localStorage.setItem('dmvd:tutorial','\"visto\"');localStorage.setItem('dmvd:capas',JSON.stringify({v:2,seg:true,paradas:false,serv:{comisaria:true,hospital:true,cajero:true}}));localStorage.setItem('dmvd:idioma',JSON.stringify(%r));%s}catch(e){}" % (lang, "localStorage.setItem('dmvd:tema','\"oscuro\"');" if "--oscuro" in sys.argv else ""))
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    return ctx, pg, errs

problemas = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for (w, h, disp, langs) in [(360, 740, "celular", ["es", "en", "pt", "fr", "zh"]), (768, 1024, "tablet", ["es"]),
                                (844, 390, "apaisado", ["es", "en"]), (1280, 820, "escritorio", ["es", "en", "pt", "fr", "zh"])]:
        for lang in langs:
            ctx, pg, errs = nuevo(b, w, h, lang)
            pg.goto(URL); pg.wait_for_selector(".tarjeta, .atajos-fila", timeout=30000); pg.wait_for_timeout(700)
            for v in VISTAS:
                pg.evaluate("h => { location.hash = h || '#'; }", v); pg.wait_for_timeout(450)
                if w < 900 and h >= 600: pg.evaluate("() => { document.documentElement.style.setProperty('--panel-alto', (innerHeight - 170) + 'px'); document.documentElement.classList.add('panel-alto'); }"); pg.wait_for_timeout(150)
                for x in pg.evaluate(JS): problemas.append({**x, "vista": v or "inicio", "disp": disp, "lang": lang})
                # recorrer el panel hacia abajo para revisar lo que no se ve
                alto = pg.evaluate("() => document.querySelector('#panelCuerpo').scrollHeight")
                for y in range(600, min(alto, 6000), 500):
                    pg.evaluate("y => document.querySelector('#panelCuerpo').scrollTop = y", y); pg.wait_for_timeout(60)
                    for x in pg.evaluate(JS):
                        if x["zona"] == "panel": problemas.append({**x, "vista": v or "inicio", "disp": disp, "lang": lang})
            # menú, idiomas y capas
            pg.evaluate("() => { location.hash = '#'; }"); pg.wait_for_timeout(300)
            pg.evaluate("() => { document.documentElement.style.setProperty('--panel-alto', Math.round(innerHeight * 0.46) + 'px'); document.documentElement.classList.remove('panel-alto'); }"); pg.wait_for_timeout(200)
            for x in pg.evaluate(JS): problemas.append({**x, "vista": "inicio-medio", "disp": disp, "lang": lang})
            pg.locator("#btnMenu").click(); pg.wait_for_timeout(300)
            for x in pg.evaluate(JS): problemas.append({**x, "vista": "menú", "disp": disp, "lang": lang})
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
            pg.locator("#btnCapas").click(); pg.wait_for_timeout(300)
            for x in pg.evaluate(JS): problemas.append({**x, "vista": "capas", "disp": disp, "lang": lang})
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
            # tutorial: cada paso
            pg.locator("#btnMenu").click(); pg.wait_for_timeout(200); pg.locator('#menu [data-accion="tutorial"]').click(); pg.wait_for_selector(".tut-caja")
            for k in range(pg.locator('.tut-punto').count()):
                pg.locator(f'.tut-punto[data-i="{k}"]').click(); pg.wait_for_timeout(300)
                for y in (0, 400):
                    pg.evaluate("y => document.querySelector('#tutCuerpo').scrollTop = y", y); pg.wait_for_timeout(80)
                    for x in pg.evaluate(JS):
                        if x["zona"] == "tutorial": problemas.append({**x, "vista": f"tutorial {k + 1}", "disp": disp, "lang": lang})
            pg.keyboard.press("Escape")
            problemas += [{"tipo": "error de consola", "txt": e[:100], "vista": "-", "disp": disp, "lang": lang, "zona": "-"} for e in errs]
            ctx.close()
    b.close()

# resumen sin repetidos
uniq = {}
for x in problemas:
    k = (x["tipo"], x.get("zona"), x.get("txt", x.get("el", ""))[:40])
    uniq.setdefault(k, {**x, "veces": 0, "donde": set()}); uniq[k]["veces"] += 1; uniq[k]["donde"].add(f'{x["disp"]}/{x["lang"]}/{x["vista"]}')
por_tipo = collections.Counter(k[0] for k in uniq)
print("PROBLEMAS DISTINTOS:", dict(por_tipo), "· total de apariciones:", len(problemas))
for k, x in sorted(uniq.items(), key=lambda kv: (kv[0][0], -kv[1]["veces"])):
    extra = {kk: x[kk] for kk in ("tam", "cr") if kk in x}
    print(f'- [{x["tipo"]}] {x.get("zona")}: {x.get("txt", x.get("el", ""))!r} {extra or ""} ×{x["veces"]} · {sorted(x["donde"])[:3]}')
if "--json" in sys.argv:
    json.dump([{**x, "donde": sorted(x["donde"])} for x in uniq.values()], open(sys.argv[sys.argv.index("--json") + 1], "w"), ensure_ascii=False, indent=1)
sys.exit(1 if uniq else 0)
