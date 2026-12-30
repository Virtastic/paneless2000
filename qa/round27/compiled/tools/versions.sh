c() { dpkg --compare-versions "$1" "$2" "$3" && echo "ok   $1 $2 $3" || echo "FAIL $1 $2 $3"; }
c 1.26.2-4.1build1+paneless15 gt 1.26.2-4.1build1+ment2k15; for v in 1.26.2-4.1ubuntu0.1 1.26.2-4.1build2 1.26.2-4.1ubuntu1 1.26.2-4.1build1.1 1.26.2-4.2; do c 1.26.2-4.1build1+paneless15 lt $v; done
c 4.20.7-1build1+paneless6 gt 4.20.7-1build1+ment2k6; for v in 4.20.7-1ubuntu0.1 4.20.7-1build1.1 4.20.7-1build2; do c 4.20.7-1build1+paneless6 lt $v; done
c 4.20.1-1ubuntu2+paneless2 gt 4.20.1-1ubuntu2+ment2k2; for v in 4.20.1-1ubuntu2.1 4.20.1-1ubuntu3; do c 4.20.1-1ubuntu2+paneless2 lt $v; done
W=10.0~repack-12ubuntu1; c $W+paneless3 gt $W+ment2k3; for v in $W.1 10.0~repack-12ubuntu2; do c $W+paneless3 lt $v; done
