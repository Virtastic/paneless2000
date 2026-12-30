/* paneless-apps4: gives GTK4/libadwaita programs a real Windows 2000 title bar.
 * GTK4 has no module setting, so this is a GIO module: 61paneless-futureapps puts its folder in GIO_EXTRA_MODULES for the
 * desktop session, GLib loads it in every GLib program, and it does nothing unless that program uses GTK4 on X11.
 * The window asks marco for its normal frame and the header bar stays below it as a toolbar without window buttons and
 * title (hidden when nothing else is in it). Dialogs that libadwaita draws inside its window keep the theme's caption.
 * linuxapps/paneless-gtk4app.c does the same for two stock programs with LD_PRELOAD; no preload is needed here.
 * PANELESS_KEEP_CSD=1 turns it off for one program; programs run by linuxapps/launch (PANELESS_LINUXAPP) use its own shim.
 * No headers needed: builds in the image with plain gcc.
 *   gcc -shared -fPIC -O2 -Wall -o gio/libpanelessapps4.so paneless-apps4.c -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef void *P;
typedef struct { unsigned long type; long data[2]; } Value;   /* GValue */
#define SYM(ret, name, args) ret (*name) args = dlsym (RTLD_DEFAULT, #name)
#define CSS "/usr/share/paneless/futureapps/gtk4-ssd.css"

static int is (P w, const char *type)
{
  SYM (unsigned long, g_type_from_name, (const char *));
  SYM (int, g_type_check_instance_is_a, (P, unsigned long));
  unsigned long t = g_type_from_name (type);
  return t && w && g_type_check_instance_is_a (w, t);
}

/* anything in the bar besides its own boxes and an empty title? */
static int has_content (P w)
{
  SYM (P, gtk_widget_get_first_child, (P));
  SYM (P, gtk_widget_get_next_sibling, (P));
  SYM (int, gtk_widget_get_visible, (P));
  for (P c = gtk_widget_get_first_child (w); c; c = gtk_widget_get_next_sibling (c)) {
    if (!gtk_widget_get_visible (c) || is (c, "GtkWindowControls") || is (c, "AdwWindowTitle")) continue;
    if (is (c, "GtkLabel")) continue;
    if (is (c, "GtkBox") || is (c, "GtkCenterBox") || is (c, "GtkWindowHandle") || is (c, "AdwGizmo") || is (c, "AdwBin")) {
      if (has_content (c)) return 1;
    } else return 1;
  }
  return 0;
}

static int check_empty (P bar)
{
  SYM (void, gtk_widget_set_visible, (P, int));
  SYM (void, g_object_unref, (P));
  SYM (P, gtk_widget_get_parent, (P));
  if (gtk_widget_get_parent (bar) && !has_content (bar)) gtk_widget_set_visible (bar, 0);
  g_object_unref (bar);
  return 0;
}

static void strip_bar (P bar)
{
  SYM (P, g_object_get_data, (P, const char *));
  SYM (void, g_object_set_data, (P, const char *, P));
  SYM (void, g_object_set, (P, const char *, ...));
  SYM (void, g_object_get, (P, const char *, ...));
  SYM (void, g_object_unref, (P));
  SYM (P, g_object_ref, (P));
  SYM (void, gtk_widget_add_css_class, (P, const char *));
  SYM (P, gtk_label_new, (const char *));
  SYM (unsigned, g_idle_add, (P, P));
  if (g_object_get_data (bar, "paneless-ssd")) return;
  g_object_set_data (bar, "paneless-ssd", bar);
  gtk_widget_add_css_class (bar, "paneless-bar");
  P tw = NULL;
  g_object_get (bar, "title-widget", &tw, NULL);
  if (is (bar, "AdwHeaderBar")) {
    g_object_set (bar, "show-start-title-buttons", 0, "show-end-title-buttons", 0, NULL);
    if (!tw || is (tw, "AdwWindowTitle")) g_object_set (bar, "show-title", 0, NULL);
  } else {
    g_object_set (bar, "show-title-buttons", 0, NULL);
    if (!tw) g_object_set (bar, "title-widget", gtk_label_new (NULL), NULL);
  }
  if (tw) g_object_unref (tw);
  g_idle_add (check_empty, g_object_ref (bar));
}

static P find_class (P w, const char *css)
{
  SYM (P, gtk_widget_get_first_child, (P));
  SYM (P, gtk_widget_get_next_sibling, (P));
  SYM (int, gtk_widget_has_css_class, (P, const char *));
  if (gtk_widget_has_css_class (w, css)) return w;
  for (P c = gtk_widget_get_first_child (w), f; c; c = gtk_widget_get_next_sibling (c)) if ((f = find_class (c, css))) return f;
  return NULL;
}

/* Windows dialogs have no Minimize button; marco goes by the window type and the MWM functions, which GTK4 does not set */
static void dialog_type (P surface)
{
  long mwm[5] = { 3, 2 | 4 | 32 /* resize, move, close */, 1, 0, 0 };
  SYM (P, gdk_surface_get_display, (P));
  SYM (P, gdk_x11_display_get_xdisplay, (P));
  SYM (unsigned long, gdk_x11_surface_get_xid, (P));
  SYM (unsigned long, gdk_x11_get_xatom_by_name_for_display, (P, const char *));
  SYM (int, XChangeProperty, (P, unsigned long, unsigned long, unsigned long, int, int, const unsigned char *, int));
  P d = gdk_surface_get_display (surface);
  if (!XChangeProperty) return;
  unsigned long v = gdk_x11_get_xatom_by_name_for_display (d, "_NET_WM_WINDOW_TYPE_DIALOG");
  XChangeProperty (gdk_x11_display_get_xdisplay (d), gdk_x11_surface_get_xid (surface),
                   gdk_x11_get_xatom_by_name_for_display (d, "_NET_WM_WINDOW_TYPE"), 4 /* XA_ATOM */, 32, 0, (unsigned char *) &v, 1);
  v = gdk_x11_get_xatom_by_name_for_display (d, "_MOTIF_WM_HINTS");
  XChangeProperty (gdk_x11_display_get_xdisplay (d), gdk_x11_surface_get_xid (surface), v, v, 32, 0, (unsigned char *) mwm, 5);
}

static void decorate (P w)
{
  SYM (void, g_object_set_data, (P, const char *, P));
  SYM (void, g_object_get, (P, const char *, ...));
  SYM (void, g_free, (P));
  SYM (P, gtk_window_get_titlebar, (P));
  SYM (P, gtk_window_get_transient_for, (P));
  SYM (int, gtk_window_get_decorated, (P));
  SYM (P, gtk_native_get_surface, (P));
  SYM (P, gtk_widget_get_first_child, (P));
  SYM (int, gtk_widget_has_css_class, (P, const char *));
  SYM (void, gtk_widget_set_visible, (P, int));
  SYM (void, gdk_toplevel_set_decorated, (P, int));
  SYM (void, gtk_widget_add_css_class, (P, const char *));
  SYM (const char *, gtk_window_get_title, (P));
  SYM (void, gtk_window_set_title, (P, const char *));
  SYM (const char *, g_get_application_name, (void));
  P s = gtk_native_get_surface (w), alert = NULL;
  if (!gtk_window_get_decorated (w) || !is (s, "GdkX11Toplevel")) return;
  if (gtk_window_get_titlebar (w)) {
    g_object_set_data (w, "paneless-ssd", w);
    gtk_widget_add_css_class (w, "paneless-ssd");
    gdk_toplevel_set_decorated (s, 1);
    if (is (w, "AdwMessageDialog")) alert = w;
    else if (gtk_widget_has_css_class (w, "dialog-window") && is (gtk_widget_get_first_child (w), "AdwAlertDialog")) alert = gtk_widget_get_first_child (w);
  }
  if (is (w, "GtkDialog") || alert || gtk_widget_has_css_class (w, "dialog-window") || gtk_window_get_transient_for (w)) dialog_type (s);
  if (alert) {                                        /* a message box: its heading is the caption, do not show it twice */
    char *h = NULL;
    const char *t = gtk_window_get_title (w);
    g_object_get (alert, "heading", &h, NULL);
    if (h && *h && (!t || !*t || !strcmp (t, h))) {
      P bin = find_class (alert, "heading-bin");
      if (bin) gtk_widget_set_visible (bin, 0);
      if (!t || !*t) gtk_window_set_title (w, h);
    }
    g_free (h);
  }
  const char *t = gtk_window_get_title (w);
  if ((!t || !*t) && g_get_application_name ()) gtk_window_set_title (w, g_get_application_name ());
}

static void add_css (void)
{
  SYM (P, gdk_display_get_default, (void));
  SYM (P, gtk_css_provider_new, (void));
  SYM (void, gtk_css_provider_load_from_path, (P, const char *));
  SYM (void, gtk_style_context_add_provider_for_display, (P, P, unsigned));
  static int done;
  if (done++ || access (CSS, R_OK)) return;
  P p = gtk_css_provider_new ();
  gtk_css_provider_load_from_path (p, CSS);
  gtk_style_context_add_provider_for_display (gdk_display_get_default (), p, 850);   /* above the program's and the user's CSS */
}

static int on_realize (P hint, unsigned n, const Value *v, P data)
{
  (void) hint; (void) n; (void) data;
  P w = (P) v[0].data[0];
  SYM (P, g_object_get_data, (P, const char *));
  SYM (P, gtk_widget_get_root, (P));
  SYM (P, gtk_widget_get_ancestor, (P, unsigned long));
  SYM (unsigned long, g_type_from_name, (const char *));
  SYM (int, gtk_widget_has_css_class, (P, const char *));
  if (is (w, "GtkWindow")) { add_css (); decorate (w); }
  else if (is (w, "AdwHeaderBar") || is (w, "GtkHeaderBar")) {
    P root = gtk_widget_get_root (w);
    unsigned long dlg = g_type_from_name ("AdwDialog");
    /* an AdwDialog shown inside its parent's window keeps the theme's caption; one in its own window gets marco's */
    if (root && g_object_get_data (root, "paneless-ssd") &&
        (!dlg || !gtk_widget_get_ancestor (w, dlg) || gtk_widget_has_css_class (root, "dialog-window"))) strip_bar (w);
  }
  return 1;
}

static void hook (void)
{
  SYM (unsigned long, g_type_from_name, (const char *));
  SYM (unsigned, g_signal_lookup, (const char *, unsigned long));
  SYM (unsigned long, g_signal_add_emission_hook, (unsigned, unsigned, P, P, P));
  static int done;
  if (!done++) g_signal_add_emission_hook (g_signal_lookup ("realize", g_type_from_name ("GtkWidget")), 0, on_realize, NULL, NULL);
}

/* GLib calls this whenever a class gets its interfaces; GtkWindow has several, and GtkWidget is ready by then */
static void on_class (P data, unsigned long *iface)
{
  (void) data;
  SYM (const char *, g_type_name, (unsigned long));
  const char *n = g_type_name (iface[1]);
  if (n && !strcmp (n, "GtkWindow") && dlsym (RTLD_DEFAULT, "gdk_toplevel_set_decorated")) hook ();
}

/* GLib holds a lock while it loads modules: nothing here may start a class or open a file */
void g_io_panelessapps4_load (P module)
{
  SYM (void, g_type_module_use, (P));
  SYM (void, g_type_add_interface_check, (P, P));
  SYM (unsigned long, g_type_from_name, (const char *));
  SYM (P, g_type_class_peek, (unsigned long));
  if (!g_type_module_use || !g_type_add_interface_check || getenv ("PANELESS_KEEP_CSD") || getenv ("PANELESS_LINUXAPP")) return;
  g_type_module_use (module);                       /* stay loaded */
  unsigned long t = g_type_from_name ("GtkWindow");
  if (!t || !g_type_class_peek (t)) g_type_add_interface_check (NULL, on_class);
  else if (dlsym (RTLD_DEFAULT, "gdk_toplevel_set_decorated")) hook ();
}
void g_io_panelessapps4_unload (P module) { (void) module; }
char **g_io_panelessapps4_query (void) { return NULL; }
