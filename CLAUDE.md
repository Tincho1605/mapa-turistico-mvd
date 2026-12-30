# Descubrí Montevideo — guía para Claude Code

Nombre: sigue «Descubrí Montevideo» con el logo original. «Faro MVD» fue una propuesta (22/12/2026) que Tincho dejó en espera: no ponerla sin que la pida. El nombre está en `marca` (`i18n.js`),
`index.html`, `manifest.webmanifest` y `img/icono-*.png`. Ojo: «Descubrí Montevideo» también es la marca de turismo de la Intendencia; conviene cambiarlo antes de promocionar.

Guía turística independiente (no oficial) de Montevideo: mapa con ~1.900 lugares, fichas, recorridos, «cerca de vos»,
capas de servicios, transporte, aviso de precaución por zona y un mapa de denuncias opcional (apagado al entrar). Sitio estático
(HTML/CSS/JS sin build) en Render. Idiomas: español (rioplatense), inglés, portugués, francés y chino simplificado. El dueño es Tincho: hablale en español rioplatense.

## Reglas de Tincho (no negociables)

- **No publicar en producción sin su autorización explícita.** Producción = rama `main`. Trabajar siempre en `rediseno-2026`
  (o una rama que salga de ella). Un push a `rediseno-2026` se publica solo en la **vista previa**, eso sí está permitido.
  (El 21/12/2026 Tincho autorizó publicar en `main` el rediseño y que la tarea de datos diarios guarde directo en `main`.)
- No inventar datos ni información. No alterar las estadísticas existentes (denuncias oficiales). Lo que no es oficial va
  separado y marcado como tal.
- No eliminar funciones existentes ni reconstruir la app desde cero. Diseño: minimalista, el mapa es el protagonista (estilo
  Google Maps / Apple Maps). Pocos botones a la vista; el resto, en el menú ☰ que está dentro del buscador.
- Foco (22/12/2026): «movete tranquilo por Montevideo». En el inicio van solo 4 accesos (`ATAJOS`: cerca, transporte, crucero, ayuda); toda función
  extra va en el menú ☰, en su grupo. No sumar funciones nuevas al inicio.
- No agregar botones decorativos que no hagan nada.
- No exponer credenciales: nada de claves en el frontend, nunca subir `.env`, no tokens en JS público.
- No cambiar credenciales, servicios ni configuraciones productivas sin su autorización.
- No hacer pruebas destructivas ni de carga contra producción.
- No guardar preferencias personales en servidores (hoy todo queda en `localStorage`, claves `dmvd:*`).
- No afirmar que el sitio es «completamente seguro».
- Antes de cambios grandes: rama de respaldo `backup/<nombre>` en GitHub. No tocar las copias de seguridad existentes.

## Dónde está cada cosa

| Qué | Dónde |
|---|---|
| Producción | https://mapa-turistico-mvd.onrender.com — rama `main`, servicio Render `srv-dcgd8ion74is73edn94g`. Cabeceras de seguridad (CSP, X-Frame-Options, Referrer-Policy, Permissions-Policy, COOP) puestas en el panel de Render → Headers. No tocar sin permiso. |
| Vista previa | https://descubri-montevideo-preview.onrender.com — rama `rediseno-2026`, se publica sola con cada push. Servicio Render `srv-dcgji9afngtc73eif010` (workspace `tea-dca1ocbrjlhs738hm2h0`). |
| Copia experimental | https://descubri-montevideo-experimento.onrender.com — rama `experimento-asistente`, servicio Render `srv-dckve5a9lscs73an37dg` (sin cabeceras de seguridad propias, no indexada). Para probar el «asistente integral de viajes» (Mi viaje, etc.) sin tocar el original. |
| Respaldos | ramas `backup/antes-rediseno-2026`, `backup/fase1-rediseno`, `backup/fase3-mapa-calor`, `backup/fase4-tutorial-capas`, `backup/main-antes-publicar-2026-12-21`, `backup/main-antes-rediseno-mapa` |
| Sitio | `app/` (es lo único que se publica: `staticPublishPath: ./app`) |
| Lógica principal | `app/js/app.js` (mapa, vistas, panel, ficha compacta, capas), `app/js/tutorial.js`, `app/js/seguridad.js` |
| Textos | `app/js/i18n.js` (es/en/pt/fr/zh, **misma cantidad de claves en los cinco**), `app/js/i18n_seguridad.js` |
| Estilos | `app/css/app.css` |
| Datos | `app/data/lugares.json`, `app/data/seguridad/*`, `curado/` (datos curados a mano) |
| Scripts de datos | `scripts/` (Python: lugares, enriquecimiento, seguridad trimestral) |
| Backend opcional (no desplegado) | `backend/server.js` (Node ≥20, sin dependencias) |
| Actualización trimestral de denuncias | `.github/workflows/actualizar-seguridad.yml` (abre un PR hacia `rediseno-2026`) |
| Documentación | `README.md`, `DESPLIEGUE.md`, `SECURITY.md`, `METODOLOGIA_SEGURIDAD.md`, `RESTAURAR_VERSION_ANTERIOR.md` |

## Cómo trabajar

```bash
git checkout rediseno-2026
python3 tests/servir.py app 8790          # sitio local en http://127.0.0.1:8790/  (?prueba expone window.__dmvd)
bash tests/correr_todo.sh                 # todas las pruebas (tarda ~15 min)
```

Requisitos para las pruebas: Node ≥20, Python 3 y Playwright (`pip install playwright && playwright install chromium`).
Pruebas: `backend/server.test.js`, `tests/pruebas_util.mjs`, `pruebas_seguridad.py` (cabeceras HTTP),
`pruebas_funcionales.py`, `pruebas_fase2.py`, `pruebas_seguridad_capa.py`, `pruebas_tutorial_capas.py`,
`pruebas_mapa_lugares.py`, `pruebas_novedades.py`, `pruebas_actividades.py`, `pruebas_rediseno.py`, `pruebas_cerca.py`, `pruebas_datos_diarios.py` y
`auditoria_visual.py` (360, 768, 844×390 girado y 1280 px; es/en/pt/fr/zh: contraste, botones ≥40 px, texto ≥12 px,
nada cortado ni superpuesto). **Todo tiene que pasar antes de hacer push.** Si una prueba vieja choca con un pedido nuevo
de Tincho, actualizarla explicando el cambio; nunca borrarla para que pase.

Para probar contra la vista previa: `python3 tests/pruebas_mapa_lugares.py https://descubri-montevideo-preview.onrender.com/`
y `python3 tests/pruebas_seguridad.py https://descubri-montevideo-preview.onrender.com` (17/17).

## Convenciones del código

- **CSP estricta** (ver `render.yaml`): nada de `<script>` ni `style=""` en línea, ni `onclick`. Estilos desde JS solo con
  `element.style.x = …`. Si se agrega un dominio externo, hay que sumarlo a la CSP del servicio en Render (pedir permiso).
- Acciones con `data-accion="…"` manejadas en el `switch` de `initEventos()` en `app.js`.
- Todo texto visible va en `i18n.js` en los cinco idiomas. `node tests/pruebas_util.mjs` verifica que no falte ninguno.
- Escapar siempre con `esc()` antes de meter texto en HTML. En el tutorial, `rico()` convierte `**…**` en negrita después de escapar.
- Cada vez que cambian archivos de `app/`, subir `VERSION` en `app/sw.js` (`dmvd-v2-N`) para que el service worker se actualice.
- Accesibilidad: botones ≥40 px, letra ≥12 px, contraste ≥4,5, estados anunciados (`aria-expanded`, `aria-pressed`), teclado
  (Enter/Esc), y respetar `prefers-reduced-motion` (sin animaciones si el dispositivo lo pide).
- Sin animaciones continuas (batería). Efectos cortos y discretos.

## Cerca de mí y zonas

- `js/cerca.js` (sin DOM): qué lugar es turístico (`esTuristico`), los tres grupos por distancia (`BANDAS`: ≤1,2 km, ≤5 km, más), el tiempo aproximado
  y el estado según el horario (`estadoVisita`: abierto hasta…, cerrado y cuándo abre, al aire libre, visita guiada, cerrado por ahora, sin confirmar).
- `data/turismo.json`: horarios revisados a mano en fuentes oficiales, con enlace y fecha (reemplazan a los de `lugares.json` al abrir), y listas
  `incluir`/`excluir`/`aire`. Si un horario no se encontró en una fuente, **no se completa**: la app dice «Horario sin confirmar».
- `js/zonas.js`: zonas de la guía. Solo Montevideo está `activa`. Maldonado (Punta del Este, Piriápolis, La Barra, José Ignacio) está preparada, sin publicar.
  Si alguien abre la app ahí, se le avisa que todavía no está cubierta.
- Para sumar una zona: `python3 scripts/preparar_zona.py maldonado` → revisar `zonas/maldonado/borrador.json` (está fuera de `app/`, no se publica) →
  completar horarios con fuentes → copiar a `app/data/lugares_maldonado.json` (con `meta`) y sumarlo a `sw.js` → `activa: true`.
  Ojo: barrios, denuncias, aviso de zona, playas (muestreo), agenda, paradas y taxis son datos de Montevideo; no mostrarlos como si valieran para otra zona.

## Consumo (batería y datos)

- GPS: preciso solo en la primera lectura y al tocar el botón; después `GPS_ECONOMICO`, y se detiene con `visibilitychange`.
- Fotos con `data-src` (`diferirFotos`): se bajan al verse. `barrios.json` = copia de `barrios.geojson` (Render no comprime `.geojson`); la app lee el
  `.json` y el `.geojson` queda para versiones viejas instaladas. Tienen que ser iguales (lo controla `pruebas_util.mjs`).
- `sw.js`: datos estables = caché al instante y renovación por detrás; datos diarios = red primero.
- La fila de categorías (`.chips`) no puede tener contenido más alto que la fila: si no, se arrastra en vertical.

## Cómo funciona el mapa (no volver a las agrupaciones con números)

- Sin Leaflet.markercluster. `colocar(z)` en `app.js` decide qué lugares entran en cada zoom: ordena por relevancia
  (`PESO` por tipo, destacado, foto, texto curado) y descarta los que quedarían a menos de `ESPACIO[z]` píxeles de otro.
  Zoom ≤13: mapa limpio con la pista «Acercá el mapa…». 14–15: solo relevantes (`PUNTAJE_MIN`, salvo que haya filtros).
  16+: todos los que entran. Nombres desde 17 (`ponerNombres`). Iconos de 20 px. Los valores se ajustaron midiendo en celular y PC.
- Tocar un icono abre la **ficha compacta** (`abrirMini`); «Ver más» abre la ficha completa en el panel.
- Panel: estados `oculto` / `min` / `medio` / `max` (`panel()`), arranca en `min`. `lateral()` (= `MQ_LATERAL`: ≥900 px o celular
  girado) pone el panel flotante al costado; si no, hoja desde abajo. Se reacomoda solo con resize, orientationchange y visualViewport.
  Con el panel al costado, lo que va sobre el mapa se ubica con `--col`/`--der` (cuentan el borde de la cámara) y el mapa se centra con `ir()`, no con `flyTo` directo.
  En CSS se usa la misma consulta (y su complemento) en lugar de `max-width: 899px`.
- Capas (`S.capas` v2, guardadas en `localStorage`): todas apagadas al entrar — comisarías, hospitales, farmacias, baños, supermercados, cajeros, cambio,
  alojamiento, alquiler de autos y bicis, estacionamientos, terminales, información turística, paradas y, al final, Mapa de denuncias (opcional).
- Aviso por zona: `vigilarZona()` con la ubicación (solo si la persona la activó). Rapiñas + hurtos por km² de los últimos 12 meses
  contra el promedio de la ciudad (`datos/seguridad/barrios.json`); avisa una vez por barrio desde `UMBRAL_ZONA` (1,5).
- Servicios de OSM (`app/data/servicios_osm.json`, tarea diaria): se suman a `S.lugares` como `cat: "servicios"` (capas, buscador, fichas).

## Secciones agregadas en diciembre de 2026

- `#transporte`: Uber (enlace universal `m.uber.com/ul`), Cabify, Radio Taxi 141 (`tel:141`), apps Taxi 141 y Voy en Taxi,
  Cómo Ir, paradas y alquiler de autos/bicis. Constantes `UBER`, `TRANSPORTE` en `app.js`.
- `#traductor` Traductor y frases: frases útiles de `app/js/frases.js` (se carga al abrir y queda para usar sin conexión) con voz del
  dispositivo (`speechSynthesis`) y «mostrar en grande»; texto libre y dictado (`SpeechRecognition`, solo si la cabecera
  Permissions-Policy permite `microphone=(self)`) que se abren en Google Traductor (enlace, sin claves).
- Buscador: además de lugares, secciones y barrios, ofrece «Farmacias · ver todas en el mapa» (tipo `capa`), alias en 7 idiomas
  (`ALIAS_SUB`, `ALIAS_BARRIO`, `SINONIMOS`), palabras de relleno ignoradas (`RELLENO`) y coincidencia por comienzo de palabra.
- `#info`: páginas oficiales de turismo y enlace al registro de operadores del Ministerio de Turismo (agencias y guías).
- `#ayuda` «¿Te pasó algo?»: 911, app Emergencia 9-1-1 y Denuncia en línea (URLs en la constante `AYUDA` de `app.js`). Es la
  fase 1 de los reportes de visitantes.
- `#crucero` Modo crucero: `generarCrucero()` usa `generarRecorrido()` con inicio en `PUERTO`; cuenta regresiva en
  `chipCrucero()` / `relojCrucero()` (un tic por minuto, sin animaciones), guardada en `dmvd:crucero`.
- `#lluvia` Planes bajo techo y `#beneficios` Beneficios para extranjeros (solo lo estable; lo de cada temporada, enlace oficial).
- `#moneda` Conversor de moneda y bloque «Calidad del agua» de las playas: leen `app/data/cotizaciones.json` (BCU, servicio web
  público) y `app/data/playas.json` (CKAN de la Intendencia), que genera `scripts/actualizar_datos_diarios.py` (valida rangos y
  no pisa el archivo anterior si algo falla). Tarea `.github/workflows/datos-diarios.yml` (2 veces por día, rama `RAMA` = `main`). No se
  clasifica la aptitud de las playas: solo lo medido, con fecha, y el enlace al estado oficial de hoy. Correspondencia de nombres
  en `curado/playas_im.json`.
- `#actividades` Actividades al aire libre: lee `app/data/actividades.json`, que arma el mismo script con dos partes
  independientes: (1) actividades de las categorías Deportes, Paseos y Recreación de la agenda oficial
  (eventos.montevideo.gub.uy, JSON:API de Drupal) que todavía no terminaron — se renuevan solas cada temporada — y (2) lugares
  de deporte de OpenStreetMap (escalada, kayak, surf, vela, remo, buceo, skate, marinas, tiendas) por Overpass. Si una parte
  falla se conserva la anterior. Los lugares de OSM NO entran en `lugares.json`: se muestran con una marca temporal
  (`verPunto`). Las actividades, los lugares de deporte y las secciones de la app (`SECCIONES`) también se buscan en el buscador.
  Negocios privados (alquiler de kayak, gimnasios de escalada) no: no hay datos abiertos y no se cargan a mano sin verificar.
- Modo nocturno: variables de color en `app.css` bajo `html[data-tema="oscuro"]` y, si no se eligió, `prefers-color-scheme`.
  El mapa se oscurece con un filtro sobre las teselas. La elección se guarda en `dmvd:tema`. Probar con
  `tests/auditoria_visual.py URL --oscuro` (contraste).
- Agenda de eventos culturales: **descartada** por ahora (no hay fuente gratis con eventos para turistas en un formato estable);
  de la agenda oficial se usan solo las actividades al aire libre.
- **Sorpresa para Paulita** (la novia de Tincho): `app/js/sorpresa.js`, se abre al escribir «Paulita» o «Pauli» en el
  buscador y solo entonces se descarga. El mensaje está en `MENSAJE` (firma «Martín»). No quitarla ni anunciarla.

## Denuncias oficiales (mapa de denuncias opcional y aviso por zona)

Datos abiertos del Ministerio del Interior, agregados por barrio × mes × franja horaria × tipo de día (ver
`METODOLOGIA_SEGURIDAD.md`). Se actualizan cada trimestre con `scripts/actualizar_seguridad.py`. **No mezclar** con datos
de otro origen: cualquier aporte de usuarios va en una capa aparte, marcada como no verificada.

## Pendiente

- Reportes de visitantes, fases 2 y 3 (formulario, servidor, base de datos, capa aparte): ver `docs/PLAN_REPORTES_VISITANTES.md`.
  Faltan decisiones de Tincho (dónde guardar los datos, costo, moderación). No crear servicios ni bases de datos sin su autorización.
- Ideas priorizadas para la app: ver `docs/IDEAS.md`.
