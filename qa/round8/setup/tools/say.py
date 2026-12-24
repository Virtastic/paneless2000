#!/usr/bin/env python3
"""say.py SOCKET 'python code' : runs it in the wizard of harness.py (z = the wizard, w = its module) and prints what it prints."""
import socket, sys
c = socket.socket(socket.AF_UNIX); c.connect(sys.argv[1]); c.sendall(sys.argv[2].encode()); c.shutdown(1)
print(c.makefile().read(), end="")
