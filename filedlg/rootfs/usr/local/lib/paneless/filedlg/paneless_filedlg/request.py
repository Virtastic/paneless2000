# A file dialog request (what the portal or the GTK module asks for) and the answer.
import fnmatch
import re
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib


class Filter:
    """One 'Files of type' entry. rules: [(0, glob) | (1, mime type)] (xdg-desktop-portal format)."""

    def __init__(self, name, rules):
        self.name = name
        self.rules = [(int(k), str(v)) for k, v in rules]

    @classmethod
    def from_variant_text(cls, text):
        v = GLib.Variant.parse(GLib.VariantType.new('(sa(us))'), text, None, None)
        name, rules = v.unpack()
        return cls(name, rules)

    def to_tuple(self):
        return (self.name, list(self.rules))

    def label(self):
        # Win2K shows the patterns in the name ("Text Documents (*.txt)"); GTK names usually omit
        # them, so add the glob list when the name has none and the list is short.
        globs = [re.sub(r'\[(\w)(\w)\]', lambda m: m[1] if m[1].lower() == m[2].lower() else m[0], v) for k, v in self.rules if k == 0]   # *.[zZ][iI][pP]
        m = re.search(r'\((\.[\w.]+(?:[;,] ?\.[\w.]+)*)\)$', self.name)     # LibreOffice: "Word Document (.doc)"
        if m:
            return self.name[:m.start(1)] + '; '.join('*' + e for e in re.split('[;,] ?', m[1])) + ')'
        if globs and globs != ['*'] and '(' not in self.name and len(globs) <= 4:      # "All Files" stands alone, as Notepad's does
            return '%s (%s)' % (self.name, ';'.join(globs))
        return self.name

    def wildcard_only(self):
        return all(k == 0 for k, v in self.rules)

    def match(self, name, content_type):
        if not self.rules:
            return True
        low = name.lower()
        for k, v in self.rules:
            if k == 0:
                if v in ('*', '*.*') or fnmatch.fnmatchcase(low, v.lower()):
                    return True
            elif content_type:
                if v in ('*', '*/*', 'application/octet-stream') or Gio.content_type_is_a(content_type, v) \
                        or Gio.content_type_is_mime_type(content_type, v):
                    return True
        return False


class Request:
    def __init__(self):
        self.mode = 'open'           # open | save | folder
        self.title = None
        self.parent = None           # 'x11:hex' or int
        self.multiple = False
        self.filters = []
        self.current_filter = 0
        self.current_folder = None   # path
        self.current_name = None
        self.current_file = None     # path (save: preselect existing file)
        self.accept_label = None
        self.choices = []            # [(id, label, [(key, label)], default)]
        self.branch = None           # a registry key: "Export range" is shown
        self.overwrite_confirm = True
        self.modal = True

    def default_title(self):
        return {'open': 'Open', 'save': 'Save As', 'folder': 'Browse for Folder'}.get(self.mode, 'Open')


    def window_title(self):
        # Firefox: "Enter name of file to save to… - Page - Microsoft Internet Explorer" -> "Save As"
        t = re.sub(r' - .*(Microsoft Internet Explorer|Outlook Express)$', '', self.title or '')
        return self.default_title() if not t or t.startswith('Enter name of file to save to') else t


class Result:
    def __init__(self, ok=False):
        self.ok = ok
        self.paths = []              # absolute paths (or uris for non-local)
        self.uris = []
        self.filter_index = -1
        self.choices = []            # [(id, value)]

    def set_paths(self, paths):
        self.paths = list(paths)
        self.uris = [Gio.File.new_for_commandline_arg(p).get_uri() if '://' not in p else p for p in paths]
