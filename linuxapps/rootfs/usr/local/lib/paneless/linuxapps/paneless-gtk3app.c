/* paneless-gtk3app: GTK3 module for the stock GTK3 programs (atril, engrampa, gimp, parole, rhythmbox, ristretto).
 * Loaded only by /usr/local/lib/paneless/linuxapps/launch.
 *  - loads $PANELESS_APP_CSS above the program's own CSS
 *  - " - " instead of the em dash in window titles
 *  - atril: "file.pdf - Document Viewer" with the program's icon (it shows the bare name and a picture of page 1),
 *    tabs above the side pane instead of a header with a menu
 *  - xfburn: "CD Writing" as title of the boxes that have none
 *  - engrampa: the box for a damaged archive has a title, says what is wrong and shows the tool's raw output only after Details >>;
 *    further options are always open, there is no unfolding part
 *    its list shows types, sizes, dates and folders as Explorer does (sizes through LD_PRELOAD), "name - Archive Manager"
 *  - both: 32 px pictures in error boxes, as Windows has
 *  - ristretto only (partly through LD_PRELOAD): blank start page, the Imaging icon and title, File > Acquire Image...
 *  - $PANELESS_TOOLBAR = "icons" (small pictures, Win2K/Office style) or "both" (large pictures with the caption below),
 *    applied to every toolbar when it is shown
 * No headers needed: builds in the image with plain gcc.
 *   gcc -shared -fPIC -O2 -Wall -o libpaneless-gtk3app.so paneless-gtk3app.c -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>

typedef void *P;
#define SYM(ret, name, args) ret (*name) args = dlsym (RTLD_DEFAULT, #name)
typedef struct { unsigned long type; long data[2]; } Value;   /* GValue */

static char app[32];                                           /* $PANELESS_LINUXAPP */
static int imaging (void) { return !strcmp (app, "ristretto"); }

__attribute__((constructor)) static void init (void)           /* LD_PRELOAD is not for child programs */
{
  const char *a = getenv ("PANELESS_LINUXAPP");
  if (a) strncpy (app, a, sizeof app - 1);
  unsetenv ("LD_PRELOAD");
}

/* --- ristretto as Win2K's Imaging (these four only take effect through LD_PRELOAD) --- */
P gtk_icon_theme_load_icon_for_scale (P theme, const char *name, int size, int scale, int flags, P *err)
{
  static P (*real) (P, const char *, int, int, int, P *);
  if (!real) real = dlsym (RTLD_NEXT, "gtk_icon_theme_load_icon_for_scale");
  if (name && size > 64 && imaging () && !strcmp (name, "org.xfce.ristretto")) {
    SYM (P, gdk_pixbuf_new, (int, int, int, int, int));
    SYM (void, gdk_pixbuf_fill, (P, unsigned));
    P p = gdk_pixbuf_new (0, 1, 8, 1, 1);
    gdk_pixbuf_fill (p, 0);
    return p;
  }
  return real (theme, name, size, scale, flags, err);
}

void gtk_window_set_icon_name (P win, const char *name)
{
  static void (*real) (P, const char *);
  if (!real) real = dlsym (RTLD_NEXT, "gtk_window_set_icon_name");
  real (win, imaging () ? "kodakimg" : name);
}

void gtk_window_set_icon (P win, P pixbuf)                      /* ristretto and atril show a thumbnail there */
{
  static void (*real) (P, P);
  if (!real) real = dlsym (RTLD_NEXT, "gtk_window_set_icon");
  if (imaging ()) gtk_window_set_icon_name (win, "kodakimg"); else if (strcmp (app, "atril")) real (win, pixbuf);
}

void gtk_window_set_title (P win, const char *t)                /* "Letter.tif - Imaging", without the [3/6] counter */
{
  static void (*real) (P, const char *);
  if (!real) real = dlsym (RTLD_NEXT, "gtk_window_set_title");
  const char *b = imaging () && t ? strrchr (t, '[') : NULL;
  if (b && b > t && b[-1] == ' ' && t[strlen (t) - 1] == ']' && strspn (b + 1, "0123456789/") == strlen (b) - 2) {
    char *n = strndup (t, b - t - 1); real (win, n); free (n);
  } else real (win, t);
}

/* --- parole (playlists and DVDs): plain black video area without the big glowing play sign --- */
P gdk_pixbuf_new_from_file (const char *file, P *err)
{
  static P (*real) (const char *, P *);
  if (!real) real = dlsym (RTLD_NEXT, "gdk_pixbuf_new_from_file");
  P p = real (file, err);
  if (p && file && !strcmp (app, "parole") && strstr (file, "/parole/pixmaps/") && strstr (file, "play.png")) {
    SYM (void, gdk_pixbuf_fill, (P, unsigned));
    gdk_pixbuf_fill (p, 0);
  }
  return p;
}

/* --- engrampa: "1,234 KB" as in Explorer (through LD_PRELOAD; without it the program's own "1.2 MB" stays) --- */
static void group (char *c, unsigned long n)                    /* digits in groups of three, as en-US has them */
{
  char d[32]; int k = 0;
  snprintf (d, sizeof d, "%lu", n);
  for (int i = 0, l = strlen (d); i < l; i++) { if (i && (l - i) % 3 == 0) c[k++] = ','; c[k++] = d[i]; }
  c[k] = 0;
}

char *g_format_size_full (unsigned long n, int flags)
{
  static char *(*real) (unsigned long, int);
  if (!real) real = dlsym (RTLD_NEXT, "g_format_size_full");
  if (strcmp (app, "engrampa")) return real (n, flags);
  char kb[44], all[44];
  group (kb, n / 1024 + (n % 1024 ? 1 : 0)); group (all, n);
  SYM (char *, g_strdup_printf, (const char *, ...));
  return flags & 1 ? g_strdup_printf ("%s KB (%s bytes)", kb, all) : g_strdup_printf ("%s KB", kb);
}

char *g_format_size (unsigned long n)
{
  static char *(*real) (unsigned long);
  if (!real) real = dlsym (RTLD_NEXT, "g_format_size");
  return strcmp (app, "engrampa") ? real (n) : g_format_size_full (n, 0);
}

int gtk_icon_size_lookup (int size, int *w, int *h)            /* its list asks for 24 px icons: 16 as Explorer's Details view */
{
  static int (*real) (int, int *, int *);
  if (!real) real = dlsym (RTLD_NEXT, "gtk_icon_size_lookup");
  return real (size == 3 && !strcmp (app, "engrampa") ? 1 : size, w, h);
}

P gtk_icon_theme_choose_icon (P theme, const char **names, int size, int flags)      /* progress box: its own picture, not Setup's */
{
  static P (*real) (P, const char **, int, int);
  static const char *const own[] = { "engrampa", NULL };
  if (!real) real = dlsym (RTLD_NEXT, "gtk_icon_theme_choose_icon");
  if (names && size >= 32 && !strcmp (app, "engrampa"))
    for (int i = 0; names[i]; i++) if (!strcmp (names[i], "package-x-generic")) { P r = real (theme, (const char **) own, size, flags); if (r) return r; break; }
  return real (theme, names, size, flags);
}

/* Explorer's names (explorer/.../shellns.py: EXT_NAMES and TYPE_NAMES) by extension; others are "XYZ File" */
static const char *const types[][2] = {
  { "txt", "Text Document" }, { "log", "Text Document" }, { "ini", "Configuration Settings" }, { "inf", "Setup Information" },
  { "bat", "MS-DOS Batch File" }, { "cmd", "Windows NT Command Script" }, { "exe", "Application" }, { "dll", "Application Extension" },
  { "sys", "System file" }, { "lnk", "Shortcut" }, { "desktop", "Shortcut" }, { "url", "Internet Shortcut" }, { "reg", "Registration Entries" },
  { "hlp", "Help File" }, { "chm", "Compiled HTML Help file" }, { "cab", "Cabinet File" }, { "wri", "Write Document" },
  { "doc", "Microsoft Word Document" }, { "xls", "Microsoft Excel Worksheet" }, { "csv", "Microsoft Excel Comma Separated Values File" },
  { "bmp", "Bitmap Image" }, { "jpg", "JPEG Image" }, { "jpeg", "JPEG Image" }, { "gif", "GIF Image" }, { "png", "PNG Image" },
  { "tif", "TIF Image" }, { "tiff", "TIF Image" }, { "ico", "Icon" }, { "htm", "HTML Document" }, { "html", "HTML Document" },
  { "css", "Cascading Style Sheet Document" }, { "wav", "Wave Sound" }, { "mp3", "MP3 Format Sound" }, { "mid", "MIDI Sequence" },
  { "avi", "Video Clip" }, { "mpg", "Movie Clip" }, { "mpeg", "Movie Clip" }, { "wmv", "Windows Media file" },
  { "pdf", "PDF Document" }, { "rtf", "Rich Text Format" }, { "ttf", "TrueType Font file" } };

static int name_col = -1, type_col = -1, path_col = -1;                    /* list store columns, read from the list itself */

static void cell_text (P col, P cell, P model, void *iter, P what)
{
  (void) col;
  SYM (void, gtk_tree_model_get, (P, void *, ...));
  SYM (void, g_object_set, (P, const char *, ...));
  SYM (void, g_free, (P));
  char *type = NULL, *name = NULL, *own = NULL, buf[24] = "File";
  const char *show = buf;
  long w = (long) what;                                       /* 1 type, 2 size, 1000 + column: folder path */
  if (w >= 1000) {                                            /* "/Docs/New" -> "Docs\New" */
    gtk_tree_model_get (model, iter, (int) (w - 1000), &own, -1);
    if (!own) return;
    for (char *c = own; *c; c++) if (*c == '/') *c = '\\';
    g_object_set (cell, "text", own + (*own == '\\'), NULL); g_free (own); return;
  }
  gtk_tree_model_get (model, iter, type_col, &type, name_col, &name, -1);
  int dir = type && !strcmp (type, "Folder");
  if (w == 2) { if (dir) g_object_set (cell, "text", "", NULL); }
  else {
    const char *e = name ? strrchr (name, '.') : NULL;
    if (dir) show = "File Folder";
    else if (e && e > name && e[1] && strlen (e) < 16) {
      unsigned i, n = sizeof types / sizeof *types;
      for (i = 0; i < n && strcasecmp (types[i][0], e + 1); i++) ;
      if (i < n) show = types[i][1];
      else { int k = 0; for (e++; *e; e++) buf[k++] = *e >= 'a' && *e <= 'z' ? *e - 32 : *e; strcpy (buf + k, " File"); }
    }
    g_object_set (cell, "text", show, NULL);
  }
  g_free (type); g_free (name);
}

static void archive_list (P view)
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (P, g_object_get_data, (P, const char *));
  SYM (void, g_object_set_data, (P, const char *, P));
  SYM (List *, gtk_tree_view_get_columns, (P));
  SYM (const char *, gtk_tree_view_column_get_title, (P));
  SYM (void, gtk_tree_view_column_set_cell_data_func, (P, P, P, P, P));
  SYM (List *, gtk_cell_layout_get_cells, (P));
  SYM (P, gtk_cell_layout_get_area, (P));
  SYM (int, gtk_cell_area_attribute_get_column, (P, P, const char *));
  SYM (const char *, g_type_name_from_instance, (P));
  SYM (void, g_object_set, (P, const char *, ...));
  P cell[5] = { 0 }, col[5] = { 0 }; int at[5];
  static const char *const want[] = { "Name", "Size", "Type", "Date Modified", "Location" };
  if (g_object_get_data (view, "paneless-list")) return;
  g_object_set_data (view, "paneless-list", view);
  for (List *l = gtk_tree_view_get_columns (view); l; l = l->next) {
    const char *t = gtk_tree_view_column_get_title (l->data);
    int i = 0; while (i < 5 && !(t && !strcmp (t, want[i]))) i++;
    for (List *c = i < 5 ? gtk_cell_layout_get_cells (l->data) : NULL; c; c = c->next)
        if (!strcmp (g_type_name_from_instance (c->data), "GtkCellRendererText")) {
          col[i] = l->data; cell[i] = c->data;
          at[i] = gtk_cell_area_attribute_get_column (gtk_cell_layout_get_area (l->data), c->data, "text");
        } else if (!strcmp (g_type_name_from_instance (c->data), "GtkCellRendererPixbuf")) g_object_set (c->data, "ypad", 0, NULL);
  }
  if (!cell[0] || !cell[1] || !cell[2] || at[0] < 0 || at[2] < 0) return;       /* another list, or a changed program: leave it */
  name_col = at[0]; type_col = at[2]; path_col = cell[4] ? at[4] : -1;
  SYM (P, gtk_widget_get_toplevel, (P)); g_object_set_data (gtk_widget_get_toplevel (view), "paneless-view", view);
  SYM (void, gtk_tree_view_column_set_fixed_width, (P, int));
  static const int width[] = { 0, 70, 150, 130, 0 };          /* so that "12/22/2026 10:51 PM" fits; the user can still drag them */
  for (int i = 1; i < 4; i++) if (col[i]) gtk_tree_view_column_set_fixed_width (col[i], width[i]);
  gtk_tree_view_column_set_cell_data_func (col[2], cell[2], cell_text, (P) 1, NULL);
  gtk_tree_view_column_set_cell_data_func (col[1], cell[1], cell_text, (P) 2, NULL);
  double right = 1.0; g_object_set (cell[1], "xalign", right, NULL);
  SYM (void, gtk_tree_view_column_set_title, (P, const char *));
  if (col[4]) gtk_tree_view_column_set_title (col[4], "Path");
  if (cell[4] && at[4] >= 0) gtk_tree_view_column_set_cell_data_func (col[4], cell[4], cell_text, (P) (long) (1000 + at[4]), NULL);
}

/* Extracting over files that are there: the program either replaces them all or leaves them all out, both without a word,
 * and the Windows 2000 folder window has no box for it. Ask, when it reads that box after Extract was clicked. */
static P by_name (P w, const char *id)
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_container_get_children, (P)); SYM (unsigned long, gtk_container_get_type, (void));
  SYM (unsigned long, gtk_buildable_get_type, (void)); SYM (const char *, gtk_buildable_get_name, (P));
  SYM (int, g_type_check_instance_is_a, (P, unsigned long)); SYM (void, g_list_free, (P));
  if (!w) return NULL;
  const char *n = g_type_check_instance_is_a (w, gtk_buildable_get_type ()) ? gtk_buildable_get_name (w) : NULL;
  if (n && !strcmp (n, id)) return w;
  if (!g_type_check_instance_is_a (w, gtk_container_get_type ())) return NULL;
  List *all = gtk_container_get_children (w); P found = NULL;
  for (List *l = all; l && !found; l = l->next) found = by_name (l->data, id);
  g_list_free (all); return found;
}

int gtk_toggle_button_get_active (P b)
{
  static int (*real) (P);
  if (!real) real = dlsym (RTLD_NEXT, "gtk_toggle_button_get_active");
  SYM (const char *, gtk_buildable_get_name, (P));
  if (strcmp (app, "engrampa") || !b || name_col < 0 || path_col < 0) return real (b);
  const char *id = gtk_buildable_get_name (b);
  if (!id || strcmp (id, "overwrite_checkbutton")) return real (b);
  SYM (P, gtk_widget_get_toplevel, (P)); SYM (P, g_signal_get_invocation_hint, (P));
  SYM (P, g_object_get_data, (P, const char *)); SYM (char *, gtk_file_chooser_get_filename, (P)); SYM (void, g_free, (P));
  SYM (P, gtk_tree_view_get_model, (P)); SYM (P, gtk_tree_view_get_selection, (P)); SYM (int, gtk_tree_selection_iter_is_selected, (P, void *));
  SYM (int, gtk_tree_model_get_iter_first, (P, void *)); SYM (int, gtk_tree_model_iter_next, (P, void *));
  SYM (void, gtk_tree_model_get, (P, void *, ...));
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_window_list_toplevels, (void)); SYM (int, gtk_window_is_active, (P)); SYM (void, g_list_free, (P)); SYM (void, g_object_set_data, (P, const char *, P));
  P dlg = gtk_widget_get_toplevel (b), win = NULL;
  if (!g_signal_get_invocation_hint (dlg)) {                  /* only being set up: remember whose Extract was clicked */
    List *all = gtk_window_list_toplevels ();
    for (List *l = all; l; l = l->next) if (g_object_get_data (l->data, "paneless-view") && (!win || gtk_window_is_active (l->data))) win = l->data;
    g_list_free (all); g_object_set_data (dlg, "paneless-win", win); return real (b);
  }
  win = g_object_get_data (dlg, "paneless-win");
  P view = win ? g_object_get_data (win, "paneless-view") : NULL, model = view ? gtk_tree_view_get_model (view) : NULL;
  if (!model) return real (b);
  char *to = gtk_file_chooser_get_filename (dlg), first[256] = "";
  if (!to) return real (b);
  P sel = by_name (dlg, "selected_files_radiobutton"); int chosen = sel && real (sel), n = 0; long it[8];
  for (int ok = gtk_tree_model_get_iter_first (model, it); ok; ok = gtk_tree_model_iter_next (model, it)) {
    char *name = NULL, *path = NULL, *full = NULL;
    if (chosen && !gtk_tree_selection_iter_is_selected (gtk_tree_view_get_selection (view), it)) continue;
    gtk_tree_model_get (model, it, name_col, &name, path_col, &path, -1);
    if (name && asprintf (&full, "%s/%s/%s", to, path ? path : "", name) > 0 && !access (full, F_OK) && !n++) snprintf (first, sizeof first, "%s", name);
    free (full); g_free (name); g_free (path);
  }
  g_free (to);
  if (!n) return real (b);
  SYM (P, gtk_message_dialog_new, (P, int, int, int, const char *, ...)); SYM (int, gtk_dialog_run, (P));
  SYM (void, gtk_window_set_title, (P, const char *)); SYM (void, gtk_widget_destroy, (P));
  P m = n == 1 ? gtk_message_dialog_new (win, 3, 2, 4, "This folder already contains a file named '%s'.\n\nWould you like to replace the existing file?\n\nIf you click No, the existing file is kept.", first)
               : gtk_message_dialog_new (win, 3, 2, 4, "This folder already contains %d of these files.\n\nWould you like to replace the existing files?\n\nIf you click No, the existing files are kept.", n);
  gtk_window_set_title (m, "Confirm File Replace");
  int yes = gtk_dialog_run (m) == -8;                         /* Yes; closing the box is No */
  gtk_widget_destroy (m);
  return yes;
}

static void acquire (P item, P data)
{
  (void) item; (void) data;
  SYM (int, g_spawn_command_line_async, (const char *, P *));
  g_spawn_command_line_async ("simple-scan", NULL);
}

/* File > Acquire Image..., as in Imaging (it opens the scanning program) */
static void add_acquire (P menubar)
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_container_get_children, (P));
  SYM (P, gtk_menu_item_get_submenu, (P));
  SYM (P, gtk_menu_item_new_with_mnemonic, (const char *));
  SYM (void, gtk_menu_shell_insert, (P, P, int));
  SYM (void, gtk_widget_show, (P));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  List *l = gtk_container_get_children (menubar);
  P menu = l ? gtk_menu_item_get_submenu (l->data) : NULL;
  if (!menu || access ("/usr/bin/simple-scan", X_OK)) return;
  P it = gtk_menu_item_new_with_mnemonic ("Ac_quire Image...");
  g_signal_connect_data (it, "activate", acquire, NULL, NULL, 0);
  gtk_menu_shell_insert (menu, it, 2);                     /* after Open... (0 is the hidden tear-off row) */
  gtk_widget_show (it);
}

/* "a.pdf (em dash) Title of the text" or "a.pdf (em dash) Password Required" -> "a.pdf - Document Viewer" */
static void viewer_title (P win, const char *t)
{
  SYM (void, gtk_window_set_title, (P, const char *)); SYM (const char *, g_type_name_from_instance, (P));
  static const char name[] = "Document Viewer", end[] = " - Document Viewer";
  size_t l = strlen (t), e = sizeof end - 1;
  if (strcmp (g_type_name_from_instance (win), "EvWindow")) { if (!*t) gtk_window_set_title (win, name); return; }
  if (!strcmp (t, name) || (l > e && !strcmp (t + l - e, end))) return;
  const char *d = strstr (t, " \xe2\x80\x94 ");
  if (d) l = d - t;
  if (!l || !strncmp (t, "Atril Document Viewer", l)) { gtk_window_set_title (win, name); return; }
  char *n = malloc (l + e + 1); memcpy (n, t, l); strcpy (n + l, end);
  gtk_window_set_title (win, n); free (n);
}

static void on_title (P win, P pspec, P data)
{
  (void) pspec; (void) data;
  SYM (const char *, gtk_window_get_title, (P));
  SYM (void, gtk_window_set_title, (P, const char *));
  const char *t = gtk_window_get_title (win);
  if (t && !strcmp (app, "atril")) { viewer_title (win, t); return; }
  if ((!t || !*t) && !strcmp (app, "engrampa")) { gtk_window_set_title (win, "Archive Manager"); return; }
  if ((!t || !*t || !strcmp (t, "Windows") || !strcmp (t, "Xfburn")) && !strcmp (app, "xfburn")) { gtk_window_set_title (win, "CD Writing"); return; }
  SYM (const char *, g_type_name_from_instance, (P));
  if (!strcmp (app, "engrampa") && !strcmp (g_type_name_from_instance (win), "FrWindow") && !strstr (t, "Archive Manager")) {
    size_t l = strlen (t); while (l && t[l - 1] == ' ') l--;
    char *n = malloc (l + 24); memcpy (n, t, l); strcpy (n + l, " - Archive Manager");
    gtk_window_set_title (win, n); free (n); return;
  }
  const char *d = t ? strstr (t, "\xe2\x80\x94") : NULL;
  if (!d) { d = t ? strstr (t, " \xe2\x80\x93 ") : NULL; if (d) d++; }        /* en dash between spaces (GIMP) */
  if (!d) return;
  char *n = strdup (t); size_t i = d - t;
  n[i] = '-'; memmove (n + i + 1, n + i + 3, strlen (n + i + 3) + 1);
  gtk_window_set_title (win, n); free (n);
}

static int on_window (P hint, unsigned n, const Value *v, P data)
{
  (void) hint; (void) n; (void) data;
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  SYM (P, g_object_get_data, (P, const char *));
  SYM (void, g_object_set_data, (P, const char *, P));
  SYM (int, g_type_check_instance_is_a, (P, unsigned long));
  SYM (unsigned long, gtk_window_get_type, (void));
  SYM (const char *, g_type_name_from_instance, (P));
  P w = (P) v[0].data[0];
  if (imaging () && !strcmp (g_type_name_from_instance (w), "GtkMenuBar") && !g_object_get_data (w, "paneless-title")) {
    g_object_set_data (w, "paneless-title", w); add_acquire (w); return 1;
  }
  if (!g_type_check_instance_is_a (w, gtk_window_get_type ()) || g_object_get_data (w, "paneless-title")) return 1;
  g_object_set_data (w, "paneless-title", w);
  if (!strcmp (app, "atril")) { SYM (void, g_set_application_name, (const char *)); g_set_application_name ("Document Viewer"); }
  if (imaging ()) gtk_window_set_icon_name (w, "kodakimg");
  g_signal_connect_data (w, "notify::title", on_title, NULL, NULL, 0);
  on_title (w, NULL, NULL);
  return 1;
}

static void plain_label (P label, P pspec, P data)            /* Windows 2000 boxes have no bold headings */
{
  (void) pspec; (void) data;
  SYM (const char *, gtk_label_get_label, (P)); SYM (const char *, gtk_label_get_text, (P));
  SYM (int, gtk_label_get_use_markup, (P)); SYM (void, gtk_label_set_text, (P, const char *));
  const char *l = gtk_label_get_label (label), *home = getenv ("HOME"), *h;
  if (l && home && home[0] == '/' && home[1] && (h = strstr (l, home)) && h[strlen (home)] == '/' && !gtk_label_get_use_markup (label)) {
    char *s = strdup (l), *a = s + (h - l), *b = a + strlen (home) + 1;               /* "/home/User/My Documents/Docs" -> "My Documents\Docs" */
    memmove (a, b, strlen (b) + 1);
    for (; *a && *a != '"' && *a != '\'' && *a != '\n'; a++) if (*a == '/') *a = '\\';
    gtk_label_set_text (label, s); free (s); return;
  }
  SYM (void, gtk_label_set_attributes, (P, P)); SYM (P, gtk_label_get_attributes, (P)); SYM (P, gtk_widget_get_toplevel, (P));
  SYM (const char *, gtk_window_get_title, (P)); SYM (void, gtk_label_set_markup, (P, const char *)); SYM (const char *, g_type_name_from_instance, (P));
  if (gtk_label_get_attributes (label)) gtk_label_set_attributes (label, NULL);
  P top = gtk_widget_get_toplevel (label);
  const char *title = strcmp (g_type_name_from_instance (top), "GtkDialog") ? NULL : gtk_window_get_title (top), *end = title ? strstr (title, " Properties") : NULL;
  if (l && end) {                                             /* Properties: "ZIP File", "My Documents" */
    const char *dot = end; while (dot > title && *dot != '.') dot--;
    if (!strncmp (l, "application/", 12) && *dot == '.' && end - dot < 12) {
      char b[24]; int k = 0;
      for (dot++; dot < end; dot++) b[k++] = *dot >= 'a' && *dot <= 'z' ? *dot - 32 : *dot;
      strcpy (b + k, " File"); gtk_label_set_text (label, b); return;
    }
    if (home && home[0] == '/' && home[1] && !strncmp (l, "<a ", 3) && (h = strchr (l, '>')) && !strncmp (h + 1, home, strlen (home)) && h[1 + strlen (home)] == '/') {
      char *s = strdup (l), *a = s + (h - l) + 1, *b = a + strlen (home) + 1;
      memmove (a, b, strlen (b) + 1);
      for (; *a && *a != '<'; a++) if (*a == '/') *a = '\\';
      gtk_label_set_markup (label, s); free (s); return;
    }
  }
  if (!l || !gtk_label_get_use_markup (label) || strstr (l, "<a ") || !(strstr (l, "<b>") || strstr (l, "bold") || (!strcmp (app, "atril") && strstr (l, "</")))) return;
  char *s = strdup (gtk_label_get_text (label)); gtk_label_set_text (label, s); free (s);
}

static void box_buttons (P box)                              /* no pictures on the buttons, and Cancel is the last one */
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_container_get_children, (P)); SYM (void, g_list_free, (P)); SYM (int, g_type_check_instance_is_a, (P, unsigned long));
  SYM (unsigned long, gtk_button_get_type, (void)); SYM (const char *, gtk_button_get_label, (P)); SYM (void, gtk_button_set_image, (P, P));
  SYM (void, gtk_box_reorder_child, (P, P, int));
  List *all = gtk_container_get_children (box); int cancel_first = 0, n = 0;
  for (List *l = all; l; l = l->next, n++) {
    if (!g_type_check_instance_is_a (l->data, gtk_button_get_type ())) { cancel_first = 0; break; }
    const char *t = gtk_button_get_label (l->data);
    if (!t) continue;
    gtk_button_set_image (l->data, NULL);
    if (!n && (!strcmp (t, "_Cancel") || !strcmp (t, "Cancel") || !strcmp (t, "gtk-cancel"))) cancel_first = 1;
  }
  if (cancel_first) for (List *l = all; l; l = l->next) gtk_box_reorder_child (box, l->data, 0);
  g_list_free (all);
}

static P find_type (P w, const char *type, const char *start) /* first widget of that type (a label that begins with start) */
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_container_get_children, (P)); SYM (unsigned long, gtk_container_get_type, (void)); SYM (void, g_list_free, (P));
  SYM (int, g_type_check_instance_is_a, (P, unsigned long)); SYM (const char *, g_type_name_from_instance, (P)); SYM (const char *, gtk_label_get_text, (P));
  if (!strcmp (g_type_name_from_instance (w), type) && (!start || !strncmp (gtk_label_get_text (w), start, strlen (start)))) return w;
  if (!g_type_check_instance_is_a (w, gtk_container_get_type ())) return NULL;
  List *all = gtk_container_get_children (w); P found = NULL;
  for (List *l = all; l && !found; l = l->next) found = find_type (l->data, type, start);
  g_list_free (all); return found;
}

/* What the archive tools say, in the words of Windows 2000; anything else keeps its raw text behind Details >> */
static const char *const reasons[][2] = {
  { "Wrong password", "The password is incorrect.\n\nTo enter another password, click Password on the Edit menu, and then try again." },
  { "incorrect password", "The password is incorrect.\n\nTo enter another password, click Password on the Edit menu, and then try again." },
  { "No space left on device", "There is not enough space on the disk." },
  { "not enough space on the disk", "There is not enough space on the disk." },
  { "Permission denied", "Access is denied." }, { "Access is denied", "Access is denied." },
  { "Read-only file system", "The disk is write-protected." }, { "write-protected", "The disk is write-protected." },
  { "End-of-central-directory", "The file is not a valid archive, or it is damaged." }, { "as archive", "The file is not a valid archive, or it is damaged." },
  { "s not archive", "The file is not a valid archive, or it is damaged." }, { "not in gzip format", "The file is not a valid archive, or it is damaged." },
  { "not look like a tar", "The file is not a valid archive, or it is damaged." }, { "Headers Error", "The file is not a valid archive, or it is damaged." },
  { "Unexpected end of", "The file is not a valid archive, or it is damaged." }, { "unexpected end of file", "The file is not a valid archive, or it is damaged." },
  { "CRC Failed", "The archive is damaged." }, { "bad CRC", "The archive is damaged." }, { "not a bzip2 file", "The file is not a valid archive, or it is damaged." },
  { "format not recognized", "The file is not a valid archive, or it is damaged." } };

static void details (P button, P expander)                   /* Details >> opens the part below the buttons' row, Details << closes it */
{
  SYM (int, gtk_widget_get_visible, (P)); SYM (void, gtk_widget_set_visible, (P, int)); SYM (void, gtk_button_set_label, (P, const char *));
  SYM (void, gtk_expander_set_expanded, (P, int));
  int on = !gtk_widget_get_visible (expander);
  gtk_expander_set_expanded (expander, 1); gtk_widget_set_visible (expander, on); gtk_button_set_label (button, on ? "_Details <<" : "_Details >>");
}

static void stay_open (P expander, P pspec, P data)
{
  (void) pspec; (void) data;
  SYM (int, gtk_expander_get_expanded, (P)); SYM (void, gtk_expander_set_expanded, (P, int));
  if (!gtk_expander_get_expanded (expander)) gtk_expander_set_expanded (expander, 1);
}

static void unfolding (P expander)
{
  SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data, (P, const char *, P)); SYM (void, g_object_get, (P, const char *, ...));
  SYM (P, gtk_widget_get_toplevel, (P)); SYM (P, gtk_text_view_get_buffer, (P)); SYM (void, gtk_label_set_text, (P, const char *)); SYM (void, g_free, (P));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int)); SYM (void, gtk_expander_set_label, (P, const char *));
  SYM (void, gtk_widget_hide, (P)); SYM (void, gtk_widget_set_size_request, (P, int, int));
  SYM (const char *, gtk_label_get_text, (P)); SYM (void, gtk_label_set_max_width_chars, (P, int)); SYM (P, gtk_dialog_get_action_area, (P));
  SYM (void, gtk_button_box_set_layout, (P, int)); SYM (void, gtk_expander_set_expanded, (P, int));
  SYM (P, gtk_button_new_with_mnemonic, (const char *)); SYM (void, gtk_box_pack_end, (P, P, int, int, unsigned)); SYM (void, gtk_widget_show, (P));
  if (g_object_get_data (expander, "paneless-open")) return;
  g_object_set_data (expander, "paneless-open", expander);
  P view = find_type (expander, "GtkTextView", NULL), top = gtk_widget_get_toplevel (expander), label = NULL;
  if (!view) {                                                /* Other Options: a plain group, always open */
    gtk_expander_set_expanded (expander, 1); g_signal_connect_data (expander, "notify::expanded", stay_open, NULL, NULL, 0); return;
  }
  label = find_type (top, "GtkLabel", NULL);
  char *s = NULL; const char *why = NULL;
  g_object_get (gtk_text_view_get_buffer (view), "text", &s, NULL);
  for (unsigned i = 0; s && !why && i < sizeof reasons / sizeof *reasons; i++) if (strstr (s, reasons[i][0])) why = reasons[i][1];
  int text = s && strspn (s, " \n\t\r") < strlen (s); g_free (s);
  gtk_widget_hide (expander); gtk_expander_set_label (expander, NULL); gtk_widget_set_size_request (top, 330, -1);
  if (label) {
    gtk_label_set_max_width_chars (label, 60);
    if (why && !strncmp (why, "The password", 12)) gtk_label_set_text (label, why);
    else if (why) { char *n = NULL; if (asprintf (&n, "%s\n\n%s", gtk_label_get_text (label), why) > 0) gtk_label_set_text (label, n); free (n); }
  }
  P area = gtk_dialog_get_action_area (top);
  gtk_button_box_set_layout (area, 5 /* GTK_BUTTONBOX_CENTER */);
  if (!why && text) {
    P b = gtk_button_new_with_mnemonic ("_Details >>");
    gtk_box_pack_end (area, b, 0, 0, 0); gtk_widget_show (b); g_signal_connect_data (b, "clicked", details, expander, NULL, 0);
  }
}

/* --- atril: tabs above the side pane, as HTML Help has, instead of a header with a menu --- */
static void pane_tab (P item, P pspec, P page)
{
  (void) pspec;
  SYM (int, gtk_widget_get_sensitive, (P)); SYM (void, gtk_widget_set_visible, (P, int));
  gtk_widget_set_visible (page, gtk_widget_get_sensitive (item));       /* the program greys what this document does not have */
}

static void pane_switched (P notebook, P page, unsigned n, P sidebar)
{
  (void) notebook; (void) page; (void) n;
  SYM (void, g_object_notify, (P, const char *)); g_object_notify (sidebar, "current-page");
}

static void side_pane (P sidebar)
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_container_get_children, (P)); SYM (void, g_list_free, (P)); SYM (const char *, g_type_name_from_instance, (P));
  SYM (List *, gtk_menu_get_for_attach_widget, (P)); SYM (const char *, gtk_menu_item_get_label, (P)); SYM (void, gtk_widget_hide, (P));
  SYM (P, gtk_notebook_get_nth_page, (P, int)); SYM (void, gtk_notebook_set_tab_label_text, (P, P, const char *)); SYM (int, gtk_notebook_get_n_pages, (P));
  SYM (void, gtk_notebook_set_show_tabs, (P, int)); SYM (void, gtk_notebook_set_show_border, (P, int)); SYM (void, gtk_notebook_set_scrollable, (P, int));
  SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data, (P, const char *, P)); SYM (void, gtk_widget_set_no_show_all, (P, int));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  if (g_object_get_data (sidebar, "paneless-tabs")) return;
  List *kids = gtk_container_get_children (sidebar), *menus = gtk_menu_get_for_attach_widget (sidebar);
  P head = kids ? kids->data : NULL, book = kids && kids->next ? kids->next->data : NULL;
  g_list_free (kids);
  if (!book || !menus || strcmp (g_type_name_from_instance (book), "GtkNotebook")) return;      /* a changed program: leave it */
  List *items = gtk_container_get_children (menus->data); int n = 0, all = gtk_notebook_get_n_pages (book);
  for (List *l = items; l; l = l->next) n++;
  if (!n || n != all) { g_list_free (items); return; }
  g_object_set_data (sidebar, "paneless-tabs", sidebar); n = 0;
  for (List *l = items; l; l = l->next, n++) {
    P page = gtk_notebook_get_nth_page (book, n); const char *t = gtk_menu_item_get_label (l->data);
    gtk_notebook_set_tab_label_text (book, page, t ? t : "");
    g_signal_connect_data (l->data, "notify::sensitive", pane_tab, page, NULL, 0); pane_tab (l->data, NULL, page);
  }
  g_list_free (items);
  gtk_widget_set_no_show_all (head, 1); gtk_widget_hide (head);
  gtk_notebook_set_show_tabs (book, 1); gtk_notebook_set_show_border (book, 1); gtk_notebook_set_scrollable (book, 1);
  g_signal_connect_data (book, "switch-page", pane_switched, sidebar, NULL, 1 /* after */);
}

/* --- xfburn (CD Writing) --- */
static int inside (P w, const char *type)
{
  SYM (P, gtk_widget_get_parent, (P)); SYM (const char *, g_type_name_from_instance, (P));
  for (; w; w = gtk_widget_get_parent (w)) if (!strcmp (g_type_name_from_instance (w), type)) return 1;
  return 0;
}

static void cd_writing (P w, const char *type)
{
  SYM (void, gtk_image_get_icon_name, (P, const char **, int *)); SYM (void, gtk_image_set_from_icon_name, (P, const char *, int)); SYM (void, gtk_image_set_pixel_size, (P, int));
  SYM (P, gtk_widget_get_parent, (P)); SYM (void, gtk_widget_hide, (P)); SYM (void, gtk_widget_set_no_show_all, (P, int)); SYM (void, gtk_widget_set_valign, (P, int));
  SYM (const char *, gtk_label_get_text, (P)); SYM (void, gtk_label_set_xalign, (P, float)); SYM (void, gtk_label_set_width_chars, (P, int)); SYM (const char *, gtk_button_get_label, (P)); SYM (void, gtk_button_set_label, (P, const char *));
  static const char *const art[][2] = { { "stock_xfburn-new-data-composition", "media-optical" }, { "stock_xfburn-audio-cd", "media-optical-cd-audio" },
    { "stock_xfburn-blank-cdrw", "drive-optical" }, { "list-add", "document-open" }, { "list-remove", "edit-delete" } };
  if (!strcmp (type, "GtkImage")) {
    const char *name = NULL; int size = 0;
    gtk_image_get_icon_name (w, &name, &size);
    if (!name) return;
    if (!strcmp (name, "window-close-symbolic") && inside (w, "XfburnNotebookTab")) {       /* no button on a tab: File > Close CD */
      P b = gtk_widget_get_parent (w); gtk_widget_set_no_show_all (b, 1); gtk_widget_hide (b); return;
    }
    for (unsigned i = 0; i < sizeof art / sizeof *art; i++) if (!strcmp (name, art[i][0])) { gtk_image_set_from_icon_name (w, art[i][1], size); break; }
    if (size == 6) gtk_image_set_pixel_size (w, 32);
  } else if (!strcmp (type, "GtkLabel")) {
    if (inside (w, "XfburnWelcomeTab") && inside (w, "GtkButton")) { if (*gtk_label_get_text (w)) { gtk_label_set_xalign (w, 0); gtk_label_set_width_chars (w, 26); } else gtk_widget_hide (w); }
    plain_label (w, NULL, NULL);
  } else if (!strcmp (type, "GtkButtonBox")) box_buttons (w);
  else if (!strcmp (type, "GtkComboBox") || !strcmp (type, "GtkComboBoxText")) gtk_widget_set_valign (w, 3 /* centre: a field is 21 px high */);
  else if (!strcmp (type, "GtkButton") && inside (w, "GtkMessageDialog")) {
    const char *t = gtk_button_get_label (w); if (t && (!strcmp (t, "_Close") || !strcmp (t, "gtk-close"))) gtk_button_set_label (w, "OK");
  }
}

/* F1 and Help > Contents of the Xfce programs asked to open a web page */
void xfce_dialog_show_help (P parent, const char *program, const char *page, const char *offset)
{
  (void) parent; (void) page; (void) offset;
  SYM (int, g_spawn_async, (const char *, const char *const *, P, int, P, P, P, P *));
  char *u = NULL; if (asprintf (&u, "help:%s", program ? program : app) < 0) return;
  const char *v[] = { "paneless-help", u, NULL };
  g_spawn_async (NULL, v, NULL, 4 /* SEARCH_PATH */, NULL, NULL, NULL, NULL); free (u);
}

/* Help > About: the box of all programs, with the name the window has. (GTK's own function presents its dialog after branding's module took
   the dialog away: CD Writing ended with a Program Error there.) */
void gtk_show_about_dialog (P parent, const char *first, ...)
{
  (void) parent; (void) first;
  SYM (int, g_spawn_async, (const char *, const char *const *, P, int, P, P, P, P *));
  static const char *const names[][3] = { { "atril", "Document Viewer", "atril" }, { "engrampa", "Archive Manager", "engrampa" }, { "xfburn", "CD Writing", "stock_xfburn" },
    { "ristretto", "Imaging", "kodakimg" }, { "parole", "Windows Media Player", "org.xfce.parole" } };
  const char *v[] = { "winver", "--gtk-about", app, "--icon", app, NULL };
  for (unsigned i = 0; i < sizeof names / sizeof *names; i++) if (!strcmp (app, names[i][0])) { v[2] = names[i][1]; v[4] = names[i][2]; }
  g_spawn_async (NULL, v, NULL, 4 /* SEARCH_PATH */, NULL, NULL, NULL, NULL);
}

/* --- atril: an error is a message box, not a coloured bar; Properties and the password box are plain --- */
static void told (P box, int response, P bar)
{
  (void) response;
  SYM (void, gtk_widget_destroy, (P)); SYM (void, gtk_info_bar_response, (P, int)); SYM (void, g_object_unref, (P)); SYM (P, gtk_widget_get_parent, (P));
  gtk_widget_destroy (box);
  if (gtk_widget_get_parent (bar)) gtk_info_bar_response (bar, -7 /* Close: the program takes its bar away */);
  g_object_unref (bar);
}

static int tell (P bar)
{
  SYM (void, g_object_get, (P, const char *, ...)); SYM (P, gtk_widget_get_toplevel, (P));
  SYM (P, gtk_message_dialog_new, (P, int, int, int, const char *, ...)); SYM (void, gtk_widget_show, (P)); SYM (void, g_free, (P));
  SYM (int, pango_parse_markup, (const char *, int, unsigned, P *, char **, unsigned *, P *)); SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  SYM (void, gtk_window_set_title, (P, const char *)); SYM (int, gtk_widget_get_mapped, (P)); SYM (void, g_object_unref, (P));
  char *a = NULL, *b = NULL, *pa = NULL, *pb = NULL; int kind = 0;
  if (!gtk_widget_get_mapped (bar)) { g_object_unref (bar); return 0; }
  g_object_get (bar, "text", &a, "secondary-text", &b, "message-type", &kind, NULL);
  if (a) pango_parse_markup (a, -1, 0, NULL, &pa, NULL, NULL);
  if (b) pango_parse_markup (b, -1, 0, NULL, &pb, NULL, NULL);
  P box = gtk_message_dialog_new (gtk_widget_get_toplevel (bar), 3 /* modal, closes with it */, kind, 1 /* OK */, "%s%s%s", pa ? pa : "", pb && *pb ? "\n\n" : "", pb ? pb : "");
  gtk_window_set_title (box, "Document Viewer");
  g_signal_connect_data (box, "response", told, bar, NULL, 0); gtk_widget_show (box);
  g_free (a); g_free (b); g_free (pa); g_free (pb); return 0;
}

static void windows_path (P label)                           /* file:///home/user/a%20b.pdf -> C:\home\user\a b.pdf */
{
  SYM (const char *, gtk_label_get_text, (P)); SYM (void, gtk_label_set_text, (P, const char *)); SYM (char *, g_filename_from_uri, (const char *, char **, P *)); SYM (void, g_free, (P));
  const char *t = gtk_label_get_text (label); char *f = t && !strncmp (t, "file:///", 8) ? g_filename_from_uri (t, NULL, NULL) : NULL, *n = NULL;
  if (!f) return;
  for (char *c = f; *c; c++) if (*c == '/') *c = '\\';
  if (asprintf (&n, "C:%s", f) > 0) gtk_label_set_text (label, n);
  free (n); g_free (f);
}

/* --- atril: the Find bar has room for its result ("5 found on this page") at every window width: the field gets shorter first, then the two
   buttons lose their words (their pictures stay, with the words as a tip) --- */
static int find_fit (P bar)
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_container_get_children, (P)); SYM (void, g_list_free, (P)); SYM (const char *, g_type_name_from_instance, (P)); SYM (void, g_object_unref, (P));
  SYM (int, gtk_widget_get_allocated_width, (P)); SYM (void, gtk_widget_get_preferred_width, (P, int *, int *)); SYM (void, gtk_widget_set_size_request, (P, int, int));
  SYM (void, gtk_entry_set_width_chars, (P, int)); SYM (void, gtk_tool_item_set_is_important, (P, int)); SYM (void, gtk_tool_item_set_expand, (P, int));
  SYM (int, gtk_widget_get_visible, (P)); SYM (int, gtk_widget_get_mapped, (P)); SYM (const char *, gtk_tool_button_get_label, (P)); SYM (void, gtk_tool_item_set_tooltip_text, (P, const char *));
  P entry = find_type (bar, "GtkEntry", NULL), status = NULL, push[2] = { NULL, NULL };
  List *all = gtk_container_get_children (bar); int n = 0, room = 0, width = gtk_widget_get_allocated_width (bar) - 12;
  for (List *l = all; l; l = l->next) {
    const char *t = g_type_name_from_instance (l->data);
    if (!strcmp (t, "GtkToolButton") && n < 2) push[n++] = l->data;
    if (!strcmp (t, "GtkToolItem") && find_type (l->data, "GtkLabel", NULL) && !find_type (l->data, "GtkEntry", NULL)) status = l->data;   /* the last one */
  }
  if (entry && status && n == 2 && width > 0 && gtk_widget_get_mapped (bar)) {
    for (int words = 1; words >= 0; words--) {
      int used = 0;
      for (int i = 0; i < 2; i++) {
        gtk_tool_item_set_is_important (push[i], words);
        const char *t = gtk_tool_button_get_label (push[i]); char tip[64] = ""; int k = 0;
        for (; t && *t && k < 63; t++) if (*t != '_') tip[k++] = *t;
        tip[k] = 0; if (k) gtk_tool_item_set_tooltip_text (push[i], words ? NULL : tip);
      }
      for (List *l = all; l; l = l->next) {
        int least = 0, full = 0;
        if (!gtk_widget_get_visible (l->data) || find_type (l->data, "GtkEntry", NULL)) continue;
        gtk_widget_get_preferred_width (l->data, &least, &full);
        used += l->data == status ? (full > 120 ? full : 120) : least;
      }
      P label = NULL;
      for (List *l = all; l; l = l->next) if (find_type (l->data, "GtkEntry", NULL) && (label = find_type (l->data, "GtkLabel", NULL))) {      /* "Find:" shares the item */
        int least = 0, full = 0; gtk_widget_get_preferred_width (label, &least, &full); used += full + 16;
      }
      room = width - used;
      if (room >= 70) break;
    }
    gtk_entry_set_width_chars (entry, 1); gtk_widget_set_size_request (entry, room > 200 ? 200 : room < 40 ? 40 : room, -1);
    gtk_tool_item_set_expand (status, 1);
  }
  g_list_free (all); g_object_unref (bar);
  return 0;
}

static void find_again (P bar)
{
  SYM (P, g_object_ref, (P)); SYM (unsigned, g_idle_add, (P, P)); g_idle_add (find_fit, g_object_ref (bar));
}

static void find_sized (P bar, P box, P data)
{
  (void) box; (void) data;
  SYM (int, gtk_widget_get_allocated_width, (P)); SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data, (P, const char *, P));
  P w = (P) (long) gtk_widget_get_allocated_width (bar);
  if (g_object_get_data (bar, "paneless-width") != w) { g_object_set_data (bar, "paneless-width", w); find_again (bar); }
}

static void find_told (P label, P pspec, P bar) { (void) label; (void) pspec; find_again (bar); }

static void find_bar (P bar)
{
  typedef struct List { P data; struct List *next, *prev; } List;
  SYM (List *, gtk_container_get_children, (P)); SYM (void, g_list_free, (P));
  SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data, (P, const char *, P)); SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  if (!g_object_get_data (bar, "paneless-find")) {
    P label = NULL, l1; List *all = gtk_container_get_children (bar);
    for (List *l = all; l; l = l->next) if ((l1 = find_type (l->data, "GtkLabel", NULL))) label = l1;
    g_list_free (all);
    g_object_set_data (bar, "paneless-find", bar); g_signal_connect_data (bar, "size-allocate", find_sized, NULL, NULL, 0);
    if (label) g_signal_connect_data (label, "notify::label", find_told, bar, NULL, 0);
  }
  find_again (bar);
}

static int viewer (P w, const char *type)                    /* 1 = nothing more to do */
{
  if (!strcmp (type, "EggFindBar")) { find_bar (w); return 1; }
  if (!strcmp (type, "EvMessageArea")) {
    SYM (void, g_object_get, (P, const char *, ...)); SYM (P, g_object_ref, (P)); SYM (unsigned, g_idle_add, (P, P)); SYM (void, gtk_widget_set_opacity, (P, double));
    int kind = 0; g_object_get (w, "message-type", &kind, NULL);
    if (kind == 1 || kind == 3) { gtk_widget_set_opacity (w, 0); g_idle_add (tell, g_object_ref (w)); }
    return 1;
  }
  if (!strcmp (type, "GtkLabel") && (inside (w, "GtkDialog") || inside (w, "GtkMessageDialog") || inside (w, "EvPropertiesDialog") || inside (w, "EvPasswordView"))) {
    SYM (const char *, gtk_label_get_text, (P)); SYM (void, gtk_widget_hide, (P));
    const char *t = gtk_label_get_text (w);
    if (t && !strncmp (t, "Password required", 17)) {         /* the heading; the message box code may have put both texts into one label */
      SYM (void, gtk_label_set_text, (P, const char *)); const char *rest = strstr (t, "\n\n");
      if (rest) { char *n = strdup (rest + 2); gtk_label_set_text (w, n); free (n); } else gtk_widget_hide (w);
      return 1;
    }
    windows_path (w); plain_label (w, NULL, NULL); return 1;
  }
  if (!strcmp (type, "GtkButtonBox") && inside (w, "GtkDialog")) { box_buttons (w); return 1; }
  return 0;
}

static int style = -1;                                        /* GtkToolbarStyle: 0 icons, 2 both */

static int on_map (P hint, unsigned n, const Value *v, P data)
{
  (void) hint; (void) n; (void) data;
  P w = (P) v[0].data[0];
  SYM (const char *, g_type_name_from_instance, (P));
  SYM (void, gtk_toolbar_set_style, (P, int));
  SYM (void, gtk_toolbar_set_icon_size, (P, int));
  SYM (const char *, gtk_buildable_get_name, (P));
  const char *type = g_type_name_from_instance (w);
  if (!strcmp (app, "engrampa") && !strcmp (type, "GtkExpander")) { unfolding (w); return 1; }
  if (!strcmp (app, "xfburn") && strcmp (type, "GtkToolbar")) { cd_writing (w, type); return 1; }
  if (!strcmp (app, "atril") && viewer (w, type)) return 1;
  if (!strcmp (app, "atril") && !strcmp (type, "EvSidebar")) { side_pane (w); return 1; }
  if (!strcmp (app, "engrampa") && !strcmp (type, "GtkLabel")) {
    SYM (P, g_object_get_data, (P, const char *)); SYM (void, g_object_set_data, (P, const char *, P));
    SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
    if (!g_object_get_data (w, "paneless-plain")) { g_object_set_data (w, "paneless-plain", w); g_signal_connect_data (w, "notify::label", plain_label, NULL, NULL, 0); }
    plain_label (w, NULL, NULL); return 1;
  }
  if (!strcmp (app, "engrampa") && !strcmp (type, "GtkButtonBox")) { box_buttons (w); return 1; }
  if (!strcmp (app, "engrampa") && !strcmp (type, "GtkTreeView")) { archive_list (w); return 1; }
  if (!strcmp (app, "engrampa") && !strcmp (type, "GtkImageMenuItem") && (gtk_buildable_get_name (w) ? !strcmp (gtk_buildable_get_name (w), "open_recent_item") : 0)) {
    SYM (P, gtk_bin_get_child, (P)); SYM (void, gtk_accel_label_set_accel_widget, (P, P));       /* it showed the Ctrl+O of Open... */
    P l = gtk_bin_get_child (w);
    if (l && !strcmp (g_type_name_from_instance (l), "GtkAccelLabel")) gtk_accel_label_set_accel_widget (l, NULL);
    return 1;
  }
  if (!strcmp (type, "GtkImage") && (!strcmp (app, "engrampa") || !strcmp (app, "atril"))) {
    SYM (void, gtk_image_get_icon_name, (P, const char **, int *)); SYM (void, gtk_image_set_pixel_size, (P, int));
    const char *name = NULL; int size = 0;
    gtk_image_get_icon_name (w, &name, &size);
    if (name && size == 6 && !strncmp (name, "dialog-", 7)) gtk_image_set_pixel_size (w, 32);
    if (name && !strcmp (name, "go-up") && !strcmp (app, "atril")) { SYM (void, gtk_image_set_from_icon_name, (P, const char *, int)); gtk_image_set_from_icon_name (w, "page-previous", size); }
    return 1;
  }
  if (strcmp (type, "GtkToolbar")) return 1;
  const char *id = gtk_buildable_get_name (w);
  if (id && !strcmp (id, "locationbar")) { gtk_toolbar_set_style (w, 0); return 1; }   /* engrampa's address row stays small */
  gtk_toolbar_set_style (w, style);
  if (style == 2) gtk_toolbar_set_icon_size (w, 5 /* GTK_ICON_SIZE_DND: 32 px */);
  return 1;
}

static void setup (P screen)
{
  SYM (P, gtk_css_provider_new, (void));
  SYM (int, gtk_css_provider_load_from_path, (P, const char *, P *));
  SYM (void, gtk_style_context_add_provider_for_screen, (P, P, unsigned));
  const char *css = getenv ("PANELESS_APP_CSS"), *tb = getenv ("PANELESS_TOOLBAR");
  if (css && !access (css, R_OK)) {
    P p = gtk_css_provider_new ();
    gtk_css_provider_load_from_path (p, css, NULL);
    gtk_style_context_add_provider_for_screen (screen, p, 900);
  }
  SYM (unsigned long, gtk_widget_get_type, (void));
  SYM (P, g_type_class_ref, (unsigned long));
  SYM (unsigned, g_signal_lookup, (const char *, unsigned long));
  SYM (unsigned long, g_signal_add_emission_hook, (unsigned, unsigned, P, P, P));
  g_type_class_ref (gtk_widget_get_type ());
  g_signal_add_emission_hook (g_signal_lookup ("realize", gtk_widget_get_type ()), 0, on_window, NULL, NULL);
  if (tb) {
    style = strcmp (tb, "both") ? 0 : 2;
    g_signal_add_emission_hook (g_signal_lookup ("map", gtk_widget_get_type ()), 0, on_map, NULL, NULL);
  }
}

static void opened (P mgr, P display, P data)
{
  (void) mgr; (void) data;
  SYM (P, gdk_display_get_default_screen, (P));
  static int done;
  if (done++) return;
  setup (gdk_display_get_default_screen (display));
  /* the settings are for this process only, not for programs it starts (GLib reads its overlay list at the first lookup) */
  SYM (P, g_resources_lookup_data, (const char *, int, P *));
  g_resources_lookup_data ("/", 0, NULL);
  static const char *const mine[] = { "PANELESS_APP_CSS", "PANELESS_TOOLBAR", "PANELESS_LINUXAPP", "G_RESOURCE_OVERLAYS" };
  for (unsigned i = 0; i < sizeof mine / sizeof *mine; i++) unsetenv (mine[i]);
  char *m = getenv ("GTK3_MODULES"), *us = m ? strstr (m, "/usr/local/lib/paneless/linuxapps/libpaneless-gtk3app.so") : NULL;
  if (us) { if (us > m) { us[-1] = 0; setenv ("GTK3_MODULES", strdup (m), 1); } else unsetenv ("GTK3_MODULES"); }
}

void gtk_module_init (int *argc, char ***argv)
{
  (void) argc; (void) argv;
  SYM (P, gdk_display_get_default, (void));
  SYM (P, gdk_display_manager_get, (void));
  SYM (unsigned long, g_signal_connect_data, (P, const char *, P, P, P, int));
  if (!getenv ("PANELESS_LINUXAPP")) return;
  P d = gdk_display_get_default ();
  if (d) opened (NULL, d, NULL);
  else g_signal_connect_data (gdk_display_manager_get (), "display-opened", opened, NULL, NULL, 0);
}
