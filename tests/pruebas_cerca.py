"""Pruebas de «Cerca de mí» para turistas (30/12/2026): lugares para visitar cerca, a media distancia y lejos, con su horario.

Uso: python3 tests/pruebas_cerca.py http://127.0.0.1:8790/
"""
import datetime as dt, json, os, re, subprocess, sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1].rstrip("/") + "/?prueba"
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x and not c else ""))
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000" "1f15c4890000000d49444154789c63f8ffff3f0005fe02fea7d6a4b30000000049454e44ae426082")
CV, PDE = (-34.9066, -56.2010), (-34.9620, -54.9440)
T = json.load(open(os.path.join(RAIZ, "app/data/turismo.json"))); L = {p["id"]: p for p in json.load(open(os.path.join(RAIZ, "app/data/lugares.json")))["lugares"]}

# ---------- datos ----------
ids = list(T["horarios"]) + T["incluir"] + T["excluir"] + T["aire"]
ok("datos: todos los lugares nombrados existen", all(i in L for i in ids), [i for i in ids if i not in L])
ok("datos: cada horario tiene fuente, enlace https y fecha", all(h["fuente"] and re.match(r"https?://", h["url"]) and re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", h["fecha"]) for h in T["horarios"].values()))
ok("datos: sin horario solo si está cerrado o se visita con guía", all(h["horario"] or h.get("cerrado") or h.get("visitas") for h in T["horarios"].values()))
ok("datos: las notas están en los cinco idiomas", all(set(h["nota"]) == {"es", "en", "pt", "fr", "zh"} for h in T["horarios"].values() if "nota" in h))

# ---------- cálculo (sin navegador) ----------
js = """globalThis.location={href:"https://x.test/"};
const c=await import(process.argv[1]+"/app/js/cerca.js"), z=await import(process.argv[1]+"/app/js/zonas.js"), u=await import(process.argv[1]+"/app/js/util.js");
const f=(s)=>new Date(s), e=(h,s,x={})=>c.estadoVisita({sub:"museo",horario:h,...x},f(s));
const T=JSON.parse((await import("node:fs")).readFileSync(process.argv[1]+"/app/data/turismo.json","utf8"));
console.log(JSON.stringify({
 abierto:e("Tu-Sa 11:00-18:00","2026-12-30T12:00"), antes:e("Tu-Sa 11:00-18:00","2026-12-30T09:00"), despues:e("Tu-Sa 11:00-18:00","2026-12-30T19:00"),
 sabado:e("Tu-Sa 11:00-18:00","2027-01-02T19:00"), corte:e("We-Su 10:00-13:00; We-Su 14:00-17:00","2026-12-30T13:30"), noche:e("Fr-Sa 20:00-04:00","2026-12-27T02:00"),
 siempre:e("24/7","2026-12-30T03:00"), plaza:e(null,"2026-12-30T03:00",{sub:"plaza"}), nada:e(null,"2026-12-30T12:00"), raro:e("10:00-sunset","2026-12-30T12:00"),
 cerrado:e(null,"2026-12-30T12:00",{cerrado:true}), guia:e(null,"2026-12-30T12:00",{visitas:true}),
 bandas:[0,1200,1201,5000,5001].map(c.bandaDe), t1:c.tiempoHasta(1000), t2:c.tiempoHasta(4000), t3:c.tiempoHasta(12000),
 feriado:[c.esFeriado(f("2027-01-01T10:00")),c.esFeriado(f("2026-12-30T10:00"))],
 zonas:z.ACTIVAS.map(x=>x.id), pde:z.zonaDe([-34.962,-54.944])?.id, piri:z.zonaDe([-34.864,-55.275])?.id, mvd:z.zonaDe([-34.9066,-56.2010])?.id, colonia:z.zonaDe([-34.47,-57.84]),
 puntos:z.ZONAS.every(x=>x.puntos.every(p=>z.enZona(x,p.en))),
 leibles:Object.entries(T.horarios).filter(([,h])=>h.horario&&!u.leerHorario(h.horario)).map(([i])=>i)}));"""
r = json.loads(subprocess.run(["node", "--input-type=module", "-e", js, os.path.abspath(RAIZ)], capture_output=True, text=True, check=True, env={**os.environ, "TZ": "America/Montevideo"}).stdout)
ok("horario: abierto dice hasta qué hora", r["abierto"] == {"k": "abierto", "hasta": 1080}, r["abierto"])
ok("horario: antes de abrir, dice a qué hora abre hoy", r["antes"] == {"k": "cerrado", "en": 0, "dia": 2, "abre": 660}, r["antes"])
ok("horario: después de cerrar, dice que abre mañana", r["despues"]["en"] == 1 and r["despues"]["abre"] == 660, r["despues"])
ok("horario: el sábado de noche, el próximo día es el martes", r["sabado"]["dia"] == 1 and r["sabado"]["en"] == 3, r["sabado"])
ok("horario: abierto pasada la medianoche", r["noche"] == {"k": "abierto", "hasta": 240}, r["noche"])
ok("horario: 24 horas, plazas, sin dato, cierre temporal y visita guiada", [r[k]["k"] for k in ("siempre", "plaza", "nada", "raro", "cerrado", "guia")] == ["abierto", "aire", "nada", "texto", "temporal", "visitas"], r)
ok("horario: todos los horarios revisados se entienden", not r["leibles"], r["leibles"])
ok("distancias: cerca hasta 1,2 km, media hasta 5 km y lejos", r["bandas"] == ["cerca", "cerca", "media", "media", "lejos"], r["bandas"])
ok("tiempos: caminando si está cerca y en auto si no", r["t1"] == {"modo": "pie", "min": 17} and r["t2"]["modo"] == "auto" and r["t3"]["min"] >= 25, (r["t1"], r["t2"], r["t3"]))
ok("feriados no laborables", r["feriado"] == [True, False])
ok("zonas: solo Montevideo publicada; Punta del Este y Piriápolis reconocidas como Maldonado", r["zonas"] == ["montevideo"] and r["pde"] == r["piri"] == "maldonado" and r["mvd"] == "montevideo" and r["colonia"] is None and r["puntos"], r)
b_mal = json.load(open(os.path.join(RAIZ, "zonas/maldonado/borrador.json")))
ok("Maldonado: el borrador está fuera del sitio y no se publica", b_mal["lugares"] and "BORRADOR" in b_mal["estado"] and not os.path.exists(os.path.join(RAIZ, "app/data/lugares_maldonado.json")))

# ---------- pantalla ----------
def nueva(b, geo=None, lang="es-UY", hora=None, w=390, h=844):
    ctx = b.new_context(viewport={"width": w, "height": h}, locale=lang, timezone_id="America/Montevideo", has_touch=w < 900, is_mobile=w < 900,
                        **(dict(geolocation={"latitude": geo[0], "longitude": geo[1]}, permissions=["geolocation"]) if geo else {}))
    ctx.route("https://tile.openstreetmap.org/**", lambda r: r.fulfill(body=PNG, content_type="image/png"))
    ctx.add_init_script("try{localStorage.setItem('dmvd:tutorial','\"visto\"')}catch(e){}")
    pg = ctx.new_page(); err = []
    pg.on("pageerror", lambda e: err.append(str(e))); pg.on("console", lambda m: err.append(m.text) if m.type == "error" else None)
    if hora: pg.clock.set_fixed_time(hora)
    return ctx, pg, err
metros = lambda s: float(re.match(r"[\d.,]+", s).group().replace(",", ".")) * (1000 if "km" in s.split("\n")[0] else 1)
def ubicar(pg):
    pg.locator('#panelCuerpo [data-accion="ubicacion"]').first.click(); pg.wait_for_timeout(1500)
    z = pg.locator('[data-accion="cerrarZona"]')
    if z.count() and z.first.is_visible(): z.first.click(); pg.wait_for_timeout(300)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx, pg, err = nueva(b, CV, hora=dt.datetime.fromisoformat("2026-12-30T12:30:00-03:00")); pg.goto(URL + "#cerca"); pg.wait_for_selector(".puntos")
    ok("sin ubicación explica para qué sirve y deja elegir desde dónde mirar", "cerca, a media distancia y lejos" in pg.locator("#panelCuerpo").inner_text() and pg.locator("[data-desde]").count() == 7)
    ubicar(pg)
    ok("tres grupos: Cerca, A media distancia y Lejos", [x.split("\n")[0] for x in pg.locator(".banda h3").all_inner_texts()] == ["Cerca", "A media distancia", "Lejos"], pg.locator(".banda h3").all_inner_texts())
    for k, (a, z) in {"cerca": (0, 1200), "media": (1200, 5000), "lejos": (4950, 40000)}.items():
        ds = [metros(x) for x in pg.locator(f'[data-banda-sec="{k}"] .dist').all_inner_texts()]
        ok(f"{k}: distancias del grupo y ordenadas", ds and ds == sorted(ds) and all(a <= d <= z for d in ds), ds)
    ok("todas las filas dicen horario o cómo se visita, y el tiempo", all(x.strip() for x in pg.locator(".fila.tur .estado").all_inner_texts()) and all("min" in x or " h " in x for x in pg.locator(".fila.tur .dist").all_inner_texts()))
    fila = lambda n: pg.locator(f'.fila.tur:has(b:text-is("{n}"))').first.inner_text()
    ok("abierto con la hora de cierre", "Abierto ahora · hasta las 17:00" in fila("Cabildo de Montevideo"), fila("Cabildo de Montevideo"))
    ok("cerrado con la hora en que abre", "Cerrado · abre hoy 13:00" in fila("Museo Nacional de Artes Visuales"))
    ok("los cerrados por ahora no están entre los recomendados", pg.locator('.fila.tur:has-text("Museo Torres García")').count() == 0)
    subs = pg.evaluate("() => [...document.querySelectorAll('.fila.tur')].map((f) => window.__dmvd.S.porId.get(f.dataset.lugar).sub)")
    ok("nada de restaurantes ni servicios en la lista para visitar", not {"restaurante", "cafe", "bar", "parrilla", "heladeria", "estacionamiento", "banio", "comisaria", "hospital", "centro_barrial"} & set(subs), set(subs))
    n = pg.locator('[data-banda-sec="cerca"] .fila').count(); pg.locator('[data-banda="cerca"]').click(); pg.wait_for_timeout(300)
    m = pg.locator('[data-banda-sec="cerca"] .fila').count(); ok("«Ver los N» muestra todos y se puede volver a plegar", m > n and str(m) in pg.locator('[data-banda-sec="cerca"] h3').inner_text(), (n, m))
    ok("en la lista entera sí figura, con su aviso", "Cerrado por ahora" in fila("Museo Torres García"))
    pg.locator('[data-banda="cerca"]').click(); pg.wait_for_timeout(200); ok("«Ver menos»", pg.locator('[data-banda-sec="cerca"] .fila').count() == n)
    pg.locator('[data-tipotur="ahora"]').click(); pg.wait_for_timeout(300)
    ok("«Para ir ahora» muestra solo abiertos o al aire libre", pg.locator(".fila.tur").count() and pg.locator(".fila.tur .estado:not(.abierto):not(.aire)").count() == 0)
    pg.locator('[data-tipotur="cultura"]').click(); pg.wait_for_timeout(300); ok("«Museos y cultura» filtra", pg.locator(".fila.tur").count() and pg.locator('.fila.tur:has-text("Playa")').count() == 0)
    pg.locator('[data-vermodo="todo"]').click(); pg.wait_for_timeout(300); ok("la lista de antes (comer, servicios) sigue disponible", pg.locator("[data-radio]").count() == 4)
    pg.locator('[data-vermodo="tur"]').click(); pg.locator('[data-tipotur="todo"]').click(); pg.wait_for_timeout(200)
    pg.locator('.fila.tur:has(b:text-is("Teatro Solís"))').first.click(); pg.wait_for_timeout(600); f = pg.locator("#panelCuerpo").inner_text()
    ok("ficha: visitas guiadas con fuente y fecha", "Visitas guiadas en 2027" in f and "su sitio web" in f and "30 de diciembre de 2026" in f)
    ok("ficha: el enlace para llegar es caminando si está cerca", "travelmode=walking" in pg.locator("a.accion").first.get_attribute("href"))
    ok("sin errores", not err, err[:2]); ctx.close()

    ctx, pg, err = nueva(b, CV); pg.goto(URL + "#l=osm-n3000665176"); pg.wait_for_timeout(1500)
    e = pg.locator(".etq.ojo"); ok("ficha de un lugar cerrado: el aviso está en su lugar, sin flotar sobre la pantalla", e.count() == 1 and e.evaluate("(x) => getComputedStyle(x).position") == "static"); ctx.close()

    ctx, pg, err = nueva(b, PDE); pg.goto(URL + "#cerca"); pg.wait_for_selector(".puntos"); ubicar(pg); txt = pg.locator("#panelCuerpo").inner_text()
    ok("en Punta del Este avisa con claridad que esa zona todavía no está", "Estás en Maldonado" in txt and "cubre solo Montevideo" in txt and pg.locator(".fila.tur").count() == 0, txt[:200])
    pg.locator('[data-desde="ciudad-vieja"]').click(); pg.wait_for_timeout(500)
    ok("desde ahí se puede mirar Montevideo igual", "Cerca de Ciudad Vieja" in pg.locator("#panelCuerpo").inner_text() and pg.locator(".fila.tur").count() > 10); ok("sin errores fuera de la zona", not err, err[:2]); ctx.close()

    ctx, pg, err = nueva(b, lang="en-US", hora=dt.datetime.fromisoformat("2027-01-01T12:00:00-03:00")); pg.goto(URL + "#cerca=pocitos"); pg.wait_for_selector(".banda"); txt = pg.locator("#panelCuerpo").inner_text()
    ok("enlace directo, en inglés y con aviso de feriado", "Near Pocitos" in txt and "public holiday" in txt and "Medium distance" in txt)
    ok("nada se sale de la pantalla", pg.evaluate("() => document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.fila.tur')].every((f) => f.getBoundingClientRect().right <= innerWidth)")); ctx.close()
    b.close()

print(f"\nRESULTADO: {sum(RES)}/{len(RES)} pruebas OK")
sys.exit(0 if all(RES) else 1)
