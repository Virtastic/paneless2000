#!/bin/bash
# prebuilt modules: compiled with the image's own gcc (inside the harness) so they never need a newer glibc
cd /tmp/fd/rootfs/usr/local/lib/paneless/linuxapps && O=/tmp/t/so && mkdir -p $O && \
gcc -shared -fPIC -O2 -Wall -o $O/libpaneless-gtk4app.so paneless-gtk4app.c -ldl && echo built4
[ -f paneless-gtk3app.c ] && gcc -shared -fPIC -O2 -Wall -o $O/libpaneless-gtk3app.so paneless-gtk3app.c -ldl && echo built3
