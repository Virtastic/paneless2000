/* ment2k-gtk4app: LD_PRELOAD shim for the few GTK4 programs in the image (simple-scan, transmission-gtk).
 * Loaded only by /usr/local/lib/ment2k/linuxapps/launch, never globally.
 *  1. No client-side decorations: a libadwaita window never becomes "client decorated", so marco draws the
 *     Windows 2000 title bar. (libadwaita calls gtk_window_set_titlebar() with an empty hidden widget.)
 *     AdwHeaderBars inside such a window lose their window buttons and title: marco shows them.
 *  2. Loads /usr/share/ment2k/linuxapps/css/<app>.css on top of the MENT2K theme.
 * No headers needed: builds in the image with plain gcc.
 *   gcc -shared -fPIC -O2 -Wall -o libment2k-gtk4app.so ment2k-gtk4app.c -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>

typedef void *P;
#define REAL(ret, name, args) static ret (*real_##name) args; if (!real_##name) real_##name = dlsym (RTLD_NEXT, #name)
#define SYM(ret, name, args) ret (*name) args = dlsym (RTLD_DEFAULT, #name)

__attribute__((constructor)) static void init (void)
{
  unsetenv ("LD_PRELOAD");            /* children (help viewer, mail program) run untouched */
}

static void strip_header (P w)
{
  SYM (const char *, g_type_name_from_instance, (P));
  SYM (P, gtk_widget_get_first_child, (P));
  SYM (P, gtk_widget_get_next_sibling, (P));
  const char *n = g_type_name_from_instance (w);
  if (n && !strcmp (n, "AdwHeaderBar")) {
    SYM (void, adw_header_bar_set_show_start_title_buttons, (P, int));
    SYM (void, adw_header_bar_set_show_end_title_buttons, (P, int));
    SYM (void, adw_header_bar_set_show_title, (P, int));
    if (adw_header_bar_set_show_title) {
      adw_header_bar_set_show_start_title_buttons (w, 0);
      adw_header_bar_set_show_end_title_buttons (w, 0);
      adw_header_bar_set_show_title (w, 0);
    }
  }
  for (P c = gtk_widget_get_first_child (w); c; c = gtk_widget_get_next_sibling (c))
    strip_header (c);
}

static void on_map (P win, P data) { (void) data; strip_header (win); }

void gtk_window_set_titlebar (P window, P titlebar)
{
  REAL (void, gtk_window_set_titlebar, (P, P));
  if (titlebar) {
    SYM (const char *, g_type_name_from_instance, (P));
    SYM (P, g_object_ref_sink, (P));
    SYM (void, g_object_unref, (P));
    SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
    const char *n = g_type_name_from_instance (titlebar);
    /* the placeholder is a plain GtkBox/GtkFixed/AdwGizmo; a real header bar keeps its buttons */
    if (n && !strstr (n, "HeaderBar") && !strstr (n, "Revealer") && !strstr (n, "WindowHandle")) {
      SYM (void, g_object_set_data_full, (P, const char *, P, void (*)(P)));
      g_object_set_data_full (window, "ment2k-titlebar", g_object_ref_sink (titlebar), g_object_unref);
      g_signal_connect_data (window, "map", on_map, NULL, NULL, 0);
      return;
    }
  }
  real_gtk_window_set_titlebar (window, titlebar);
}

/* libadwaita checks that its placeholder is still the title bar */
P gtk_window_get_titlebar (P window)
{
  REAL (P, gtk_window_get_titlebar, (P));
  SYM (P, g_object_get_data, (P, const char *));
  P t = window ? g_object_get_data (window, "ment2k-titlebar") : NULL;
  return t ? t : real_gtk_window_get_titlebar (window);
}

static void on_startup (P app, P data)
{
  (void) app; (void) data;
  SYM (P, gdk_display_get_default, (void));
  SYM (P, gtk_css_provider_new, (void));
  SYM (void, gtk_css_provider_load_from_path, (P, const char *));
  SYM (void, gtk_style_context_add_provider_for_display, (P, P, unsigned));
  const char *css = getenv ("MENT2K_APP_CSS");
  if (css) css = strdup (css);
  P d = gdk_display_get_default ? gdk_display_get_default () : NULL;
  SYM (P, g_resources_lookup_data, (const char *, int, P *));
  g_resources_lookup_data ("/", 0, NULL);                 /* GLib has read the overlay list; children must not see it */
  unsetenv ("G_RESOURCE_OVERLAYS"); unsetenv ("MENT2K_APP_CSS"); unsetenv ("MENT2K_LINUXAPP");
  if (!css || !d || access (css, R_OK)) return;
  P p = gtk_css_provider_new ();
  gtk_css_provider_load_from_path (p, css);
  gtk_style_context_add_provider_for_display (d, p, 900);   /* above the app's own (600) and user (800) CSS */
}

int g_application_run (P app, int argc, char **argv)
{
  REAL (int, g_application_run, (P, int, char **));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  g_signal_connect_data (app, "startup", on_startup, NULL, NULL, 1 /* after */);
  return real_g_application_run (app, argc, argv);
}
