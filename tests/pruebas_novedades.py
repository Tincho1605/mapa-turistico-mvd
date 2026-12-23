# Pruebas de lo agregado en diciembre de 2026: ayuda «¿Te pasó algo?», modo crucero, planes bajo techo,
# beneficios para extranjeros y la sorpresa escondida.
# Uso: python3 tests/pruebas_novedades.py [URL]
import sys, json, datetime
from playwright.sync_api import sync_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/").rstrip("/") + "/?prueba"
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))

DISP = {"celular": dict(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True), "escritorio": dict(viewport={"width": 1280, "height": 800})}
OFICIALES = {"https://denuncia.minterior.gub.uy/", "https://apps.apple.com/uy/app/emergencia-9-1-1/id1190346513",
             "https://www.gub.uy/ministerio-turismo/beneficios", "https://impo.com.uy/bases/decretos/271-2026"}

def nueva(b, disp, locale="es-UY", extra=None, init=""):
    ctx = b.new_context(locale=locale, **DISP[disp], **(extra or {}))
    ctx.add_init_script("localStorage.setItem('dmvd:tutorial', JSON.stringify('completo'));" + init)
    pg = ctx.new_page(); err = []
    pg.on("pageerror", lambda e: err.append(str(e))); pg.on("console", lambda m: m.type == "error" and err.append(m.text))
    return ctx, pg, err

def vista(pg, h):
    pg.goto(URL + "#" + h); pg.wait_for_timeout(1300)

with sync_playwright() as p:
    b = p.chromium.launch()
    for disp in DISP:
        ctx, pg, err = nueva(b, disp)
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(800)

        # ---------- menú ----------
        pg.locator("#btnMenu").click(); pg.wait_for_timeout(300)
        enl = {h: pg.locator(f'#menu a[href="#{h}"]') for h in ("ayuda", "crucero", "lluvia", "beneficios")}
        ok(f"[{disp}] el menú tiene ¿Te pasó algo?, Modo crucero, Planes bajo techo y Beneficios", all(e.count() == 1 and e.is_visible() for e in enl.values()))
        enl["ayuda"].click(); pg.wait_for_timeout(900)
        ok(f"[{disp}] «¿Te pasó algo?» abre la ayuda y cierra el menú", pg.locator("#menu").is_hidden() and "¿Te pasó algo?" in pg.locator("#panelCuerpo h2").first.inner_text())

        # ---------- ayuda ----------
        cu = pg.locator("#panelCuerpo")
        ok(f"[{disp}] ayuda: lo primero es llamar al 911", cu.locator("a.btn-911").first.get_attribute("href") == "tel:911" and "peligro" in cu.locator(".ayuda-intro").inner_text())
        hrefs = set(cu.locator("a[target=_blank]").evaluate_all("(as) => as.map((a) => a.href)"))
        ok(f"[{disp}] ayuda: enlaces oficiales (Denuncia en línea y app Emergencia 9-1-1), en pestaña nueva y con rel=noopener", {"https://denuncia.minterior.gub.uy/", "https://apps.apple.com/uy/app/emergencia-9-1-1/id1190346513"} <= hrefs
           and all("noopener" in (r or "") for r in cu.locator("a[target=_blank]").evaluate_all("(as) => as.map((a) => a.rel)")))
        ok(f"[{disp}] ayuda: aclara que la guía no recibe denuncias", "no recibe denuncias" in cu.inner_text())
        cu.locator('[data-accion="ayudaCapa"][data-capa="comisaria"]').click(); pg.wait_for_timeout(900)
        ok(f"[{disp}] ayuda: «Comisarías cerca» enciende la capa y muestra el mapa", pg.evaluate("() => window.__dmvd.S.capas.serv.comisaria") and pg.locator("#mapa .pdi.c-servicios").count() > 0
           and "Comisarías" in pg.locator("#aviso").inner_text())
        vista(pg, "ayuda"); pg.locator('#panelCuerpo [data-accion="ayudaCapa"][data-capa="hospital"]').click(); pg.wait_for_timeout(600)
        ok(f"[{disp}] ayuda: «Hospitales públicos cerca» enciende la capa", pg.evaluate("() => window.__dmvd.S.capas.serv.hospital"))
        pg.evaluate("() => { localStorage.removeItem('dmvd:capas'); }")
        vista(pg, "seguridad")
        ok(f"[{disp}] la vista de seguridad lleva a la ayuda", pg.locator('#panelCuerpo [data-ir="ayuda"]').count() == 1)
        vista(pg, "b=1"); pg.locator('#panelCuerpo [data-accion="segBarrio"]').click(); pg.wait_for_timeout(1500)
        ok(f"[{disp}] la ficha de denuncias de un barrio lleva a la ayuda", pg.locator('#panelCuerpo [data-ir="ayuda"]').count() == 1)

        # ---------- planes bajo techo ----------
        vista(pg, "lluvia")
        subs = pg.evaluate("() => [...document.querySelectorAll('#panelCuerpo .lista [data-lugar]')].map((e) => window.__dmvd.S.porId.get(e.dataset.lugar).sub)")
        ok(f"[{disp}] bajo techo: solo museos, teatros, centros culturales, galerías, bibliotecas, mercados, centros comerciales y cafés", subs and set(subs) <= {"museo", "teatro", "centro_cultural", "galeria", "biblioteca", "mercado", "centro_comercial", "cafe"}, len(subs))
        ok(f"[{disp}] bajo techo: tres grupos y aviso de horarios", pg.locator("#panelCuerpo h3").count() == 3 and "horario" in pg.locator("#panelCuerpo").inner_text())
        pg.locator("#panelCuerpo .lista [data-lugar]").first.click(); pg.wait_for_timeout(800)
        ok(f"[{disp}] bajo techo: cada lugar abre su ficha", "#l=" in pg.evaluate("location.hash"))

        # ---------- beneficios ----------
        vista(pg, "beneficios"); txt = pg.locator("#panelCuerpo").inner_text()
        ok(f"[{disp}] beneficios: IVA cero en alojamiento todo el año, el resto cambia por temporada, con fuente oficial y fecha", "todo el año" in txt and "temporada" in txt and "diciembre de 2026" in txt
           and pg.locator('#panelCuerpo a[href="https://www.gub.uy/ministerio-turismo/beneficios"]').count() == 1 and pg.locator('#panelCuerpo a[href="https://impo.com.uy/bases/decretos/271-2026"]').count() == 1)
        vista(pg, "info")
        ok(f"[{disp}] información turística lleva a beneficios", pg.locator('#panelCuerpo [data-ir="beneficios"]').count() == 1)

        # ---------- inicio: accesos ----------
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(600)
        ok(f"[{disp}] inicio: acceso a Modo crucero; Planes bajo techo está solo en el menú", pg.locator('.atajo-r[data-ir="crucero"]').is_visible() and pg.locator('.atajo-r[data-ir="lluvia"]').count() == 0)
        ok(f"[{disp}] inicio: los accesos se tocan bien (40 px o más)", min(pg.locator(".atajo-r").evaluate_all("(es) => es.map((e) => e.getBoundingClientRect().height)")) >= 40)

        # ---------- modo crucero ----------
        pg.locator('.atajo-r[data-ir="crucero"]').click(); pg.wait_for_timeout(700)
        pg.locator("[data-accion=generarCrucero]").click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] crucero: sin hora, pide elegirla", "Elegí a qué hora" in pg.locator("#aviso").inner_text())
        ahora = pg.evaluate("() => { const d = new Date(); return [d.getHours(), d.getMinutes()]; }")
        def hora_mas(minutos):
            t = (datetime.datetime(2000, 1, 1, ahora[0], ahora[1]) + datetime.timedelta(minutes=minutos))
            return t.strftime("%H:%M"), t.day == 1
        escrita = ""   # la última hora escrita en el campo (de noche, alguna de las pruebas de abajo se saltea)
        h, mismo_dia = hora_mas(-30)
        if mismo_dia:
            pg.fill("#horaBordo", h); escrita = h; pg.locator("[data-accion=generarCrucero]").click(); pg.wait_for_timeout(300)
            ok(f"[{disp}] crucero: una hora que ya pasó se rechaza", "ya pasó" in pg.locator("#aviso").inner_text())
        h, mismo_dia = hora_mas(80)
        if mismo_dia:
            pg.fill("#horaBordo", h); escrita = h; pg.locator("[data-accion=generarCrucero]").click(); pg.wait_for_timeout(300)
            ok(f"[{disp}] crucero: con poco tiempo, recomienda quedarse cerca del puerto", "poco tiempo" in pg.locator("#aviso").inner_text())
        pg.locator('[data-form-crucero="cultura"]').click()
        ok(f"[{disp}] crucero: elegir intereses no borra la hora escrita", pg.input_value("#horaBordo") == escrita and pg.locator('[data-form-crucero="cultura"]').get_attribute("aria-pressed") == "true")
        # hora de vuelta a bordo: dentro de unas 4 h (si hoy queda tiempo; si no, 23:59)
        h, mismo_dia = hora_mas(240)
        hora = h if mismo_dia else "23:59"
        pg.fill("#horaBordo", hora); pg.locator("[data-accion=generarCrucero]").click(); pg.wait_for_timeout(1500)
        guardado = json.loads(pg.evaluate("() => localStorage.getItem('dmvd:crucero')") or "null")
        disponible = pg.evaluate("() => { const [h, m] = JSON.parse(localStorage.getItem('dmvd:crucero') || '{}').hora?.split(':').map(Number) || [0, 0]; const d = new Date(); return (h * 60 + m) - (d.getHours() * 60 + d.getMinutes()); }")
        if disponible >= 45 + 25 + 90:
            ok(f"[{disp}] crucero: arma un paseo a pie que sale del puerto y guarda la hora solo en el dispositivo", pg.evaluate("location.hash") == "#mi-recorrido" and guardado and guardado["hora"] == hora
               and pg.evaluate("() => window.__dmvd.S.miRec.modo") == "pie" and pg.evaluate("() => window.__dmvd.S.miRec.ids.length") >= 2)
            cerca = pg.evaluate("""() => { const S = window.__dmvd.S, p = S.porId.get(S.miRec.ids[0]); const R = 6371000, r = (x) => x * Math.PI / 180;
              const a = Math.sin(r(p.lat + 34.905649) / 2) ** 2 + Math.cos(r(p.lat)) * Math.cos(r(-34.905649)) * Math.sin(r(p.lon + 56.211742) / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(a)); }""")
            ok(f"[{disp}] crucero: el primer lugar queda cerca del puerto (menos de 1,5 km)", cerca < 1500, round(cerca))
            pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(600)
            chip = pg.locator("#chipCrucero")
            ok(f"[{disp}] crucero: el inicio muestra la cuenta regresiva", chip.is_visible() and f"Volver a bordo a las {hora}" in chip.inner_text() and "Faltan" in chip.inner_text())
            chip.locator("[data-accion=quitarCrucero]").click(); pg.wait_for_timeout(400)
            ok(f"[{disp}] crucero: el aviso se puede quitar", pg.locator("#chipCrucero").count() == 0 and pg.evaluate("() => localStorage.getItem('dmvd:crucero')") == "null")
        else:
            ok(f"[{disp}] crucero: (es muy tarde para probar un paseo completo hoy; se prueba el aviso de poco tiempo)", "poco tiempo" in pg.locator("#aviso").inner_text())
        vista(pg, "arma")
        ok(f"[{disp}] armar recorrido: se puede salir desde el puerto", pg.locator('[data-form="inicio"][data-val="puerto"]').count() == 1)

        # ---------- sorpresa ----------
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(500)
        ok(f"[{disp}] sorpresa: el archivo no se descarga si nadie la busca", pg.evaluate("() => performance.getEntriesByType('resource').some((r) => r.name.includes('sorpresa.js'))") is False)
        pg.fill("#buscar", "pau"); pg.wait_for_timeout(400)
        ok(f"[{disp}] sorpresa: no aparece con una búsqueda parecida", pg.locator(".sorpresa").count() == 0)
        pg.fill("#buscar", "Paulita"); pg.wait_for_timeout(1200)
        caja = pg.locator(".sorpresa-caja")
        ok(f"[{disp}] sorpresa: aparece al buscar «Paulita», con su mensaje y firma", caja.is_visible() and "Para Paulita" in caja.inner_text() and "Te amo mucho" in caja.inner_text() and "Martín" in caja.inner_text() and "Te amo 💛" in caja.locator("[data-sorpresa]").inner_text()
           and pg.locator("#sugerencias").is_hidden())
        ok(f"[{disp}] sorpresa: es un diálogo accesible con el foco en el título", caja.get_attribute("role") == "dialog" and caja.get_attribute("aria-modal") == "true" and pg.evaluate("() => document.activeElement.id") == "sorpresaTit")
        ok(f"[{disp}] sorpresa: tiene corazones que suben una sola vez", pg.locator(".sorpresa-corazones span").count() == 14 and pg.evaluate("() => getComputedStyle(document.querySelector('.sorpresa-corazones span')).animationIterationCount") == "1")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        ok(f"[{disp}] sorpresa: Esc la cierra y vuelve al buscador", pg.locator(".sorpresa").count() == 0 and pg.evaluate("() => document.activeElement.id") == "buscar")
        pg.fill("#buscar", ""); pg.fill("#buscar", "pauli"); pg.wait_for_timeout(900)
        ok(f"[{disp}] sorpresa: también con «pauli»", pg.locator(".sorpresa-caja").is_visible())
        pg.locator("[data-sorpresa=cerrar]").click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] sorpresa: el botón la cierra", pg.locator(".sorpresa").count() == 0)
        ok(f"[{disp}] sin errores en la consola", not err, err[:3])
        ctx.close()

    # ---------- conversor de moneda y agua de las playas (datos diarios) ----------
    import pathlib
    raiz = pathlib.Path(__file__).resolve().parent.parent
    cot = json.loads((raiz / "app/data/cotizaciones.json").read_text(encoding="utf-8"))
    pla = json.loads((raiz / "app/data/playas.json").read_text(encoding="utf-8"))
    for disp in DISP:
        ctx, pg, err = nueva(b, disp)
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(600)
        ok(f"[{disp}] inicio: el conversor está solo en el menú", pg.locator('.atajo-r[data-ir="moneda"]').count() == 0)
        pg.locator("#btnMenu").click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] menú: Conversor de moneda", pg.locator('#menu a[href="#moneda"]').is_visible())
        pg.locator('#menu a[href="#moneda"]').click(); pg.wait_for_timeout(1000)
        ok(f"[{disp}] conversor: con el navegador en Uruguay (es-UY) arranca en pesos uruguayos", pg.input_value("#monedaDe") == "UYU")
        pg.select_option("#monedaDe", "USD"); pg.fill("#montoMoneda", "100"); pg.wait_for_timeout(200)
        filas = pg.locator("#convRes li").all_inner_texts()
        uyu = 100 * cot["monedas"]["USD"]["uyu"]
        num = lambda x: float(x.split("\n")[-1].split()[0].replace(".", "").replace(",", "."))   # «4176,1 UYU» → 4176.1
        ok(f"[{disp}] conversor: 100 USD en pesos uruguayos con la cotización oficial", any("UYU" in x and abs(num(x) - uyu) < 0.06 for x in filas), filas[:1])
        brl = 100 * cot["monedas"]["USD"]["uyu"] / cot["monedas"]["BRL"]["uyu"]
        ok(f"[{disp}] conversor: también en reales, pesos argentinos y euros", len(filas) == 4 and any(f"{brl:.2f}".replace(".", ",") in x for x in filas))
        pg.select_option("#monedaDe", "UYU"); pg.fill("#montoMoneda", "1000"); pg.wait_for_timeout(200)
        usd = 1000 / cot["monedas"]["USD"]["uyu"]
        ok(f"[{disp}] conversor: se actualiza al escribir y al cambiar de moneda", any(f"{usd:.2f}".replace(".", ",") in x and "USD" in x for x in pg.locator("#convRes li").all_inner_texts()))
        pg.fill("#montoMoneda", ""); pg.wait_for_timeout(200)
        ok(f"[{disp}] conversor: sin monto pide escribir uno", "Escribí un monto" in pg.locator("#convRes").inner_text())
        ok(f"[{disp}] conversor: fuente oficial con fecha y aviso de que las casas de cambio usan otro precio", "Banco Central del Uruguay" in pg.locator("#panelCuerpo").inner_text() and "casas de cambio" in pg.locator("#panelCuerpo").inner_text())
        # playas
        pg.goto(URL + "#playas"); pg.wait_for_timeout(1500)
        txt = pg.locator("#panelCuerpo").inner_text()
        ok(f"[{disp}] playas: recomendación oficial (24 h después de la lluvia) y playas no habilitadas", "24 horas" in txt and "Miramar" in txt)
        con_dato = [i for i, d in pla["playas"].items() if d["temp"] is not None]
        ok(f"[{disp}] playas: la lista muestra la temperatura medida y la fecha", sum("°C" in x for x in pg.locator(".fila .agua-mini").all_inner_texts()) == len(con_dato), pg.locator(".fila .agua-mini").all_inner_texts()[:4])   # no todas las playas traen temperatura todos los días
        pg.goto(URL + "#l=" + con_dato[0]); pg.wait_for_timeout(1500)
        agua = pg.locator(".dato:has-text('Calidad del agua')").inner_text()
        ok(f"[{disp}] ficha de playa: último muestreo, temperatura, recomendación y enlace al estado de hoy", "Último muestreo" in agua and "°C" in agua and "24 horas" in agua
           and pg.locator(".dato:has-text('Calidad del agua') a[href*='montevideo.gub.uy']").count() == 1)
        ok(f"[{disp}] sin errores en la consola (conversor y playas)", not err, err[:3])
        ctx.close()

    # datos raros: muestreo viejo, espuma de cianobacterias y cotizaciones que no cargan
    def con_datos(playas=None, cotiz=None, cotiz_falla=False, locale="es-UY"):
        ctx = b.new_context(locale=locale, **DISP["celular"])
        ctx.add_init_script("localStorage.setItem('dmvd:tutorial', JSON.stringify('completo'));")
        ctx.route("**/sw.js", lambda r: r.abort())
        if playas is not None: ctx.route("**/data/playas.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(playas)))
        if cotiz is not None: ctx.route("**/data/cotizaciones.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(cotiz)))
        if cotiz_falla: ctx.route("**/data/cotizaciones.json", lambda r: r.abort())
        return ctx, ctx.new_page()
    id0 = next(iter(pla["playas"]))
    viejo = {**pla, "playas": {id0: {**pla["playas"][id0], "fecha": "2026-01-02", "temp": 21.0, "ciano": "Ausencia"}}}
    ctx, pg = con_datos(playas=viejo); pg.goto(URL + "#l=" + id0); pg.wait_for_timeout(1800)
    agua = pg.locator(".dato:has-text('Calidad del agua')").inner_text()
    ok("ficha de playa: un muestreo viejo no se muestra como actual", "No hay muestreos recientes" in agua and "21" not in agua)
    ctx.close()
    hoyf = datetime.date.today().isoformat()
    espuma = {**pla, "playas": {id0: {**pla["playas"][id0], "fecha": hoyf, "ciano": "Espuma", "representativa": False}}}
    ctx, pg = con_datos(playas=espuma); pg.goto(URL + "#l=" + id0); pg.wait_for_timeout(1800)
    agua = pg.locator(".dato:has-text('Calidad del agua')").inner_text()
    ok("ficha de playa: espuma de cianobacterias → aviso destacado con la recomendación oficial", "espuma de cianobacterias" in agua and pg.locator(".aviso-agua").count() == 1 and "después de lluvias" in agua)
    ctx.close()
    ctx, pg = con_datos(cotiz_falla=True); pg.goto(URL + "#moneda"); pg.wait_for_timeout(1800)
    ok("conversor: si no cargan las cotizaciones lo dice (no inventa valores)", "No se pudieron cargar" in pg.locator("#panelCuerpo").inner_text() and pg.locator("#convRes").count() == 0)
    ctx.close()
    ctx, pg = con_datos(cotiz={**cot, "fecha": "2026-01-05"}); pg.goto(URL + "#moneda"); pg.wait_for_timeout(1800)
    ok("conversor: avisa si la cotización es vieja", "puede haber cambiado" in pg.locator("#panelCuerpo").inner_text())
    ctx.close()
    for loc, esperado in (("pt-BR", "BRL"), ("es-AR", "ARS"), ("en-US", "USD")):
        ctx, pg = con_datos(locale=loc); pg.goto(URL + "#moneda"); pg.wait_for_timeout(1500)
        ok(f"conversor [{loc}]: arranca en {esperado}", pg.input_value("#monedaDe") == esperado)
        ctx.close()

    # ---------- movimiento reducido ----------
    ctx, pg, err = nueva(b, "celular", extra={"reduced_motion": "reduce"})
    pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.fill("#buscar", "Paulita"); pg.wait_for_timeout(1000)
    ok("[movimiento reducido] sorpresa sin corazones animados ni animaciones", pg.locator(".sorpresa-caja").is_visible() and pg.locator(".sorpresa-corazones").count() == 0
       and pg.evaluate("() => getComputedStyle(document.querySelector('.sorpresa-caja')).animationName") == "none")
    ctx.close()

    # ---------- idiomas ----------
    for loc, palabras in (("en-US", ("Did something happen?", "Cruise mode", "Indoor plans", "Benefits for foreign visitors", "Currency converter")), ("pt-BR", ("Aconteceu algo?", "Modo cruzeiro", "Programas em lugar fechado", "Benefícios para estrangeiros", "Conversor de moedas"))):
        ctx, pg, err = nueva(b, "celular", locale=loc)
        pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(500)
        menu = pg.locator("#menu").inner_text()
        ok(f"[{loc}] menú traducido con las secciones nuevas", all(w in menu for w in palabras))
        vista(pg, "crucero")
        ok(f"[{loc}] modo crucero traducido", palabras[1] in pg.locator("#panelCuerpo h2").first.inner_text() and not err)
        ctx.close()
    b.close()

print(f"\nRESULTADO: {sum(RES)}/{len(RES)} pruebas OK")
sys.exit(0 if all(RES) else 1)
