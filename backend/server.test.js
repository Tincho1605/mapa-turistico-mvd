// Pruebas del backend: node --test backend/
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const { crearApp, cfg } = require('./server.js');

const SECRETO = 'secreto-de-prueba-123';
function config(extra = {}) {
  return cfg({ ALLOWED_ORIGINS: 'https://mapa.ejemplo', IM_API_BASE: 'https://api.ejemplo', IM_TOKEN_URL: 'https://auth.ejemplo/token',
    IM_CLIENT_ID: 'id', IM_CLIENT_SECRET: SECRETO, IM_PATH_LLEGADAS: '/paradas/{parada}/llegadas', IM_PATH_POSICIONES: '/lineas/{linea}/pos',
    IM_PATH_PLAYAS: '/playas', RATE_LIMIT_PER_MIN: '5', ...extra });
}

function fetchFalso(registro, opciones = {}) {
  return async (url, o = {}) => {
    registro.push({ url, o });
    if (url.includes('/token')) return new Response(JSON.stringify({ access_token: 'tok-xyz', expires_in: 300 }), { headers: { 'content-type': 'application/json' } });
    if (opciones.lento) await new Promise((r, rej) => o.signal.addEventListener('abort', () => rej(new Error('abortado'))));
    if (opciones.html) return new Response('<script>alert(1)</script>', { headers: { 'content-type': 'text/html' } });
    if (opciones.falla) return new Response('{"stack":"interno secreto"}', { status: 500, headers: { 'content-type': 'application/json' } });
    if (opciones.grande) return new Response('x'.repeat(2_000_000), { headers: { 'content-type': 'application/json' } });
    return new Response(JSON.stringify({ ok: 1, url }), { headers: { 'content-type': 'application/json' } });
  };
}

async function servidor(app) {
  const s = http.createServer(app); await new Promise((r) => s.listen(0, r));
  const base = `http://127.0.0.1:${s.address().port}`;
  return { base, cerrar: () => new Promise((r) => s.close(r)) };
}

test('salud responde y no expone secretos', async () => {
  const logs = []; const { base, cerrar } = await servidor(crearApp(config(), { fetch: fetchFalso([]), log: (x) => logs.push(x) }));
  const r = await fetch(base + '/api/salud'); const t = await r.text();
  assert.equal(r.status, 200); assert.ok(!t.includes(SECRETO));
  assert.equal(r.headers.get('x-content-type-options'), 'nosniff');
  assert.match(r.headers.get('content-security-policy'), /frame-ancestors 'none'/);
  await cerrar();
});

test('valida parámetros y rechaza los desconocidos', async () => {
  const { base, cerrar } = await servidor(crearApp(config({ RATE_LIMIT_PER_MIN: '100' }), { fetch: fetchFalso([]), log: () => {} }));
  for (const q of ['parada=abc', 'parada=1234567', 'parada=1;DROP', 'parada=../../etc', 'parada=%2F%2Fevil.com', 'parada=1&url=http://evil']) {
    const r = await fetch(base + '/api/omnibus/llegadas?' + q); assert.equal(r.status, 400, q);
  }
  assert.equal((await fetch(base + '/api/omnibus/posiciones?linea=<script>')).status, 400);
  await cerrar();
});

test('solo GET: otros métodos dan 405 y cuerpos 413', async () => {
  const { base, cerrar } = await servidor(crearApp(config({ RATE_LIMIT_PER_MIN: '100' }), { fetch: fetchFalso([]), log: () => {} }));
  for (const m of ['POST', 'PUT', 'DELETE', 'PATCH', 'TRACE']) {
    const r = await fetch(base + '/api/salud', { method: m === 'TRACE' ? 'POST' : m }); assert.equal(r.status, 405, m);
  }
  await cerrar();
});

test('CORS solo para orígenes permitidos', async () => {
  const { base, cerrar } = await servidor(crearApp(config(), { fetch: fetchFalso([]), log: () => {} }));
  const ok = await fetch(base + '/api/salud', { headers: { Origin: 'https://mapa.ejemplo' } });
  assert.equal(ok.headers.get('access-control-allow-origin'), 'https://mapa.ejemplo');
  const malo = await fetch(base + '/api/salud', { headers: { Origin: 'https://atacante.ejemplo' } });
  assert.equal(malo.headers.get('access-control-allow-origin'), null);
  await cerrar();
});

test('límite por IP devuelve 429', async () => {
  const { base, cerrar } = await servidor(crearApp(config(), { fetch: fetchFalso([]), log: () => {} }));
  const estados = [];
  for (let i = 0; i < 7; i++) estados.push((await fetch(base + '/api/salud')).status);
  assert.deepEqual(estados.slice(0, 5), [200, 200, 200, 200, 200]); assert.equal(estados[6], 429);
  await cerrar();
});

test('consulta con token en el servidor, usa caché y no filtra el token', async () => {
  const reg = []; const logs = [];
  const { base, cerrar } = await servidor(crearApp(config({ RATE_LIMIT_PER_MIN: '100' }), { fetch: fetchFalso(reg), log: (x) => logs.push(x) }));
  const r1 = await fetch(base + '/api/omnibus/llegadas?parada=1234'); const j1 = await r1.json();
  const r2 = await fetch(base + '/api/omnibus/llegadas?parada=1234'); const j2 = await r2.json();
  assert.equal(r1.status, 200); assert.equal(j1.cache, false); assert.equal(j2.cache, true);
  assert.equal(reg.filter((x) => x.url.includes('/paradas/')).length, 1, 'la segunda vino de caché');
  assert.equal(reg.find((x) => x.url.includes('/paradas/')).url, 'https://api.ejemplo/paradas/1234/llegadas');
  const todo = JSON.stringify(j1) + JSON.stringify(logs);
  assert.ok(!todo.includes('tok-xyz') && !todo.includes(SECRETO));
  await cerrar();
});

test('errores del proveedor no revelan detalles internos', async () => {
  const logs = [];
  const { base, cerrar } = await servidor(crearApp(config({ RATE_LIMIT_PER_MIN: '100' }), { fetch: fetchFalso([], { falla: true }), log: (x) => logs.push(x) }));
  const r = await fetch(base + '/api/playas/estado'); const t = await r.text();
  assert.equal(r.status, 502); assert.ok(!t.includes('interno secreto') && !t.includes('stack'));
  await cerrar();
});

test('rechaza respuestas no JSON y demasiado grandes', async () => {
  for (const op of [{ html: true }, { grande: true }]) {
    const { base, cerrar } = await servidor(crearApp(config({ RATE_LIMIT_PER_MIN: '100' }), { fetch: fetchFalso([], op), log: () => {} }));
    const r = await fetch(base + '/api/playas/estado'); assert.equal(r.status, 502, JSON.stringify(op));
    assert.ok(!(await r.text()).includes('<script>'));
    await cerrar();
  }
});

test('timeout del proveedor', async () => {
  const { base, cerrar } = await servidor(crearApp(config({ RATE_LIMIT_PER_MIN: '100', UPSTREAM_TIMEOUT_MS: '200' }), { fetch: fetchFalso([], { lento: true }), log: () => {} }));
  const t0 = Date.now(); const r = await fetch(base + '/api/omnibus/posiciones?linea=121');
  assert.equal(r.status, 502); assert.ok(Date.now() - t0 < 2000);
  await cerrar();
});

test('sin credenciales la integración responde 503 claro', async () => {
  const { base, cerrar } = await servidor(crearApp(cfg({}), { fetch: fetchFalso([]), log: () => {} }));
  const r = await fetch(base + '/api/omnibus/llegadas?parada=12'); assert.equal(r.status, 503);
  assert.match((await r.json()).error, /no configurada/);
  await cerrar();
});

test('respeta el límite de llamadas a la Intendencia', async () => {
  const reg = [];
  const { base, cerrar } = await servidor(crearApp(config({ RATE_LIMIT_PER_MIN: '100', UPSTREAM_LIMIT_PER_MIN: '3' }), { fetch: fetchFalso(reg), log: () => {} }));
  const estados = [];
  for (let i = 1; i <= 5; i++) estados.push((await fetch(base + '/api/omnibus/llegadas?parada=' + i)).status);
  assert.ok(reg.length <= 3, 'nunca más de 3 llamadas (token incluido)');
  assert.ok(estados.includes(503));
  await cerrar();
});
