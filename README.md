# Mapa para turistas – Montevideo (piloto)

App web para turistas: un mapa de Montevideo con los barrios en verde, amarillo o rojo según las denuncias de robos en la calle, en cuatro franjas horarias. Se usa desde un link en el celular, sin instalar nada y sin registrarse.

> Basado en denuncias pasadas. No predice ni garantiza lo que puede pasar.

## Qué muestra

- **Franjas:** Día (06–12:59), Tarde (13–19:59), Noche (20–23:59) y Madrugada (00–05:59). Se elige sola según la hora de Montevideo.
- **Color de cada barrio:** rapiñas a peatones y arrebatos, contados por km² de zona urbana y por hora de la franja, en promedio mensual. Cada franja tiene sus propios cortes: verde hasta el percentil 50, amarillo hasta el 80 y rojo arriba. Un barrio entre el 20 % con más homicidios por habitante va en rojo a toda hora.
- **Capa "Hurtos a autos (sin horario)":** hurtos de vehículos y de objetos dentro de vehículos, con sus propios cortes.
- **Ficha del barrio:** nivel, tipo de robo más común, gráfico por hora, las 3 horas con más casos, aviso de verano y consejos.
- **Además:** lugares turísticos, comisarías, hospitales públicos con emergencia, buscador, ubicación opcional (no sale del celular), botón 911, y los idiomas español, inglés y portugués.

## Estructura

```
app/        la web que se publica (HTML, CSS, JS, Leaflet y data/)
scripts/    scripts de Python que generan app/data/
render.yaml configuración del sitio estático en Render
```

La app nunca carga el CSV completo. Solo lee los archivos chicos de `app/data/`.

## Cómo actualizar los datos (cada trimestre)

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

python3 scripts/lugares.py --barrios app/data/barrios.geojson --out app/data/lugares.json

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

Textos e idiomas: `app/js/i18n.js`.

## Fuentes y licencias

- Denuncias, homicidios, seccionales y comisarías: Ministerio del Interior, Licencia DAG de Uruguay.
- Barrios, localidades y población: INE (uso libre citando la fuente).
- Hospitales: ASSE, Licencia DAG de Uruguay.
- Mapa de calles: © colaboradores de OpenStreetMap (ODbL). Si la app tiene mucho tráfico, conviene pasar a un proveedor de mapas propio, según la [política de uso de OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/).
- Leaflet: licencia BSD-2 (`app/vendor/leaflet/LICENSE`).

## Límites

- Solo cuenta denuncias: según el INE, apenas un tercio de los robos se denuncia formalmente.
- El barrio es la unidad más chica disponible en los datos públicos.
- Los homicidios por barrio son una estimación, porque el dato oficial viene por seccional.
- La ubicación del usuario se usa solo en su celular: no se guarda ni se envía. No hay cuentas, cookies de seguimiento ni analítica.
