#!/usr/bin/python3
"""The tray's free-space check with a pretended amount of free space on C: (MB). usage: disktest.py MB"""
import os, sys; sys.path.insert(0, '/usr/local/lib/paneless/popups')
import types, traywatch
from gi.repository import Gtk
mb = int(sys.argv[1]); real = os.statvfs
os.statvfs = lambda p: types.SimpleNamespace(f_bavail=mb * 256, f_frsize=4096) if p == '/' else real(p)
w = traywatch.Watch.__new__(traywatch.Watch); w.tick(); Gtk.main()
