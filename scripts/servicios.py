#!/usr/bin/env python3
"""Genera servicios.json: comisarías (Ministerio del Interior) y hospitales públicos con puerta de emergencia (ASSE).
Uso: python3 servicios.py --comisarias comisarias.kml --asse unidades_asistenciales.csv --out salida/servicios.json"""
import argparse, json, re
import pandas as pd, geopandas as gpd
ap = argparse.ArgumentParser(); ap.add_argument("--comisarias", required=True); ap.add_argument("--asse", required=True); ap.add_argument("--out", required=True); a = ap.parse_args()
def limpio(x):
    x = "" if pd.isna(x) else str(x).strip()
    return "" if x.upper() in ("S/D", "NAN", "") else x
def titulo(x): return " ".join(w.capitalize() if len(w) > 2 else w.lower() for w in limpio(x).split())
out = []
c = gpd.read_file(a.comisarias)
c = c[c.DEPTO.astype(str).str.upper().str.contains("MONTEVIDEO")]
for _, r in c.iterrows():
    out.append({"tipo": "comisaria", "nombre": f"Seccional {int(r.SECCIONAL)}", "direccion": titulo(r.DIRECCION),
                "telefono": re.sub(r"\D", "", limpio(r.TELEFONO)), "lat": round(r.geometry.y, 6), "lon": round(r.geometry.x, 6),
                "fuente": "Ministerio del Interior – Comisarías (catalogodatos.gub.uy)"})
h = pd.read_csv(a.asse, sep=None, engine="python", encoding="utf-8-sig")
h = h[(h.Departamento.astype(str).str.upper() == "MONTEVIDEO") & (h.Categoria == "HOSPITAL") & (h["Puerta Emergencia"] == "SI")]
h = h[~h.Nombre.isin(["RAP METROPOLITANA", "HOSPITAL VILARDEBO"])]   # red de primer nivel y hospital psiquiátrico
for _, r in h.iterrows():
    dire = " ".join(p for p in [titulo(r.Calle), limpio(r["Nro Puerta"])] if p)
    if limpio(r.Esquina): dire += f" esq. {titulo(r.Esquina)}"
    tel = re.split(r"[–-]", limpio(r.Telefono))[0].strip()
    out.append({"tipo": "hospital", "nombre": titulo(r.Nombre), "direccion": dire, "telefono": re.sub(r"\D", "", tel),
                "lat": round(float(r.Latitud), 6), "lon": round(float(r.Longitud), 6), "fuente": "ASSE – Unidades asistenciales (catalogodatos.gub.uy)"})
json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(out), "servicios:", sum(o["tipo"] == "comisaria" for o in out), "comisarías,", sum(o["tipo"] == "hospital" for o in out), "hospitales")
for o in out:
    if o["tipo"] == "hospital": print(" ", o["nombre"], "|", o["direccion"], "|", o["telefono"])
