# Auditoría de seguridad: rediseño 2026

Fecha: 15/12/2026. Alcance: el repositorio completo (frontend estático, backend opcional y scripts de datos) y el sitio publicado, solo con consultas de lectura (GET/HEAD).
No se hicieron pruebas destructivas ni de denegación de servicio.

> Esto no significa que el sitio sea completamente seguro. Significa que se revisaron los riesgos evidentes para este tipo de aplicación y se corrigieron los encontrados.

## 1. Estado anterior (sitio publicado, versión piloto)

| # | Hallazgo | Riesgo | Estado |
|---|---|---|---|
| A1 | Sin `Content-Security-Policy`: si algún día se colara contenido malicioso, el navegador no tendría una segunda barrera | Medio | **Corregido** con CSP estricta en `index.html` (meta) y en `render.yaml` (cabecera). Falta aplicar la cabecera en Render (ver Pendientes). |
| A2 | Sin protección contra clickjacking (`frame-ancestors` / `X-Frame-Options`) | Bajo-medio | **Corregido** en `render.yaml`. Falta aplicar en Render. |
| A3 | Faltaban `Referrer-Policy` y `Permissions-Policy`: las cabeceras de `render.yaml` no se aplicaban porque el servicio se creó a mano, no como Blueprint | Bajo | **Corregido** en `render.yaml`. La meta `referrer` ya va en el HTML. |
| A4 | Estilos en línea en el HTML, que impedían una CSP sin `unsafe-inline` | Bajo | **Corregido**: se eliminaron todos. |
| A5 | El servidor estático responde 200 a `POST` (comportamiento de Render; no ejecuta nada) | Informativo | No se puede cambiar en un sitio estático de Render. Sin impacto. |

El piloto ya escapaba bien los textos, no tenía secretos ni `.env`, y Render ya agregaba HSTS.

## 2. Pruebas realizadas y resultados

| Prueba | Herramienta | Resultado |
|---|---|---|
| Secretos en el código | `detect-secrets` y búsqueda en todo el historial de Git | 0 hallazgos |
| Archivos `.env` versionados | `git ls-files` | Ninguno |
| Análisis estático (JS, Python, XSS, Node, secretos) | Semgrep (`p/javascript`, `p/python`, `p/secrets`, `p/xss`, `p/nodejs`) | 0 hallazgos en 31 archivos |
| Dependencias del frontend | `npm audit` (Leaflet 1.9.4, markercluster 1.5.3), comparadas byte a byte con npm | 0 vulnerabilidades, archivos idénticos |
| Dependencias de los scripts de Python | `pip-audit` | 0 vulnerabilidades |
| Backend | `node --test`: 11 pruebas (validación, inyección en parámetros, path traversal, SSRF, métodos, CORS, límite por IP, límite hacia la Intendencia, caché, timeout, respuestas grandes o no JSON, errores sin detalles internos, el token nunca sale) | 11/11 OK |
| Cabeceras y exposición de archivos | `tests/pruebas_seguridad.py` (`.env`, `.git`, traversal, scripts y estilos en línea, claves) | Local: 16/16 OK. Producción actual: 11/17 (los 6 fallos son A1–A4) |
| XSS dinámico | Playwright inyecta un lugar malicioso (`<img onerror>`, `<script>`, `javascript:` y `data:` en enlaces) | No se ejecuta, se muestra como texto y no se crean enlaces peligrosos |
| Funcionales | `tests/pruebas_funcionales.py` | 46/46 OK |

## 3. Medidas incorporadas

Están detalladas en [SECURITY.md](SECURITY.md). En resumen:

- Escape de todo dato y validación de URLs y teléfonos.
- CSP sin `unsafe-inline`.
- Fotos alojadas en el propio sitio.
- Backend sin dependencias, con *allowlist* de rutas, validación, límites, caché, *timeouts* y CORS restringido.
- Credenciales solo en variables de entorno.
- El service worker no guarda contenido de terceros.

## 4. Pendientes (requieren tu acción o autorización)

1. **Aplicar las cabeceras en Render**, en Settings → Headers del sitio o sincronizando `render.yaml` como Blueprint. Hasta entonces rige la CSP del `<meta>`, que no cubre `frame-ancestors`. Ver `DESPLIEGUE.md`.
2. **Backend:** está listo y probado, pero no desplegado. Las rutas exactas de la API de la Intendencia se ven solo con sesión iniciada en su portal: hay que completarlas en variables de entorno y probar contra la API real.
3. **Motor de rutas FOSSGIS:** es un servicio comunitario gratuito con política de uso justo. Si el tráfico crece, conviene un motor propio o un proveedor con acuerdo.
4. **Imágenes del mapa (OpenStreetMap):** su política de uso no es para tráfico alto. Si el sitio crece, hay que pasar a un proveedor de mapas con plan.
5. **Nombre:** «Descubrí Montevideo» coincide con el portal oficial de turismo de la Intendencia (descubrimontevideo.uy). Aunque el sitio dice «guía independiente · no oficial», se recomienda otro nombre para que nadie lo confunda con un sitio oficial.
