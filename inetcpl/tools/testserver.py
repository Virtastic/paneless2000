#!/usr/bin/python3
"""Local test site for the harness (127.0.0.1:8000); logs request lines and Accept-Language to /tmp/t/http.log."""
import http.server, struct, zlib
def png():
    raw = b''.join(b'\0' + b'\xff\x80\x00' * 64 for _ in range(64))
    c = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    return b'\x89PNG\r\n\x1a\n' + c(b'IHDR', struct.pack('>IIBBBBB', 64, 64, 8, 2, 0, 0, 0)) + c(b'IDAT', zlib.compress(raw)) + c(b'IEND', b'')
PAGE = b'''<!DOCTYPE html><title>Test page %s</title><p>Plain text. <a href="/other">A link that was not visited</a> and <a href="/">this page</a>.
<p><font size=6>Large text</font> <tt>fixed width</tt> <p><img src="/i.png" alt="orange square">
<form action="/f"><input name="who" id="who"> <input type=submit></form>'''
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body, ty = (png(), 'image/png') if self.path == '/i.png' else (PAGE % self.path.encode(), 'text/html; charset=utf-8')
        with open('/tmp/t/http.log', 'a') as f:
            f.write('%s %s lang=%s\n' % (self.request_version, self.path, self.headers.get('Accept-Language')))
        self.send_response(200); self.send_header('Content-Type', ty); self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'max-age=3600'); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('127.0.0.1', 8000), H).serve_forever()
