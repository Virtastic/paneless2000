FD=${FD:-$PWD}; . tools/lib.sh
sbkill paneless-console; put; : > $O/t-s3/cmd.log; tools/run.sh cmd 'cd ~; paneless-console'; sleep 3.5; xd type --delay 15 'dir'; xd key Return; sleep 2
xd mousemove 318 344; xd click 1; sleep .7; xd key e; sleep .5; xd key k; sleep .5
