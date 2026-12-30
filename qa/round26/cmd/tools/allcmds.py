#!/usr/bin/python3 -I
"""Every command of Windows 2000 Professional's Command Prompt, once with /? and once with a real use, in our own Command Prompt.
Run in a test machine as the user who is logged on:   python3 -I allcmds.py [-v] [name ...]
Prints what answers wrongly (and everything with -v); exit code 1 when there is something.  Nothing here asks for a password, changes a
setting that stays, or leaves this computer; it works in a new folder that it removes."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

CMD = '/usr/local/lib/paneless/cmd/cmdlang'
BAD = re.compile(r'is not recognized as an|Traceback \(most recent|Permission denied\.|KeyError|IndexError|/usr/s?bin/|command not found|The system cannot execute the specified program', re.I)
WINDOW = ('extrac32',)      # answers /? with a window: look at it by hand
# name: (line, what must be in the answer); line None: only /? is asked (a window, or it needs a password)
USE = {
    # inside cmd.exe
    'assoc': ('assoc .txt', r'\.txt=txtfile'), 'call': ('call one.bat', r'ONE'), 'cd': ('cd', r'^C:\\'), 'chdir': ('chdir', r'^C:\\'), 'cls': ('cls&echo z', 'z'),
    'color': ('color 0a&echo z', 'z'), 'copy': ('copy a.txt b2.txt', r'1 file\(s\) copied'), 'date': ('date /t', r'\d\d/\d\d/\d{4}'), 'del': ('del d1.txt&if not exist d1.txt echo gone', 'gone'),
    'dir': ('dir a.txt', r'1 File\(s\)'), 'echo': ('echo hello', 'hello'), 'endlocal': ('setlocal&set q=1&endlocal&echo z', 'z'), 'erase': ('erase d2.txt&if not exist d2.txt echo gone', 'gone'),
    'exit': ('exit /b 3', None), 'for': ('for %i in (1 2) do @echo n%i', 'n1\nn2'), 'ftype': ('ftype txtfile', r'(?i)txtfile=.*notepad'), 'goto': ('goto', r''), 'if': ('if 1==1 echo yes', 'yes'),
    'md': ('md m1&if exist m1\\nul echo made', 'made'), 'mkdir': ('mkdir m2&if exist m2\\nul echo made', 'made'), 'move': ('move v.txt v2.txt&if exist v2.txt echo moved', 'moved'),
    'path': ('path', r'(?i)^PATH=C:\\WINNT\\system32;C:\\WINNT'), 'pause': ('pause<nul', 'Press any key'), 'popd': ('pushd C:\\WINNT&popd&cd', r'^C:\\'), 'prompt': ('prompt $P$G&echo z', 'z'),
    'pushd': ('pushd C:\\WINNT&cd', r'C:\\WINNT'), 'rd': ('md r1&rd r1&if not exist r1\\nul echo gone', 'gone'), 'rem': ('rem x&echo z', ''), 'ren': ('ren n1.txt n2.txt&if exist n2.txt echo ren', 'ren'),
    'rename': ('rename n3.txt n4.txt&if exist n4.txt echo ren', 'ren'), 'rmdir': ('md r2&rmdir r2&if not exist r2\\nul echo gone', 'gone'), 'set': ('set OS', 'OS=Windows_NT'),
    'setlocal': ('setlocal&echo z', 'z'), 'shift': ('call shift.bat 1 2', '^2'), 'start': ('start /b cmd /c echo z', ''), 'time': ('time /t', r'\d\d:\d\d'), 'title': ('title x&echo z', 'z'), 'type': ('type a.txt', 'alpha'),
    'ver': ('ver', r'Version 5\.00\.2195'), 'verify': ('verify', 'VERIFY is o'), 'vol': ('vol', 'Volume Serial Number is'), 'help': ('help', 'ASSOC'),
    # programs
    'append': ('append', ''), 'arp': ('arp -a', r'Interface|No ARP'), 'at': ('at', r'(?i)no entries|status'), 'atmadm': ('atmadm', 'ATM'), 'attrib': ('attrib a.txt', r'a\.txt'),
    'cacls': ('cacls a.txt', r'(?i):F'), 'chkdsk': (None, ''), 'chkntfs': ('chkntfs c:', r'(?i)type of the file system'), 'cipher': ('cipher', r'Listing|not support|system'), 'cmd': ('cmd /c echo z', 'z'),
    'comp': ('echo n|comp a.txt a2.txt', r'(?i)compare ok'), 'compact': ('compact a.txt', r'(?i)compress'), 'convert': (None, ''), 'cscript': ('cscript //nologo h.vbs', 'hi'), 'debug': ('echo q|debug', '-'),
    'diskcomp': (None, ''), 'diskcopy': (None, ''), 'diskperf': ('diskperf', 'set to start at boot'), 'doskey': ('doskey /macros&echo z', 'z'), 'edit': (None, ''), 'edlin': ('echo q|edlin', ''),
    'expand': ('expand a.tx_ exp.txt&type exp.txt', 'alpha'), 'extrac32': (None, ''), 'fc': ('fc a.txt b.txt', r'\*\*\*\*\*'), 'find': ('find "alpha" a.txt', 'alpha'), 'findstr': ('findstr alp a.txt', 'alpha'),
    'finger': (None, ''), 'forcedos': (None, ''), 'format': (None, ''), 'ftp': ('echo quit|ftp', ''), 'gpresult': ('gpresult', 'Group Policy'), 'graftabl': ('graftabl', ''), 'grpconv': ('grpconv&echo e%errorlevel%', '^e0'),
    'hostname': ('hostname', r'\w'), 'ipconfig': ('ipconfig', r'IP Address|disconnected'), 'ipxroute': ('ipxroute', 'Ipx'), 'label': (None, ''), 'loadfix': ('loadfix echo z', ''), 'lpq': (None, ''), 'lpr': (None, ''),
    'makecab': ('makecab a.txt out.cab&if exist out.cab echo cab', 'cab'), 'diantz': ('diantz a.txt out2.cab&if exist out2.cab echo cab', 'cab'), 'mode': ('mode con', 'Status for device CON'), 'more': ('more a.txt', 'alpha'),
    'mountvol': ('mountvol', r'(?i)possible values|volume'), 'mem': (None, ''), 'nbtstat': ('nbtstat -n', r'(?i)node ?ip|name'), 'net': ('net accounts', 'completed successfully'), 'net1': ('net1 helpmsg 5', 'Access is denied'),
    'netsh': ('netsh interface ip show ipstats', 'Default TTL'), 'netstat': ('netstat -an', 'Active Connections'), 'nslookup': (None, ''), 'pathping': (None, ''), 'pentnt': ('pentnt', 'floating point'), 'ping': ('ping -n 1 127.0.0.1', 'Reply from 127'),
    'print': ('print', r'(?i)print'), 'rasdial': ('rasdial', r'(?i)no connections|connected'), 'rcp': (None, ''), 'recover': (None, ''), 'reg': ('reg query HKLM\\Hardware', r'REG\.EXE VERSION 2'), 'replace': ('replace a.txt sub /a', r'(?i)added|1 file'),
    'rexec': (None, ''), 'route': ('route print', r'(?i)Active Routes'), 'rsh': (None, ''), 'runas': (None, ''), 'secedit': (None, ''), 'sfc': (None, ''), 'sort': ('sort s.txt', 'a\nb'), 'subst': ('subst', ''), 'telnet': (None, ''),
    'tftp': (None, ''), 'tlist': ('tlist', r'(?i)system'), 'kill': (None, ''), 'tracert': ('tracert -h 1 127.0.0.1', r'(?i)trac'), 'tree': ('tree', r'(?i)folder path|C:'), 'w32tm': ('w32tm -tz', 'Time zone'), 'xcopy': ('xcopy a.txt sub2\\ /i', r'1 File\(s\) copied'),
    'setver': ('setver', ''), 'share': ('share', ''), 'fastopen': ('fastopen', ''), 'nlsfunc': ('nlsfunc', ''), 'chcp': ('chcp', r'(?i)code page'), 'graphics': ('graphics', '')}
# net COMMAND: each has its own help
NET = 'accounts computer config continue file group help helpmsg localgroup name pause print send session share start statistics stop time use user view'.split()
MORE = [('net config server', 'Server Name'), ('net config workstation', 'Computer name'), ('net use', r'(?i)new connections'), ('net time /querysntp', 'SNTP'), ('net user', 'User accounts for'), ('net start', 'services are started'),
        ('net share', r'(?i)share name|no entries'), ('net localgroup', 'Aliases for'), ('net statistics workstation', 'Statistics since'), ('net view', r'(?i)server name|no entries|list of servers'),
        ('net time /setsntp:-x', r'(?i)invalid|valid'), ('net use z: /home', r'(?i)home directory'), ('net config workstation /charcount:16', 'not supported'), ('net user nobodyhere', r'(?i)user name could not be found'),
        ('assoc .zzq', 'File association not found'), ('ftype zzq', 'not found or no open command'), ('sfc /cachesize=x', r'(?i)scans all protected'), ('netsh show mode', 'online'), ('netsh interface ip dump', 'End of interface IP'),
        ('netsh -r nobodyhere show mode', 'Could not connect'), ('reg query HKLM\\Nothing', 'unable to find'), ('reg query \\\\nobodyhere\\HKLM', 'network path'), ('reg add HKLM\\Hardware\\Description /v allcmds /d x /f', 'Access is denied'),
        ('reg add HKCU\\Software\\allcmds /v q /t REG_DWORD /d 7 /f&reg query HKCU\\Software\\allcmds /v q&reg delete HKCU\\Software\\allcmds /f', r'REG_DWORD\t0x7'),
        ('reg query HKCU\\Software\\allcmds', 'unable to find'),
        ('type C:\\WINNT\\system32\\drivers\\etc\\hosts', 'localhost'), ('dir C:\\WINNT\\system32\\drivers\\etc', r'lmhosts\.sam'), ('C:\\WINNT\\system32\\grpconv.exe&echo e%errorlevel%', '^e0'), ('C:\\WINNT\\system32\\net.exe helpmsg 5', 'Access is denied'),
        ('set PATH=%PATH%;C:\\WINNT\\Temp&path', r'(?i)system32;C:\\WINNT;C:\\WINNT\\Temp'), ('set PATH=C:\\WINNT&set PATH=%PATH%;%SystemRoot%\\system32&hostname', r'\w'), ('gpresult /c', 'Computer Group Policy'),
        ('chkntfs /t:30', r'Unable to set'), ('start /zz x', 'Invalid switch')]


def run(line, cwd):
    p = subprocess.run([CMD, '/c', line], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90, env=dict(os.environ, HOME=os.path.expanduser('~')))
    return p.returncode, p.stdout.decode('utf-8', 'replace').replace('\r', '')


def main():
    verbose, only = '-v' in sys.argv, [a for a in sys.argv[1:] if a != '-v']
    d = tempfile.mkdtemp(prefix='allcmds-', dir=os.path.expanduser('~'))
    wrong = []

    def check(line, want, need_text=False):
        try:
            rc, t = run(line, d)
        except subprocess.TimeoutExpired:
            wrong.append((line, 'no answer in 90 seconds'))
            return
        bad = BAD.search(t)
        why = 'says "%s"' % bad.group() if bad else 'no text' if need_text and not t.strip() else 'expected %s' % want if want and not re.search(want, t, re.M) else None
        if why:
            wrong.append((line, why + ': ' + ' | '.join(t.split('\n'))[:200]))
        if verbose:
            print('%s %-60s %3d  %s' % ('--' if why else 'ok', line, rc, ' '.join(t.split())[:90]))
    try:
        for n, t in {'a.txt': 'alpha\nbeta\n', 'a2.txt': 'alpha\nbeta\n', 'b.txt': 'alpha\ngamma\n', 's.txt': 'b\na\n', 'one.bat': '@echo ONE\r\n', 'shift.bat': '@shift\r\n@echo %1\r\n', 'h.vbs': 'WScript.Echo "hi"\r\n', 'a.tx_': 'alpha\n',
                     **{x + '.txt': 'x\n' for x in ('d1', 'd2', 'v', 'n1', 'n3')}}.items():
            with open(os.path.join(d, n), 'w', newline='') as f:
                f.write(t)
        os.mkdir(os.path.join(d, 'sub'))
        for n in sorted(USE):
            if only and n not in only:
                continue
            if n not in WINDOW:
                check(n + ' /?', '' if n not in ('net', 'net1') else 'NET', n not in ('append', 'graphics', 'graftabl', 'share', 'fastopen', 'nlsfunc', 'setver', 'grpconv', 'pentnt', 'w32tm'))
            line, want = USE[n]
            if line is not None:
                check(line, want)
        if not only:
            for n in NET:
                check('net %s /?' % n, r'(?i)^\s*(the syntax|net )', True)
                check('net help ' + n, r'(?i)net', True)
            for line, want in MORE:
                check(line, want)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print('%d wrong' % len(wrong))
    for line, why in wrong:
        print('  %s\n      %s' % (line, why))
    return int(bool(wrong))


if __name__ == '__main__':
    sys.exit(main())
