/* paneless-apps3: GTK3 module for programs installed later. Loaded first in GTK3_MODULES (61paneless-futureapps).
 *  1. Makes GTK's symbols global. Qt (its gtk3 platform theme), Java and some other programs load GTK privately; the
 *     other PANELESS modules look their symbols up globally and, without this, kill such a program at start-up
 *     ("symbol lookup error: ... undefined symbol: g_module_make_resident").
 *  2. Header-bar windows ("client-side decorations") get a real title bar: the window asks marco for its normal
 *     Windows 2000 frame, and the header bar stays below it as an ordinary toolbar, without its own window buttons and
 *     title. A header bar that held nothing else is hidden. The program's widgets are not moved or replaced.
 *     (Same idea as linuxapps/paneless-gtk4app.c, which does this for two GTK4 programs with LD_PRELOAD.)
 * PANELESS_KEEP_CSD=1 turns part 2 off for one program. No headers needed: builds in the image with plain gcc.
 *   gcc -shared -fPIC -O2 -Wall -o libpaneless-apps3.so paneless-apps3.c -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

typedef void *P;
typedef struct { unsigned long type; long data[2]; } Value;   /* GValue */
typedef struct GL { P data; struct GL *next, *prev; } GList_;
#define SYM(ret, name, args) ret (*name) args = dlsym (RTLD_DEFAULT, #name)
#define CSS "/usr/share/paneless/futureapps/gtk3-ssd.css"

__attribute__((constructor)) static void globalise (void)
{
  static const char *lib[] = { "libgmodule-2.0.so.0", "libgtk-3.so.0", NULL };
  for (int i = 0; lib[i]; i++) dlopen (lib[i], RTLD_LAZY | RTLD_GLOBAL | RTLD_NOLOAD);   /* the libraries they need follow */
}

static int is (P w, const char *type)
{
  SYM (unsigned long, g_type_from_name, (const char *));
  SYM (int, g_type_check_instance_is_a, (P, unsigned long));
  unsigned long t = g_type_from_name (type);
  return t && w && g_type_check_instance_is_a (w, t);
}

static void add_class (P w, const char *c)
{
  SYM (P, gtk_widget_get_style_context, (P));
  SYM (void, gtk_style_context_add_class, (P, const char *));
  gtk_style_context_add_class (gtk_widget_get_style_context (w), c);
}

static void on_add (P bar, P child, P data) { (void) child; (void) data; SYM (void, gtk_widget_show, (P)); gtk_widget_show (bar); }

/* a GtkHeaderBar or HdyHeaderBar inside a window that marco now decorates */
static void strip_bar (P bar)
{
  SYM (P, g_object_get_data, (P, const char *));
  SYM (void, g_object_set_data, (P, const char *, P));
  SYM (void, g_object_set, (P, const char *, ...));
  SYM (void, g_object_get, (P, const char *, ...));
  SYM (void, g_object_unref, (P));
  SYM (P, gtk_label_new, (const char *));
  SYM (GList_ *, gtk_container_get_children, (P));
  SYM (void, g_list_free, (GList_ *));
  SYM (void, gtk_widget_hide, (P));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  if (g_object_get_data (bar, "paneless-ssd")) return;
  g_object_set_data (bar, "paneless-ssd", bar);
  add_class (bar, "paneless-bar");
  P custom = NULL;
  g_object_get (bar, "custom-title", &custom, NULL);
  g_object_set (bar, "show-close-button", 0, NULL);
  GList_ *kids = gtk_container_get_children (bar);
  int n = 0;
  for (GList_ *k = kids; k; k = k->next) if (k->data != custom) n++;
  g_list_free (kids);
  if (!custom) {                                      /* only the text title: marco shows it */
    g_object_set (bar, "custom-title", gtk_label_new (NULL), NULL);
    if (!n) { gtk_widget_hide (bar); g_signal_connect_data (bar, "add", on_add, NULL, NULL, 0); }
  } else g_object_unref (custom);
}

static int on_realize (P hint, unsigned n, const Value *v, P data)
{
  (void) hint; (void) n; (void) data;
  P w = (P) v[0].data[0];
  SYM (P, g_object_get_data, (P, const char *));
  SYM (void, g_object_set_data, (P, const char *, P));
  SYM (P, gtk_window_get_titlebar, (P));
  SYM (int, gtk_window_get_decorated, (P));
  SYM (int, gtk_window_get_window_type, (P));
  SYM (P, gtk_widget_get_window, (P));
  SYM (P, gtk_widget_get_toplevel, (P));
  SYM (void, gdk_window_set_decorations, (P, int));
  SYM (void, gdk_window_set_functions, (P, int));
  if (is (w, "GtkWindow")) {
    /* Windows dialogs have no Minimize button; programs that set their own functions do so after this */
    if (is (w, "GtkDialog")) gdk_window_set_functions (gtk_widget_get_window (w), 2 | 4 | 32 /* resize, move, close */);
    if (gtk_window_get_titlebar (w) && gtk_window_get_decorated (w) && !gtk_window_get_window_type (w)) {
      g_object_set_data (w, "paneless-ssd", w);
      add_class (w, "paneless-ssd");
      gdk_window_set_decorations (gtk_widget_get_window (w), 1 /* GDK_DECOR_ALL */);
    }
  } else if (is (w, "GtkHeaderBar") || is (w, "HdyHeaderBar")) {
    if (g_object_get_data (gtk_widget_get_toplevel (w), "paneless-ssd")) strip_bar (w);
  }
  return 1;
}

static void setup (P screen)
{
  SYM (P, gtk_css_provider_new, (void));
  SYM (int, gtk_css_provider_load_from_path, (P, const char *, P *));
  SYM (void, gtk_style_context_add_provider_for_screen, (P, P, unsigned));
  SYM (unsigned long, gtk_widget_get_type, (void));
  SYM (P, g_type_class_ref, (unsigned long));
  SYM (unsigned, g_signal_lookup, (const char *, unsigned long));
  SYM (unsigned long, g_signal_add_emission_hook, (unsigned, unsigned, P, P, P));
  if (!access (CSS, R_OK)) {
    P p = gtk_css_provider_new ();
    gtk_css_provider_load_from_path (p, CSS, NULL);
    gtk_style_context_add_provider_for_screen (screen, p, 850);        /* above the program's and the user's CSS */
  }
  g_type_class_ref (gtk_widget_get_type ());
  g_signal_add_emission_hook (g_signal_lookup ("realize", gtk_widget_get_type ()), 0, on_realize, NULL, NULL);
}

static void opened (P mgr, P display, P data)
{
  (void) mgr; (void) data;
  SYM (P, gdk_display_get_default_screen, (P));
  static int done;
  if (!done++) setup (gdk_display_get_default_screen (display));
}

void gtk_module_init (int *argc, char ***argv)
{
  (void) argc; (void) argv;
  SYM (P, gdk_display_get_default, (void));
  SYM (P, gdk_display_manager_get, (void));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  SYM (const char *, g_getenv, (const char *));
  if (!gdk_display_get_default || g_getenv ("PANELESS_KEEP_CSD")) return;
  P d = gdk_display_get_default ();
  if (d) opened (NULL, d, NULL);
  else g_signal_connect_data (gdk_display_manager_get (), "display-opened", opened, NULL, NULL, 0);
}
