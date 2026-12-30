"""NETSH INTERFACE IP SHOW: the counters of the kernel in the tables of ifmon.dll (loaded by wintools).  A counter that this system
does not keep is not made up: its line says "Not available"."""
import json
import os
import re
import socket
import subprocess
import time

NONE = "Not available"
BAR = "-" * 54
W = out = err = None                                        # set by wintools
C = dict(os.environ, LC_ALL="C")


def ip(*a):
    try:
        return json.loads(subprocess.run(["ip", "-j", *a], capture_output=True, text=True, env=C).stdout or "[]")
    except ValueError:
        return []


def snmp():
    r = {}
    with open("/proc/net/snmp") as f:
        L = [x.split() for x in f]
    for a, b in zip(L[::2], L[1::2]):
        r[a[0][:-1]] = dict(zip(a[1:], b[1:]))
    return r


def table(title, rows, width=36):
    out("\n%s\n%s" % (title, BAR))
    for r in rows:
        out(r if isinstance(r, str) else "%-*s%s" % (width, r[0] + ":", NONE if r[1] is None else r[1]))
    out()


def names():
    """[(Windows name, what W.adapters() says)], index -> name"""
    L = list(W.pick(W.adapters()[0], None))
    return L, {a.get("ifindex"): n for n, a in L}


def ipstats(_v):
    s = snmp()["Ip"]
    g = s.get
    table("MIB-II IP Statistics", [("Forwarding is", "Enabled" if g("Forwarding") == "1" else "Disabled")] + [(t, g(k)) for t, k in (
        ("Default TTL", "DefaultTTL"), ("In Receives", "InReceives"), ("In Header Errors", "InHdrErrors"), ("In Address Errors", "InAddrErrors"),
        ("Datagrams Forwarded", "ForwDatagrams"), ("In Unknown Protocol", "InUnknownProtos"), ("In Discarded", "InDiscards"), ("In Delivered", "InDelivers"),
        ("Out Requests", "OutRequests"), ("Routing Discards", ""), ("Out Discards", "OutDiscards"), ("Out No Routes", "OutNoRoutes"),
        ("Reassembly Timeouts", "ReasmTimeout"), ("Reassembly Required", "ReasmReqds"), ("Reassmebled Ok", "ReasmOKs"), ("Reassmebly Failures", "ReasmFails"),
        ("Fragments Ok", "FragOKs"), ("Fragments Failed", "FragFails"), ("Fragments Created", "FragCreates"))])


def icmp(_v):
    s = snmp()["Icmp"]
    K = (("Messages", "Msgs"), ("Errors", "Errors"), ("Destination Unreachable", "DestUnreachs"), ("Time Exceeded", "TimeExcds"), ("Parameter Problems", "ParmProbs"),
         ("Source Quench", "SrcQuenchs"), ("Redirects", "Redirects"), ("Echo Requests", "Echos"), ("Echo Replies", "EchoReps"), ("Time Stamp Requests", "Timestamps"),
         ("Time Stamp Replies", "TimestampReps"), ("Address Mask Requests", "AddrMasks"), ("Address Mask Replies", "AddrMaskReps"))
    table("MIB-II ICMP Statistics", ["INPUT"] + [(t, s.get("In" + k)) for t, k in K] + ["\nOUTPUT"] + [(t, s.get("Out" + k)) for t, k in K])


def udpstats(_v):
    s = snmp()["Udp"]
    table("MIB-II UDP Statistics", [("In Datagrams", s.get("InDatagrams")), ("In Invalid Port", s.get("NoPorts")), ("In Erroneous Datagrams", s.get("InErrors")),
                                    ("Out Datagrams", s.get("OutDatagrams"))])


def tcpstats(_v):
    s = snmp()["Tcp"]
    table("MIB-II TCP Statistics", [("Timeout Algorithm", {"1": "Other", "2": "Constant Time-out", "3": "MIL-STD-1778", "4": "Van Jacobson's Algorithm"}.get(s.get("RtoAlgorithm"))),
                                    ("Minimum Timeout", s.get("RtoMin")), ("Maximum Timeout", s.get("RtoMax")), ("Maximum Connections", "Dynamic" if s.get("MaxConn") == "-1" else s.get("MaxConn"))]
          + [(t, s.get(k)) for t, k in (("Active Opens", "ActiveOpens"), ("Passive Opens", "PassiveOpens"), ("Attempts Failed", "AttemptFails"), ("Established Resets", "EstabResets"),
                                        ("Currently Established", "CurrEstab"), ("In Segments", "InSegs"), ("Out Segments", "OutSegs"), ("Retransmitted Segments", "RetransSegs"),
                                        ("In Errors", "InErrs"), ("Out Resets", "OutRsts"))])


def interface(v):
    L, _n = names()
    st = {x["ifname"]: x for x in ip("-s", "-s", "link")}
    L = [("Loopback", x) for x in ip("link", "show", "lo")] + L
    want = v.get("index")
    L = [(n, a) for n, a in L if not want or str(a.get("ifindex")) == want]
    if not L:
        err("The system cannot find the file specified.")
        return 1
    out("\nMIB-II Interface Information\n" + BAR)
    for n, a in L:
        i = a["ifname"]
        x = st.get(i, a)
        s = x.get("stats64") or x.get("stats") or {}
        rx, tx = s.get("rx", {}), s.get("tx", {})

        def sysfs(k):
            try:
                with open("/sys/class/net/%s/%s" % (i, k)) as f:
                    return f.read().strip()
            except (OSError, ValueError):
                return None
        speed = sysfs("speed")
        kind = "Loopback" if i == "lo" else "Ethernet" if (sysfs("type") or "") == "1" else "Other"
        many = rx.get("multicast")
        desc = " ".join((W.run(["nmcli", "-g", "GENERAL.VENDOR,GENERAL.PRODUCT", "device", "show", i]) or "").split()) or None if i != "lo" else None
        for t, d in (("Index", x.get("ifindex")), ("User-friendly Name", n), ("GUID Name", None), ("Type", kind), ("MTU", x.get("mtu")),
                     ("Speed", int(speed) * 1000000 if speed and speed.isdigit() else None), ("Physical Address", (x.get("address") or "").upper().replace(":", "-")),
                     ("Admin Status", "Up" if "UP" in x.get("flags", []) else "Down"),
                     ("Operational Status", "Operational" if x.get("operstate") in ("UP", "UNKNOWN") else "Non Operational"), ("Last Change", None),
                     ("In Octets", rx.get("bytes")), ("In Unicast Packets", rx.get("packets", 0) - many if many is not None else rx.get("packets")), ("In Non-unicast Packets", many),
                     ("In Packets Discarded", rx.get("dropped")), ("In Erroneous Packets", rx.get("errors")), ("In Unknown Protocol Packets", rx.get("nohandler")),
                     ("Out Octets", tx.get("bytes")), ("Out Unicast Packets", tx.get("packets")), ("Out Non-unicast Packets", None), ("Out Packets Discarded", tx.get("dropped")),
                     ("Out Erroneous Packets", tx.get("errors")), ("Output Queue Length", x.get("txqlen")), ("Description", desc)):
            if d is not None or t not in ("GUID Name", "Last Change", "Description"):
                out("%-36s%s" % (t + ":", NONE if d is None else d))
        out("\n")
    return 0


def shown(name):
    return "Loopback" if name == "lo" else next((n for n, a in names()[0] if a["ifname"] == name), name)


def ipaddress(v):
    out("\nMIB-II IP Address Entry\nIP Address       Mask             BC Fmt  Reasm Sz  Interface\n---------------  ---------------  ------  --------  -----------------------")
    n = 0
    for x in ip("-4", "addr"):
        for a in x.get("addr_info", []):
            if a.get("family") == "inet" and v.get("index") in (None, a["local"]):
                n += 1
                out("%-15s  %-15s  %6d  %8d  %s" % (a["local"], W.prefix_to_mask(a["prefixlen"]), 1, 65535, shown(x["ifname"])))
    out()
    return 0 if n or not v.get("index") else 1


def ipnet(_v):
    out("\nMIB-II IP Net To Media Entry\nPhysical Address      IP Address       Type             Interface\n--------------------  ---------------  ---------------  -------------")
    for x in ip("-4", "neigh"):
        if x.get("lladdr"):
            out("%-20s  %-15s  %-15s  %s" % (x["lladdr"].upper().replace(":", "-"), x["dst"], "Static" if "PERMANENT" in x.get("state", []) else "Dynamic", shown(x["dev"])))
    out()


def joins(v):
    out("\nInterface Addr   Multicast Group\n---------------  ---------------")
    own = {x["ifname"]: next((a["local"] for a in x.get("addr_info", []) if a.get("family") == "inet"), None) for x in ip("-4", "addr")}
    for x in ip("-4", "maddr"):
        a = own.get(x.get("ifname"))
        for m in x.get("maddr", []):
            if a and m.get("family") == "inet" and v.get("addr") in (None, a):
                out("%-15s  %s" % (a, m["address"]))
    out()


STATES = {1: "Established", 2: "Syn Sent", 3: "Syn Received", 4: "Fin Wait 1", 5: "Fin Wait 2", 6: "Time Wait", 7: "Closed", 8: "Close Wait", 9: "Last Ack", 10: "Listen", 11: "Closing", 12: "Syn Received"}


def sockets(name):
    r = []
    for f in (name, name + "6"):
        try:
            with open("/proc/net/" + f) as h:
                L = h.read().splitlines()[1:]
        except OSError:
            continue
        for l in L:
            w = l.split()
            e = []
            for x in w[1:3]:
                a, _c, p = x.partition(":")
                b = bytes.fromhex(a)
                if len(b) == 16:                             # what also waits for IP version 4
                    if a == "0" * 32:
                        b = bytes(4)
                    elif a.upper().startswith("0000000000000000FFFF0000"):
                        b = b[12:]
                    else:
                        b = None
                e.append((socket.inet_ntoa(b[::-1]) if b else None, int(p, 16)))
            if e[0][0] and e[1][0]:
                r.append((e[0], e[1], int(w[3], 16)))
    return sorted(set(r), key=lambda x: (socket.inet_aton(x[0][0]), x[0][1], x[1]))


def tcpconn(_v):
    out("\nMIB-II TCP Connection Entry\nLocal Address\tLocal Port\tRemote Address\tRemote Port\tState\n" + "-" * 77)
    for a, b, s in sockets("tcp"):
        out("%15s   %6d  %20s   %8d %12s" % (a + b + (STATES.get(s, ""),)))
    out()


def udpconn(_v):
    out("\nMIB-II UDP Listener Entry\n   Local Address               LocalPort\n" + "-" * 49)
    for a in sorted({x[0] for x in sockets("udp")}, key=lambda a: (socket.inet_aton(a[0]), a[1])):
        out("%16s           %10d" % a)
    out()


# command: (what the list says about it, the tags, the function)
SHOW = {"address": ("Displays IP address configurations.", None, None), "config": ("Displays IP address and additional information.", None, None),
        "dns": ("Displays the DNS server addresses.", None, None), "icmp": ("Displays ICMP statistics", ["rr"], icmp),
        "interface": ("Displays IP interface statistics", ["index", "rr"], interface), "ipaddress": ("Displays IP addresses", ["index", "rr"], ipaddress),
        "ipnet": ("Displays IP net-to-media mappings", ["rr"], ipnet), "ipstats": ("Displays IP statistics", ["rr"], ipstats),
        "joins": ("Displays multicast groups joined", ["addr"], joins), "tcpconn": ("Displays TCP connections", ["index", "rr"], tcpconn),
        "tcpstats": ("Displays TCP statistics", ["rr"], tcpstats), "udpconn": ("Displays UDP connections", ["index", "rr"], udpconn),
        "udpstats": ("Displays UDP statistics", ["rr"], udpstats), "wins": ("Displays the WINS server addresses.", None, None)}


def listing():
    out("\nThe following commands are available:\n\nCommands in this context:")
    for k, v in SHOW.items():
        out("show %-9s - %s" % (k, v[0]))


def show(k, v):
    """rr=N: again every N seconds, until Ctrl+C"""
    rr = v.get("rr")
    if rr and not re.fullmatch(r"\d{1,5}", rr):
        err("'%s' is not an acceptable value for 'rr'." % rr)
        return 1
    f = SHOW[k][2]
    r = f(v) or 0
    try:
        while rr and int(rr) and not r:
            time.sleep(int(rr))
            r = f(v) or 0
    except KeyboardInterrupt:
        out()
    return r
