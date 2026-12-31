#!/usr/bin/env python3
"""make-dates.py: the small pictures of the month calendar (skin/cal-*.svg), read off the real control: Windows 2000's own comctl32.dll, drawn at 1x
(qa/round28/web/win2k-datetime.png). Writes into both copies (oesweep/rootfs and rootfs)."""
import os
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ART = {
 "today": """
RRRRRRRRRRRRRRRR...........
RRRRRRRRRRRRRRRRRRRRR......
..............RRRRRRRRR....
.......RRRRRR......RRRRRR..
...RRRRRRRRRR........RRRRR.
..RRRRRRR..............RRR.
RRRRR...................RRR
RRRR....................RRR
RRR.....................RRR
RRRR...................RRRR
.RRRRRRR...........RRRRRRR.
..RRRRRRRRRRRRRRRRRRRRRRR..
......RRRRRRRRRRRRRRR......""",
 "day": """
.RRRRRRRRRRRRRRRR............
.RRRRRRRRRRRRRRRRRRRRR.......
...............RRRRRRRRR.....
........RRRRRR......RRRRRR...
....RRRRRRRRRR........RRRRRR.
..RRRRRRRR..............RRRR.
.RRRRR....................RR.
RRRR.......................RR
RRR........................RR
RR.........................RR
RRR.......................RRR
RRRRR...................RRRRR
.RRRRRRRR...........RRRRRRRR.
...RRRRRRRRRRRRRRRRRRRRRRR...
.......RRRRRRRRRRRRRRR.......""",
 "sel": """
........NNNNNNNNNN........
....NNNNNNNNNNNNNNNNNN....
..NNNNNNNNNNNNNNNNNNNNNN..
.NNNNNNNNNNNNNNNNNNNNNNNN.
NNNNNNNNNNNNNNNNNNNNNNNNNN
NNNNNNNNNNNNNNNNNNNNNNNNNN
NNNNNNNNNNNNNNNNNNNNNNNNNN
NNNNNNNNNNNNNNNNNNNNNNNNNN
.NNNNNNNNNNNNNNNNNNNNNNNN.
..NNNNNNNNNNNNNNNNNNNNNN..
....NNNNNNNNNNNNNNNNNN....
........NNNNNNNNNN........""",
 "prev": "\n...#\n..##\n.###\n####\n.###\n..##\n...#", "next": "\n#...\n##..\n###.\n####\n###.\n##..\n#...",
 "up": "\n..#..\n.###.\n#####", "down": "\n#####\n.###.\n..#..",
}
COLOR = {"R": "#ff0000", "N": "#0a246a", "#": "#000000"}
for name, art in ART.items():
    rows = art.strip("\n").split("\n"); w = max(map(len, rows)); by = {}
    for y, r in enumerate(rows):
        x = 0
        while x < len(r):
            n = 1
            while x + n < len(r) and r[x + n] == r[x]: n += 1
            if r[x] != ".": by.setdefault(COLOR[r[x]], []).append(f"M{x} {y}h{n}v1h-{n}z")
            x += n
    s = f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{len(rows)}" shape-rendering="crispEdges">' + "".join(f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in by.items()) + "</svg>\n"
    for root in ("/oesweep/rootfs", "/rootfs"): open(P + root + f"/usr/share/paneless/ie5/skin/cal-{name}.svg", "w").write(s)
