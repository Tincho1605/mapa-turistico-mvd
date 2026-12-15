"""Arma app/data/lugares.json combinando fuentes verificables (ver README, sección "Fuentes").

Uso (desde la raíz del repo):
  python3 scripts/construir_lugares.py --fuentes <carpeta con los archivos bajados> \
      --wikidata <wikidata_mvd.json> --pbf <uruguay-latest.osm.pbf> [--sin-fotos]

Reglas: no se inventa nada. Cada lugar guarda su fuente, URL de referencia, fecha de verificación
y estado de validación. Si un dato no viene de una fuente, no se completa.
"""
import argparse, json, re, unicodedata, math, os, io, time, urllib.request, urllib.parse, html
from collections import defaultdict
import pandas as pd, geopandas as gpd
from shapely.geometry import shape, Point
from shapely.prepared import prep

HOY = time.strftime("%Y-%m-%d")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BBOX = (-56.44, -34.94, -56.02, -34.70)  # oeste, sur, este, norte
UA = "mapa-turistico-mvd/2.0 (https://github.com/Tincho1605/mapa-turistico-mvd)"

def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    stop = {"de", "del", "la", "el", "los", "las", "y", "museo", "plaza", "playa", "parque", "the", "montevideo"}
    return " ".join(w for w in s.split() if w not in stop)

def tokens(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return {w for w in re.sub(r"[^a-z0-9 ]", " ", s).split() if w not in {"de", "del", "la", "el", "los", "las", "y", "the"}}

def sim(a, b):
    """Parecido entre nombres completos: palabras en común sobre el nombre MÁS largo
    (así «Pocitos» no se confunde con «Centro de Campo de Fútbol de los Pocitos»)."""
    a, b = tokens(a), tokens(b)
    if not a or not b: return 0
    return len(a & b) / max(len(a), len(b))

def igual(a, b): return tokens(a) == tokens(b) and bool(tokens(a))

def dist(a, b):
    R = 6371000; p = math.pi / 180
    dlat = (b[0] - a[0]) * p; dlon = (b[1] - a[1]) * p
    h = math.sin(dlat / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))

def leer_shp(shp):
    """Los shapefiles de la IM vienen en UTF-8 pero cortado a 254 bytes: se leen como latin1 y se reparan."""
    g = gpd.read_file(shp, encoding="latin1")
    def rep(v):
        if not isinstance(v, str): return v
        try: return v.encode("latin1").decode("utf-8", "ignore")
        except UnicodeEncodeError: return v  # ya venía bien decodificado
    for c in g.columns:
        if c != "geometry" and not pd.api.types.is_numeric_dtype(g[c]):  # pandas 3 usa dtype «str», no «object»
            g[c] = g[c].map(rep)
    return g

def dentro(lat, lon): return BBOX[0] < lon < BBOX[2] and BBOX[1] < lat < BBOX[3]

def titulo(s):
    s = str(s).strip().title()
    for a, b in [(" De ", " de "), (" Del ", " del "), (" La ", " la "), (" Y ", " y "), (" El ", " el "), (" Los ", " los "), (" Las ", " las ")]:
        s = s.replace(a, b)
    return s

def url_ok(u):
    u = (u or "").strip()
    if not u: return None
    if not u.startswith(("http://", "https://")): u = "https://" + u
    p = urllib.parse.urlparse(u)
    return u if p.scheme in ("http", "https") and p.netloc and " " not in u else None

def tel_ok(t):
    t = re.sub(r"[^\d+ ]", "", str(t or "")).strip()
    return t if len(re.sub(r"\D", "", t)) >= 7 else None

LUGARES = []
def nuevo(**k):
    k.setdefault("validacion", "fuente")
    k.setdefault("verificado", HOY)
    k["lat"], k["lon"] = round(float(k["lat"]), 6), round(float(k["lon"]), 6)
    if not dentro(k["lat"], k["lon"]): return None
    LUGARES.append(k); return k

# ---------- 1. OpenStreetMap ----------
def leer_osm(pbf):
    import osmium, shapely.wkb as wkb
    fab = osmium.geom.WKBFactory(); out = []
    class H(osmium.SimpleHandler):
        def add(self, o, lat, lon):
            t = {x.k: x.v for x in o.tags}
            if "name" in t and dentro(lat, lon): out.append((f"{o.__class__.__name__[0].lower()}{o.id}", lat, lon, t))
        def node(self, n):
            if n.tags and n.location.valid(): self.add(n, n.location.lat, n.location.lon)
        def area(self, a):
            if not a.tags.get("name"): return
            try: g = wkb.loads(fab.create_multipolygon(a), hex=True).representative_point()
            except Exception: return
            self.add(a, g.y, g.x)
    H().apply_file(pbf, locations=True)
    return out

def clasificar_osm(t):
    a, tu, le, sh, hi = t.get("amenity"), t.get("tourism"), t.get("leisure"), t.get("shop"), t.get("historic")
    nombre = t.get("name", "")
    cocina = t.get("cuisine", "")
    if a == "restaurant": return ("gastronomia", "parrilla" if re.search(r"steak|barbecue|parrilla|asado|grill", cocina + " " + nombre.lower()) else "restaurante")
    if a == "cafe": return ("gastronomia", "cafe")
    if a in ("bar", "pub"): return ("gastronomia", "bar")
    if a == "ice_cream": return ("gastronomia", "heladeria")
    if a == "marketplace": return ("gastronomia", "mercado") if "mercado" in nombre.lower() else ("compras", "feria")
    if a == "theatre": return ("cultura", "teatro")
    if a == "arts_centre": return ("cultura", "centro_cultural")
    if a in ("bus_station", "ferry_terminal"): return ("servicios", "terminal")
    if a == "parking": return ("servicios", "estacionamiento")
    if tu == "museum": return ("cultura", "museo")
    if tu == "gallery": return ("cultura", "galeria")
    if tu == "viewpoint": return ("turismo", "mirador")
    if tu == "information" and t.get("information") in (None, "office", "visitor_centre"): return ("servicios", "info_turistica")
    if tu == "attraction": return ("turismo", "atraccion")
    if tu == "artwork": return ("turismo", "monumento")
    if tu in ("zoo", "aquarium"): return ("experiencias", "familiar")
    if t.get("natural") == "beach": return ("naturaleza", "playa")
    if le == "stadium": return ("experiencias", "estadio")
    if le in ("park", "garden", "nature_reserve"):
        if nombre.lower().startswith(("plaza", "plazoleta")): return ("turismo", "plaza")
        return ("naturaleza", "jardin" if le == "garden" else "parque")
    if sh == "mall": return ("compras", "centro_comercial")
    if sh in ("craft", "art", "souvenir"): return ("compras", "artesanias")
    if hi in ("monument", "memorial", "castle", "fort", "building", "ruins", "ship", "lighthouse"): return ("turismo", "monumento" if hi in ("monument", "memorial") else "edificio_historico")
    return None

def horario_osm(t): return t.get("opening_hours")

def acceso_osm(t):
    w = t.get("wheelchair")
    if w == "yes": return {"estado": "confirmada", "fuente": "OpenStreetMap (wheelchair=yes)"}
    if w == "limited": return {"estado": "barreras", "detalle": "acceso limitado", "fuente": "OpenStreetMap (wheelchair=limited)"}
    if w == "no": return {"estado": "barreras", "detalle": "no accesible en silla de ruedas", "fuente": "OpenStreetMap (wheelchair=no)"}
    return None

def cargar_osm(pbf):
    n = 0
    for oid, lat, lon, t in leer_osm(pbf):
        c = clasificar_osm(t)
        if not c: continue
        tipo = {"n": "node", "w": "way", "a": "way", "r": "relation"}[oid[0]]
        num = oid[1:]
        if oid[0] == "a":  # pyosmium: id de área = 2*id (+1 si es relación)
            num = str(int(num) // 2); tipo = "relation" if int(oid[1:]) % 2 else "way"
        dire = " ".join(x for x in [t.get("addr:street"), t.get("addr:housenumber")] if x) or None
        k = nuevo(id=f"osm-{tipo[0]}{num}", nombre=t["name"], lat=lat, lon=lon, cat=c[0], sub=c[1],
                  direccion=dire, horario=horario_osm(t), web=url_ok(t.get("website") or t.get("contact:website")),
                  tel=tel_ok(t.get("phone") or t.get("contact:phone")),
                  precio=("gratis" if t.get("fee") == "no" else "con_costo" if t.get("fee") == "yes" else None),
                  acceso=acceso_osm(t), wikidata=t.get("wikidata"),
                  fuente="OpenStreetMap", url_ref=f"https://www.openstreetmap.org/{tipo}/{num}", validacion="colaborativa",
                  nombre_en=t.get("name:en"), nombre_pt=t.get("name:pt"))
        n += bool(k)
    print("OSM:", n)

# ---------- 2. Intendencia de Montevideo ----------
def cargar_cultura(f):
    df = pd.read_csv(f)
    mapa = {"Museo": ("cultura", "museo"), "Teatro": ("cultura", "teatro"), "Biblioteca": ("cultura", "biblioteca"),
            "Complejo cultural": ("cultura", "centro_cultural"), "Escenarios populares carnaval": ("cultura", "carnaval"),
            "Parque": ("naturaleza", "parque"), "Espacio descentralizado": ("cultura", "centro_barrial"), "Otro": ("cultura", "centro_cultural")}
    n = 0
    for i, r in df.iterrows():
        c = mapa.get(r["Tipo de espacio"]);
        if not c or pd.isna(r["Latitud"]): continue
        k = nuevo(id=f"im-cul-{i}", nombre=str(r["Nombre"]).strip(), lat=r["Latitud"], lon=r["Longitud"], cat=c[0], sub=c[1],
                  direccion=None if pd.isna(r["Dirección"]) else str(r["Dirección"]).strip(),
                  tel=tel_ok(r["Teléfono"]), web=url_ok(None if pd.isna(r["Web"]) else r["Web"]),
                  desc={"es": str(r["Información"]).strip()} if isinstance(r["Información"], str) and len(r["Información"]) > 20 and not r["Información"].startswith("http") else None,
                  fuente="Intendencia de Montevideo – Espacios culturales",
                  url_ref="https://ckan.montevideo.gub.uy/dataset/espacios-culturales", validacion="oficial")
        n += bool(k)
    print("IM cultura:", n)

def cargar_monumentos(shp):
    g = leer_shp(shp).to_crs(4326)
    tipos = {"MONUMENTO": "monumento", "ESCULTURA": "monumento", "FUENTE": "monumento", "MEMORIAL": "monumento",
             "GLORIETA": "monumento", "MARCA D MEMORIA": "memoria"}
    n = 0
    for _, r in g.iterrows():
        sub = tipos.get(r["NOM_TIPO_U"])
        if not sub or r.geometry is None: continue
        sig = r.get("SIGNIFICAD")
        k = nuevo(id=f"im-mon-{int(r['GID'])}", nombre=titulo(r["NOM_UBICAC"]), lat=r.geometry.y, lon=r.geometry.x,
                  cat="cultura" if sub == "memoria" else "turismo", sub=sub,
                  direccion=titulo(r["UBICACION"])[:160] if isinstance(r["UBICACION"], str) else None,
                  desc={"es": str(sig).strip()[:600]} if isinstance(sig, str) and len(sig.strip()) > 20 else None,
                  fuente="Intendencia de Montevideo – Ubicaciones notables (monumentos)",
                  url_ref="https://ckan.montevideo.gub.uy/dataset/ubicaciones-notables-monumentos-de-montevideo", validacion="oficial")
        n += bool(k)
    print("IM monumentos:", n)

def cargar_banios(shp):
    g = leer_shp(shp).to_crs(4326); n = 0
    for _, r in g.iterrows():
        if r["ACTIVO"] != "Si" or r.geometry is None: continue
        acc = {"estado": "confirmada", "fuente": "Intendencia de Montevideo (modelo «Pilar Accesible»)"} if r["MODELO_BAN"] == "Pilar Accesible" else None
        k = nuevo(id=f"im-ban-{int(r['GID'])}", nombre="Baño público", lat=r.geometry.y, lon=r.geometry.x, cat="servicios", sub="banio",
                  horario=r["HORARIO_FU"] if isinstance(r["HORARIO_FU"], str) else None, acceso=acc, precio=None,
                  fuente="Intendencia de Montevideo – Equipamiento urbano (baños)",
                  url_ref="https://ckan.montevideo.gub.uy/dataset/equipamiento-urbano-espacios-publicos", validacion="oficial")
        n += bool(k)
    print("IM baños activos:", n)

def cargar_servicios(f):
    n = 0
    for i, s in enumerate(json.load(open(f))):
        sub = "comisaria" if s["tipo"] == "comisaria" else "hospital"
        k = nuevo(id=f"srv-{sub}-{i}", nombre=s["nombre"], lat=s["lat"], lon=s["lon"], cat="servicios", sub=sub,
                  direccion=s.get("direccion"), tel=tel_ok(s.get("telefono")), fuente=s["fuente"],
                  url_ref="https://catalogodatos.gub.uy/" if sub == "comisaria" else "https://catalogodatos.gub.uy/dataset/asse-unidades-asistenciales",
                  validacion="oficial")
        n += bool(k)
    print("Comisarías y hospitales:", n)

# ---------- 3. Unir duplicados ----------
PRIORIDAD_FUENTE = {"oficial": 0, "colaborativa": 1, "fuente": 2}
def unir():
    LUGARES.sort(key=lambda x: PRIORIDAD_FUENTE.get(x["validacion"], 3))
    celdas = defaultdict(list); final = []
    for p in LUGARES:
        cx, cy = int(p["lon"] / 0.002), int(p["lat"] / 0.002)
        dup = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in celdas[(cx + dx, cy + dy)]:
                    if q["sub"] in ("banio", "comisaria", "hospital") and q["sub"] != p["sub"]: continue
                    d = dist((p["lat"], p["lon"]), (q["lat"], q["lon"]))
                    if d < 150 and sim(p["nombre"], q["nombre"]) >= 0.67:
                        dup = q; break
        if dup:
            for k, v in p.items():
                if v and not dup.get(k): dup[k] = v
            dup.setdefault("fuentes_extra", []).append({"fuente": p["fuente"], "url": p["url_ref"]})
        else:
            celdas[(cx, cy)].append(p); final.append(p)
    LUGARES[:] = final
    print("Tras unir duplicados:", len(LUGARES))

# ---------- 4. Accesibilidad oficial (IM, relevamiento 2015) ----------
def cargar_accesibilidad(f):
    df = pd.read_csv(f); n = 0
    for _, r in df.iterrows():
        try: lat, lon = map(float, str(r["Ubicación"]).split(","))
        except Exception: continue
        mejor = None
        for p in LUGARES:
            d = dist((lat, lon), (p["lat"], p["lon"]))
            if d < 120 and sim(r["Título"], p["nombre"]) >= 0.67:
                if not mejor or d < mejor[0]: mejor = (d, p)
        if not mejor: continue
        rampa, circ, banio = str(r["Rampa"]), str(r["Circulación accesible"]).lower(), str(r["Baños"])
        detalles = [x for x in [str(r["Descripción de rampas"]) if isinstance(r["Descripción de rampas"], str) else None,
                                banio if banio != "nan" else None,
                                str(r["Accesibilidad del entorno "]) if isinstance(r["Accesibilidad del entorno "], str) else None] if x]
        if circ.startswith("accesible") or rampa == "Sí": estado = "confirmada"
        elif rampa == "No" and not circ.startswith("accesible"): estado = "barreras"
        else: continue
        mejor[1]["acceso"] = {"estado": estado, "detalle": "; ".join(detalles)[:300] or None,
                              "banio_accesible": banio.lower().startswith("baños accesibles") or None,
                              "fuente": "Intendencia de Montevideo – Mapa de accesibilidad",
                              "fecha": str(r["Fecha de modificación"])[:10]}
        n += 1
    print("Accesibilidad IM vinculada:", n)

# ---------- 5. Wikidata (datos CC0) ----------
def cargar_wikidata(f):
    wd = json.load(open(f))["items"]; por_qid = {i["qid"]: i for i in wd}; n = 0
    for p in LUGARES:
        it = por_qid.get(p.get("wikidata") or "")
        if not it:
            cand = [i for i in wd if i.get("lab_es") and dist((p["lat"], p["lon"]), (i["lat"], i["lon"])) < 150 and sim(p["nombre"], i["lab_es"]) >= 0.8 and norm(i["lab_es"])]
            it = min(cand, key=lambda i: dist((p["lat"], p["lon"]), (i["lat"], i["lon"]))) if cand else None
        if not it: continue
        p["wikidata"] = it["qid"]; n += 1
        p["wd"] = {k: it[k] for k in ("img", "inicio", "arquitectos", "web", "wes", "wen", "wpt", "lab_en", "lab_pt", "d_es", "d_en", "d_pt") if it.get(k)}
        if not p.get("web") and it.get("web"): p["web"] = url_ok(it["web"])
    print("Con Wikidata:", n)
    return wd

# ---------- 6. Destacados (textos curados) ----------
def aplicar_destacados(f, wd):
    faltan = []
    for d in json.load(open(f)):
        if d.get("qid"):
            cand = [p for p in LUGARES if p.get("wikidata") == d["qid"]]
            w = [i for i in wd if i["qid"] == d["qid"]]
        else:
            cand = [p for p in LUGARES if igual(d["buscar"], p["nombre"])]
            w = [i for i in wd if igual(d["buscar"], i.get("lab_es", ""))]
        if not cand:
            if w:
                i = w[0]
                p = nuevo(id=f"wd-{i['qid']}", nombre=i["lab_es"], lat=i["lat"], lon=i["lon"], cat=d["cat"], sub=d["sub"],
                          fuente="Wikidata", url_ref=f"https://www.wikidata.org/wiki/{i['qid']}", wikidata=i["qid"],
                          wd={k: i[k] for k in ("img", "inicio", "arquitectos", "web", "wes", "wen", "wpt", "lab_en", "lab_pt", "d_es", "d_en", "d_pt") if i.get(k)})
                cand = [p] if p else []
        if not cand and d.get("coord"):
            p = nuevo(id=f"cur-{d['id']}", nombre=d["buscar"], lat=d["coord"][0], lon=d["coord"][1], cat=d["cat"], sub=d["sub"],
                      fuente="OpenStreetMap (ubicación de la calle)", url_ref=d["coord_fuente"], validacion="colaborativa",
                      direccion=d.get("coord_nota"))
            cand = [p] if p else []
        if not cand: faltan.append(d["buscar"]); continue
        cand.sort(key=lambda p: (0 if p.get("wikidata") else 1, PRIORIDAD_FUENTE.get(p["validacion"], 3)))
        p = cand[0]
        p.update(destacado=d["id"], cat=d["cat"], sub=d["sub"], porque=d["porque"], ref_porque=d["ref"])
        if d.get("nombre"): p["nombre"] = d["nombre"]
    if faltan: print("ATENCIÓN, destacados no encontrados:", faltan)
    return faltan

# ---------- 7. Barrios ----------
def asignar_barrios(geo):
    fs = json.load(open(geo))["features"]
    feats = [(f["properties"]["codigo"], f["properties"]["nombre"], prep(shape(f["geometry"]))) for f in fs]
    geoms = {f["properties"]["codigo"]: shape(f["geometry"]) for f in fs}
    sin = 0
    for p in LUGARES:
        pt = Point(p["lon"], p["lat"])
        b = next(((c, n) for c, n, g in feats if g.contains(pt)), None)
        if not b:  # fuera de la parte urbana: barrio más cercano (hasta ~3 km)
            d, c, n = min((geoms[c].distance(pt), c, n) for c, n, _ in feats)
            b = (c, n) if d < 0.03 else None
        if b: p["barrio_cod"], p["barrio"] = b
        else: sin += 1
    print("Sin barrio asignado:", sin)

# ---------- 8. Playas: último muestreo oficial ----------
def cargar_playas(f):
    df = pd.read_csv(f); df["f"] = pd.to_datetime(df.fecha_muestra, errors="coerce")
    ult = df.groupby("playa").f.max()
    n = 0
    for p in LUGARES:
        if p["sub"] != "playa": continue
        m = [(pl, fe) for pl, fe in ult.items() if norm(pl) == norm(p["nombre"])]
        if m:
            p["agua"] = {"ultimo_muestreo": m[0][1].strftime("%Y-%m-%d"), "playa_im": m[0][0],
                         "fuente": "Intendencia de Montevideo – Monitoreo de agua de playas",
                         "url": "https://ckan.montevideo.gub.uy/dataset/monitoreo-de-agua-de-playas"}
            n += 1
    print("Playas con muestreo oficial:", n)

def pedir(url, intentos=6):
    import urllib.error
    for n in range(intentos):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == intentos - 1: raise
            espera = int(e.headers.get("Retry-After") or 0) or 15 * (n + 1)
            print(f"  límite de Wikimedia, espero {espera}s"); time.sleep(min(espera, 120))

def pedir_json(url): return json.loads(pedir(url))

# ---------- 9. Fotos (Wikimedia Commons, con autor y licencia) ----------
def bajar_fotos(destino, maximo=90):
    from PIL import Image
    os.makedirs(destino, exist_ok=True)
    elegibles = [p for p in LUGARES if p.get("wd", {}).get("img")]
    elegibles.sort(key=lambda p: (0 if p.get("destacado") else 1, 0 if p["cat"] in ("cultura", "turismo", "naturaleza", "experiencias") else 1))
    elegibles = elegibles[:maximo]
    titulos = {p["id"]: "File:" + urllib.parse.unquote(p["wd"]["img"].rsplit("/", 1)[1]) for p in elegibles}
    info = {}
    lista = list(set(titulos.values()))
    for i in range(0, len(lista), 20):
        q = urllib.parse.urlencode({"action": "query", "titles": "|".join(lista[i:i + 20]), "prop": "imageinfo",
                                    "iiprop": "url|extmetadata", "iiurlwidth": 500, "format": "json"})
        data = pedir_json("https://commons.wikimedia.org/w/api.php?" + q)
        norm_map = {x["to"]: x["from"] for x in data["query"].get("normalized", [])}
        for pg in data["query"]["pages"].values():
            if "imageinfo" not in pg: continue
            ii = pg["imageinfo"][0]; md = ii.get("extmetadata", {})
            limpio = lambda k: re.sub(r"<[^>]+>", "", html.unescape(md.get(k, {}).get("value", ""))).strip()
            info[norm_map.get(pg["title"], pg["title"])] = {"thumb": ii.get("thumburl"), "pagina": ii.get("descriptionurl"),
                "autor": limpio("Artist")[:80], "licencia": limpio("LicenseShortName"), "licencia_url": md.get("LicenseUrl", {}).get("value")}
        time.sleep(3)
    n = 0
    for p in elegibles:
        m = info.get(titulos[p["id"]])
        if not m or not m["thumb"] or not m["licencia"]: continue
        if not re.search(r"CC|Public domain|PD|GFDL", m["licencia"], re.I): continue
        archivo = re.sub(r"[^a-z0-9-]", "-", p["id"].lower()) + ".webp"
        ruta = os.path.join(destino, archivo)
        if not os.path.exists(ruta):
            try:
                im = Image.open(io.BytesIO(pedir(m["thumb"]))).convert("RGB")
                im.thumbnail((500, 400)); im.save(ruta, "WEBP", quality=72)
                time.sleep(1.5)
            except Exception as e:
                print("  foto falló:", p["nombre"], e); continue
        p["foto"] = {"src": "img/l/" + archivo, "autor": m["autor"] or "Autor en Wikimedia Commons",
                     "licencia": m["licencia"], "licencia_url": m["licencia_url"], "pagina": m["pagina"]}
        n += 1
    print("Fotos con licencia:", n)

# ---------- 10. Paradas de ómnibus (IM) ----------
def construir_paradas(shp, out):
    g = leer_shp(shp)
    g = g.to_crs(4326)
    paradas = {}
    for _, r in g.iterrows():
        c = int(r["COD_UBIC_P"])
        s = paradas.setdefault(c, {"id": c, "lat": round(r.geometry.y, 6), "lon": round(r.geometry.x, 6),
                                   "calle": titulo(r["CALLE"]), "esq": titulo(r["ESQUINA"]) if isinstance(r["ESQUINA"], str) else "", "l": set()})
        s["l"].add(str(r["DESC_LINEA"]).strip())
    lst = [dict(v, l=sorted(v["l"], key=lambda x: (len(x), x))) for v in paradas.values() if dentro(v["lat"], v["lon"])]
    json.dump({"fuente": "Intendencia de Montevideo – Transporte colectivo: paradas", "url": "https://ckan.montevideo.gub.uy/dataset/transporte-colectivo-paradas-puntos-de-control-y-recorridos-de-omnibus",
               "verificado": HOY, "fecha_fuente": "2023-02-27", "paradas": lst}, open(out, "w"), ensure_ascii=False, separators=(",", ":"))
    print("Paradas:", len(lst))

# ---------- salida ----------
CAMPOS = ["id", "nombre", "nombre_en", "nombre_pt", "lat", "lon", "cat", "sub", "barrio", "barrio_cod", "destacado", "porque", "ref_porque",
          "desc", "direccion", "horario", "precio", "web", "tel", "acceso", "foto", "agua", "wikidata", "fuente", "url_ref", "fuentes_extra",
          "verificado", "validacion", "datos"]

def datos_wd(p):
    w = p.pop("wd", None)
    if not w: return
    d = {k: w[k] for k in ("inicio", "arquitectos") if w.get(k)}
    for l, k in (("es", "wes"), ("en", "wen"), ("pt", "wpt")):
        if w.get(k): d.setdefault("wiki", {})[l] = w[k]
    for l in ("es", "en", "pt"):
        if w.get("d_" + l): d.setdefault("resumen", {})[l] = w["d_" + l]
    if not p.get("nombre_en") and w.get("lab_en") and w["lab_en"] != p["nombre"]: p["nombre_en"] = w["lab_en"]
    if not p.get("nombre_pt") and w.get("lab_pt") and w["lab_pt"] != p["nombre"]: p["nombre_pt"] = w["lab_pt"]
    if d: p["datos"] = d

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fuentes", required=True); ap.add_argument("--wikidata", required=True); ap.add_argument("--pbf", required=True)
    ap.add_argument("--sin-fotos", action="store_true")
    a = ap.parse_args(); F = lambda *x: os.path.join(a.fuentes, *x); A = lambda *x: os.path.join(RAIZ, "app", *x)
    cargar_cultura(F("espacios_culturales.csv"))
    cargar_monumentos(F("v_mdg_ubicaciones_notables", "v_mdg_ubicaciones_notables.shp"))
    cargar_banios(F("v_ep_banios", "v_ep_banios.shp"))
    cargar_servicios(A("data", "servicios.json"))
    cargar_osm(a.pbf)
    unir()
    cargar_accesibilidad(F("accesibilidad_lugares", "accesibilidad_lugares.csv"))
    wd = cargar_wikidata(a.wikidata)
    faltan = aplicar_destacados(os.path.join(RAIZ, "curado", "destacados.json"), wd)
    asignar_barrios(A("data", "barrios.geojson"))
    cargar_playas(F("agua_playas.csv"))
    if not a.sin_fotos: bajar_fotos(A("img", "l"))
    else:  # conserva las fotos ya bajadas
        prev = {p["id"]: p.get("foto") for p in json.load(open(A("data", "lugares.json")))["lugares"]} if os.path.exists(A("data", "lugares.json")) else {}
        for p in LUGARES:
            if prev.get(p["id"]): p["foto"] = prev[p["id"]]
    for p in LUGARES: datos_wd(p)
    salida = [{k: p[k] for k in CAMPOS if p.get(k) not in (None, "", [], {})} for p in LUGARES]
    salida.sort(key=lambda p: (0 if p.get("destacado") else 1, p["cat"], p["nombre"]))
    meta = {"generado": HOY, "total": len(salida), "destacados_no_encontrados": faltan,
            "fuentes": {"Intendencia de Montevideo": "Licencia de Datos Abiertos del Uruguay", "OpenStreetMap": "ODbL © colaboradores de OpenStreetMap",
                        "Wikidata": "CC0", "Wikimedia Commons": "licencia indicada en cada foto",
                        "Ministerio del Interior / ASSE": "Licencia de Datos Abiertos del Uruguay"}}
    json.dump({"meta": meta, "lugares": salida}, open(A("data", "lugares.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    barrios = json.load(open(os.path.join(RAIZ, "curado", "barrios.json")))
    json.dump(barrios, open(A("data", "barrios_info.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    construir_paradas(F("v_uptu_paradas", "v_uptu_paradas.shp"), A("data", "paradas.json"))
    from collections import Counter
    print(Counter(p["cat"] for p in salida))

if __name__ == "__main__":
    main()
