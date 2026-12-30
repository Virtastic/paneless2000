import sys; sys.path.insert(0, '/usr/local/lib/paneless/popups')
import popdlg
popdlg.message('Low Battery', 'You should change your battery or switch to outlet power immediately to keep from losing your work.', 'warning', on_answer=lambda *_: popdlg.Gtk.main_quit())
popdlg.Gtk.main()
