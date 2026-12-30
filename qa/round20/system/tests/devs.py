# devs.py: every device that is not "working properly", as an ordinary user sees it
import sys; sys.path.insert(0, '/usr/local/lib/paneless/admintools')
import devices
n = 0
for d in devices.scan():
    n += 1
    if d.status != 'ok' or (len(sys.argv) > 1 and sys.argv[1] in d.name): print('  %s | %s | driver %r module %r | %s' % (d.display_class, d.name, d.driver, d.module, d.status_text))
print('  devices:', n)
