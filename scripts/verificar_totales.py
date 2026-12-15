"""Verificación independiente: recuenta con el módulo csv (sin pandas) y compara con datos.json."""
import csv, json, sys, unicodedata
from collections import Counter
CSV, DATOS = sys.argv[1], sys.argv[2]
BARRIOS = ["CIUDAD VIEJA", "CENTRO", "POCITOS", "PUNTA CARRETAS", "PRADO, NUEVA SAVONA"]
def franja(h):
    return "dia" if 6 <= h <= 12 else ("tarde" if 13 <= h <= 19 else ("noche" if h >= 20 else "madrugada"))
cnt = Counter()
with open(CSV, encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f, delimiter=";"):
        if r["DEPTO"] != "MONTEVIDEO" or r["BARRIO_MONTEVIDEO"] not in BARRIOS: continue
        d, m, a = r["FECHA"].split(".")
        ym = int(a) * 100 + int(m)
        if not (202410 <= ym <= 202609): continue
        b = r["BARRIO_MONTEVIDEO"]
        if (r["DELITO"] == "RAPIÑA" and r["VICT_RAP"] == "TRANSEÚNTE") or (r["DELITO"] == "HURTO" and r["VICT_HUR"] == "A TRANSEUNTE (ARREBATO)"):
            cnt[(b, franja(int(r["HORA"])))] += 1
        elif r["DELITO"] == "HURTO" and r["VICT_HUR"] in ("DE VEHICULO", "EN INT. DE VEHICULO"):
            cnt[(b, "sin_horario")] += 1
d = json.load(open(DATOS))
def norm(s): return "".join(c for c in unicodedata.normalize("NFD", s.upper()) if unicodedata.category(c) != "Mn" or c == "̃")
por_nombre = {norm(v["nombre_ine"]): v for v in d["barrios"].values()}
ok = True
print(f"{'Barrio':22s} {'Capa':12s} {'CSV':>6s} {'App':>6s}")
for b in BARRIOS:
    v = por_nombre[norm(b)]
    for capa in ["dia", "tarde", "noche", "madrugada", "sin_horario"]:
        app = v["sin_horario"]["casos"] if capa == "sin_horario" else v["franjas"][capa]["casos"]
        csvn = cnt[(b, capa)]; ok &= (app == csvn)
        print(f"{v['nombre']:22s} {capa:12s} {csvn:6d} {app:6d} {'OK' if app == csvn else 'DIFERENTE'}")
# consistencia interna: perfil por hora vs total de franjas, en los 62 barrios
mal = [v["nombre"] for v in d["barrios"].values() if abs(sum(v["por_hora"]) * 24 - sum(v["franjas"][f]["casos"] for f in v["franjas"])) > 24 * 24 * 0.005]  # tolerancia por redondeo a 2 decimales
print("Perfil horario coherente en los 62 barrios:", "sí" if not mal else mal)
print("RESULTADO:", "todo coincide" if ok and not mal else "hay diferencias")
