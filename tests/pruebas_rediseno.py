"""Pruebas del rediseño centrado en el mapa (diciembre 2026).

Cubre: cuánto ocupa el mapa en pantallas chicas, vista horizontal, el aviso por zona (en lugar del mapa de calor),
la sección Transporte, francés y chino, el modo nocturno sin colores neón y que la guía no interrumpa.
Uso: python3 tests/pruebas_rediseno.py http://127.0.0.1:8790/
"""
import re, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1].rstrip("/") + "/?prueba"
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x and not c else ""))

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c63f8ffff3f0005fe02fea7d6a4b30000000049454e44ae426082")

def nueva(b, w=390, h=844, lang="es", geo=None, tutorial=True, tema=None, **kw):
    op = dict(viewport={"width": w, "height": h}, locale={"es": "es-UY", "en": "en-US", "fr": "fr-FR", "zh": "zh-CN"}[lang], timezone_id="America/Montevideo",
              has_touch=w < 900 or h < 600, is_mobile=w < 900 or h < 600, **kw)
    if geo: op.update(geolocation={"latitude": geo[0], "longitude": geo[1]}, permissions=["geolocation"])
    ctx = b.new_context(**op)
    ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
    pre = ""
    if tutorial: pre += "localStorage.setItem('dmvd:tutorial','\"visto\"');"
    if tema: pre += "localStorage.setItem('dmvd:tema','\"%s\"');" % tema
    if pre: ctx.add_init_script("try{" + pre + "}catch(e){}")
    pg = ctx.new_page(); err = []
    pg.on("pageerror", lambda e: err.append(str(e))); pg.on("console", lambda m: err.append(m.text) if m.type == "error" else None)
    return ctx, pg, err

def area_mapa(pg):
    """Parte de la pantalla donde se ve el mapa sin nada encima (muestreo en una grilla)."""
    return pg.evaluate("""() => { let libre = 0, n = 0;
      for (let y = 4; y < innerHeight; y += 12) for (let x = 4; x < innerWidth; x += 12) { n++;
        const e = document.elementFromPoint(x, y); if (e && e.closest('#mapa') && !e.closest('.leaflet-control-container, .leaflet-marker-pane')) libre++; }
      return libre / n; }""")

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---------- el mapa es el protagonista ----------
    for (w, h, minimo) in [(320, 568, .58), (360, 640, .61), (390, 844, .72), (768, 1024, .74), (1366, 768, .60)]:
        ctx, pg, err = nueva(b, w, h); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(900)
        a = area_mapa(pg)
        ok(f"{w}×{h}: el mapa se ve en al menos {round(minimo * 100)} % de la pantalla", a >= minimo, round(a, 2))
        ok(f"{w}×{h}: nada se sale de la pantalla", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth && document.documentElement.scrollHeight <= innerHeight + 1"))
        ok(f"{w}×{h}: sin errores de consola", not err, err[:2]); ctx.close()

    ctx, pg, err = nueva(b, 390, 844); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(600)
    ok("arriba solo buscador (con menú adentro), categorías y capas", pg.locator(".buscador #btnMenu").is_visible() and pg.locator("#btnCapas").is_visible() and pg.locator(".barra").count() == 0)
    ok("el panel arranca bajo (solo los accesos rápidos)", pg.locator("#panel").bounding_box()["height"] <= 130)
    ok("al empezar no se ve nada de denuncias ni rapiñas", not re.search(r"rapiñ|denuncia", pg.locator("body").inner_text(), re.I) or not pg.locator("#leyendaSeg").is_visible())
    ok("el mapa de denuncias arranca apagado", pg.evaluate("() => !document.querySelector('#chkSeg')?.checked"))
    pg.locator("#btnCapas").click(); pg.wait_for_timeout(300)
    ok("el mapa de denuncias está al final de capas, como opcional", "opcional" in pg.locator("#panelCapas").inner_text().lower())
    pg.keyboard.press("Escape"); ctx.close()

    # ---------- vista horizontal y cambio de orientación ----------
    ctx, pg, err = nueva(b, 844, 390); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(700)
    caja = pg.locator("#panel").bounding_box()
    ok("celular girado: panel flotante al costado (no tapa el mapa desde abajo)", caja["x"] < 20 and caja["width"] < 844 * 0.5, caja)
    ok("celular girado: buscador y botón de ubicación visibles", pg.locator(".buscador input").is_visible() and pg.locator("#btnUbic").is_visible())
    ok("celular girado: el mapa ocupa la mayor parte", area_mapa(pg) >= .5, round(area_mapa(pg), 2))
    pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(700)
    caja = pg.locator("#panel").bounding_box()
    ok("al volver a vertical, el panel vuelve abajo y el mapa se reacomoda", caja["y"] > 600 and abs(pg.locator("#mapa").bounding_box()["width"] - 390) < 2, caja)
    ok("sin errores al girar", not err, err[:2]); ctx.close()

    # ---------- aviso por zona (en lugar del mapa de calor) ----------
    ctx, pg, err = nueva(b, geo=(-34.9058, -56.1913)); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(500)
    ok("no avisa nada sin que la persona active su ubicación", pg.locator("#avisoZona").is_hidden())
    pg.locator("#btnUbic").click(); pg.wait_for_timeout(400)
    ok("el botón de ubicación primero explica y pide permiso", pg.locator('#panelCuerpo [data-accion="ubicacion"]').is_visible())
    pg.locator('#panelCuerpo [data-accion="ubicacion"]').click(); pg.wait_for_selector("#avisoZona:not([hidden])", timeout=8000)
    txt = pg.locator("#avisoZona").inner_text()
    ok("en el Centro avisa con precaución y un porcentaje", "precaución" in txt.lower() and re.search(r"\d+\s*%", txt) and "Centro" in txt, txt[:160])
    ok("el aviso no muestra rojo ni manchas: solo el mensaje", pg.locator(".capa-calor, .seg-celda").count() == 0 or not pg.evaluate("() => document.querySelector('#chkSeg')?.checked"))
    pg.locator('#avisoZona [data-accion="cerrarZona"]').click(); pg.wait_for_timeout(200)
    ok("se cierra con «Entendido»", pg.locator("#avisoZona").is_hidden())
    ctx.set_geolocation({"latitude": -34.9062, "longitude": -56.1900}); pg.wait_for_timeout(1500)
    ok("no repite el aviso en el mismo barrio", pg.locator("#avisoZona").is_hidden())
    ok("sin errores", not err, err[:2]); ctx.close()

    ctx, pg, err = nueva(b, geo=(-34.8870, -56.0560)); pg.goto(URL); pg.wait_for_selector(".atajos-fila")
    pg.locator("#btnUbic").click(); pg.wait_for_timeout(400); pg.locator('#panelCuerpo [data-accion="ubicacion"]').click(); pg.wait_for_timeout(2500)
    ok("en Carrasco (por debajo del umbral) no avisa", pg.locator("#avisoZona").is_hidden())
    ok("el cálculo da el barrio correcto", pg.evaluate("() => window.__dmvd.barrioEn([-34.8870, -56.0560])?.nombre || ''").lower().startswith("carrasco"))
    ctx.close()

    # ---------- transporte ----------
    ctx, pg, err = nueva(b); pg.goto(URL + "#transporte"); pg.wait_for_timeout(1500)
    c = pg.locator("#panelCuerpo")
    ok("transporte: botón de Uber con enlace oficial", c.locator('a[href^="https://m.uber.com/ul/"]').count() >= 1)
    ok("transporte: botón de Cabify", c.locator('a[href^="https://cabify.com/"]').count() >= 1)
    ok("transporte: llamar a Radio Taxi 141", c.locator('a[href="tel:141"]').count() == 1)
    ok("transporte: apps de taxi y Cómo Ir de la Intendencia", c.locator('a[href*="apps.apple.com"]').count() >= 2 and c.locator('a[href^="https://m.montevideo.gub.uy/comoir"]').count() == 1)
    ok("transporte: lista lugares para alquilar autos y bicis", c.locator("[data-lugar]").count() >= 5)
    ok("transporte: los enlaces externos abren aparte y sin pasar datos", all((a.get_attribute("rel") or "").find("noopener") >= 0 for a in c.locator('a[target="_blank"]').all()))
    ok("transporte: dice de dónde salen los datos", "OpenStreetMap" in c.inner_text())
    s = pg.evaluate("() => { const i = document.querySelector('.buscador input'); i.value = 'uber'; i.dispatchEvent(new Event('input', { bubbles: true })); return 1; }"); pg.wait_for_timeout(500)
    ok("buscar «uber» lleva a Transporte", "Transporte" in pg.locator("#sugerencias").inner_text())
    def sug(q):
        pg.evaluate("q => { const i = document.querySelector('.buscador input'); i.value = q; i.dispatchEvent(new Event('input', { bubbles: true })); }", q); pg.wait_for_timeout(500)
        return pg.locator("#sugerencias").inner_text()
    ok("buscar «taxi» no trae palabras que solo lo contienen («Sintaxis»)", "Sintaxis" not in sug("taxi"))
    pg.wait_for_function("() => window.__dmvd.S.lugares.some((p) => p.sub === 'cajero')", timeout=15000)
    ok("los cajeros en el buscador dicen el barrio (no una lista de nombres iguales)", " · " in sug("cajero"))
    pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(400)
    ok("acceso rápido a Transporte en el inicio", pg.locator('.atajo-r[data-ir="transporte"]').is_visible())
    ok("sin errores", not err, err[:2]); ctx.close()

    # ---------- francés y chino ----------
    for lang, palabra in [("fr", "Chercher"), ("zh", "搜索")]:
        ctx, pg, err = nueva(b, lang=lang); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(500)
        ok(f"{lang}: toma el idioma del navegador", pg.evaluate("() => document.documentElement.lang").startswith(lang))
        ok(f"{lang}: el buscador está traducido", palabra in (pg.locator(".buscador input").get_attribute("placeholder") or ""), pg.locator(".buscador input").get_attribute("placeholder"))
        pg.goto(URL + "#transporte"); pg.wait_for_timeout(800)
        ok(f"{lang}: la sección Transporte está traducida (sin textos en español)", "Llamar" not in pg.locator("#panelCuerpo").inner_text())
        if lang == "zh":
            pg.evaluate("q => { const i = document.querySelector('.buscador input'); i.value = q; i.dispatchEvent(new Event('input', { bubbles: true })); }", "海滩"); pg.wait_for_timeout(600)
            ok("zh: buscar «海滩» (playa) encuentra playas", "Playa" in pg.locator("#sugerencias").inner_text() or "海滩" in pg.locator("#sugerencias li").first.inner_text())
        ok(f"{lang}: sin errores", not err, err[:2]); ctx.close()
    ctx, pg, err = nueva(b, lang="es"); ctx.add_init_script("Object.defineProperty(navigator, 'languages', { get: () => ['de-DE', 'de'] }); Object.defineProperty(navigator, 'language', { get: () => 'de-DE' });")
    pg.goto(URL); pg.wait_for_selector(".atajos-fila")
    ok("un idioma que no está (alemán) abre en inglés", pg.evaluate("() => document.documentElement.lang") == "en"); ctx.close()

    # ---------- modo nocturno sin neón ----------
    ctx, pg, err = nueva(b, tema="oscuro"); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(500)
    sat = pg.evaluate("""() => { const sat = (c) => { const m = c.match(/\\d+(\\.\\d+)?/g).map(Number); const [r, g, b] = m; const mx = Math.max(r, g, b), mn = Math.min(r, g, b); return mx ? (mx - mn) / mx : 0; };
      return Math.max(...[...document.querySelectorAll('body, .buscador input, .atajo-r .tx, .chip, #panelCuerpo')].map((e) => sat(getComputedStyle(e).color))); }""")
    ok("nocturno: letras de color apagado (nada saturado tipo neón)", sat < .25, round(sat, 2))
    ok("nocturno: fondo bien oscuro", pg.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(15, 17, 19)")
    ctx.close()

    # ---------- guía de bienvenida: no interrumpe ----------
    ctx, pg, err = nueva(b, tutorial=False); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(2500)
    ok("guía: aparece sola si la persona no tocó nada", pg.locator(".tut-caja").is_visible())
    ok("guía: tiene 3 pasos cortos", pg.locator(".tut-punto").count() == 3)
    ctx.close()
    ctx, pg, err = nueva(b, tutorial=False); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.locator(".buscador input").click(); pg.keyboard.type("museo"); pg.wait_for_timeout(2500)
    ok("guía: si la persona ya empezó a usar la app, no la interrumpe", pg.locator(".tut-caja").count() == 0 or not pg.locator(".tut-caja").is_visible())
    ctx.close()

    # ---------- fila de categorías fija y accesos del inicio ----------
    for (w, h) in [(320, 568), (390, 844), (768, 1024), (844, 390), (1280, 800)]:
        ctx, pg, err = nueva(b, w, h); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(600)
        v = pg.evaluate("() => { const e = document.querySelector('#chips'); e.scrollTop = 60; const s = getComputedStyle(e); return [e.scrollTop, s.overflowY, s.touchAction, e.scrollHeight - e.clientHeight]; }")
        ok(f"{w}×{h}: las categorías no se mueven hacia arriba ni abajo, solo de costado", v == [0, "hidden", "pan-x", 0], v)
        cajas = [c.bounding_box() for c in pg.locator(".atajo-r").all()]
        ok(f"{w}×{h}: el inicio tiene 4 accesos, todos a la vista sin deslizar", len(cajas) == 4 and all(c["x"] >= 0 and c["x"] + c["width"] <= w + 1 for c in cajas) and pg.evaluate("() => { const e = document.querySelector('.atajos-fila'); return e.scrollWidth <= e.clientWidth + 1; }"), cajas)
        if w < 700:
            ok(f"{w}×{h}: se deslizan de izquierda a derecha", pg.evaluate("() => { const e = document.querySelector('#chips'); e.scrollLeft = 120; return e.scrollLeft; }") == 120)
            y0 = pg.locator("#chips .chip").nth(3).bounding_box(); pg.locator("#chips .chip").nth(3).click(); pg.wait_for_timeout(300); y1 = pg.locator("#chips .chip").nth(3).bounding_box()
            ok(f"{w}×{h}: al tocar una categoría la fila no salta", abs(y0["x"] - y1["x"]) < 1 and abs(y0["y"] - y1["y"]) < 1, (y0, y1))
        ctx.close()
    ctx, pg, err = nueva(b); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(500)
    pg.locator("#btnMenu").click(); pg.wait_for_timeout(400)
    ok("el resto de las funciones está en el menú, en dos grupos", pg.locator("#menu .menu-tit").count() == 2 and all(pg.locator(f'#menu a[href="#{x}"]').count() == 1 for x in
       ["ahora", "recorridos", "barrios", "playas", "actividades", "lluvia", "traductor", "moneda", "info", "beneficios", "accesibilidad", "seguridad", "transporte", "crucero", "ayuda"]))
    pg.locator('#menu a[href="#ahora"]').click(); pg.wait_for_timeout(700)
    ok("«¿Qué hago ahora?» se abre desde el menú", pg.evaluate("() => window.__dmvd.S.vista.v") == "ahora"); ctx.close()

    # ---------- consumo: GPS que se apaga solo, fotos diferidas y datos comprimibles ----------
    ctx, pg, err = nueva(b, geo=(-34.9058, -56.1913))
    ctx.add_init_script("""(() => { const g = Geolocation.prototype, w = g.watchPosition, c = g.clearWatch; window.__gps = { activos: 0, preciso: null };
      g.watchPosition = function (a, b, o) { window.__gps.activos++; window.__gps.preciso = !!(o && o.enableHighAccuracy); return w.call(this, a, b, o); };
      g.clearWatch = function (i) { window.__gps.activos--; return c.call(this, i); }; })()""")
    fotos = []; pedidos = []; pg.on("request", lambda r: (fotos if "/img/l/" in r.url else pedidos).append(r.url))
    pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(1500)
    ok("al abrir no se baja ninguna foto (el panel está abajo)", not fotos, fotos[:3])
    ok("los límites de barrios se piden en .json (se comprime)", any(u.endswith("/data/barrios.json") for u in pedidos) and not any("barrios.geojson" in u for u in pedidos))
    ok("sin ubicación activada el GPS no se usa", pg.evaluate("() => window.__gps.activos") == 0)
    pg.locator("#btnUbic").click(); pg.wait_for_timeout(400); pg.locator('#panelCuerpo [data-accion="ubicacion"]').click(); pg.wait_for_timeout(1500)
    ok("con ubicación activada, el seguimiento es en modo económico", pg.evaluate("() => [window.__gps.activos, window.__gps.preciso]") == [1, False])
    tapar = "(v) => { Object.defineProperty(document, 'hidden', { configurable: true, get: () => v }); document.dispatchEvent(new Event('visibilitychange')); }"
    pg.evaluate(tapar, True); ok("con la pantalla apagada o en otra app el GPS se detiene", pg.evaluate("() => window.__gps.activos") == 0)
    pg.evaluate(tapar, False); ok("al volver, sigue solo", pg.evaluate("() => window.__gps.activos") == 1)
    ok("sin errores", not err, err[:2]); ctx.close()

    # ---------- celular girado: nada tapa a nada, con el panel abierto o plegado ----------
    CRUCES = """() => { const q = ['.buscador', '#chips', '#panel', '#pistaZoom', '#btnCapas', '#btnUbic', '.leaflet-control-attribution'].map((s) => [s, document.querySelector(s)]).filter(([, e]) => e && !e.hidden).map(([s, e]) => [s, e.getBoundingClientRect()]);
      const o = []; for (let i = 0; i < q.length; i++) for (let j = i + 1; j < q.length; j++) { const a = q[i][1], b = q[j][1]; if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1) o.push(q[i][0] + ' x ' + q[j][0]); } return o; }"""
    for borde in (0, 47):   # 47 px: el borde de la cámara del iPhone
        ctx, pg, err = nueva(b, 844, 280)
        ctx.new_cdp_session(pg).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"top": 0, "left": borde, "bottom": 21 if borde else 0, "right": borde}})
        pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(700)
        ok(f"girado (borde {borde}): panel abierto, el aviso de acercar se ve y nada se superpone", pg.locator("#pistaZoom").is_visible() and not pg.evaluate(CRUCES), pg.evaluate(CRUCES))
        pg.locator("#btnPanel").click(); pg.wait_for_timeout(500)
        ok(f"girado (borde {borde}): panel plegado, el aviso de acercar se ve y nada se superpone", pg.locator("#pistaZoom").is_visible() and not pg.evaluate(CRUCES), pg.evaluate(CRUCES))
        ok(f"girado (borde {borde}): plegado queda solo un botón chico", pg.locator("#panel").bounding_box()["width"] <= 60)
        ok(f"girado (borde {borde}): sin errores", not err, err[:2]); ctx.close()
    ctx, pg, err = nueva(b, 390, 664); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(700)
    f = pg.evaluate("() => { const f = document.querySelector('#btnPanel svg').getBoundingClientRect(), p = document.querySelector('#panel').getBoundingClientRect(), a = document.querySelector('.atajos-fila').getBoundingClientRect(); return [f.top - p.top, a.top - f.bottom, p.right - f.right]; }")
    ok("la flechita del panel está separada del borde, de la derecha y de los accesos", f[0] >= 4 and f[1] >= 0 and f[2] >= 8, f)
    pg.set_viewport_size({"width": 844, "height": 280}); pg.wait_for_timeout(800)
    d = pg.evaluate("() => { const c = window.__dmvd.mapa.latLngToContainerPoint([-34.905, -56.18]), l = document.querySelector('.buscador').getBoundingClientRect().right; return [c.x, l]; }")
    ok("al girar, la ciudad queda en la parte libre del mapa y no atrás de los controles", d[1] + 100 < d[0] < 800, d); ctx.close()

    # ---------- puntos de interés chicos ----------
    ctx, pg, err = nueva(b); pg.goto(URL); pg.wait_for_selector(".atajos-fila"); pg.wait_for_timeout(500)
    pg.evaluate("() => window.__dmvd.mapa.setView([-34.906, -56.199], 15, { animate: false })"); pg.wait_for_timeout(900)
    tam = pg.evaluate("() => Math.max(...[...document.querySelectorAll('.pdi:not(.dest)')].map((e) => e.getBoundingClientRect().width))")
    ok("los puntos del mapa son chicos (≤ 22 px) para no tapar la pantalla", 0 < tam <= 22, tam)
    ok("los nombres aparecen recién con mucho zoom", pg.locator(".pdi-nom:visible").count() == 0)
    ctx.close()
    b.close()

print(f"\nRESULTADO: {sum(RES)}/{len(RES)} pruebas OK")
sys.exit(0 if all(RES) else 1)
