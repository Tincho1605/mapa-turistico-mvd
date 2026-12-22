# Servidor local de pruebas que imita las cabeceras de producción (render.yaml).
import http.server, sys, functools
CAB = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin", "X-Frame-Options": "DENY",
       "Permissions-Policy": "geolocation=(self), camera=(), microphone=(self), payment=(), usb=()",
       "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; font-src 'self'; connect-src 'self' https://routing.openstreetmap.de; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        for k, v in CAB.items(): self.send_header(k, v)
        super().end_headers()
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), functools.partial(H, directory=sys.argv[1])).serve_forever()
