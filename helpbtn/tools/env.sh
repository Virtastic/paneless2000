#!/bin/bash
# run a command inside Ubuntu 26.04 userland + extracted build-deps, src at /tmp/src
H=/tmp/paneless-scratch/hb
exec bwrap --overlay-src $H/../tf/full --overlay-src $H/devroot --ro-overlay / --dev /dev --proc /proc --tmpfs /tmp --bind $H/src /tmp/src --bind $H/prefix /tmp/prefix --chdir /tmp/src --setenv PATH /usr/bin:/bin --setenv HOME /tmp --unsetenv XDG_DATA_DIRS "$@"
