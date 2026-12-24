#!/bin/bash
# prebuilt modules: compiled with the image's own gcc (inside the harness) so they never need a newer glibc
cd /tmp/fd/rootfs/usr/local/lib/ment2k/futureapps && O=/tmp/t/so && mkdir -p $O/gio && \
gcc -shared -fPIC -O2 -Wall -o $O/libment2k-apps3.so ment2k-apps3.c -ldl && echo built3
gcc -shared -fPIC -O2 -Wall -o $O/gio/libment2kapps4.so ment2k-apps4.c -ldl && echo built4
