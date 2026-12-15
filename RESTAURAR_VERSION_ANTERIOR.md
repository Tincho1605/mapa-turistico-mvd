# Cómo volver a la versión anterior (piloto publicado)

**Versión protegida:** commit `6d8910a7d68c4484989ad072ed3ef57ee7dd6081`, "Nombre del servicio en Render".
Es la versión publicada en https://mapa-turistico-mvd.onrender.com el 15/12/2026, deploy de Render `dep-dcgd8j0n74is73edn9kg`.

## Dónde está guardada

| Copia | Dónde | Qué tiene |
|---|---|---|
| Rama de respaldo | GitHub: `Tincho1605/mapa-turistico-mvd`, rama **`backup/antes-rediseno-2026`** | Todo el código, igual al sitio publicado |
| Tag | **`v1.0-piloto-antes-rediseno`** (local y dentro del bundle) | Marca fija de esa versión. No se pudo subir a GitHub desde este entorno; ver paso opcional abajo |
| Bundle de Git | `02_git_bundle/mapa-turistico-mvd.bundle` | El historial completo en un solo archivo, aunque GitHub no esté disponible |
| Carpeta completa | `01_repo_completo/` | Copia exacta del repo, con `.git` |
| Sitio publicado | `04_sitio_publicado/` | Los 16 archivos bajados de producción. Son idénticos al commit |
| Datos crudos | `03_datos_crudos/` | CSV del Ministerio del Interior, shapefiles del INE, homicidios, seccionales, ASSE y censo, para reconstruir los datos |
| Config de Render | `05_render/servicio_render.json` | Cómo está configurado el servicio |

**Base de datos:** no hay. **Variables de entorno:** ninguna. **Secretos:** ninguno, ni en el código ni en Render.

---

## Opción A: volver atrás en producción, la más rápida

Render publica automáticamente lo que haya en la rama `main`. Para volver a la versión anterior:

1. En el panel de Render (servicio *mapa-turistico-mvd*), abrí **Events** o **Deploys**.
2. Buscá el deploy del commit `6d8910a` ("Nombre del servicio en Render").
3. Tocá **Rollback**. En uno o dos minutos vuelve a estar en el aire.

Ojo: si después llega un commit nuevo a `main`, Render lo vuelve a publicar. Para que la vuelta atrás quede fija, seguí también la opción B.

## Opción B: volver atrás el código en `main`, sin borrar historial

En tu compu o en la terminal:

```bash
git clone https://github.com/Tincho1605/mapa-turistico-mvd
cd mapa-turistico-mvd
git checkout main
# Crea un commit nuevo que deja los archivos como estaban en la versión protegida.
# No borra nada del historial.
git checkout backup/antes-rediseno-2026 -- .
git commit -m "Volver a la versión piloto (antes del rediseño)"
git push origin main
```

Render detecta el push y publica la versión anterior sola.

> Nunca uses `git reset --hard` ni `git push --force` sobre `main`, porque se pierde historial.

## Opción C: recuperar archivos sueltos

```bash
git checkout backup/antes-rediseno-2026 -- app/js/app.js        # un archivo
git checkout backup/antes-rediseno-2026 -- app/data/            # una carpeta
```

## Opción D: si GitHub no está disponible

```bash
git clone mapa-turistico-mvd.bundle mapa-turistico-mvd
cd mapa-turistico-mvd
git remote set-url origin https://github.com/Tincho1605/mapa-turistico-mvd   # o un repo nuevo
git push origin main
```

## Reconstruir los datos del mapa desde cero

Desde la carpeta del repo restaurado, con Python 3 y `pip install -r requirements.txt`. Las rutas apuntan a `03_datos_crudos/`:

```bash
D=../03_datos_crudos
python3 scripts/procesar_datos.py --csv $D/datos_raw/otros-delitos-2.csv \
  --shp $D/geo_raw/ine2011/ine_barrios_mvd_nbi85.shp --loc $D/geo_raw/ine2011/ine_loc11_pg.shp --out app/data
python3 scripts/homicidios_barrio.py $D/extra/seccionales.kml $D/extra/homicidios.csv \
  app/data/barrios.geojson $D/geo_raw/ine2011/ine_loc11_pg.shp $D/extra/pob_barrios_2023.xlsx app/data/datos.json
python3 scripts/lugares.py --barrios app/data/barrios.geojson --out app/data/lugares.json
python3 scripts/servicios.py --comisarias $D/extra/comisarias.kml --asse $D/extra/asse.csv --out app/data/servicios.json
python3 scripts/verificar_totales.py $D/datos_raw/otros-delitos-2.csv app/data/datos.json   # debe decir "RESULTADO: todo coincide"
```

## Volver a crear el servicio en Render, si se borró

En Render elegí **New → Static Site**, con el repo `Tincho1605/mapa-turistico-mvd` y la rama `main`.
Usá como build command `echo "sitio estatico, sin build"` y como publish directory `app`. No hace falta ninguna variable de entorno.

## Paso opcional: subir el tag a GitHub vos mismo

En GitHub entrá a **Releases → Draft a new release**, y en *Choose a tag* escribí `v1.0-piloto-antes-rediseno`.
En *Target* elegí la rama `backup/antes-rediseno-2026` y tocá **Publish release**.

## Prueba de restauración hecha (15/12/2026)

- Se clonó la rama `backup/antes-rediseno-2026` desde GitHub en una carpeta temporal. Quedó **idéntica** al original y a los 16 archivos de producción.
- Se clonó el bundle y quedó **idéntico** al original.
- Se abrió la copia restaurada en un navegador simulado. Dibujó **62 barrios** y no dio errores de JavaScript.
- Se reconstruyeron los datos solo con `03_datos_crudos/`: `datos.json`, `barrios.geojson`, `lugares.json` y `servicios.json` salieron **iguales** a los publicados. `verificar_totales.py` dio **"RESULTADO: todo coincide"**.
