#!/usr/bin/env python3
"""Datos diarios de la app (gratis, de fuentes oficiales):

  · app/data/playas.json        último muestreo de cada playa (Intendencia de Montevideo, datos abiertos)
  · app/data/cotizaciones.json  cotizaciones de billete del Banco Central del Uruguay (servicio web público)

No inventa ni clasifica nada: la app muestra los valores medidos con su fecha y, para el estado de hoy (banderas),
manda a la página oficial. Cada parte se valida y, si algo falla o da valores absurdos, NO se toca el archivo anterior.
Solo usa la biblioteca estándar de Python.

Uso:  python3 scripts/actualizar_datos_diarios.py [--solo playas|cotizaciones]
Salida: 0 si todo se actualizó, 1 si alguna parte falló (la otra igual se guarda).
"""
import csv, datetime as dt, io, json, re, sys, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "app" / "data"
CKAN = "https://ckan.montevideo.gub.uy/api/3/action/package_show?id=monitoreo-de-agua-de-playas"
BCU = "https://cotizaciones.bcu.gub.uy/wscotizaciones/servlet/awsbcucotizaciones"
# Monedas de billete (lo que cambia un turista) y euro. Código del BCU → (ISO, rango razonable en pesos uruguayos por unidad)
MONEDAS = {2225: ("USD", 20, 100), 501: ("ARS", 0.001, 1), 1001: ("BRL", 2, 30), 1111: ("EUR", 20, 120)}
CIANO = {"Ausencia": 0, "Presencia": 1, "Espuma": 2}


def bajar(url, datos=None, cabeceras=None, tiempo=90):
    req = urllib.request.Request(url, data=datos, headers={"User-Agent": "descubri-montevideo/1.0 (datos abiertos)", **(cabeceras or {})})
    with urllib.request.urlopen(req, timeout=tiempo) as r:
        return r.read()


# ---------- playas ----------
def resumir_playas(texto_csv, correspondencia):
    """Por playa: el día del último muestreo, la temperatura media del agua ese día, el estadío más alto de cianobacterias
    observado ese día y si la muestra fue representativa (sin lluvias en las 24 h anteriores)."""
    por_playa = {}
    for f in csv.DictReader(io.StringIO(texto_csv)):
        nombre = (f.get("playa") or "").strip()
        if nombre not in correspondencia:
            continue
        fecha = (f.get("fecha_muestra") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha):
            continue
        por_playa.setdefault(nombre, {}).setdefault(fecha, []).append(f)
    salida = {}
    for nombre, dias in por_playa.items():
        fecha = max(dias)
        filas = dias[fecha]
        temps = [float(f["temperatura"]) for f in filas if (f.get("temperatura") or "").strip()]
        cianos = [CIANO[f["cianobacterias"]] for f in filas if f.get("cianobacterias") in CIANO]
        dato = {
            "nombre_im": nombre, "fecha": fecha,
            "temp": round(sum(temps) / len(temps), 1) if temps else None,
            "ciano": {v: k for k, v in CIANO.items()}[max(cianos)] if cianos else None,
            "representativa": all((f.get("tipo") or "").strip() == "Representativo" for f in filas),
        }
        for id_lugar in correspondencia[nombre]:
            salida[id_lugar] = dato
    return salida


def validar_playas(playas, hoy):
    if len(playas) < 5:
        raise ValueError(f"muy pocas playas con datos ({len(playas)})")
    for i, d in playas.items():
        f = dt.date.fromisoformat(d["fecha"])
        if f > hoy + dt.timedelta(days=1) or f.year < 2010:
            raise ValueError(f"fecha imposible en {i}: {d['fecha']}")
        if d["temp"] is not None and not 0 <= d["temp"] <= 40:
            raise ValueError(f"temperatura imposible en {i}: {d['temp']}")


def actualizar_playas(hoy):
    meta = json.loads(bajar(CKAN))["result"]
    recurso = next(r for r in meta["resources"] if r["url"].endswith("datos_de_calidad_de_agua_en_playas.csv"))
    texto = bajar(recurso["url"], tiempo=180).decode("utf-8-sig")
    corr = json.loads((RAIZ / "curado" / "playas_im.json").read_text(encoding="utf-8"))["playas"]
    playas = resumir_playas(texto, corr)
    validar_playas(playas, hoy)
    return {
        "generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "fuente": "Intendencia de Montevideo — Monitoreo de agua de playas (datos abiertos, catálogo CKAN)",
        "url": "https://ckan.montevideo.gub.uy/dataset/monitoreo-de-agua-de-playas",
        "licencia": meta.get("license_title") or meta.get("license_id") or "",
        "actualizado_fuente": recurso.get("last_modified") or meta.get("metadata_modified"),
        "playas": playas,
    }


# ---------- cotizaciones ----------
def pedido_bcu(desde, hasta):
    items = "".join(f"<cot:item>{c}</cot:item>" for c in MONEDAS)
    return (f'<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:cot="Cotiza"><soapenv:Body>'
            f"<cot:wsbcucotizaciones.Execute><cot:Entrada><cot:Moneda>{items}</cot:Moneda><cot:FechaDesde>{desde}</cot:FechaDesde>"
            f"<cot:FechaHasta>{hasta}</cot:FechaHasta><cot:Grupo>0</cot:Grupo></cot:Entrada></cot:wsbcucotizaciones.Execute>"
            "</soapenv:Body></soapenv:Envelope>").encode()


def leer_bcu(xml):
    """Última cotización de cada moneda pedida. El BCU publica TCC y TCV (pesos uruguayos por unidad)."""
    if re.search(r"<status>\s*1\s*</status>", xml) is None:
        raise ValueError("el BCU respondió con error: " + " ".join(re.findall(r"<mensaje>(.*?)</mensaje>", xml)))
    ultimas = {}
    for d in re.findall(r"<datoscotizaciones\.dato[^>]*>(.*?)</datoscotizaciones\.dato>", xml, re.S):
        g = lambda k: (re.search(f"<{k}>(.*?)</{k}>", d) or [None, None])[1]
        codigo = int(g("Moneda"))
        if codigo not in MONEDAS:
            continue
        fecha, tcv = g("Fecha"), float(g("TCV"))
        if codigo not in ultimas or fecha > ultimas[codigo]["fecha"]:
            ultimas[codigo] = {"fecha": fecha, "nombre_bcu": g("Nombre"), "uyu": tcv}
    return ultimas


def validar_cotizaciones(ultimas, hoy):
    faltan = [MONEDAS[c][0] for c in MONEDAS if c not in ultimas]
    if faltan:
        raise ValueError("faltan monedas: " + ", ".join(faltan))
    for c, d in ultimas.items():
        iso, minimo, maximo = MONEDAS[c]
        if not minimo <= d["uyu"] <= maximo:
            raise ValueError(f"cotización fuera de rango para {iso}: {d['uyu']}")
        if (hoy - dt.date.fromisoformat(d["fecha"])).days > 10:
            raise ValueError(f"cotización vieja para {iso}: {d['fecha']}")


def actualizar_cotizaciones(hoy):
    xml = bajar(BCU, pedido_bcu(hoy - dt.timedelta(days=10), hoy),
                {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": '"Cotizaaction/AWSBCUCOTIZACIONES.Execute"'}).decode("utf-8")
    ultimas = leer_bcu(xml)
    validar_cotizaciones(ultimas, hoy)
    return {
        "generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "fuente": "Banco Central del Uruguay (BCU) — servicio web de cotizaciones",
        "url": "https://www.bcu.gub.uy/Estadisticas-e-Indicadores/Paginas/Cotizaciones.aspx",
        "nota": "Cotización oficial de referencia (billete para dólar, peso argentino y real). Las casas de cambio y los comercios usan su propio precio.",
        "fecha": max(d["fecha"] for d in ultimas.values()),
        "monedas": {MONEDAS[c][0]: {"bcu": c, **ultimas[c]} for c in MONEDAS},
    }


def guardar(nombre, datos):
    ruta = DATOS / nombre
    nuevo = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    ruta.write_text(nuevo, encoding="utf-8")
    print(f"✓ {nombre}: {len(nuevo):,} bytes")


def main():
    solo = sys.argv[sys.argv.index("--solo") + 1] if "--solo" in sys.argv else None
    hoy = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()   # hora de Montevideo
    errores = 0
    for nombre, archivo, fn in (("playas", "playas.json", actualizar_playas), ("cotizaciones", "cotizaciones.json", actualizar_cotizaciones)):
        if solo and solo != nombre:
            continue
        try:
            guardar(archivo, fn(hoy))
        except Exception as e:   # una fuente caída no frena a la otra y no se pisa el archivo anterior
            errores += 1
            print(f"✗ {nombre}: {e} (se deja el archivo anterior)", file=sys.stderr)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
