#!/usr/bin/python3 -I
"""Group Policy of this computer (gpedit.msc), for the programs that ask by this name; the reader itself is paneless_policy.py.

  policy.py NAME [TITLE]    for scripts: exit code 0, or the message Windows shows and exit code 1
"""
import sys

from paneless_policy import *  # noqa: F401,F403
from paneless_policy import on, refuse

if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if on(sys.argv[1]):
        refuse(sys.argv[1])
        sys.exit(1)
