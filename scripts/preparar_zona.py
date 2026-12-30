"""Prepara el BORRADOR de lugares turísticos de una zona nueva con OpenStreetMap. No publica nada.

Uso:  python3 scripts/preparar_zona.py maldonado [--archivo respuesta_overpass.json]

Escribe zonas/<zona>/borrador.json (fuera de app/, no llega al sitio) y muestra qué falta completar: horario, foto y texto.
Para publicar la zona hay que revisar el borrador, copiarlo a app/data/lugares_<zona>.json y activarla en app/js/zonas.js.
Solo guarda lo que la fuente dice; no completa datos que falten."""
import argparse, collections, datetime as dt, json, pathlib, re, unicodedata, urllib.parse, urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
OVERPASS = "https://overpass.kumi.systems/api/interpreter"
AGENTE = "mapa-turistico-mvd/2.0 (https://github.com/Tincho1605/mapa-turistico-mvd)"
ZONAS = {"maldonado": {"nombre": "Maldonado", "iso": "UY-MA", "limites": (-35.03, -55.40, -34.40, -54.55)}}
# Horarios publicados por fuentes oficiales, para comparar con OpenStreetMap al revisar el borrador.
OFICIALES = {"maldonado": [
    {"nombre": "Museo Colección García Uriburu", "horario": "Tu-Sa 10:00-20:00", "precio": "gratis"},
    {"nombre": "Museo Vivo del Títere", "horario": "Tu-Sa 10:00-18:00", "precio": "gratis"}]}
FUENTE_MEC = {"fuente": "Ministerio de Educación y Cultura", "fecha": "2025-12-31",
              "url": "https://www.gub.uy/ministerio-educacion-cultura/comunicacion/noticias/museos-verano-direccion-nacional-cultura-informa-dias-horarios"}

CONSULTA = """[out:json][timeout:120];area["ISO3166-2"="{iso}"]->.a;(
nwr(area.a)["tourism"~"^(attraction|museum|viewpoint|gallery|zoo|theme_park|aquarium)$"]["name"];
nwr(area.a)["historic"~"^(memorial|monument|castle|ruins|fort|building|archaeological_site)$"]["name"];
nwr(area.a)["natural"="beach"]["name"];nwr(area.a)["leisure"~"^(park|nature_reserve|garden|marina)$"]["name"];
nwr(area.a)["man_made"="lighthouse"]["name"];nwr(area.a)["amenity"~"^(theatre|arts_centre)$"]["name"];
);out center tags;"""


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def clasificar(t):
    """(categoría, tipo) con los mismos nombres que usa la app."""
    tu, hi, na, le, am = (t.get(k) for k in ("tourism", "historic", "natural", "leisure", "amenity"))
    if tu == "museum": return "cultura", "museo"
    if tu == "gallery": return "cultura", "galeria"
    if am == "theatre": return "cultura", "teatro"
    if am == "arts_centre": return "cultura", "centro_cultural"
    if tu in ("zoo", "theme_park", "aquarium"): return "experiencias", "familiar"
    if tu == "viewpoint" or t.get("man_made") == "lighthouse": return "turismo", "mirador"
    if na == "beach": return "naturaleza", "playa"
    if hi in ("castle", "fort", "building", "archaeological_site", "ruins"): return "turismo", "edificio_historico"
    if hi in ("memorial", "monument"): return "turismo", "monumento"
    if le == "garden": return "naturaleza", "jardin"
    if le in ("park", "nature_reserve"): return "naturaleza", "parque"
    if tu == "attraction" or le == "marina": return "turismo", "atraccion"
    return None


def resumir(elementos, limites):
    s, o, n, e = limites
    salida, vistos = [], set()
    for x in elementos:
        t = x.get("tags") or {}
        c, nombre = x.get("center") or x, (t.get("name") or "").strip()
        lat, lon, clase = c.get("lat"), c.get("lon"), clasificar(t)
        if not nombre or lat is None or not clase or not (s <= lat <= n and o <= lon <= e):
            continue
        clave = (norm(nombre), round(lat, 2), round(lon, 2))   # el mismo lugar cargado dos veces
        if clave in vistos:
            continue
        vistos.add(clave)
        web = t.get("website") or t.get("contact:website")
        salida.append({k: v for k, v in {
            "id": f"osm-{x['type'][0]}{x['id']}", "nombre": nombre[:100], "nombre_en": t.get("name:en"), "nombre_pt": t.get("name:pt"),
            "lat": round(lat, 6), "lon": round(lon, 6), "cat": clase[0], "sub": clase[1],
            "horario": (t.get("opening_hours") or "")[:200] or None, "web": web if web and re.match(r"^https?://\S+$", web) else None,
            "tel": t.get("phone") or t.get("contact:phone"), "precio": {"yes": "con_costo", "no": "gratis"}.get(t.get("fee")),
            "wikidata": t.get("wikidata"), "fuente": "OpenStreetMap",
            "url_ref": f"https://www.openstreetmap.org/{x['type']}/{x['id']}",
            "verificado": dt.date.today().isoformat(), "validacion": "colaborativa"}.items() if v is not None})
    return sorted(salida, key=lambda p: (p["cat"], p["sub"], norm(p["nombre"])))


def main():
    a = argparse.ArgumentParser(); a.add_argument("zona", choices=ZONAS); a.add_argument("--archivo"); a = a.parse_args()
    z = ZONAS[a.zona]
    if a.archivo:
        datos = json.loads(pathlib.Path(a.archivo).read_text(encoding="utf-8"))
    else:
        cuerpo = urllib.parse.urlencode({"data": CONSULTA.format(iso=z["iso"])}).encode()
        datos = json.load(urllib.request.urlopen(urllib.request.Request(OVERPASS, cuerpo, {"User-Agent": AGENTE}), timeout=150))
    ls = resumir(datos["elements"], z["limites"])
    if len(ls) < 30:
        raise SystemExit("Muy pocos lugares: no se escribe nada")
    destino = RAIZ / "zonas" / a.zona / "borrador.json"; destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({"estado": "BORRADOR sin revisar: no publicar", "zona": z["nombre"], "generado": dt.date.today().isoformat(),
        "fuente": "© colaboradores de OpenStreetMap (ODbL)", "url": "https://www.openstreetmap.org/copyright",
        "horarios_oficiales": [{**h, **FUENTE_MEC} for h in OFICIALES.get(a.zona, [])], "lugares": ls}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{z['nombre']}: {len(ls)} lugares · con horario {sum('horario' in p for p in ls)} · con web {sum('web' in p for p in ls)} · con Wikidata {sum('wikidata' in p for p in ls)}")
    print(dict(collections.Counter(p["sub"] for p in ls)))


if __name__ == "__main__":
    main()
