cd /build/tst; for d in user32 shell32 kernel32 ntdll winmm gdi32 shlwapi; do sed -i "/generated\.c/d" dlls/$d/tests/Makefile.in; done; export WINE_CPU=x86_64; rm -rf /root/wt; mkdir -p /root/wt/64 /root/wt/32
for d in user32 shell32 kernel32 ntdll winmm gdi32 shlwapi; do grep -q "dlls/$d/tests)" configure.ac || sed -i "s,^WINE_CONFIG_MAKEFILE(dlls/$d)\$,&\nWINE_CONFIG_MAKEFILE(dlls/$d/tests)," configure.ac; done; grep -c "/tests)" configure.ac; autoreconf -f > /root/ar.log 2>&1; ./configure --with-gnutls --without-oss --without-sane --without-netapi --enable-tests --enable-archs=x86_64,i386 --with-mingw ZLIB_PE_LIBS=z CFLAGS="-O2" CROSSCFLAGS="-O2" LDFLAGS="" CROSSLDFLAGS="" > /root/tstconf.log 2>&1; echo conf $?
L=""; for d in user32 comdlg32 shell32 kernel32 ntdll riched20 msvcrt ucrtbase winmm wbemprox advapi32 gdi32 shlwapi comctl32; do L="$L dlls/$d/tests/x86_64-windows/${d}_test.exe"; done
for d in cmd conhost regedit reg explorer; do L="$L programs/$d/tests/x86_64-windows/$d.exe_test.exe"; done
for d in user32 comdlg32 shell32 kernel32; do L="$L dlls/$d/tests/i386-windows/${d}_test.exe"; done
make -k -j4 $L > /root/t3.out 2>&1; echo make $?
for f in $L; do [ -f $f ] || { echo missing $f; continue; }; case $f in *x86_64*) cp $f /root/wt/64/;; *) cp $f /root/wt/32/;; esac; done
tar -C /root -czf /root/wt.tgz wt; ls -la /root/wt.tgz; curl -s -T /root/wt.tgz http://10.0.2.2:8161/wt.tgz; echo T3DONE
