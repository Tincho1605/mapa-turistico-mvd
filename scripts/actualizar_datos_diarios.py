#!/usr/bin/env python3
"""Datos diarios de la app (gratis, de fuentes oficiales):

  · app/data/playas.json        último muestreo de cada playa (Intendencia de Montevideo, datos abiertos)
  · app/data/cotizaciones.json  cotizaciones de billete del Banco Central del Uruguay (servicio web público)
  · app/data/servicios_osm.json cajeros, casas de cambio, farmacias, supermercados, alojamiento y alquiler de autos y bicis de OpenStreetMap
  · app/data/actividades.json   actividades de deporte, recreación y paseos de la agenda oficial de la Intendencia que todavía
                                no terminaron (se renuevan solas cada temporada) y lugares para hacer deporte al aire libre
                                cargados en OpenStreetMap (clubes náuticos, escalada, skate, etc.)

No inventa ni clasifica nada: la app muestra los valores medidos con su fecha y, para el estado de hoy (banderas),
manda a la página oficial. Cada parte se valida y, si algo falla o da valores absurdos, NO se toca el archivo anterior.
Solo usa la biblioteca estándar de Python.

Uso:  python3 scripts/actualizar_datos_diarios.py [--solo playas|cotizaciones|actividades|servicios] [--osm-archivo extracto.json(.gz)]
Salida: 0 si todo se actualizó, 1 si alguna parte falló (la otra igual se guarda).
"""
import csv, datetime as dt, html, io, json, re, sys, time, unicodedata, urllib.parse, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "app" / "data"
CKAN = "https://ckan.montevideo.gub.uy/api/3/action/package_show?id=monitoreo-de-agua-de-playas"
BCU = "https://cotizaciones.bcu.gub.uy/wscotizaciones/servlet/awsbcucotizaciones"
# Monedas de billete (lo que cambia un turista) y euro. Código del BCU → (ISO, rango razonable en pesos uruguayos por unidad)
MONEDAS = {2225: ("USD", 20, 100), 501: ("ARS", 0.001, 1), 1001: ("BRL", 2, 30), 1111: ("EUR", 20, 120)}
CIANO = {"Ausencia": 0, "Presencia": 1, "Espuma": 2}


def bajar(url, datos=None, cabeceras=None, tiempo=90):
    req = urllib.request.Request(url, data=datos, headers={"User-Agent": "descubri-montevideo/1.0 (datos abiertos)", **(cabeceras or {})})
    with urllib.request.urlopen(req, timeout=tiempo) as r:
        return r.read()


# ---------- playas ----------
def resumir_playas(texto_csv, correspondencia):
    """Por playa: el día del último muestreo, la temperatura media del agua ese día, el estadío más alto de cianobacterias
    observado ese día y si la muestra fue representativa (sin lluvias en las 24 h anteriores)."""
    por_playa = {}
    for f in csv.DictReader(io.StringIO(texto_csv)):
        nombre = (f.get("playa") or "").strip()
        if nombre not in correspondencia:
            continue
        fecha = (f.get("fecha_muestra") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha):
            continue
        por_playa.setdefault(nombre, {}).setdefault(fecha, []).append(f)
    salida = {}
    for nombre, dias in por_playa.items():
        fecha = max(dias)
        filas = dias[fecha]
        temps = [float(f["temperatura"]) for f in filas if (f.get("temperatura") or "").strip()]
        cianos = [CIANO[f["cianobacterias"]] for f in filas if f.get("cianobacterias") in CIANO]
        dato = {
            "nombre_im": nombre, "fecha": fecha,
            "temp": round(sum(temps) / len(temps), 1) if temps else None,
            "ciano": {v: k for k, v in CIANO.items()}[max(cianos)] if cianos else None,
            "representativa": all((f.get("tipo") or "").strip() == "Representativo" for f in filas),
        }
        for id_lugar in correspondencia[nombre]:
            salida[id_lugar] = dato
    return salida


def validar_playas(playas, hoy):
    if len(playas) < 5:
        raise ValueError(f"muy pocas playas con datos ({len(playas)})")
    for i, d in playas.items():
        f = dt.date.fromisoformat(d["fecha"])
        if f > hoy + dt.timedelta(days=1) or f.year < 2010:
            raise ValueError(f"fecha imposible en {i}: {d['fecha']}")
        if d["temp"] is not None and not 0 <= d["temp"] <= 40:
            raise ValueError(f"temperatura imposible en {i}: {d['temp']}")


def actualizar_playas(hoy):
    meta = json.loads(bajar(CKAN))["result"]
    recurso = next(r for r in meta["resources"] if r["url"].endswith("datos_de_calidad_de_agua_en_playas.csv"))
    texto = bajar(recurso["url"], tiempo=180).decode("utf-8-sig")
    corr = json.loads((RAIZ / "curado" / "playas_im.json").read_text(encoding="utf-8"))["playas"]
    playas = resumir_playas(texto, corr)
    validar_playas(playas, hoy)
    return {
        "generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "fuente": "Intendencia de Montevideo — Monitoreo de agua de playas (datos abiertos, catálogo CKAN)",
        "url": "https://ckan.montevideo.gub.uy/dataset/monitoreo-de-agua-de-playas",
        "licencia": meta.get("license_title") or meta.get("license_id") or "",
        "actualizado_fuente": recurso.get("last_modified") or meta.get("metadata_modified"),
        "playas": playas,
    }


# ---------- cotizaciones ----------
def pedido_bcu(desde, hasta):
    items = "".join(f"<cot:item>{c}</cot:item>" for c in MONEDAS)
    return (f'<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:cot="Cotiza"><soapenv:Body>'
            f"<cot:wsbcucotizaciones.Execute><cot:Entrada><cot:Moneda>{items}</cot:Moneda><cot:FechaDesde>{desde}</cot:FechaDesde>"
            f"<cot:FechaHasta>{hasta}</cot:FechaHasta><cot:Grupo>0</cot:Grupo></cot:Entrada></cot:wsbcucotizaciones.Execute>"
            "</soapenv:Body></soapenv:Envelope>").encode()


def leer_bcu(xml):
    """Última cotización de cada moneda pedida. El BCU publica TCC y TCV (pesos uruguayos por unidad)."""
    if re.search(r"<status>\s*1\s*</status>", xml) is None:
        raise ValueError("el BCU respondió con error: " + " ".join(re.findall(r"<mensaje>(.*?)</mensaje>", xml)))
    ultimas = {}
    for d in re.findall(r"<datoscotizaciones\.dato[^>]*>(.*?)</datoscotizaciones\.dato>", xml, re.S):
        g = lambda k: (re.search(f"<{k}>(.*?)</{k}>", d) or [None, None])[1]
        codigo = int(g("Moneda"))
        if codigo not in MONEDAS:
            continue
        fecha, tcv = g("Fecha"), float(g("TCV"))
        if codigo not in ultimas or fecha > ultimas[codigo]["fecha"]:
            ultimas[codigo] = {"fecha": fecha, "nombre_bcu": g("Nombre"), "uyu": tcv}
    return ultimas


def validar_cotizaciones(ultimas, hoy):
    faltan = [MONEDAS[c][0] for c in MONEDAS if c not in ultimas]
    if faltan:
        raise ValueError("faltan monedas: " + ", ".join(faltan))
    for c, d in ultimas.items():
        iso, minimo, maximo = MONEDAS[c]
        if not minimo <= d["uyu"] <= maximo:
            raise ValueError(f"cotización fuera de rango para {iso}: {d['uyu']}")
        if (hoy - dt.date.fromisoformat(d["fecha"])).days > 10:
            raise ValueError(f"cotización vieja para {iso}: {d['fecha']}")


def actualizar_cotizaciones(hoy):
    xml = bajar(BCU, pedido_bcu(hoy - dt.timedelta(days=10), hoy),
                {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '"Cotizaaction/AWSBCUCOTIZACIONES.Execute"'}).decode("utf-8")
    ultimas = leer_bcu(xml)
    validar_cotizaciones(ultimas, hoy)
    return {
        "generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "fuente": "Banco Central del Uruguay (BCU) — servicio web de cotizaciones",
        "url": "https://www.bcu.gub.uy/Estadisticas-e-Indicadores/Paginas/Cotizaciones.aspx",
        "nota": "Cotización oficial de referencia (billete para dólar, peso argentino y real). Las casas de cambio y los comercios usan su propio precio.",
        "fecha": max(d["fecha"] for d in ultimas.values()),
        "monedas": {MONEDAS[c][0]: {"bcu": c, **ultimas[c]} for c in MONEDAS},
    }


# ---------- actividades ----------
AGENDA = "https://eventos.montevideo.gub.uy"
# Categorías de la agenda oficial que son actividades al aire libre o para moverse: Deportes, Paseos, Recreación.
CATEGORIAS = {24: "deportes", 33: "paseos", 34: "recreacion"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"]
BBOX_MVD = "-34.94,-56.44,-34.70,-56.02"   # sur, oeste, norte, este
CONSULTA_OSM = f"""[out:json][timeout:150];
(
  nwr["sport"~"climbing|canoe|kayak|surfing|windsurfing|kitesurfing|sailing|rowing|scuba_diving|skateboard|stand_up_paddleboarding"]["name"]({BBOX_MVD});
  nwr["leisure"="marina"]["name"]({BBOX_MVD});
  nwr["shop"~"^(water_sports|outdoor|surf)$"]["name"]({BBOX_MVD});
  nwr["amenity"~"^(car_rental|atm|bureau_de_change|bicycle_rental|pharmacy)$"]({BBOX_MVD});
  nwr["shop"="supermarket"]({BBOX_MVD});
  nwr["tourism"~"^(hotel|hostel|guest_house|apartment|motel)$"]["name"]({BBOX_MVD});
);
out center tags;"""
_OSM = {}   # una sola consulta a OpenStreetMap por corrida, compartida por actividades y servicios


def limpiar_html(v):
    v = v.get("value") if isinstance(v, dict) else v
    v = re.sub(r"<[^>]+>", " ", v or "")
    return re.sub(r"\s+", " ", html.unescape(v)).strip()


def bajar_json(url, intentos=4):
    for i in range(intentos):
        try:
            return json.loads(bajar(url))
        except Exception:   # el sitio de la agenda a veces responde 503 por un rato
            if i == intentos - 1:
                raise
            time.sleep(6 * (i + 1))


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def lugar_de(donde, lugares):
    """Si el «dónde» de la actividad es exactamente el nombre de un lugar de la app (por ejemplo «Playa Honda»), su id."""
    n = norm(donde)
    if not n:
        return None
    ids = [p["id"] for p in lugares if norm(p["nombre"]) == n]
    return ids[0] if len(ids) == 1 else None


def resumir_agenda(datos, cat, hoy, lugares):
    salida = []
    for x in datos:
        a = x["attributes"]
        f = a.get("field_fechas") or {}
        desde, hasta = (f.get("value") or "")[:10], (f.get("end_value") or f.get("value") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", desde or "") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", hasta or ""):
            continue
        if dt.date.fromisoformat(hasta) < hoy:   # ya terminó
            continue
        alias = (a.get("path") or {}).get("alias") or ""
        if not alias.startswith("/"):
            continue
        costo = a.get("field_costo")
        try:
            costo = float(costo) if costo not in (None, "") else None
        except ValueError:
            costo = None
        donde = limpiar_html(a.get("field_donde"))[:120]
        salida.append({
            "id": "im-" + str(a.get("drupal_internal__nid") or x["id"]),
            "titulo": limpiar_html(a.get("title"))[:120],
            "resumen": limpiar_html(a.get("field_resumen"))[:300],
            "donde": donde,
            "lugar": lugar_de(donde, lugares),
            "desde": desde, "hasta": hasta,
            "gratis": costo == 0,
            "costo": costo if costo else None,
            "detalle_costo": limpiar_html(a.get("field_detalle_costo"))[:160] or None,
            "categoria": cat,
            "url": AGENDA + alias,
        })
    return salida


def validar_actividades(acts, hoy):
    for a in acts:
        if not a["titulo"] or not a["url"].startswith(AGENDA + "/"):
            raise ValueError(f"actividad sin título o enlace: {a}")
        if dt.date.fromisoformat(a["hasta"]) < hoy or dt.date.fromisoformat(a["desde"]).year < 2015:
            raise ValueError(f"fechas imposibles: {a['titulo']}")
        if a["costo"] is not None and not 0 <= a["costo"] <= 100000:
            raise ValueError(f"costo imposible: {a['titulo']}")


def actualizar_agenda(hoy, lugares):
    acts = []
    for tid, cat in CATEGORIAS.items():
        q = {"page[limit]": "50", "filter[status]": "1",
             "filter[cat][condition][path]": "field_categoria_listado.drupal_internal__tid", "filter[cat][condition][value]": str(tid),
             "filter[fin][condition][path]": "field_fechas.end_value", "filter[fin][condition][operator]": ">=",
             "filter[fin][condition][value]": hoy.isoformat(),
             "fields[node--actividad]": "drupal_internal__nid,title,field_fechas,field_donde,field_costo,field_detalle_costo,field_resumen,path"}
        url = AGENDA + "/jsonapi/node/actividad?" + urllib.parse.urlencode(q)
        paginas = 0
        while url and paginas < 20:
            d = bajar_json(url)
            acts += resumir_agenda(d.get("data", []), cat, hoy, lugares)
            url = (d.get("links", {}).get("next") or {}).get("href")
            paginas += 1
            time.sleep(1)
    vistos, unicas = set(), []
    for a in sorted(acts, key=lambda a: (a["desde"], a["titulo"])):
        if a["id"] not in vistos:
            vistos.add(a["id"]); unicas.append(a)
    validar_actividades(unicas, hoy)
    return unicas


TIPOS_OSM = [("climbing", "escalada"), ("kayak", "kayak"), ("canoe", "kayak"), ("stand_up_paddleboarding", "kayak"),
             ("kitesurfing", "surf"), ("windsurfing", "surf"), ("surfing", "surf"), ("sailing", "vela"), ("rowing", "remo"),
             ("scuba_diving", "buceo"), ("skateboard", "skate")]


def tipo_osm(t):
    deportes = (t.get("sport") or "").split(";")
    for clave, tipo in TIPOS_OSM:
        if clave in deportes:
            return tipo
    if t.get("leisure") == "marina":
        return "puerto"
    if t.get("shop") in ("water_sports", "outdoor", "surf") and not re.search(r"armer", t.get("name", ""), re.I):
        return "tienda"
    return None


def resumir_osm(elementos):
    salida, vistos = [], set()
    for e in elementos:
        t = e.get("tags") or {}
        lat, lon = (e.get("lat"), e.get("lon")) if "lat" in e else ((e.get("center") or {}).get("lat"), (e.get("center") or {}).get("lon"))
        tipo = tipo_osm(t)
        if not tipo or lat is None or not t.get("name"):
            continue
        clave = (norm(t["name"]), tipo)
        if clave in vistos:
            continue
        vistos.add(clave)
        web = t.get("website") or t.get("contact:website") or None
        if web and not re.match(r"^https?://[^\s]+$", web):
            web = None
        salida.append({"id": f"osm-{e['type'][0]}{e['id']}", "nombre": t["name"][:100], "tipo": tipo,
                       "lat": round(lat, 6), "lon": round(lon, 6), "web": web,
                       "osm": f"https://www.openstreetmap.org/{e['type']}/{e['id']}"})
    return sorted(salida, key=lambda x: (x["tipo"], norm(x["nombre"])))


def validar_osm(lugares):
    if not lugares:
        raise ValueError("OpenStreetMap no devolvió lugares")
    for p in lugares:
        if not (-34.94 < p["lat"] < -34.70 and -56.44 < p["lon"] < -56.02):
            raise ValueError(f"fuera de Montevideo: {p['nombre']}")


def elementos_osm():
    """Elementos de OpenStreetMap: de un archivo local (--osm-archivo, por ejemplo un extracto de Geofabrik) o de Overpass."""
    if "e" in _OSM:
        return _OSM["e"]
    if "--osm-archivo" in sys.argv:
        ruta = sys.argv[sys.argv.index("--osm-archivo") + 1]
        abrir = __import__("gzip").open if ruta.endswith(".gz") else open
        with abrir(ruta, "rt", encoding="utf-8") as f:
            _OSM["e"] = json.load(f)["elements"]
        return _OSM["e"]
    ultimo = None
    for servidor in OVERPASS:
        try:
            d = json.loads(bajar(servidor, urllib.parse.urlencode({"data": CONSULTA_OSM}).encode(), tiempo=200))
            if len(d.get("elements", [])) < 50:
                raise ValueError("OpenStreetMap devolvió muy pocos elementos")
            _OSM["e"] = d["elements"]
            return _OSM["e"]
        except Exception as e:
            ultimo = e
    raise ultimo


def actualizar_osm():
    lugares = resumir_osm(elementos_osm())
    validar_osm(lugares)
    return lugares


SUB_SERVICIO = {"atm": "cajero", "bureau_de_change": "cambio", "car_rental": "alquiler_autos", "bicycle_rental": "alquiler_bici", "pharmacy": "farmacia"}
SUB_TIENDA = {"supermarket": "supermercado"}
NOMBRE_GENERICO = {"cajero": "Cajero automático", "cambio": "Casa de cambio", "alquiler_bici": "Alquiler de bicicletas", "farmacia": "Farmacia", "supermercado": "Supermercado"}
ERRORES_CONOCIDOS = re.compile(r"motor oils?|aceites?", re.I)   # etiquetas mal puestas en OSM (no son alquiler de autos)


def resumir_servicios(elementos):
    salida, vistos = [], set()
    for e in elementos:
        t = e.get("tags") or {}
        lat, lon = (e.get("lat"), e.get("lon")) if "lat" in e else ((e.get("center") or {}).get("lat"), (e.get("center") or {}).get("lon"))
        if lat is None:
            continue
        sub = SUB_SERVICIO.get(t.get("amenity")) or SUB_TIENDA.get(t.get("shop")) or ("alojamiento" if t.get("tourism") in ("hotel", "hostel", "guest_house", "apartment", "motel") else None)
        if not sub:
            continue
        nombre = (t.get("name") or t.get("brand") or t.get("operator") or NOMBRE_GENERICO.get(sub) or "").strip()
        if not nombre or (sub == "alquiler_autos" and ERRORES_CONOCIDOS.search(nombre)):
            continue
        clave = (norm(nombre), sub, round(lat, 4), round(lon, 4))
        if clave in vistos:
            continue
        vistos.add(clave)
        web = t.get("website") or t.get("contact:website") or None
        if web and not re.match(r"^https?://[^\s]+$", web):
            web = None
        tel = t.get("phone") or t.get("contact:phone") or None
        if tel and not re.fullmatch(r"[+0-9 ()-]{6,24}", tel.split(";")[0].strip()):
            tel = None
        dire = " ".join(x for x in (t.get("addr:street"), t.get("addr:housenumber")) if x) or None
        salida.append({"id": f"osm-{e['type'][0]}{e['id']}", "nombre": nombre[:100], "sub": sub,
                       "tipo": t.get("tourism") if sub == "alojamiento" else None,
                       "lat": round(lat, 6), "lon": round(lon, 6), "web": web, "tel": tel.split(";")[0].strip() if tel else None,
                       "horario": (t.get("opening_hours") or "")[:120] or None, "direccion": dire})
    return sorted(salida, key=lambda x: (x["sub"], norm(x["nombre"])))


def validar_servicios(ls):
    if len(ls) < 30:
        raise ValueError("muy pocos servicios de OpenStreetMap")
    for p in ls:
        if not (-34.94 < p["lat"] < -34.70 and -56.44 < p["lon"] < -56.02):
            raise ValueError(f"fuera de Montevideo: {p['nombre']}")


def actualizar_servicios(hoy):
    ls = resumir_servicios(elementos_osm())
    validar_servicios(ls)
    return {"generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "fuente": "© colaboradores de OpenStreetMap (ODbL)",
            "url": "https://www.openstreetmap.org/copyright", "lugares": ls}


def actualizar_actividades(hoy):
    """Dos partes independientes: si una fuente falla se conserva lo que había de esa parte en el archivo anterior."""
    anterior = {}
    try:
        anterior = json.loads((DATOS / "actividades.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    lugares = json.loads((DATOS / "lugares.json").read_text(encoding="utf-8"))["lugares"]
    ahora = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    salida = {"generado": ahora, "agenda": anterior.get("agenda"), "osm": anterior.get("osm")}
    errores = []
    try:
        salida["agenda"] = {"generado": ahora, "fuente": "Intendencia de Montevideo — agenda oficial (eventos.montevideo.gub.uy)",
                            "url": AGENDA, "actividades": actualizar_agenda(hoy, lugares)}
    except Exception as e:
        errores.append(f"agenda: {e}")
    try:
        salida["osm"] = {"generado": ahora, "fuente": "© colaboradores de OpenStreetMap (ODbL)",
                         "url": "https://www.openstreetmap.org/copyright", "lugares": actualizar_osm()}
    except Exception as e:
        errores.append(f"OpenStreetMap: {e}")
    if salida["agenda"]:   # lo que ya terminó se saca aunque la agenda no haya respondido hoy
        salida["agenda"]["actividades"] = [a for a in salida["agenda"]["actividades"] if dt.date.fromisoformat(a["hasta"]) >= hoy]
    if not salida["agenda"] and not salida["osm"]:
        raise ValueError("; ".join(errores))
    if errores:
        print("✗ actividades (parcial): " + "; ".join(errores) + " (se conserva lo anterior de esa parte)", file=sys.stderr)
    return salida


def guardar(nombre, datos):
    ruta = DATOS / nombre
    nuevo = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    ruta.write_text(nuevo, encoding="utf-8")
    print(f"✓ {nombre}: {len(nuevo):,} bytes")


def main():
    solo = sys.argv[sys.argv.index("--solo") + 1] if "--solo" in sys.argv else None
    hoy = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()   # hora de Montevideo
    errores = 0
    for nombre, archivo, fn in (("playas", "playas.json", actualizar_playas), ("cotizaciones", "cotizaciones.json", actualizar_cotizaciones),
                                 ("actividades", "actividades.json", actualizar_actividades),
                                 ("servicios", "servicios_osm.json", actualizar_servicios)):
        if solo and solo != nombre:
            continue
        try:
            guardar(archivo, fn(hoy))
        except Exception as e:   # una fuente caída no frena a la otra y no se pisa el archivo anterior
            errores += 1
            print(f"✗ {nombre}: {e} (se deja el archivo anterior)", file=sys.stderr)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
