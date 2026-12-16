# Seguridad

## Cómo reportar un problema

Si encontrás una vulnerabilidad, abrí un *issue* en
https://github.com/Tincho1605/mapa-turistico-mvd/issues con el título «Seguridad».
No publiques ahí datos sensibles ni pruebas que puedan dañar el sitio. Si hace falta, pedí un canal privado.

## Qué protege este proyecto

| Área | Medida |
|---|---|
| Datos de usuarios | No hay cuentas, formularios, cookies de seguimiento ni analítica. La ubicación se usa solo en el dispositivo y no se guarda. Favoritos, recorrido e idioma quedan en el almacenamiento local del navegador. |
| XSS | Todo texto que viene de datos se escapa (`esc()` en `app/js/util.js`). Los enlaces solo aceptan `http(s)` y `tel:` (`urlSegura`, `telSeguro`). No hay `eval`, scripts en línea ni estilos en línea. Una prueba automática inyecta datos maliciosos y verifica que no se ejecuten. |
| Contenido externo | Una CSP estricta permite solo el propio sitio, las imágenes del mapa de OpenStreetMap y el motor de rutas de OpenStreetMap (FOSSGIS). Las fotos están alojadas en el propio sitio, con autor y licencia. |
| Clickjacking | `frame-ancestors 'none'` y `X-Frame-Options: DENY`. |
| Cabeceras | CSP, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` (solo geolocalización propia), `Cross-Origin-Opener-Policy` y HSTS (lo agrega Render). |
| Secretos | No hay ninguno en el código. Las credenciales de la Intendencia van solo en variables de entorno del backend en Render. `.env` está en `.gitignore`, y `backend/.env.example` trae solo valores ficticios. |
| Backend (opcional) | Sin dependencias externas. Acepta solo `GET`, rechaza parámetros desconocidos, valida cada parámetro con una expresión regular, impide salir del dominio configurado (anti-SSRF) y no sigue redirecciones. Limita consultas por IP y llamadas a la Intendencia (9/min), usa caché, corta a los 5 s, limita el tamaño de las respuestas, acepta solo JSON, solo permite orígenes CORS configurados y devuelve errores genéricos. Los tokens nunca llegan al navegador ni a los registros. |
| Dependencias | Leaflet 1.9.4 vendorizado (desde diciembre de 2026 ya no se usa Leaflet.markercluster): se compararon byte a byte con los paquetes de npm y `npm audit` no reporta vulnerabilidades. Las dependencias de los scripts de Python también pasaron `pip-audit`. |

## Cómo correr las pruebas

```bash
bash tests/correr_todo.sh
```

Esto corre el backend con `node --test`, las cabeceras y la exposición de archivos, y las pruebas funcionales con Playwright, incluida la de XSS.

## Variables de entorno (solo backend)

Ver `backend/.env.example`. Nunca subas un `.env` real. Si alguna clave se llega a publicar por error, **rotala de inmediato** en el portal de la Intendencia.

Más detalle en [AUDITORIA_SEGURIDAD.md](AUDITORIA_SEGURIDAD.md).
