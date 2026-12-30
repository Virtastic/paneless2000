#!/bin/bash
# prebuilt modules: compiled with the image's own gcc (inside the harness) so they never need a newer glibc
cd /tmp/fd/rootfs/usr/local/lib/paneless/futureapps && O=/tmp/t/so && mkdir -p $O/gio && \
gcc -shared -fPIC -O2 -Wall -o $O/libpaneless-apps3.so paneless-apps3.c -ldl && echo built3
gcc -shared -fPIC -O2 -Wall -o $O/gio/libpanelessapps4.so paneless-apps4.c -ldl && echo built4
