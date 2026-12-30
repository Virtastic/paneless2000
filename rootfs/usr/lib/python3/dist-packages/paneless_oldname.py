"""The name this system's own parts had up to release 23, in the one place where the code still knows it.

People have data with that name in it: attributes of files (refusals of the Security page, rights of encrypted files), backups, shortcuts, also on USB
disks and network folders that no update ever sees. The rule: READ both, WRITE the new one. Moving a computer's and an account's own settings is carry.py's work.
The word is put together from two pieces so that a search for it, or renaming the project once more, leaves this file alone."""
import os
import re

OLD, NEW = 'ment' '2k', 'paneless'

# ---- the word in texts and names
# Not the word: the project's public name with 2000 behind it (an address for updates), and the theme this one was made from (its credit)
_KEEP = r'(?i:user738git/%s|\[%s\]|%s by user738git)' % (OLD, OLD, OLD)
_TO_NEW = re.compile(r'(%s)|(?i:%s)' % (_KEEP, OLD))
_TO_OLD = re.compile(r'(?i:%s)(?![ _-]?2000)' % NEW)


def _case(found, word):
    return word.upper() if found.isupper() else word.capitalize() if found[0].isupper() else word


def to_new(s):
    if isinstance(s, bytes):
        return to_new(s.decode('utf-8', 'surrogateescape')).encode('utf-8', 'surrogateescape')
    return _TO_NEW.sub(lambda m: m[1] or _case(m[0], NEW), s)


def to_old(s):
    if isinstance(s, bytes):
        return to_old(s.decode('utf-8', 'surrogateescape')).encode('utf-8', 'surrogateescape')
    return _TO_OLD.sub(lambda m: _case(m[0], OLD), s)


def both(name):
    """(new, old) spelling of a key, attribute or command"""
    n = to_new(name)
    return n, to_old(n)


# ---- settings files (carry.py). A path in a person's own folders is his: /home/ann/<word>-notes/x stays, /home/ann/.config/<word>/x is ours
_SEP = r'(?:/|\\+)'
_HOME = r'(?:/home|/media|/mnt|/srv|/run/media|~|\$HOME|\$\{HOME\}|(?i:\b[a-z]:\\+(?:home|media|mnt|srv)))'
_PART = _SEP + r'[^/\\.\s"\'<>;,|&][^/\\\s"\'<>;,|&]*'                                                    # visible: does not begin with a dot
_THEIRS = (r'(?<=["\'>])(?:file://)?%s(?:%s[^/\\."\'<>\n][^/\\"\'<>\n]*)+' % (_HOME, _SEP) +              # "in quotes" or <between tags>: with blanks
           r'|(?m:(?<=[=:])[ \t]*(?:file://)?%s(?:%s[^/\\."\n;][^/\\"\n;]*)+$)' % (_HOME, _SEP) +              # a whole value
           r'|%s(?:%s)+' % (_HOME, _PART) +
           r'|(?m:^(?:Name|GenericName|Comment|Keywords|Description)(?:\[[^\]\n]*\])?[ \t]*=(?![ \t]*[\w-]+(?:\.[\w-]+)+[ \t]*$).*$)')               # what a person called a shortcut or a task; not the name of a service on the bus
_TEXT_NEW = re.compile(r'(%s|%s)|(?i:%s)' % (_THEIRS, _KEEP, OLD))
_TEXT_OLD = re.compile(r'(%s)|(?i:%s)(?![ _-]?2000)' % (_THEIRS, NEW))


def text(s, back=False):
    """a settings text with the other name in it; bytes stay bytes"""
    if isinstance(s, bytes):
        return text(s.decode('utf-8', 'surrogateescape'), back).encode('utf-8', 'surrogateescape')
    return (_TEXT_OLD if back else _TEXT_NEW).sub(lambda m: m[1] or _case(m[0], OLD if back else NEW), s)


def word(back=False):
    """what is looked for"""
    return NEW if back else OLD


# ---- extended attributes: user.paneless.X, earlier user.<old>.X
def getxattr(path, name, follow_symlinks=True):
    """the attribute under its new name, else under the old one. Raises like os.getxattr."""
    n, o = both(name)
    kw = {} if isinstance(path, int) else {'follow_symlinks': follow_symlinks}
    try:
        return os.getxattr(path, n, **kw)
    except OSError:
        return os.getxattr(path, o, **kw)


def allxattr(path, name, follow_symlinks=True):
    """every value there is, new name first: release 23 on another computer may have written the old one beside it later"""
    out = []
    for n in both(name):
        try:
            out.append(os.getxattr(path, n, follow_symlinks=follow_symlinks))
        except OSError:
            pass
    return out


def hasxattr(path, name, follow_symlinks=True):
    have = os.listxattr(path, follow_symlinks=follow_symlinks)
    return any(n in have for n in both(name))


def setxattr(path, name, value, follow_symlinks=True):
    """writes the new name; only when that is done the old one goes"""
    n, o = both(name)
    os.setxattr(path, n, value, follow_symlinks=follow_symlinks)
    if o in os.listxattr(path, follow_symlinks=follow_symlinks):
        os.removexattr(path, o, follow_symlinks=follow_symlinks)


def removexattr(path, name, follow_symlinks=True):
    """both names. Raises, like os.removexattr, when there was none"""
    have, gone = os.listxattr(path, follow_symlinks=follow_symlinks), 0
    for n in both(name):
        if n in have:
            os.removexattr(path, n, follow_symlinks=follow_symlinks)
            gone += 1
    if not gone:
        raise OSError(61, os.strerror(61), path)


def ours(attribute):
    """is it an attribute of this system's own (safecopy leaves those out)?"""
    return any(attribute.startswith('user.%s.' % n) for n in (NEW, OLD))


# ---- backups: the header of a sealed member says which name its key was made with
def header(headers, name):
    """(value, True if it has the old name); (None, False) if there is none"""
    n, o = both(name)
    return (headers[n], False) if n in headers else (headers[o], True) if o in headers else (None, False)


# ---- shortcuts (.desktop files) from another computer, a USB disk or a backup
KEYS = re.compile(r'(?m)^(X-)((?i:%s))(-[A-Za-z0-9-]+=)' % OLD)


def shortcut(text):
    """the text of a .desktop file with today's keys, commands and pictures. For reading only: the file itself stays as it is.
    Words of the person (Name, Comment, a path in his folders) are not touched: a command counts as ours only at the start of a word of Exec."""
    if OLD not in text.lower():
        return text
    out = []
    for line in KEYS.sub(lambda m: m[1] + _case(m[2], NEW) + m[3], text).split('\n'):
        k, eq, v = line.partition('=')
        if eq and (k in ('Exec', 'TryExec', 'Icon', 'MimeType', 'OnlyShowIn', 'StartupWMClass') or k.upper().startswith('X-' + NEW.upper())):
            v = command(v)
        out.append(k + eq + v)
    return '\n'.join(out)


_CMD = re.compile(r'(?<![\w./-])((?:/usr/(?:local/)?(?:s?bin|libexec|lib|share)/)?)(?i:%s)(?=[-_a-zA-Z0-9/. "]|$)' % OLD)
_TYPE = re.compile(r'(?i)\b(application/x-)%s-' % OLD)


def command(s):
    """a command line, picture name or type list of release 23 as it is called today"""
    return _TYPE.sub(lambda m: m[1] + NEW + '-', _CMD.sub(lambda m: m[1] + _case(m[0][len(m[1]):], NEW), s))
