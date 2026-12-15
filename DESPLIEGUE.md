# Despliegue en Render

El rediseño está en la rama **`rediseno-2026`**. Render publica solo la rama `main`, así que **nada de esto está en el aire** hasta que lo apruebes y hagas el paso 2.

## 1. Revisar antes de publicar

- Mirá la vista previa local o pedime una demo.
- Si querés, corré las pruebas con `bash tests/correr_todo.sh`.

## 2. Publicar el sitio (estático, gratis)

Desde GitHub: abrí un Pull Request de `rediseno-2026` hacia `main` y fusionalo («Merge»).
O desde la terminal:

```bash
git checkout main
git merge --no-ff rediseno-2026 -m "Rediseño: plataforma turística"
git push origin main
```

Render detecta el cambio y publica en uno o dos minutos. No hace falta tocar la configuración del servicio.

## 3. Cabeceras de seguridad (recomendado, 5 minutos)

El servicio actual se creó a mano, así que Render **no lee** `render.yaml`. Opciones:

- **A (simple):** en el panel de Render, servicio *mapa-turistico-mvd* → **Settings → Headers**. Agregá para la ruta `/*` cada cabecera de la tabla de abajo, copiando los valores exactos de `render.yaml`.
- **B:** convertir el servicio en Blueprint (**New → Blueprint** con este repo). Ojo: puede crear un servicio nuevo con otra URL; hacelo solo si lo tenés claro.

| Cabecera | Para qué |
|---|---|
| `Content-Security-Policy` | Bloquea scripts y recursos no autorizados. Incluye `frame-ancestors 'none'` |
| `X-Frame-Options: DENY` | Que nadie meta el sitio dentro de otro (clickjacking) |
| `Referrer-Policy` | No filtrar direcciones completas a otros sitios |
| `Permissions-Policy` | Solo el propio sitio puede pedir ubicación; cámara y micrófono quedan bloqueados |
| `Cross-Origin-Opener-Policy` | Aísla la ventana del sitio |

Para comprobarlo después: `python3 tests/pruebas_seguridad.py https://mapa-turistico-mvd.onrender.com` tiene que dar todo OK.

## 4. Volver atrás si algo sale mal

Ver [RESTAURAR_VERSION_ANTERIOR.md](RESTAURAR_VERSION_ANTERIOR.md). La forma más rápida es el botón **Rollback** del deploy anterior en Render.

## 5. Backend opcional: ómnibus y playas en tiempo real

Se activa solo cuando tengas credenciales.

1. Creá una cuenta gratis en https://api.montevideo.gub.uy, iniciá sesión y pedí acceso a «Servicios de Transporte Público» y «Servicios de Playas».
2. Anotá, de la documentación que ves con sesión iniciada: la URL para obtener el token, tu *client id* y *client secret*, y las rutas de próximos ómnibus por parada, posiciones por línea y estado de playas.
3. En Render: **New → Web Service**, este repo, *Root directory* `backend`, *Start command* `node server.js`, plan Free.
4. En **Environment** cargá las variables de `backend/.env.example` con tus valores reales. Los secretos van **solo** ahí, nunca en GitHub.
5. Probá `https://<tu-backend>.onrender.com/api/salud`: tiene que mostrar `true` en las integraciones.
6. Avisame la URL y conecto la ficha de cada parada con los tiempos reales. Para eso hay que ver el formato real de la respuesta.

El plan gratis se «duerme» sin uso: la primera consulta puede tardar unos 50 segundos.

## Variables de entorno del backend

| Variable | Ejemplo | Secreta |
|---|---|---|
| `ALLOWED_ORIGINS` | `https://mapa-turistico-mvd.onrender.com` | No |
| `TRUST_PROXY` | `1` | No |
| `IM_API_BASE` | `https://api.montevideo.gub.uy` | No |
| `IM_TOKEN_URL` | (según la documentación de la IM) | No |
| `IM_CLIENT_ID` | (tuyo) | **Sí** |
| `IM_CLIENT_SECRET` | (tuyo) | **Sí** |
| `IM_PATH_LLEGADAS`, `IM_PATH_POSICIONES`, `IM_PATH_PLAYAS` | (según la documentación de la IM; `{parada}` y `{linea}` se reemplazan solos) | No |
| `RATE_LIMIT_PER_MIN`, `UPSTREAM_LIMIT_PER_MIN`, `UPSTREAM_TIMEOUT_MS` | `30`, `9`, `5000` | No |

Usá credenciales distintas para pruebas y para producción.
