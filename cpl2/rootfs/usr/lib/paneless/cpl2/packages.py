"""Install and remove packages through PackageKit's own library (the pkcon command is not in the image). PackageKit asks for
the password itself (polkit); nothing is stored here."""
import re

import gi
from gi.repository import GLib

from cplbase import DRY, log
from paneless_words import words


def _names(package_ids):
    return sorted({i.split(';')[0] for i in package_ids})


class _Run:
    """one PackageKit call; the windows keep painting meanwhile"""

    def __init__(self, progress=None):
        gi.require_version('PackageKitGlib', '1.0')
        from gi.repository import PackageKitGlib as Pk
        self.pk, self.client, self.progress = Pk, Pk.Client(), progress

    def __call__(self, call, *args):
        loop, box = GLib.MainLoop(), []

        def done(_client, res):
            try:
                box.append(self.client.generic_finish(res))
            except GLib.Error as e:
                box.append(e)
            loop.quit()

        def step(p, _kind, *_):
            if self.progress and 0 <= p.get_property('percentage') <= 100:
                self.progress(p.get_property('percentage') / 100.0)
        getattr(self.client, call + '_async')(*args, None, step, (), done)
        loop.run()
        if isinstance(box[0], GLib.Error):
            raise RuntimeError(box[0].message)
        err = box[0].get_error_code()
        if err is not None:
            raise RuntimeError('%s %s' % (err.get_code().value_nick, err.get_details()))
        return box[0]


def change(names, install, ask=None, progress=None):
    """Install or remove packages. ask(list of names) decides when other packages would be removed too.
    Returns (rc, text); rc 1 with an empty text: the person said no."""
    if DRY:
        log('would', 'install' if install else 'remove', *names)
        return 0, ''
    try:
        run = _Run(progress)
        Pk = run.pk
        flt = Pk.filter_bitfield_from_string('~installed;newest;arch' if install else 'installed')

        def find():
            ids = [p.get_id() for p in run('resolve', flt, list(names) + [None]).get_package_array()]
            return ids, sorted(set(names) - set(_names(ids)))
        why = None
        ids, lost = find()
        if lost and install:                    # no package lists yet, as on a new machine
            try:
                run('refresh_cache', False)
            except RuntimeError as e:           # one source did not answer: the others may have what is needed
                why = e
            ids, lost = find()
        if lost and why:
            raise why
        if lost:
            log('packages: not found:', *lost)
            return 2, 'The system cannot find the file specified.'
        flag = Pk.TransactionFlagEnum

        def go(flags):
            bits = 0
            for f in flags:
                bits |= 1 << int(f)
            if install:
                return run('install_packages', bits, ids + [None])
            return run('remove_packages', bits, ids + [None], True, False)
        for again in (False, True):
            try:
                plan = go([flag.SIMULATE])
                extra = [i for i in _names(p.get_id() for p in plan.get_package_array() if p.get_info() in (
                    Pk.InfoEnum.REMOVING, Pk.InfoEnum.OBSOLETING)) if i not in names]
                if extra and not (ask and ask(extra)):
                    return 1, ''
                go([flag.ONLY_TRUSTED])
                break
            except RuntimeError as e:           # the lists are older than the server's files: fetch them and try once more
                if again or why or not install or not re.search(r'unmet|dep-resolution|404|failed to fetch|not-found', str(e), re.I):
                    raise
                log('packages: once more after a refresh:', e)
                run('refresh_cache', True)
                ids, lost = find()
                if lost:
                    raise
        return 0, ''
    except (RuntimeError, GLib.Error, ValueError, ImportError) as e:
        return 1, words(str(e), 'Fatal error during installation.')
