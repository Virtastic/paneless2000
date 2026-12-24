#!/bin/bash
# cyc.sh [LINES] < python : push my files into the test machine, then run the lines there
cd "$(dirname "$0")"; ./push.sh; (cat helpers2x.py; echo 'upd()'; cat) | ./x.sh | tail -${1:-30}
