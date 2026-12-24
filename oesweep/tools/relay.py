import socket, sys, threading, os
path, port = sys.argv[1], int(sys.argv[2])
if os.path.exists(path): os.unlink(path)
l = socket.socket(socket.AF_UNIX); l.bind(path); l.listen(5)
def pump(a, b):
    try:
        while (d := a.recv(65536)): b.sendall(d)
    except OSError: pass
    for s in (a, b):
        try: s.shutdown(socket.SHUT_RDWR)
        except OSError: pass
while True:
    c, _ = l.accept(); t = socket.socket()
    try: t.connect(("127.0.0.1", port))
    except OSError: c.close(); continue
    threading.Thread(target=pump, args=(c, t), daemon=True).start(); threading.Thread(target=pump, args=(t, c), daemon=True).start()
