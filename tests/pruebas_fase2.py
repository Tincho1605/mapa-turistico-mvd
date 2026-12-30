"""Pruebas de la segunda fase (fichas, mapa por zoom, cercanía, «ahora», paradas, capas, fotos y datos).
Uso: python3 tests/servir.py app 8790 &   y luego   python3 tests/pruebas_fase2.py http://127.0.0.1:8790/"""
import json, os, re, sys, math, collections
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/"
APP = os.path.join(os.path.dirname(__file__), "..", "app")
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))
PNG = open(os.path.join(APP, "img", "icono-192.png"), "rb").read()
CENTRO = {"latitude": -34.9065, "longitude": -56.1998}

def dist(a, b):
    R = 6371000; p = math.pi / 180
    h = math.sin((b[0] - a[0]) * p / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

# ---------- datos ----------
D = json.load(open(os.path.join(APP, "data", "lugares.json"))); L = D["lugares"]
P = json.load(open(os.path.join(APP, "data", "paradas.json")))
R = json.load(open(os.path.join(APP, "data", "recorridos.json")))["recorridos"]
moj = re.compile(r"[\x80-\x9f]|Ã.|Â")
ok("datos: sin caracteres rotos (ñ, tildes) en lugares", not [p["nombre"] for p in L if moj.search(json.dumps(p, ensure_ascii=False))])
ok("datos: sin caracteres rotos en paradas", not [s for s in P["paradas"] if moj.search(s["calle"] + s["esq"])])
ok("datos: cada lugar tiene fuente, enlace de origen y fecha de consulta", all(p.get("fuente") and p.get("verificado") and p.get("validacion") for p in L)
   and sum(1 for p in L if p.get("url_ref")) == len(L))
ok("datos: cada fuente tiene fecha de versión", all(p["fuente"] in D["meta"]["fuentes_fecha"] for p in L),
   {p["fuente"] for p in L if p["fuente"] not in D["meta"]["fuentes_fecha"]})
ok("datos: las webs son absolutas (http/https)", all(re.match(r"https?://[^/]+\.[^/]+", p["web"]) for p in L if p.get("web")))
fotos = [p["foto"] for p in L if p.get("foto")]
ok("fotos: todas existen en el sitio", all(os.path.exists(os.path.join(APP, f["src"])) for f in fotos))
ok("fotos: ningún archivo de Commons repetido en dos lugares", max(collections.Counter(f.get("archivo") or f["src"] for f in fotos).values()) == 1)
ok("fotos: todas con autor, licencia y página de origen", all(f.get("autor") and f.get("licencia") and f.get("pagina") for f in fotos))
ok("fotos: no hay imágenes sin uso en img/l", set(os.listdir(os.path.join(APP, "img", "l"))) == {os.path.basename(f["src"]) for f in fotos})
ok("contexto: cada texto de Wikipedia tiene enlace al artículo", all(c.get("url", "").startswith("https://") and len(c["texto"]) > 40 for p in L for c in (p.get("contexto") or {}).values()))
portadas = [r.get("portada") for r in R]
por_id = {p["id"]: p for p in L}
ok("recorridos: portada propia, distinta en cada uno, con foto y parte del recorrido",
   len(set(portadas)) == len(R) and all(r["portada"] in r["lugares"] for r in R) and sum(1 for x in portadas if por_id.get(x, {}).get("foto")) >= len(R) - 1,
   [x for x in portadas if not por_id.get(x, {}).get("foto")])

def nueva(b, **kw):
    ctx = b.new_context(locale="es-UY", timezone_id="America/Montevideo", **kw)
    # estas pruebas son de antes del tutorial y de la capa de Denuncias activada al inicio: se simula a alguien que ya vio la guía y la apagó
    ctx.add_init_script("try{if(!localStorage.getItem('dmvd:tutorial'))localStorage.setItem('dmvd:tutorial',JSON.stringify('visto'));if(!localStorage.getItem('dmvd:capas'))localStorage.setItem('dmvd:capas',JSON.stringify({v:1,seg:false,paradas:false,serv:{}}))}catch(e){}")
    ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    return ctx, pg, errs

with sync_playwright() as pw:
    b = pw.chromium.launch(); todos_err = []

    # ---------- fichas: ningún enlace apunta a la propia app ----------
    ctx, pg, e = nueva(b, viewport={"width": 390, "height": 844}); todos_err.append(e)
    pg.goto(URL); pg.wait_for_selector(".tarjeta")
    malos, sin_web_ok, vacios = [], 0, 0
    sin_web = [p for p in L if not p.get("web")]
    for p in L:
        pg.evaluate("h => { location.hash = h }", "#l=" + p["id"])
        pg.wait_for_function("id => location.hash.includes(id) && document.querySelector('#panelCuerpo .fuente')", arg=p["id"])
        r = pg.evaluate("""() => { const c = document.querySelector('#panelCuerpo');
            return { links: [...c.querySelectorAll('a[href]')].filter(a => !a.getAttribute('href').startsWith('#') && new URL(a.href).origin === location.origin).map(a => a.getAttribute('href')),
                     txt: c.innerText, sin: [...c.querySelectorAll('.dato .sin')].length } }""")
        malos += r["links"]
        if not p.get("web") and "Sin sitio web oficial confirmado" in r["txt"]: sin_web_ok += 1
        if "Sin información confirmada" in r["txt"]: vacios += 1
    ok(f"fichas ({len(L)}): ningún enlace muestra el dominio de la app como web oficial", not malos, malos[:3])
    ok("fichas sin web dicen «Sin sitio web oficial confirmado»", sin_web_ok == len(sin_web), f"{sin_web_ok}/{len(sin_web)}")
    ok("fichas: no quedan campos vacíos de relleno («Sin información confirmada»)", vacios == 0, vacios)

    # ficha sin foto: diseño de reserva, no una foto ajena
    sf = next(p for p in L if not p.get("foto") and p["cat"] == "gastronomia")
    pg.evaluate("h => { location.hash = h }", "#l=" + sf["id"]); pg.wait_for_timeout(500)
    ok("ficha sin foto: diseño de reserva con la categoría, sin imagen", pg.locator("#panelCuerpo .foto-reserva").count() == 1 and pg.locator("#panelCuerpo figure.foto").count() == 0)
    # ficha con contexto de Wikipedia
    cx = next((p for p in L if p.get("contexto", {}).get("es") and not p.get("porque")), None)
    if cx:
        pg.evaluate("h => { location.hash = h }", "#l=" + cx["id"]); pg.wait_for_timeout(500)
        t = pg.locator("#panelCuerpo").inner_text()
        ok("ficha: «Historia y contexto» con fuente Wikipedia y enlace", "HISTORIA Y CONTEXTO" in t.upper() and "Wikipedia" in t and pg.locator('.contexto a[href*="wikipedia.org"]').count() == 1)
    # dato oficial vs colaborativo
    of = next(p for p in L if p["validacion"] == "oficial"); co = next(p for p in L if p["validacion"] == "colaborativa")
    pg.evaluate("h => { location.hash = h }", "#l=" + of["id"]); pg.wait_for_timeout(400); t1 = pg.locator("#panelCuerpo .fuente").inner_text()
    pg.evaluate("h => { location.hash = h }", "#l=" + co["id"]); pg.wait_for_timeout(400); t2 = pg.locator("#panelCuerpo .fuente").inner_text()
    ok("ficha: distingue dato oficial de colaborativo y muestra fecha de la fuente", "fuente oficial" in t1 and "sin confirmación oficial" in t2 and "versión de la fuente" in t1 + t2)
    ctx.close()

    # ---------- mapa: agrupación según zoom ----------
    ctx, pg, e = nueva(b, viewport={"width": 1280, "height": 860}); todos_err.append(e)
    pg.goto(URL + "?prueba"); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(800)
    def zoom(z):
        pg.evaluate("z => window.__dmvd.mapa.setView([-34.905, -56.19], z, { animate: false })", z); pg.wait_for_timeout(900)
    # (desde diciembre de 2026 no hay grupos con números: los lugares aparecen según el zoom; ver pruebas_mapa_lugares.py)
    zoom(13)   # diciembre 2026: el mapa queda limpio hasta el zoom 13 (marcadores más chicos, aparecen con más zoom)
    ok("zoom alejado (13): mapa limpio, sin iconos ni grupos", pg.locator("#mapa .pdi-mk").count() == 0 and pg.locator("#mapa .cluster").count() == 0)
    zoom(14); n14 = pg.locator("#mapa .pdi-mk").count()
    ok("zoom intermedio (14): iconos individuales, sin grupos con números", n14 > 0 and pg.locator("#mapa .cluster").count() == 0, n14)
    zoom(17); n17 = pg.locator("#mapa .pdi-mk.nom-der, #mapa .pdi-mk.nom-izq").count()
    ok("zoom cercano (17): lugares individuales con nombre donde hay espacio", n17 > 0 and pg.locator("#mapa .cluster").count() == 0, n17)
    t0 = pg.evaluate("() => { const t = performance.now(); window.__dmvd.mapa.setView([-34.905, -56.19], 13, { animate: false }); return performance.now() - t; }")
    ok("velocidad: redibujar el mapa al cambiar de zoom tarda menos de 300 ms", t0 < 300, f"{t0:.0f} ms")
    pg.locator("#btnCapas").click(); pg.wait_for_timeout(200)
    ok("panel de capas explica cómo leer el mapa", "Cómo leer el mapa" in pg.locator("#panelCapas").inner_text() and pg.locator("#panelCapas .pdi").count() == 2 and "aparecen más lugares" in pg.locator("#panelCapas").inner_text())
    pg.keyboard.press("Escape")
    # carruseles: sin barra visible y con flechas en escritorio
    pg.evaluate("() => { location.hash = '' }"); pg.locator("#btnMenu").click(); pg.locator("#btnInicio").click(); pg.wait_for_timeout(600)   # «inicio» está en el menú
    barras = pg.evaluate("() => [...document.querySelectorAll('.carrusel')].map(c => c.offsetHeight - c.clientHeight)")
    ok("carruseles sin barra de desplazamiento visible", barras and max(barras) == 0, barras)
    antes = pg.evaluate("() => document.querySelector('.carrusel').scrollLeft")
    pg.locator(".carr-btn.der").first.click(); pg.wait_for_timeout(700)
    ok("carruseles: flecha «siguiente» desplaza en escritorio", pg.evaluate("() => document.querySelector('.carrusel').scrollLeft") > antes)
    # leyenda solo con la capa activa. (Con estas pruebas se arranca con la capa apagada, ver add_init_script;
    # la configuración real de la primera visita —Denuncias encendida— se prueba en pruebas_tutorial_capas.py.)
    ok("capa de seguridad apagada (preferencia guardada) y sin leyenda", not pg.locator("#chkSeg").is_checked() and pg.locator("#leyendaSeg").is_hidden())
    pg.locator("#btnCapas").click(); pg.locator("#chkSeg").check(); pg.wait_for_timeout(500)
    ok("al activarla aparece la leyenda", pg.locator("#leyendaSeg").is_visible())
    pg.reload(); pg.wait_for_selector(".chip"); pg.wait_for_timeout(1000)
    # fase de revisión visual: las capas elegidas se recuerdan en este dispositivo (antes se apagaba al recargar)
    ok("al recargar se recuerda la capa elegida", pg.locator("#chkSeg").is_checked() and pg.locator("#leyendaSeg").is_visible())
    pg.evaluate("() => localStorage.setItem('dmvd:capas', JSON.stringify({v:1,seg:false,paradas:false,serv:{}}))")
    # recorridos: miniaturas con foto
    pg.goto(URL + "#recorridos"); pg.wait_for_timeout(700)
    srcs = pg.eval_on_selector_all("#panelCuerpo .fila .mini img", "is => is.map(i => i.getAttribute('src'))")
    ok("recorridos: las 8 miniaturas tienen foto y no se repiten", len(srcs) == 8 and len(set(srcs)) == 8, len(set(srcs)))
    ctx.close()

    # ---------- cerca de vos ----------
    ctx, pg, e = nueva(b, viewport={"width": 390, "height": 844}, geolocation=CENTRO, permissions=["geolocation"]); todos_err.append(e)
    pg.goto(URL + "#cerca"); pg.wait_for_selector(".tarjeta, [data-accion=ubicacion]"); pg.wait_for_timeout(500)
    pg.locator('[data-accion="ubicacion"]').first.click(); pg.wait_for_timeout(2000)
    if pg.locator('[data-accion="cerrarZona"]').is_visible(): pg.locator('[data-accion="cerrarZona"]').click(); pg.wait_for_timeout(300)
    pg.locator('[data-vermodo="todo"]').click(); pg.wait_for_timeout(400)   # 30/12/2026: «Cerca» abre en lugares para visitar; lo de antes está en «Todo»
    ds = pg.locator("#panelCuerpo ul.lista").first.locator(".dist").all_inner_texts()
    num = lambda s: float(s.split()[0].replace(",", ".")) * (1000 if "km" in s else 1)
    ok("cerca: ordenado por distancia", ds and [num(x) for x in ds] == sorted(num(x) for x in ds), ds[:5])
    ids = pg.locator("#panelCuerpo ul.lista").first.locator(".fila").evaluate_all("fs => fs.map(f => f.dataset.lugar)")
    rep = [(a, b) for i, a in enumerate(ids) for b in ids[i + 1:] if por_id[a]["nombre"].lower() == por_id[b]["nombre"].lower()
           and dist((por_id[a]["lat"], por_id[a]["lon"]), (por_id[b]["lat"], por_id[b]["lon"])) < 60]
    ok("cerca: sin el mismo lugar repetido (mismo nombre a menos de 60 m)", not rep, rep[:3])
    n_todos = pg.locator("#panelCuerpo ul.lista").first.locator(".fila").count()
    pg.locator('#panelCuerpo [data-cat="cultura"]').click(); pg.wait_for_timeout(500)
    cls = pg.locator("#panelCuerpo ul.lista").first.locator(".fila").evaluate_all("fs => fs.map(f => f.className)")
    ok("cerca: filtro por categoría dentro de la vista", cls and all("c-cultura" in c for c in cls) and len(cls) <= n_todos, len(cls))
    pg.locator('#panelCuerpo [data-corden="relev"]').click(); pg.wait_for_timeout(400)
    ok("cerca: se puede ordenar por destacados y volver a distancia", pg.locator('#panelCuerpo [data-corden="relev"][aria-pressed="true"]').count() == 1)
    pg.locator('#panelCuerpo [data-cat="cultura"]').click(); pg.wait_for_timeout(300)
    pg.wait_for_selector("#paradasCercaVos .fila", timeout=5000)
    pt = pg.locator("#paradasCercaVos").inner_text()
    ok("cerca: paradas de ómnibus cercanas, agrupadas por cruce y con fecha del dato", "paradas en este cruce" in pt and "2023" in pt)
    lineas = pg.locator("#paradasCercaVos .fila b").all_inner_texts()
    ok("paradas: un cruce no aparece dos veces", len(lineas) == len(set(lineas)), lineas)
    ok("360 px: sin desborde horizontal en Cerca de vos", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))

    # ---------- ¿qué puedo hacer cerca de mí ahora? ----------
    pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.locator("#btnMenu").click(); pg.locator('#menu a[href="#ahora"]').click(); pg.wait_for_timeout(1200)   # 22/12/2026: está en el menú
    t = pg.locator("#panelCuerpo").inner_text()
    ok("acceso rápido «¿Qué puedo hacer cerca de mí ahora?» desde el inicio", "¿Qué puedo hacer cerca de mí ahora?" in t and "Hora de tu dispositivo" in t)
    n_comer = pg.locator("#panelCuerpo .lista .fila").count()
    pg.locator('[data-ahora="int"][data-val="cultura"]').click(); pg.wait_for_timeout(400)
    cls = pg.locator("#panelCuerpo .lista .fila").evaluate_all("fs => fs.map(f => f.className)")
    ok("ahora: cambiar el interés cambia los resultados", cls and all("c-cultura" in c for c in cls) and n_comer > 0, (n_comer, len(cls)))
    pg.locator('[data-ahora="int"][data-val="comer"]').click(); pg.wait_for_timeout(300)
    pg.locator('[data-ahora="radio"][data-val="3000"]').click(); pg.wait_for_timeout(300)
    pg.locator('[data-accion="soloAbiertos"]').check(); pg.wait_for_timeout(400)
    est = pg.locator("#panelCuerpo .lista .estado").all_inner_texts(); filas = pg.locator("#panelCuerpo .lista .fila").count()
    ok("ahora: «solo abiertos» deja solo lugares abiertos según su horario", filas == len(est) and all(x == "Abierto ahora" for x in est), (filas, len(est)))
    ok("ahora: avisa de dónde sale el horario", "OpenStreetMap" in pg.locator("#panelCuerpo").inner_text())
    ok("360 px: sin desborde horizontal en «ahora»", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
    ctx.close()

    # «ahora» sin permiso de ubicación: usa Plaza Independencia y lo dice
    ctx, pg, e = nueva(b, viewport={"width": 360, "height": 740}); todos_err.append(e)
    pg.goto(URL + "#ahora"); pg.wait_for_timeout(1500)
    ok("ahora sin ubicación: explora desde Plaza Independencia", pg.locator('[data-ahora="desde"][data-val="centro"][aria-pressed="true"]').count() == 1 and pg.locator("#panelCuerpo .lista .fila").count() > 0)
    for h in ["#ahora", "#l=" + next(p["id"] for p in L if p.get("contexto")), "#recorridos", "#fuentes"]:
        pg.goto(URL + h); pg.wait_for_timeout(700)
    ok("360 px: sin desborde horizontal en ficha, recorridos y fuentes", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
    ok("fuentes: muestra la fecha de cada fuente", "Fecha de cada fuente" in pg.locator("#panelCuerpo").inner_text())
    ctx.close()

    errs = [x for e in todos_err for x in e if "favicon" not in x]
    ok("sin errores de JavaScript", not errs, errs[:3])
    b.close()

fallas = [c for c in RES if not c]
print(f"\nRESULTADO: {len(RES) - len(fallas)}/{len(RES)} pruebas OK")
sys.exit(1 if fallas else 0)
