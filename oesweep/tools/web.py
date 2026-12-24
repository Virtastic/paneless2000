#!/usr/bin/env python3
"""Test web server for the Internet Explorer windows: http :80, https :443 (certificate of a made-up test CA). Loopback only."""
import http.server, ssl, sys, threading, base64, time
PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n4 0 obj<</Length 44>>stream\nBT /F1 18 Tf 40 100 Td (Hello from a PDF) Tj ET\nendstream endobj\n5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\ntrailer<</Root 1 0 R>>\n"
PAGES = {
 "/": "<title>Example page</title><h1>Example page</h1><p>Some text to find on this page. <a href=/two>A link</a></p><p>" + "<p>more text</p>" * 40,
 "/two": "<title>Second page</title><h1>Second page</h1>",
 "/login": "<title>Log in</title><form action=/two method=post><input name=u id=u><input type=password name=p id=p><input type=submit id=s></form>",
 "/form": "<title>Form</title><form action=/two method=post><input name=u id=u><input type=submit id=s></form>",
 "/js": "<title>Scripts</title><button id=a onclick=alert('Hello')>alert</button><button id=c onclick=confirm('Really?')>confirm</button><button id=p onclick=prompt('Name?','x')>prompt</button><button id=w onclick=window.open('/two')>popup</button><script>const q=location.search.slice(1);if(q)setTimeout(()=>({pop:()=>window.open('/two'),alert:()=>alert('Hello from the page.'),long:()=>alert('Line of a very long text.\\n'.repeat(200)),confirm:()=>confirm('Do you want to go on?'),prompt:()=>prompt('Your name:','x')})[q](),200)</script>",
 "/unload": "<title>Editor</title><input id=i><script>onbeforeunload=e=>{e.preventDefault();return 'x'}</script>",
 "/perm": "<title>Permissions</title><button id=g onclick=navigator.geolocation.getCurrentPosition(()=>{})>geo</button><button id=n onclick=Notification.requestPermission()>note</button><button id=m onclick=navigator.mediaDevices.getUserMedia({audio:true,video:true})>cam</button><video id=v width=200 height=100 controls></video><input type=file id=f><script>const q=location.search.slice(1);if(q)setTimeout(()=>({geo:()=>navigator.geolocation.getCurrentPosition(()=>{}),note:()=>Notification.requestPermission(),cam:()=>navigator.mediaDevices.getUserMedia({audio:true,video:true})})[q](),200)</script><select id=sel><option>One<option>Two<option>Three</select><input type=date id=d><input type=color id=col>",
}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): print(*a, flush=True)
    def do_POST(self): self.rfile.read(int(self.headers.get("content-length") or 0)); self.do_GET()
    def out(self, code, ctype, body, **h):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        for k, v in h.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/auth":
            if not self.headers.get("authorization"): return self.out(401, "text/html", b"<h1>401</h1>", WWW_Authenticate='Basic realm="Members only"')
        if p == "/file.zip": return self.out(200, "application/zip", b"PK\x05\x06" + b"\0" * 18, Content_Disposition="attachment; filename=file.zip")
        if p == "/setup.exe": return self.out(200, "application/octet-stream", b"MZ" + b"\0" * 5000, Content_Disposition="attachment; filename=setup.exe")
        if p == "/slow.zip":
            self.send_response(200); self.send_header("Content-Type", "application/zip"); self.send_header("Content-Length", "50000000"); self.send_header("Content-Disposition", "attachment; filename=slow.zip"); self.end_headers()
            try:
                for i in range(500): self.wfile.write(b"\0" * 100000); time.sleep(0.3)
            except OSError: pass
            return
        if p == "/doc.pdf": return self.out(200, "application/pdf", PDF)
        if p == "/redir": return self.out(302, "text/html", b"", Location="/redir")
        if p in PAGES: return self.out(200, "text/html; charset=utf-8", ("<!doctype html>" + PAGES[p]).encode())
        self.out(404, "text/html", b"<title>404</title><h1>Not Found</h1>")
class S(http.server.ThreadingHTTPServer): daemon_threads = True
s = S(("127.0.0.1", 443), H); c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); c.load_cert_chain(sys.argv[1] + "/server.pem"); s.socket = c.wrap_socket(s.socket, server_side=True)
threading.Thread(target=s.serve_forever, daemon=True).start()
S(("127.0.0.1", 80), H).serve_forever()
