import gi,sys
gi.require_version("Gtk","3.0")
from gi.repository import Gtk
t=Gtk.IconTheme.get_default(); print(Gtk.Settings.get_default().props.gtk_icon_theme_name)
for n in "document-open document-new document-print document-save document-save-as edit-copy edit-delete edit gtk-edit document-edit zoom-in zoom-out zoom-original zoom-fit-best go-previous go-next go-up go-down go-top go-bottom go-first go-last go-home media-playback-start media-skip-backward media-playback-pause object-rotate-left object-rotate-right view-fullscreen process-stop add-files-to-archive add-folder-to-archive extract-archive edit-find view-refresh".split():
    print("%-22s"%n, *["%d@%d:%s"%(s,k,(lambda i: "/".join(i.get_filename().split("/")[4:-1])+("*" if "symb" in i.get_filename() else "") if i and i.get_filename() else "-")(t.lookup_icon_for_scale(n,s,k,0))) for s,k in ((16,1),(16,2),(24,1),(24,2),(32,1),(32,2))])
