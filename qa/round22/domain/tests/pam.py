#!/usr/bin/python3 -I
"""pam.py [FOLDER]: who gets in with the logon files that this part's profiles make. The real libpam and the real pam_localuser and pam_faillock; pam_unix and pam_winbind
answer as told (a small module, compiled into a temporary folder; needs gcc and PAM's headers). Changes nothing on this computer. 0 = everything passed."""
import os, pwd, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); TOP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else HERE + '/..') + '/rootfs/'
TREE = os.path.abspath(HERE + '/../../../..') + '/'; B = tempfile.mkdtemp(prefix='paneless-pam-test-'); ME = pwd.getpwuid(os.getuid()).pw_name; failed = 0
MODULE = r'''
#include <security/pam_modules.h>
#include <security/pam_ext.h>
#include <string.h>
/* known=NAME (more than one allowed) mode=ok|away */
static int f(pam_handle_t *h, int c, const char **v, int auth) {
    const char *mode = "ok", *u = "", *p = 0; int k = 0; pam_get_user(h, &u, 0);
    for (int i = 0; i < c; i++) { if (!strncmp(v[i], "known=", 6) && !strcmp(v[i] + 6, u)) k = 1; if (!strncmp(v[i], "mode=", 5)) mode = v[i] + 5; }
    if (!strcmp(mode, "away")) return PAM_AUTHINFO_UNAVAIL;
    if (!k) return PAM_USER_UNKNOWN;
    if (auth) { pam_get_authtok(h, PAM_AUTHTOK, &p, 0); return p && !strcmp(p, "good") ? PAM_SUCCESS : PAM_AUTH_ERR; }
    return PAM_SUCCESS; }
#define D(a, b) int a(pam_handle_t *h, int fl, int c, const char **v) { return f(h, c, v, b); }
D(pam_sm_authenticate, 1) D(pam_sm_setcred, 0) D(pam_sm_acct_mgmt, 0) D(pam_sm_open_session, 0) D(pam_sm_close_session, 0) D(pam_sm_chauthtok, 0)
'''
PROGRAM = r'''
#include <security/pam_appl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static const char *pw;
static int conv(int n, const struct pam_message **m, struct pam_response **r, void *d) { *r = calloc(n, sizeof **r); for (int i = 0; i < n; i++) if (m[i]->msg_style <= 2) (*r)[i].resp = strdup(pw); return 0; }
int main(int c, char **v) { struct pam_conv k = {conv, 0}; pam_handle_t *h = 0; pw = v[4]; if (pam_start_confdir(v[2], v[3], &k, v[1], &h)) return 1;
    int r = pam_authenticate(h, 0); if (!r) r = pam_acct_mgmt(h, 0); if (!r) r = pam_setcred(h, PAM_ESTABLISH_CRED); if (!r) r = pam_open_session(h, 0);
    printf("%s", r ? "refused" : "in"); if (!r) printf(" %s", pam_chauthtok(h, 0) ? "keeps" : "changes"); pam_end(h, 0); return 0; }
'''
for n, t, more in (('mock.so', MODULE, ['-shared', '-fPIC']), ('drv', PROGRAM, [])):
    open(B + '/x.c', 'w').write(t); subprocess.run(['gcc', *more, '-o', B + '/' + n, B + '/x.c', '-lpam'], check=True)
os.mkdir(B + '/pam'); os.mkdir(B + '/tally')


def profile(path):
    out, k = {}, None
    for l in open(path):
        if re.match(r'\S[^:]*:', l): k, _, v = l.partition(':'); out[k] = [v.strip()] if v.strip() else []
        elif l.strip(): out[k].append(l.strip())
    return out


UNIX = {'Priority': ['256']}
for t, l in (('Auth', '[success=end default=ignore] pam_unix.so'), ('Account', '[success=end new_authtok_reqd=done default=ignore] pam_unix.so'), ('Password', '[success=end default=ignore] pam_unix.so')): UNIX.update({t + '-Type': ['Primary'], t: [l]})
UNIX.update({'Session-Type': ['Additional'], 'Session': ['required pam_unix.so']})
find = lambda part: (TOP if os.path.exists(TOP + part) else TREE) + part
DOMAIN = profile(TOP + 'domain/rootfs/usr/share/pam-configs/paneless-domain'); S = 'security/rootfs/usr/share/pam-configs/paneless-'
RULES = [profile(find(S + n)) for n in ('lockout-check', 'lockout-count', 'lockout-reset')]
open(B + '/lockout.conf', 'w').write('deny = 3\nfail_interval = 900\nunlock_time = 1800\nlocal_users_only\ndir = %s/tally\n' % B)


def files(profiles):
    """as pam-auth-update puts them together"""
    out = ''
    for t in ('Auth', 'Account', 'Password', 'Session'):
        ps = sorted((p for p in profiles if t in p), key=lambda p: -int(p['Priority'][0])); lines = []
        for i, p in enumerate(p for p in ps if p[t + '-Type'] == ['Primary']): lines += p.get(t + '-Initial', p[t]) if i == 0 else p[t]
        lines = [re.sub(r'=end\b', '=%d' % (len(lines) - i), l) for i, l in enumerate(lines)] + ['requisite pam_deny.so', 'required pam_permit.so']
        lines = (['[default=1] pam_permit.so'] if t == 'Session' else []) + lines + [l for p in ps if p[t + '-Type'] == ['Additional'] for l in p[t]]
        out += ''.join('%s %s\n' % (t.lower(), l) for l in lines)
    return out


FAR, TWICE = 'KESTREL\\ann', 'THISPC\\' + ME                                                 # winbind knows the accounts of this computer as well, under this name


def go(profiles, user, pw, winbind='ok'):
    s = files(profiles).replace('/etc/paneless/lockout.conf', B + '/lockout.conf'); mock = B + '/mock.so '
    s = re.sub(r'(?m)^((?:account|session) .*)pam_unix\.so', lambda m: m[1] + mock + ' '.join('known=' + n for n in (ME, FAR)), s)          # there it asks the name service, which does not know THISPC\\name (this-computer.sh)
    s = re.sub(r'pam_unix\.so[^\n]*', lambda m: mock + 'known=' + ME, s); far = 'known=%s known=%s mode=%s' % (FAR, TWICE, winbind)
    s = re.sub(r'pam_winbind\.so[^\n]*', lambda m: B + '/not-there.so' if winbind == 'missing' else mock + far, s)
    s = re.sub(r'(pam_exec|pam_mkhomedir)\.so[^\n]*', 'pam_permit.so', s)
    open(B + '/pam/t', 'w').write(s); return subprocess.run([B + '/drv', B + '/pam', 't', user, pw], capture_output=True, text=True).stdout


for title, ps in (('joined', [UNIX, DOMAIN]), ('joined, account lockout on', [UNIX, DOMAIN] + RULES)):
    for winbind in ('ok', 'away', 'missing'):
        [os.unlink(f.path) for f in os.scandir(B + '/tally')]; far = 'in changes' if winbind == 'ok' else 'refused'
        for user, pw, want in ((ME, 'good', 'in changes'), (ME, 'bad', 'refused'), (FAR, 'good', far), (FAR, 'bad', 'refused'), (TWICE, 'good', 'refused'), ('nobody\\x', 'good', 'refused')):
            got = go(ps, user, pw, winbind); ok = got == want; failed += not ok
            print('%s  %s, winbind %s: %s with a %s password: %s' % ('pass' if ok else 'FAIL', title, winbind, 'local account' if user == ME else 'account of the domain' if user == FAR else 'THISPC\\local account' if user == TWICE else 'unknown name', pw, got))
[os.unlink(f.path) for f in os.scandir(B + '/tally')]; [go(ps, FAR, 'bad') for _ in range(5)]; ok = go(ps, ME, 'good') == 'in changes'; failed += not ok; print('pass' if ok else 'FAIL', ' five wrong passwords of the domain account do not lock the local one')
shutil.rmtree(B); print('%d failed' % failed if failed else 'all passed'); sys.exit(bool(failed))
