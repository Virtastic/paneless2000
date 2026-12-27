import sys
src = open('/tmp/sched.py').read().split('for v in (')[0]
exec(src)
print('weights', [open(C + '/%s.slice/cpu.weight' % s).read().strip() for s in ('system', 'user')])
run('desktop program : 8 of a service', session, cron)
