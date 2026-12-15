"""Tasa de homicidios por barrio (aprox.): homicidios por seccional -> repartidos al barrio según superficie urbana compartida."""
import re, sys, json, unicodedata
import pandas as pd, geopandas as gpd
KML, HOM, BARRIOS, LOC, POB, DATOS = sys.argv[1:7]
g = gpd.read_file(KML)
def campo(desc, k):
    m = re.search(rf"<td>{k}</td>\s*<td>([^<]*)</td>", desc); return m.group(1).strip() if m else None
g["depto"] = g.description.map(lambda d: campo(d, "DEPARTAMEN")); g["secc"] = g.description.map(lambda d: campo(d, "SECCION"))
s = g[g.depto == "MONTEVIDEO"].to_crs(32721)[["secc", "geometry"]].dissolve("secc").reset_index()
print("seccionales de Montevideo:", len(s))
h = pd.read_csv(HOM); h = h[h.DEPARTAMENTO == "MONTEVIDEO"]
f = pd.to_datetime(h.FECHA, format="%d.%m.%Y"); h = h[(f >= "2024-10-01") & (f <= "2026-09-30")]
h = h[~h.LUGAR.fillna("").str.contains("RECLUSI")]   # sin homicidios en cárceles
hs = h.JURISDICCION.str.extract(r"(\d+)")[0].value_counts()
print("homicidios en la ventana (sin cárceles):", int(hs.sum()), "| sin seccional:", int(h.JURISDICCION.str.extract(r'(\d+)')[0].isna().sum()))
b = gpd.read_file(BARRIOS).to_crs(32721)
loc = gpd.read_file(LOC).set_crs(32721, allow_override=True); urb = loc[(loc.DEPTO == 1) & (loc.NOMBLOC == "MONTEVIDEO")].union_all()
b["geometry"] = b.geometry.intersection(urb)
def norm(x): return "".join(c for c in unicodedata.normalize("NFD", str(x).upper().strip()) if unicodedata.category(c) != "Mn" or c == "̃")
d = json.load(open(DATOS)); ine = {str(k): norm(v["nombre_ine"]) for k, v in d["barrios"].items()}
pob = pd.read_excel(POB, header=None).iloc[6:, :2].dropna(); pob.columns = ["b", "pob"]; pob = pob.set_index(pob.b.map(norm)).pob.astype(float)
b["pob"] = b.codigo.astype(str).map(ine).map(pob)
x = gpd.overlay(b[["codigo", "nombre", "pob", "geometry"]], s, how="intersection"); x["a"] = x.area
x["frac_barrio"] = x.a / x.groupby("codigo").a.transform("sum")
x["pob_parte"] = x.pob * x.frac_barrio                         # población del barrio repartida por superficie
pob_secc = x.groupby("secc").pob_parte.sum()
x["hom_parte"] = x.secc.map(hs).fillna(0) * x.pob_parte / x.secc.map(pob_secc)
r = x.groupby(["codigo", "nombre"]).agg(hom=("hom_parte", "sum"), pob=("pob", "first")).reset_index()
r["tasa_100k_anual"] = r.hom / r.pob * 100000 / 2
r["nivel"] = pd.cut(r.tasa_100k_anual.rank(pct=True), [0, .5, .8, 1], labels=["verde", "amarillo", "rojo"])
r = r.sort_values("tasa_100k_anual", ascending=False)
print(r.head(15).round(1).to_string(index=False))
for n in ["Cerro", "Casabó, Pajas Blancas", "Centro", "Ciudad Vieja", "Pocitos", "Punta Carretas"]:
    print(r[r.nombre == n].round(1).to_string(index=False, header=False))
r.to_csv("/home/claude/extra/homicidios_por_barrio_aprox.csv", index=False)

# --- guardar en datos.json (se corre después de procesar_datos.py) ---
c50, c80 = r.tasa_100k_anual.quantile([.5, .8]).values
def niv(v): return "bajo" if v <= c50 else ("medio" if v <= c80 else "alto")
for _, fila in r.iterrows():
    d["barrios"][str(int(fila.codigo))]["homicidios"] = {"tasa_100k_anual": round(float(fila.tasa_100k_anual), 1), "nivel": niv(fila.tasa_100k_anual)}
mot = h.MOTIVO_APARENTE.value_counts(normalize=True)
d["meta"]["homicidios"] = {
    "fuente": "Ministerio del Interior – Homicidios dolosos consumados (catalogodatos.gub.uy); seccionales policiales (Ministerio del Interior); población por barrio (INE, Censo 2023)",
    "metodo": "Homicidios de los mismos 24 meses (sin los ocurridos en cárceles), contados por seccional policial y repartidos entre los barrios según la población de cada parte. Tasa anual por 100.000 habitantes. Es una aproximación: el dato oficial no trae barrio.",
    "total": int(len(h)), "pct_ajuste_de_cuentas": round(float(mot.get("AJUSTE DE CUENTAS/ CONFLICTOS ENTRE CRIMINALES", 0)) * 100),
    "cortes": {"p50": round(float(c50), 1), "p80": round(float(c80), 1)}}
json.dump(d, open(DATOS, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("datos.json actualizado con homicidios; cortes", d["meta"]["homicidios"]["cortes"])
