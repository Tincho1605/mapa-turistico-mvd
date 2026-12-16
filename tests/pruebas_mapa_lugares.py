# Pruebas del mapa de lugares: aparición según el zoom, sin grupos con números, iconos chicos,
# ficha compacta, efectos (y movimiento reducido), capa de denuncias suave y rendimiento.
# Uso: python3 tests/pruebas_mapa_lugares.py [URL]   (necesita el sitio servido, p. ej. tests/servir.py)
import sys, re
from playwright.sync_api import sync_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/").rstrip("/") + "/?prueba"
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))

CENTRO = [-34.9065, -56.1985]
DISP = {"celular": dict(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True),
        "escritorio": dict(viewport={"width": 1280, "height": 800})}

# zona del mapa que realmente se ve (entre la barra de categorías y el panel; en escritorio, a la derecha del panel)
VISIBLES = """(sel) => {
  const esc = innerWidth >= 900, top = document.getElementById('chips').getBoundingClientRect().bottom;
  const bot = esc ? innerHeight : document.getElementById('panel').getBoundingClientRect().top;
  const izq = esc ? document.getElementById('panel').getBoundingClientRect().right : 0;
  return [...document.querySelectorAll(sel)].filter((e) => { const b = e.getBoundingClientRect(); return b.width && b.left >= izq && b.right <= innerWidth && b.top >= top && b.bottom <= bot; });
}"""

def nueva(b, disp, **extra):
    ctx = b.new_context(locale="es-UY", **DISP[disp], **extra)
    ctx.add_init_script("localStorage.setItem('dmvd:tutorial', JSON.stringify('completo'))")
    pg = ctx.new_page(); err = []
    pg.on("pageerror", lambda e: err.append(str(e))); pg.on("console", lambda m: m.type == "error" and err.append(m.text))
    pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(1200)
    if disp == "celular":   # panel abajo, como queda al mover el mapa
        pg.evaluate("() => document.documentElement.style.setProperty('--panel-alto', '148px')")
    return ctx, pg, err

def zoom(pg, z, ll=CENTRO):
    pg.evaluate("([ll, z]) => window.__dmvd.mapa.setView(ll, z, { animate: false })", [ll, z]); pg.wait_for_timeout(600)

def contar(pg, sel=".pdi-mk"):
    return pg.evaluate(f"() => ({VISIBLES})('{sel}').length")

def superpuestos(pg, sel):
    return pg.evaluate("""([sel, VIS]) => {
      const els = eval(VIS)(sel).map((e) => e.getBoundingClientRect()); let n = 0;
      for (let i = 0; i < els.length; i++) for (let j = i + 1; j < els.length; j++) { const a = els[i], b = els[j];
        if (a.left < b.right - 1 && a.right > b.left + 1 && a.top < b.bottom - 1 && a.bottom > b.top + 1) n++; }
      return n; }""", [sel, VISIBLES])

with sync_playwright() as p:
    b = p.chromium.launch()
    for disp in DISP:
        ctx, pg, err = nueva(b, disp)

        # ---------- 1. niveles de zoom ----------
        cuentas = {}
        for z in (11, 12):
            zoom(pg, z)
            ok(f"[{disp}] zoom {z} (alejado): mapa limpio, sin iconos ni grupos", pg.locator("#mapa .pdi-mk").count() == 0 and pg.locator("#mapa .cluster, #mapa .marker-cluster").count() == 0)
        ok(f"[{disp}] alejado: aparece la pista «Acercá el mapa para ver los lugares»", pg.locator("#pistaZoom").is_visible() and "Acercá el mapa" in pg.locator("#pistaZoom").inner_text())
        pg.locator("#pistaZoom").click(); pg.wait_for_timeout(900)
        ok(f"[{disp}] la pista funciona: acerca el mapa y aparecen los lugares", pg.evaluate("() => window.__dmvd.mapa.getZoom()") == 13 and pg.locator("#mapa .pdi-mk").count() > 0 and pg.locator("#pistaZoom").is_hidden())
        for z in (13, 14, 15, 16, 17, 18):
            zoom(pg, z); cuentas[z] = contar(pg)
        tope = {"celular": {13: 20, 14: 30, 15: 40, 16: 40}, "escritorio": {13: 40, 14: 50, 15: 80, 16: 90}}[disp]
        ok(f"[{disp}] intermedio y cercano: pocos iconos a la vez (en pantalla por zoom)", all(cuentas[z] <= tope[z] for z in tope) and cuentas[13] >= 3, cuentas)
        ok(f"[{disp}] al acercar se revelan más lugares (13 → 15)", cuentas[13] < cuentas[14] < cuentas[15] or (cuentas[13] < cuentas[15]), cuentas)
        zoom(pg, 13)
        pts = pg.evaluate("() => [...window.__dmvd.S.mostrados.keys()].map((id) => window.__dmvd.S.porId.get(id)._pt)")
        ok(f"[{disp}] zoom 13: solo lugares relevantes (destacados, museos, teatros, playas…)", pts and min(pts) >= 40, min(pts) if pts else None)
        dest13 = pg.evaluate("() => [...window.__dmvd.S.mostrados.keys()].filter((id) => window.__dmvd.S.porId.get(id).destacado).length")
        solis = pg.evaluate("() => { const p = window.__dmvd.S.lugares.find((x) => x.nombre === 'Teatro Solís'); window.__dmvd.mapa.setView([p.lat, p.lon], 15, { animate: false }); return window.__dmvd.S.mostrados.has(p.id); }")
        ok(f"[{disp}] los lugares destacados aparecen primero (varios en zoom 13; el Teatro Solís, junto al Palacio Salvo, desde el 15)", dest13 >= 3 and solis, dest13)

        # ---------- 2. sin grupos con números ni marcadores grandes; sin superposiciones ----------
        sin_numeros, grandes, sup_iconos, sup_nombres = True, [], {}, {}
        for z in (13, 14, 15, 16, 17, 18):
            zoom(pg, z)
            # todo lo que hay en el mapa es un lugar con su nombre (ningún grupo con número; un lugar puede llamarse «1111»)
            ajenos = pg.evaluate("() => [...document.querySelectorAll('#mapa .leaflet-marker-pane > *')].filter((e) => !e.classList.contains('pdi-mk') || !e.getAttribute('aria-label')).length")
            sin_numeros = sin_numeros and ajenos == 0 and pg.locator("#mapa .cluster, #mapa .marker-cluster").count() == 0
            grandes += pg.evaluate("() => [...document.querySelectorAll('#mapa .pdi-mk:not(.sel) .pdi')].map((e) => e.getBoundingClientRect().width).filter((w) => w > 26)")
            sup_iconos[z] = superpuestos(pg, ".pdi-mk:not(.sel) .pdi")
            sup_nombres[z] = superpuestos(pg, ".pdi-mk:not(.sel) .pdi, .pdi-mk.nom-der:not(.sel) .pdi-nom, .pdi-mk.nom-izq:not(.sel) .pdi-nom")
        ok(f"[{disp}] en ningún zoom hay círculos con números", sin_numeros)
        ok(f"[{disp}] iconos chicos (24 px), sin marcadores gigantes", not grandes, grandes[:3])
        ok(f"[{disp}] los iconos no se superponen en ningún zoom", not any(sup_iconos.values()), sup_iconos)
        ok(f"[{disp}] los nombres no tapan iconos ni otros nombres", not any(sup_nombres.values()), sup_nombres)
        zoom(pg, 16); n16 = contar(pg, ".pdi-mk.nom-der, .pdi-mk.nom-izq"); zoom(pg, 17); n17 = contar(pg, ".pdi-mk.nom-der, .pdi-mk.nom-izq")
        ok(f"[{disp}] nombres discretos desde zoom 16, más en el 17", 0 < n16 <= n17 + 5 and n17 > 3, (n16, n17))
        fs = pg.evaluate("() => parseFloat(getComputedStyle(document.querySelector('.pdi-nom')).fontSize)")
        ok(f"[{disp}] los nombres se leen (letra de 12 px o más)", fs >= 12, fs)

        # ---------- 3. iconos coherentes por categoría ----------
        zoom(pg, 15)
        mismos = pg.evaluate("""() => [...document.querySelectorAll('#mapa .pdi')].filter((e) => !e.classList.contains('c-servicios')).every((e) => {
          const c = [...e.classList].find((k) => k.startsWith('c-')).slice(2);
          return e.querySelector('path').getAttribute('d') === document.querySelector(`.chip[data-cat="${c}"] path`)?.getAttribute('d'); })""")
        dibujos = pg.evaluate("""() => { const r = {}; document.querySelectorAll('#mapa .pdi').forEach((e) => { const c = [...e.classList].find((k) => k.startsWith('c-')); const d = e.querySelector('path').getAttribute('d'); if (c !== 'c-servicios') (r[c] ||= new Set()).add(d); }); return Object.values(r).map((s) => s.size); }""")
        ok(f"[{disp}] cada categoría usa un solo icono, el mismo que su botón", mismos and dibujos and max(dibujos) == 1, dibujos)
        fondos = pg.evaluate("() => [...new Set([...document.querySelectorAll('#mapa .pdi:not(.dest)')].map((e) => getComputedStyle(e).backgroundColor))]")
        ok(f"[{disp}] los iconos turísticos no se confunden con los colores de denuncias (fondo blanco o color de categoría)", fondos == ["rgb(255, 255, 255)"], fondos)

        # ---------- 4. tocar un lugar: resaltado y ficha compacta ----------
        pg.evaluate("() => { const p = window.__dmvd.S.lugares.find((x) => x.nombre === 'Teatro Solís'); window.__dmvd.mapa.setView([p.lat, p.lon], 16, { animate: false }); window.__dmvd.mapa.panBy([0, 160], { animate: false }); }"); pg.wait_for_timeout(700)
        mk = pg.locator(".pdi-mk[aria-label^='Teatro Solís']").first
        bb = mk.bounding_box(); x, y = bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2
        (pg.touchscreen.tap(x, y) if disp == "celular" else pg.mouse.click(x, y)); pg.wait_for_timeout(250)
        ok(f"[{disp}] al tocar: el lugar se resalta (se eleva y muestra su nombre) con un pulso breve", mk.evaluate("(e) => e.classList.contains('sel') && e.classList.contains('pulso')") and mk.evaluate("(e) => getComputedStyle(e.querySelector('.pdi')).transform") != "none")
        pg.wait_for_timeout(1000)
        ok(f"[{disp}] el pulso termina solo (sin animaciones continuas)", not mk.evaluate("(e) => e.classList.contains('pulso')") and pg.evaluate("() => document.getAnimations().filter((a) => a.playState === 'running').length") == 0)
        mf = pg.locator("#miniFicha")
        t = mf.inner_text()
        ok(f"[{disp}] ficha compacta: nombre, categoría, foto (con su crédito)", mf.is_visible() and "Teatro Solís" in t and "Teatro" in t and mf.locator(".mf-img img").count() == 1 and "Foto:" in t)
        ok(f"[{disp}] ficha compacta: ver más, cómo llegar y guardar", mf.locator("[data-accion=verFicha]").is_visible() and "google.com/maps" in (mf.locator("a.btn").get_attribute("href") or "") and mf.locator(".mf-fav").is_visible())
        ok(f"[{disp}] ficha compacta: botones de 40 px o más", min(mf.locator("button, a").evaluate_all("(es) => es.map((e) => Math.min(e.getBoundingClientRect().height, e.getBoundingClientRect().width))")) >= 40)
        r_mf = mf.bounding_box(); r_mk = mk.locator(".pdi").bounding_box()
        ok(f"[{disp}] la ficha no tapa el lugar elegido", r_mk["y"] + r_mk["height"] < r_mf["y"] or r_mk["x"] + r_mk["width"] < r_mf["x"])
        if disp == "celular":
            ok("[celular] el panel baja para dejar ver el mapa", pg.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--panel-alto').trim()") == "148px")
        mf.locator(".mf-fav").click(); pg.wait_for_timeout(200)
        ok(f"[{disp}] guardar en favoritos desde la ficha compacta", mf.locator(".mf-fav").get_attribute("aria-pressed") == "true" and "Guardado" in mf.inner_text() and "im-" in (pg.evaluate("() => localStorage.getItem('dmvd:favs')") or ""))
        mf.locator(".mf-fav").click(); pg.wait_for_timeout(200)
        mf.locator("[data-accion=cerrarMini]").click(); pg.wait_for_timeout(400)
        ok(f"[{disp}] al cerrar, el mapa vuelve al estado normal (sin resaltado)", mf.is_hidden() and pg.locator(".pdi-mk.sel").count() == 0 and not pg.evaluate("() => document.documentElement.classList.contains('con-mini')"))
        if disp == "celular":
            ok("[celular] al cerrar, el panel vuelve a su altura", pg.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--panel-alto').trim()") != "148px")
            pg.evaluate("() => document.documentElement.style.setProperty('--panel-alto', '148px')")
        bb = mk.bounding_box(); pg.mouse.click(bb["x"] + 16, bb["y"] + 16); pg.wait_for_timeout(400)
        mf.locator("[data-accion=verFicha]").click(); pg.wait_for_timeout(900)
        ok(f"[{disp}] «Ver más» abre la ficha completa", "#l=" in pg.evaluate("location.hash") and pg.locator("#panelCuerpo .fuente").count() > 0 and mf.is_hidden() and pg.locator(".pdi-mk.sel").count() == 1)
        pg.locator("[data-accion=volver]").first.click(); pg.wait_for_timeout(500)
        ok(f"[{disp}] al volver de la ficha, el resaltado se quita", pg.locator(".pdi-mk.sel").count() == 0)

        # teclado
        pg.locator(".pdi-mk").first.focus(); pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
        ok(f"[{disp}] teclado: Enter en un icono abre la ficha compacta y lleva el foco a «Ver más»", mf.is_visible() and pg.evaluate("() => document.activeElement.dataset.accion") == "verFicha")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        ok(f"[{disp}] teclado: Esc la cierra y el foco vuelve al icono", mf.is_hidden() and pg.evaluate("() => document.activeElement.classList.contains('pdi-mk')"))
        ok(f"[{disp}] los iconos tienen nombre accesible y se pueden usar con teclado", pg.evaluate("() => [...document.querySelectorAll('#mapa .pdi-mk')].every((e) => e.getAttribute('aria-label') && e.tabIndex === 0 && e.getAttribute('role') === 'button')"))

        # ---------- 5. categorías y capas ----------
        zoom(pg, 14)
        pg.locator('.chip[data-cat="gastronomia"]').click(); pg.wait_for_timeout(500)
        cats = pg.evaluate("() => [...new Set([...window.__dmvd.S.mostrados.values()].map((m) => [...m.getElement().querySelector('.pdi').classList].find((k) => k.startsWith('c-'))))]")
        ok(f"[{disp}] elegir «Comer» en zoom intermedio muestra muchos lugares de esa categoría", contar(pg) >= (8 if disp == "celular" else 15) and cats == ["c-gastronomia"], (contar(pg), cats))
        pg.wait_for_timeout(300)
        pg.locator('.chip[data-cat="gastronomia"]').click(); pg.wait_for_timeout(500)
        ok(f"[{disp}] al quitar la categoría vuelven los demás lugares", len(pg.evaluate("() => [...new Set([...window.__dmvd.S.mostrados.values()].map((m) => m.getElement().querySelector('.pdi').className))]")) > 2)
        pg.locator("#btnCapas").click(); pg.wait_for_timeout(200)
        pg.locator('#capasServ [data-capa-sw="comisaria"]').check(); pg.wait_for_timeout(400); pg.keyboard.press("Escape")
        zoom(pg, 15)
        ok(f"[{disp}] servicios encendidos: se ven con su propio icono (comisaría = escudo)", pg.locator("#mapa .pdi.c-servicios").count() > 0)
        pg.locator("#btnCapas").click(); pg.wait_for_timeout(200); pg.locator('#capasServ [data-capa-sw="comisaria"]').uncheck(); pg.wait_for_timeout(300); pg.keyboard.press("Escape")

        # ---------- 6. denuncias: suave, leyenda chica y plegable ----------
        zoom(pg, 13)
        op = pg.evaluate("() => [...document.querySelectorAll('path.zona-seg')].map((e) => +e.getAttribute('fill-opacity'))")
        zoom(pg, 16)
        op16 = pg.evaluate("() => Math.max(...[...document.querySelectorAll('path.zona-seg')].map((e) => +e.getAttribute('fill-opacity')))")
        ok(f"[{disp}] denuncias con colores suaves y transparencia (≤ 0,45 de lejos, ≤ 0,3 de cerca)", op and max(op) <= 0.45 and op16 <= 0.3, (max(op) if op else None, op16))
        ley = pg.locator("#leyendaSeg")
        h0 = ley.bounding_box()["height"]
        plegada = ley.evaluate("(e) => e.classList.contains('plegada')")
        ok(f"[{disp}] leyenda chica e independiente ({'plegada' if disp == 'celular' else 'desplegada'} al entrar)", plegada == (disp == "celular") and (h0 <= 80 if disp == "celular" else h0 <= 140), round(h0))
        ley.locator(".ley-plegar").click(); pg.wait_for_timeout(250)
        ok(f"[{disp}] la leyenda se despliega y se pliega con su botón (con estado anunciado)", ley.evaluate("(e) => e.classList.contains('plegada')") != plegada and ley.locator(".ley-plegar").get_attribute("aria-expanded") == str(plegada).lower())
        ley.locator(".ley-plegar").click(); pg.wait_for_timeout(250)

        # ---------- 7. rendimiento y estabilidad ----------
        tiempos = []
        for z in (13, 14, 15, 16, 17, 14):
            tiempos.append(pg.evaluate("(z) => { const t = performance.now(); window.__dmvd.mapa.setView([-34.9065, -56.1985], z, { animate: false }); return Math.round(performance.now() - t); }", z)); pg.wait_for_timeout(300)
        ok(f"[{disp}] cambiar de zoom es rápido (menos de 150 ms, sin demoras)", max(tiempos) < 150, tiempos)
        pg.evaluate("() => { window.__els = new Map([...window.__dmvd.S.mostrados].map(([id, m]) => [id, m.getElement()])); }")
        pg.evaluate("() => window.__dmvd.mapa.panBy([60, 40], { animate: false })"); pg.wait_for_timeout(400)
        quedan = pg.evaluate("() => [...window.__dmvd.S.mostrados].filter(([id, m]) => window.__els.get(id)).every(([id, m]) => window.__els.get(id) === m.getElement())")
        ok(f"[{disp}] al mover el mapa, los iconos que siguen no se rehacen (sin parpadeos)", quedan)
        pg.wait_for_timeout(1500)
        ok(f"[{disp}] en reposo no queda ninguna animación corriendo (batería)", pg.evaluate("() => document.getAnimations().filter((a) => a.playState === 'running').length") == 0)
        ok(f"[{disp}] sin errores en la consola", not err, err[:3])
        ctx.close()

    # ---------- 8. movimiento reducido ----------
    ctx, pg, err = nueva(b, "celular", reduced_motion="reduce")
    ok("[movimiento reducido] los iconos no tienen transiciones", pg.evaluate("() => getComputedStyle(document.querySelector('.pdi')).transitionDuration.split(',').every((d) => parseFloat(d) === 0)"))
    pg.evaluate("() => { const p = window.__dmvd.S.lugares.find((x) => x.nombre === 'Teatro Solís'); window.__dmvd.mapa.setView([p.lat, p.lon], 16, { animate: false }); window.__dmvd.mapa.panBy([0, 160], { animate: false }); }"); pg.wait_for_timeout(600)
    bb = pg.locator(".pdi-mk[aria-label^='Teatro Solís']").first.bounding_box(); pg.touchscreen.tap(bb["x"] + 16, bb["y"] + 16); pg.wait_for_timeout(100)
    ok("[movimiento reducido] la selección y la ficha funcionan sin animaciones (ni pulso)", pg.locator("#miniFicha").is_visible() and pg.locator(".pdi-mk.pulso").count() == 0
       and pg.evaluate("() => getComputedStyle(document.getElementById('miniFicha')).animationName") == "none")
    pg.locator("[data-accion=cerrarMini]").click(); pg.wait_for_timeout(50)
    ok("[movimiento reducido] la ficha se cierra al instante", pg.locator("#miniFicha").is_hidden())
    ok("[movimiento reducido] sin errores", not err, err[:3])
    ctx.close()

    # ---------- 9. enlace compartido: abre la ficha completa con el lugar resaltado ----------
    ctx = b.new_context(locale="es-UY", **DISP["celular"]); ctx.add_init_script("localStorage.setItem('dmvd:tutorial', JSON.stringify('completo'))")
    pg = ctx.new_page(); pg.goto(URL + "#l=im-cul-72"); pg.wait_for_timeout(2500)
    ok("enlace #l=… abre la ficha completa y resalta el lugar en el mapa", pg.locator("#panelCuerpo .fuente").count() > 0 and pg.locator(".pdi-mk.sel").count() == 1)
    ctx.close()
    # ---------- 10. panel de información ocultable y tutorial con negritas ----------
    for disp in DISP:
        ctx = b.new_context(locale="es-UY", **DISP[disp]); pg = ctx.new_page(); err = []
        pg.on("pageerror", lambda e: err.append(str(e)))
        pg.goto(URL); pg.wait_for_selector(".tut-caja"); pg.wait_for_timeout(400)
        txt = pg.locator(".tut-caja").inner_text()
        ok(f"[{disp}] tutorial: descripciones con negritas y paréntesis (sin asteriscos a la vista)", pg.locator(".tut-desc b").count() >= 3 and "(" in pg.locator(".tut-desc").inner_text() and "**" not in txt)
        pg.locator('.tut-punto[data-i="1"]').click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] tutorial paso 2: lista con negritas", pg.locator(".tut-lista b").count() >= 4 and "**" not in pg.locator(".tut-caja").inner_text())
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        pg.goto(URL + "#b=1"); pg.wait_for_timeout(1500)
        btn = pg.locator("#btnPanel"); h0 = pg.locator("#panel").bounding_box()["height"]
        ok(f"[{disp}] panel: botón «Ocultar» visible, con estado anunciado", btn.is_visible() and btn.get_attribute("aria-expanded") == "true" and "Ocultar" in btn.inner_text())
        izq = pg.evaluate("() => document.getElementById('mapa').getBoundingClientRect().left")
        btn.click(); pg.wait_for_timeout(500)
        h1 = pg.locator("#panel").bounding_box()["height"]
        ok(f"[{disp}] panel oculto: queda solo «Mostrar información» y el mapa se ve entero", pg.locator("#panelCuerpo").is_hidden() and btn.get_attribute("aria-expanded") == "false" and "Mostrar información" in btn.inner_text() and h1 <= 70, round(h1))
        if disp == "escritorio":
            ok("[escritorio] panel oculto: el mapa ocupa también la columna del panel", pg.evaluate("() => document.getElementById('mapa').getBoundingClientRect().left") == 0 and izq > 0)
        else:
            ok("[celular] panel oculto: leyenda y botones bajan junto al panel", pg.locator("#leyendaSeg").bounding_box()["y"] + pg.locator("#leyendaSeg").bounding_box()["height"] > 844 - 52 - 30)
        ok(f"[{disp}] panel oculto: «Mostrar información» se toca bien (40 px o más)", btn.bounding_box()["height"] >= 40)
        btn.click(); pg.wait_for_timeout(500)
        ok(f"[{disp}] «Mostrar información» vuelve a abrir el panel como estaba", pg.locator("#panelCuerpo").is_visible() and abs(pg.locator("#panel").bounding_box()["height"] - h0) < 2 and "Ciudad Vieja" in pg.locator("#panelCuerpo").inner_text())
        btn.click(); pg.wait_for_timeout(300)
        pg.locator('.chip[data-cat="cultura"]').click(); pg.wait_for_timeout(500)
        ok(f"[{disp}] con el panel oculto, filtrar categorías no lo vuelve a abrir (mapa limpio)", pg.locator("#panelCuerpo").is_hidden())
        pg.evaluate("() => window.__dmvd.mapa.setZoom(15, { animate: false })"); pg.wait_for_timeout(500)
        pg.locator("#mapa .pdi-mk").first.focus(); pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
        ok(f"[{disp}] con el panel oculto, la ficha compacta igual se abre", pg.locator("#miniFicha").is_visible() and pg.locator("#panelCuerpo").is_hidden())
        pg.locator("#miniFicha [data-accion=verFicha]").click(); pg.wait_for_timeout(700)
        ok(f"[{disp}] con el panel oculto, «Ver más» lo vuelve a abrir con la ficha", pg.locator("#panelCuerpo").is_visible() and pg.locator("#panelCuerpo .fuente").count() > 0)
        ok(f"[{disp}] panel ocultable: sin errores", not err, err[:2])
        ctx.close()
    b.close()

print(f"\nRESULTADO: {sum(RES)}/{len(RES)} pruebas OK")
sys.exit(0 if all(RES) else 1)
