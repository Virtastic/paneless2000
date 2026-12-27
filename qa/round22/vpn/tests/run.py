import os, sys, unittest
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, '.')
if len(sys.argv) > 1:
    os.environ['TREE'] = os.path.abspath(sys.argv[1]) if os.path.isabs(sys.argv[1]) else sys.argv[1]
r = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('.', 'test_*.py'))
sys.exit(not r.wasSuccessful())
