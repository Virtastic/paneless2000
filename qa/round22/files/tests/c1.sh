cd "/home/test/My Documents"
C(){ echo "> $*"; cmd /c "$*" 2>&1; echo "[$?]"; }
mkdir -p Work/sub; echo a > Work/a.txt; echo b > Work/sub/b.txt; mkdir Empty
C cipher
C cipher /e Empty
C cipher /e Work
C cipher /e /s:Work
C cipher /e /a Work\\a.txt
C cipher /e /a /s:Work
C "cd Work && cipher"
C cipher /d Private
C cipher /d /a Private\\plan.txt
C cipher /e nothere
C "copy Private\\plan.txt ."
C "echo x > Empty\\new.txt"
lsattr -R . | grep E
C "copy letter.txt Work\\l2.txt"
C "attrib letter.txt"
C cipher /?
