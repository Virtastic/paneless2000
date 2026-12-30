"""slowreg.py: the Registry Editor with 0.15 s for every key, so that the search box stays long enough to be stopped (test machine)"""
import sys, time
sys.argv = sys.argv[:1]
sys.path.insert(0, '/usr/local/lib/paneless/admintools')
import regedit
for n, c in list(vars(regedit).items()):
    if isinstance(c, type) and 'subkeys' in vars(c):
        def slow(self, _f=vars(c)['subkeys'], *a):
            if len(sys._getframe(1).f_code.co_name) and sys._getframe(1).f_code.co_name == 'find_next': time.sleep(.15)
            return _f(self, *a)
        c.subkeys = slow
regedit.main()
