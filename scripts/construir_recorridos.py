"""Calcula los recorridos predefinidos (curado/recorridos.json) con el motor de rutas de
OpenStreetMap (FOSSGIS, routing.openstreetmap.de) y guarda app/data/recorridos.json.
Las distancias y tiempos son los que devuelve el motor, no estimaciones propias.
Uso: python3 scripts/construir_recorridos.py"""
import json, os, time, urllib.request
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "mapa-turistico-mvd/2.0 (https://github.com/Tincho1605/mapa-turistico-mvd)"
PERFIL = {"pie": ("routed-foot", "foot"), "auto": ("routed-car", "driving")}

def ruta(puntos, modo):
    srv, perfil = PERFIL[modo]
    coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in puntos)
    url = f"https://routing.openstreetmap.de/{srv}/route/v1/{perfil}/{coords}?overview=simplified&geometries=geojson&steps=false"
    j = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60))
    if j.get("code") != "Ok": raise RuntimeError(j.get("code"))
    r = j["routes"][0]
    return {"distancia_m": round(r["distance"]), "duracion_s": round(r["duration"]),
            "tramos": [{"distancia_m": round(l["distance"]), "duracion_s": round(l["duration"])} for l in r["legs"]],
            "geometria": [[round(lat, 5), round(lon, 5)] for lon, lat in r["geometry"]["coordinates"]]}

def main():
    lugares = json.load(open(os.path.join(RAIZ, "app", "data", "lugares.json")))["lugares"]
    por_dest = {p["destacado"]: p for p in lugares if p.get("destacado")}
    salida = []
    for r in json.load(open(os.path.join(RAIZ, "curado", "recorridos.json"))):
        faltan = [d for d in r["paradas"] if d not in por_dest]
        if faltan: print("  ", r["id"], "omite paradas no encontradas:", faltan)
        ids = [por_dest[d]["id"] for d in r["paradas"] if d in por_dest]
        pts = [(por_dest[d]["lat"], por_dest[d]["lon"]) for d in r["paradas"] if d in por_dest]
        calc = ruta(pts, r["modo"]); time.sleep(2)
        salida.append({"id": r["id"], "nombre": r["nombre"], "modo": r["modo"], "intereses": r["intereses"], "lugares": ids,
                       "portada": por_dest[r["portada"]]["id"] if r.get("portada") in por_dest else None, **calc})
        print(r["id"], len(ids), "paradas,", calc["distancia_m"], "m,", round(calc["duracion_s"] / 60), "min")
    json.dump({"motor": "OSRM en routing.openstreetmap.de (FOSSGIS), datos © OpenStreetMap", "calculado": time.strftime("%Y-%m-%d"),
               "recorridos": salida}, open(os.path.join(RAIZ, "app", "data", "recorridos.json"), "w"), ensure_ascii=False, separators=(",", ":"))

if __name__ == "__main__":
    main()
