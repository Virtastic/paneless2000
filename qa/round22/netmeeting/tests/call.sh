#!/bin/bash
# call.sh: both programs anew, placed at the left and right, A calls B, B accepts
bash two.sh stop; bash two.sh; sleep 8; bash c.sh A "a.win.move(20,60)"; bash c.sh B "a.win.move(1020,60)"; bash c.sh A "a.place(\"10.9.0.2\")"; sleep 2; bash c.sh B "[r.answer(True) for r in list(a.rings.values())]"; sleep 3
