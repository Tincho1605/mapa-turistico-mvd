"""Actualización trimestral de la capa de seguridad.

1. Pregunta al catálogo de datos abiertos (CKAN) la fecha de los recursos oficiales del Ministerio del Interior.
2. Si hay una publicación más nueva que la que usa la app (o con --forzar), baja los dos CSV,
   rehace las tablas con seguridad_preparar.py (modo --base, no hacen falta shapefiles) y las verifica.
3. Si no hay nada nuevo, no toca nada: la app sigue mostrando los datos anteriores con su fecha.

No publica nada: deja los archivos cambiados para revisar (la tarea programada de GitHub abre un pull request).
Salida: 0 = actualizado, 3 = no hay publicación nueva, 1 = error.

Uso: python3 scripts/actualizar_seguridad.py --datos /tmp/datos_seguridad [--forzar]"""
import argparse, json, subprocess, sys, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
API = "https://catalogodatos.gub.uy/api/3/action/package_show?id=ministerio-del-interior-delitos_denunciados_en_el_uruguay"
UA = "mapa-turistico-mvd/2.0 (https://github.com/Tincho1605/mapa-turistico-mvd)"
RECURSOS = {"denuncias": "Denuncias de otros delitos", "homicidios": "Homicidios dolosos consumados"}

def pedir(url, timeout=120):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)

def bajar(url, destino, esperado, intentos=40):
    """Descarga completa o error: si la conexión se corta, retoma desde donde quedó (Range) y al final compara el tamaño."""
    print("Bajando", url)
    destino.unlink(missing_ok=True)
    for n in range(intentos):
        hecho = destino.stat().st_size if destino.exists() else 0
        req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Range": f"bytes={hecho}-"} if hecho else {})})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(destino, "ab" if hecho and r.status == 206 else "wb") as f:
                total = esperado or (int(r.headers["Content-Length"]) + (hecho if r.status == 206 else 0) if r.headers.get("Content-Length") else None)
                while (b := r.read(1 << 20)): f.write(b)
        except Exception as e:
            print(f"  corte ({e}); reintento {n + 1}")
        tam = destino.stat().st_size
        if total and tam == total: return
        if not total and n: return
    sys.exit(f"ERROR: descarga incompleta de {url} ({destino.stat().st_size} de {esperado} bytes). No se cambió nada.")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--datos", required=True); ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args(); datos = Path(a.datos); datos.mkdir(parents=True, exist_ok=True)
    meta_actual = json.load(open(RAIZ / "app/data/seguridad/barrios.json"))["meta"]
    actual, hasta_actual = meta_actual["version_fuente"], meta_actual["disponible"]["hasta"]
    pkg = json.load(pedir(API))["result"]
    elegidos = {}
    for clave, nombre in RECURSOS.items():
        cands = [r for r in pkg["resources"] if r["name"].strip().startswith(nombre) and (r.get("format") or "").upper() == "CSV"]
        if not cands: sys.exit(f"ERROR: no encontré el recurso «{nombre}» (CSV) en el catálogo; puede haber cambiado de nombre.")
        r = max(cands, key=lambda x: x.get("last_modified") or x.get("created") or "")
        elegidos[clave] = {"url": r["url"], "fecha": (r.get("last_modified") or r.get("created"))[:10], "bytes": r.get("size")}
    print("Catálogo:", {k: v["fecha"] for k, v in elegidos.items()}, "| app:", {k: actual.get(k) for k in RECURSOS})
    nuevo = any(elegidos[k]["fecha"] > (actual.get(k) or "") for k in RECURSOS)
    if not nuevo and not a.forzar:
        print("No hay publicación nueva. Se mantienen los datos actuales."); sys.exit(3)
    for k, v in elegidos.items():
        bajar(v["url"], datos / f"{k}.csv", v["bytes"])
    py = sys.executable
    subprocess.run([py, str(RAIZ / "scripts/seguridad_preparar.py"), "--delitos", str(datos / "denuncias.csv"), "--homicidios", str(datos / "homicidios.csv"),
                    "--base", str(RAIZ / "curado/seguridad_base.json"), "--version-delitos", elegidos["denuncias"]["fecha"],
                    "--version-homicidios", elegidos["homicidios"]["fecha"], "--minimo-hasta", hasta_actual], check=True)
    subprocess.run([py, str(RAIZ / "scripts/seguridad_verificar.py"), str(datos / "denuncias.csv"), str(datos / "homicidios.csv")], check=True)
    m = json.load(open(RAIZ / "app/data/seguridad/barrios.json"))["meta"]
    print(f"Actualizado: datos hasta {m['disponible']['ultimo_dia']} (versión {m['version_fuente']['denuncias']}). Revisá y probá antes de publicar.")

if __name__ == "__main__":
    main()
