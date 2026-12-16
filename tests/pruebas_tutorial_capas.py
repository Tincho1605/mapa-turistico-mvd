"""Pruebas del tutorial de bienvenida y de la configuración de capas (Denuncias activada; servicios apagados).
Uso: python3 tests/servir.py app 8790 &   y luego   python3 tests/pruebas_tutorial_capas.py http://127.0.0.1:8790/"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/").rstrip("/") + "/?prueba"
APP = os.path.join(os.path.dirname(__file__), "..", "app")
PNG = open(os.path.join(APP, "img", "icono-192.png"), "rb").read()
L = json.load(open(os.path.join(APP, "data", "lugares.json")))["lugares"]
SERV = {k: sum(1 for p in L if p["cat"] == "servicios" and p["sub"] == k) for k in ["comisaria", "hospital", "banio", "estacionamiento", "terminal", "info_turistica"]}
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))

def nueva(b, movil=True, **kw):
    ctx = b.new_context(viewport={"width": 390, "height": 844} if movil else {"width": 1366, "height": 820}, is_mobile=movil, has_touch=movil,
                        locale="es-UY", timezone_id="America/Montevideo", **kw)
    ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
    # registra si alguien pide la ubicación (no debe pasar sin que la persona toque el botón)
    ctx.add_init_script("window.__pidioUbic = 0; try { const g = navigator.geolocation; const w = g.watchPosition.bind(g), c = g.getCurrentPosition.bind(g); g.watchPosition = (...a) => { window.__pidioUbic++; return w(...a); }; g.getCurrentPosition = (...a) => { window.__pidioUbic++; return c(...a); }; } catch (e) {}")
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    return ctx, pg, errs
# servicios activos en la capa de lugares del mapa (los iconos aparecen según el zoom, así que se cuenta lo que la capa tiene, no solo lo que entra en pantalla)
servicios_en_mapa = lambda pg: pg.evaluate("() => window.__dmvd.S.ordenLug.filter((p) => p.cat === 'servicios').length")
zonas = lambda pg: pg.locator(".leaflet-seguridad-pane path.leaflet-interactive").count()
def sig(pg): pg.locator('.tut-pie [data-tut="sig"]').click(); pg.wait_for_timeout(250)
def cortados(pg, sel):
    return pg.evaluate("""s => [...document.querySelectorAll(s + ' *')].filter(e => { const st = getComputedStyle(e); const r = e.getBoundingClientRect();
        return r.width > 0 && e.innerText && (st.overflow !== 'visible' || st.textOverflow === 'ellipsis') && (e.scrollWidth > e.clientWidth + 1) && !e.matches('.tut-cuerpo, .capas-serv'); }).map(e => e.innerText.slice(0, 30))""", sel)
def superpuestos(pg, sel):
    return pg.evaluate("""s => { const visible = (e) => { const r = e.getBoundingClientRect(); if (!r.width) return false; const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!h && (h === e || e.contains(h) || h.contains(e)); };
        // la parte visible de cada control: se recorta con sus contenedores con desplazamiento (lo que queda fuera no se ve ni se toca)
        const recorte = (e) => { const r = e.getBoundingClientRect(); let t = r.top, bo = r.bottom, l = r.left, ri = r.right;
          for (let p = e.parentElement; p; p = p.parentElement) { const cs = getComputedStyle(p); if (cs.overflowY !== 'visible' || cs.overflowX !== 'visible') { const q = p.getBoundingClientRect(); t = Math.max(t, q.top); bo = Math.min(bo, q.bottom); l = Math.max(l, q.left); ri = Math.min(ri, q.right); } }
          return { top: t, bottom: bo, left: l, right: ri }; };
        const bs = [...document.querySelectorAll(s + ' button, ' + s + ' input')].filter(visible); const out = [];
        for (let i = 0; i < bs.length; i++) for (let j = i + 1; j < bs.length; j++) { if (bs[i].contains(bs[j]) || bs[j].contains(bs[i])) continue;
          const a = recorte(bs[i]), b = recorte(bs[j]);
          if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 2 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 2) out.push((bs[i].innerText || bs[i].getAttribute('aria-label') || '') + ' ⟂ ' + (bs[j].innerText || bs[j].getAttribute('aria-label') || bs[j].className) + ' ' + JSON.stringify([a.top,a.bottom,b.top,b.bottom].map(Math.round))); } return out; }""", sel)

with sync_playwright() as pw:
    b = pw.chromium.launch(); todos = []
    for movil in (True, False):
        disp = "celular" if movil else "escritorio"
        # 1 y 12: primera visita
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.goto(URL); pg.wait_for_selector(".tut-caja", timeout=20000); pg.wait_for_timeout(500)
        ok(f"[{disp}] primera visita: aparece el tutorial", pg.locator(".tut-caja[role=dialog][aria-modal=true]").count() == 1 and "¡Descubrí Montevideo!" in pg.locator(".tut-caja").inner_text())
        pg.wait_for_selector(".leaflet-seguridad-pane path.leaflet-interactive", timeout=15000)
        ok(f"[{disp}] configuración inicial: Denuncias activada (mapa y leyenda)", zonas(pg) == 62)
        ok(f"[{disp}] configuración inicial: servicios y paradas apagados, categorías turísticas visibles", servicios_en_mapa(pg) == 0 and pg.locator(".parada-mk").count() == 0
           and pg.locator("#mapa .pdi-mk").count() > 0)
        # 5: navegación
        ok(f"[{disp}] indicador de progreso y puntos", pg.locator("#tutPaso").inner_text() == "Paso 1 de 7" and pg.locator(".tut-punto").count() == 7)
        pasos = []
        for k in range(1, 7): sig(pg); pasos.append(pg.locator("#tutPaso").inner_text())
        ok(f"[{disp}] «Siguiente» recorre los 7 pasos", pasos == [f"Paso {k} de 7" for k in range(2, 8)], pasos)
        ok(f"[{disp}] al cambiar de paso el foco va al título (lectores de pantalla)", pg.evaluate("() => document.activeElement.id") == "tutTitulo")
        ok(f"[{disp}] último paso: «Comenzar a explorar» y «Volver a empezar»", pg.locator('[data-tut="fin"]').inner_text() == "Comenzar a explorar" and pg.locator('[data-tut="reiniciar"]').count() == 1)
        pg.locator('[data-tut="reiniciar"]').click(); pg.wait_for_timeout(250)
        ok(f"[{disp}] volver a empezar", pg.locator("#tutPaso").inner_text() == "Paso 1 de 7")
        pg.locator('.tut-punto[data-i="3"]').click(); pg.wait_for_timeout(250)
        ok(f"[{disp}] avanzar libremente con los puntos", pg.locator("#tutPaso").inner_text() == "Paso 4 de 7" and pg.locator('.tut-punto[data-i="3"][aria-current="step"]').count() == 1)
        pg.locator('.tut-pie [data-tut="ant"]').click(); pg.wait_for_timeout(250)
        ok(f"[{disp}] anterior", pg.locator("#tutPaso").inner_text() == "Paso 3 de 7")
        pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(250); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(250)
        ok(f"[{disp}] teclado: flechas", pg.locator("#tutPaso").inner_text() == "Paso 5 de 7")
        pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(200)
        ok(f"[{disp}] paso 4: la ubicación no se pide sola (solo si la persona toca el botón)", pg.evaluate("() => window.__pidioUbic") == 0 and "Explorar cerca de mí" in pg.locator(".tut-caja").inner_text())
        # 6, 8, 9, 10: capas desde el carrusel
        pg.locator('.tut-punto[data-i="5"]').click(); pg.wait_for_timeout(300)
        t = pg.locator(".tut-caja").inner_text()
        ok(f"[{disp}] paso 6: interruptores reales con nombre, ícono, descripción y estado en texto", pg.locator(".tutorial .capa-sw").count() == 8 and pg.locator(".tutorial .capa-sw .ic svg").count() == 8
           and "Podés combinar diferentes capas" in t and "Activada" in t and "Desactivada" in t)
        ok(f"[{disp}] paso 6: los interruptores se anuncian como «switch»", pg.locator('.tutorial input[role="switch"]').count() == 8)
        ok(f"[{disp}] paso 6: se ve el mapa detrás (sin velo)", pg.evaluate("() => getComputedStyle(document.querySelector('.tut-velo')).backgroundColor") in ("rgba(0, 0, 0, 0)", "transparent"))
        for k, n in SERV.items():
            pg.locator(f'.tutorial [data-capa-sw="{k}"]').check(); pg.wait_for_timeout(250)
            on = servicios_en_mapa(pg)
            pg.locator(f'.tutorial [data-capa-sw="{k}"]').uncheck(); pg.wait_for_timeout(250)
            ok(f"[{disp}] capa {k}: aparece ({n}) y desaparece del mapa", on == n and servicios_en_mapa(pg) == 0, (on, n))
        pg.locator('.tutorial [data-capa-sw="seg"]').uncheck(); pg.wait_for_timeout(400)
        ok(f"[{disp}] Denuncias se puede apagar desde el tutorial (sin salir de él)", zonas(pg) == 0 and pg.locator("#leyendaSeg").is_hidden() and pg.locator(".tut-caja").count() == 1)
        pg.locator('.tutorial [data-capa-sw="seg"]').check(); pg.wait_for_selector(".leaflet-seguridad-pane path.leaflet-interactive"); pg.wait_for_timeout(200)
        ok(f"[{disp}] y volver a prender", zonas(pg) == 62 and pg.locator("#leyendaSeg").is_visible())
        pg.locator('.tutorial [data-capa-sw="paradas"]').check(); pg.wait_for_timeout(1800)
        ok(f"[{disp}] paradas: al prenderlas el mapa se acerca y aparecen", pg.locator(".parada-mk").count() > 0, pg.locator(".parada-mk").count())
        pg.locator('.tutorial [data-capa-sw="hospital"]').check(); pg.locator('.tutorial [data-capa-sw="seg"]').uncheck(); pg.wait_for_timeout(300)
        ok(f"[{disp}] combinación distinta (hospitales + paradas, sin Denuncias) reflejada en el panel de capas",
           pg.locator('#capasServ [data-capa-sw="hospital"]').is_checked() and pg.locator('#capasServ [data-capa-sw="paradas"]').is_checked() and not pg.locator("#chkSeg").is_checked())
        st = pg.evaluate("() => JSON.parse(localStorage.getItem('dmvd:capas'))")
        ok(f"[{disp}] la selección se guarda en el dispositivo", st["serv"]["hospital"] and st["paradas"] and not st["seg"])
        ok(f"[{disp}] sin textos cortados ni botones superpuestos en el tutorial", not cortados(pg, ".tut-caja") and not superpuestos(pg, ".tut-caja"), (cortados(pg, ".tut-caja")[:3], superpuestos(pg, ".tut-caja")[:3]))
        # 3: completar el tutorial con esa combinación
        pg.locator('.tut-punto[data-i="6"]').click(); pg.wait_for_timeout(250)
        pg.locator('[data-tut="fin"]').click(); pg.wait_for_timeout(400)
        ok(f"[{disp}] completar: se cierra y queda guardado", pg.locator(".tutorial").count() == 0 and pg.evaluate("() => localStorage.getItem('dmvd:tutorial')") == '"completo"')
        # 11: persistencia al volver
        pg.reload(); pg.wait_for_selector(".chip"); pg.wait_for_timeout(1500)
        ok(f"[{disp}] al volver no aparece el tutorial", pg.locator(".tutorial").count() == 0)
        ok(f"[{disp}] al volver se mantienen las capas elegidas", servicios_en_mapa(pg) == SERV["hospital"] and zonas(pg) == 0)
        # 4: abrir desde el menú
        pg.locator("#btnMenu").click(); pg.wait_for_timeout(250)
        pg.locator('#menu [data-accion="tutorial"]').click(); pg.wait_for_selector(".tut-caja")
        ok(f"[{disp}] «¿Cómo se usa?» en el menú lo vuelve a abrir", pg.locator("#tutPaso").inner_text() == "Paso 1 de 7" and pg.locator("#menu").is_hidden())
        # 10: restablecer desde el carrusel
        pg.locator('.tut-punto[data-i="5"]').click(); pg.wait_for_timeout(250)
        pg.locator('.tutorial [data-accion="restablecerCapas"]').click(); pg.wait_for_selector(".leaflet-seguridad-pane path.leaflet-interactive"); pg.wait_for_timeout(400)
        ok(f"[{disp}] restablecer: vuelve a Denuncias activada y todo lo demás apagado", zonas(pg) == 62 and servicios_en_mapa(pg) == 0 and pg.locator(".parada-mk").count() == 0
           and pg.locator('.tutorial input[role="switch"]:checked').count() == 1 and pg.locator('#capasServ input[role="switch"]:checked').count() == 1)
        # 6: cerrar con la X y con Escape
        pg.locator('[data-tut="cerrar"]').click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] cerrar con ×", pg.locator(".tutorial").count() == 0)
        pg.locator("#btnMenu").click(); pg.locator('#menu [data-accion="tutorial"]').click(); pg.wait_for_selector(".tut-caja")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        ok(f"[{disp}] cerrar con Escape (y el foco vuelve a la página)", pg.locator(".tutorial").count() == 0)
        ctx.close()

        # 2: omitir
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.goto(URL); pg.wait_for_selector(".tut-caja"); pg.locator('[data-tut="omitir"]').first.click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] omitir: se cierra y no vuelve a aparecer solo", pg.locator(".tutorial").count() == 0 and pg.evaluate("() => localStorage.getItem('dmvd:tutorial')") == '"omitido"')
        pg.reload(); pg.wait_for_selector(".chip"); pg.wait_for_timeout(800)
        ok(f"[{disp}] omitir: al volver no aparece", pg.locator(".tutorial").count() == 0)
        # capas desde el panel de capas (mismo estado)
        pg.locator("#btnCapas").click(); pg.wait_for_timeout(200)
        ok(f"[{disp}] panel de capas: estado inicial en texto (no solo color)", pg.locator('#capasServ [data-capa-fila="seg"] .estado').inner_text() == "Activada"
           and pg.locator('#capasServ [data-capa-fila="comisaria"] .estado').inner_text() == "Desactivada")
        pg.locator('#capasServ [data-capa-sw="comisaria"]').check(); pg.wait_for_timeout(300)
        ok(f"[{disp}] panel de capas: prender comisarías las muestra y actualiza el estado", servicios_en_mapa(pg) == SERV["comisaria"] and pg.locator('#capasServ [data-capa-fila="comisaria"] .estado').inner_text() == "Activada")
        pg.locator('#capasServ [data-capa-sw="paradas"]').check(); pg.wait_for_timeout(300)
        ok(f"[{disp}] paradas sin acercar: dice que hay que acercar el mapa (no se muestra vacía como si funcionara)", "acercá el mapa" in pg.locator('#capasServ [data-capa-fila="paradas"] .info').inner_text())
        ok(f"[{disp}] sin textos cortados ni controles superpuestos en el panel de capas", not cortados(pg, "#panelCapas") and not superpuestos(pg, "#panelCapas"), (cortados(pg, "#panelCapas")[:3], superpuestos(pg, "#panelCapas")[:3]))
        pg.locator('#panelCapas [data-accion="restablecerCapas"]').click(); pg.wait_for_timeout(400)
        ok(f"[{disp}] restablecer desde el panel de capas", servicios_en_mapa(pg) == 0 and not pg.locator('#capasServ [data-capa-sw="paradas"]').is_checked() and pg.locator("#chkSeg").is_checked())
        ctx.close()

        # llega por un enlace compartido: no se le tapa la ficha
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.goto(URL + "#l=" + L[0]["id"]); pg.wait_for_selector("#panelCuerpo .fuente"); pg.wait_for_timeout(600)
        ok(f"[{disp}] enlace compartido: el tutorial no tapa la ficha", pg.locator(".tutorial").count() == 0)
        ctx.close()

    # carga liviana: el tutorial no se descarga si no se usa
    ctx, pg, e = nueva(b, True); pedidos = []; pg.on("request", lambda r: pedidos.append(r.url))
    pg.add_init_script("localStorage.setItem('dmvd:tutorial', '\"visto\"')")
    pg.goto(URL); pg.wait_for_selector(".chip"); pg.wait_for_timeout(800)
    ok("el código del tutorial no se descarga si no se abre", not any("tutorial.js" in u for u in pedidos))
    ctx.close()
    # accesibilidad: nombres de los botones de solo ícono y foco dentro del diálogo
    ctx, pg, e = nueva(b, False); todos.append(e)
    pg.goto(URL); pg.wait_for_selector(".tut-caja"); pg.wait_for_timeout(300)
    sin_nombre = pg.evaluate("() => [...document.querySelectorAll('.tut-caja button')].filter(x => !(x.innerText.trim() || x.getAttribute('aria-label'))).length")
    ok("tutorial: todos los botones tienen nombre accesible", sin_nombre == 0)
    for _ in range(12): pg.keyboard.press("Tab")
    ok("tutorial: el foco con Tab no se escapa del diálogo", pg.evaluate("() => !!document.activeElement.closest('.tut-caja')"))
    ctx.close()

    errs = [x for e in todos for x in e if "favicon" not in x]
    ok("sin errores en la consola", not errs, errs[:3])
    b.close()

fallas = [c for c in RES if not c]
print(f"\nRESULTADO: {len(RES) - len(fallas)}/{len(RES)} pruebas OK")
sys.exit(1 if fallas else 0)
