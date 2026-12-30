"""Pruebas funcionales y de seguridad del frontend (Playwright).
Uso: python3 tests/servir.py app 8790 &   y luego   python3 tests/pruebas_funcionales.py http://127.0.0.1:8790/ capturas/
Las imágenes del mapa y el motor de rutas se simulan para no depender de servicios externos."""
import sys, json, base64, re, os
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/"
CAP = sys.argv[2] if len(sys.argv) > 2 else "capturas"
os.makedirs(CAP, exist_ok=True)
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII=")
RES = []
def ok(nombre, cond, extra=""):
    RES.append((nombre, bool(cond))); print(("OK   " if cond else "FALLA") + " " + nombre + (" · " + str(extra) if extra else ""))

def ruta_falsa(route):
    coords = route.request.url.split("/route/v1/")[1].split("/", 1)[1].split("?")[0].split(";")
    pts = [list(map(float, c.split(","))) for c in coords]
    legs = [{"distance": 500.0, "duration": 360.0} for _ in pts[1:]]
    route.fulfill(json={"code": "Ok", "routes": [{"distance": 500.0 * len(legs), "duration": 360.0 * len(legs), "legs": legs, "geometry": {"type": "LineString", "coordinates": pts}}]})

def nueva(b, **kw):
    opts = dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, locale="es-UY", device_scale_factor=2); opts.update(kw)
    ctx = b.new_context(**opts)
    # estas pruebas son de antes del tutorial y de la capa de Denuncias activada al inicio: se simula a alguien que ya vio la guía y la apagó
    ctx.add_init_script("try{if(!localStorage.getItem('dmvd:tutorial'))localStorage.setItem('dmvd:tutorial',JSON.stringify('visto'));if(!localStorage.getItem('dmvd:capas'))localStorage.setItem('dmvd:capas',JSON.stringify({v:1,seg:false,paradas:false,serv:{}}))}catch(e){}")
    pg = ctx.new_page(); err = []
    pg.on("console", lambda m: m.type == "error" and err.append(m.text))
    pg.on("pageerror", lambda e: err.append("PAGEERROR " + str(e)))
    pg.on("dialog", lambda d: (err.append("DIALOGO " + d.message), d.dismiss()))
    ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
    ctx.route("https://routing.openstreetmap.de/**", ruta_falsa)
    return ctx, pg, err

with sync_playwright() as p:
    b = p.chromium.launch()

    # 1. Carga, mapa, marcadores
    # (diciembre 2026: al entrar el mapa está limpio; los lugares aparecen al acercarse, así que se acerca a la Ciudad Vieja)
    ctx, pg, err = nueva(b); pg.goto(URL + "?prueba"); pg.wait_for_selector(".tarjeta"); pg.evaluate("__dmvd.mapa.setView([-34.9065,-56.1998],15)"); pg.wait_for_timeout(1200)
    ok("el mapa carga y muestra los lugares más relevantes (sin grupos numerados)", pg.locator("#mapa .pdi-mk").count() > 5 and pg.locator("#mapa .cluster, #mapa .marker-cluster").count() == 0, pg.locator("#mapa .pdi-mk").count())
    ok("pantalla inicial con buscador, categorías y destacados", pg.locator("#buscar").is_visible() and pg.locator(".chip").count() == 8 and pg.locator(".tarjeta[data-lugar]").count() > 5)
    lug = json.load(open(os.path.join(os.path.dirname(__file__), "..", "app", "data", "lugares.json")))["lugares"]
    fuera = [x["id"] for x in lug if not (-34.97 < x["lat"] < -34.68 and -56.46 < x["lon"] < -55.98)]
    ok("todas las coordenadas están dentro de Montevideo", not fuera, fuera[:3])
    campos = ["id", "nombre", "lat", "lon", "cat", "fuente", "url_ref", "verificado", "validacion"]
    falta = [x["id"] for x in lug if any(k not in x for k in campos)]
    ok("cada lugar tiene id, coordenadas, categoría, fuente, URL, fecha y validación", not falta, falta[:3])
    ok("ningún dato inventado: fotos solo con autor y licencia", all("autor" in x["foto"] and "licencia" in x["foto"] for x in lug if "foto" in x))

    # 2. Filtros combinables
    pg.locator('.chip[data-cat="cultura"]').click(); pg.wait_for_timeout(300)
    n1 = int(re.search(r"\d+", pg.locator(".contador-res").inner_text()).group())
    pg.locator('.chip[data-cat="naturaleza"]').click(); pg.wait_for_timeout(300)
    n2 = int(re.search(r"\d+", pg.locator(".contador-res").inner_text()).group())
    pg.locator('.chip[data-acc]').click(); pg.wait_for_timeout(300)
    n3 = int(re.search(r"\d+", pg.locator(".contador-res").inner_text()).group())
    esperado = sum(1 for x in lug if x["cat"] in ("cultura", "naturaleza") and x["sub"] != "centro_barrial" and x.get("acceso", {}).get("estado") == "confirmada")
    ok("los filtros se combinan (cultura + naturaleza + accesibles)", n2 > n1 > 0 and n3 == esperado, (n1, n2, n3, esperado))
    pg.locator('[data-accion="limpiarFiltros"]').click(); pg.wait_for_timeout(200)
    ok("limpiar filtros", pg.locator('.chip[aria-pressed="true"]').count() == 0)

    # 3. Buscador
    pg.fill("#buscar", "solis"); pg.wait_for_timeout(400)
    ok("el buscador sugiere sin tildes ('solis' → Teatro Solís)", "Teatro Solís" in pg.locator("#sugerencias").inner_text())
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter"); pg.wait_for_timeout(900)
    ok("abrir sugerencia abre la ficha", pg.locator(".cab h2").inner_text() == "Teatro Solís")
    pg.fill("#buscar", "zzqxw"); pg.wait_for_timeout(400)
    ok("mensaje claro sin resultados", "No encontramos" in pg.locator("#sugerencias").inner_text())
    pg.fill("#buscar", "")

    # 4. Ficha completa
    txt = pg.locator("#panelCuerpo").inner_text()
    ok("ficha: por qué visitar, accesibilidad, web, fuente y fecha de consulta", all(s in txt for s in ["¿Por qué visitar este lugar?", "Accesibilidad", "Sitio web", "Fuente", "Consultado el"]))
    ok("ficha: foto con autor y licencia", pg.locator(".foto figcaption").count() == 1 and "CC" in pg.locator(".foto figcaption").inner_text())
    ok("ficha: botón Cómo llegar a Google Maps", "google.com/maps" in pg.locator(".acciones a").first.get_attribute("href"))
    pg.wait_for_timeout(1500)
    ok("ficha: paradas de ómnibus cercanas con líneas", pg.locator("#paradasCerca .fila").count() > 0)
    pg.screenshot(path=f"{CAP}/f_ficha_solis.png")

    # 5. Favoritos (persisten tras recargar)
    pg.locator('[data-accion="fav"]').click(); pg.wait_for_timeout(200)
    ok("guardar en favoritos actualiza el contador", pg.locator("#favCont").inner_text() == "1")
    pg.reload(); pg.wait_for_selector(".vista .cab, .vista .atajos-fila"); pg.wait_for_timeout(500)
    ok("favoritos persisten (almacenamiento local)", pg.locator("#favCont").inner_text() == "1")
    pg.locator("#btnMenu").click(); pg.locator("#btnFavoritos").click(); pg.wait_for_timeout(300)   # favoritos ahora está en el menú
    ok("sección Mis lugares guardados lista el favorito", "Teatro Solís" in pg.locator("#panelCuerpo").inner_text())

    # 6. Enlace compartible
    sid = [x["id"] for x in lug if x.get("destacado") == "mercado_puerto"][0]
    pg.goto(URL + "#l=" + sid); pg.wait_for_timeout(1200)
    ok("enlace compartido (#l=…) abre la ficha", pg.locator(".cab h2").inner_text() == "Mercado del Puerto")

    # 7. Recorridos predefinidos
    pg.goto(URL + "#recorridos"); pg.wait_for_timeout(800)
    ok("hay 8 recorridos predefinidos", pg.locator("[data-rec]").count() == 8)
    pg.locator('[data-rec="ciudad_vieja"]').click(); pg.wait_for_timeout(1200)
    ok("recorrido: paradas ordenadas, distancia y ruta dibujada", pg.locator(".paso").count() == 11 and pg.locator(".resumen").count() == 1 and pg.locator("path.leaflet-interactive").count() >= 1)
    pg.screenshot(path=f"{CAP}/f_recorrido.png")
    pg.locator('[data-accion="editarRec"]').click(); pg.wait_for_timeout(500)
    primero = pg.locator(".paso b").first.inner_text()
    pg.locator('[data-accion="bajar"][data-i="0"]').click(); pg.wait_for_timeout(200)
    ok("mi recorrido: cambiar el orden", pg.locator(".paso b").nth(1).inner_text() == primero)
    pg.locator('[data-accion="quitar"][data-i="0"]').click(); pg.wait_for_timeout(200)
    ok("mi recorrido: eliminar lugares", pg.locator(".paso").count() == 10)
    pg.locator('[data-accion="calcular"]').click(); pg.wait_for_timeout(800)
    ok("mi recorrido: calcular ruta con el motor", pg.locator(".resumen").count() == 1 and pg.locator(".tramo").count() == 9)
    pg.locator('[data-modo="transporte"]').click(); pg.wait_for_timeout(200)
    ok("transporte público: sin tiempos inventados, enlaces a Cómo Ir y Google Maps", "no inventamos" in pg.locator("#panelCuerpo").inner_text() and pg.locator('a[href*="comoir"]').count() == 1)

    # 8. Armá tu recorrido
    pg.goto(URL + "#arma"); pg.wait_for_timeout(500)
    pg.locator('[data-form="ints"][data-val="cultura"]').click(); pg.locator('[data-form="tiempo"][data-val="2"]').click()
    pg.locator('[data-accion="generar"]').click(); pg.wait_for_timeout(1200)
    ok("armá tu recorrido genera paradas y calcula la ruta", pg.locator(".paso").count() >= 2 and pg.locator(".resumen").count() == 1, pg.locator(".paso").count())
    pg.screenshot(path=f"{CAP}/f_arma.png")

    # 9. Barrios
    pg.goto(URL + "#barrios"); pg.wait_for_timeout(500); pg.locator('[data-barrio="1"]').first.click(); pg.wait_for_timeout(900)
    t = pg.locator("#panelCuerpo").inner_text()
    ok("ficha de barrio con descripción y lugares", "Ciudad Vieja" in t and "casco histórico" in t and pg.locator(".tarjeta").count() > 3)
    ok("la capa de seguridad está apagada por defecto", pg.locator("#leyendaSeg").is_hidden() and not pg.locator("#chkSeg").is_checked())

    # 10. Seguridad opcional
    pg.goto(URL + "#seguridad"); pg.wait_for_timeout(500)
    pg.locator('[data-accion="toggleSeg"]').check(); pg.wait_for_timeout(800)
    ok("se puede activar la capa de seguridad (leyenda y barrios)", pg.locator("#leyendaSeg").is_visible() and pg.locator(".leaflet-seguridad-pane path").count() >= 60)
    t = pg.locator("#panelCuerpo").inner_text()
    ok("seguridad: período, fuente y aviso; sin 'seguro'/'peligroso'", "2026" in t and "Ministerio del Interior" in t and "No representa todos los delitos" in t and not re.search(r"\b(peligros[oa]s?|insegur[oa]s?|segur[oa]s?)\b", t.replace("Información de seguridad", ""), re.I))
    pg.screenshot(path=f"{CAP}/f_seguridad.png")

    # 11. Accesibilidad
    pg.goto(URL + "#accesibilidad"); pg.wait_for_timeout(500)
    t = pg.locator("#panelCuerpo").inner_text()
    ok("accesibilidad: confirmada / no confirmada / barreras diferenciadas", all(s in t for s in ["Accesibilidad confirmada", "Accesibilidad no confirmada", "Barreras conocidas"]))
    err_base = list(err); ctx.close()

    # 12. Ubicación permitida (simulada en Ciudad Vieja) y radios
    ctx, pg, err2 = nueva(b, geolocation={"latitude": -34.9068, "longitude": -56.2020}, permissions=["geolocation"])
    pg.goto(URL + "#cerca"); pg.wait_for_timeout(600)
    ok("cerca de vos explica para qué se usa la ubicación antes de pedirla", "no se guarda ni se envía" in pg.locator("#panelCuerpo").inner_text().lower())
    pg.locator('[data-accion="ubicacion"]').first.click(); pg.wait_for_timeout(1500)
    ok("geolocalización: punto en el mapa y lista por distancia", pg.locator(".punto-yo").count() == 1 and pg.locator(".fila .dist").count() > 0)
    if pg.locator('[data-accion="cerrarZona"]').is_visible(): pg.locator('[data-accion="cerrarZona"]').click(); pg.wait_for_timeout(300)
    pg.locator('[data-vermodo="todo"]').click(); pg.wait_for_timeout(400)   # 30/12/2026: «Cerca» abre en lugares para visitar; lo de antes está en «Todo»
    cuentas = []
    for r in (500, 1000, 3000, 5000):
        pg.locator(f'[data-radio="{r}"]').click(); pg.wait_for_timeout(250); cuentas.append(int(re.search(r"\d+", pg.locator(".contador-res").inner_text()).group()))
    ok("filtros de distancia 500 m / 1 / 3 / 5 km", cuentas == sorted(cuentas) and cuentas[0] > 0, cuentas)
    pg.screenshot(path=f"{CAP}/f_cerca.png")
    ls = pg.evaluate("Object.keys(localStorage).join(',') + '|' + Object.values(localStorage).join('|')")
    ok("la ubicación no se guarda en el dispositivo", "-34.90" not in ls and "lat" not in ls)
    ctx.close()

    # 13. Ubicación denegada
    ctx, pg, err3 = nueva(b, permissions=[])
    pg.goto(URL + "#cerca"); pg.wait_for_timeout(500); pg.locator('[data-accion="ubicacion"]').first.click(); pg.wait_for_timeout(1500)
    ok("ubicación denegada: aviso claro y la app sigue funcionando", "No pudimos acceder" in pg.locator("#aviso").inner_text() and pg.locator("#buscar").is_visible() and pg.locator("#mapa .leaflet-tile-pane").count() == 1)
    ctx.close()

    # 14. Idiomas completos + 360 px sin desborde
    for lang, palabra in (("es", "Lugares destacados"), ("en", "Highlights"), ("pt", "Destaques")):
        ctx, pg, e = nueva(b, viewport={"width": 360, "height": 740})
        pg.goto(URL); pg.wait_for_selector(".tarjeta")
        pg.locator("#btnMenu").click(); pg.locator(f'#menuIdioma [data-lang="{lang}"]').click(); pg.wait_for_timeout(500); pg.keyboard.press("Escape")   # el idioma ahora se elige en el menú
        cuerpo = pg.locator("body").inner_text()
        sid = [x["id"] for x in lug if x.get("destacado") == "teatro_solis"][0]
        pg.goto(URL + "#l=" + sid); pg.wait_for_timeout(900); cuerpo += pg.locator("body").inner_text()
        for v in ("recorridos", "seguridad", "accesibilidad", "privacidad", "favoritos", "arma"):
            pg.goto(URL + "#" + v); pg.wait_for_timeout(300); cuerpo += pg.locator("body").inner_text()
        ok(f"idioma {lang}: textos completos (sin 'undefined' ni claves crudas)", palabra in cuerpo and "undefined" not in cuerpo and not re.search(r"\b(cat|sub|acc|int|m)\.[a-z_]+\b", cuerpo))
        ancho = pg.evaluate("document.documentElement.scrollWidth")
        ok(f"360 px sin desborde horizontal ({lang})", ancho <= 360, ancho)
        pg.screenshot(path=f"{CAP}/f_360_{lang}.png")
        err_base += e; ctx.close()

    # 15. Escritorio: panel lateral
    ctx, pg, e = nueva(b, viewport={"width": 1366, "height": 800}, is_mobile=False, has_touch=False, device_scale_factor=1)
    pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(800)
    caja = pg.locator("#panel").bounding_box(); mapa = pg.locator("#mapa").bounding_box()
    ok("escritorio: panel flotante a la izquierda y el mapa ocupa toda la pantalla", caja["x"] <= 20 and caja["width"] <= 400 and mapa["x"] == 0 and mapa["width"] >= 1300, (caja, mapa))
    pg.screenshot(path=f"{CAP}/f_escritorio.png"); err_base += e; ctx.close()

    # 16. XSS: datos maliciosos no se ejecutan ni generan enlaces peligrosos
    ctx, pg, e = nueva(b)
    def malicioso(route):
        d = json.load(open(os.path.join(os.path.dirname(__file__), "..", "app", "data", "lugares.json")))
        d["lugares"].insert(0, {"id": "x\"><img src=x onerror=alert(1)>", "nombre": "<img src=x onerror=alert('xss')>Evil", "lat": -34.906, "lon": -56.2,
            "cat": "turismo", "sub": "monumento", "destacado": "x", "porque": {"es": "<script>alert(2)</script>"}, "web": "javascript:alert(3)",
            "tel": "javascript:alert(4)", "direccion": "\"><svg onload=alert(5)>", "fuente": "<b>f</b>", "url_ref": "javascript:alert(6)", "verificado": "2026-12-15", "validacion": "fuente",
            "foto": {"src": "img/l/nada.webp\" onerror=\"alert(7)", "autor": "<i>a</i>", "licencia": "CC", "licencia_url": "javascript:alert(8)", "pagina": "data:text/html,<script>alert(9)</script>"}})
        route.fulfill(json=d)
    ctx.route("**/data/lugares.json", malicioso)
    pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.fill("#buscar", "evil"); pg.wait_for_timeout(400); pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter"); pg.wait_for_timeout(1200)
    html = pg.locator("#panelCuerpo").inner_html()
    peligrosos = pg.locator('a[href^="javascript:"], a[href^="data:"], [onerror], [onload], script:not([src])').count()
    ok("XSS: el contenido malicioso se muestra como texto y no se ejecuta", not any("DIALOGO" in x for x in e) and peligrosos == 0 and "&lt;img" in html, peligrosos)
    ctx.close()

    # 17. Error de conexión al cargar datos
    ctx, pg, e = nueva(b); ctx.route("**/data/lugares.json", lambda r: r.abort())
    pg.goto(URL); pg.wait_for_timeout(1500)
    ok("sin conexión a los datos: mensaje claro y botón Reintentar", pg.locator("#reintentar").count() == 1)
    ctx.close()

    # 18. Internet lento (3G simulado)
    ctx, pg, e = nueva(b); cdp = ctx.new_cdp_session(pg)
    cdp.send("Network.enable"); cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 400, "downloadThroughput": 1.6e6 / 8, "uploadThroughput": 750e3 / 8})
    import time; t0 = time.time(); pg.goto(URL, wait_until="domcontentloaded"); pg.wait_for_selector(".chip"); t_ui = time.time() - t0
    pg.wait_for_selector(".tarjeta", timeout=60000); t_datos = time.time() - t0
    ok("3G lento: la interfaz aparece rápido y los datos cargan", t_ui < 6 and t_datos < 40, f"interfaz {t_ui:.1f}s, datos {t_datos:.1f}s")
    ctx.close()

    ok("sin errores en consola en todas las pruebas", not [x for x in err_base if "favicon" not in x], err_base[:3])
    b.close()

fallas = [n for n, c in RES if not c]
print(f"\nRESULTADO: {len(RES) - len(fallas)}/{len(RES)} pruebas OK")
sys.exit(1 if fallas else 0)
