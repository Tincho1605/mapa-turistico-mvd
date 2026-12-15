"""Segunda pasada sobre app/data/lugares.json (después de construir_lugares.py). No inventa datos:
solo agrega lo que una fuente identificable dice, con su origen y fecha.

  1. Contexto: primeras frases del artículo de Wikipedia enlazado desde Wikidata (CC BY-SA 4.0, con enlace).
  2. Sitio web oficial: propiedad P856 de Wikidata cuando OSM/IM no traen web.
  3. Fotos: imagen P18 de Wikidata o etiqueta wikimedia_commons de OSM (Wikimedia Commons, con autor y licencia).
     Una misma foto no se repite en dos lugares.
  4. Dirección aproximada: calle con nombre más cercana en OpenStreetMap (≤ 40 m), marcada como aproximada.
  5. Fechas de cada fuente (versión del dato, no la de consulta) en meta.fuentes_fecha.

Uso: python3 scripts/enriquecer_lugares.py --wikidata datos/wikidata_mvd.json --pbf datos/uruguay-latest.osm.pbf
         --cache datos/cache_enriquecer.json [--sin-red]
Con --sin-red usa solo lo guardado en la caché (reconstrucción reproducible sin internet)."""
import argparse, io, json, math, os, re, time, urllib.parse, urllib.request, urllib.error, html

RAIZ = os.path.join(os.path.dirname(__file__), "..")
A = lambda *p: os.path.join(RAIZ, "app", *p)
UA = "mapa-turistico-mvd/2.0 (https://github.com/Tincho1605/mapa-turistico-mvd)"

def pedir(url, intentos=6, pausa=2.0):
    for n in range(intentos):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
            time.sleep(pausa); return r
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            if e.code != 429 or n == intentos - 1: raise
            espera = int(e.headers.get("Retry-After") or 0) or 20 * (n + 1)
            print(f"  límite de Wikimedia, espero {espera}s"); time.sleep(min(espera, 120))

# ---------- 1. Wikipedia ----------
def frases(txt, maximo=420):
    txt = re.sub(r"\s*\([^()]*\)", "", txt or "").strip()          # quita paréntesis (pronunciación, fechas sueltas)
    partes = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ0-9«\"])", txt)
    out = ""
    for p in partes:
        if len(out) + len(p) > maximo and out: break
        out = (out + " " + p).strip()
        if len(out) > 160: break                                     # 1–2 frases bastan para dar contexto
    return out

def precargar_wikipedia(urls, cache, red):
    """Pide los resúmenes de a 20 artículos por consulta (la API de Wikimedia limita mucho las consultas sueltas)."""
    por_lang = {}
    for u in urls:
        m = re.match(r"https://(\w+)\.wikipedia\.org/wiki/(.+)", u)
        if m and u not in cache: por_lang.setdefault(m.group(1), []).append((urllib.parse.unquote(m.group(2)).replace("_", " "), u))
    for lang, items in (por_lang.items() if red else []):
        for i in range(0, len(items), 20):
            lote = items[i:i + 20]
            q = urllib.parse.urlencode({"action": "query", "prop": "extracts|revisions", "rvprop": "timestamp", "exintro": 1, "explaintext": 1, "exlimit": 20,
                                        "redirects": 1, "titles": "|".join(t for t, _ in lote), "format": "json", "formatversion": 2})
            data = json.loads(pedir(f"https://{lang}.wikipedia.org/w/api.php?" + q, pausa=4))
            alias = {}
            for k in ("normalized", "redirects"):
                for x in data["query"].get(k, []): alias[x["to"]] = alias.get(x["from"], x["from"])
            por_titulo = {}
            for pg in data["query"].get("pages", []):
                orig = pg["title"]
                while orig in alias: orig = alias[orig]
                por_titulo[orig] = pg; por_titulo[pg["title"]] = pg
            for t, u in lote:
                pg = por_titulo.get(t)
                txt = frases(pg.get("extract")) if pg and not pg.get("missing") else ""
                cache[u] = {"texto": txt, "url": u, "fecha": ((pg or {}).get("revisions") or [{}])[0].get("timestamp", "")[:10]} if len(txt) > 40 else None
            print(f"  wikipedia {lang}: {min(i + 20, len(items))}/{len(items)}")

CERRADO = re.compile(r"^[^.]{0,120}?\b(fue|fueron|was|were|foi|foram) (un|una|unos|el|la|a|an|the|um|uma|o)\b", re.I)

def wikipedia(url, cache, red):
    r = cache.get(url)
    if not r: return None
    r = dict(r, texto=re.sub(r"[\u200b\u200e\u200f\ufeff]", "", r["texto"]).strip())
    r["pasado"] = bool(CERRADO.search(r["texto"]))      # «X fue un museo…»: puede que ya no funcione
    return r

# ---------- 3. Fotos ----------
def info_commons(titulos, cache, red):
    faltan = [x for x in titulos if x not in cache]
    for i in range(0, len(faltan), 20) if red else []:
        q = urllib.parse.urlencode({"action": "query", "titles": "|".join(faltan[i:i + 20]), "prop": "imageinfo",
                                    "iiprop": "url|extmetadata", "iiurlwidth": 500, "format": "json"})
        data = json.loads(pedir("https://commons.wikimedia.org/w/api.php?" + q, pausa=3))
        norm_map = {x["to"]: x["from"] for x in data["query"].get("normalized", [])}
        for pg in data["query"]["pages"].values():
            clave = norm_map.get(pg["title"], pg["title"])
            if "imageinfo" not in pg: cache[clave] = None; continue
            ii = pg["imageinfo"][0]; md = ii.get("extmetadata", {})
            limpio = lambda k: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html.unescape(md.get(k, {}).get("value", "")))).strip()
            cache[clave] = {"thumb": ii.get("thumburl"), "pagina": ii.get("descriptionurl"), "autor": limpio("Artist")[:80],
                            "licencia": limpio("LicenseShortName"), "licencia_url": md.get("LicenseUrl", {}).get("value")}
    return {x: cache.get(x) for x in titulos}

def titulo_commons(v):
    if not v: return None
    v = urllib.parse.unquote(v.rsplit("/", 1)[-1] if v.startswith("http") else v)
    v = v.replace("_", " ").strip()
    if v.lower().startswith("category:"): return None
    return v if v.lower().startswith("file:") else "File:" + v

# ---------- 0. Lugares repetidos entre fuentes ----------
VACIAS = {"de", "del", "la", "las", "el", "los", "y", "a", "al", "en", "museo", "teatro", "parque", "monumento", "bar", "cafe", "restaurante",
          "restaurant", "espacio", "centro", "sala", "salla", "casa", "cultural", "historico", "estatua", "escultura", "memorial", "homenaje", "gral", "dr", "brig", "pbro", "il"}
def toks(s):
    import unicodedata
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    return set(re.findall(r"[a-z0-9]+", s))
def metros(a, b):
    R = 6371000; q = math.pi / 180
    h = math.sin((b["lat"] - a["lat"]) * q / 2) ** 2 + math.cos(a["lat"] * q) * math.cos(b["lat"] * q) * math.sin((b["lon"] - a["lon"]) * q / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))
def mismo_lugar(a, b):
    """Reglas conservadoras: a menos de 50 m, un nombre contiene al otro y son el mismo tipo de cosa."""
    if metros(a, b) >= 50 or "servicios" in (a["cat"], b["cat"]): return False
    ta, tb = toks(a["nombre"]), toks(b["nombre"])
    if ("plaza" in ta) != ("plaza" in tb) or ("plazoleta" in ta) != ("plazoleta" in tb): return False
    sa, sb = ta - VACIAS, tb - VACIAS
    if not sa or not sb or not (sa <= sb or sb <= sa): return False
    corto = sa if len(sa) <= len(sb) else sb
    if a["cat"] == "gastronomia" or b["cat"] == "gastronomia":
        return a["cat"] == b["cat"] and len(corto) >= 2
    monu = {"monumento", "memoria", "atraccion"}
    if (a["sub"] == "monumento") != (b["sub"] == "monumento") and not (a["sub"] in monu and b["sub"] in monu): return False
    return {a["cat"], b["cat"]} <= {"turismo", "cultura"} or a["cat"] == b["cat"]
def unir_repetidos(L):
    peso = lambda p: (bool(p.get("destacado")), bool(p.get("foto")), p.get("validacion") == "oficial", sum(1 for k in ("desc", "web", "horario", "direccion", "tel", "wikidata") if p.get(k)))
    quitar = {}
    for i, a in enumerate(L):
        if a["id"] in quitar: continue
        for b in L[i + 1:]:
            if b["id"] in quitar or abs(a["lat"] - b["lat"]) > 0.0006 or abs(a["lon"] - b["lon"]) > 0.0008: continue
            if not mismo_lugar(a, b): continue
            g, p = (a, b) if peso(a) >= peso(b) else (b, a)
            for k in ("desc", "web", "horario", "tel", "direccion", "foto", "wikidata", "acceso", "precio", "nombre_en", "nombre_pt", "datos"):
                if not g.get(k) and p.get(k): g[k] = p[k]
            g.setdefault("fuentes_extra", [])
            if not any(x.get("url") == p.get("url_ref") for x in g["fuentes_extra"]): g["fuentes_extra"].append({"fuente": p["fuente"], "url": p.get("url_ref")})
            quitar[p["id"]] = g["id"]
            if p is a: break
    return [p for p in L if p["id"] not in quitar], quitar

# ---------- 4. OSM: etiquetas extra y calles ----------
def leer_osm(pbf, ids_osm):
    import osmium
    tags, calles = {}, []
    class H(osmium.SimpleHandler):
        def node(self, n):
            k = "n" + str(n.id)
            if k in ids_osm: tags[k] = {t.k: t.v for t in n.tags}
        def way(self, w):
            k = "w" + str(w.id)
            if k in ids_osm: tags[k] = {t.k: t.v for t in w.tags}
            hw, nombre = w.tags.get("highway"), w.tags.get("name")
            if nombre and hw in ("primary", "secondary", "tertiary", "residential", "unclassified", "pedestrian", "living_street", "trunk", "primary_link", "secondary_link", "service") and hw != "service":
                try: calles.append((nombre, [(nd.lat, nd.lon) for nd in w.nodes if nd.location.valid()]))
                except osmium.InvalidLocationError: pass
        def relation(self, r):
            k = "r" + str(r.id)
            if k in ids_osm: tags[k] = {t.k: t.v for t in r.tags}
    H().apply_file(pbf, locations=True)
    return tags, calles

class Calles:
    """Índice simple en grilla para buscar la calle con nombre más cercana a un punto."""
    def __init__(self, calles, celda=0.001):
        self.c = celda; self.g = {}
        for nombre, pts in calles:
            for a, b in zip(pts, pts[1:]):
                for i in range(int(min(a[0], b[0]) / celda) - 1, int(max(a[0], b[0]) / celda) + 1):
                    for j in range(int(min(a[1], b[1]) / celda) - 1, int(max(a[1], b[1]) / celda) + 1):
                        self.g.setdefault((i, j), []).append((nombre, a, b))
    def cercana(self, lat, lon, maximo=40):
        i, j = int(lat / self.c), int(lon / self.c); mejor = (1e9, None)
        kx = 111320 * math.cos(math.radians(lat)); ky = 110540
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for nombre, a, b in self.g.get((i + di, j + dj), []):
                    ax, ay, bx, by = a[1] * kx, a[0] * ky, b[1] * kx, b[0] * ky; px, py = lon * kx, lat * ky
                    dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
                    t = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
                    d = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
                    if d < mejor[0]: mejor = (d, nombre)
        return mejor[1] if mejor[0] <= maximo else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wikidata", required=True); ap.add_argument("--pbf", required=True); ap.add_argument("--cache", required=True)
    ap.add_argument("--sin-red", action="store_true"); ap.add_argument("--max-fotos", type=int, default=400)
    a = ap.parse_args(); red = not a.sin_red
    D = json.load(open(A("data", "lugares.json"))); L = D["lugares"]
    L, unidos = unir_repetidos(L); D["lugares"] = L; print("Repetidos unidos:", len(unidos))
    rec = json.load(open(A("data", "recorridos.json")))
    for r in rec["recorridos"]:
        r["lugares"] = [unidos.get(i, i) for i in r["lugares"]]
        if r.get("portada"): r["portada"] = unidos.get(r["portada"], r["portada"])
    json.dump(rec, open(A("data", "recorridos.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    descartadas = json.load(open(os.path.join(RAIZ, "curado", "fotos_descartadas.json")))["descartadas"]
    W = {i["qid"]: i for i in json.load(open(a.wikidata))["items"]}
    cache = json.load(open(a.cache)) if os.path.exists(a.cache) else {}
    cw, cc = cache.setdefault("wikipedia", {}), cache.setdefault("commons", {})
    guardar = lambda: json.dump(cache, open(a.cache, "w"), ensure_ascii=False)

    ids_osm = {p["id"][4:] for p in L if p["id"].startswith("osm-")}
    print("Leyendo OSM…"); tags, calles = leer_osm(a.pbf, ids_osm); idx = Calles(calles)
    urls = []
    for p in L:
        w = (p.get("datos") or {}).get("wiki") or {}
        urls += [w[l] for l in ("es", "en", "pt") if w.get(l)]
        t = tags.get(p["id"][4:], {}) if p["id"].startswith("osm-") else {}
        lang, _, art = (t.get("wikipedia") or "").partition(":")
        if not w and lang in ("es", "en", "pt") and art: urls.append(f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(art.replace(' ', '_'))}")
    precargar_wikipedia(urls, cw, red); guardar()
    n = {k: 0 for k in ("contexto", "web", "dir_aprox", "foto_nueva", "foto_dup_quitada", "desc_osm")}

    for p in L:
        t = tags.get(p["id"][4:], {}) if p["id"].startswith("osm-") else {}
        w = W.get(p.get("wikidata") or "") or {}
        # 2. web oficial desde Wikidata
        if not p.get("web") and w.get("web", "").startswith(("http://", "https://")):
            p["web"] = w["web"]; p["web_fuente"] = "Wikidata"; n["web"] += 1
        elif p.get("web"): p.setdefault("web_fuente", p["fuente"])
        # descripción escrita en OSM (description=*)
        if not p.get("desc") and t.get("description") and len(t["description"]) > 25:
            p["desc"] = {"es": t["description"][:400]}; p["desc_fuente"] = "OpenStreetMap"; n["desc_osm"] += 1
        # 1. contexto de Wikipedia
        wiki = (p.get("datos") or {}).get("wiki") or {}
        if not wiki and t.get("wikipedia"):
            lang, _, art = t["wikipedia"].partition(":")
            if lang in ("es", "en", "pt") and art: wiki = {lang: f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(art.replace(' ', '_'))}"}
        ctx = {}
        for lang in ("es", "en", "pt"):
            if wiki.get(lang):
                r = wikipedia(wiki[lang], cw, red)
                if r and len(r["texto"]) > 40: ctx[lang] = r
        pasado = [r for r in ctx.values() if r.pop("pasado", False)]
        if p["sub"] in ("monumento", "memoria", "atraccion"): pasado = []   # el artículo suele ser sobre la persona o el hecho que se recuerda
        if pasado: p["aviso_cierre"] = {"fuente": "Wikipedia", "url": pasado[0]["url"]}; n["aviso_cierre"] = n.get("aviso_cierre", 0) + 1
        else: p.pop("aviso_cierre", None)
        if ctx: p["contexto"] = ctx; n["contexto"] += 1
        # 4. dirección aproximada
        if not p.get("direccion"):
            c = idx.cercana(p["lat"], p["lon"])
            if c: p["direccion_aprox"] = c; n["dir_aprox"] += 1
        # candidato de foto
        if p.get("foto") and (p["foto"].get("archivo") or titulo_commons(p["foto"].get("pagina"))) in descartadas: p.pop("foto")
        p["_foto_cand"] = titulo_commons(w.get("img")) or titulo_commons(t.get("wikimedia_commons")) or (titulo_commons(t["image"]) if "wikimedia.org" in t.get("image", "") else None)
    guardar()

    # 3. fotos: una por lugar, sin repetir el mismo archivo
    prio = lambda p: (0 if p.get("destacado") else 1, 0 if p["cat"] in ("cultura", "turismo", "naturaleza", "experiencias") else 1, 0 if p.get("foto") else 1)
    usados = {}
    for p in sorted(L, key=prio):
        f = p.get("_foto_cand")
        if p.get("foto") and f: usados.setdefault(f, p["id"])
    candidatos = [p for p in sorted(L, key=prio) if p["_foto_cand"] and not p.get("foto")][: a.max_fotos]
    info = info_commons(list({p["_foto_cand"] for p in candidatos}), cc, red); guardar()
    from PIL import Image
    for p in candidatos:
        f = p["_foto_cand"]
        if f in descartadas: continue
        if f in usados: n["foto_dup_quitada"] += 1; continue
        m = info.get(f)
        if not m or not m.get("thumb") or not m.get("licencia") or not re.search(r"CC|Public domain|PD|GFDL", m["licencia"], re.I): continue
        archivo = re.sub(r"[^a-z0-9-]", "-", p["id"].lower()) + ".webp"; ruta = A("img", "l", archivo)
        if not os.path.exists(ruta):
            if not red: continue
            try:
                im = Image.open(io.BytesIO(pedir(m["thumb"], pausa=2.5))).convert("RGB")
                im.thumbnail((500, 400)); im.save(ruta, "WEBP", quality=72)
            except Exception as e: print("  foto falló:", p["nombre"], e); continue
        p["foto"] = {"src": "img/l/" + archivo, "autor": m["autor"] or "Autor en Wikimedia Commons", "licencia": m["licencia"],
                     "licencia_url": m["licencia_url"], "pagina": m["pagina"], "archivo": f}
        usados[f] = p["id"]; n["foto_nueva"] += 1
    # fotos previas: anota el archivo de Commons para poder detectar repetidas
    for p in L:
        if p.get("foto") and "archivo" not in p["foto"] and p.get("foto", {}).get("pagina"):
            p["foto"]["archivo"] = titulo_commons(p["foto"]["pagina"])
        p.pop("_foto_cand", None)
    rep = {}
    for p in L:
        if p.get("foto"): rep.setdefault(p["foto"]["archivo"], []).append(p["nombre"])
    dup = {k: v for k, v in rep.items() if len(v) > 1}
    if dup: print("AVISO fotos repetidas:", dup)

    # 5. fecha de cada fuente (fecha de la versión del dato publicada por la fuente)
    D["meta"]["fuentes_fecha"] = {
        "OpenStreetMap": {"fecha": "2026-12-14", "tipo": "colaborativa", "nota": "extracto de Geofabrik; OSM se edita a diario"},
        "OpenStreetMap (ubicación de la calle)": {"fecha": "2026-12-14", "tipo": "colaborativa"},
        "Intendencia de Montevideo – Espacios culturales": {"fecha": "2026-12-08", "tipo": "oficial"},
        "Intendencia de Montevideo – Ubicaciones notables (monumentos)": {"fecha": "2023-03-02", "tipo": "oficial"},
        "Intendencia de Montevideo – Equipamiento urbano (baños)": {"fecha": "2023-02-22", "tipo": "oficial"},
        "Intendencia de Montevideo – Transporte colectivo: paradas": {"fecha": "2023-02-27", "tipo": "oficial"},
        "Intendencia de Montevideo – Accesibilidad de lugares": {"fecha": "2015", "tipo": "oficial"},
        "Ministerio del Interior – Comisarías (catalogodatos.gub.uy)": {"fecha": "2020-04-02", "tipo": "oficial"},
        "ASSE – Unidades asistenciales (catalogodatos.gub.uy)": {"fecha": "2026-12-12", "tipo": "oficial", "nota": "fecha de descarga; ASSE lo actualiza seguido"},
        "Wikidata": {"fecha": json.load(open(a.wikidata))["fecha"], "tipo": "colaborativa", "nota": "fecha de consulta"},
        "Wikipedia": {"fecha": "2026-12-15", "tipo": "colaborativa", "nota": "fecha de consulta; cada texto enlaza a su artículo"},
    }
    D["meta"]["fuentes"]["Wikipedia"] = "CC BY-SA 4.0 (primeras frases del artículo, con enlace)"
    json.dump(D, open(A("data", "lugares.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    print(n, "| con foto:", sum(1 for p in L if p.get("foto")), "| repetidas:", len(dup))

if __name__ == "__main__":
    main()
