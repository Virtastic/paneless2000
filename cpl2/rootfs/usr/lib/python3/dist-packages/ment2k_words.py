"""What went wrong, in Windows' own words. Message boxes of every program here pass their text through plain(): a line that is
raw output of the system underneath (a command's error, a D-Bus error, a path under /usr) is replaced by the sentence
Windows 2000 has for it (winerror.h, wininet, msi). The raw text goes to standard error, so nothing is lost for finding faults."""
import re
import sys

WORDS = (
    (r'no space|not enough (free |disk )?space|no-space|\(28:', 'There is not enough space on the disk.'),
    (r'not[- ]?authori[sz]ed|authentication|permission denied|operation not permitted|access ?denied|dismissed|refusedbypolicy|\[errno 1?3?\]',
     'Access is denied.'),
    (r'could not get lock|unable to lock|cannot-get-lock|another process using|dpkg frontend',
     'Another installation is already in progress. Complete that installation before proceeding with this install.'),
    (r'gpg|signature|not signed|untrusted|hash sum|not authenticated', 'The digital signature of the object did not verify.'),
    (r'read-only file system', 'The media is write protected.'),
    (r'(user|group|account).*already exists', 'The account already exists.'),
    (r'file exists|already exists', 'Cannot create a file when that file already exists.'),
    (r'busy|in use', 'The process cannot access the file because it is being used by another process.'),
    (r'no such file|does not exist|cannot find|not found', 'The system cannot find the file specified.'),
    (r'input/output error|i/o error', 'The request could not be performed because of an I/O device error.'),
    (r'could not resolve|temporary failure|name or service|resolving', 'The server name or address could not be resolved.'),
    (r'timed? ?out|timeout|no ?reply', 'This operation returned because the timeout period expired.'),
    (r'connect|network|failed to fetch|unreachable|no-network|not \(yet\) available|\b404\b|download',
     'A connection with the server could not be established.'),
)
RAW = re.compile(r'''GDBus|\borg\.freedesktop\.|\borg\.gnome\.|^\s*[EW]:\s|\[Errno|\[IP:|Traceback|exit status|return code
    |(?<![\w.:\\])/(usr|var|etc|dev|home|run|proc|sys|tmp|media|mnt|opt)/
    |\b(apt|apt-get|dpkg|polkit|pkexec|sudo|systemd|systemctl|udisks\w*|nmcli|NetworkManager|bluez|cups\w*|Xlib|xfconf\S*|PackageKit)\b
    |^\s*(?:[a-z][\w.+-]*):\s.*(?:fail|cannot|can't|could\ not|unable|error|denied|no\ such|exist|invalid|unknown)''', re.X | re.M)


def words(raw, default='Unspecified error'):
    """the Windows sentence for a raw error"""
    print('[error]', raw, file=sys.stderr, flush=True)
    for pattern, said in WORDS:
        if re.search(pattern, raw, re.I):
            return said
    return default


PATH = re.compile(r'(?<![\w.:\\/])/(?:usr|var|etc|dev|home|run|proc|sys|tmp|media|mnt|opt)(?:/[^\s\'"<>|]*)?')


def places(text):
    """a question or a notice (no error): folders as Windows writes them; a line that only points to the system's own documents goes"""
    def win(m):
        path, end = re.fullmatch(r'(.*?)([.,;:!?)]*)', m.group(0), re.S).groups()
        path = re.sub(r'^/home/', '/Documents and Settings/', path)
        return 'C:' + path.replace('/', '\\') + end
    lines = [PATH.sub(win, x) for x in text.split('\n') if not re.search(r'/usr/share/doc/', x)]
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(lines)).strip('\n')


def plain(text, default='Unspecified error', asks=False):
    """the same text with raw lines put in Windows' words; anything else is returned untouched. asks: the text is a question
    or a notice of a program, where a path is no sign of an error"""
    if not isinstance(text, str) or not RAW.search(text):
        return text
    if asks:
        return places(text)
    out, raw = [], []

    def flush():
        if raw:
            said = words('\n'.join(raw), default)
            if said not in out:
                out.append(said)
            raw.clear()
    for line in text.split('\n'):
        if RAW.search(line):
            raw.append(line)
        else:
            flush()
            out.append(line)
    flush()
    return '\n'.join(out)
