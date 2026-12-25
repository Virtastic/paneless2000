#!/bin/bash
# configure-wine-source.sh - Debian's override_dh_auto_configure for wine 10.0~repack-12ubuntu1 (amd64 + WoW64),
# run as (fake) root in an Ubuntu 26.04 build environment with wine's Build-Depends, source in $1 (default /build/src).
set -e
cd "${1:-/build/src}"
export DEB_BUILD_MAINT_OPTIONS="hardening=+all,-stackprotector optimize=-lto"
export VENDOR="ubuntu 10.0~repack-12ubuntu1" WINE_CPU=x86_64
export WIDL_TIME_OVERRIDE=$(dpkg-parsechangelog -STimestamp)
./tools/make_unicode || echo "MAKE_UNICODE FAILED (only nls/uniscribe data; not needed for the DLLs we rebuild)"
./tools/make_requests
./tools/make_specfiles
(cd dlls/dsound && ./make_fir)
(cd dlls/opengl32 && ./make_opengl)
(cd dlls/winevulkan && ./make_vulkan -x /usr/share/vulkan/registry/vk.xml -X /usr/share/vulkan/registry/video.xml)
ln -sf /usr/share/misc/config.sub tools; ln -sf /usr/share/misc/config.guess tools
sed -n '/image files used to generate icons/,/^ifneq/p' debian/rules | grep 'ln -sf' | sed 's/^\t//' | bash
rm -rf libs/zlib
autoreconf -fi 2>&1 | tail -3 || true
./configure --with-gnutls --without-oss --without-sane --without-netapi --disable-tests --enable-werror \
  --enable-maintainer-mode --libdir=/usr/lib/x86_64-linux-gnu/wine --bindir=/usr/lib/x86_64-linux-gnu/wine \
  --mandir=/usr/share/man --includedir=/usr/include/wine --datarootdir=/usr/share/wine \
  CFLAGS="$(dpkg-buildflags --get CFLAGS)" LDFLAGS="$(dpkg-buildflags --get LDFLAGS)" \
  --enable-archs=x86_64,i386 --with-mingw ZLIB_PE_LIBS=z > ../configure.log 2>&1
echo CONFIGURE-OK
