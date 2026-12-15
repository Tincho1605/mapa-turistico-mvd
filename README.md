# Descubrí Montevideo · guía turística independiente

Plataforma web para descubrir Montevideo: mapa de lugares turísticos, cultura, gastronomía, naturaleza, compras, experiencias y servicios útiles. Incluye fichas con fuentes verificables, recorridos (predefinidos y armados a medida), barrios, playas, accesibilidad, favoritos y tres idiomas (ES/EN/PT).
Se usa desde el navegador del celular, sin instalar nada ni registrarse, y se puede instalar como app (PWA).

> **Guía independiente, no oficial.** No inventamos lugares, horarios, precios ni teléfonos. Cada ficha muestra su fuente, el enlace y la fecha de verificación.

## Qué tiene

- **Mapa con categorías combinables**, marcadores agrupados y filtro «Accesibles».
- **Fichas:** foto con autor y licencia, «¿Por qué visitar este lugar?», dirección, horario, precio, accesibilidad (confirmada, no confirmada o barreras conocidas), web, teléfono, distancia, paradas de ómnibus cercanas, y botones para llegar, guardar, compartir y agregar al recorrido.
- **Recorridos:** 8 predefinidos, calculados con el motor de rutas de OpenStreetMap, y «Armá tu recorrido» según tiempo, intereses, medio de transporte e inicio. Se pueden editar: cambiar el orden y quitar paradas.
- **Cerca de vos:** ubicación opcional, solo en el dispositivo, con radios de 500 m, 1, 3 y 5 km.
- **Barrios:** fichas con descripción (14 barrios prioritarios), lugares, espacios verdes, gastronomía y recorridos.
- **Playas:** último muestreo oficial de la Intendencia y enlace al estado oficial.
- **Información de seguridad**, capa opcional y apagada al entrar: denuncias históricas por barrio y franja (la metodología del piloto), comisarías, hospitales públicos y 911.
- **Favoritos** guardados en el navegador, **enlaces para compartir** (`#l=<id>`) y funcionamiento sin conexión para lo ya cargado.

## Estructura

```
app/            la web que se publica (estática): index.html, css/, js/, data/, img/, vendor/, fonts/, sw.js
backend/        backend opcional, sin dependencias, para APIs de la Intendencia (transporte y playas en tiempo real)
scripts/        scripts de Python que generan app/data/
curado/         textos propios verificados: destacados («¿Por qué visitar?»), barrios, recorridos (con su foto de portada) y fotos descartadas
tests/          pruebas funcionales (Playwright), de seguridad y del backend
render.yaml     configuración de Render (cabeceras de seguridad)
```

## Cómo actualizar los lugares

```bash
pip install -r requirements.txt
python3 scripts/bajar_wikidata.py datos/wikidata_mvd.json
python3 scripts/construir_lugares.py --fuentes datos/fuentes --wikidata datos/wikidata_mvd.json --pbf datos/uruguay-latest.osm.pbf
python3 scripts/enriquecer_lugares.py --wikidata datos/wikidata_mvd.json --pbf datos/uruguay-latest.osm.pbf --cache datos/cache_enriquecer.json
python3 scripts/construir_recorridos.py
bash tests/correr_todo.sh
```

`enriquecer_lugares.py` (segunda pasada) no inventa nada; solo agrega lo que una fuente identificable dice:

- une lugares repetidos entre fuentes (a menos de 50 m y con un nombre contenido en el otro; reglas conservadoras);
- agrega «Historia y contexto»: las primeras frases del artículo de Wikipedia enlazado desde Wikidata (CC BY-SA 4.0, con enlace);
- avisa cuando Wikipedia dice que el lugar cambió de uso o dejó de funcionar («fue un museo…»);
- toma el sitio web oficial de Wikidata (P856) si OSM o la Intendencia no lo traen;
- baja fotos de Wikimedia Commons (una por lugar, nunca la misma en dos lugares). Las que no muestran el lugar como es hoy se descartan a mano en `curado/fotos_descartadas.json`;
- pone una dirección aproximada («Sobre calle X») con la calle más cercana de OpenStreetMap cuando no hay dirección;
- anota la fecha de cada fuente en `meta.fuentes_fecha`.

Wikimedia limita mucho las consultas: la caché (`--cache`) guarda lo consultado y `--sin-red` reconstruye sin internet.

La carpeta `datos/fuentes` lleva:

| Archivo | De dónde |
|---|---|
| `espacios_culturales.csv` | [Espacios culturales (IM)](https://ckan.montevideo.gub.uy/dataset/espacios-culturales) |
| `v_mdg_ubicaciones_notables/*.shp` | [Ubicaciones notables / monumentos (IM)](https://ckan.montevideo.gub.uy/dataset/ubicaciones-notables-monumentos-de-montevideo) |
| `v_ep_banios/*.shp` | [Equipamiento urbano: baños (IM)](https://ckan.montevideo.gub.uy/dataset/equipamiento-urbano-espacios-publicos) |
| `v_uptu_paradas/*.shp` | [Paradas de ómnibus (IM)](https://ckan.montevideo.gub.uy/dataset/transporte-colectivo-paradas-puntos-de-control-y-recorridos-de-omnibus) |
| `accesibilidad_lugares/accesibilidad_lugares.csv` | [Espacios accesibles (IM)](https://ckan.montevideo.gub.uy/dataset/espacios-accesibles-de-montevideo) |
| `agua_playas.csv` | [Monitoreo de agua de playas (IM)](https://ckan.montevideo.gub.uy/dataset/monitoreo-de-agua-de-playas) |
| `uruguay-latest.osm.pbf` | [Geofabrik: extracto de OpenStreetMap de Uruguay](https://download.geofabrik.de/south-america/uruguay.html) |

Los shapefiles de la IM se bajan en dos pasos: primero `generar_zip2.php?nom_tab=<tabla>&tipo=gis` y después `/sit/tmp/<tabla>.zip`.
`construir_lugares.py` avisa si algún destacado de `curado/destacados.json` no aparece en las fuentes. Los destacados se anclan por ID de Wikidata o por nombre exacto.

## Cómo actualizar la información de seguridad (cada trimestre)


El Ministerio del Interior actualiza las denuncias cada tres meses, más o menos. Para actualizar la app:

### 1. Preparar Python (solo la primera vez)

```bash
pip install -r requirements.txt
```

### 2. Bajar los archivos oficiales

Guardalos en una carpeta `datos_raw/` (no se sube al repositorio):

| Archivo | De dónde |
| --- | --- |
| `otros-delitos-2.csv` | [Delitos denunciados en el Uruguay](https://catalogodatos.gub.uy/dataset/999f2edc-5ef5-4d41-bed7-824a5635ea8d) – archivo de denuncias |
| `homicidios_dolosos_consumados.csv` | Mismo conjunto de datos – archivo de homicidios |
| `seccionalespoliciales-kml.kml` | [Seccionales policiales](https://catalogodatos.gub.uy/dataset/0d3f05e1-f5b9-45aa-9a3c-5dde755e9fee) |
| `comisarias.kml` | [Comisarías](https://catalogodatos.gub.uy/dataset/b4fc162d-26cd-443f-b596-8c7a897e4bba) |
| `unidades_asistenciales_AAAA-MM-DD.csv` | [Unidades asistenciales de ASSE](https://catalogodatos.gub.uy/dataset/221eb86a-e895-4eec-8e88-b01e36ca7c13) |
| `Cuadro_15_CAR_2023.xlsx` | INE, Censo 2023, población por barrio |
| `ine_barrios_mvd_nbi85.shp` y `ine_loc11_pg.shp` (con sus archivos .dbf, .shx) | INE, [mapas vectoriales 2011](https://www.gub.uy/instituto-nacional-estadistica/datos-y-estadisticas/estadisticas/mapas-vectoriales-ano-2011) |

Los mapas del INE, el censo, las seccionales y las comisarías casi no cambian: alcanza con bajarlos una vez.

### 3. Correr los scripts, en este orden

```bash
python3 scripts/procesar_datos.py --csv datos_raw/otros-delitos-2.csv \
  --shp datos_raw/ine_barrios_mvd_nbi85.shp --loc datos_raw/ine_loc11_pg.shp --out app/data

python3 scripts/homicidios_barrio.py datos_raw/seccionalespoliciales-kml.kml \
  datos_raw/homicidios_dolosos_consumados.csv app/data/barrios.geojson \
  datos_raw/ine_loc11_pg.shp datos_raw/Cuadro_15_CAR_2023.xlsx app/data/datos.json

python3 scripts/servicios.py --comisarias datos_raw/comisarias.kml \
  --asse datos_raw/unidades_asistenciales_AAAA-MM-DD.csv --out app/data/servicios.json
```

`procesar_datos.py` toma solo los **últimos 24 meses completos** que traiga el CSV. Si algún barrio del CSV no coincide con el mapa, se detiene y avisa.

### 4. Verificar

```bash
python3 scripts/verificar_totales.py datos_raw/otros-delitos-2.csv app/data/datos.json
```

Este script vuelve a contar 5 barrios directo del CSV, con otro método, y los compara con la app. Tiene que terminar en `RESULTADO: todo coincide`. Ojo: tiene el período escrito adentro (octubre 2024 a setiembre 2026), así que al actualizar hay que cambiar esas fechas.

### 5. Publicar

```bash
git add app/data
git commit -m "Datos actualizados al <mes y año>"
git push
```

Render publica la versión nueva solo, en uno o dos minutos.

## Qué se puede cambiar fácil

En `scripts/procesar_datos.py`, al principio:

- `RAPINA_INCLUIDAS`, `HURTO_CON_HORA`, `HURTO_SIN_HORA`: qué tipos de denuncia entran.
- `INCLUIR_TENTATIVAS`: contar o no los intentos.
- `MIN_CASOS`: debajo de esto el barrio se muestra en gris (hoy 20 en 24 meses).
- `FRANJAS` y `CORTES_POR_FRANJA`: horas de cada franja, y si cada una tiene sus propios cortes.

Textos e idiomas: `app/js/i18n.js` (interfaz) y `app/js/i18n_seguridad.js` (capa de seguridad).

## Fuentes y licencias

- Denuncias, homicidios, seccionales y comisarías: Ministerio del Interior, Licencia DAG de Uruguay.
- Barrios, localidades y población: INE (uso libre citando la fuente).
- Hospitales: ASSE, Licencia DAG de Uruguay.
- Mapa de calles: © colaboradores de OpenStreetMap (ODbL). Si la app tiene mucho tráfico, conviene pasar a un proveedor de mapas propio, según la [política de uso de OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/).
- Lugares: Intendencia de Montevideo (Licencia de Datos Abiertos del Uruguay), OpenStreetMap (ODbL), Wikidata (CC0). Las fotos vienen de Wikimedia Commons, con la licencia que indica cada una.
- Rutas: OSRM en routing.openstreetmap.de (FOSSGIS), con uso justo.
- Leaflet: licencia BSD-2 (`app/vendor/leaflet/LICENSE`). Leaflet.markercluster: MIT. Inter: OFL.

## Seguridad, privacidad y despliegue

- [SECURITY.md](SECURITY.md) y [AUDITORIA_SEGURIDAD.md](AUDITORIA_SEGURIDAD.md)
- [DESPLIEGUE.md](DESPLIEGUE.md): cómo publicar en Render y activar el backend
- [RESTAURAR_VERSION_ANTERIOR.md](RESTAURAR_VERSION_ANTERIOR.md): volver al piloto
- La política de privacidad está dentro de la app (menú → Privacidad)

## Límites

- Solo cuenta denuncias: según el INE, apenas un tercio de los robos se denuncia formalmente.
- El barrio es la unidad más chica disponible en los datos públicos.
- Los homicidios por barrio son una estimación, porque el dato oficial viene por seccional.
- La ubicación del usuario se usa solo en su celular: no se guarda ni se envía. No hay cuentas, cookies de seguimiento ni analítica.
