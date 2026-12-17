# Plan: sección «Reportá lo que pasó» (reportes de visitantes)

Estado: **fase 1 hecha** (vista «¿Te pasó algo?», diciembre de 2026); fases 2 y 3 sin construir. Faltan decisiones de Tincho (al final). No crear servicios ni bases de datos en
Render sin su autorización.

## Para qué

Que un turista pueda contar, en pocos toques, algo que le pasó o que vio (arrebato, hurto, estafa, acoso, agresión)
y que esa información ayude a otros visitantes. Al mismo tiempo, llevarlo a los canales oficiales, porque un reporte en
la app **no es una denuncia** y no llega a la Policía.

## Principios

1. **No se mezcla con el mapa de calor oficial.** Las denuncias del Ministerio del Interior siguen igual. Los reportes
   van en una capa aparte, «Reportes de visitantes (sin verificar)», con su propia leyenda. Mezclarlos inventaría datos
   y le quitaría credibilidad al mapa (regla de Tincho: no inventar datos ni alterar las estadísticas).
2. **Primero la ayuda, después el formulario.** La primera pantalla dice: si estás en peligro, llamá al 911. Al final,
   enlaces a la **app Emergencia 911** y a la **Denuncia en línea** del Ministerio del Interior, y a los consulados.
3. **Anónimo y con lo mínimo.** Sin nombre, correo, teléfono, foto ni texto libre en la primera versión. La ubicación se
   redondea (cuadrícula de unos 250 m o barrio) y la hora a una franja. La IP no se guarda.
4. **Nada individual a la vista.** Solo se muestran conteos por barrio y período, y solo cuando hay al menos 5 reportes,
   para que no se pueda identificar a nadie ni inflar una zona con un reporte falso.
5. **Moderación.** Picos raros (muchos reportes iguales en poco tiempo) quedan retenidos hasta revisarlos.

## Recorrido de la persona

1. Botón «Reportar algo» en el menú y en la ficha de cada barrio.
2. Pantalla de ayuda: 911, app Emergencia 911, Denuncia en línea, consulados. Botón «Igual quiero dejar un reporte».
3. Formulario de 4 pasos, todo con botones grandes:
   - ¿Qué pasó? (arrebato o robo con violencia · hurto sin violencia · estafa o cobro abusivo · acoso · agresión · otro)
   - ¿Te pasó a vos o lo viste?
   - ¿Cuándo? (hoy · ayer · esta semana · antes) y franja (mañana · tarde · noche · madrugada)
   - ¿Dónde? (tocar el mapa o «usar mi ubicación», que se redondea antes de enviarse)
4. Confirmación con un resumen de lo que se envía y otra vez los enlaces oficiales.

## Datos que se guardan (y nada más)

| Campo | Ejemplo | Nota |
|---|---|---|
| tipo | `hurto` | lista cerrada |
| rol | `victima` / `testigo` | |
| dia | `2026-12-15` | sin hora exacta |
| franja | `noche` | |
| celda | `-34.906,-56.199` | centro de una celda de ~250 m |
| barrio | `Ciudad Vieja` | calculado en el servidor |
| idioma | `pt` | idioma de la interfaz, no nacionalidad |
| recibido | fecha y hora del servidor | para moderar picos |
| estado | `pendiente` / `publicado` / `descartado` | moderación |

## Cómo construirlo

- **Servidor:** ampliar `backend/server.js` (Node ≥20, sin dependencias) con `POST /api/reportes` y
  `GET /api/reportes/agregados` (agregados en caché, nunca filas sueltas). Validación estricta de cada campo,
  límite de envíos por IP en memoria (la IP se usa con un hash diario y no se guarda), campo trampa anti-bots,
  CORS solo para los dominios del sitio.
- **Base de datos:** Postgres. Opciones (verificar precios al decidir):
  - Render Postgres gratis: 1 GB, **se vence a los 30 días** (después hay 14 días para pasar a pago o se borra). No sirve para guardar reportes en serio.
  - Render Postgres Basic-256mb: **USD 6 por mes**.
  - Otro proveedor con plan gratis permanente (por ejemplo Neon). Hay que sumar su dominio solo en el servidor, no en el sitio.
- **Sitio:** nueva vista `reportar` en `app.js`, textos en `i18n.js` (es/en/pt), capa nueva en el panel de capas
  (apagada al entrar). Agregar el dominio de la API a `connect-src` de la CSP (cambio de configuración: pedir permiso).
- **Pruebas:** formulario completo con teclado y en celular, validación del servidor (rechaza campos de más, tipos
  inválidos, envíos repetidos), agregados con umbral de 5, que la capa oficial no cambie, auditoría visual.

## Ley de datos personales (Uruguay)

La Ley 18.331 obliga a inscribir en la URCDP las bases de datos que tengan datos personales (plazo de 90 días desde que
empieza la actividad). Con el diseño anónimo de arriba se reduce mucho el riesgo, pero conviene consultar a la URCDP o a
un abogado antes de lanzar. Escribir una política de privacidad para esta sección (qué se guarda, para qué, cuánto tiempo).

## Fases

1. **Hecha:** vista «¿Te pasó algo?» con 911, app Emergencia 9-1-1, Denuncia en línea, comisarías y hospitales cercanos, y qué hacer si se pierde el documento.
2. Formulario + servidor + base de datos + moderación (los reportes todavía no se muestran).
3. Capa pública de reportes agregados, cuando haya volumen suficiente.

## Decisiones pendientes de Tincho

- ¿Capa aparte (recomendado) o mezclado con el mapa de calor oficial?
- ¿Dónde se guardan los datos y cuánto querés gastar por mes?
- ¿Quién modera y cada cuánto?
- ¿Se publica la capa o los reportes quedan solo para análisis interno al principio?
