. $P/keys/tools/lib.sh
l() { $R in 'ls ~/Desktop | grep -v "\.desktop$" | tr "\n" " "'; echo; }
$R in 'echo x > ~/Desktop/note.txt; echo y > ~/Desktop/zeta.txt'; sleep 2
echo "== F2 rename, undo"; clk 640 500; k n; sleep .4; shot t0; k F2; sleep .6; shot t1; xdotool type --delay 40 "memo"; k Return; sleep 1.5; l; shot t2; k ctrl+z; sleep 1.5; l
echo "== rename onto existing"; clk 640 500; k n; sleep .3; k F2; sleep .5; xdotool type --delay 40 "zeta"; k Return; sleep 1.5; say exists; shot t3; k Escape; sleep .5; l
echo "== slow click"; clk 640 500; k z; sleep .5; shot t4; eval $(python3 - <<PY
from PIL import Image
im=Image.open("$S/keys-t/t4.png").convert("RGB"); w,h=im.size
pts=[(x,y) for y in range(0,900) for x in range(0,400) if im.getpixel((x,y))==(10,36,106)]
print("CX=%d CY=%d"%(sum(p[0] for p in pts)//len(pts), sum(p[1] for p in pts)//len(pts)) if pts else "CX=0 CY=0")
PY
); echo "label at $CX,$CY"; sleep .6; clk $CX $CY; sleep 1; shot t5; xdotool type --delay 40 "yoyo"; k Return; sleep 1.5; l
echo "== delete y, ctrl+z"; W=1.5 step Ctrl+D ctrl+d; W=1.5 step y y; l; k ctrl+z; sleep 1.5; l
echo "== F2 multi / recycle bin"; k ctrl+a; W=1 step "F2 with all selected" F2; k Escape; clk 640 500; k r; sleep .3; W=.7 step "F2 Recycle Bin" F2; W=.7 step "Delete Recycle Bin" Delete
echo "== copy to explorer"; clk 640 500; k n; k ctrl+c; $R bg 'paneless-explorer /e, "$HOME/My Documents"'; sleep 5; k ctrl+v; sleep 1.5; $R in 'ls ~/"My Documents"'
echo "== tree menu key"; k F6; k F6; sleep .3; W=1 step "Menu key tree" Menu; shot t6; W=2 step "r = Properties" r; k Escape; sleep .5; W=1 step "Shift+F10 tree" shift+F10; k Escape
