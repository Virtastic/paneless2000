#!/usr/bin/python3
"""names.py [files]: names that are defined twice in one block, and names that are used but defined nowhere (what pyflakes would say). Without files: all of NetMeeting"""
import ast, builtins, glob, os, sys, symtable
bad = 0
def say(*a):
    global bad; bad += 1; print('FAIL', *a)
for p in sys.argv[1:] or glob.glob(os.environ.get('NM', '/usr/lib/paneless-accessories/w2k/nm') + '/*.py'):
    src=open(p).read(); t=ast.parse(src); q=p.split("/")[-1]
    for n in ast.walk(t):
        b=getattr(n,"body",None)
        if isinstance(n,(ast.Module,ast.ClassDef,ast.FunctionDef)):
            seen={}
            for x in b:
                if isinstance(x,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)):
                    if x.name in seen: say(q,x.lineno,"doubled",x.name,"first",seen[x.name])
                    seen[x.name]=x.lineno
    top=symtable.symtable(src,p,"exec"); mod={s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    def go(t):
        for s in t.get_symbols():
            if s.is_referenced() and s.is_global() and not s.is_parameter() or t is top and s.is_referenced() and not (s.is_assigned() or s.is_imported() or s.is_namespace()):
                if s.get_name() not in mod and not hasattr(builtins,s.get_name()) and s.get_name() not in("__file__","__name__"): say(q,t.get_lineno(),t.get_name(),"undefined",s.get_name())
            if t is not top and s.is_global() and s.is_assigned(): mod.add(s.get_name())
        for c in t.get_children(): go(c)
    go(top)
print('failed:', bad)
