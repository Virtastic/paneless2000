#!/bin/bash
# test helper: t.sh NAME 'lib.sh commands'   (runs them in bash; shots land in sf/NAME-*.png)
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"; eval "$1"
