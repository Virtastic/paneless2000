#!/bin/bash
# prebuilt modules: compiled with the image's own gcc (inside the harness) so they never need a newer glibc
cd /tmp/fd/rootfs/usr/local/lib/ment2k/linuxapps && O=/tmp/t/so && mkdir -p $O && \
gcc -shared -fPIC -O2 -Wall -o $O/libment2k-gtk4app.so ment2k-gtk4app.c -ldl && echo built4
[ -f ment2k-gtk3app.c ] && gcc -shared -fPIC -O2 -Wall -o $O/libment2k-gtk3app.so ment2k-gtk3app.c -ldl && echo built3
