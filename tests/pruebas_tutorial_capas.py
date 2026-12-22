"""Pruebas de la guía de bienvenida (3 pasos, solo si la persona no empezó a usar la app) y de las capas
(diciembre 2026: al entrar todo apagado, también el mapa de denuncias, que es opcional).
Uso: python3 tests/servir.py app 8790 &   y luego   python3 tests/pruebas_tutorial_capas.py http://127.0.0.1:8790/"""
import json, os, sys
from playwright.sync_api import sync_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/").rstrip("/") + "/?prueba"
APP = os.path.join(os.path.dirname(__file__), "..", "app")
PNG = open(os.path.join(APP, "img", "icono-192.png"), "rb").read()
L = json.load(open(os.path.join(APP, "data", "lugares.json")))["lugares"]
SERV = ["comisaria", "hospital", "farmacia", "banio", "supermercado", "cajero", "cambio", "alojamiento", "alquiler_autos", "alquiler_bici", "estacionamiento", "terminal", "info_turistica"]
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
        # primera visita sin tocar nada: aparece la guía; el mapa arranca limpio y sin denuncias
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.goto(URL); pg.wait_for_selector(".tut-caja", timeout=20000); pg.wait_for_timeout(500)
        ok(f"[{disp}] primera visita sin tocar nada: aparece la guía", pg.locator(".tut-caja[role=dialog][aria-modal=true]").count() == 1 and "Bienvenido a Montevideo" in pg.locator(".tut-caja").inner_text())
        ok(f"[{disp}] al entrar: mapa de denuncias apagado (sin zonas ni leyenda)", zonas(pg) == 0 and pg.locator("#leyendaSeg").is_hidden())
        ok(f"[{disp}] al entrar: servicios y paradas apagados y el mapa limpio de lejos", servicios_en_mapa(pg) == 0 and pg.locator(".parada-mk").count() == 0 and pg.locator("#mapa .pdi-mk").count() == 0)
        ok(f"[{disp}] indicador de progreso y puntos (3 pasos)", pg.locator("#tutPaso").inner_text() == "Paso 1 de 3" and pg.locator(".tut-punto").count() == 3)
        pasos = []
        for k in range(2): sig(pg); pasos.append(pg.locator("#tutPaso").inner_text())
        ok(f"[{disp}] «Siguiente» recorre los 3 pasos", pasos == ["Paso 2 de 3", "Paso 3 de 3"], pasos)
        ok(f"[{disp}] al cambiar de paso el foco va al título (lectores de pantalla)", pg.evaluate("() => document.activeElement.id") == "tutTitulo")
        ok(f"[{disp}] último paso: «Empezar»", pg.locator('[data-tut="fin"]').inner_text() == "Empezar")
        ok(f"[{disp}] paso 3: la ubicación no se pide sola (solo si la persona toca el botón)", pg.evaluate("() => window.__pidioUbic") == 0 and "Activar ubicación" in pg.locator(".tut-caja").inner_text())
        pg.locator('.tut-punto[data-i="0"]').click(); pg.wait_for_timeout(250)
        ok(f"[{disp}] avanzar libremente con los puntos", pg.locator("#tutPaso").inner_text() == "Paso 1 de 3" and pg.locator('.tut-punto[data-i="0"][aria-current="step"]').count() == 1)
        pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(250)
        ok(f"[{disp}] teclado: flechas", pg.locator("#tutPaso").inner_text() == "Paso 2 de 3")
        pg.locator('.tut-pie [data-tut="ant"]').click(); pg.wait_for_timeout(250)
        ok(f"[{disp}] anterior", pg.locator("#tutPaso").inner_text() == "Paso 1 de 3")
        ok(f"[{disp}] sin textos cortados ni botones superpuestos en la guía", not cortados(pg, ".tut-caja") and not superpuestos(pg, ".tut-caja"), (cortados(pg, ".tut-caja")[:3], superpuestos(pg, ".tut-caja")[:3]))
        pg.locator('.tut-punto[data-i="2"]').click(); pg.wait_for_timeout(250)
        pg.locator('[data-tut="fin"]').click(); pg.wait_for_timeout(400)
        ok(f"[{disp}] completar: se cierra y queda guardado", pg.locator(".tutorial").count() == 0 and pg.evaluate("() => localStorage.getItem('dmvd:tutorial')") == '"completo"')
        pg.reload(); pg.wait_for_selector(".chip"); pg.wait_for_timeout(2500)
        ok(f"[{disp}] al volver no aparece la guía", pg.locator(".tutorial").count() == 0)
        pg.locator("#btnMenu").click(); pg.wait_for_timeout(250)
        pg.locator('#menu [data-accion="tutorial"]').click(); pg.wait_for_selector(".tut-caja")
        ok(f"[{disp}] «¿Cómo se usa?» en el menú la vuelve a abrir", pg.locator("#tutPaso").inner_text() == "Paso 1 de 3" and pg.locator("#menu").is_hidden())
        pg.locator('[data-tut="cerrar"]').click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] cerrar con ×", pg.locator(".tutorial").count() == 0)
        pg.locator("#btnMenu").click(); pg.locator('#menu [data-accion="tutorial"]').click(); pg.wait_for_selector(".tut-caja")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        ok(f"[{disp}] cerrar con Escape", pg.locator(".tutorial").count() == 0)
        ctx.close()

        # si la persona ya empezó a usar la app (escribe en el buscador), la guía no le tapa la pantalla
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.goto(URL); pg.wait_for_selector("#buscar"); pg.locator("#buscar").click(); pg.keyboard.type("robo", delay=40); pg.wait_for_timeout(2500)
        ok(f"[{disp}] si ya está buscando, la guía no aparece", pg.locator(".tutorial").count() == 0 and pg.locator("#sugerencias li").count() > 0)
        ctx.close()

        # omitir
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.goto(URL); pg.wait_for_selector(".tut-caja"); pg.locator('[data-tut="omitir"]').first.click(); pg.wait_for_timeout(300)
        ok(f"[{disp}] saltar: se cierra y no vuelve a aparecer sola", pg.locator(".tutorial").count() == 0 and pg.evaluate("() => localStorage.getItem('dmvd:tutorial')") == '"omitido"')
        pg.reload(); pg.wait_for_selector(".chip"); pg.wait_for_timeout(2500)
        ok(f"[{disp}] saltar: al volver no aparece", pg.locator(".tutorial").count() == 0)
        # capas desde el panel de capas
        pg.wait_for_function("() => window.__dmvd.S.lugares.some((p) => p.sub === 'cajero')", timeout=15000)
        pg.locator("#btnCapas").click(); pg.wait_for_timeout(200)
        ok(f"[{disp}] panel de capas: todo desactivado al entrar (en texto, no solo color)", pg.locator('#capasServ [data-capa-fila="seg"] .estado').inner_text() == "Desactivada"
           and pg.locator('#capasServ [data-capa-fila="comisaria"] .estado').inner_text() == "Desactivada" and pg.locator('#capasServ input[role="switch"]:checked').count() == 0)
        ok(f"[{disp}] panel de capas: interruptores con nombre, ícono y estado, anunciados como «switch»", pg.locator('#capasServ input[role="switch"]').count() == len(SERV) + 2 and pg.locator("#capasServ .capa-sw .ic svg").count() == len(SERV) + 2)
        for k in SERV:
            pg.locator(f'#capasServ [data-capa-sw="{k}"]').check(); pg.wait_for_timeout(200)
            on = servicios_en_mapa(pg)
            pg.locator(f'#capasServ [data-capa-sw="{k}"]').uncheck(); pg.wait_for_timeout(200)
            ok(f"[{disp}] capa {k}: aparece y desaparece del mapa", on > 0 and servicios_en_mapa(pg) == 0, on)
        pg.locator("#chkSeg").check(); pg.wait_for_selector(".leaflet-seguridad-pane path.leaflet-interactive"); pg.wait_for_timeout(300)
        ok(f"[{disp}] el mapa de denuncias se puede prender (opcional)", zonas(pg) == 62 and pg.locator("#leyendaSeg").is_visible())
        pg.locator("#btnCapas").click() if pg.locator("#panelCapas").is_hidden() else None
        pg.locator("#chkSeg").uncheck(); pg.wait_for_timeout(400)
        ok(f"[{disp}] y apagar", zonas(pg) == 0 and pg.locator("#leyendaSeg").is_hidden())
        pg.locator('#capasServ [data-capa-sw="comisaria"]').check(); pg.wait_for_timeout(300)
        ok(f"[{disp}] prender comisarías actualiza el estado", pg.locator('#capasServ [data-capa-fila="comisaria"] .estado').inner_text() == "Activada")
        pg.locator('#capasServ [data-capa-sw="paradas"]').check(); pg.wait_for_timeout(300)
        ok(f"[{disp}] paradas sin acercar: dice que hay que acercar el mapa", "acercá el mapa" in pg.locator('#capasServ [data-capa-fila="paradas"] .info').inner_text())
        st = pg.evaluate("() => JSON.parse(localStorage.getItem('dmvd:capas'))")
        ok(f"[{disp}] la selección se guarda en el dispositivo", st["v"] == 2 and st["serv"]["comisaria"] and st["paradas"] and not st["seg"])
        ok(f"[{disp}] sin textos cortados ni controles superpuestos en el panel de capas", not cortados(pg, "#panelCapas") and not superpuestos(pg, "#panelCapas"), (cortados(pg, "#panelCapas")[:3], superpuestos(pg, "#panelCapas")[:3]))
        pg.reload(); pg.wait_for_selector(".chip"); pg.wait_for_timeout(1500)
        ok(f"[{disp}] al volver se mantienen las capas elegidas", servicios_en_mapa(pg) == sum(1 for p in L if p["sub"] == "comisaria") and zonas(pg) == 0)
        pg.locator("#btnCapas").click(); pg.wait_for_timeout(200)
        pg.locator('#panelCapas [data-accion="restablecerCapas"]').click(); pg.wait_for_timeout(400)
        ok(f"[{disp}] restablecer: todo apagado otra vez", servicios_en_mapa(pg) == 0 and not pg.locator('#capasServ [data-capa-sw="paradas"]').is_checked() and not pg.locator("#chkSeg").is_checked())
        ctx.close()

        # quien tenía guardado el mapa de denuncias prendido (versión anterior): ahora arranca apagado
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.add_init_script("localStorage.setItem('dmvd:tutorial', '\"completo\"'); localStorage.setItem('dmvd:capas', JSON.stringify({v:1,seg:true,paradas:false,serv:{}}))")
        pg.goto(URL); pg.wait_for_selector(".chip"); pg.wait_for_timeout(1500)
        ok(f"[{disp}] preferencia vieja con denuncias prendidas: ahora arranca apagado", zonas(pg) == 0 and pg.locator("#leyendaSeg").is_hidden())
        ctx.close()

        # llega por un enlace compartido: no se le tapa la ficha
        ctx, pg, e = nueva(b, movil); todos.append(e)
        pg.goto(URL + "#l=" + L[0]["id"]); pg.wait_for_selector("#panelCuerpo .fuente"); pg.wait_for_timeout(2500)
        ok(f"[{disp}] enlace compartido: la guía no tapa la ficha", pg.locator(".tutorial").count() == 0)
        ctx.close()

    # carga liviana: el tutorial no se descarga si no se usa
    ctx, pg, e = nueva(b, True); pedidos = []; pg.on("request", lambda r: pedidos.append(r.url))
    pg.add_init_script("localStorage.setItem('dmvd:tutorial', '\"visto\"')")
    pg.goto(URL); pg.wait_for_selector(".chip"); pg.wait_for_timeout(2500)
    ok("el código de la guía no se descarga si no se abre", not any("tutorial.js" in u for u in pedidos))
    ctx.close()
    # accesibilidad
    ctx, pg, e = nueva(b, False); todos.append(e)
    pg.goto(URL); pg.wait_for_selector(".tut-caja"); pg.wait_for_timeout(300)
    sin_nombre = pg.evaluate("() => [...document.querySelectorAll('.tut-caja button')].filter(x => !(x.innerText.trim() || x.getAttribute('aria-label'))).length")
    ok("guía: todos los botones tienen nombre accesible", sin_nombre == 0)
    for _ in range(12): pg.keyboard.press("Tab")
    ok("guía: el foco con Tab no se escapa del diálogo", pg.evaluate("() => !!document.activeElement.closest('.tut-caja')"))
    ctx.close()
    # la guía en los cinco idiomas
    for loc, tit in (("en-US", "Welcome to Montevideo"), ("pt-BR", "Bem-vindo a Montevidéu"), ("fr-FR", "Bienvenue à Montevideo"), ("zh-CN", "欢迎来到蒙得维的亚")):
        ctx = b.new_context(viewport={"width": 390, "height": 844}, locale=loc); pg = ctx.new_page(); pg.goto(URL); pg.wait_for_selector(".tut-caja", timeout=20000)
        ok(f"guía en {loc}", tit in pg.locator(".tut-caja").inner_text()); ctx.close()

    errs = [x for e in todos for x in e if "favicon" not in x]
    ok("sin errores en la consola", not errs, errs[:3])
    b.close()

fallas = [c for c in RES if not c]
print(f"\nRESULTADO: {len(RES) - len(fallas)}/{len(RES)} pruebas OK")
sys.exit(1 if fallas else 0)
