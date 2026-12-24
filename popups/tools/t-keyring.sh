#!/bin/bash
# new keyring, unlock, wrong password, SSH key: t-keyring.sh [scale] OUTDIR
cd "$(dirname "$0")"; sc=$1; o=$2; ./cycle.sh $sc >/dev/null; k() { ./run.sh x xdotool "$@"; }
./run.sh bg 'exec python3 /tmp/k/keyring.py new'>/dev/null; sleep 4; ./run.sh shot $o/keyring-new.png; k type x; k key Tab; k type x; k key Return; sleep 2
O=$(./run.sh bg 'exec python3 /tmp/k/keyring.py unlock'); sleep 3; ./run.sh shot $o/keyring-unlock.png; k type y; k key Return; sleep 2; ./run.sh shot $o/keyring-wrong.png; k type x; k key Return; sleep 1; tail -n1 $O
O=$(./run.sh bg 'exec bash /tmp/k/ssh.sh'); sleep 4; ./run.sh shot $o/sshkey.png; k type secret; k key Return; sleep 2; tail -n1 $O
