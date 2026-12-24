#!/usr/bin/env python3
"""Windows 2000 time zone list (hivesft.inf from the Win2K SP4 CD, see ../refs/SOURCES.md) ->
timezones.tsv: offset_min, registry key, Display, Std name, MapID, IANA zone (CLDR windowsZones, 001 territory).
usage: <python with Pillow> -I build_timezones.py hivesft.inf timedate_BITMAP_50.bmp out.tsv
mapx = centroid column of the zone's MapID palette entries in the world map (timedate.cpl centres it)."""
import re, sys
from PIL import Image
IANA = {
 'Dateline Standard Time': 'Etc/GMT+12', 'Samoa Standard Time': 'Pacific/Pago_Pago', 'Hawaiian Standard Time': 'Pacific/Honolulu',
 'Alaskan Standard Time': 'America/Anchorage', 'Pacific Standard Time': 'America/Los_Angeles', 'Mountain Standard Time': 'America/Denver',
 'US Mountain Standard Time': 'America/Phoenix', 'Central Standard Time': 'America/Chicago', 'Mexico Standard Time': 'America/Mexico_City',
 'Canada Central Standard Time': 'America/Regina', 'Central America Standard Time': 'America/Guatemala',
 'Eastern Standard Time': 'America/New_York', 'US Eastern Standard Time': 'America/Indiana/Indianapolis', 'SA Pacific Standard Time': 'America/Bogota',
 'Atlantic Standard Time': 'America/Halifax', 'SA Western Standard Time': 'America/La_Paz', 'Pacific SA Standard Time': 'America/Santiago',
 'Newfoundland Standard Time': 'America/St_Johns', 'E. South America Standard Time': 'America/Sao_Paulo', 'SA Eastern Standard Time': 'America/Cayenne',
 'Greenland Standard Time': 'America/Nuuk', 'Mid-Atlantic Standard Time': 'Etc/GMT+2', 'Azores Standard Time': 'Atlantic/Azores',
 'Cape Verde Standard Time': 'Atlantic/Cape_Verde', 'GMT Standard Time': 'Europe/London', 'Greenwich Standard Time': 'Atlantic/Reykjavik',
 'W. Europe Standard Time': 'Europe/Berlin', 'Central Europe Standard Time': 'Europe/Budapest', 'Romance Standard Time': 'Europe/Paris',
 'Central European Standard Time': 'Europe/Warsaw', 'W. Central Africa Standard Time': 'Africa/Lagos', 'GTB Standard Time': 'Europe/Athens',
 'E. Europe Standard Time': 'Europe/Bucharest', 'Egypt Standard Time': 'Africa/Cairo', 'South Africa Standard Time': 'Africa/Johannesburg',
 'FLE Standard Time': 'Europe/Helsinki', 'Israel Standard Time': 'Asia/Jerusalem', 'Arabic Standard Time': 'Asia/Baghdad',
 'Arab Standard Time': 'Asia/Riyadh', 'Russian Standard Time': 'Europe/Moscow', 'E. Africa Standard Time': 'Africa/Nairobi',
 'Iran Standard Time': 'Asia/Tehran', 'Arabian Standard Time': 'Asia/Dubai', 'Caucasus Standard Time': 'Asia/Yerevan',
 'Afghanistan Standard Time': 'Asia/Kabul', 'Ekaterinburg Standard Time': 'Asia/Yekaterinburg', 'West Asia Standard Time': 'Asia/Tashkent',
 'India Standard Time': 'Asia/Kolkata', 'Nepal Standard Time': 'Asia/Kathmandu', 'N. Central Asia Standard Time': 'Asia/Novosibirsk',
 'Central Asia Standard Time': 'Asia/Almaty', 'Sri Lanka Standard Time': 'Asia/Colombo', 'Myanmar Standard Time': 'Asia/Yangon',
 'SE Asia Standard Time': 'Asia/Bangkok', 'North Asia Standard Time': 'Asia/Krasnoyarsk', 'China Standard Time': 'Asia/Shanghai',
 'North Asia East Standard Time': 'Asia/Irkutsk', 'Singapore Standard Time': 'Asia/Singapore', 'W. Australia Standard Time': 'Australia/Perth',
 'Taipei Standard Time': 'Asia/Taipei', 'Tokyo Standard Time': 'Asia/Tokyo', 'Korea Standard Time': 'Asia/Seoul',
 'Yakutsk Standard Time': 'Asia/Yakutsk', 'Cen. Australia Standard Time': 'Australia/Adelaide', 'AUS Central Standard Time': 'Australia/Darwin',
 'E. Australia Standard Time': 'Australia/Brisbane', 'AUS Eastern Standard Time': 'Australia/Sydney', 'West Pacific Standard Time': 'Pacific/Port_Moresby',
 'Tasmania Standard Time': 'Australia/Hobart', 'Vladivostok Standard Time': 'Asia/Vladivostok', 'Central Pacific Standard Time': 'Pacific/Guadalcanal',
 'New Zealand Standard Time': 'Pacific/Auckland', 'Fiji Standard Time': 'Pacific/Fiji', 'Tonga Standard Time': 'Pacific/Tongatapu',
}
t = open(sys.argv[1], encoding='latin-1').read()
strs = dict(re.findall(r'^(\w+)\s*=\s*"(.*)"', t, re.M))
z = {}
for k, v, val in re.findall(r'Time Zones\\([^"]+)","(Display|Std|MapID)",0x\w+,(.*)', t):
    val = val.strip().strip('"')
    if val.startswith('%'):
        val = strs.get(val.strip('%'), val)
    z.setdefault(k, {})[v] = val
rows = []
for k, d in z.items():
    disp = d['Display']
    m = re.match(r'\(GMT(?:([+-])(\d\d):(\d\d))?\)', disp)
    off = 0 if not m.group(1) else (1 if m.group(1) == '+' else -1) * (int(m.group(2)) * 60 + int(m.group(3)))
    rows.append((off, disp, k, d.get('Std', k), d.get('MapID', '-1,-1'), IANA[k]))
rows.sort(key=lambda r: (r[0], r[1]))
bm = Image.open(sys.argv[2]); BW, BH = bm.size; px = bm.load()
cols = {}
for y in range(BH):
    for x in range(BW):
        cols.setdefault(px[x, y], []).append(x)
with open(sys.argv[3], 'w') as f:
    f.write('# offset_min\tkey\tdisplay\tstd\tmapid\tiana\tmapx  (Windows 2000 SP4 hivesft.inf + CLDR windowsZones)\n')
    for off, disp, k, std, mid, iana in rows:
        xs = [x for i in mid.split(',') if int(i) >= 0 for x in cols.get(int(i), [])]
        import math
        if xs:   # circular mean: zones can wrap around the map edge (date line)
            a = [2 * math.pi * x / BW for x in xs]
            c = (math.atan2(sum(map(math.sin, a)), sum(map(math.cos, a))) * BW / (2 * math.pi)) % BW
            rel = [((x - c + BW / 2) % BW) - BW / 2 for x in xs]       # unwrap around the mean
            mapx = round((c + (min(rel) + max(rel)) / 2) % BW, 1)       # middle of the zone's extent
        else:
            mapx = -1
        f.write('%d\t%s\t%s\t%s\t%s\t%s\t%s\n' % (off, k, disp, std, mid, iana, mapx))
print(len(rows))
