# Faro MVD · guía turística independiente de Montevideo

Plataforma web para descubrir Montevideo: mapa de lugares turísticos, cultura, gastronomía, naturaleza, compras, experiencias y servicios útiles. Incluye fichas con fuentes verificables, recorridos (predefinidos y armados a medida), barrios, playas, transporte, accesibilidad, favoritos y cinco idiomas (ES/EN/PT/FR/中文). Diseño minimalista centrado en el mapa, al estilo de las apps de mapas: buscador flotante con el menú adentro, categorías chicas, botón de capas y un panel que arranca bajo. Se adapta solo a celular, tablet y computadora, también con el celular girado.
Se usa desde el navegador del celular, sin instalar nada ni registrarse, y se puede instalar como app (PWA).

> **Guía independiente, no oficial.** No inventamos lugares, horarios, precios ni teléfonos. Cada ficha muestra su fuente, el enlace y la fecha de verificación.

## Qué tiene

- **Mapa con categorías combinables** y filtro «Accesibles». Los lugares aparecen según el zoom, sin grupos con números: de lejos (zoom ≤ 13) el mapa queda limpio; en el zoom intermedio (14–15) se ven iconos chicos de los lugares más relevantes (destacados, museos, teatros, playas…), separados para no taparse; de cerca (16+), cada lugar que entra sin superponerse, con iconos chicos de 20 px, y su nombre desde el zoom 17 donde hay espacio. Al tocar un icono se abre una ficha compacta (foto, categoría, ver más, cómo llegar, guardar). Los efectos son breves y se apagan si el dispositivo pide menos movimiento. La relevancia y las distancias están en `app/js/app.js` (`PESO`, `ESPACIO`, `ZOOM`); `tests/pruebas_mapa_lugares.py` las comprueba.
- **Fichas:** foto con autor y licencia, «¿Por qué visitar este lugar?», dirección, horario, precio, accesibilidad (confirmada, no confirmada o barreras conocidas), web, teléfono, distancia, paradas de ómnibus cercanas, y botones para llegar, guardar, compartir y agregar al recorrido.
- **Recorridos:** 8 predefinidos, calculados con el motor de rutas de OpenStreetMap, y «Armá tu recorrido» según tiempo, intereses, medio de transporte e inicio. Se pueden editar: cambiar el orden y quitar paradas.
- **Cerca de vos:** ubicación opcional, solo en el dispositivo, con radios de 500 m, 1, 3 y 5 km.
- **Barrios:** fichas con descripción (14 barrios prioritarios), lugares, espacios verdes, gastronomía y recorridos.
- **Playas:** último muestreo oficial de la Intendencia y enlace al estado oficial.
- **Guía de bienvenida** (3 pasos cortos) en la primera visita, solo si la persona no empezó a usar la app (si ya tocó algo, no la interrumpe). Se puede omitir, recorrer con flechas, teclado o deslizando, y volver a abrir desde el menú → «¿Cómo se usa?». No pide la ubicación por su cuenta.
- **Capas:** Comisarías, Hospitales públicos, Baños públicos, Cajeros, Casas de cambio, Alojamiento, Alquiler de autos, Alquiler de bicicletas, Estacionamientos, Terminales, Información turística, Paradas de ómnibus y, al final, el Mapa de denuncias (opcional), cada una con su interruptor en el botón de capas. Al entrar: todas apagadas (también el mapa de denuncias), lugares turísticos visibles. La elección se guarda solo en el dispositivo y se puede volver a lo inicial con «Restablecer configuración».
- **¿Te pasó algo?** (menú, vista de seguridad y fichas de denuncias): 911, app oficial Emergencia 9-1-1, Denuncia en línea del Ministerio del Interior, comisarías y hospitales cercanos. La guía no recibe denuncias.
- **Modo crucero**: con la hora de volver a bordo, arma un paseo a pie desde el puerto y muestra una cuenta regresiva (la hora queda solo en el dispositivo).
- **Agua de las playas** (último muestreo de la Intendencia: fecha, temperatura medida, cianobacterias, con las recomendaciones oficiales y el enlace al estado de hoy) y **conversor de moneda** (cotización oficial de billete del BCU). Los datos los baja cada día `scripts/actualizar_datos_diarios.py` con la tarea `.github/workflows/datos-diarios.yml` (gratis: fuentes públicas y GitHub Actions en un repositorio público). La tarea programada empieza a correr cuando llega a la rama `main`.
- **Planes bajo techo** (museos, teatros, mercados, centros comerciales y cafés) y **Beneficios para extranjeros** (IVA; enlace a la página oficial para lo que cambia por temporada).
- **Aviso por zona** (reemplaza al mapa de calor como información por defecto): si la persona activó su ubicación y entra en un barrio con bastantes más robos denunciados que el promedio (rapiñas + hurtos por km², últimos 12 meses, desde 1,5 veces el promedio de la ciudad), aparece un aviso de precaución con el porcentaje, una sola vez por barrio. Es una comparación entre barrios, no la probabilidad de que le roben a alguien. Umbral en `UMBRAL_ZONA` (`app/js/app.js`).
- **Traductor y frases**: frases útiles con la voz del dispositivo (también sin conexión), mostrar una frase en grande, y texto o dictado que se abre en Google Traductor.
- **Transporte**: botones a Uber y Cabify (abren la app o la web), llamar a Radio Taxi 141, apps de taxi, Cómo Ir de la Intendencia, paradas de ómnibus, y lugares para alquilar autos y bicicletas (OpenStreetMap). Aeropuerto de Carrasco, barco a Buenos Aires y Colonia, cómo pagar el ómnibus. Cada ficha tiene «Cómo llegar» (Google Maps), «Ir con Waze» e «Ir en Uber».
- **Información de seguridad**, capa opcional (apagada al entrar, se puede prender desde capas): mapa de denuncias del Ministerio del Interior por barrio (homicidios por seccional), con filtros de delito, período, horario y día; ficha estadística por zona, comparación de barrios, comisarías, hospitales públicos y 911.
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

El Ministerio del Interior publica los delitos denunciados cada tres meses. La metodología completa está en [METODOLOGIA_SEGURIDAD.md](METODOLOGIA_SEGURIDAD.md).

**Automático:** la tarea programada `.github/workflows/actualizar-seguridad.yml` revisa el catálogo cada lunes. Si hay una publicación nueva, baja los dos CSV, rehace las tablas, las verifica contra el CSV y abre un *pull request*. No publica nada: hay que revisar el preview y aprobarlo.

**A mano** (mismo proceso):

```bash
pip install pandas numpy
python3 scripts/actualizar_seguridad.py --datos datos/seguridad          # sale con 3 si no hay nada nuevo
bash tests/correr_todo.sh
```

`actualizar_seguridad.py` usa `curado/seguridad_base.json` (códigos, superficie urbanizada y población de los barrios; seccionales), así que solo necesita los dos CSV. Si la descarga queda incompleta o los datos terminan antes que los publicados, se detiene sin cambiar nada.

Para rehacer también la base geográfica (si cambian los límites del INE, la población o las seccionales):

```bash
python3 scripts/seguridad_preparar.py --delitos otros-delitos-2.csv --homicidios homicidios_dolosos_consumados.csv \
  --seccionales seccionales.kml --ine ine2011/ --poblacion pob_barrios_2023.xlsx --version-delitos AAAA-MM-DD --version-homicidios AAAA-MM-DD
python3 scripts/seguridad_verificar.py otros-delitos-2.csv homicidios_dolosos_consumados.csv   # recuento independiente
```

## Qué se puede cambiar fácil

- Franjas horarias y meses guardados: al principio de `scripts/seguridad_preparar.py` (`FRANJAS`, `MESES`).
- Mínimo de casos para colorear una zona y períodos del menú: al principio de `app/js/seguridad.js` (`MIN`, `PRESETS`).
- Textos e idiomas: `app/js/i18n.js` (interfaz) y `app/js/i18n_seguridad.js` (capa de seguridad), en es, en, pt, fr y zh con las mismas claves.
- Umbral del aviso por zona: `UMBRAL_ZONA` en `app/js/app.js` (1,5 = 50 % más que el promedio).

## Fuentes y licencias

- Denuncias, homicidios, seccionales y comisarías: Ministerio del Interior, Licencia DAG de Uruguay.
- Barrios, localidades y población: INE (uso libre citando la fuente).
- Hospitales: ASSE, Licencia DAG de Uruguay.
- Mapa de calles: © colaboradores de OpenStreetMap (ODbL). Si la app tiene mucho tráfico, conviene pasar a un proveedor de mapas propio, según la [política de uso de OpenStreetMap](https://operations.osmfoundation.org/policies/tiles/).
- Lugares: Intendencia de Montevideo (Licencia de Datos Abiertos del Uruguay), OpenStreetMap (ODbL), Wikidata (CC0). Las fotos vienen de Wikimedia Commons, con la licencia que indica cada una.
- Rutas: OSRM en routing.openstreetmap.de (FOSSGIS), con uso justo.
- Cajeros, casas de cambio, farmacias, supermercados, alojamiento y alquiler de autos y bicicletas: OpenStreetMap (ODbL), bajados por la misma tarea diaria (`app/data/servicios_osm.json`).
- Actividades al aire libre: agenda oficial de la Intendencia de Montevideo (eventos.montevideo.gub.uy) y lugares de deporte de OpenStreetMap (ODbL), bajados cada día por `scripts/actualizar_datos_diarios.py`.
- Leaflet: licencia BSD-2 (`app/vendor/leaflet/LICENSE`). Inter: OFL.

## Seguridad, privacidad y despliegue

- [SECURITY.md](SECURITY.md) y [AUDITORIA_SEGURIDAD.md](AUDITORIA_SEGURIDAD.md)
- [DESPLIEGUE.md](DESPLIEGUE.md): cómo publicar en Render y activar el backend
- [RESTAURAR_VERSION_ANTERIOR.md](RESTAURAR_VERSION_ANTERIOR.md): volver al piloto
- La política de privacidad está dentro de la app (menú → Privacidad)
- En el dispositivo (almacenamiento local, claves `dmvd:*`) se guardan solo: idioma, modo claro/nocturno, favoritos, recorrido, capas elegidas, si se vio el tutorial y la hora de volver a bordo del modo crucero. Nada de eso va a un servidor.

## Límites

- Solo cuenta denuncias: según el INE, apenas un tercio de los robos se denuncia formalmente.
- El barrio es la unidad más chica disponible en los datos públicos.
- Los homicidios por barrio son una estimación, porque el dato oficial viene por seccional.
- La ubicación del usuario se usa solo en su celular: no se guarda ni se envía. No hay cuentas, cookies de seguimiento ni analítica.
