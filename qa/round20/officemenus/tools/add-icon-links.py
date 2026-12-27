#!/usr/bin/env python3
"""add-icon-links.py images_office2000.zip images_office2000_svg.zip: lists' Decrease/Increase Indent use the pictures the toolbar has for them, Edit Comment the one of Insert Comment (three lines in links.txt; no new picture). Can be run again."""
import os, sys, zipfile
for path in sys.argv[1:]:
    e = '.svg' if '_svg' in path else '.png'
    add = [f'cmd/sc_{a}{e} cmd/sc_{b}{e}' for a, b in (('decrementlevel', 'incrementindent'), ('incrementlevel', 'decrementindent'), ('editannotation', 'insertannotation'))]
    with zipfile.ZipFile(path) as zi:
        links = zi.read('links.txt').decode().splitlines(); new = sorted(set(links) | set(add))
        with zipfile.ZipFile(path + '.new', 'w', zipfile.ZIP_DEFLATED) as zo:
            for i in zi.infolist(): zo.writestr(i, '\n'.join(new) + '\n' if i.filename == 'links.txt' else zi.read(i))
    os.replace(path + '.new', path); print(path, len(new) - len(links), 'added')
