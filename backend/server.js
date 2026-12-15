// Backend mínimo para las APIs de la Intendencia de Montevideo (transporte y playas).
// Sin dependencias externas: solo módulos de Node (>= 20).
// No es un proxy abierto: solo llama a rutas fijas, con parámetros validados.
'use strict';
const http = require('node:http');
const { URL } = require('node:url');

function cfg(env = process.env) {
  const lista = (v) => (v || '').split(',').map((s) => s.trim()).filter(Boolean);
  return {
    port: Number(env.PORT || 8080),
    origenes: lista(env.ALLOWED_ORIGINS),             // ej: https://mapa-turistico-mvd.onrender.com
    trustProxy: env.TRUST_PROXY === '1',              // Render: 1
    apiBase: env.IM_API_BASE || '',                   // ej: https://api.montevideo.gub.uy
    tokenUrl: env.IM_TOKEN_URL || '',                 // URL OAuth2 que figura en la documentación de la IM
    clientId: env.IM_CLIENT_ID || '',
    clientSecret: env.IM_CLIENT_SECRET || '',
    // Rutas de la API: se completan con las de la documentación oficial (requiere iniciar sesión en el portal).
    // {parada}, {linea} se reemplazan por valores ya validados y codificados.
    rutas: {
      llegadas: env.IM_PATH_LLEGADAS || '',           // ej: /ruta/a/paradas/{parada}/proximos
      posiciones: env.IM_PATH_POSICIONES || '',       // ej: /ruta/a/lineas/{linea}/posiciones
      playas: env.IM_PATH_PLAYAS || '',               // ej: /ruta/a/playas
    },
    timeoutMs: Number(env.UPSTREAM_TIMEOUT_MS || 5000),
    maxBytes: Number(env.UPSTREAM_MAX_BYTES || 1_000_000),
    limiteIpPorMin: Number(env.RATE_LIMIT_PER_MIN || 30),
    limiteUpstreamPorMin: Number(env.UPSTREAM_LIMIT_PER_MIN || 9), // la IM permite 10/min
  };
}

const VALIDAR = {
  parada: (v) => /^\d{1,6}$/.test(v),
  linea: (v) => /^[A-Za-z0-9]{1,6}$/.test(v),
};

const TTL = { llegadas: 30_000, posiciones: 15_000, playas: 10 * 60_000 };

function crearApp(c = cfg(), deps = {}) {
  const fetchFn = deps.fetch || globalThis.fetch;
  const ahora = deps.now || Date.now;
  const log = deps.log || ((o) => console.log(JSON.stringify(o)));
  const cache = new Map();           // clave -> {exp, cuerpo}
  const enCurso = new Map();         // clave -> promesa (evita pedidos duplicados)
  const porIp = new Map();           // ip -> {inicio, n}  (solo en memoria, 1 minuto)
  let upstream = { inicio: 0, n: 0 };
  let token = { valor: '', exp: 0 };

  const configurado = (ruta) => Boolean(c.apiBase && c.tokenUrl && c.clientId && c.clientSecret && c.rutas[ruta]);

  function cabeceras(res, origen) {
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('X-Frame-Options', 'DENY');
    res.setHeader('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'");
    res.setHeader('Cache-Control', 'no-store');
    if (origen && c.origenes.includes(origen)) {
      res.setHeader('Access-Control-Allow-Origin', origen);
      res.setHeader('Vary', 'Origin');
    }
  }

  function enviar(res, estado, obj) {
    const cuerpo = JSON.stringify(obj);
    res.statusCode = estado;
    res.setHeader('Content-Type', 'application/json; charset=utf-8');
    res.end(cuerpo);
  }

  function ipDe(req) {
    if (c.trustProxy) {
      const xf = String(req.headers['x-forwarded-for'] || '').split(',')[0].trim();
      if (xf) return xf;
    }
    return req.socket.remoteAddress || '?';
  }

  function limitarIp(ip) {
    const t = ahora(); const r = porIp.get(ip);
    if (!r || t - r.inicio > 60_000) { porIp.set(ip, { inicio: t, n: 1 }); return true; }
    r.n += 1; return r.n <= c.limiteIpPorMin;
  }

  function permitirUpstream() {
    const t = ahora();
    if (t - upstream.inicio > 60_000) upstream = { inicio: t, n: 0 };
    if (upstream.n >= c.limiteUpstreamPorMin) return false;
    upstream.n += 1; return true;
  }

  async function leerLimitado(resp) {
    const largo = Number(resp.headers.get('content-length') || 0);
    if (largo > c.maxBytes) throw new Error('respuesta demasiado grande');
    const texto = await resp.text();
    if (Buffer.byteLength(texto) > c.maxBytes) throw new Error('respuesta demasiado grande');
    return texto;
  }

  async function conTimeout(url, opciones) {
    const ac = new AbortController();
    const t = setTimeout(() => ac.abort(), c.timeoutMs);
    try { return await fetchFn(url, { ...opciones, signal: ac.signal, redirect: 'error' }); }
    finally { clearTimeout(t); }
  }

  async function obtenerToken() {
    if (token.valor && ahora() < token.exp - 30_000) return token.valor;
    if (!permitirUpstream()) throw Object.assign(new Error('limite'), { codigo: 'limite' });
    const cuerpo = new URLSearchParams({ grant_type: 'client_credentials', client_id: c.clientId, client_secret: c.clientSecret });
    const r = await conTimeout(c.tokenUrl, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: cuerpo });
    if (!r.ok) throw new Error('token ' + r.status);
    const j = JSON.parse(await leerLimitado(r));
    if (typeof j.access_token !== 'string') throw new Error('token sin access_token');
    token = { valor: j.access_token, exp: ahora() + Math.min(Number(j.expires_in || 300), 3600) * 1000 };
    return token.valor;
  }

  async function consultar(ruta, params) {
    let path = c.rutas[ruta];
    for (const [k, v] of Object.entries(params)) path = path.split('{' + k + '}').join(encodeURIComponent(v));
    const destino = new URL(path, c.apiBase);
    const base = new URL(c.apiBase);
    if (destino.origin !== base.origin) throw new Error('destino fuera de la API');   // anti-SSRF
    const clave = ruta + ':' + destino.pathname + destino.search;
    const hit = cache.get(clave);
    if (hit && hit.exp > ahora()) return { cuerpo: hit.cuerpo, cache: true };
    if (enCurso.has(clave)) return enCurso.get(clave);
    const p = (async () => {
      const tk = await obtenerToken();
      if (!permitirUpstream()) {
        if (hit) return { cuerpo: hit.cuerpo, cache: true, viejo: true };
        throw Object.assign(new Error('limite'), { codigo: 'limite' });
      }
      const r = await conTimeout(destino.toString(), { headers: { Authorization: 'Bearer ' + tk, Accept: 'application/json' } });
      if (r.status === 401) token = { valor: '', exp: 0 };
      if (!r.ok) throw new Error('upstream ' + r.status);
      if (!/json/i.test(r.headers.get('content-type') || '')) throw new Error('upstream no devolvió JSON');
      const datos = JSON.parse(await leerLimitado(r));
      cache.set(clave, { exp: ahora() + TTL[ruta], cuerpo: datos });
      if (cache.size > 500) cache.delete(cache.keys().next().value);
      return { cuerpo: datos, cache: false };
    })();
    enCurso.set(clave, p);
    try { return await p; } finally { enCurso.delete(clave); }
  }

  const RUTAS = {
    '/api/salud': { ruta: null },
    '/api/omnibus/llegadas': { ruta: 'llegadas', params: ['parada'] },
    '/api/omnibus/posiciones': { ruta: 'posiciones', params: ['linea'] },
    '/api/playas/estado': { ruta: 'playas', params: [] },
  };

  return async function manejar(req, res) {
    const t0 = ahora();
    const origen = req.headers.origin;
    cabeceras(res, origen);
    let estado = 500;
    try {
      if ((req.url || '').length > 512) { estado = 414; return enviar(res, 414, { error: 'URL demasiado larga' }); }
      if (req.method === 'OPTIONS') {
        if (origen && c.origenes.includes(origen)) {
          res.setHeader('Access-Control-Allow-Methods', 'GET'); res.setHeader('Access-Control-Max-Age', '600');
        }
        estado = 204; res.statusCode = 204; return res.end();
      }
      if (req.method !== 'GET' && req.method !== 'HEAD') { estado = 405; res.setHeader('Allow', 'GET, HEAD, OPTIONS'); return enviar(res, 405, { error: 'Método no permitido' }); }
      if (Number(req.headers['content-length'] || 0) > 0) { estado = 413; return enviar(res, 413, { error: 'No se aceptan cuerpos' }); }
      const u = new URL(req.url, 'http://localhost');
      const def = RUTAS[u.pathname];
      if (!def) { estado = 404; return enviar(res, 404, { error: 'No encontrado' }); }
      if (!limitarIp(ipDe(req))) { estado = 429; res.setHeader('Retry-After', '60'); return enviar(res, 429, { error: 'Demasiadas consultas, probá en un minuto' }); }
      if (!def.ruta) { estado = 200; return enviar(res, 200, { ok: true, integraciones: { llegadas: configurado('llegadas'), posiciones: configurado('posiciones'), playas: configurado('playas') } }); }
      const params = {};
      for (const k of [...u.searchParams.keys()]) if (!def.params.includes(k)) { estado = 400; return enviar(res, 400, { error: 'Parámetro no permitido' }); }
      for (const k of def.params) {
        const v = u.searchParams.get(k) || '';
        if (!VALIDAR[k](v)) { estado = 400; return enviar(res, 400, { error: 'Parámetro inválido: ' + k }); }
        params[k] = v;
      }
      if (!configurado(def.ruta)) { estado = 503; return enviar(res, 503, { error: 'Integración no configurada todavía' }); }
      const r = await consultar(def.ruta, params);
      estado = 200;
      return enviar(res, 200, { datos: r.cuerpo, cache: r.cache, fuente: 'Intendencia de Montevideo' });
    } catch (e) {
      estado = e && e.codigo === 'limite' ? 503 : 502;
      // Nunca se devuelve el detalle interno al usuario.
      log({ nivel: 'error', msg: String(e && e.message || e).replace(/Bearer\s+\S+/g, 'Bearer ***') });
      return enviar(res, estado, { error: estado === 503 ? 'Servicio ocupado, probá en un minuto' : 'No se pudo consultar la Intendencia' });
    } finally {
      log({ nivel: 'info', m: req.method, ruta: (req.url || '').split('?')[0].slice(0, 64), estado, ms: ahora() - t0 });
    }
  };
}

if (require.main === module) {
  const c = cfg();
  const srv = http.createServer({ requestTimeout: 10_000, headersTimeout: 5_000, maxHeaderSize: 8192 }, crearApp(c));
  srv.listen(c.port, () => console.log(JSON.stringify({ nivel: 'info', msg: 'backend escuchando', puerto: c.port })));
}

module.exports = { crearApp, cfg };
