#!/bin/bash
# builds screenshots/compare-*.png (ours | real Win2K) from the crops in $SP
V=$SP/venv/bin/python
sbs() { $V -I "$SEC/tools/sidebyside.py" "$1" "$SEC/refs/$2" "$SEC/screenshots/compare-$3.png" ${4:-} ; }
