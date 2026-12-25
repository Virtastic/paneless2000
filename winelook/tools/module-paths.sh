# sourced: paths NAME -> lines "installed path<TAB>build target" for one name of wine-look-files.txt; needs SRC
paths() {
    case $1 in
        wineserver) printf 'wineserver\tserver/wineserver\n'; return ;;
        wow64*.dll) printf 'x86_64-windows/%s\tdlls/%s/x86_64-windows/%s\n' "$1" "${1%.dll}" "$1"; return ;;     # 64-bit only: they run the 32-bit programs
        *.exe16) printf 'i386-windows/%s\tdlls/%s/i386-windows/%s\n' "$1" "$1" "$1"; return ;;      # Windows 3.1's own files: 32-bit only
        *.so) for d in "${1%.so}" "${1%.so}.drv" "${1%.so}.dll" "${1%.so}.sys"; do
                  [ -f "$SRC/dlls/$d/Makefile.in" ] && { printf 'x86_64-unix/%s\tdlls/%s/%s\n' "$1" "$d" "$1"; return; }
              done ;;
        *) b=${1%.dll}; b=${b%.exe}
           for d in "dlls/$b" "dlls/$1" "programs/$b" "programs/$1"; do
               [ -f "$SRC/$d/Makefile.in" ] || continue
               for a in x86_64 i386; do printf '%s-windows/%s\t%s/%s-windows/%s\n' $a "$1" "$d" $a "$1"; done
               return
           done ;;
    esac
    echo "no such module in the source: $1" >&2; return 1
}
