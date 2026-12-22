"""Prepara los datos de la capa «Información de seguridad» a partir de los archivos oficiales.

No procesa nada en el navegador: este script agrega más de un millón de denuncias en tablas chicas
(barrio × mes × franja horaria × tipo de día) que la app descarga solo cuando se activa la capa.

Fuentes (todas oficiales, ver METODOLOGIA_SEGURIDAD.md):
  - Ministerio del Interior – Delitos denunciados en el Uruguay (catalogodatos.gub.uy):
      «Denuncias de otros delitos» (rapiñas, hurtos, lesiones, violencia doméstica, abigeato) con barrio de Montevideo
      «Homicidios dolosos consumados» (solo con seccional policial, sin barrio)
  - Ministerio del Interior – Seccionales policiales (límites, KML)
  - INE – Barrios de Montevideo (2011) y localidades censales; INE – Censo 2023, población por barrio

Uso:
  python3 scripts/seguridad_preparar.py --delitos delitos.csv --homicidios homicidios.csv --seccionales seccionales.kml \
      --ine datos/ine2011 --poblacion pob_barrios_2023.xlsx --version-delitos 2026-10-20 --version-homicidios 2026-10-19

Qué hace:
  1. Montevideo; rapiñas, hurtos y lesiones por barrio. Violencia doméstica solo como total de la ciudad (no se ubica en el mapa).
     Abigeato no se usa (delito rural, sin sentido en una guía urbana).
  2. Últimos 120 meses completos (10 años: alcanza para comparar 5 años con los 5 anteriores).
  3. Franja según la HORA DE OCURRENCIA registrada: madrugada 00–05, mañana 06–11, tarde 12–18, noche 19–23.
     Sin hora → «sin hora» (nunca se inventa una franja). La hora «24» del archivo de homicidios se toma como 00.
  4. Tipo de día según DIA_SEMANA de ocurrencia: lunes a viernes, sábado, domingo.
  5. Homicidios: por seccional policial (la única ubicación publicada). No se reparten entre barrios.
  6. Verifica que las tablas sumen exactamente lo mismo que los archivos y escribe app/data/seguridad/*.json
     y app/data/barrios.geojson + app/data/datos.json (nombres y etiquetas de barrios).
"""
import shutil
import argparse, json, re, sys, unicodedata
from pathlib import Path
import numpy as np, pandas as pd, geopandas as gpd

RAIZ = Path(__file__).resolve().parent.parent
MESES = 120
FRANJAS = ["madrugada", "manana", "tarde", "noche", "sinhora"]
def franja_de_hora(h):
    if h is None: return 4
    h = 0 if h == 24 else h
    return 0 if h <= 5 else 1 if h <= 11 else 2 if h <= 18 else 3
DIAS = ["habil", "sabado", "domingo"]
def dia_de(s):
    s = norm(s)
    return 1 if s == "SABADO" else 2 if s == "DOMINGO" else 0
DELITOS = {"RAPIÑA": "rap", "HURTO": "hur", "LESIONES": "les"}
ALIAS = {"VILLA GARCIA, MANGA RUR.": "VILLA GARCIA, MANGA RURAL"}
CRS = 32721
NOMBRE_VISIBLE = {
    "Cordon": "Cordón", "Parque Rodo": "Parque Rodó", "Malvin": "Malvín", "Malvin Norte": "Malvín Norte",
    "Maroñas, Parque Guarani": "Maroñas, Parque Guaraní", "Jardines del Hipodromo": "Jardines del Hipódromo",
    "Ituzaingo": "Ituzaingó", "Union": "Unión", "Mercado Modelo, Bolivar": "Mercado Modelo, Bolívar",
    "Casabo, Pajas Blancas": "Casabó, Pajas Blancas", "Conciliacion": "Conciliación", "Nuevo Paris": "Nuevo París",
    "Tres Ombues, Victoria": "Tres Ombúes, Victoria", "Colon Sureste, Abayuba": "Colón Sureste, Abayubá",
    "Colon Centro y Noroeste": "Colón Centro y Noroeste", "Villa Garcia, Manga Rur.": "Villa García, Manga Rur.",
}

def norm(s):
    s = unicodedata.normalize("NFD", str(s).upper().strip())
    return "".join(c for c in s if unicodedata.category(c) != "Mn" or c == "̃")

def tabla(df, meses, clave):
    """Cuenta por clave × mes × franja × día → {clave: [MESES*5*3 enteros]} (índice = mes*15 + franja*3 + día)."""
    idx_mes = {m: i for i, m in enumerate(meses)}
    df = df[df.mes.isin(idx_mes)]
    pos = df.mes.map(idx_mes) * 15 + df.franja * 3 + df.dia
    out = {}
    for k, sub in pos.groupby(df[clave]):
        arr = np.bincount(sub.values.astype(int), minlength=len(meses) * 15)
        out[k] = arr.astype(int).tolist()
    return out

def main():
    ap = argparse.ArgumentParser()
    for x in ("--delitos", "--homicidios", "--version-delitos", "--version-homicidios"):
        ap.add_argument(x, required=True)
    ap.add_argument("--seccionales"); ap.add_argument("--ine"); ap.add_argument("--poblacion")
    ap.add_argument("--version-seccionales", default="2025-01-17")
    ap.add_argument("--minimo-hasta", help="AAAA-MM: abortar sin escribir nada si los datos terminan antes (archivo incompleto o equivocado)")
    ap.add_argument("--base", help="usar curado/seguridad_base.json (actualización trimestral: solo hacen falta los dos CSV)")
    a = ap.parse_args()
    if not a.base and not (a.seccionales and a.ine and a.poblacion): sys.exit("Falta --base o bien --seccionales, --ine y --poblacion")
    out = RAIZ / "app" / "data" / "seguridad"; out.mkdir(parents=True, exist_ok=True)

    # ---------- denuncias ----------
    cols = ["DELITO", "VICT_RAP", "VICT_HUR", "TENTATIVA", "FECHA", "DIA_SEMANA", "HORA", "DEPTO", "BARRIO_MONTEVIDEO"]
    df = pd.read_csv(a.delitos, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False, usecols=cols)
    df = df[df.DEPTO == "MONTEVIDEO"].copy()
    df["F"] = pd.to_datetime(df.FECHA, format="%d.%m.%Y")
    fmax = df.F.max()
    ultimo = fmax.to_period("M") if fmax.normalize() == (fmax + pd.offsets.MonthEnd(0)).normalize() else fmax.to_period("M") - 1
    meses = [str(p) for p in pd.period_range(ultimo - (MESES - 1), ultimo, freq="M")]
    if a.minimo_hasta and meses[-1] < a.minimo_hasta:
        sys.exit(f"ERROR: los datos terminan en {meses[-1]}, antes que los publicados ({a.minimo_hasta}). No se escribió nada.")
    df["mes"] = df.F.dt.to_period("M").astype(str)
    df["hora"] = pd.to_numeric(df.HORA.where(df.HORA != "SIN DATO"), errors="coerce")
    df["franja"] = df.hora.map(lambda h: franja_de_hora(None if pd.isna(h) else int(h)))
    df["dia"] = df.DIA_SEMANA.map(dia_de)
    df = df[df.mes.isin(set(meses))]

    # ---------- barrios (INE) ----------
    if a.base:
        base = json.load(open(a.base))
        cod_de = {v["clave"]: k for k, v in base["barrios"].items()}
    else:
        ine = Path(a.ine)
        g = gpd.read_file(ine / "ine_barrios_mvd_nbi85.shp"); g = (g.set_crs(CRS) if g.crs is None else g).to_crs(CRS)
        loc = gpd.read_file(ine / "ine_loc11_pg.shp"); loc = (loc.set_crs(CRS) if loc.crs is None else loc).to_crs(CRS)
        urbano = loc[(loc.DEPTO == 1) & (loc.NOMBLOC == "MONTEVIDEO")].union_all()
        g["km2"] = g.geometry.intersection(urbano).area / 1e6
        g["clave"] = g.NOMBBARR.map(lambda n: ALIAS.get(norm(n), norm(n)))
        cod_de = dict(zip(g.clave, g.NROBARRIO.astype(int).astype(str)))
        pob = pd.read_excel(a.poblacion, header=None).iloc[:, :2].dropna()
        pob.columns = ["b", "n"]; pob = pob[pd.to_numeric(pob.n, errors="coerce").notna()]
        pob_de = {ALIAS.get(norm(b), norm(b)): int(n) for b, n in zip(pob.b, pob.n) if norm(b) not in ("TOTAL", "SIN DATO DE BARRIO")}
        faltan = set(g.clave) - set(pob_de)
        if faltan: sys.exit(f"ERROR: barrios sin población: {faltan}")


        base = {"barrios": {cod: {"nombre": NOMBRE_VISIBLE.get(r.NOMBBARR, r.NOMBBARR), "clave": r.clave, "km2": round(float(r.km2), 3), "pob2023": pob_de[r.clave]}
                            for cod, r in ((str(int(r.NROBARRIO)), r) for _, r in g.iterrows())}}
    df["b"] = df.BARRIO_MONTEVIDEO.map(norm)
    sin_clasif = df.b == "SIN CLASIFICAR"
    desconocidos = set(df.b[~sin_clasif]) - set(cod_de)
    if desconocidos: sys.exit(f"ERROR: barrios del CSV que no están en el mapa del INE: {sorted(desconocidos)}")
    df["cod"] = df.b.map(cod_de)

    barrios, subtipos = {}, {}
    ult12 = set(meses[-12:])
    for delito, k in DELITOS.items():
        sub = df[(df.DELITO == delito) & ~sin_clasif]
        for cod, arr in tabla(sub, meses, "cod").items():
            barrios.setdefault(cod, {})[k] = arr
        if k in ("rap", "hur"):
            col = "VICT_RAP" if k == "rap" else "VICT_HUR"
            s = sub[sub.mes.isin(ult12)].groupby(["cod", col]).size()
            for (cod, v), n in s.items(): subtipos.setdefault(cod, {}).setdefault(k, {})[v.strip().capitalize()] = int(n)
    vacio = [0] * (MESES * 15)
    for cod in cod_de.values():
        for k in DELITOS.values(): barrios.setdefault(cod, {}).setdefault(k, vacio)

    # verificación: lo que entra en las tablas es exactamente lo del archivo
    for delito, k in DELITOS.items():
        esperado = int(((df.DELITO == delito) & ~sin_clasif).sum())
        suma = sum(sum(b[k]) for b in barrios.values())
        if suma != esperado: sys.exit(f"ERROR de suma en {k}: {suma} ≠ {esperado}")

    # ciudad entera (incluye denuncias sin barrio) y violencia doméstica solo agregada
    ciudad = {}
    for delito, k in list(DELITOS.items()) + [("VIOLENCIA DOMÉSTICA", "vd")]:
        sub = df[df.DELITO == delito].assign(todo="mvd")
        ciudad[k] = tabla(sub, meses, "todo").get("mvd", vacio)
    sin_barrio = {k: int(((df.DELITO == d) & sin_clasif).sum()) for d, k in DELITOS.items()}
    tentativas = {k: round(float((df[df.DELITO == d].TENTATIVA == "SI").mean() * 100), 1) for d, k in DELITOS.items()}
    con_hora = {k: round(float((df[df.DELITO == d].franja != 4).mean() * 100), 1) for d, k in DELITOS.items()}

    info_barrios = {cod: {"nombre": v["nombre"], "km2": v["km2"], "pob2023": v["pob2023"], "subtipos_12m": subtipos.get(cod, {})} for cod, v in base["barrios"].items()}

    # ---------- homicidios por seccional ----------
    h = pd.read_csv(a.homicidios, dtype=str, keep_default_na=False)
    h = h[h.DEPARTAMENTO == "MONTEVIDEO"].copy()
    h["F"] = pd.to_datetime(h.FECHA, format="%d.%m.%Y"); h["mes"] = h.F.dt.to_period("M").astype(str)
    h = h[h.mes.isin(set(meses))]
    h["hora"] = pd.to_numeric(h.HORA.where(h.HORA != "SIN DATO"), errors="coerce")
    h["franja"] = h.hora.map(lambda x: franja_de_hora(None if pd.isna(x) else int(x)))
    h["dia"] = h.DIA_SEMANA.map(dia_de)
    h["secc"] = h.JURISDICCION.str.extract(r"SECCIONAL (\d+)")[0]
    if h.secc.isna().any(): sys.exit(f"ERROR: homicidios sin seccional reconocible: {h[h.secc.isna()].JURISDICCION.unique()}")
    hom = tabla(h, meses, "secc")
    if sum(sum(v) for v in hom.values()) != len(h): sys.exit("ERROR de suma en homicidios")

    if a.base:
        secc = {k: {**v, "hom": hom.get(k, vacio)} for k, v in base["seccionales"].items()}
    else:
        s = gpd.read_file(a.seccionales)
        attrs = s.description.map(lambda d: dict(re.findall(r"<td>([^<]*)</td>\s*<td>([^<]*)</td>", d or "")))
        s["depto"] = attrs.map(lambda x: x.get("DEPARTAMEN")); s["secc"] = attrs.map(lambda x: str(int(x.get("SECCION", "0"))))
        s["nombre"] = attrs.map(lambda x: (x.get("NOMBRE") or "").strip().title())
        s = s[s.depto == "MONTEVIDEO"].to_crs(CRS)
        s["geometry"] = s.geometry.buffer(0)
        s = s.dissolve(by="secc", as_index=False, aggfunc="first")
        s["km2"] = s.geometry.area / 1e6
        secc = {r.secc: {"nombre": f"Seccional {r.secc}", "comisaria": r.nombre, "km2": round(float(r.km2), 2), "hom": hom.get(r.secc, vacio)} for _, r in s.iterrows()}
        geo_s = s[["secc", "geometry"]].copy(); geo_s["geometry"] = geo_s.geometry.simplify(20)
        geo_s = geo_s.to_crs(4326).rename(columns={"secc": "codigo"})
        geo_s.to_file(out / "seccionales.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
        base["seccionales"] = {k: {x: v[x] for x in ("nombre", "comisaria", "km2")} for k, v in secc.items()}
    faltan = set(hom) - set(secc)
    if faltan: sys.exit(f"ERROR: seccionales con homicidios sin polígono: {faltan}")

    hoy = pd.Timestamp.now(tz="America/Montevideo").strftime("%Y-%m-%d")
    meta = {
        "fuente": "Ministerio del Interior – Delitos denunciados en el Uruguay",
        "url": "https://catalogodatos.gub.uy/dataset/ministerio-del-interior-delitos_denunciados_en_el_uruguay",
        "manual": "https://www.gub.uy/ministerio-interior/comunicacion/publicaciones/manual-general-procesamientos-estadisticos-enero-2026",
        "version_fuente": {"denuncias": a.version_delitos, "homicidios": a.version_homicidios, "seccionales": a.version_seccionales},
        "frecuencia": "trimestral",
        "disponible": {"desde": meses[0], "hasta": meses[-1], "ultimo_dia": fmax.strftime("%Y-%m-%d")},
        "meses": meses, "franjas": FRANJAS, "dias": DIAS,
        "horas": {"madrugada": "00:00–05:59", "manana": "06:00–11:59", "tarde": "12:00–18:59", "noche": "19:00–23:59"},
        "con_hora_pct": con_hora, "tentativas_pct": tentativas, "sin_barrio": sin_barrio,
        "poblacion": "INE – Censo 2023, población por barrio", "barrios": "INE – Barrios de Montevideo (2011); superficie urbanizada según localidades censales 2011",
        "generado": hoy,
    }
    json.dump({"meta": meta, "barrios": barrios, "info": info_barrios, "ciudad": ciudad},
              open(out / "barrios.json", "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump({"meta": {**meta, "fuente": "Ministerio del Interior – Homicidios dolosos consumados (por seccional policial)",
                        "limites": "Ministerio del Interior – Seccionales policiales"}, "seccionales": secc},
              open(out / "seccionales.json", "w"), ensure_ascii=False, separators=(",", ":"))

    # ---------- límites de barrios (parte urbanizada) y lista de barrios para la app (solo en modo completo) ----------
    if not a.base:
        geo = g[["NROBARRIO", "NOMBBARR", "geometry"]].copy()
        geo["NOMBBARR"] = geo.NOMBBARR.map(lambda n: NOMBRE_VISIBLE.get(n, n))
        geo["geometry"] = geo.geometry.intersection(urbano).buffer(0).simplify(15)
        etiquetas = {str(int(r.NROBARRIO)): r.geometry.representative_point() for _, r in geo.iterrows()}
        et = gpd.GeoSeries(list(etiquetas.values()), crs=CRS).to_crs(4326)
        geo = geo.to_crs(4326).rename(columns={"NROBARRIO": "codigo", "NOMBBARR": "nombre"})
        geo.to_file(RAIZ / "app" / "data" / "barrios.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
        # la app lee barrios.json (mismo contenido): el servidor comprime .json y no .geojson. El .geojson queda para versiones viejas ya instaladas.
        shutil.copy(RAIZ / "app" / "data" / "barrios.geojson", RAIZ / "app" / "data" / "barrios.json")
        lista = {cod: {"nombre": info_barrios[cod]["nombre"], "etiqueta": [round(p.y, 5), round(p.x, 5)]} for cod, p in zip(etiquetas, et)}
        json.dump({"meta": {"fuente": meta["barrios"], "generado": hoy}, "barrios": lista},
                  open(RAIZ / "app" / "data" / "datos.json", "w"), ensure_ascii=False, separators=(",", ":"))
        json.dump({**base, "_nota": "Generado por seguridad_preparar.py desde INE (barrios 2011, Censo 2023) y Ministerio del Interior (seccionales). Permite actualizar solo con los CSV."},
                  open(RAIZ / "curado" / "seguridad_base.json", "w"), ensure_ascii=False, indent=1)

    print(json.dumps({"meses": [meses[0], meses[-1]], "denuncias_por_tipo": {k: sum(sum(b[k]) for b in barrios.values()) for k in DELITOS.values()},
                      "violencia_domestica_ciudad": sum(ciudad["vd"]), "homicidios": len(h), "sin_barrio": sin_barrio,
                      "con_hora_pct": con_hora, "seccionales": len(secc)}, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
