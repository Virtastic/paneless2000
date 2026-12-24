# tiny upload receiver on 127.0.0.1: PUT /NAME.tgz -> DIR/NAME/*.ppm   (python3 recv.py DIR PORT)
import sys, os, io, tarfile, shutil
from http.server import HTTPServer, BaseHTTPRequestHandler
D = sys.argv[1]
class H(BaseHTTPRequestHandler):
    def do_PUT(s):
        n = os.path.basename(s.path); b = b""
        if s.headers.get("Transfer-Encoding") == "chunked":
            while True:
                k = int(s.rfile.readline().strip() or b"0", 16)
                if not k: s.rfile.readline(); break
                b += s.rfile.read(k); s.rfile.readline()
        else: b = s.rfile.read(int(s.headers["Content-Length"]))
        s.send_response(201); s.end_headers()
        if n.endswith(".tgz"):
            o = D + "/" + n[:-4]; shutil.rmtree(o, 1); os.makedirs(o); tarfile.open(fileobj=io.BytesIO(b)).extractall(o, filter="data")
        else: open(D + "/" + n, "wb").write(b)
    def log_message(s, *a): pass
HTTPServer(("127.0.0.1", int(sys.argv[2])), H).serve_forever()
