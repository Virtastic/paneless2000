"""NetMeeting's own files: settings, call log, SpeedDials, the certificate for secure calls, the Remote Desktop Sharing password.

Everything lies in ~/.config/paneless/netmeeting, readable by its owner only."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import unicodedata

DEFAULTS = {"first": "", "last": "", "email": "", "location": "", "comments": "", "speed": 2, "server": "Microsoft Internet Directory", "logon": False, "unlisted": True,
            "background": False, "tray": False, "secure_in": False, "secure_out": False,
            "duplex": True, "agc": True, "automix": True, "lowlat": True, "silence_auto": True, "silence": 20, "mic": "", "spk": "", "codec_manual": False, "codec": "opus",
            "micvol": 100, "spkvol": 100, "send_video": False, "recv_video": True, "size": 1, "quality": 50, "camera": "", "mirror": True,
            "gateway_on": False, "gateway": "", "status": True, "compact": False, "dialpad": False, "dataonly": False, "ontop": False, "pip": False, "zoom": 1, "history": [],
            "rdslock": True, "folder": "", "tuned": False, "ready": False, "dismissed": [], "chat": {}, "meeting": {}, "pos": None}
SPEEDS = (14, 28, 128, 1500)                                          # kbit/s behind the four choices of "Specify the speed of your connection"


def folder(*p):
    d = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "paneless", "netmeeting", *p)
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def write(path, data):
    """whole or not at all, and for the owner only"""
    tmp = "%s.%s.new" % (path, secrets.token_hex(4))
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def clean(t, n=64, lines=False):
    """Text from the other side: no control, direction or invisible characters, not longer than n."""
    t = str(t)[:n * 4]
    out = "".join(c if lines and c in "\n\t" or unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") else " " for c in t.replace("\r\n", "\n"))
    return (out if lines else re.sub(r"\s+", " ", out).strip())[:n]


def file_name(t):
    """A name for a received file: never a path, never hidden, never longer than the file system takes."""
    t = clean(re.split(r"[/\\]", str(t))[-1], 200)
    t = re.sub(r'[<>:"|?*]', "_", t).strip(" .")
    while len(t.encode()) > 200:
        t = t[:-1]
    return t or "File"


class Settings(dict):
    def __init__(self):
        super().__init__(json.loads(json.dumps(DEFAULTS)))
        self.path = os.path.join(folder(), "settings.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                got = json.load(f)
            self.update({k: v for k, v in got.items() if k in DEFAULTS and (DEFAULTS[k] is None or v is None or type(v) in (type(DEFAULTS[k]), int, float) and isinstance(v, type(DEFAULTS[k])))})
        except (OSError, ValueError, AttributeError):
            pass

    def save(self):
        write(self.path, json.dumps(self, ensure_ascii=False, indent=1).encode())

    @property
    def name(self):
        return ("%s %s" % (self["first"], self["last"])).strip()

    def received(self):
        return self["folder"] or os.path.join(os.path.expanduser("~"), "NetMeeting Received Files")

    def me(self):
        return {"name": self.name, "email": self["email"], "location": self["location"], "comments": self["comments"]}


# ---------------------------------------------------------------- call log ("History" in Find Someone)
MISSED = (1403, 1404)                                                   # calls that came to nothing: refused, or nobody answered


class Log:
    """200 calls, but at most 50 that came to nothing, and the same caller only once an hour: who calls all the time pushes nothing of ours out. The file is
    written at once, and then at most every five seconds. later(seconds, function): the timer of the window"""

    def __init__(self, later=None):
        self.path, self.later = os.path.join(folder(), "calls.json"), later
        self.rows, self.seen, self.last, self.waits = [], None, 0, False
        self.load()

    def load(self):
        """also when the other program (Remote Desktop Sharing or NetMeeting) has written meanwhile"""
        try:
            st = os.stat(self.path)
            if (st.st_mtime_ns, st.st_ino) != self.seen:
                with open(self.path, encoding="utf-8") as f:
                    self.rows = [r for r in json.load(f) if isinstance(r, dict) and {"name", "address", "what", "when"} <= r.keys()][:200]
                self.seen = (st.st_mtime_ns, st.st_ino)
        except (OSError, ValueError, TypeError):
            pass

    def add(self, name, address, what, info=None):
        if not self.waits:
            self.load()
        now, name, address = int(time.time()), clean(name), clean(address, 128)
        r = dict(info or {}, name=name, address=address, what=what, when=now)
        if what in MISSED:
            old = next((x for x in self.rows if x["what"] == what and x["address"] == address and 0 <= now - x["when"] < 3600), None)
            if old:
                r["n"] = old.get("n", 1) + 1
                self.rows.remove(old)
        self.rows.insert(0, r)
        for x in [x for x in self.rows if x["what"] in MISSED][50:]:
            self.rows.remove(x)
        del self.rows[200:]
        self.save()

    def remove(self, row):
        self.rows = [r for r in self.rows if r is not row]
        self.save()

    def save(self):
        if self.waits:
            return
        if self.later and time.monotonic() - self.last < 5 and self.last:
            self.waits = True
            return self.later(5, self.flush)
        self.waits = True
        self.flush()

    def flush(self):
        if self.waits:
            self.waits, self.last = False, time.monotonic()
            write(self.path, json.dumps(self.rows, ensure_ascii=False).encode())
            st = os.stat(self.path)
            self.seen = (st.st_mtime_ns, st.st_ino)


class Hosts:
    """Computers where Remote Desktop Sharing has let us in: address -> [number of the certificate, ticket]"""

    def __init__(self):
        self.path = os.path.join(folder(), "hosts.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.rows = {str(k): [str(v), ""] if isinstance(v, str) else [str(v[0]), str(v[1])] for k, v in json.load(f).items()}
        except (OSError, ValueError, AttributeError, IndexError, TypeError, KeyError):
            self.rows = {}

    def number(self, ip):
        return self.rows.get(ip, ("", ""))[0]

    def tickets(self):
        return {p: t for p, t in self.rows.values() if t}

    def keep(self, ip, print_, ticket=None):
        now = [print_, self.tickets().get(print_, "") if ticket is None else ticket]
        if self.rows.get(ip) != now:
            self.rows[ip] = now
            write(self.path, json.dumps(self.rows).encode())


# ---------------------------------------------------------------- SpeedDials: .cnf files, as conf.exe keeps them
def write_cnf(path, name, address):
    write(path, ("[ConferenceShortcut]\r\nVersion=1\r\nName=%s\r\nAddress=%s\r\nTransport=TCPIP\r\nCallFlags=0\r\n" % (clean(name), clean(address, 128))).encode())


def read_cnf(path):
    """{'name', 'address'} or None"""
    try:
        if os.path.getsize(path) > 8192:
            return None
        with open(path, encoding="utf-8", errors="replace") as f:
            kv = dict(m for m in re.findall(r"(?m)^(\w+)=(.*?)\r?$", f.read()))
    except OSError:
        return None
    a = clean(kv.get("Address", ""), 128)
    return {"name": clean(kv.get("Name", "")) or a, "address": a, "path": path} if a else None


def speed_dials():
    d = folder("SpeedDial")
    return sorted((s for s in (read_cnf(os.path.join(d, n)) for n in os.listdir(d) if n.lower().endswith(".cnf")) if s), key=lambda s: s["name"].lower())


def add_speed_dial(name, address, where=None):
    d = where or folder("SpeedDial")
    base = file_name(name)
    n, p = 1, os.path.join(d, base + ".cnf")
    while os.path.exists(p) and (read_cnf(p) or {}).get("address") != address:
        n += 1
        p = os.path.join(d, "%s (%d).cnf" % (base, n))
    write_cnf(p, name, address)
    return p


# ---------------------------------------------------------------- the certificate of secure calls ("privacy only": it encrypts and proves nobody's name)
def certificate(name="NetMeeting"):
    """(file with certificate and key, SHA-256 of the certificate). Made at the first start, on this computer."""
    path = os.path.join(folder(), "privacy.pem")
    try:
        with open(path, "rb") as f:
            pem = f.read()
        return path, pem_print(pem)
    except (OSError, ValueError):
        pass
    import datetime
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    key = ec.generate_private_key(ec.SECP256R1())
    who = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "NetMeeting")])
    now = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)
    cert = (x509.CertificateBuilder().subject_name(who).issuer_name(who).public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now).not_valid_after(now + datetime.timedelta(days=7300)).sign(key, hashes.SHA256()))
    write(path, cert.public_bytes(serialization.Encoding.PEM) + key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return path, hashlib.sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()


def pem_print(pem):
    m = re.search(rb"-----BEGIN CERTIFICATE-----(.+?)-----END CERTIFICATE-----", pem, re.S)
    if not m or b"PRIVATE KEY" not in pem:
        raise ValueError
    return hashlib.sha256(base64.b64decode(m[1])).hexdigest()


def number(print_):
    """the short form two people can read to each other: 80 bits"""
    return " ".join(print_[i:i + 4].upper() for i in range(0, 20, 4)) if print_ else ""


# ---------------------------------------------------------------- passwords: only a slow hash is kept, and the password itself never travels
def _slow(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=1 << 15, r=8, p=1, maxmem=1 << 26, dklen=32)


def make_verifier(password):
    salt = secrets.token_bytes(16)
    return {"salt": salt.hex(), "key": _slow(password, salt).hex()}


def proof(password, salt, nonce, bind):
    """What the caller sends: it is good for one question (nonce) and one certificate (bind) only."""
    return hmac.new(_slow(password, bytes.fromhex(salt)), ("%s|%s" % (nonce, bind)).encode(), "sha256").hexdigest()


def proven(verifier, nonce, bind, got):
    return hmac.compare_digest(hmac.new(bytes.fromhex(verifier["key"]), ("%s|%s" % (nonce, bind)).encode(), "sha256").hexdigest(), str(got))


def rds():
    """{'on', 'salt', 'key', 'lock', 'tickets'} of Remote Desktop Sharing; off and without a password until the wizard was run"""
    try:
        with open(os.path.join(folder(), "rds.json"), encoding="utf-8") as f:
            d = json.load(f)
        bytes.fromhex(d["salt"]), bytes.fromhex(d["key"])
        return d
    except (OSError, ValueError, KeyError, TypeError):
        return {"on": False}


def new_ticket():
    """for somebody who has just shown that he knows the password (see net.check_password). Only its hash is kept here, of the last 20"""
    t, d = secrets.token_hex(16), rds()
    save_rds(dict(d, tickets=([str(x) for x in d.get("tickets") or []] + [hashlib.sha256(t.encode()).hexdigest()])[-20:]))
    return t


def save_rds(d):
    write(os.path.join(folder(), "rds.json"), json.dumps(d).encode())
