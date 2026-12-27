#!/bin/bash
# share1.sh: A shares Notepad with B
pkill -x notepad; pkill -f "bin/notepa[d]"; bash call.sh >/dev/null; bash x.sh "setsid notepad >/dev/null 2>&1 &"; sleep 2;  bash c.sh A "a.open_tool(\"share\")" >/dev/null; sleep 1; bash c.sh A "a.tools[\"share\"].win.move(280,60)" >/dev/null
bash c.sh A "[a.tools[\"share\"].list.get_selection().select_path(i) for i,r in enumerate(a.tools[\"share\"].rows) if \"Notepad\" in r[1]]" >/dev/null; bash c.sh A "(a.tools[\"share\"].share(True), a.tools[\"share\"].toggle_control())"; sleep 2
bash c.sh B "[(v.win.move(640,330), v.w, v.wins, v.allow) for v in a.tools[\"share\"].views.values()]"; sleep 1; bash log.sh
