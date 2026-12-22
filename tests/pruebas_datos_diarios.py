# Pruebas del script de datos diarios (sin internet): resumen de playas, lectura del BCU y validaciones.
# Uso: python3 tests/pruebas_datos_diarios.py
import datetime as dt, importlib.util, sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("dd", Path(__file__).resolve().parent.parent / "scripts" / "actualizar_datos_diarios.py")
dd = importlib.util.module_from_spec(spec); spec.loader.exec_module(dd)
RES = []
def ok(n, c, x=""): c = bool(c); RES.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))
def falla(fn, *a):
    try: fn(*a); return False
    except ValueError: return True

CSV = """fecha_muestra,desc_abreviada_punto,desc_lugar_muestreo,playa,coliformes,salinidad,temperatura,enterococos,cianobacterias,turbidez,ph,tipo
2026-12-14 09:40,PO1,Pocitos 1,Pocitos,,3,24.0,100,Ausencia,10,,Representativo
2026-12-14 09:45,PO2,Pocitos 2,Pocitos,,3,25.0,90,Presencia,10,,Representativo
2026-12-07 09:40,PO1,Pocitos 1,Pocitos,,3,20.0,100,Espuma,10,,No Representativo
2026-12-14 09:00,BU,Buceo,Buceo,,3,,100,Ausencia,10,,No Representativo
2026-12-14 10:00,XX,Otra,Playa que no está en la app,,3,22,100,Espuma,10,,Representativo
fecha rota,PO1,Pocitos 1,Pocitos,,3,99,100,Espuma,10,,Representativo
"""
CORR = {"Pocitos": ["osm-pocitos"], "Buceo": ["osm-buceo-a", "osm-buceo-b"]}
r = dd.resumir_playas(CSV, CORR)
ok("playas: usa solo el último día de muestreo de cada playa", r["osm-pocitos"]["fecha"] == "2026-12-14")
ok("playas: temperatura = promedio de los puntos de ese día", r["osm-pocitos"]["temp"] == 24.5, r["osm-pocitos"]["temp"])
ok("playas: cianobacterias = estadío más alto de ese día (no de días anteriores)", r["osm-pocitos"]["ciano"] == "Presencia")
ok("playas: sin temperatura → null (no se inventa)", r["osm-buceo-a"]["temp"] is None)
ok("playas: marca la muestra no representativa (lluvias)", r["osm-buceo-a"]["representativa"] is False and r["osm-pocitos"]["representativa"] is True)
ok("playas: una playa del monitoreo puede ir a dos lugares de la app", r["osm-buceo-a"] == r["osm-buceo-b"])
ok("playas: ignora playas que no están en la app y filas con fecha rota", set(r) == {"osm-pocitos", "osm-buceo-a", "osm-buceo-b"})
hoy = dt.date(2026, 12, 16)
ok("validación: rechaza muy pocas playas", falla(dd.validar_playas, r, hoy))
muchas = {f"p{i}": {"fecha": "2026-12-14", "temp": 24.0} for i in range(6)}
ok("validación: acepta datos normales", not falla(dd.validar_playas, muchas, hoy))
ok("validación: rechaza temperatura imposible", falla(dd.validar_playas, {**muchas, "x": {"fecha": "2026-12-14", "temp": 80}}, hoy))
ok("validación: rechaza fecha del futuro", falla(dd.validar_playas, {**muchas, "x": {"fecha": "2027-03-01", "temp": 20}}, hoy))

def dato(f, m, n, tcv): return f"<datoscotizaciones.dato xmlns=\"Cotiza\"><Fecha>{f}</Fecha><Moneda>{m}</Moneda><Nombre>{n}</Nombre><TCC>{tcv}</TCC><TCV>{tcv}</TCV></datoscotizaciones.dato>"
XML = ("<Salida><respuestastatus><status>1</status><codigoerror>0</codigoerror><mensaje/></respuestastatus><datoscotizaciones>"
       + dato("2026-12-15", 2225, "DLS. USA BILLETE", 41.8) + dato("2026-12-16", 2225, "DLS. USA BILLETE", 41.761) + dato("2026-12-16", 501, "PESO ARG.BILLETE", 0.026)
       + dato("2026-12-16", 1001, "REAL BILLETE", 7.593) + dato("2026-12-16", 1111, "EURO", 44.53) + dato("2026-12-16", 9999, "OTRA", 1) + "</datoscotizaciones></Salida>")
u = dd.leer_bcu(XML)
ok("BCU: toma la última fecha de cada moneda", u[2225]["fecha"] == "2026-12-16" and u[2225]["uyu"] == 41.761)
ok("BCU: ignora monedas que no se usan", 9999 not in u and len(u) == 4)
ok("validación BCU: acepta cotizaciones normales", not falla(dd.validar_cotizaciones, u, hoy))
ok("validación BCU: rechaza si falta una moneda", falla(dd.validar_cotizaciones, {k: v for k, v in u.items() if k != 1001}, hoy))
ok("validación BCU: rechaza un valor absurdo", falla(dd.validar_cotizaciones, {**u, 2225: {**u[2225], "uyu": 4176.1}}, hoy))
ok("validación BCU: rechaza cotizaciones viejas", falla(dd.validar_cotizaciones, u, dt.date(2027, 1, 30)))
ok("BCU: una respuesta con error no se toma como datos", falla(dd.leer_bcu, "<status>0</status><mensaje>Sin datos</mensaje>"))
ok("BCU: el pedido incluye las cuatro monedas y el rango de fechas", all(f"<cot:item>{c}</cot:item>" in dd.pedido_bcu("2026-12-06", "2026-12-16").decode() for c in dd.MONEDAS))

# ---------- actividades ----------
HOY = dt.date(2026, 12, 21)
LUG = [{"id": "osm-honda", "nombre": "Playa Honda"}, {"id": "x1", "nombre": "Plaza"}, {"id": "x2", "nombre": "Plaza"}]
def act(nid, titulo, desde, hasta, costo="0", donde="<p>Playa Honda</p>", alias="/escuela-de-mar/a"):
    return {"id": "u" + str(nid), "attributes": {"drupal_internal__nid": nid, "title": titulo, "field_fechas": {"value": desde + "T09:00:00-03:00", "end_value": hasta + "T18:00:00-03:00"},
            "field_costo": costo, "field_donde": {"value": donde}, "field_resumen": {"value": "<p>Clases de Kayaks&nbsp;y Surf</p>"}, "path": {"alias": alias}}}
ra = dd.resumir_agenda([act(1, "Surf", "2027-01-04", "2027-02-28"), act(2, "Vieja", "2026-01-04", "2026-02-28"), act(3, "Plaza", "2027-01-04", "2027-01-05", costo="250", donde="Plaza"),
                        act(4, "Sin enlace", "2027-01-04", "2027-01-05", alias="")], "deportes", HOY, LUG)
ok("actividades: saca las que ya terminaron y las que no tienen enlace", [a["titulo"] for a in ra] == ["Surf", "Plaza"], [a["titulo"] for a in ra])
ok("actividades: texto sin HTML y enlace a la web oficial", ra[0]["resumen"] == "Clases de Kayaks y Surf" and ra[0]["url"] == "https://eventos.montevideo.gub.uy/escuela-de-mar/a")
ok("actividades: gratis solo si el costo es 0; el costo se guarda tal cual", ra[0]["gratis"] and ra[0]["costo"] is None and not ra[1]["gratis"] and ra[1]["costo"] == 250)
ok("actividades: une con el lugar de la app solo si el nombre coincide con uno solo", ra[0]["lugar"] == "osm-honda" and ra[1]["lugar"] is None)
ok("actividades: valida fechas", falla(dd.validar_actividades, [dict(ra[0], hasta="2026-01-01")], HOY) and not falla(dd.validar_actividades, ra, HOY))
ro = dd.resumir_osm([{"type": "node", "id": 1, "lat": -34.9, "lon": -56.1, "tags": {"name": "Muro", "sport": "climbing", "website": "https://muro.uy"}},
                     {"type": "way", "id": 2, "center": {"lat": -34.91, "lon": -56.12}, "tags": {"name": "Club", "sport": "rowing;sailing", "website": "javascript:alert(1)"}},
                     {"type": "node", "id": 3, "lat": -34.9, "lon": -56.1, "tags": {"sport": "climbing"}},
                     {"type": "node", "id": 4, "lat": -34.9, "lon": -56.1, "tags": {"name": "Muro", "sport": "climbing"}},
                     {"type": "node", "id": 5, "lat": -34.9, "lon": -56.1, "tags": {"name": "Cancha", "sport": "soccer"}}])
ok("OpenStreetMap: clasifica, usa el centro de las áreas, saca repetidos, sin nombre y otros deportes", [(x["nombre"], x["tipo"]) for x in ro] == [("Muro", "escalada"), ("Club", "vela")], ro)
ok("OpenStreetMap: solo enlaces http(s)", ro[0]["web"] == "https://muro.uy" and ro[1]["web"] is None)
ok("OpenStreetMap: valida que haya lugares y que estén en Montevideo", falla(dd.validar_osm, []) and falla(dd.validar_osm, [dict(ro[0], lat=-30)]) and not falla(dd.validar_osm, ro))

# ---------- servicios de OpenStreetMap (cajeros, cambio, alojamiento, alquiler de autos y bicis) ----------
rs = dd.resumir_servicios([
    {"type": "node", "id": 10, "lat": -34.906, "lon": -56.19, "tags": {"amenity": "atm", "brand": "BROU"}},
    {"type": "node", "id": 11, "lat": -34.906, "lon": -56.19, "tags": {"amenity": "atm", "brand": "BROU"}},          # repetido
    {"type": "node", "id": 12, "lat": -34.907, "lon": -56.20, "tags": {"amenity": "atm"}},                            # sin nombre → genérico
    {"type": "way", "id": 13, "center": {"lat": -34.91, "lon": -56.16}, "tags": {"tourism": "hostel", "name": "Hostel X", "website": "javascript:alert(1)"}},
    {"type": "node", "id": 14, "lat": -34.90, "lon": -56.18, "tags": {"amenity": "car_rental", "name": "Motor Oil Shop"}},  # etiqueta mal puesta
    {"type": "node", "id": 15, "lat": -34.90, "lon": -56.18, "tags": {"amenity": "car_rental"}},                      # alquiler sin nombre → fuera
    {"type": "node", "id": 16, "lat": -34.90, "lon": -56.17, "tags": {"amenity": "bureau_de_change", "name": "Cambio Y", "phone": "+598 2 900 0000"}},
    {"type": "node", "id": 17, "lat": -34.90, "lon": -56.17, "tags": {"amenity": "school", "name": "Escuela"}},   # no es servicio de esta lista
    {"type": "node", "id": 18, "lat": -34.90, "lon": -56.17, "tags": {"amenity": "pharmacy", "name": "Farmacia Sol"}},
    {"type": "node", "id": 19, "lat": -34.91, "lon": -56.17, "tags": {"shop": "supermarket", "name": "Super Uno"}},
])
por = {x["nombre"]: x for x in rs}
ok("servicios: clasifica, saca repetidos y etiquetas mal puestas", sorted((x["nombre"], x["sub"]) for x in rs) == [("BROU", "cajero"), ("Cajero automático", "cajero"), ("Cambio Y", "cambio"), ("Farmacia Sol", "farmacia"), ("Hostel X", "alojamiento"), ("Super Uno", "supermercado")], rs)
ok("servicios: usa el centro de las áreas y guarda el tipo de alojamiento", por["Hostel X"]["lat"] == -34.91 and por["Hostel X"]["tipo"] == "hostel")
ok("servicios: solo enlaces http(s); teléfono válido se guarda", por["Hostel X"]["web"] is None and por["Cambio Y"]["tel"] == "+598 2 900 0000")
ok("servicios: valida cantidad mínima y que estén en Montevideo", falla(dd.validar_servicios, rs) and falla(dd.validar_servicios, [dict(rs[0], lat=-30)] * 40) and not falla(dd.validar_servicios, [rs[0]] * 40))

print(f"\nRESULTADO: {sum(RES)}/{len(RES)} pruebas OK")
sys.exit(0 if all(RES) else 1)
