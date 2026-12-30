"""Loaded by paneless_scheme.pth in every Python program: waits until the program imports GTK (which most never do) and then puts the
program's own style sheets in the colours of the scheme in use. Kept this small because every Python program pays for it."""
import sys


class Finder:
    @staticmethod
    def find_spec(name, path=None, target=None):
        if name != 'gi.overrides.Gtk':
            return None
        from importlib.machinery import PathFinder      # PyGObject asks twice: first whether it is there, then for the module
        spec = PathFinder.find_spec(name, path)
        if spec and spec.loader:
            run = spec.loader.exec_module

            def exec_module(module):
                run(module)
                sys.meta_path.remove(Finder)
                try:
                    import paneless_scheme
                    paneless_scheme.hook(module)
                except Exception as e:                  # never in the way of a program
                    print('colour scheme:', e, file=sys.stderr)
            spec.loader.exec_module = exec_module
        return spec


sys.meta_path.insert(0, Finder)
