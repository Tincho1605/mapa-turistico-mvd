#!/usr/bin/env python3
"""
Procesa las denuncias del Ministerio del Interior y genera los archivos chicos de la app.

Uso:
  python3 procesar_datos.py --csv otros-delitos-2.csv --shp ine_barrios_mvd_nbi85.shp --out salida/

Hace:
  1. Lee el CSV oficial (UTF-8 con BOM, separador ';').
  2. Se queda con Montevideo, rapiñas y hurtos, y los últimos 24 meses completos.
  3. Franjas (Día/Tarde/Noche): rapiñas a transeúnte + arrebatos (tentativas incluidas).
     Capa 'Hurtos (sin horario)': hurto de vehículo + hurto en interior de vehículo.
  4. Índice = denuncias por km² y por hora de la franja, promedio mensual.
  5. Cortes por percentil (p50 / p80): los mismos para las tres franjas;
     la capa sin horario tiene los suyos.
  6. Barrios con muy pocos casos -> 'datos insuficientes' (gris).
  7. Escribe datos.json (índices y niveles) y barrios.geojson (límites simplificados).
"""
import argparse, json, sys, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd

# ---------------- Configuración (cambiar acá si se decide otra cosa) ----------------
RAPINA_INCLUIDAS = {"TRANSEÚNTE"}                      # VICT_RAP
HURTO_CON_HORA = {"A TRANSEUNTE (ARREBATO)"}           # VICT_HUR con hora
HURTO_SIN_HORA = {"DE VEHICULO", "EN INT. DE VEHICULO"}  # capa sin horario
INCLUIR_TENTATIVAS = True
MESES = 24
MIN_CASOS = 20   # menos de esto en el período (barrio y franja/capa) -> datos insuficientes
P_VERDE, P_AMARILLO = 50, 80

FRANJAS = {  # horas (0-23) de cada franja
    "dia":       list(range(6, 13)),   # 06:00-12:59 -> 7 h
    "tarde":     list(range(13, 20)),  # 13:00-19:59 -> 7 h
    "noche":     list(range(20, 24)),  # 20:00-23:59 -> 4 h
    "madrugada": list(range(0, 6)),    # 00:00-05:59 -> 6 h
}
CORTES_POR_FRANJA = True  # cada franja con sus propios percentiles (si False, cortes comunes)
# Diferencias de escritura entre el mapa del INE y el CSV (verificadas a mano)
ALIAS_SHP_A_CSV = {"VILLA GARCIA, MANGA RUR.": "VILLA GARCIA, MANGA RURAL"}
CRS_INE = 32721
# Solo tildes que faltan en el mapa del INE (no se cambian ni expanden nombres)
NOMBRE_VISIBLE = {
    "Cordon": "Cordón", "Parque Rodo": "Parque Rodó", "Malvin": "Malvín", "Malvin Norte": "Malvín Norte",
    "Maroñas, Parque Guarani": "Maroñas, Parque Guaraní", "Jardines del Hipodromo": "Jardines del Hipódromo",
    "Ituzaingo": "Ituzaingó", "Union": "Unión", "Mercado Modelo, Bolivar": "Mercado Modelo, Bolívar",
    "Casabo, Pajas Blancas": "Casabó, Pajas Blancas", "Conciliacion": "Conciliación", "Nuevo Paris": "Nuevo París",
    "Tres Ombues, Victoria": "Tres Ombúes, Victoria", "Colon Sureste, Abayuba": "Colón Sureste, Abayubá",
    "Colon Centro y Noroeste": "Colón Centro y Noroeste", "Villa Garcia, Manga Rur.": "Villa García, Manga Rur.",
}  # WGS84 / UTM 21S, según la ficha de metadatos del INE
ETIQ_CRIMEN = {
    "RAPIÑA|TRANSEÚNTE": "rapina_transeunte",
    "HURTO|A TRANSEUNTE (ARREBATO)": "arrebato",
    "HURTO|DE VEHICULO": "hurto_vehiculo",
    "HURTO|EN INT. DE VEHICULO": "hurto_interior_vehiculo",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s).upper().strip())
    return "".join(c for c in s if unicodedata.category(c) != "Mn" or c == "̃")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--shp", required=True, help="ine_barrios_mvd_nbi85.shp")
    ap.add_argument("--loc", required=True, help="ine_loc11_pg.shp (localidades censales INE 2011)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)

    cols = ["DELITO", "VICT_RAP", "VICT_HUR", "TENTATIVA", "FECHA", "DIA_SEMANA", "HORA", "DEPTO", "BARRIO_MONTEVIDEO"]
    df = pd.read_csv(a.csv, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False, usecols=cols)
    df = df[(df.DEPTO == "MONTEVIDEO") & df.DELITO.isin(["RAPIÑA", "HURTO"])].copy()
    df["F"] = pd.to_datetime(df.FECHA, format="%d.%m.%Y")

    # --- últimos 24 meses completos ---
    fmax = df.F.max()
    fin_mes = fmax + pd.offsets.MonthEnd(0)
    ultimo = fmax.to_period("M") if fmax.normalize() == fin_mes.normalize() else fmax.to_period("M") - 1
    primero = ultimo - (MESES - 1)
    df = df[(df.F.dt.to_period("M") >= primero) & (df.F.dt.to_period("M") <= ultimo)]
    if not INCLUIR_TENTATIVAS:
        df = df[df.TENTATIVA == "NO"]

    # --- clasificar ---
    rap = (df.DELITO == "RAPIÑA") & df.VICT_RAP.isin(RAPINA_INCLUIDAS)
    con_hora = rap | ((df.DELITO == "HURTO") & df.VICT_HUR.isin(HURTO_CON_HORA))
    sin_hora = (df.DELITO == "HURTO") & df.VICT_HUR.isin(HURTO_SIN_HORA)
    df["tipo"] = np.where(df.DELITO == "RAPIÑA", "RAPIÑA|" + df.VICT_RAP, "HURTO|" + df.VICT_HUR)
    df["tipo"] = df.tipo.map(ETIQ_CRIMEN)
    ch = df[con_hora].copy()
    sh = df[sin_hora].copy()
    if (ch.HORA == "SIN DATO").any():
        sys.exit("ERROR: hay denuncias de las franjas sin hora; revisar filtros.")
    ch["h"] = ch.HORA.astype(int)
    ch["franja"] = ch.h.map({h: f for f, hs in FRANJAS.items() for h in hs})

    sin_clasif = {"franjas": int((ch.BARRIO_MONTEVIDEO == "SIN CLASIFICAR").sum()),
                  "sin_horario": int((sh.BARRIO_MONTEVIDEO == "SIN CLASIFICAR").sum())}
    ch = ch[ch.BARRIO_MONTEVIDEO != "SIN CLASIFICAR"]
    sh = sh[sh.BARRIO_MONTEVIDEO != "SIN CLASIFICAR"]

    # --- barrios ---
    g = gpd.read_file(a.shp)
    if g.crs is None:
        g = g.set_crs(CRS_INE)
    g = g.to_crs(CRS_INE)
    g["km2_total"] = g.area / 1e6
    # Superficie urbanizada: parte del barrio dentro de la localidad censal 'Montevideo' (INE 2011).
    # Así los barrios con mucho campo no quedan "verdes" solo por ser grandes.
    loc = gpd.read_file(a.loc)
    if loc.crs is None:
        loc = loc.set_crs(CRS_INE)
    loc = loc.to_crs(CRS_INE)
    urbano = loc[(loc.DEPTO == 1) & (loc.NOMBLOC == "MONTEVIDEO")].union_all()
    g["km2"] = g.geometry.intersection(urbano).area / 1e6
    if (g.km2 < 0.05).any():
        sys.exit(f"ERROR: barrios sin superficie urbana: {g.loc[g.km2 < 0.05, 'NOMBBARR'].tolist()}")
    g["parte_urbana"] = g.km2 / g.km2_total
    g["clave"] = g.NOMBBARR.map(lambda n: ALIAS_SHP_A_CSV.get(norm(n), norm(n)))
    claves_csv = set(map(norm, pd.concat([ch.BARRIO_MONTEVIDEO, sh.BARRIO_MONTEVIDEO]).unique()))
    faltan = claves_csv - set(g.clave)
    if faltan:
        sys.exit(f"ERROR: barrios del CSV que no están en el mapa: {sorted(faltan)}")
    ch["clave"] = ch.BARRIO_MONTEVIDEO.map(norm)
    sh["clave"] = sh.BARRIO_MONTEVIDEO.map(norm)

    # --- conteos e índice ---
    horas = {f: len(hs) for f, hs in FRANJAS.items()}
    cnt = ch.groupby(["clave", "franja"]).size().unstack(fill_value=0).reindex(index=g.clave, columns=list(FRANJAS), fill_value=0)
    cnt_sh = sh.groupby("clave").size().reindex(g.clave, fill_value=0)
    area = g.set_index("clave").km2
    idx = pd.DataFrame({f: cnt[f] / MESES / area / horas[f] for f in FRANJAS})
    idx_sh = cnt_sh / MESES / area

    # cortes: por franja (o comunes), solo barrios con datos suficientes
    vals = np.concatenate([idx[f][cnt[f] >= MIN_CASOS].values for f in FRANJAS])
    c50, c80 = np.percentile(vals, [P_VERDE, P_AMARILLO])
    cortes = {f: (tuple(np.percentile(idx[f][cnt[f] >= MIN_CASOS].values, [P_VERDE, P_AMARILLO])) if CORTES_POR_FRANJA else (c50, c80)) for f in FRANJAS}
    vals_sh = idx_sh[cnt_sh >= MIN_CASOS].values
    s50, s80 = np.percentile(vals_sh, [P_VERDE, P_AMARILLO])

    def nivel(v, n, lo, hi):
        if n < MIN_CASOS:
            return "insuficiente"
        return "bajo" if v <= lo else ("medio" if v <= hi else "alto")

    # tipo más denunciado por barrio y franja
    top = ch.groupby(["clave", "franja", "tipo"]).size().reset_index(name="n")
    top = top.sort_values("n", ascending=False).drop_duplicates(["clave", "franja"]).set_index(["clave", "franja"])
    top_sh = sh.groupby(["clave", "tipo"]).size().reset_index(name="n").sort_values("n", ascending=False).drop_duplicates("clave").set_index("clave")

    porhora = (ch.groupby(["clave", "h"]).size().unstack(fill_value=0)
               .reindex(index=g.clave, columns=range(24), fill_value=0) / MESES)
    # variación de verano (dic-mar) contra el resto del año, robos en la calle, por barrio
    mes = ch.F.dt.month
    ver = ch[mes.isin([12, 1, 2, 3])].groupby("clave").size() / 8     # 8 meses de verano en 24
    res = ch[~mes.isin([12, 1, 2, 3])].groupby("clave").size() / 16   # 16 meses del resto
    verano_pct = ((ver / res - 1) * 100).reindex(g.clave).fillna(0)
    fds = ch.assign(f=ch.DIA_SEMANA.isin(["SABADO", "SÁBADO", "DOMINGO"])).groupby("clave").f.mean() * 100

    # punto para la etiqueta del nombre (dentro de la parte urbana del barrio)
    etiquetas = {}
    for _, r in g.iterrows():
        geom = r.geometry.intersection(urbano)
        geom = geom if not geom.is_empty else r.geometry
        pt = gpd.GeoSeries([geom.representative_point()], crs=CRS_INE).to_crs(4326).iloc[0]
        etiquetas[r.clave] = [round(pt.y, 5), round(pt.x, 5)]

    barrios = {}
    filas_tabla = []
    for _, r in g.iterrows():
        k = r.clave
        b = {"nombre": NOMBRE_VISIBLE.get(r.NOMBBARR, r.NOMBBARR), "nombre_ine": r.NOMBBARR, "codigo_ine": int(r.NROBARRIO), "km2_urbano": round(float(r.km2), 3),
             "km2_total": round(float(r.km2_total), 3), "parte_urbana": round(float(r.parte_urbana), 2),
             "extenso_con_zona_rural": bool(r.parte_urbana < 0.9),
             # perfil por hora (0-23): promedio mensual de denuncias de las franjas
             "por_hora": [round(float(x), 2) for x in porhora.loc[k].values],
             "fin_de_semana_pct": round(float(fds.get(k, 0)), 1),
             "verano_pct": round(float(verano_pct.get(k, 0))),
             "etiqueta": etiquetas[k],
             "franjas": {}}
        for f in FRANJAS:
            n = int(cnt.at[k, f]); v = float(idx.at[k, f])
            b["franjas"][f] = {"casos": n, "indice": round(v, 4), "nivel": nivel(v, n, *cortes[f]),
                               "tipo_top": top.tipo.get((k, f)) if n else None}
        n = int(cnt_sh[k]); v = float(idx_sh[k])
        b["sin_horario"] = {"casos": n, "indice": round(v, 4), "nivel": nivel(v, n, s50, s80),
                            "tipo_top": top_sh.tipo.get(k) if n else None}
        barrios[str(int(r.NROBARRIO))] = b
        filas_tabla.append({"barrio": r.NOMBBARR, "km2": round(float(r.km2), 2),
                            **{f"{f}_casos": b["franjas"][f]["casos"] for f in FRANJAS},
                            **{f"{f}_indice": b["franjas"][f]["indice"] for f in FRANJAS},
                            **{f"{f}_nivel": b["franjas"][f]["nivel"] for f in FRANJAS},
                            "sinhorario_casos": b["sin_horario"]["casos"],
                            "sinhorario_indice": b["sin_horario"]["indice"],
                            "sinhorario_nivel": b["sin_horario"]["nivel"]})

    meta = {
        "fuente": "Ministerio del Interior – Delitos denunciados en el Uruguay (catalogodatos.gub.uy); barrios: INE, aproximación a barrios de Montevideo (2011)",
        "licencia": "Licencia DAG de Uruguay (datos del Ministerio del Interior); INE: uso libre citando la fuente",
        "periodo": {"desde": str(primero), "hasta": str(ultimo), "meses": MESES},
        "generado": pd.Timestamp.now(tz="America/Montevideo").strftime("%Y-%m-%d"),
        "franjas": {f: {"horas": horas[f], "desde": hs[0], "hasta": hs[-1]} for f, hs in FRANJAS.items()},
        "criterios": {"franjas": "Rapiñas a transeúnte y arrebatos (hurto a transeúnte), tentativas incluidas",
                      "sin_horario": "Hurto de vehículo y hurto en interior de vehículo, tentativas incluidas",
                      "min_casos": MIN_CASOS},
        "indice": "Denuncias por km² urbanizado (localidad Montevideo, INE 2011) y por hora de la franja, promedio mensual (sin horario: por km², promedio mensual)",
        "cortes_franjas": {f: {"p50": round(float(a), 4), "p80": round(float(b_), 4)} for f, (a, b_) in cortes.items()},
        "cortes_sin_horario": {"p50": round(float(s50), 4), "p80": round(float(s80), 4)},
        "sin_clasificar_excluidas": sin_clasif,
        "totales": {"franjas": int(len(ch)), "sin_horario": int(len(sh))},
    }
    with open(out / "datos.json", "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "barrios": barrios}, fh, ensure_ascii=False, separators=(",", ":"))

    geo = g[["NROBARRIO", "NOMBBARR", "geometry"]].copy()
    geo["NOMBBARR"] = geo.NOMBBARR.map(lambda n: NOMBRE_VISIBLE.get(n, n))
    geo = geo.to_crs(CRS_INE)
    geo["geometry"] = geo.geometry.intersection(urbano).buffer(0)  # solo la parte urbanizada (más preciso)
    geo["geometry"] = geo.geometry.simplify(15)  # 15 m de tolerancia: archivo liviano
    geo = geo.to_crs(4326)
    geo = geo.rename(columns={"NROBARRIO": "codigo", "NOMBBARR": "nombre"})
    geo.to_file(out / "barrios.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)

    pd.DataFrame(filas_tabla).to_csv(out / "tabla_barrios.csv", index=False, encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
