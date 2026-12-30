#!/usr/bin/python3
"""Build the changed paneless.cfg (the tree's file + a console for its error handlers + src/agent.js as section 4) into <out>.
An optional second argument names another base file (to test on top of patches that are not merged yet)."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, '..', 'logon-browser/firefox/rootfs/usr/lib/firefox/paneless.cfg')
first, rest = open(src).read().split('\n', 1)
assert first.startswith('//') and 'Internet Options (inetcpl/)' not in rest, 'already merged?'
shim = """// autoconfig has no console of its own: without this the error handlers below fail themselves
if (typeof console === "undefined") globalThis.console = { error: (...a) => Components.utils.reportError(a.map(String).join(" ")) };
"""
s = first + '\n' + shim + rest.rstrip('\n') + '\n\n' + open(os.path.join(here, 'src/agent.js')).read()
open(sys.argv[1], 'w').write(s)
