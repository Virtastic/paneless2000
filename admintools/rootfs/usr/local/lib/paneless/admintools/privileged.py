"""Run a privileged admin-tools action through pkexec (polkit asks for the password)."""
import subprocess

HELPER = '/usr/local/libexec/paneless-admintools-helper'


def run(*args, text=None):
    """Returns (ok, error_text). The polkit agent of the session shows the prompt.  text: for the helper's standard input"""
    try:
        p = subprocess.run(['pkexec', HELPER] + [str(a) for a in args],
                           capture_output=True, text=True, timeout=300, input=text)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    if p.returncode == 0:
        return True, ''
    if p.returncode in (126, 127):        # dismissed / not authorized
        return False, ''
    return False, (p.stderr or p.stdout).strip() or 'The operation failed.'
