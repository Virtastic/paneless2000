#!/bin/bash
# c.sh A|B CODE
exec python3 /opt/nmt/drive.py "$1" -c "$2"
