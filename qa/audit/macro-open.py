"""PowerPoint's start-up window must not run a presentation's macros without asking (review of 2026-12-28).
In a throw-away machine, Office started with --accept='pipe,name=probe;urp;': macro-open.py [old]
A presentation whose macro writes a file when it is opened, opened with the arguments of paneless_options.py New.closed(); old = those of release 21."""
import os, sys, time, uno
from com.sun.star.beans import PropertyValue
D, MARK = os.path.expanduser('~/macrotest.fodp'), os.path.expanduser('~/macro-ran')
open(D, 'w').write('''<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:ooo="http://openoffice.org/2004/office" xmlns:script="urn:oasis:names:tc:opendocument:xmlns:script:1.0" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:dom="http://www.w3.org/2001/xml-events" office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.presentation">
<office:scripts><office:script script:language="ooo:Basic"><ooo:libraries><ooo:library-embedded ooo:name="Standard"><ooo:module ooo:name="M"><ooo:source-code>Sub Go
Open "%s" For Output As #1
Print #1, "ran"
Close #1
End Sub</ooo:source-code></ooo:module></ooo:library-embedded></ooo:libraries></office:script>
<office:event-listeners><script:event-listener script:language="ooo:script" script:event-name="dom:load" xlink:href="vnd.sun.star.script:Standard.M.Go?language=Basic&amp;location=document" xlink:type="simple"/></office:event-listeners></office:scripts>
<office:body><office:presentation><draw:page draw:name="page1"/></office:presentation></office:body></office:document>''' % MARK)
ctx = uno.getComponentContext()
ctx = ctx.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', ctx).resolve('uno:pipe,name=probe;urp;StarOffice.ComponentContext')
new = lambda n: ctx.ServiceManager.createInstanceWithContext(n, ctx)
def opened(**args):
    if os.path.exists(MARK):
        os.unlink(MARK)
    ps = []
    for k, v in args.items():
        p = PropertyValue(); p.Name, p.Value = k, v; ps.append(p)
    d = new('com.sun.star.frame.Desktop').loadComponentFromURL(uno.systemPathToFileUrl(D), '_blank', 0, tuple(ps))
    time.sleep(3)
    names = d.BasicLibraries.getByName('Standard').ElementNames
    d.close(True)
    return os.path.exists(MARK), names
if 'always' in sys.argv:
    print('proof that the trap works (4 as a short):', opened(MacroExecutionMode=uno.Any('short', 4)))
if 'old' in sys.argv:
    print('release 21 (4 as it was written):', opened(MacroExecutionMode=4, UpdateDocMode=3))
ran, names = opened(MacroExecutionMode=uno.Any('short', 3), UpdateDocMode=uno.Any('short', 2))
print('ok  ' if not ran and names else 'FAIL', 'macros stay off', ran, names)
os.unlink(D)
