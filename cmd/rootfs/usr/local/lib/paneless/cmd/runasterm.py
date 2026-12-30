"""The two ends of a RUNAS window.

run TITLE LINE   as the other user, started by su or sudo once it has checked the password. Standard output is a socket to RUNAS.
             Runs LINE in the command interpreter on a terminal of its own and answers "\\0K" (it runs) or "\\0D" (a program with
             a window: another user's programs cannot reach this desktop, and nothing here opens it to them).
show SOCKET      in the new window, as the user who typed RUNAS: gets the other end of that socket and passes keys and text on.

The password is typed into su or sudo itself; neither this file nor RUNAS ever sees it.
"""
import fcntl
import os
import pty
import select
import signal
import socket
import struct
import sys
import termios
import time
import tty

SHELL = '/usr/local/lib/paneless/cmd/cmd-shell'


def run(title, line):
    s = socket.socket(fileno=os.dup(1))
    if os.fork():
        return 0                                        # su and sudo end here, the first window is free again
    os.setsid()
    nul = os.open('/dev/null', os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(nul, fd)
    env = dict(os.environ, TERM='xterm-256color', PANELESS_CMD_TITLE=title)
    if not env.get('DISPLAY'):
        env['PANELESS_RUNAS'] = '1'                       # cmdlang: no programs with a window
    pid, fd = pty.fork()
    if pid == 0:
        try:
            os.chdir(os.path.expanduser('~'))
        except OSError:
            os.chdir('/')
        os.execve(SHELL, [SHELL] + (['/c', line] if line else []), env)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', 25, 80, 0, 0))
    first, code, t = b'', None, time.monotonic()
    while time.monotonic() - t < 1.5 and code is None:   # a program that is refused says so at once
        if select.select([fd], [], [], 0.1)[0]:
            try:
                first += os.read(fd, 65536)
            except OSError:
                pass
        p, st = os.waitpid(pid, os.WNOHANG)
        if p:
            code = os.waitstatus_to_exitcode(st)
        elif not line and first:
            break
    if code == 5 and b'Access is denied.' in first:
        s.sendall(b'\0D')
        return 0
    s.sendall(b'\0K' + first)
    buf = b''
    while True:
        for r in select.select([fd, s], [], [])[0]:
            try:
                data = os.read(fd, 65536) if r is fd else s.recv(65536)
            except OSError:
                data = b''
            if not data:                                # the program has ended, or its window was closed
                s.close()
                os.close(fd)                            # hangs up on the program
                return 0
            if r is fd:
                s.sendall(data)
                continue
            buf += data
            while len(buf) >= 3:
                n = struct.unpack('>H', buf[1:3])[0]
                if len(buf) < 3 + n:
                    break
                kind, body, buf = buf[:1], buf[3:3 + n], buf[3 + n:]
                if kind == b'S':
                    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', *struct.unpack('>HH', body), 0, 0))
                else:
                    while body:
                        body = body[os.write(fd, body):]


def show(path):
    c = socket.socket(socket.AF_UNIX)
    c.connect(path)
    first, fds, _f, _a = socket.recv_fds(c, 1 << 16, 1)
    c.close()
    s = socket.socket(fileno=fds[0])
    old = termios.tcgetattr(0)

    def size(*_a):
        s.sendall(b'S' + struct.pack('>H', 4) + fcntl.ioctl(0, termios.TIOCGWINSZ, b'\0' * 8)[1::-1] + fcntl.ioctl(0, termios.TIOCGWINSZ, b'\0' * 8)[3:1:-1])
    tty.setraw(0)
    try:
        signal.signal(signal.SIGWINCH, size)
        size()
        os.write(1, first[1:])
        while True:
            for r in select.select([0, s], [], [])[0]:
                data = os.read(0, 4096) if r == 0 else s.recv(65536)
                if not data:
                    return 0
                if r == 0:
                    s.sendall(b'D' + struct.pack('>H', len(data)) + data)
                while r is s and data:
                    data = data[os.write(1, data):]
    except OSError:
        return 0
    finally:
        termios.tcsetattr(0, termios.TCSANOW, old)


if __name__ == '__main__':
    sys.exit(run(sys.argv[2], ' '.join(sys.argv[3:])) if sys.argv[1] == 'run' else show(sys.argv[2]))
