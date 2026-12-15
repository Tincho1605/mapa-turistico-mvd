#!/usr/bin/env python3
"""Genera lugares.json: lugares turísticos con coordenadas verificadas y el barrio INE al que pertenecen.
Uso: python3 lugares.py --barrios salida/barrios.geojson --out salida/lugares.json"""
import argparse, json
import geopandas as gpd
from shapely.geometry import Point
# (id, nombre, lat, lon, fuente de la coordenada)
LUGARES = [
    ("plaza_independencia", "Plaza Independencia", -34.9065, -56.19975, "Wikidata Q2099121"),
    ("mercado_puerto", "Mercado del Puerto", -34.905673, -56.211784, "Wikidata Q1921137"),
    ("av_18_julio", "Avenida 18 de Julio", -34.906, -56.1926, "Wikidata Q790443"),
    ("tristan_narvaja", "Feria de Tristán Narvaja", -34.9027953, -56.1769811, "OpenStreetMap (calle Tristán Narvaja, tramo peatonal)"),
    ("palacio_legislativo", "Palacio Legislativo", -34.89106944, -56.18726111, "Wikidata Q283417"),
    ("parque_rodo", "Parque Rodó", -34.913527777, -56.16725, "Wikidata Q984511"),
    ("faro_punta_carretas", "Faro de Punta Carretas", -34.9352356, -56.1605457, "OpenStreetMap (man_made=lighthouse)"),
    ("rambla_pocitos", "Rambla de Pocitos", -34.9145565, -56.1477433, "OpenStreetMap (Playa Pocitos)"),
    ("estadio_centenario", "Estadio Centenario", -34.894444, -56.152778, "Wikidata Q498245"),
    ("prado", "Prado", -34.863888888, -56.2025, "Wikidata Q389478"),
    ("terminal_tres_cruces", "Terminal Tres Cruces", -34.89418566, -56.16667986, "Wikidata Q1657397"),
]
ap = argparse.ArgumentParser(); ap.add_argument("--barrios", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
b = gpd.read_file(a.barrios).to_crs(32721)
out = []
for i, n, lat, lon, src in LUGARES:
    p = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(32721).iloc[0]
    hit = b[b.contains(p)]
    if len(hit): bar, nota = hit.iloc[0], None
    else:  # puntos sobre la costa: barrio más cercano
        bar = b.iloc[b.distance(p).idxmin()]; nota = f"fuera del polígono INE por {b.distance(p).min():.0f} m; se asigna el más cercano"
    out.append({"id": i, "nombre": n, "lat": lat, "lon": lon, "codigo_barrio": int(bar.codigo), "barrio": bar.nombre, "fuente": src, **({"nota": nota} if nota else {})})
    print(f"{n:28s} -> {bar.nombre}" + (f"  ({nota})" if nota else ""))
json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
