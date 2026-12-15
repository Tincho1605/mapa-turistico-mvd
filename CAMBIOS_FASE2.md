# Segunda fase: refinamiento (diciembre 2026)

Se mantuvo el diseño, la estructura, el mapa, las categorías y las funciones de la primera fase. Copia del estado anterior: rama `backup/fase1-rediseno` (commit `a61525a`).

## Errores encontrados y corregidos

| Problema | Causa | Arreglo |
|---|---|---|
| 1.661 fichas mostraban el dominio de la propia app como «Sitio web» del lugar | `urlSegura(undefined)` resolvía «undefined» contra la dirección de la app | Solo se aceptan URL absolutas http/https; sin web se muestra «Sin sitio web oficial confirmado» |
| 340 paradas y unos 260 lugares de la Intendencia con letras rotas («Coruã‘A») | Con pandas 3 las columnas de texto ya no son `object` y la reparación de codificación no corría | `leer_shp` repara toda columna no numérica |
| 48 lugares repetidos entre fuentes (ej.: «Castillo Pittamiglio» y «Museo Castillo Pittamiglio» a 7 m) | Nombres distintos para el mismo lugar | Unión con reglas conservadoras; la ficha conserva las dos fuentes |
| 6 fotos que no mostraban el lugar como es hoy (blanco y negro antiguas, la casa-museo en vez del monumento) | Imagen de Wikidata poco representativa | Descartadas en `curado/fotos_descartadas.json` |
| La casilla de seguridad podía quedar marcada al recargar en algunos navegadores | El navegador recordaba el estado del formulario | `autocomplete="off"` |
| Con el panel expandido, el título quedaba debajo del buscador | Altura máxima fija | Se calcula según la posición de las categorías |
| «Precio: con costo» en un shopping | La etiqueta `fee` de OSM suele ser del estacionamiento | El precio solo se muestra en turismo, cultura, naturaleza y experiencias |

## Datos (1.939 → 1.886 lugares, sin repetidos)

| | Antes | Ahora |
|---|---|---|
| Con foto propia del lugar | 90 | 206 (ninguna repetida) |
| Con algún texto (por qué visitar, descripción o contexto) | 352 | 460 |
| Con «Historia y contexto» (Wikipedia, con enlace) | 0 | 132 |
| Con dirección | 1.214 | 1.203 exacta + 550 aproximada («Sobre calle X») |
| Con horario publicado | 336 | 336 (256 se pueden leer para decir «abierto/cerrado ahora») |
| Con aviso «puede haber cambiado» | 0 | 4 |

Lo que **no** se completó: horarios, precios, teléfonos y webs de restaurantes y bares que ninguna fuente abierta publica. No se inventaron.

## Funciones nuevas o mejoradas

- **Mapa**: de lejos, grupos con el total; a media distancia, un anillo de colores muestra cuántos lugares hay de cada categoría; de cerca (zoom 17), cada lugar. «Cómo leer el mapa» en el panel de capas.
- **Fichas**: solo muestran los datos que existen; la web y la accesibilidad dicen explícitamente si no están confirmadas. Horario en lenguaje común, estado «abierto/cerrado ahora», sello «dato de fuente oficial» o «colaborativo», fecha de la versión de la fuente y de consulta. Diseño de reserva por categoría cuando no hay foto.
- **Cerca de vos**: filtro por categoría, orden por distancia o destacados, sin repetidos y con paradas cercanas agrupadas por cruce.
- **¿Qué puedo hacer cerca de mí ahora?**: intereses, distancia, desde tu ubicación o Plaza Independencia, y «solo abiertos ahora».
- **Paradas**: las de un mismo cruce se agrupan; se indica que los datos de la Intendencia son de febrero de 2023.
- **Recorridos**: portada elegida para cada uno, sin repetir.
- **Carruseles**: sin barra de desplazamiento; flechas con mouse.
- **Fuentes**: fecha y tipo (oficial o colaborativa) de cada fuente.

## Pruebas

`bash tests/correr_todo.sh` corre: backend (11), utilidades (22), seguridad HTTP (16), funcionales de la fase 1 (46) y de esta fase (45, incluye las 1.886 fichas una por una).
