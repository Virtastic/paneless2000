#!/bin/bash
# fork.sh FROM NAME: a new test disk as a copy-on-write copy (btrfs) of another; FROM must be shut down
V=${W:-/var/tmp/paneless-update}/vm; cp --reflink=always "$V/$1.raw" "$V/$2.raw" && cp "$V/$1-vars.fd" "$V/$2-vars.fd"
