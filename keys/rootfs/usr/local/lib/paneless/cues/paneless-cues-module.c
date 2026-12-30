/* PANELESS cues: three switches of Control Panel, in every GTK3 program.
 *
 *   always=1     Display > Effects > "Hide keyboard navigation indicators until I use the Alt key" is cleared (SPI_SETKEYBOARDCUES), and
 *   keyboard=1   Accessibility > Keyboard > "Show extra keyboard help in programs" (SPI_SETKEYBOARDPREF): the underlined letters and the
 *                dotted focus rectangle are there all the time, not only after Alt, Tab or an arrow key
 *   snap=1       Mouse > Motion > "Move pointer to the default button in dialog boxes" (SPI_SETSNAPTODEFBUTTON): the pointer jumps to the
 *                middle of the default button of a dialog that opens and has the keyboard. Once; after that it belongs to the user
 *
 * They stand in ~/.config/paneless/cues, one a line; no file = Windows 2000's defaults (all off), and nothing here does anything. The file is
 * looked at whenever a window opens or gets the keyboard, so a change reaches running programs without a restart.
 * Loaded through GTK3_MODULES (/etc/X11/Xsession.d/68paneless-cues), LibreOffice included. PANELESS_NO_CUES=1 turns it off.
 * Build: gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-cues.so paneless-cues-module.c $(pkg-config --libs gtk+-3.0) */
#define GDK_DISABLE_DEPRECATION_WARNINGS
#include <gtk/gtk.h>
#include <gmodule.h>
#include <glib/gstdio.h>
#include <stdlib.h>
#include <string.h>

static gboolean always, snap;
static GQuark q_seen, q_snap, q_busy;

static gboolean
on (const gchar *text, const gchar *key)
{
  const gchar *p = strstr (text, key);
  return p && (p == text || p[-1] == '\n') && atoi (p + strlen (key)) != 0;
}

static gboolean          /* TRUE: "always" has changed */
read_settings (void)
{
  static gchar *path;
  static gint64 stamp = -1;
  gboolean was = always;
  gchar *text = NULL;
  GStatBuf st;
  gint64 now;

  if (!path)
    path = g_build_filename (g_get_user_config_dir (), "paneless", "cues", NULL);
  now = g_stat (path, &st) == 0 ? st.st_mtim.tv_sec * G_GINT64_CONSTANT (1000000000) + st.st_mtim.tv_nsec : 0;
  if (now == stamp)
    return FALSE;
  stamp = now;
  always = snap = FALSE;
  if (now && g_file_get_contents (path, &text, NULL, NULL)) {
    always = on (text, "always=") || on (text, "keyboard=");
    snap = on (text, "snap=");
    g_free (text);
  }
  return was != always;
}

/* ------------------------------------------------------------------ letters and focus rectangle that stay */
static void
show_cues (GtkWindow *win)
{
  if (g_object_get_qdata (G_OBJECT (win), q_busy))
    return;
  g_object_set_qdata (G_OBJECT (win), q_busy, GINT_TO_POINTER (1));
  gtk_window_set_mnemonics_visible (win, FALSE);         /* off and on: GTK hides those of a menu bar on their own, without telling the window */
  gtk_window_set_mnemonics_visible (win, TRUE);
  if (!gtk_window_get_focus_visible (win))
    gtk_window_set_focus_visible (win, TRUE);
  g_object_set_qdata (G_OBJECT (win), q_busy, NULL);
}

static gboolean
again (gpointer win)
{
  g_object_set_qdata (win, q_seen, GINT_TO_POINTER (1));
  if (always && gtk_widget_get_mapped (win))
    show_cues (win);
  return G_SOURCE_REMOVE;
}

static void
changed (GObject *win, GParamSpec *ps, gpointer data)
{
  if (!always || g_object_get_qdata (win, q_busy) || g_object_get_qdata (win, q_seen) == GINT_TO_POINTER (2))
    return;
  g_object_set_qdata (win, q_seen, GINT_TO_POINTER (2)); /* GTK is still busy hiding them: right after that, before the next frame */
  g_idle_add_full (G_PRIORITY_HIGH, again, g_object_ref (win), g_object_unref);
}

static void
look_again (void)
{
  if (!read_settings ())
    return;
  GList *l = gtk_window_list_toplevels ();
  for (GList *i = l; i; i = i->next)
    if (g_object_get_qdata (i->data, q_seen) && gtk_widget_get_mapped (i->data)) {
      if (always)
        show_cues (i->data);
      else
        gtk_window_set_mnemonics_visible (i->data, FALSE);
    }
  g_list_free (l);
}

/* ------------------------------------------------------------------ the pointer jumps to the default button */
typedef struct { GtkWidget *win; gint tries, x, y; } Jump;

static GtkWidget *
default_button (GtkWidget *win)
{
  GtkWidget *f = gtk_window_get_focus (GTK_WINDOW (win)), *d = gtk_window_get_default_widget (GTK_WINDOW (win));
  if (GTK_IS_BUTTON (f) && !GTK_IS_TOGGLE_BUTTON (f) && gtk_widget_get_can_default (f))       /* a push button with the focus is the default one */
    d = f;
  return GTK_IS_BUTTON (d) && gtk_widget_get_mapped (d) && gtk_widget_is_sensitive (d) ? d : NULL;
}

static gboolean
jump (gpointer data)
{
  Jump *j = data;
  GtkWidget *b;
  GdkWindow *w;
  gint x, y, ox, oy;

  if (!gtk_widget_get_mapped (j->win) || ++j->tries > 20)
    goto done;
  b = default_button (j->win);
  w = gtk_widget_get_window (j->win);
  if (!w || !gtk_window_is_active (GTK_WINDOW (j->win)))
    return G_SOURCE_CONTINUE;
  if (!b)
    goto done;                                           /* it has none */
  gtk_widget_translate_coordinates (b, j->win, gtk_widget_get_allocated_width (b) / 2, gtk_widget_get_allocated_height (b) / 2, &x, &y);
  gdk_window_get_origin (w, &ox, &oy);
  x += ox;
  y += oy;
  if (x != j->x || y != j->y) {                          /* the window manager is still putting it into its place */
    j->x = x;
    j->y = y;
    return G_SOURCE_CONTINUE;
  }
  gdk_device_warp (gdk_seat_get_pointer (gdk_display_get_default_seat (gtk_widget_get_display (j->win))), gtk_widget_get_screen (j->win), x, y);
done:
  g_object_unref (j->win);
  g_free (j);
  return G_SOURCE_REMOVE;
}

/* ------------------------------------------------------------------ every window */
static void
closed (GtkWidget *win, gpointer data)                   /* shown again, it is a new dialog */
{
  g_object_set_qdata (G_OBJECT (win), q_snap, NULL);
}

static gboolean
map_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *w = g_value_get_object (&pv[0]);

  if (!GTK_IS_WINDOW (w) || GTK_IS_OFFSCREEN_WINDOW (w))
    return TRUE;
  look_again ();
  if (!g_object_get_qdata (G_OBJECT (w), q_seen)) {
    g_object_set_qdata (G_OBJECT (w), q_seen, GINT_TO_POINTER (1));
    g_signal_connect (w, "notify::mnemonics-visible", G_CALLBACK (changed), NULL);
    g_signal_connect (w, "notify::focus-visible", G_CALLBACK (changed), NULL);
    g_signal_connect (w, "unmap", G_CALLBACK (closed), NULL);
  }
  if (always)
    show_cues (GTK_WINDOW (w));
  if (snap && gtk_window_get_window_type (GTK_WINDOW (w)) == GTK_WINDOW_TOPLEVEL && !g_object_get_qdata (G_OBJECT (w), q_snap)) {
    Jump *j = g_new0 (Jump, 1);
    g_object_set_qdata (G_OBJECT (w), q_snap, GINT_TO_POINTER (1));
    j->win = g_object_ref (w);
    j->x = j->y = G_MININT;
    g_timeout_add (50, jump, j);
  }
  return TRUE;
}

static gboolean
focus_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  if (GTK_IS_WINDOW (g_value_get_object (&pv[0])))
    look_again ();
  return TRUE;
}

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  if (q_seen || g_getenv ("PANELESS_NO_CUES"))
    return;
  q_seen = g_quark_from_static_string ("paneless-cues-seen");
  q_snap = g_quark_from_static_string ("paneless-cues-snap");
  q_busy = g_quark_from_static_string ("paneless-cues-busy");
  g_type_class_ref (GTK_TYPE_WINDOW);
  g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, map_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("focus-in-event", GTK_TYPE_WIDGET), 0, focus_hook, NULL, NULL);
}

G_MODULE_EXPORT const gchar *
g_module_check_init (GModule *module)
{
  g_module_make_resident (module);
  return NULL;
}
