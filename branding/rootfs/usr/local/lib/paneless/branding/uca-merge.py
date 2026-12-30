#!/usr/bin/python3
"""uca-merge.py <user uca.xml> - add the PANELESS "Disk Properties" Thunar custom action.
Starts from the user's file, else the system default (XDG config dirs), and never
duplicates the action (matched by unique-id)."""
import os, sys
import xml.etree.ElementTree as ET

UID = "paneless-drive-properties"
dst = sys.argv[1]
src = dst
if not os.path.exists(src):
    dirs = os.environ.get("XDG_CONFIG_DIRS", "/etc/xdg/xdg-xubuntu:/etc/xdg").split(":")
    src = next((os.path.join(d, "Thunar/uca.xml") for d in dirs if os.path.exists(os.path.join(d, "Thunar/uca.xml"))), None)
root = ET.parse(src).getroot() if src else ET.Element("actions")
# Win2K wording for the Xubuntu default actions ("Open Command Window Here" is the
# Windows 2000 PowerToy's name; Explorer's folder menu said "Search...", "Print")
RENAME = {"Open Terminal Here": "Open Command Window Here", "Find in this folder": "Search...",
          "Print file(s)": "Print"}
changed = False
for act in root.findall("action"):
    n = act.find("name")
    if n is not None and n.text in RENAME:
        n.text = RENAME[n.text]
        changed = True
if any((a.findtext("unique-id") or "") == UID for a in root.findall("action")):
    if changed:
        ET.ElementTree(root).write(dst, encoding="UTF-8", xml_declaration=True)
    sys.exit(0)
a = ET.SubElement(root, "action")
for tag, text in (("icon", "drive-harddisk"), ("name", "Disk Properties"), ("submenu", ""), ("unique-id", UID),
                  ("command", "paneless-drive-properties %f"),
                  ("description", "Shows the capacity, used and free space of this disk"),
                  ("range", ""), ("patterns", "/")):
    ET.SubElement(a, tag).text = text
ET.SubElement(a, "directories")
os.makedirs(os.path.dirname(dst), exist_ok=True)
ET.indent(root)
ET.ElementTree(root).write(dst, encoding="UTF-8", xml_declaration=True)
