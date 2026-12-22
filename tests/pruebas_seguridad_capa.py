"""Pruebas de la capa «Información de seguridad» (mapa de denuncias).
Uso: python3 tests/servir.py app 8790 &   y luego   python3 tests/pruebas_seguridad_capa.py http://127.0.0.1:8790/

Los números se comparan con un cálculo hecho acá, en Python, sobre los mismos archivos publicados
(app/data/seguridad/*.json). Esos archivos se verifican contra el CSV oficial con scripts/seguridad_verificar.py.
No se usan datos inventados: el caso «faltan datos» se prueba bloqueando la descarga."""
import json, os, re, sys, collections
from playwright.sync_api import sync_playwright

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8790/").rstrip("/") + "/?prueba"
APP = os.path.join(os.path.dirname(__file__), "..", "app")
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))
PNG = open(os.path.join(APP, "img", "icono-192.png"), "rb").read()
B = json.load(open(os.path.join(APP, "data", "seguridad", "barrios.json")))
S = json.load(open(os.path.join(APP, "data", "seguridad", "seccionales.json")))
M = B["meta"]["meses"]; N = len(M)
def suma(arr, a, b, frs=range(5), dis=range(3)): return sum(arr[m * 15 + f * 3 + d] for m in range(a, b + 1) for f in frs for d in dis)
fmt = lambda n: f"{n:,}".replace(",", ".")

# ---------- datos publicados ----------
ok("datos: 10 años de meses consecutivos hasta el último mes disponible", N == 120 and M[-1] == B["meta"]["disponible"]["hasta"])
ok("datos: 62 barrios con rapiñas, hurtos y lesiones; 25 seccionales con homicidios",
   len(B["barrios"]) == 62 and all(set(v) == {"rap", "hur", "les"} for v in B["barrios"].values()) and len(S["seccionales"]) == 25)
ok("datos: violencia doméstica solo como total de la ciudad (no por barrio)", "vd" in B["ciudad"] and not any("vd" in v for v in B["barrios"].values()))
ok("datos: sin abigeato", "abi" not in json.dumps(list(B["ciudad"])) )
ok("datos: sin casos individuales, direcciones ni coordenadas de hechos",
   not re.search(r'"(lat|lon|direccion|ID_EVENTO|ID_VICTIMA)"', open(os.path.join(APP, "data", "seguridad", "barrios.json")).read()))
ok("datos: hurtos sin hora quedan como «sin hora» (no se inventa franja)",
   sum(suma(v["hur"], 0, N - 1, frs=[4]) for v in B["barrios"].values()) > 0 and B["meta"]["con_hora_pct"]["hur"] < 30)
ok("datos: población 2023 y superficie para los 62 barrios", all(i["pob2023"] > 0 and i["km2"] > 0 for i in B["info"].values()))

def nueva(b, **kw):
    ctx = b.new_context(locale="es-UY", timezone_id="America/Montevideo", **kw)
    # estas pruebas son de antes del tutorial y de la capa de Denuncias activada al inicio: se simula a alguien que ya vio la guía y la apagó
    ctx.add_init_script("try{if(!localStorage.getItem('dmvd:tutorial'))localStorage.setItem('dmvd:tutorial',JSON.stringify('visto'));if(!localStorage.getItem('dmvd:capas'))localStorage.setItem('dmvd:capas',JSON.stringify({v:1,seg:false,paradas:false,serv:{}}))}catch(e){}")
    ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
    pg = ctx.new_page(); errs = []; pedidos = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: pedidos.append(r.url))
    return ctx, pg, errs, pedidos

def activar(pg):
    pg.locator("#btnCapas").click(); pg.locator("#chkSeg").check(); pg.wait_for_selector(".leaflet-seguridad-pane path.leaflet-interactive"); pg.wait_for_timeout(400)
def clic(pg, k, v): pg.locator(f'#panelCuerpo [data-seg="{k}"][data-val="{v}"]').click(); pg.wait_for_timeout(350)
def rellenos(pg): return collections.Counter(pg.eval_on_selector_all(".leaflet-seguridad-pane path.leaflet-interactive", "ps => ps.map(p => p.getAttribute('fill'))"))
def total_mvd(pg):
    t = pg.locator("#panelCuerpo .seg-total").inner_text(); return int(re.search(r"Montevideo: ([\d.]+)", t).group(1).replace(".", ""))

# Los lugares siguen en la capa del mapa: de lejos (zoom ≤ 12) el mapa queda limpio con la pista «Acercá…»; al acercar aparecen.
def lugares_siguen(pg):
    hay = pg.evaluate("() => window.__dmvd.S.ordenLug.filter((p) => p.cat !== 'servicios').length") > 0
    if pg.evaluate("() => window.__dmvd.mapa.getZoom()") <= 13:   # diciembre 2026: limpio hasta el zoom 13
        lejos_ok = pg.locator("#mapa .pdi-mk").count() == 0 and pg.locator("#pistaZoom").is_visible()
        pg.evaluate("() => window.__dmvd.mapa.setZoom(15, { animate: false })"); pg.wait_for_timeout(500)
        return hay and lejos_ok and pg.locator("#mapa .pdi-mk").count() > 0
    return hay and pg.locator("#mapa .pdi-mk").count() > 0

with sync_playwright() as pw:
    b = pw.chromium.launch(); todos = []

    # ---------- apagada por defecto, carga diferida ----------
    ctx, pg, e, pedidos = nueva(b, viewport={"width": 390, "height": 844}); todos.append(e)
    pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(800)
    ok("apagada al entrar: sin capa ni leyenda", pg.locator(".leaflet-seguridad-pane path").count() == 0 and pg.locator("#leyendaSeg").is_hidden())
    ok("carga diferida: los datos de seguridad no se descargan si no se usan", not any("/data/seguridad/" in u for u in pedidos))
    activar(pg)
    ok("al activar: 62 barrios coloreados y leyenda visible", pg.locator(".leaflet-seguridad-pane path.leaflet-interactive").count() == 62 and pg.locator("#leyendaSeg").is_visible())
    ok("los lugares turísticos siguen en el mapa (de lejos limpio; al acercar aparecen sobre las zonas)", lugares_siguen(pg))
    ok("en el celular el panel queda bajo y deja ver el mapa", pg.evaluate("() => parseInt(getComputedStyle(document.documentElement).getPropertyValue('--panel-alto'))") <= 160)
    t = pg.locator("#panelCuerpo").inner_text()
    ok("aviso visible: denuncias registradas, no todos los delitos, no predice", "No representa todos los delitos" in t and "no predice" in t and "no significa que no haya delitos" in t)
    ok("muestra período exacto, último dato, versión y frecuencia", re.search(r"Del 1 de \w+ de \d{4} al \d+ de \w+ de \d{4}", t) and "Último período disponible" in t and "trimestral" in t and "No son datos en tiempo real" in t)
    ok("sin etiquetas «seguro/peligroso»", not re.search(r"\b(peligros[oa]s?|segur[oa]s?|zona prohibida)\b", t.replace("Información de seguridad", ""), re.I))

    # ---------- escala ----------
    f = rellenos(pg); coloreados = {k: v for k, v in f.items() if "gris" not in k}
    ok("escala de 4 niveles calculada con los datos (cada uno ≈ un cuarto de los barrios)", len(coloreados) == 4 and all(10 <= v <= 20 for v in coloreados.values()), dict(f))
    rng = [float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"[\d.,]+(?= por km²\))", pg.locator("#panelCuerpo .niveles").inner_text())]
    ok("rangos de la leyenda crecientes", rng == sorted(rng) and len(rng) >= 4, rng)
    # cálculo propio: rapiñas, últimos 12 meses, por km²
    a, z = N - 12, N - 1
    vals = {c: suma(B["barrios"][c]["rap"], a, z) / B["info"][c]["km2"] for c in B["barrios"]}
    q = sorted(v for c, v in vals.items() if suma(B["barrios"][c]["rap"], a, z) >= 10)
    def cuartil(p): i = (len(q) - 1) * p; lo, hi = int(i), min(int(i) + 1, len(q) - 1); return q[lo] + (q[hi] - q[lo]) * (i - lo)
    ok("el corte entre «menor» e «intermedia» coincide con el cálculo propio", abs(rng[0] - round(cuartil(0.25))) <= 1, (rng[0], cuartil(0.25)))

    # ---------- filtros por delito ----------
    tot_rap = total_mvd(pg)
    ok("total de Montevideo (rapiñas, 12 meses) = suma oficial de la ciudad", tot_rap == suma(B["ciudad"]["rap"], a, z), (tot_rap, suma(B["ciudad"]["rap"], a, z)))
    clic(pg, "delito", "hur"); ok("filtro hurtos cambia el total", total_mvd(pg) == suma(B["ciudad"]["hur"], a, z))
    clic(pg, "delito", "les"); ok("filtro lesiones cambia el total", total_mvd(pg) == suma(B["ciudad"]["les"], a, z))
    clic(pg, "delito", "todos"); ok("«rapiñas, hurtos y lesiones» suma los tres", total_mvd(pg) == sum(suma(B["ciudad"][k], a, z) for k in ("rap", "hur", "les")))
    clic(pg, "delito", "hom")
    hom12 = sum(suma(v["hom"], a, z) for v in S["seccionales"].values())
    ok("homicidios por separado y por seccional (25 zonas)", pg.locator(".leaflet-seguridad-pane path.leaflet-interactive").count() == 25 and total_mvd(pg) == hom12
       and "seccional" in pg.locator("#panelCuerpo").inner_text(), (hom12,))
    ok("homicidios: «por 1.000 habitantes» deshabilitado (no hay población por seccional)", pg.locator('#panelCuerpo [data-seg="medida"][data-val="hab"]').is_disabled())
    clic(pg, "delito", "rap")

    # ---------- filtros temporales ----------
    for p, txt in [(3, "Últimos 3 meses"), (60, "Últimos 5 años")]:
        clic(pg, "periodo", p)
        ok(f"período {txt}: total y fechas exactas", total_mvd(pg) == suma(B["ciudad"]["rap"], N - p, N - 1) and re.search(r"Del 1 de", pg.locator("#panelCuerpo .periodo-exacto").first.inner_text()))
    clic(pg, "periodo", "pers")
    pg.locator('select[data-segsel="desde"]').select_option(M[N - 36]); pg.wait_for_timeout(300)
    pg.locator('select[data-segsel="hasta"]').select_option(M[N - 25]); pg.wait_for_timeout(300)
    ok("período personalizado (un año, hace 2–3 años)", total_mvd(pg) == suma(B["ciudad"]["rap"], N - 36, N - 25), pg.locator("#panelCuerpo .periodo-exacto").first.inner_text())
    clic(pg, "periodo", 12)
    clic(pg, "franja", "noche")
    ok("horario «noche» usa la hora de ocurrencia", total_mvd(pg) == suma(B["ciudad"]["rap"], a, z, frs=[3]))
    clic(pg, "delito", "hur")
    ok("hurtos + horario: avisa que solo los arrebatos tienen hora", "tiene hora registrada" in pg.locator("#panelCuerpo").inner_text() and total_mvd(pg) == suma(B["ciudad"]["hur"], a, z, frs=[3]))
    clic(pg, "delito", "rap"); clic(pg, "franja", "todo")
    clic(pg, "dias", "domingo"); ok("filtro domingos", total_mvd(pg) == suma(B["ciudad"]["rap"], a, z, dis=[2]))
    clic(pg, "dias", "habil"); ok("filtro lunes a viernes", total_mvd(pg) == suma(B["ciudad"]["rap"], a, z, dis=[0]))
    clic(pg, "medida", "cantidad"); ok("cambiar la medida recolorea la leyenda", "denuncias)" in pg.locator("#panelCuerpo .niveles").inner_text())
    clic(pg, "reset", 1)
    ok("restablecer filtros vuelve a rapiñas, 12 meses, todo el día", total_mvd(pg) == tot_rap and pg.locator('[data-seg="medida"][data-val="km2"][aria-pressed="true"]').count() == 1)

    # ---------- selección de un barrio (tocar la zona) ----------
    pg.locator('[data-accion="verLugares"]').uncheck(); pg.wait_for_timeout(200)
    pg.evaluate("() => window.__dmvd.mapa.setView([-34.906, -56.203], 14, { animate: false })"); pg.wait_for_timeout(500)
    xy = pg.evaluate("() => { const p = window.__dmvd.mapa.latLngToContainerPoint([-34.9068, -56.2050]); return [p.x, p.y] }")
    pg.mouse.click(xy[0], xy[1]); pg.wait_for_timeout(800)
    t = pg.locator("#panelCuerpo").inner_text()
    cv = next(c for c, i in B["info"].items() if i["nombre"] == "Ciudad Vieja")
    n_cv, p_cv = suma(B["barrios"][cv]["rap"], a, z), suma(B["barrios"][cv]["rap"], a - 12, z - 12)
    ok("tocar un barrio abre su ficha estadística", t.startswith("Ciudad Vieja") or "Ciudad Vieja" in t.split("\n")[0], t[:40])
    filas_tab = pg.locator("#panelCuerpo .tabla-seg tr.sel td").all_inner_texts()
    ok("ficha: cantidad y período anterior coinciden con los datos", filas_tab[:3] == ["Rapiñas", fmt(n_cv), fmt(p_cv)], filas_tab)
    ok("ficha: evolución, horario, días, tasa con advertencia, fuente y fecha", all(x in t for x in ["Evolución", "Por horario de ocurrencia", "Promedio por día", "por 1.000 habitantes", "no es la cantidad de personas que circulan", "Fuente", "Datos hasta el"]))
    ok("ficha: gráficos dibujados", pg.locator("#panelCuerpo svg.graf rect.b").count() > 12 and pg.locator("#panelCuerpo svg.graf").first.bounding_box()["width"] > 250)

    # ---------- comparación ----------
    pg.locator('#panelCuerpo [data-seg="comp"]').click(); pg.wait_for_timeout(300)
    pg.evaluate("() => { location.hash = '#segcomparar' }"); pg.wait_for_timeout(600)
    for nombre in ["Pocitos", "Cerro"]:
        cod = next(c for c, i in B["info"].items() if i["nombre"] == nombre)
        pg.locator('select[data-segsel="comparar"]').select_option(cod); pg.wait_for_timeout(400)
    t = pg.locator("#panelCuerpo").inner_text()
    ok("comparar 3 barrios: cantidades y tasas por separado", pg.locator("#panelCuerpo table.tabla-seg").count() == 2 and all(x in t for x in ["Ciudad Vieja", "Pocitos", "Cerro", "Por 1.000 habitantes por año"]))
    ok("comparación: no es un ranking (orden elegido, delitos por separado)", "No es un ranking" in t and pg.locator("#panelCuerpo table.tabla-seg").first.locator("tbody tr").first.inner_text().startswith("Ciudad Vieja"))
    ok("comparación: evolución y horario por barrio", pg.locator("#panelCuerpo svg.graf").count() >= 6)
    ok("360 px: sin desborde horizontal en la comparación", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
    pg.locator('#panelCuerpo [data-seg="quitarComp"]').first.click(); pg.wait_for_timeout(300)
    ok("se puede quitar un barrio de la comparación", pg.locator("#panelCuerpo .comp-chips .etq").count() == 2)

    # ---------- desactivar ----------
    pg.locator("#btnCapas").click(); pg.locator("#chkSeg").uncheck(); pg.wait_for_timeout(500)
    ok("al desactivar: sin capa, sin leyenda y con los lugares de vuelta", pg.locator(".leaflet-seguridad-pane path.leaflet-interactive").count() == 0 and pg.locator("#leyendaSeg").is_hidden()
       and pg.locator("#mapa .pdi-mk").count() > 0)
    ctx.close()

    # ---------- desde la ficha turística ----------
    ctx, pg, e, pedidos = nueva(b, viewport={"width": 390, "height": 844}); todos.append(e)
    L = json.load(open(os.path.join(APP, "data", "lugares.json")))["lugares"]
    solis = next(p for p in L if p["nombre"] == "Teatro Solís")
    pg.goto(URL + "#l=" + solis["id"]); pg.wait_for_selector("#panelCuerpo .fuente")
    # diciembre 2026 (pedido de Tincho): la ficha de un lugar ya no muestra estadísticas de denuncias; siguen como opción en la ficha del barrio
    ok("ficha turística: sin estadísticas de denuncias", pg.locator('#panelCuerpo [data-accion="segBarrio"]').count() == 0 and "denuncia" not in pg.locator("#panelCuerpo").inner_text().lower())
    pg.goto(URL + "#b=" + str(solis["barrio_cod"])); pg.wait_for_selector('#panelCuerpo [data-accion="segBarrio"]')
    pg.locator('#panelCuerpo [data-accion="segBarrio"]').click(); pg.wait_for_selector("#panelCuerpo .tabla-seg")
    t = pg.locator("#panelCuerpo").inner_text()
    ok("abre la ficha del barrio sin activar el mapa ni desaconsejar la visita", solis["barrio"] in t and pg.locator(".leaflet-seguridad-pane path.leaflet-interactive").count() == 0
       and not re.search(r"\b(evit[aá]|no vay|peligr)", t, re.I))
    ok("360 px: sin desborde en la ficha estadística", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
    ctx.close()

    # ---------- faltan datos ----------
    ctx, pg, e, pedidos = nueva(b, viewport={"width": 390, "height": 844})
    ctx.route("**/data/seguridad/**", lambda r: r.abort())
    pg.goto(URL); pg.wait_for_selector(".tarjeta")
    pg.locator("#btnCapas").click(); pg.locator("#chkSeg").check(); pg.wait_for_timeout(1500)
    t = pg.locator("#panelCuerpo").inner_text()
    ok("si no cargan los datos: mensaje claro y botón Reintentar", "No se pudieron cargar los datos de seguridad" in t and pg.locator('[data-seg="reintentar"]').count() == 1)
    ok("y el mapa turístico sigue funcionando", lugares_siguen(pg) and pg.locator("#chips .chip").count() > 5)
    ctx.close()

    # ---------- capas por categoría ----------
    ctx, pg, e, pedidos = nueva(b, viewport={"width": 1280, "height": 860}); todos.append(e)
    pg.goto(URL); pg.wait_for_selector(".tarjeta"); pg.wait_for_timeout(600)
    pg.locator("#btnCapas").click()
    nombres = pg.locator("#capasCats label").all_inner_texts()
    ok("panel de capas: lugares turísticos, gastronomía, cultura, naturaleza, servicios e información de seguridad",
       all(any(x in n for n in nombres) for x in ["Lugares turísticos", "Gastronomía", "Cultura", "Naturaleza"])
       # desde la fase de revisión visual, los servicios son capas propias (comisarías, hospitales, baños…) en «Servicios y capas de información»
       and pg.locator("#capasServ [data-capa-sw]").count() >= 7 and pg.locator("#chkSeg").count() == 1)
    for k in ["turismo", "cultura", "gastronomia", "naturaleza", "compras", "experiencias"]: pg.locator(f'#capasCats [data-capa="{k}"]').uncheck(); pg.wait_for_timeout(150)
    pg.wait_for_timeout(400)   # los iconos salen con un fundido corto
    ok("apagar todas las capas de lugares deja el mapa sin marcadores", pg.locator("#mapa .pdi-mk").count() == 0)
    pg.evaluate("() => window.__dmvd.mapa.setView([-34.9065, -56.1998], 15, { animate: false })")   # al entrar (zoom 13) el mapa está limpio
    pg.locator('#capasCats [data-capa="cultura"]').check(); pg.wait_for_timeout(900)
    ok("prender solo «Cultura» muestra solo cultura (y el chip se marca)", pg.locator("#mapa .pdi-mk").count() > 0 and pg.locator('#chips [data-cat="cultura"][aria-pressed="true"]').count() == 1)
    ctx.close()

    errs = [x for e in todos for x in e if "favicon" not in x]
    ok("sin errores de JavaScript", not errs, errs[:3])
    b.close()

fallas = [c for c in RES if not c]
print(f"\nRESULTADO: {len(RES) - len(fallas)}/{len(RES)} pruebas OK")
sys.exit(1 if fallas else 0)
