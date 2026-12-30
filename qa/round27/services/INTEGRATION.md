# Services list (round 27)
Changes lie in the source folders already. `services.tsv` has an optional fifth column: `list` = in the Services window and NET START, `eve` = Pixelbook only,
none = View > Show hidden services. Readers must accept 4 or 5 columns (`svcnames.py`, `pkginstall` `polkit_words.py`): ship both together. A new unit of ours needs
a row; without the fifth column it is hidden. The rule is `systemd.shown()` with `svcnames.listed()`; whatever failed is always shown.
`svcnames.SESSION`: three units of the user's own service manager that do a Windows 2000 service's job. Log On As names the user; startup type, Pause and Recovery are grey.
Tests: `tests/` (run as root in a test machine with `asowner`; `list.py` goes to /tmp/lsvc2.py).
