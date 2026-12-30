"""What Environment Variables may store. Used by the dialog (envvars.py) and, again, by the root helper: a variable
can stop programs or the log on, so names the session depends on and values a shell would run are refused."""
import re

NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,63}\Z')
BAD = set('"\'\\`$#')               # quoting, commands, and pam_env's comment sign
PROTECTED = {'HOME', 'USER', 'LOGNAME', 'SHELL', 'DISPLAY', 'WAYLAND_DISPLAY', 'XAUTHORITY', 'ENV', 'IFS', 'PS4', 'SHELLOPTS', 'BASHOPTS',
             'BASH_ENV', 'GLOBIGNORE', 'CDPATH', 'PROMPT_COMMAND', 'POSIXLY_CORRECT', 'TMPDIR', 'TERM', 'LANG', 'LANGUAGE', 'PWD',
             'NOTIFY_SOCKET', 'LISTEN_FDS', 'LISTEN_PID', 'SESSION_MANAGER', 'DESKTOP_SESSION', 'GCONV_PATH', 'LOCPATH', 'NLSPATH'}
PREFIXES = ('LD_', 'LC_', 'XDG_', 'DBUS_', 'GTK', 'GDK', 'GIO_', 'GSETTINGS_', 'GI_', 'GVFS_', 'PYTHON', 'PERL', 'QT_QPA', 'QT_PLUGIN',
            'SYSTEMD_', 'PAM_', 'PKEXEC_', 'SUDO_', 'BASH_FUNC', 'PANELESS_', 'XKB_', 'LIBGL_DRIVERS', 'GBM_', 'GLIBC_', 'MALLOC_')
SYSTEM_DIRS = ['/usr/local/sbin', '/usr/local/bin', '/usr/sbin', '/usr/bin', '/sbin', '/bin']


def protected(name):
    return name in PROTECTED or name.startswith(PREFIXES)


def problem(name, value, system):
    """Why this variable cannot be stored, or None."""
    if not NAME.match(name):
        return 'A variable name can only have letters, digits and the underscore, and cannot start with a digit.'
    if protected(name):
        return 'Windows sets %s itself. It cannot be changed here.' % name
    if not value or len(value) > 4096 or any(c in BAD or not c.isprintable() for c in value):
        return 'The value cannot be empty and cannot have quotation marks or any of these characters:  \\ $ ` #'
    if name == 'PATH':
        items = value.split(':')
        if any(not i.startswith('/') or '..' in i.split('/') for i in items):
            return 'Every folder in PATH must be a full path that starts with /, separated by colons.'
        if system and items[:len(SYSTEM_DIRS)] != SYSTEM_DIRS:
            return 'The system PATH must start with these folders, or Windows cannot start:\n\n' + ':'.join(SYSTEM_DIRS)
    return None
