#!/bin/bash
# scenario.sh PREFIX : full locked-menu scenario from power-on, screenshots to grubinst/shots/PREFIX-*.png
G=$(dirname "$0"); py=/tmp/paneless-scratch/venv/bin/python; P=$1
q() { $G/q "$@" >/dev/null; }
shot() { $G/s "$P-$1" >/dev/null; }
hammer() { $py -I $G/hammer.py /tmp/paneless-scratch/hh --secs $1 --every 0.15 --shot-every 100 ${2:+--key $2} >/dev/null; }
$py -I $G/hammer.py /tmp/paneless-scratch/hh --reset --secs 25 --every 0.15 --shot-every 100 >/dev/null
shot b1-esc-hammer-25s-from-power-on
q key f8; sleep 2; shot b2-f8-menu
hammer 6; sleep 1; shot b3-f8-menu-after-esc-hammer
q key c; sleep 1; shot b4-f8-c; q key esc; sleep 0.5; q key esc; sleep 3; shot b5-f8-c-denied; q key spc; sleep 2; shot b6-f8-back
q key down; sleep 0.3; q key ret; hammer 12; sleep 1; shot b7-safenet-esc-hammer-during-reload
q key f8; sleep 2; q key end; sleep 0.5; shot b8-f8-return-highlighted; q key ret; sleep 6; shot b9-returned-os-list
hammer 4; sleep 1; shot c1-os-list-esc-again
q key e; sleep 1; shot c2-e; q key esc; sleep 0.5; q key esc; sleep 4; shot c3-e-denied; q key spc; sleep 2; shot c4-back
