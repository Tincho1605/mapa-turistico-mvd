# Capa «Información de seguridad»: fuentes, metodología y limitaciones

Capa opcional de Descubrí Montevideo. Está **encendida en la primera visita** (cada persona la puede apagar; la elección queda guardada en su dispositivo) y no cambia el mapa turístico. Muestra denuncias registradas por el Ministerio del Interior. No muestra todos los delitos ni predice nada, y no dice qué tan probable es que a alguien le pase algo.

## Fuentes

| Dato | Fuente | Versión usada |
|---|---|---|
| Rapiñas, hurtos, lesiones y violencia doméstica | Ministerio del Interior, [Delitos denunciados en el Uruguay](https://catalogodatos.gub.uy/dataset/ministerio-del-interior-delitos_denunciados_en_el_uruguay), recurso «Denuncias de otros delitos» (CSV) | publicada el 20/10/2026; datos hasta el 30/09/2026 |
| Homicidios | Mismo conjunto, recurso «Homicidios dolosos consumados» (CSV) | publicada el 19/10/2026 |
| Límites de seccionales | Ministerio del Interior, [Seccionales policiales](https://catalogodatos.gub.uy/dataset/tic-ministerio-del-interior-seccionales-policiales) (KML) | 17/01/2025 |
| Límites de barrios y superficie urbanizada | INE, barrios de Montevideo y localidades censales (2011) | — |
| Población por barrio | INE, Censo 2023 (cuadro de población por barrio) | — |
| Procesamiento oficial | [Manual general de procesamientos estadísticos (enero 2026)](https://www.gub.uy/ministerio-interior/comunicacion/publicaciones/manual-general-procesamientos-estadisticos-enero-2026) | — |

El Ministerio actualiza el conjunto **cada tres meses**. La app muestra siempre el último día con datos, la fecha de la versión y la frecuencia. Si no hay una publicación nueva, mantiene los datos anteriores con su fecha. **No son datos en tiempo real.**

## Variables usadas

Del CSV de denuncias: `DELITO`, `VICT_RAP` y `VICT_HUR` (contra quién o qué), `FECHA`, `DIA_SEMANA` y `HORA` (de **ocurrencia**, no de la denuncia), `DEPTO` y `BARRIO_MONTEVIDEO`. Incluye hechos consumados y tentativas, como el conjunto oficial: 7,3 % de las rapiñas y 5,0 % de los hurtos son tentativas.

Del CSV de homicidios: `FECHA`, `DIA_SEMANA`, `HORA`, `DEPARTAMENTO` y `JURISDICCION` (seccional).

No se usan ni se publican identificadores, direcciones, coordenadas de hechos ni casos individuales. Las tablas de la app solo tienen conteos agregados.

## Unidades geográficas

- **Rapiñas, hurtos y lesiones:** los 62 barrios del INE, que es el barrio que trae cada denuncia.
- **Homicidios:** las 25 seccionales policiales de Montevideo. Es la única ubicación publicada, así que no se reparten entre barrios ni se estiman.
- **Violencia doméstica:** solo el total de la ciudad. No se ubica en el mapa ni por barrio, para no señalar hogares ni posibles víctimas.
- **Abigeato:** no se usa (es un delito rural).
- **Denuncias sin barrio** («SIN CLASIFICAR»): 165 rapiñas, 3.524 hurtos y 23 lesiones en los 10 años. No están en el mapa, pero sí en los totales de la ciudad.

## Metodología

1. **Preparación, fuera del navegador** (`scripts/seguridad_preparar.py`). Se agregan más de 800.000 denuncias de Montevideo en tablas de barrio × mes × franja × tipo de día, para los últimos 120 meses completos (octubre 2016 – septiembre 2026). Diez años alcanzan para comparar «últimos 5 años» con los 5 anteriores. El archivo de la app pesa 151 KB comprimido y se descarga solo al activar la capa.
2. **Franjas**, según la hora de ocurrencia registrada:

   | Franja | Horas |
   |---|---|
   | Madrugada | 00–05 |
   | Mañana | 06–11 |
   | Tarde | 12–18 |
   | Noche | 19–23 |

   Los registros sin hora quedan como «sin hora registrada» y nunca se asignan a una franja. Solo el 17,5 % de los hurtos tiene hora (los arrebatos), porque en el resto la víctima no estaba presente. Al filtrar por horario, la app lo avisa. La hora «24» del archivo de homicidios se toma como 00.
3. **Días:** lunes a viernes, sábados y domingos, según el día de ocurrencia. En la ficha se muestra el promedio por día, porque lunes a viernes son cinco días.
4. **Medidas para colorear:**
   - denuncias por km² de superficie urbanizada (predeterminada);
   - cantidad de denuncias;
   - denuncias por 1.000 habitantes por año (Censo 2023).

   En homicidios se usa la cantidad, porque las seccionales tienen mucha superficie rural y no hay población por seccional.
5. **Escala de cuatro colores:**
   - **Cálculo:** se divide en cuartos (cuartiles) la medida elegida, entre las zonas con al menos 10 casos (3 en homicidios), para el período y los filtros elegidos. Se recalcula con cada cambio.
   - **Nombres:** «menor concentración de denuncias», «concentración intermedia», «concentración elevada» y «mayor concentración de denuncias». Son posiciones relativas entre zonas de Montevideo, no umbrales de riesgo.
   - **Zonas grises:** las que tienen menos casos que el mínimo («pocos casos para comparar»).
   - **Tramas:** además del color, cada nivel tiene una trama, para quien no distingue colores.
6. **Comparaciones:** cada período se compara con el período anterior de la misma duración. Las tasas por 1.000 habitantes se muestran aparte de las cantidades, con la advertencia de que la población residente no es la gente que circula por la zona. No hay ranking general ni se mezclan delitos sin poder distinguirlos.

## Limitaciones

- **No todo se denuncia:** el nivel de denuncia cambia según el delito y la zona. Que no haya denuncias registradas no significa que no haya delitos.
- **Factores que pesan en la cantidad:** las denuncias dependen también de la población, la actividad comercial, el turismo y la circulación de personas. Un barrio céntrico con mucha gente de paso tiene más denuncias por km² sin que eso diga nada de un caso individual.
- **Datos recientes:** los últimos meses publicados pueden corregirse en versiones posteriores.
- **Límites de barrio:** son los del INE (2011). La superficie urbanizada sale de las localidades censales de 2011.
- **Homicidios:** son pocos casos, así que las diferencias chicas entre seccionales o períodos no son significativas. La app lo avisa cuando una zona tiene menos de 30 casos.

## Verificación

- `scripts/seguridad_verificar.py` recuenta el CSV con el módulo `csv` (sin pandas) y compara 400 cruces al azar, los totales por delito y los homicidios por seccional. Resultado actual: **428/428 coinciden**.
- `seguridad_preparar.py` se detiene si las tablas no suman exactamente lo mismo que el archivo, si aparece un barrio o una seccional desconocidos, o si los datos nuevos terminan antes que los publicados.
- `tests/pruebas_seguridad_capa.py` (52 pruebas) recalcula en Python los totales, los cortes de la escala y las cifras de las fichas, y los compara con lo que muestra la app. También prueba los filtros, la comparación, el celular, el apagado y encendido, y qué pasa si faltan los datos. No usa datos inventados: el caso «faltan datos» se prueba bloqueando la descarga.

## Actualización

Ver «Cómo actualizar la información de seguridad» en el [README](README.md). Hay una tarea semanal de GitHub que, si hay una publicación nueva, abre un *pull request*. Nunca publica sola.
