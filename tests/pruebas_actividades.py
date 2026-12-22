# Pruebas de «Actividades al aire libre», del buscador (secciones y actividades) y del modo nocturno.
# Uso: python3 tests/pruebas_actividades.py [URL]
# Para probar la lista de OpenStreetMap sin depender de internet, se reemplaza la respuesta de data/actividades.json
# por una de prueba (solo dentro del navegador de la prueba).
import sys, json
from playwright.sync_api import sync_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/").rstrip("/") + "/?prueba"
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))
DISP = {"celular": dict(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True), "escritorio": dict(viewport={"width": 1280, "height": 800})}
PRUEBA = {"generado": "2026-12-21T12:00:00+00:00",
  "agenda": {"generado": "2026-12-21T12:00:00+00:00", "fuente": "x", "url": "https://eventos.montevideo.gub.uy", "actividades": [
    {"id": "im-153", "titulo": "Deportes náuticos", "resumen": "Clases de Kayaks, Surf, Stand up Paddle y Bodyboard", "donde": "Playa Honda", "lugar": "osm-r2554677",
     "desde": "2027-01-04", "hasta": "2027-02-28", "gratis": True, "costo": None, "detalle_costo": None, "categoria": "deportes", "url": "https://eventos.montevideo.gub.uy/escuela-de-mar/deportes-nauticos"},
    {"id": "im-1", "titulo": "Ya terminó", "resumen": "", "donde": "", "lugar": None, "desde": "2025-01-04", "hasta": "2025-02-28", "gratis": True, "costo": None, "detalle_costo": None, "categoria": "deportes", "url": "https://eventos.montevideo.gub.uy/x"},
    {"id": "im-2", "titulo": "Paseo <b>en</b> bici", "resumen": "", "donde": "Rambla", "lugar": None, "desde": "2027-01-10", "hasta": "2027-01-10", "gratis": False, "costo": 300, "detalle_costo": None, "categoria": "paseos", "url": "https://eventos.montevideo.gub.uy/y"}]},
  "osm": {"generado": "2026-12-21T12:00:00+00:00", "fuente": "osm", "url": "https://www.openstreetmap.org/copyright", "lugares": [
    {"id": "osm-n1", "nombre": "Muro de prueba", "tipo": "escalada", "lat": -34.9, "lon": -56.16, "web": "https://example.org", "osm": "https://www.openstreetmap.org/node/1"},
    {"id": "osm-w2", "nombre": "Club de remo de prueba", "tipo": "remo", "lat": -34.89, "lon": -56.24, "web": None, "osm": "https://www.openstreetmap.org/way/2"}]}}

def nueva(b, disp, locale="es-UY", tema=None, esquema="light", datos=True):
    ctx = b.new_context(locale=locale, color_scheme=esquema, **DISP[disp])
    ctx.add_init_script("localStorage.setItem('dmvd:tutorial', JSON.stringify('completo'));" + (f"localStorage.setItem('dmvd:tema', JSON.stringify('{tema}'));" if tema else ""))
    if datos: ctx.route("**/data/actividades.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(PRUEBA)))
    pg = ctx.new_page(); err = []
    pg.on("pageerror", lambda e: err.append(str(e))); pg.on("console", lambda m: m.type == "error" and err.append(m.text))
    return ctx, pg, err

def abrir_menu(pg):
    if not pg.locator("#btnTema").is_visible():
        pg.locator("#btnMenu").click(); pg.wait_for_timeout(350)

def cerrar_menu(pg):
    pg.keyboard.press("Escape"); pg.wait_for_timeout(250)

def buscar(pg, q):
    pg.locator("#buscar").fill(""); pg.locator("#buscar").type(q, delay=10); pg.wait_for_timeout(400)
    return pg.locator("#sugerencias li").all_inner_texts()

with sync_playwright() as p:
    b = p.chromium.launch()
    for disp in DISP:
        ctx, pg, err = nueva(b, disp)
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(900)
        # 22/12/2026: Tincho pidió dejar en el inicio solo la idea principal; Actividades quedó en el menú
        ok(f"[{disp}] inicio: Actividades ya no ocupa lugar en el inicio (está en el menú)", pg.locator('.atajo-r[data-ir="actividades"]').count() == 0)
        pg.locator("#btnMenu").click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] menú: «Actividades al aire libre»", pg.locator('#menu a[href="#actividades"]').is_visible())
        pg.locator('#menu a[href="#actividades"]').click(); pg.wait_for_timeout(900)
        cu = pg.locator("#panelCuerpo")
        ok(f"[{disp}] la vista abre con su título", "Actividades al aire libre" in cu.locator("h2").first.inner_text())
        txt = cu.inner_text()
        ok(f"[{disp}] muestra la actividad vigente, con fechas, lugar y «Gratis»", "Deportes náuticos" in txt and "Playa Honda" in txt and "Gratis" in txt and "4 ene" in txt)
        ok(f"[{disp}] no muestra lo que ya terminó", "Ya terminó" not in txt)
        ok(f"[{disp}] el texto de la fuente no se interpreta como HTML", "Paseo <b>en</b> bici" in txt and cu.locator(".act b b").count() == 0)
        ok(f"[{disp}] costo informado tal cual", "Costo: $ 300" in txt)
        enl = cu.locator('.act a[target=_blank]').evaluate_all("(as) => as.map((a) => [a.href, a.rel])")
        ok(f"[{disp}] enlaces oficiales en pestaña nueva con noopener", enl and all(h.startswith("https://eventos.montevideo.gub.uy/") and "noopener" in r for h, r in enl))
        cu.locator('.act a[href="#l=osm-r2554677"]').click(); pg.wait_for_timeout(1200)
        ok(f"[{disp}] «Ver en el mapa» abre la ficha de Playa Honda", "Honda" in pg.locator("#panelCuerpo h2").first.inner_text())
        pg.goto(URL + "#actividades"); pg.wait_for_timeout(1300)
        ok(f"[{disp}] lugares de OpenStreetMap agrupados por tipo", "Escalada" in cu.inner_text() and "Muro de prueba" in cu.inner_text() and "Remo" in cu.inner_text())
        cu.locator('[data-accion="verPunto"][data-id="osm-n1"]').click(); pg.wait_for_timeout(1500)
        ok(f"[{disp}] «Ver en el mapa» de un lugar de OpenStreetMap pone una marca con el nombre", pg.locator(".punto-act").count() == 1 and "Muro de prueba" in pg.locator(".tip-act").inner_text())
        pg.goto(URL + "#moneda"); pg.wait_for_timeout(1000)
        ok(f"[{disp}] la marca temporal se saca al salir de Actividades", pg.locator(".punto-act").count() == 0)

        # ---------- buscador ----------
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(1000)
        s = buscar(pg, "kayak")
        ok(f"[{disp}] buscar «kayak» muestra la sección y la actividad", any("Actividades al aire libre" in x for x in s) and any("Deportes náuticos" in x for x in s), s[:4])
        s = buscar(pg, "escalada")
        ok(f"[{disp}] buscar «escalada» muestra el lugar de OpenStreetMap", any("Muro de prueba" in x for x in s), s[:4])
        pg.locator("#sugerencias li", has_text="Muro de prueba").click(); pg.wait_for_timeout(1500)
        ok(f"[{disp}] elegirlo abre Actividades y lo muestra en el mapa", "Actividades" in pg.locator("#panelCuerpo h2").first.inner_text() and pg.locator(".punto-act").count() == 1)
        for q, sec in (("cambio dolar", "Conversor de moneda"), ("crucero", "Modo crucero"), ("me robaron", "¿Te pasó algo?"), ("lluvia", "Planes bajo techo")):
            s = buscar(pg, q)
            ok(f"[{disp}] buscar «{q}» ofrece «{sec}»", any(sec in x for x in s), s[:3])
        pg.locator("#sugerencias li", has_text="Planes bajo techo").click(); pg.wait_for_timeout(900)
        ok(f"[{disp}] elegir una sección la abre", "bajo techo" in pg.locator("#panelCuerpo h2").first.inner_text().lower())
        s = buscar(pg, "pocitos")
        ok(f"[{disp}] la búsqueda de lugares sigue igual", any("Pocitos" in x for x in s))

        # ---------- modo nocturno ----------
        ok(f"[{disp}] arranca en claro si el sistema está en claro", pg.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(246, 247, 248)")
        abrir_menu(pg); pg.locator("#btnTema").click(); cerrar_menu(pg); pg.wait_for_timeout(300)
        ok(f"[{disp}] el botón activa el modo nocturno y lo guarda en el dispositivo", pg.evaluate("() => document.documentElement.dataset.tema === 'oscuro' && localStorage.getItem('dmvd:tema') === '\"oscuro\"'")
           and pg.locator("#btnTema").get_attribute("aria-pressed") == "true")
        ok(f"[{disp}] modo nocturno: fondo oscuro, mapa oscurecido", pg.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(15, 17, 19)" and "invert" in pg.evaluate("() => getComputedStyle(document.querySelector('.leaflet-tile-pane')).filter"))
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(600)
        ok(f"[{disp}] la elección se mantiene al volver a entrar", pg.evaluate("() => document.documentElement.dataset.tema") == "oscuro")
        abrir_menu(pg); pg.locator("#btnTema").click(); cerrar_menu(pg); pg.wait_for_timeout(300)
        ok(f"[{disp}] y se puede volver al modo claro", pg.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(246, 247, 248)")
        ok(f"[{disp}] sin errores de consola", not err, err[:3])
        ctx.close()

    # sistema en modo oscuro sin elección guardada → nocturno; con «claro» guardado → claro
    ctx, pg, err = nueva(b, "celular", esquema="dark"); pg.goto(URL); pg.wait_for_selector(".tarjeta")
    ok("sigue al sistema: oscuro", pg.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(15, 17, 19)" and pg.locator("#btnTema").get_attribute("aria-pressed") == "true")
    ctx.close()
    ctx, pg, err = nueva(b, "celular", esquema="dark", tema="claro"); pg.goto(URL); pg.wait_for_selector(".tarjeta")
    ok("la elección de la persona gana al sistema", pg.evaluate("() => getComputedStyle(document.body).backgroundColor") == "rgb(246, 247, 248)")
    ctx.close()
    # sin archivo de actividades: la vista no se rompe
    ctx, pg, err = nueva(b, "celular", datos=False); ctx.route("**/data/actividades.json", lambda r: r.fulfill(status=404, body="")); pg.goto(URL + "#actividades"); pg.wait_for_timeout(1500)
    ok("si no hay archivo de actividades, la vista avisa sin romperse", pg.locator("#panelCuerpo h2").count() == 1 and not [e for e in err if "404" not in e])
    ctx.close()
    for loc, pal in (("en-US", ("Outdoor activities", "Free", "Spanish")), ("pt-BR", ("Atividades ao ar livre", "Grátis", "espanhol"))):
        ctx, pg, err = nueva(b, "celular", locale=loc); pg.goto(URL + "#actividades"); pg.wait_for_timeout(1500)
        t = pg.locator("#panelCuerpo").inner_text()
        ok(f"[{loc}] traducido y avisa que la descripción viene en español", all(w in t for w in pal), t[:120]); ctx.close()
    b.close()
print(f"\nRESULTADO: {sum(RES)}/{len(RES)} pruebas OK")
sys.exit(0 if all(RES) else 1)
