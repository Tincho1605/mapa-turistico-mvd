"""Verificación independiente de app/data/seguridad/*.json: recuenta con el módulo csv (sin pandas)
algunos cruces al azar (barrio, delito, meses, franja, día) y los compara con las tablas de la app.
Uso: python3 scripts/seguridad_verificar.py delitos.csv homicidios.csv"""
import csv, json, random, sys, unicodedata
from collections import Counter
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
B = json.load(open(RAIZ / "app/data/seguridad/barrios.json")); S = json.load(open(RAIZ / "app/data/seguridad/seccionales.json"))
meses = B["meta"]["meses"]; im = {m: i for i, m in enumerate(meses)}
def norm(s): s = unicodedata.normalize("NFD", s.upper().strip()); return "".join(c for c in s if unicodedata.category(c) != "Mn" or c == "̃")
nombre_a_cod = {norm(v["nombre"]): k for k, v in B["info"].items()}
nombre_a_cod.update({"VILLA GARCIA, MANGA RURAL": nombre_a_cod.get(norm("Villa García, Manga Rur."))})
def franja(h):
    if h == "SIN DATO": return 4
    h = int(h) % 24; return 0 if h <= 5 else 1 if h <= 11 else 2 if h <= 18 else 3
def dia(d): d = norm(d); return 1 if d == "SABADO" else 2 if d == "DOMINGO" else 0
K = {"RAPIÑA": "rap", "HURTO": "hur", "LESIONES": "les"}
cnt = Counter()
with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f, delimiter=";"):
        if r["DEPTO"] != "MONTEVIDEO" or r["DELITO"] not in K or r["BARRIO_MONTEVIDEO"] == "SIN CLASIFICAR": continue
        d, m, a = r["FECHA"].split("."); mes = f"{a}-{m}"
        if mes not in im: continue
        cnt[(nombre_a_cod[norm(r["BARRIO_MONTEVIDEO"])], K[r["DELITO"]], im[mes], franja(r["HORA"]), dia(r["DIA_SEMANA"]))] += 1
random.seed(7); fallas = 0; pruebas = 0
for _ in range(400):
    cod = random.choice(list(B["barrios"])); k = random.choice(list(K.values())); m = random.randrange(len(meses)); fr = random.randrange(5); di = random.randrange(3)
    app = B["barrios"][cod][k][m * 15 + fr * 3 + di]; ok = app == cnt[(cod, k, m, fr, di)]; pruebas += 1; fallas += not ok
    if not ok: print("DIFERENCIA", B["info"][cod]["nombre"], k, meses[m], fr, di, app, cnt[(cod, k, m, fr, di)])
tot = Counter(); 
for (cod, k, *_), n in cnt.items(): tot[k] += n
for k in K.values():
    app = sum(sum(b[k]) for b in B["barrios"].values()); pruebas += 1
    if app != tot[k]: fallas += 1; print("DIFERENCIA total", k, app, tot[k])
hom = Counter()
with open(sys.argv[2], encoding="utf-8-sig", newline="") as f:
    for r in csv.DictReader(f):
        if r["DEPARTAMENTO"] != "MONTEVIDEO": continue
        d, m, a = r["FECHA"].split("."); mes = f"{a}-{m}"
        if mes in im: hom[r["JURISDICCION"].replace("SECCIONAL ", "")] += 1
for s, n in hom.items():
    pruebas += 1
    if sum(S["seccionales"][s]["hom"]) != n: fallas += 1; print("DIFERENCIA homicidios seccional", s)
print(f"RESULTADO: {pruebas - fallas}/{pruebas} coinciden")
sys.exit(1 if fallas else 0)
