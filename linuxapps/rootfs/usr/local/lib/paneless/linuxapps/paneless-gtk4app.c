/* paneless-gtk4app: LD_PRELOAD shim for the few GTK4 programs in the image (simple-scan, transmission-gtk).
 * Loaded only by /usr/local/lib/paneless/linuxapps/launch, never globally.
 *  1. No client-side decorations: a libadwaita window never becomes "client decorated", so marco draws the
 *     Windows 2000 title bar. (libadwaita calls gtk_window_set_titlebar() with an empty hidden widget.)
 *     AdwHeaderBars inside such a window lose their window buttons and title: marco shows them.
 *  2. Loads /usr/share/paneless/linuxapps/css/<app>.css on top of the PANELESS theme.
 *  3. simple-scan: libadwaita's message sheets become Windows 2000 message boxes (picture, text, buttons side by side), the About
 *     page becomes the About box of all programs (winver), Help opens Windows Help instead of a search for a help viewer.
 * No headers needed: builds in the image with plain gcc.
 *   gcc -shared -fPIC -O2 -Wall -o libpaneless-gtk4app.so paneless-gtk4app.c -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>

typedef void *P;
#define REAL(ret, name, args) static ret (*real_##name) args; if (!real_##name) real_##name = dlsym (RTLD_NEXT, #name)
#define SYM(ret, name, args) ret (*name) args = dlsym (RTLD_DEFAULT, #name)

static char app[32];                                           /* $PANELESS_LINUXAPP */
static const char *title (void) { return !strcmp (app, "simple-scan") ? "Document Scanner" : "Windows"; }

__attribute__((constructor)) static void init (void)
{
  const char *a = getenv ("PANELESS_LINUXAPP");
  if (a) strncpy (app, a, sizeof app - 1);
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
      g_object_set_data_full (window, "paneless-titlebar", g_object_ref_sink (titlebar), g_object_unref);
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
  P t = window ? g_object_get_data (window, "paneless-titlebar") : NULL;
  return t ? t : real_gtk_window_get_titlebar (window);
}

/* --- message sheets --- */
static void run (const char *const *argv)
{
  SYM (int, g_spawn_async, (const char *, const char *const *, P, int, P, P, P, P *));
  g_spawn_async (NULL, argv, NULL, 4 /* SEARCH_PATH */, NULL, NULL, NULL, NULL);
}

typedef struct { char id[4][24], label[4][64]; int n; } Answers;

void adw_message_dialog_add_response (P d, const char *id, const char *label)
{
  REAL (void, adw_message_dialog_add_response, (P, const char *, const char *));
  SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data_full, (P, const char *, P, void (*)(P)));
  real_adw_message_dialog_add_response (d, id, label);
  Answers *a = g_object_get_data (d, "paneless-answers");
  if (!a) { a = calloc (1, sizeof *a); g_object_set_data_full (d, "paneless-answers", a, free); }
  if (a->n < 4) { snprintf (a->id[a->n], 24, "%s", id); snprintf (a->label[a->n], 64, "%s", label); }
  a->n++;
}

static void answer (P box, const char *id)
{
  SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data, (P, const char *, P));
  SYM (void, adw_message_dialog_response, (P, const char *)); SYM (void, gtk_window_destroy, (P)); SYM (P, g_object_ref, (P)); SYM (void, g_object_unref, (P));
  P d = g_object_get_data (box, "paneless-dialog");
  if (!d) return;
  g_object_set_data (box, "paneless-dialog", NULL);             /* one answer only */
  char *keep = strdup (id); g_object_ref (d);
  gtk_window_destroy (box); adw_message_dialog_response (d, keep); g_object_unref (d); free (keep);
}

static void clicked (P button, P box) { SYM (P, g_object_get_data, (P, const char *)); answer (box, g_object_get_data (button, "paneless-id")); }
static int closed (P box, P data) { SYM (P, g_object_get_data, (P, const char *)); (void) data; answer (box, g_object_get_data (box, "paneless-id")); return 1; }
static int on_key (P ctl, unsigned key, unsigned code, unsigned mods, P box) { (void) ctl; (void) code; (void) mods;
  SYM (P, g_object_get_data, (P, const char *));
  if (key == 0xff1b) { closed (box, NULL); return 1; }
  char letter[] = { 'k', key >= 'A' && key <= 'Z' ? key + 32 : key < 128 ? key : 0, 0 };      /* the underlined letter alone answers, as in every message box */
  const char *id = letter[1] ? g_object_get_data (box, letter) : NULL;
  if (id && !(mods & 12)) { answer (box, id); return 1; }
  return 0;
}

static int message_box (P d)
{
  SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data_full, (P, const char *, P, void (*)(P))); SYM (void, g_object_set_data, (P, const char *, P));
  SYM (const char *, adw_message_dialog_get_heading, (P)); SYM (const char *, adw_message_dialog_get_body, (P)); SYM (const char *, adw_message_dialog_get_close_response, (P));
  SYM (P, gtk_window_new, (void)); SYM (void, gtk_window_set_title, (P, const char *)); SYM (void, gtk_window_set_modal, (P, int)); SYM (void, gtk_window_set_resizable, (P, int));
  SYM (void, gtk_window_set_transient_for, (P, P)); SYM (P, gtk_window_get_transient_for, (P)); SYM (void, gtk_window_set_child, (P, P)); SYM (void, gtk_window_present, (P));
  SYM (void, gtk_window_set_default_widget, (P, P)); SYM (int, gtk_widget_grab_focus, (P)); SYM (void, gtk_widget_add_css_class, (P, const char *));
  SYM (P, gtk_box_new, (int, int)); SYM (void, gtk_box_append, (P, P)); SYM (P, gtk_image_new_from_icon_name, (const char *)); SYM (void, gtk_image_set_pixel_size, (P, int));
  SYM (P, gtk_label_new, (const char *)); SYM (void, gtk_label_set_wrap, (P, int)); SYM (void, gtk_label_set_max_width_chars, (P, int)); SYM (void, gtk_label_set_xalign, (P, float));
  SYM (P, gtk_button_new_with_mnemonic, (const char *)); SYM (void, gtk_widget_set_halign, (P, int)); SYM (void, gtk_widget_set_valign, (P, int));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int)); SYM (P, gtk_event_controller_key_new, (void)); SYM (void, gtk_widget_add_controller, (P, P));
  SYM (P, g_object_ref, (P)); SYM (void, g_object_unref, (P));
  Answers *a = g_object_get_data (d, "paneless-answers");
  if (!a || a->n < 1 || a->n > 4 || g_object_get_data (d, "paneless-shown")) return 0;
  const char *head = adw_message_dialog_get_heading (d), *body = adw_message_dialog_get_body (d), *icon = "dialog-warning", *esc = NULL, *def = NULL;
  char *text = NULL; int order[4] = { 0, 1, 2, 3 }, yesno = 0;
  #define HAS(x) (!strcmp (a->id[0], x) || (a->n > 1 && !strcmp (a->id[1], x)) || (a->n > 2 && !strcmp (a->id[2], x)))
  #define AT(x) (!strcmp (a->id[0], x) ? 0 : !strcmp (a->id[1], x) ? 1 : 2)
  if (asprintf (&text, "%s%s%s", head ? head : "", head && *head && body && *body ? "\n\n" : "", body ? body : "") < 0) return 0;
  if (a->n == 3 && HAS ("save") && HAS ("discard") && HAS ("cancel")) {          /* Yes, No, Cancel */
    order[0] = AT ("save"); order[1] = AT ("discard"); order[2] = AT ("cancel"); yesno = 1; esc = "cancel"; def = "save";
    free (text); text = strdup ("Do you want to save the scanned pages?");
  } else if (a->n == 2 && HAS ("replace") && HAS ("cancel")) { order[0] = AT ("replace"); order[1] = AT ("cancel"); yesno = 1; esc = def = "cancel"; }
  else if (a->n == 2 && HAS ("yes") && HAS ("no")) { order[0] = AT ("yes"); order[1] = AT ("no"); esc = "no"; def = "yes"; icon = "dialog-question"; }
  else if (a->n == 1) { esc = def = a->id[0]; icon = "dialog-error"; snprintf (a->label[0], 64, "OK"); }
  else { esc = adw_message_dialog_get_close_response (d); def = a->id[a->n - 1]; }
  P win = gtk_window_new (), all = gtk_box_new (1, 0), top = gtk_box_new (0, 0), row = gtk_box_new (0, 6), pic = gtk_image_new_from_icon_name (icon), label = gtk_label_new (text), hit = NULL;
  gtk_window_set_title (win, title ()); gtk_window_set_modal (win, 1); gtk_window_set_resizable (win, 0); gtk_window_set_transient_for (win, gtk_window_get_transient_for (d));
  gtk_widget_add_css_class (all, "paneless-msgbox"); gtk_widget_add_css_class (row, "paneless-answers"); gtk_image_set_pixel_size (pic, 32); gtk_widget_set_valign (pic, 1);
  int longest = 0, run_ = 0; for (const char *c = text; *c; c++) { run_ = *c == '\n' ? 0 : run_ + 1; if (run_ > longest) longest = run_; }
  gtk_label_set_wrap (label, longest > 70); gtk_label_set_max_width_chars (label, 70); gtk_label_set_xalign (label, 0); gtk_widget_set_halign (row, 3); free (text);
  gtk_box_append (top, pic); gtk_box_append (top, label); gtk_box_append (all, top); gtk_box_append (all, row); gtk_window_set_child (win, all);
  g_object_set_data_full (win, "paneless-dialog", g_object_ref (d), NULL);
  g_object_set_data_full (win, "paneless-hold", d, g_object_unref);
  g_object_set_data_full (win, "paneless-id", strdup (esc ? esc : "close"), free); g_object_set_data (d, "paneless-shown", win);
  for (int i = 0; i < a->n; i++) {
    int k = order[i];
    const char *words = yesno ? (i == 2 ? "Cancel" : i ? "_No" : "_Yes") : a->label[k], *u = strchr (words, '_');
    P b = gtk_button_new_with_mnemonic (words);
    if (u && u[1]) { char letter[] = { 'k', u[1] >= 'A' && u[1] <= 'Z' ? u[1] + 32 : u[1], 0 }; g_object_set_data_full (win, letter, strdup (a->id[k]), free); }
    gtk_widget_add_css_class (b, "paneless-push"); g_object_set_data_full (b, "paneless-id", strdup (a->id[k]), free);
    g_signal_connect_data (b, "clicked", clicked, win, NULL, 0); gtk_box_append (row, b);
    if (def && !strcmp (a->id[k], def)) hit = b;
  }
  P keys = gtk_event_controller_key_new (); g_signal_connect_data (keys, "key-pressed", on_key, win, NULL, 0); gtk_widget_add_controller (win, keys);
  g_signal_connect_data (win, "close-request", closed, NULL, NULL, 0);
  if (hit) gtk_window_set_default_widget (win, hit);
  gtk_window_present (win); if (hit) gtk_widget_grab_focus (hit);
  return 1;
}

static int is (P w, const char *type) { SYM (const char *, g_type_name_from_instance, (P)); return w && !strcmp (g_type_name_from_instance (w), type); }

void gtk_widget_show (P w)
{
  REAL (void, gtk_widget_show, (P));
  if (!(is (w, "AdwMessageDialog") && message_box (w))) real_gtk_widget_show (w);
}

static P named (P w, const char *name)
{
  SYM (const char *, gtk_widget_get_name, (P)); SYM (P, gtk_widget_get_first_child, (P)); SYM (P, gtk_widget_get_next_sibling, (P));
  if (!strcmp (gtk_widget_get_name (w), name)) return w;
  for (P c = gtk_widget_get_first_child (w); c; c = gtk_widget_get_next_sibling (c)) { P r = named (c, name); if (r) return r; }
  return NULL;
}

/* the lists of the Options window show and set what the program's own hidden rows hold */
static void tie_lists (P win)
{
  static const char *const rows[] = { "paper_size_row", "text_dpi_row", "photo_dpi_row" };
  SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data, (P, const char *, P));
  SYM (P, adw_combo_row_get_model, (P)); SYM (P, adw_combo_row_get_expression, (P)); SYM (void, gtk_drop_down_set_model, (P, P)); SYM (void, gtk_drop_down_set_expression, (P, P));
  SYM (P, g_object_bind_property, (P, const char *, P, const char *, int));
  if (g_object_get_data (win, "paneless-tied")) return;
  g_object_set_data (win, "paneless-tied", win);
  for (int i = 0; i < 3; i++) {
    char v[40]; snprintf (v, sizeof v, "v_%s", rows[i]);
    P row = named (win, rows[i]), list = named (win, v);
    if (!row || !list) continue;
    gtk_drop_down_set_expression (list, adw_combo_row_get_expression (row)); gtk_drop_down_set_model (list, adw_combo_row_get_model (row));
    g_object_bind_property (row, "selected", list, "selected", 3 /* both ways, at once */);
  }
}

void gtk_window_present (P w)
{
  REAL (void, gtk_window_present, (P));
  if (is (w, "PreferencesDialog") && !strcmp (app, "simple-scan")) tie_lists (w);
  if (is (w, "AdwMessageDialog") && message_box (w)) return;
  if (is (w, "AdwAboutWindow") && !strcmp (app, "simple-scan")) {
    SYM (void, gtk_window_destroy, (P)); static const char *const v[] = { "winver", "--gtk-about", "Document Scanner", "--icon", "org.gnome.SimpleScan", NULL };
    run (v); gtk_window_destroy (w); return;
  }
  real_gtk_window_present (w);
}

void gtk_uri_launcher_launch (P launcher, P parent, P cancellable, P ready, P data)
{
  REAL (void, gtk_uri_launcher_launch, (P, P, P, P, P));
  SYM (const char *, gtk_uri_launcher_get_uri, (P));
  const char *u = gtk_uri_launcher_get_uri (launcher);
  if (u && !strncmp (u, "help:", 5)) { const char *v[] = { "paneless-help", u, NULL }; run (v); return; }     /* its caller waits for nothing */
  real_gtk_uri_launcher_launch (launcher, parent, cancellable, ready, data);
}

/* the line and the ruler round a scanned page: Windows' dark blue instead of the program's fixed light one */
int gdk_rgba_parse (P rgba, const char *spec)
{
  REAL (int, gdk_rgba_parse, (P, const char *));
  return real_gdk_rgba_parse (rgba, spec && !strcmp (spec, "#3584e4") && !strcmp (app, "simple-scan") ? "#000080" : spec);
}

static void on_startup (P app, P data)
{
  (void) app; (void) data;
  SYM (P, gdk_display_get_default, (void));
  SYM (P, gtk_css_provider_new, (void));
  SYM (void, gtk_css_provider_load_from_path, (P, const char *));
  SYM (void, gtk_style_context_add_provider_for_display, (P, P, unsigned));
  const char *css = getenv ("PANELESS_APP_CSS");
  if (css) css = strdup (css);
  P d = gdk_display_get_default ? gdk_display_get_default () : NULL;
  SYM (P, g_resources_lookup_data, (const char *, int, P *));
  g_resources_lookup_data ("/", 0, NULL);                 /* GLib has read the overlay list; children must not see it */
  unsetenv ("G_RESOURCE_OVERLAYS"); unsetenv ("PANELESS_APP_CSS"); unsetenv ("PANELESS_LINUXAPP");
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
