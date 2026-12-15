"""Baja de Wikidata los elementos con coordenadas dentro de Montevideo (foto, etiquetas es/en/pt,
descripción, tipo, año, arquitecto, sitio web, artículo de Wikipedia). Guarda un JSON para que
construir_lugares.py funcione sin red. Uso: python3 scripts/bajar_wikidata.py salida.json"""
import json, sys, time, urllib.request, urllib.parse, urllib.error
UA = "mapa-turistico-mvd/2.0 (https://github.com/Tincho1605/mapa-turistico-mvd)"
Q = """SELECT ?i ?coord ?img ?lab_es ?lab_en ?lab_pt ?d_es ?d_en ?d_pt ?inicio ?arqL ?web ?wes ?wen ?wpt WHERE {
 SERVICE wikibase:box { ?i wdt:P625 ?coord. bd:serviceParam wikibase:cornerSouthWest "Point(-56.44 -34.94)"^^geo:wktLiteral.
   bd:serviceParam wikibase:cornerNorthEast "Point(-56.02 -34.70)"^^geo:wktLiteral. }
 OPTIONAL{?i wdt:P18 ?img} OPTIONAL{?i rdfs:label ?lab_es FILTER(lang(?lab_es)="es")}
 OPTIONAL{?i rdfs:label ?lab_en FILTER(lang(?lab_en)="en")} OPTIONAL{?i rdfs:label ?lab_pt FILTER(lang(?lab_pt)="pt")}
 OPTIONAL{?i schema:description ?d_es FILTER(lang(?d_es)="es")} OPTIONAL{?i schema:description ?d_en FILTER(lang(?d_en)="en")}
 OPTIONAL{?i schema:description ?d_pt FILTER(lang(?d_pt)="pt")}
 OPTIONAL{?i wdt:P571 ?inicio} OPTIONAL{?i wdt:P84 ?arq. ?arq rdfs:label ?arqL FILTER(lang(?arqL)="es")}
 OPTIONAL{?i wdt:P856 ?web}
 OPTIONAL{?wes schema:about ?i; schema:isPartOf <https://es.wikipedia.org/>}
 OPTIONAL{?wen schema:about ?i; schema:isPartOf <https://en.wikipedia.org/>}
 OPTIONAL{?wpt schema:about ?i; schema:isPartOf <https://pt.wikipedia.org/>}
}"""
def get(q, intentos=4):
    for n in range(intentos):
        try: return _get(q)
        except urllib.error.HTTPError as e:
            if e.code != 429 or n == intentos - 1: raise
            time.sleep(70)
def _get(q):
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as r: return json.load(r)
res = get(Q)["results"]["bindings"]
items = {}
for b in res:
    v = lambda k: b[k]["value"] if k in b else None
    qid = v("i").rsplit("/", 1)[1]
    it = items.setdefault(qid, {"qid": qid, "arquitectos": []})
    lon, lat = map(float, v("coord").replace("Point(", "").replace(")", "").split())
    it["lat"], it["lon"] = round(lat, 6), round(lon, 6)
    for k in ["img","lab_es","lab_en","lab_pt","d_es","d_en","d_pt","web","wes","wen","wpt"]:
        if v(k) and k not in it: it[k] = v(k)
    if v("inicio") and "inicio" not in it: it["inicio"] = v("inicio")[:4]
    if v("arqL") and v("arqL") not in it["arquitectos"]: it["arquitectos"].append(v("arqL"))
json.dump({"fecha": time.strftime("%Y-%m-%d"), "fuente": "Wikidata (CC0)", "items": list(items.values())},
          open(sys.argv[1], "w"), ensure_ascii=False)
print(len(items), "elementos;", sum(1 for i in items.values() if "img" in i), "con foto")
