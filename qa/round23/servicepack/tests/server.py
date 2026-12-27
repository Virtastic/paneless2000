#!/usr/bin/python3 -I
"""server.py: the test server inside the test machine. https on 443 (updates.test, files.test, api.github.com), a certificate nobody knows on 8443, plain http on 80. Log: /root/sp/requests.log"""
import http.server, json, os, re, ssl, threading, time
K = '/root/sp'; W = K + '/www'; cuts = {}


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        host = self.headers.get('Host', ''); d = self.path.strip('/').split('/'); tls = isinstance(self.connection, ssl.SSLSocket)
        with open(K + '/requests.log', 'a') as f: f.write(json.dumps({'tls': tls, 'host': host, 'path': self.path, 'headers': dict(self.headers)}) + '\n')

        def answer(code, body=b'', **h):
            self.send_response(code); [self.send_header(k, v) for k, v in h.items()]; self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
        if host == 'api.github.com':
            if not os.path.exists(K + '/public'): return answer(404, b'{"message": "Not Found"}')
            a = [{'name': n, 'browser_download_url': 'https://updates.test/github/' + n} for n in sorted(os.listdir(W + '/github'))]
            return answer(200, json.dumps({'tag_name': 'release-21', 'name': 'Virtastic <b>x</b>', 'body': 'Virtastic', 'assets': a}).encode())
        big = self.path.endswith('.deb')
        if d[0] == 'redirect' and host == 'updates.test': return answer(302, Location='https://files.test' + self.path)
        if d[0] == 'tohttp' and big and tls: return answer(302, Location='http://plain.test/newer/' + d[-1])
        p = os.path.normpath(W + '/' + '/'.join(d))
        if not p.startswith(W) or not os.path.isfile(p): return answer(404, b'no')
        b = open(p, 'rb').read(); total = len(b); at = 0; m = re.fullmatch(r'bytes=(\d+)-', self.headers.get('Range', ''))
        if d[0] == 'longer' and big: b += b'x' * 5000000
        if d[0] == 'slowjson': time.sleep(120)
        if m and d[0] != 'norange':
            at = int(m.group(1)); self.send_response(206); self.send_header('Content-Range', 'bytes %d-%d/%d' % (at, total - 1, total)); b = b[at:]
        else: self.send_response(200)
        if d[0] != 'longer': self.send_header('Content-Length', str(len(b)))
        else: self.send_header('Connection', 'close'); self.close_connection = True
        self.end_headers()
        if big and d[0] in ('cut', 'norange', 'cutalways'):        # the line drops in the middle of the file
            n = cuts[d[0]] = cuts.get(d[0], 0) + 1
            if d[0] == 'cutalways': b = b'' if at else b[:total // 4]
            elif d[0] == 'norange' and n % 2 or d[0] == 'cut' and n % 4: b = b[:total // 4]
            self.wfile.write(b); self.wfile.flush(); self.close_connection = True; return
        for i in range(0, len(b), 4000):
            self.wfile.write(b[i:i + 4000])
            if big and d[0] == 'slow': time.sleep(.6)

    def log_message(self, *a): pass


class S(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *a): pass


def serve(port, cert=None):
    s = S(('127.0.0.1', port), H)
    if cert:
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(K + '/%s.pem' % cert, K + '/%s.key' % cert); s.socket = c.wrap_socket(s.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=s.serve_forever).start()


serve(443, 'srv'); serve(8443, 'bad'); serve(80); print('ready', flush=True)
