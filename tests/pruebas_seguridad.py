"""Pruebas de seguridad no destructivas sobre un servidor propio (local o el sitio publicado, solo GET/HEAD).
Uso: python3 tests/pruebas_seguridad.py http://127.0.0.1:8790"""
import sys, urllib.request, urllib.error, re, os, json
BASE = sys.argv[1].rstrip("/")
R = []
def ok(n, c, x=""): c = bool(c); R.append(c); print(("OK   " if c else "FALLA") + " " + n + (" · " + str(x) if x else ""))
def get(path, metodo="GET"):
    req = urllib.request.Request(BASE + path, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()
s, h, body = get("/")
h = {k.lower(): v for k, v in h.items()}
csp = h.get("content-security-policy", "")
ok("Content-Security-Policy sin 'unsafe-inline' ni 'unsafe-eval'", csp and "unsafe-inline" not in csp and "unsafe-eval" not in csp)
ok("CSP frame-ancestors 'none' (anti clickjacking)", "frame-ancestors 'none'" in csp)
ok("X-Content-Type-Options: nosniff", h.get("x-content-type-options") == "nosniff")
ok("Referrer-Policy", "strict-origin" in h.get("referrer-policy", ""))
ok("Permissions-Policy limita sensores (solo geolocalización propia)", "geolocation=(self)" in h.get("permissions-policy", ""))
ok("X-Frame-Options: DENY", h.get("x-frame-options") == "DENY")
if BASE.startswith("https"): ok("Strict-Transport-Security (HTTPS)", "max-age" in h.get("strict-transport-security", ""))
for p in ("/.env", "/.git/config", "/backend/.env", "/../README.md", "/%2e%2e/%2e%2e/etc/passwd", "/data/../../render.yaml"):
    st, _, b = get(p); ok(f"no expone {p}", st in (400, 403, 404) and b"root:" not in b and b"IM_CLIENT" not in b, st)
html = body.decode("utf-8", "ignore")
ok("sin scripts en línea en index.html", not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html))
ok("sin estilos en línea en index.html", "style=" not in html)
ok("sin recursos externos inseguros (http://) en index.html", "http://" not in html.replace("http://www.w3.org", ""))
raiz = os.path.join(os.path.dirname(__file__), "..", "app")
textos = "".join(open(os.path.join(d, f), encoding="utf-8", errors="ignore").read() for d, _, fs in os.walk(raiz) for f in fs if f.endswith((".js", ".html", ".json", ".webmanifest")))
ok("sin claves ni tokens en archivos públicos", not re.search(r"(client_secret|api[_-]?key|access_token|IM_CLIENT_SECRET)\s*[:=]", textos, re.I))
print(f"\nRESULTADO: {sum(R)}/{len(R)} pruebas OK"); sys.exit(0 if all(R) else 1)
