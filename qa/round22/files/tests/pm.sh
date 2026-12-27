who; su test -c 'echo files-102 | sudo -k -S id -u; echo wrong | sudo -k -S id -u'; printf 'files-102\nfiles-107x\nfiles-107x\n' | su test -c passwd;  printf 'files-107x\nfiles-102\nfiles-102\n' | su test -c passwd
su test -c 'cat "/home/test/My Documents/Work/a.txt"'
