#!/usr/bin/env python3
"""Takes files (HTTP PUT) from the test VMs into /var/tmp/paneless-update/snap. 127.0.0.1:8158 only."""
import http.server, os, re
class H(http.server.BaseHTTPRequestHandler):
    def do_PUT(self):
        n = re.sub(r'[^A-Za-z0-9._-]', '_', os.path.basename(self.path)); left = int(self.headers['Content-Length'])
        with open('/var/tmp/paneless-update/snap/' + n, 'wb') as f:
            while left > 0: b = self.rfile.read(min(left, 1 << 20)); f.write(b); left -= len(b)
        self.send_response(201); self.end_headers()
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('127.0.0.1', 8158), H).serve_forever()
