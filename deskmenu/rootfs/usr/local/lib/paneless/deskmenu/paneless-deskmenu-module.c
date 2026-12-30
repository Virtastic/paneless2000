/* PANELESS deskmenu: Windows 2000 right-click menus on the desktop (xfdesktop 4.20).
 *
 * Loaded into every GTK3 app via GTK3_MODULES (/etc/X11/Xsession.d/66paneless-deskmenu), but it does
 * nothing unless the program is xfdesktop. xfdesktop builds its context menu in
 * xfdesktop_file_icon_manager_get_context_menu() and tags it with the selected icons
 * (g_object_set_data(menu, "--xfdesktop-icon-list", GList of XfdesktopFileIcon)). An emission hook
 * on GtkWidget::show sees that menu just before it pops up, empties it and fills it with the
 * Win2K items for what was clicked: the desktop itself, My Computer, My Documents, My Network
 * Places, Recycle Bin, Internet Explorer (identified by the launcher's Exec line, so renaming
 * keeps working), other shortcuts (.desktop), folders, files and multiple selections.
 * xfdesktop exports its symbols (-rdynamic): they are looked up with dlsym and the module falls
 * back to the stock menu if any is missing. Labels and mnemonics are the Win2K ones (shell32.dll
 * MENU resources and HIVECLS.INF verb strings from the Win2K CD).
 * Actions go to the existing PANELESS tools: paneless-explorer (org.xfce.FileManager / org.xfce.Trash
 * D-Bus: Win2K confirmations, properties sheets, Open With), Control Panel applets, compmgmt,
 * paneless-search, paneless-ncpa, and deskmenu-helper (Map/Disconnect Network Drive, Create Shortcut).
 * Rename is an in-place edit box over the icon label, like Win2K. PANELESS_REAL_DESKMENU=1 disables it.
 * Keys (keys/): F2 or a slow second click on the name renames in place, F1 Help, F3 Search, Ctrl+D deletes, Ctrl+Z undoes, Alt+Enter with
 * nothing selected opens Display Properties, Alt+double-click opens Properties.
 * Build: gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-deskmenu.so \
 *        paneless-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl
 */
#define _GNU_SOURCE
#include <gtk/gtk.h>
#include <gio/gdesktopappinfo.h>
#include <glib/gstdio.h>
#include <dlfcn.h>
#include <string.h>
#include <stdlib.h>
#include <poll.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include "paneless-exts.h"
#include "paneless-policy.h"

#define HELPER "/usr/local/lib/paneless/deskmenu/deskmenu-helper"
#define CPL_DIR "/usr/share/paneless/Control Panel"
#define KEY_CTX "paneless-deskmenu-ctx"
#define KEY_ACT "paneless-deskmenu-act"

/* ---- xfdesktop symbols */
typedef GFile *(*peek_file_t) (gpointer icon);
typedef GFileInfo *(*peek_info_t) (gpointer icon);
typedef gboolean (*get_pos_t) (gpointer icon, gint16 *row, gint16 *col);
typedef gboolean (*set_pos_t) (gpointer icon, gint16 row, gint16 col);
typedef gboolean (*coords_t) (gpointer iv, gint a, gint b, gint *c, gint *d);
typedef GtkTreeModel *(*get_model_t) (gpointer iv);
typedef gpointer (*filter_icon_t) (gpointer filter, GtkTreeIter *iter);
typedef gpointer (*clip_get_t) (GdkDisplay *d);
typedef void (*clip_files_t) (gpointer mgr, GList *icons);
typedef gboolean (*clip_can_t) (gpointer mgr);
typedef void (*clip_paste_t) (gpointer mgr, GFile *target, GtkWidget *w, GClosure *c);
typedef GList *(*get_selected_t) (gpointer iv);       /* GtkTreePath */
typedef void (*select_item_t) (gpointer iv, GtkTreeIter *iter);
typedef const gchar *(*peek_label_t) (gpointer icon);
typedef void (*line_up_t) (gpointer iv);
typedef void (*offset_t) (gpointer iv, gint row, gint col, gint *dx, gint *dy);
typedef void (*pending_t) (gpointer iv, const gchar *name, gint row, gint col, gint x, gint y);

static struct {
  peek_file_t peek_file; peek_info_t peek_info; get_pos_t get_pos; set_pos_t set_pos;
  coords_t slot_to_widget, widget_to_slot; get_model_t get_model; filter_icon_t filter_icon;
  clip_get_t clip_get; clip_files_t clip_copy, clip_cut; clip_can_t clip_can; clip_paste_t clip_paste;
  peek_label_t peek_label; get_selected_t get_selected; select_item_t select_item;
  line_up_t line_up; offset_t offset; pending_t pending;      /* our own xfdesktop only (dragicons/): icons off the grid; NULL otherwise */
} X;

static gboolean
load_symbols (void)
{
#define S(f, n) if (!(X.f = (gpointer) dlsym (RTLD_DEFAULT, n))) { g_message ("deskmenu: no %s", n); return FALSE; }
  S (peek_file, "xfdesktop_file_icon_peek_file");
  S (peek_info, "xfdesktop_file_icon_peek_file_info");
  S (get_pos, "xfdesktop_icon_get_position");
  S (set_pos, "xfdesktop_icon_set_position");
  S (slot_to_widget, "xfdesktop_icon_view_slot_coords_to_widget_coords");
  S (widget_to_slot, "xfdesktop_icon_view_widget_coords_to_slot_coords");
  S (get_model, "xfdesktop_icon_view_get_model");
  S (filter_icon, "xfdesktop_file_icon_model_filter_get_icon");
  S (clip_get, "xfdesktop_clipboard_manager_get_for_display");
  S (clip_copy, "xfdesktop_clipboard_manager_copy_files");
  S (clip_cut, "xfdesktop_clipboard_manager_cut_files");
  S (clip_can, "xfdesktop_clipboard_manager_get_can_paste");
  S (clip_paste, "xfdesktop_clipboard_manager_paste_files");
  S (get_selected, "xfdesktop_icon_view_get_selected_items");
  S (select_item, "xfdesktop_icon_view_select_item");
  S (peek_label, "xfdesktop_icon_peek_label");
#undef S
  X.line_up = (gpointer) dlsym (RTLD_DEFAULT, "xfdesktop_icon_view_line_up");
  X.offset = (gpointer) dlsym (RTLD_DEFAULT, "xfdesktop_icon_view_get_slot_offset");
  X.pending = (gpointer) dlsym (RTLD_DEFAULT, "xfdesktop_icon_view_set_pending_place");
  return TRUE;
}

/* where an icon really is: Windows 2000 lets icons lie anywhere, its slot is only the nearest one */
static gboolean
icon_place (gpointer iv, gint row, gint col, gint *x, gint *y)
{
  gint dx = 0, dy = 0;
  if (!X.slot_to_widget (iv, row, col, x, y))
    return FALSE;
  if (X.offset)
    X.offset (iv, row, col, &dx, &dy);
  *x += dx; *y += dy;
  return TRUE;
}

/* ---- what was clicked */
typedef enum { K_DESKTOP, K_MYCOMPUTER, K_MYDOCS, K_NETWORK, K_RECYCLE, K_IE, K_LAUNCHER, K_FOLDER, K_FILE, K_MULTI } Kind;

typedef struct {
  Kind kind;
  GList *icons;          /* XfdesktopFileIcon, ref'd */
  GList *files;          /* GFile, ref'd */
  GtkWidget *iv;         /* XfdesktopIconView */
  GtkWidget *desktop;    /* XfceDesktop (menu attach widget) */
  gint dest_row, dest_col;
} Ctx;

static void
ctx_free (Ctx *c)
{
  g_list_free_full (c->icons, g_object_unref);
  g_list_free_full (c->files, g_object_unref);
  g_free (c);
}

static const gchar *
desktop_dir (void)
{
  const gchar *d = g_get_user_special_dir (G_USER_DIRECTORY_DESKTOP);
  static gchar *fallback;
  if (d)
    return d;
  if (!fallback)
    fallback = g_build_filename (g_get_home_dir (), "Desktop", NULL);
  return fallback;
}

static const gchar *
docs_dir (void)
{
  const gchar *d = g_get_user_special_dir (G_USER_DIRECTORY_DOCUMENTS);
  return d ? d : g_get_home_dir ();
}

static gboolean
is_launcher (GFile *f)
{
  gchar *b = g_file_get_basename (f);
  gboolean r = b && g_str_has_suffix (b, ".desktop");
  g_free (b);
  return r;
}

/* ---- Win2K names and icons for desktop files
 * Labels follow Folder Options "Hide file extensions for known file types" with Explorer's rules, and an empty file
 * shows the icon of its extension (GIO types every empty file application/x-zerosize). Both are done inside
 * xfdesktop only, by wrapping two class methods of XfdesktopRegularFileIcon; files and GIO stay as they are. */
typedef struct {     /* xfdesktop 4.20 XfdesktopIconClass (xfdesktop-icon.h) */
  GObjectClass parent;
  void (*pixbuf_changed) (gpointer); void (*label_changed) (gpointer); void (*position_changed) (gpointer);
  const gchar *(*peek_label) (gpointer); const gchar *(*peek_tooltip) (gpointer); gchar *(*get_identifier) (gpointer);
  void (*set_thumbnail_file) (gpointer, GFile *); void (*delete_thumbnail_file) (gpointer);
  gboolean (*activate) (gpointer, GtkWindow *); gboolean (*populate_context_menu) (gpointer, GtkWidget *);
} IconClassLayout;
typedef struct {     /* XfdesktopFileIconClass (xfdesktop-file-icon.h) */
  IconClassLayout parent;
  GIcon *(*get_gicon) (gpointer); gdouble (*get_icon_opacity) (gpointer);
  GFileInfo *(*peek_file_info) (gpointer); GFileInfo *(*peek_filesystem_info) (gpointer); GFile *(*peek_file) (gpointer);
  void (*update_file_info) (gpointer, GFileInfo *);
  gboolean (*can_rename_file) (gpointer); gboolean (*can_delete_file) (gpointer); gboolean (*is_hidden_file) (gpointer);
  guint (*hash) (gpointer); gchar *(*get_sort_key) (gpointer);
} FileIconClassLayout;

static GtkWidget *current_icon_view (void);
static const gchar *(*orig_peek_label) (gpointer icon);
static GIcon *(*orig_get_gicon) (gpointer icon);
static gboolean hide_ext = TRUE;     /* Folder Options default, like Explorer */

/* what Folder Options > File Types and Open With keep for a type (Explorer's openlist.py) */
static GKeyFile *
type_list (void)
{
  gchar *p = g_build_filename (g_get_user_config_dir (), "paneless", "openwith.list", NULL);
  GKeyFile *k = g_key_file_new ();
  g_key_file_load_from_file (k, p, 0, NULL);
  g_free (p);
  /* below it what Windows 2000 itself has: Edit for .bat, Install for .inf, Merge for .reg */
  GKeyFile *w = g_key_file_new ();
  if (g_key_file_load_from_file (w, "/usr/share/paneless/shell/type-actions.list", 0, NULL)) {
    gchar **gs = g_key_file_get_groups (w, NULL);
    for (gchar **g = gs; *g; g++) {
      gchar **ks = g_key_file_get_keys (w, *g, NULL, NULL);
      for (gchar **t = ks; t && *t; t++)
        if (!g_key_file_has_key (k, *g, *t, NULL)) {
          gchar *v = g_key_file_get_value (w, *g, *t, NULL);
          g_key_file_set_value (k, *g, *t, v);
          g_free (v);
        }
      g_strfreev (ks);
    }
    g_strfreev (gs);
  }
  g_key_file_free (w);
  return k;
}

static GKeyFile *types;              /* read at the start and whenever Folder Options were saved */

/* the content type Win2K would show: an empty regular file is typed by its name */
static gchar *
effective_ctype (GFileInfo *info)
{
  const gchar *ct = info ? g_file_info_get_content_type (info) : NULL;
  if (ct && g_file_info_get_file_type (info) == G_FILE_TYPE_REGULAR &&
      g_content_type_equals (ct, "application/x-zerosize") && g_file_info_get_name (info)) {
    gchar *t = g_content_type_guess (g_file_info_get_name (info), NULL, 0, NULL);
    if (t && !g_content_type_is_unknown (t) && !g_content_type_equals (t, "application/x-zerosize"))
      return t;
    g_free (t);
  }
  if (ct && g_file_info_get_file_type (info) == G_FILE_TYPE_REGULAR && exts_nameless (ct, g_file_info_get_name (info)))
    return g_strdup ("application/octet-stream");
  return g_strdup (ct);
}

/* the extension Explorer hides for this file name, or NULL (explorer/model.py item_from_info): plain files only
 * (not folders or launchers), a dot inside the name, a known type, base not empty, extension of at most 8 chars */
static gchar *
hidden_ext (gpointer icon, const gchar *name)
{
  GFile *f = X.peek_file (icon);
  GFileInfo *i = X.peek_info (icon);
  if (!hide_ext || !name || !f || !i || is_launcher (f) || g_file_info_get_file_type (i) == G_FILE_TYPE_DIRECTORY)
    return NULL;
  const gchar *ct = g_file_info_get_content_type (i);
  if (!ct || exts_nameless (ct, name) || exts_shown (ct, name))
    return NULL;
  if (types && g_key_file_has_key (types, "Always Show Extension", ct, NULL))
    return NULL;
  const gchar *a = name, *b = name + strlen (name);
  while (*a == '.') a++;
  while (b > a && b[-1] == '.') b--;
  if (!memchr (a, '.', b - a))
    return NULL;
  const gchar *dot = strrchr (name, '.');
  if (dot == name || g_utf8_strlen (dot + 1, -1) > 8)
    return NULL;
  return g_strdup (dot);
}

typedef struct { gchar *orig, *label; } LabelCache;

static void
label_cache_free (LabelCache *c)
{
  g_free (c->orig); g_free (c->label); g_free (c);
}

static const gchar *
w2k_peek_label (gpointer icon)
{
  const gchar *l = orig_peek_label (icon);
  GFileInfo *i = X.peek_info (icon);
  /* only a label that is the file name itself (xfdesktop shows launchers by their Name=) */
  if (!l || !i || g_strcmp0 (l, g_file_info_get_display_name (i)))
    return l;
  gchar *ext = hidden_ext (icon, l);
  if (!ext)
    return l;
  static GQuark q;
  if (!q)
    q = g_quark_from_static_string ("paneless-deskmenu-label");
  LabelCache *c = g_object_get_qdata (icon, q);
  if (!c || strcmp (c->orig, l)) {
    c = g_new0 (LabelCache, 1);
    c->orig = g_strdup (l);
    c->label = g_strndup (l, strlen (l) - strlen (ext));
    g_object_set_qdata_full (icon, q, c, (GDestroyNotify) label_cache_free);
  }
  g_free (ext);
  return c->label;
}

/* ---- Windows programs and their shortcuts on the desktop */
static void (*icon_invalidate) (gpointer icon);          /* xfdesktop_file_icon_invalidate_icon */
static void (*icon_redraw) (gpointer icon);              /* xfdesktop_icon_pixbuf_changed */
static gboolean (*orig_is_hidden) (gpointer icon);

#define EXE_ICON "/usr/lib/paneless/wine/exe-icon"         /* writes KEY-16/32/48/64.png or KEY.none */

typedef struct { GWeakRef icon; gint tries; } IconWait;

static IconWait *
icon_wait_new (gpointer icon)
{
  IconWait *w = g_new0 (IconWait, 1);
  g_weak_ref_init (&w->icon, icon);
  return w;
}

static void
icon_wait_free (IconWait *w)
{
  g_weak_ref_clear (&w->icon);
  g_free (w);
}

static void
icon_reload (gpointer icon)
{
  icon_invalidate (icon);
  icon_redraw (icon);
}

static void
exe_icon_done (GObject *proc, GAsyncResult *res, gpointer data)
{
  IconWait *w = data;
  gpointer icon = g_weak_ref_get (&w->icon);
  if (g_subprocess_wait_finish (G_SUBPROCESS (proc), res, NULL) && icon)
    icon_reload (icon);
  g_clear_object (&icon);
  icon_wait_free (w);
}

/* the program's own icon, from the cache Explorer uses too (exeicons.py: same key, same files). Not there yet: it is
 * made in the background and the icon is drawn again; until then, and for programs without one, NULL */
static GIcon *
program_icon (gpointer icon, GFileInfo *i)
{
  static const gint sizes[] = { 16, 32, 48, 64 };
  static GQuark asked;
  GFile *f = X.peek_file (icon);
  const gchar *path = f ? g_file_peek_path (f) : NULL;
  if (!path || !i || !icon_invalidate || !icon_redraw || g_file_info_get_file_type (i) != G_FILE_TYPE_REGULAR)
    return NULL;
  gchar *low = g_ascii_strdown (path, -1);
  gboolean ours = g_str_has_suffix (low, ".exe") || g_str_has_suffix (low, ".scr") || g_str_has_suffix (low, ".ico");
  g_free (low);
  GStatBuf st;
  if (!ours || g_stat (path, &st) || st.st_size <= 0 || st.st_size > (1 << 30))
    return NULL;
  GString *k = g_string_new (path);
  g_string_append_c (k, 0);
  g_string_append_printf (k, "%" G_GINT64_FORMAT, (gint64) st.st_size);
  g_string_append_c (k, 0);
  g_string_append_printf (k, "%" G_GINT64_FORMAT, (gint64) st.st_mtime);
  gchar *key = g_compute_checksum_for_data (G_CHECKSUM_SHA1, (guchar *) k->str, k->len);
  g_string_free (k, TRUE);
  gchar *dir = g_build_filename (g_get_user_cache_dir (), "paneless", "exe-icons", NULL);
  GtkWidget *iv = current_icon_view ();
  gint scale = iv ? gtk_widget_get_scale_factor (iv) : 1, best = 64;
  for (guint n = 0; n < G_N_ELEMENTS (sizes); n++)
    if (sizes[n] >= 32 * scale) { best = sizes[n]; break; }
  gchar *png = g_strdup_printf ("%s/%s-%d.png", dir, key, best), *none = g_strdup_printf ("%s/%s.none", dir, key);
  GIcon *gi = NULL;
  if (!asked)
    asked = g_quark_from_static_string ("paneless-exe-icon");
  if (g_file_test (png, G_FILE_TEST_EXISTS)) {
    GFile *pf = g_file_new_for_path (png);
    gi = g_file_icon_new (pf);
    g_object_unref (pf);
  } else if (!g_file_test (none, G_FILE_TEST_EXISTS) && g_strcmp0 (g_object_get_qdata (icon, asked), key)) {
    g_object_set_qdata_full (icon, asked, g_strdup (key), g_free);      /* once for this content: a failure is not repeated */
    GSubprocess *p = g_subprocess_new (G_SUBPROCESS_FLAGS_STDOUT_SILENCE | G_SUBPROCESS_FLAGS_STDERR_SILENCE, NULL, EXE_ICON, dir, path, NULL);
    if (p) {
      g_subprocess_wait_async (p, NULL, exe_icon_done, icon_wait_new (icon));
      g_object_unref (p);
    }
  }
  g_free (png); g_free (none); g_free (dir); g_free (key);
  return gi;
}

/* An installer writes the icon of a shortcut a moment before the shortcut, and GTK looks at its icon folders at most every
 * 5 seconds: the new icon would stay empty. Look again until it is there. */
static gboolean
shortcut_icon_retry (gpointer data)
{
  IconWait *w = data;
  gpointer icon = g_weak_ref_get (&w->icon);
  if (!icon)
    return G_SOURCE_REMOVE;
  if (gtk_icon_theme_rescan_if_needed (gtk_icon_theme_get_default ()) || ++w->tries >= 8) {
    icon_reload (icon);
    g_object_unref (icon);
    return G_SOURCE_REMOVE;
  }
  g_object_unref (icon);
  return G_SOURCE_CONTINUE;
}

static void
shortcut_icon_check (gpointer icon)
{
  static GQuark asked;
  GFile *f = X.peek_file (icon);
  const gchar *path = f ? g_file_peek_path (f) : NULL;
  if (!path || !g_str_has_suffix (path, ".desktop") || !icon_invalidate || !icon_redraw)
    return;
  GKeyFile *k = g_key_file_new ();
  gchar *name = g_key_file_load_from_file (k, path, 0, NULL) ? g_key_file_get_string (k, "Desktop Entry", "Icon", NULL) : NULL;
  if (name && *name && !g_path_is_absolute (name)) {
    GtkIconTheme *t = gtk_icon_theme_get_default ();
    if (!gtk_icon_theme_has_icon (t, name))
      gtk_icon_theme_rescan_if_needed (t);
    if (!asked)
      asked = g_quark_from_static_string ("paneless-shortcut-icon");
    if (!gtk_icon_theme_has_icon (t, name) && g_strcmp0 (g_object_get_qdata (icon, asked), name)) {
      g_object_set_qdata_full (icon, asked, g_strdup (name), g_free);
      g_timeout_add_full (G_PRIORITY_DEFAULT, 400, shortcut_icon_retry, icon_wait_new (icon), (GDestroyNotify) icon_wait_free);
    }
  }
  g_free (name);
  g_key_file_unref (k);
}

/* A Windows shortcut is one icon. Windows programs write NAME.lnk, and a moment later NAME.desktop is made from it, which is
 * the one to show: the .lnk stays out of sight as long as the other is there, and for its first seconds, until it is. */
#define LNK_WAIT 5

static gboolean
lnk_look_again (gpointer data)
{
  gpointer icon = g_weak_ref_get (&((IconWait *) data)->icon);
  if (icon) {
    icon_redraw (icon);         /* a changed row is filtered again */
    g_object_unref (icon);
  }
  return G_SOURCE_REMOVE;
}

static gboolean
w2k_is_hidden (gpointer icon)
{
  static GQuark waiting;
  if (orig_is_hidden (icon))
    return TRUE;
  GFile *f = X.peek_file (icon);
  const gchar *path = f ? g_file_peek_path (f) : NULL;
  gsize n = path ? strlen (path) : 0;
  if (n < 5 || g_ascii_strcasecmp (path + n - 4, ".lnk"))
    return FALSE;
  gchar *base = g_strndup (path, n - 4), *twin = g_strconcat (base, ".desktop", NULL);
  gboolean hide = g_file_test (twin, G_FILE_TEST_EXISTS);
  g_free (base); g_free (twin);
  GStatBuf st;
  gint64 age = g_stat (path, &st) ? LNK_WAIT : g_get_real_time () / G_USEC_PER_SEC - st.st_ctime;
  if (!hide && icon_redraw && age >= 0 && age < LNK_WAIT) {
    if (!waiting)
      waiting = g_quark_from_static_string ("paneless-lnk-wait");
    if (!g_object_get_qdata (icon, waiting)) {
      g_object_set_qdata (icon, waiting, GINT_TO_POINTER (1));
      g_timeout_add_seconds_full (G_PRIORITY_DEFAULT, LNK_WAIT + 1, lnk_look_again, icon_wait_new (icon), (GDestroyNotify) icon_wait_free);
    }
    hide = TRUE;
  }
  return hide;
}

/* a Briefcase: a folder whose desktop.ini names the Briefcase's class (briefcase.py) */
#define BRIEFCASE "{85BBD920-42A0-1069-A2E4-08002B30309D}"

static gboolean
is_briefcase (GFile *f)
{
  const gchar *p = f ? g_file_peek_path (f) : NULL;
  gchar buf[1024], *ini;
  gsize n = 0;
  if (!p)
    return FALSE;
  ini = g_build_filename (p, "desktop.ini", NULL);
  FILE *h = fopen (ini, "re");
  g_free (ini);
  if (!h)
    return FALSE;
  n = fread (buf, 1, sizeof buf - 1, h);
  fclose (h);
  buf[n] = 0;
  return strcasestr (buf, BRIEFCASE) != NULL;
}

/* made under another name and then renamed: nobody ever sees it half finished */
static gboolean
make_briefcase (const gchar *path)
{
  static const gchar ini[] = "[.ShellClassInfo]\r\nCLSID=" BRIEFCASE "\r\nConfirmFileOp=0\r\n", hidden[] = "desktop.ini\nBriefcase Database\n";
  gchar *dir = g_path_get_dirname (path), *tmp = g_build_filename (dir, ".briefcase-XXXXXX", NULL);
  gboolean ok = FALSE;
  if (g_mkdtemp_full (tmp, 0755)) {
    gchar *a = g_build_filename (tmp, "desktop.ini", NULL), *b = g_build_filename (tmp, ".hidden", NULL);
    ok = g_file_set_contents (a, ini, -1, NULL) && g_file_set_contents (b, hidden, -1, NULL) && g_rename (tmp, path) == 0;
    if (!ok) {
      g_unlink (a);
      g_unlink (b);
      g_rmdir (tmp);
    }
    g_free (a);
    g_free (b);
  }
  g_free (tmp);
  g_free (dir);
  return ok;
}

static GIcon *
w2k_get_gicon (gpointer icon)
{
  GFileInfo *i = X.peek_info (icon);
  if (i && g_file_info_get_file_type (i) == G_FILE_TYPE_DIRECTORY && is_briefcase (X.peek_file (icon))) {
    GIcon *b = g_themed_icon_new ("paneless-briefcase");
    g_file_info_set_icon (i, b);
    g_object_unref (b);
    return orig_get_gicon (icon);
  }
  GIcon *own = program_icon (icon, i);
  if (own) {
    g_file_info_set_icon (i, own);
    g_object_unref (own);
    return orig_get_gicon (icon);
  }
  shortcut_icon_check (icon);
  gchar *ct = effective_ctype (i);
  if (ct && g_strcmp0 (ct, g_file_info_get_content_type (i))) {
    GIcon *gi = g_content_type_get_icon (ct);   /* "New Text Document.txt": the Notepad icon */
    g_file_info_set_icon (i, gi);              /* xfdesktop's own copy of the info, used for the icon below */
    g_object_unref (gi);
  }
  GFile *f = X.peek_file (icon);
  if (i && f && g_file_info_get_file_type (i) == G_FILE_TYPE_REGULAR && !is_launcher (f) && g_file_info_get_name (i)) {
    GIcon *gi = exts_icon (ct, g_file_info_get_name (i));     /* .dll, and endings nothing is installed for */
    if (gi) {
      g_file_info_set_icon (i, gi);
      g_object_unref (gi);
    }
  }
  g_free (ct);
  return orig_get_gicon (icon);
}

static Kind
launcher_kind (GFile *f)
{
  gchar *p = g_file_get_path (f), *exec = NULL, *b = g_file_get_basename (f);
  GKeyFile *k = g_key_file_new ();
  Kind kind = K_LAUNCHER;

  if (p && g_key_file_load_from_file (k, p, G_KEY_FILE_NONE, NULL))
    exec = g_key_file_get_string (k, G_KEY_FILE_DESKTOP_GROUP, G_KEY_FILE_DESKTOP_KEY_EXEC, NULL);
  if (exec) {
    gchar **argv = NULL;
    if (g_shell_parse_argv (exec, NULL, &argv, NULL) && argv[0] && argv[1]) {
      gchar *prog = g_path_get_basename (argv[0]);
      if (!strcmp (prog, "paneless-explorer") || !strcmp (prog, "paneless-explore")) {
        const gchar *a = argv[1];
        if (!g_ascii_strcasecmp (a, "mycomputer") || !g_ascii_strcasecmp (a, "computer"))
          kind = K_MYCOMPUTER;
        else if (!g_ascii_strcasecmp (a, "mydocs") || !g_ascii_strcasecmp (a, "documents"))
          kind = K_MYDOCS;
        else if (!g_ascii_strcasecmp (a, "network"))
          kind = K_NETWORK;
        else if (!g_ascii_strcasecmp (a, "recycle") || !g_ascii_strcasecmp (a, "trash"))
          kind = K_RECYCLE;
      }
      g_free (prog);
    }
    if (kind == K_LAUNCHER && (strstr (exec, "WebBrowser") || (b && !strcmp (b, "Internet Explorer.desktop"))))
      kind = K_IE;
    g_strfreev (argv);
  }
  g_free (exec); g_free (p); g_free (b);
  g_key_file_unref (k);
  return kind;
}

/* ---- small utilities */
static void
spawn (const gchar *const *argv)
{
  GError *e = NULL;
  if (!g_spawn_async (NULL, (gchar **) argv, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, &e)) {
    g_message ("deskmenu: %s: %s", argv[0], e->message);
    g_error_free (e);
  }
}

static gboolean
have (const gchar *prog)
{
  gchar *p = g_find_program_in_path (prog);
  gboolean r = p != NULL;
  g_free (p);
  return r;
}

static void
launch_desktop_file (const gchar *path)
{
  GDesktopAppInfo *ai = g_desktop_app_info_new_from_filename (path);
  if (ai) {
    GdkAppLaunchContext *lc = gdk_display_get_app_launch_context (gdk_display_get_default ());
    gdk_app_launch_context_set_timestamp (lc, gtk_get_current_event_time ());   /* else the window opens unfocused */
    g_app_info_launch (G_APP_INFO (ai), NULL, G_APP_LAUNCH_CONTEXT (lc), NULL);
    g_object_unref (lc);
    g_object_unref (ai);
  }
}

static void
launch_cpl (const gchar *name)
{
  gchar *p = g_strdup_printf ("%s/%s.desktop", CPL_DIR, name);
  launch_desktop_file (p);
  g_free (p);
}

static const gchar *
display_name (void)
{
  return gdk_display_get_name (gdk_display_get_default ());
}

/* org.xfce.FileManager / org.xfce.Trash (paneless-explorer) */
static void
fm_call (const gchar *iface, const gchar *method, GVariant *params)
{
  GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  if (!bus) {
    g_variant_unref (g_variant_ref_sink (params));
    return;
  }
  g_dbus_connection_call (bus, "org.xfce.FileManager", "/org/xfce/FileManager", iface, method, params,
                          NULL, G_DBUS_CALL_FLAGS_NONE, 120000, NULL, NULL, NULL);
  g_object_unref (bus);
}

/* an action of the Explorer process, which keeps the undo record for file operations */
static void
explorer_action (const gchar *name, GVariant *arg)
{
  GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  GVariantBuilder av;
  g_variant_builder_init (&av, G_VARIANT_TYPE ("av"));
  if (arg)
    g_variant_builder_add (&av, "v", arg);
  if (!bus) {
    g_variant_builder_clear (&av);
    return;
  }
  g_dbus_connection_call (bus, "org.paneless.Explorer", "/org/paneless/Explorer", "org.gtk.Actions", "Activate",
                          g_variant_new ("(sav@a{sv})", name, &av, g_variant_new_array (G_VARIANT_TYPE ("{sv}"), NULL, 0)),
                          NULL, G_DBUS_CALL_FLAGS_NONE, 5000, NULL, NULL, NULL);
  g_object_unref (bus);
}

static GVariant *
uri_array (GList *files)
{
  GVariantBuilder b;
  g_variant_builder_init (&b, G_VARIANT_TYPE ("as"));
  for (GList *l = files; l; l = l->next) {
    gchar *u = g_file_get_uri (l->data);
    g_variant_builder_add (&b, "s", u);
    g_free (u);
  }
  return g_variant_builder_end (&b);
}

static gint
trash_count (void)
{
  GFile *t = g_file_new_for_uri ("trash:///");
  GFileInfo *i = g_file_query_info (t, G_FILE_ATTRIBUTE_TRASH_ITEM_COUNT, 0, NULL, NULL);
  gint n = i ? (gint) g_file_info_get_attribute_uint32 (i, G_FILE_ATTRIBUTE_TRASH_ITEM_COUNT) : 0;
  if (i)
    g_object_unref (i);
  g_object_unref (t);
  return n;
}

static void
msgbox_realized (GtkWidget *w)
{
  /* Win2K message boxes: Close button only */
  gdk_window_set_functions (gtk_widget_get_window (w), GDK_FUNC_MOVE | GDK_FUNC_CLOSE);
}

static void
msgbox (const gchar *title, const gchar *text, GtkMessageType type)
{
  GtkWidget *d = gtk_message_dialog_new (NULL, 0, type, GTK_BUTTONS_OK, "%s", text);
  g_signal_connect (d, "realize", G_CALLBACK (msgbox_realized), NULL);
  gtk_window_set_title (GTK_WINDOW (d), title);
  gtk_window_set_keep_above (GTK_WINDOW (d), TRUE);
  g_signal_connect (d, "response", G_CALLBACK (gtk_widget_destroy), NULL);
  gtk_widget_show (d);
}

static gchar *
unique_child (const gchar *dir, const gchar *base, const gchar *ext)
{
  /* Win2K: "New Folder", "New Folder (2)", ... */
  for (int i = 1; i < 1000; i++) {
    gchar *n = i == 1 ? g_strdup_printf ("%s%s", base, ext) : g_strdup_printf ("%s (%d)%s", base, i, ext);
    gchar *p = g_build_filename (dir, n, NULL);
    g_free (n);
    if (!g_file_test (p, G_FILE_TEST_EXISTS))
      return p;
    g_free (p);
  }
  return NULL;
}

/* trusted launcher: xfdesktop runs a .desktop only if metadata::xfce-exe-checksum matches */
static void
trust_launcher (const gchar *path)
{
  gchar *data = NULL;
  gsize len = 0;
  if (!g_file_get_contents (path, &data, &len, NULL))
    return;
  gchar *sum = g_compute_checksum_for_data (G_CHECKSUM_SHA256, (const guchar *) data, len);
  GFile *f = g_file_new_for_path (path);
  g_file_set_attribute_string (f, "metadata::xfce-exe-checksum", sum, G_FILE_QUERY_INFO_NONE, NULL, NULL);
  g_object_unref (f);
  g_free (sum); g_free (data);
}

/* does it start without a question already?  A copy or a new name of a foreign shortcut must not make it so */
static gboolean
launcher_trusted (const gchar *path)
{
  gboolean yes = FALSE;
  gchar *real = realpath (path, NULL);
  struct stat st;
  if (real && !stat (real, &st) && st.st_uid == 0
      && (g_str_has_prefix (real, "/usr/") || g_str_has_prefix (real, "/etc/") || g_str_has_prefix (real, "/opt/") || g_str_has_prefix (real, "/var/lib/")))
    yes = TRUE;
  free (real);
  gchar *data = NULL;
  gsize len = 0;
  if (yes || !g_file_get_contents (path, &data, &len, NULL))
    return yes;
  gchar *sum = g_compute_checksum_for_data (G_CHECKSUM_SHA256, (const guchar *) data, len);
  GFile *f = g_file_new_for_path (path);
  GFileInfo *i = g_file_query_info (f, "metadata::xfce-exe-checksum", G_FILE_QUERY_INFO_NONE, NULL, NULL);
  if (i) {
    yes = !g_strcmp0 (g_file_info_get_attribute_string (i, "metadata::xfce-exe-checksum"), sum);
    g_object_unref (i);
  }
  g_object_unref (f);
  g_free (sum); g_free (data);
  return yes;
}

static gchar *
launcher_name (GFile *f)
{
  gchar *p = g_file_get_path (f), *n = NULL;
  GKeyFile *k = g_key_file_new ();
  if (p && g_key_file_load_from_file (k, p, G_KEY_FILE_KEEP_TRANSLATIONS, NULL))
    n = g_key_file_get_locale_string (k, G_KEY_FILE_DESKTOP_GROUP, G_KEY_FILE_DESKTOP_KEY_NAME, NULL, NULL);
  if (!n) {
    gchar *b = g_file_get_basename (f);
    if (g_str_has_suffix (b, ".desktop"))
      b[strlen (b) - 8] = 0;
    n = b;
  }
  g_key_file_unref (k);
  g_free (p);
  return n;
}

/* ---- icon view helpers */
static void
find_icon_view (GtkWidget *w, gpointer out)
{
  if (*(GtkWidget **) out)
    return;
  if (!strcmp (G_OBJECT_TYPE_NAME (w), "XfdesktopIconView")) {
    *(GtkWidget **) out = w;
    return;
  }
  if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), find_icon_view, out);
}

static GtkWidget *last_iv;   /* icon view seen at realize (for Auto Arrange) */

typedef struct { gpointer icon; GtkTreePath *path; } IconRow;

static GList *
model_icons (GtkWidget *iv, GtkTreeModel **mout)
{
  GtkTreeModel *m = X.get_model (iv);
  GtkTreeIter it;
  GList *out = NULL;
  *mout = m;
  if (!m || !gtk_tree_model_get_iter_first (m, &it))
    return NULL;
  do {
    gpointer icon = X.filter_icon (m, &it);
    if (icon) {
      IconRow *r = g_new0 (IconRow, 1);
      r->icon = icon;
      r->path = gtk_tree_model_get_path (m, &it);
      out = g_list_prepend (out, r);
    }
  } while (gtk_tree_model_iter_next (m, &it));
  return g_list_reverse (out);
}

static void
icon_row_free (IconRow *r)
{
  gtk_tree_path_free (r->path);
  g_free (r);
}

static gpointer
icon_for_file (GtkWidget *iv, GFile *f)
{
  GtkTreeModel *m;
  GList *rows = model_icons (iv, &m);
  gpointer found = NULL;
  for (GList *l = rows; l && !found; l = l->next) {
    GFile *g = X.peek_file (((IconRow *) l->data)->icon);
    if (g && g_file_equal (g, f))
      found = ((IconRow *) l->data)->icon;
  }
  g_list_free_full (rows, (GDestroyNotify) icon_row_free);
  return found;
}

static void
grid_size (GtkWidget *iv, gint *nrows, gint *ncols)
{
  gint r = 0, c = 0, x, y;
  while (r < 1000 && X.slot_to_widget (iv, r, 0, &x, &y))
    r++;
  while (c < 1000 && X.slot_to_widget (iv, 0, c, &x, &y))
    c++;
  *nrows = MAX (r, 1);
  *ncols = MAX (c, 1);
}

/* move an icon to (row, col) the way a drag does: icon-moved sets the position, stores it and tells the view. Never set the position before:
 * xfdesktop then finds nothing changed and does not store it (Arrange Icons was forgotten at the next logon until release 19). No view: not stored */
static void
move_icon (GtkWidget *iv, GtkTreeModel *m, IconRow *r, gint row, gint col)
{
  GtkTreeIter it;
  gint16 nr = -1, nc = -1;
  if (iv && gtk_tree_model_get_iter (m, &it, r->path))
    g_signal_emit_by_name (iv, "icon-moved", iv, &it, row, col);
  if (X.get_pos (r->icon, &nr, &nc) && nr == row && nc == col)
    return;
  X.set_pos (r->icon, row, col);
  if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
    g_message ("deskmenu: move %s -> %d,%d", g_file_peek_path (X.peek_file (r->icon)), row, col);
  if (gtk_tree_model_get_iter (m, &it, r->path))
    gtk_tree_model_row_changed (m, r->path, &it);
}

/* ---- Arrange Icons (by Name / Type / Size / Date) */
typedef enum { SORT_NAME, SORT_TYPE, SORT_SIZE, SORT_DATE } SortKey;

static gint
special_rank (gpointer icon)
{
  GFile *f = X.peek_file (icon);
  if (!f || !is_launcher (f))
    return 100;
  switch (launcher_kind (f)) {
  case K_MYDOCS: return 0;
  case K_MYCOMPUTER: return 1;
  case K_NETWORK: return 2;
  case K_RECYCLE: return 3;
  case K_IE: return 4;
  default: return 100;
  }
}

static GQuark type_q;

/* "by Type" goes by the names Explorer shows ("MS-DOS Batch File", "Text Document"), not by the system's own descriptions: ask it for all of
 * them at once. No answer: cmp_icons falls back to the descriptions. */
static void
ask_types (GList *rows)
{
  GPtrArray *icons = g_ptr_array_new ();
  GVariantBuilder b;
  g_variant_builder_init (&b, G_VARIANT_TYPE ("as"));
  type_q = g_quark_from_static_string ("paneless-type-name");
  for (GList *l = rows; l; l = l->next) {
    gpointer icon = ((IconRow *) l->data)->icon;
    GFile *f = X.peek_file (icon);
    g_object_set_qdata (icon, type_q, NULL);
    if (f) {
      gchar *u = g_file_get_uri (f);
      g_variant_builder_add (&b, "s", u);
      g_ptr_array_add (icons, icon);
      g_free (u);
    }
  }
  GVariant *arg = g_variant_ref_sink (g_variant_new ("(as)", &b));
  GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  GVariant *r = bus ? g_dbus_connection_call_sync (bus, "org.paneless.Explorer", "/org/paneless/Shell", "org.paneless.Shell", "TypeNames", arg,
                                                   G_VARIANT_TYPE ("(as)"), G_DBUS_CALL_FLAGS_NONE, 3000, NULL, NULL) : NULL;
  if (r) {
    gchar **names;
    g_variant_get (r, "(^as)", &names);
    if (g_strv_length (names) == icons->len)
      for (guint i = 0; i < icons->len; i++)
        g_object_set_qdata_full (icons->pdata[i], type_q, g_utf8_casefold (names[i], -1), g_free);
    g_strfreev (names);
    g_variant_unref (r);
  }
  g_clear_object (&bus);
  g_variant_unref (arg);
  g_ptr_array_free (icons, TRUE);
}

static gint
cmp_icons (gconstpointer pa, gconstpointer pb, gpointer data)
{
  SortKey key = GPOINTER_TO_INT (data);
  gpointer a = ((IconRow *) pa)->icon, b = ((IconRow *) pb)->icon;
  gint ra = special_rank (a), rb = special_rank (b);
  if (ra != rb)
    return ra - rb;
  GFileInfo *ia = X.peek_info (a), *ib = X.peek_info (b);
  gint r = 0;
  if (ia && ib) {
    gboolean da = g_file_info_get_file_type (ia) == G_FILE_TYPE_DIRECTORY;
    gboolean db = g_file_info_get_file_type (ib) == G_FILE_TYPE_DIRECTORY;
    if (da != db)
      return da ? -1 : 1;     /* Win2K: folders first */
    const gchar *na = type_q ? g_object_get_qdata (a, type_q) : NULL, *nb = type_q ? g_object_get_qdata (b, type_q) : NULL;
    if (key == SORT_TYPE && na && nb) {
      r = g_utf8_collate (na, nb);
    } else if (key == SORT_TYPE) {
      gchar *ta = effective_ctype (ia), *tb = effective_ctype (ib);
      gchar *xa = ta ? g_content_type_get_description (ta) : g_strdup (""), *xb = tb ? g_content_type_get_description (tb) : g_strdup ("");
      r = g_utf8_collate (xa, xb);
      g_free (xa); g_free (xb); g_free (ta); g_free (tb);
    } else if (key == SORT_SIZE) {
      goffset sa = g_file_info_get_size (ia), sb = g_file_info_get_size (ib);
      r = sa < sb ? -1 : sa > sb;
    } else if (key == SORT_DATE) {
      guint64 ta = g_file_info_get_attribute_uint64 (ia, G_FILE_ATTRIBUTE_TIME_MODIFIED);
      guint64 tb = g_file_info_get_attribute_uint64 (ib, G_FILE_ATTRIBUTE_TIME_MODIFIED);
      r = ta < tb ? 1 : ta > tb ? -1 : 0;   /* newest first, like Win2K */
    }
  }
  if (r == 0) {
    GFile *fa = X.peek_file (a), *fb = X.peek_file (b);
    /* by the name as shown (extension hidden or not), like Explorer's sortname */
    gchar *na = fa && is_launcher (fa) ? launcher_name (fa) : g_strdup (X.peek_label (a) ? X.peek_label (a) : "");
    gchar *nb = fb && is_launcher (fb) ? launcher_name (fb) : g_strdup (X.peek_label (b) ? X.peek_label (b) : "");
    gchar *ca = g_utf8_casefold (na, -1), *cb = g_utf8_casefold (nb, -1);
    r = g_utf8_collate (ca, cb);
    if (r == 0 && fa && fb) {      /* same shown name ("empty" = empty.bmp, empty.wav): by the full file name */
      gchar *ba = g_file_get_basename (fa), *bb = g_file_get_basename (fb);
      r = g_strcmp0 (ba, bb);
      g_free (ba); g_free (bb);
    }
    g_free (na); g_free (nb); g_free (ca); g_free (cb);
  }
  return r;
}

static gboolean arranging;   /* TRUE while arrange() moves icons */

static void
arrange (GtkWidget *iv, SortKey key)
{
  GtkTreeModel *m;
  GList *rows = model_icons (iv, &m);
  gint nrows, ncols, n = g_list_length (rows), slots;
  if (!rows)
    return;
  grid_size (iv, &nrows, &ncols);
  slots = nrows * ncols;
  if (key == SORT_TYPE)
    ask_types (rows);
  rows = g_list_sort_with_data (rows, cmp_icons, GINT_TO_POINTER (key));
  if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
    g_message ("deskmenu: arrange %d icons in %dx%d", n, nrows, ncols);

  arranging = TRUE;
  if (X.line_up)
    X.line_up (iv);
  /* occupancy from the icons' current positions */
  IconRow **occ = g_new0 (IconRow *, slots);
  for (GList *l = rows; l; l = l->next) {
    gint16 r = -1, c = -1;
    X.get_pos (((IconRow *) l->data)->icon, &r, &c);
    if (r >= 0 && c >= 0 && r < nrows && c < ncols)
      occ[c * nrows + r] = l->data;
  }
  gint i = 0;
  for (GList *l = rows; l && i < slots; l = l->next, i++) {
    IconRow *ir = l->data;
    gint16 r = -1, c = -1;
    X.get_pos (ir->icon, &r, &c);
    if (r >= 0 && c >= 0 && c * nrows + r == i)
      continue;
    IconRow *other = occ[i];
    if (other && other != ir) {
      /* park the occupant in a free slot after the arranged block */
      gint j;
      for (j = slots - 1; j >= n && occ[j]; j--)
        ;
      if (j < n)
        for (j = slots - 1; j > i && occ[j]; j--)
          ;
      occ[i] = NULL;
      occ[j] = other;
      move_icon (iv, m, other, j % nrows, j / nrows);
    }
    if (r >= 0 && c >= 0 && r < nrows && c < ncols && occ[c * nrows + r] == ir)
      occ[c * nrows + r] = NULL;
    occ[i] = ir;
    move_icon (iv, m, ir, i % nrows, i / nrows);
  }
  g_free (occ);
  g_list_free_full (rows, (GDestroyNotify) icon_row_free);
  arranging = FALSE;
}

/* ---- settings (Auto Arrange, last sort key) */
static gchar *
conf_path (void)
{
  return g_build_filename (g_get_user_config_dir (), "paneless", "deskmenu.ini", NULL);
}

static gint
conf_get (const gchar *key, gint def)
{
  gchar *p = conf_path ();
  GKeyFile *k = g_key_file_new ();
  GError *e = NULL;
  gint v = def;
  if (g_key_file_load_from_file (k, p, G_KEY_FILE_NONE, NULL)) {
    v = g_key_file_get_integer (k, "desktop", key, &e);
    if (e) {
      v = def;
      g_error_free (e);
    }
  }
  g_key_file_unref (k);
  g_free (p);
  return v;
}

static void
conf_set (const gchar *key, gint v)
{
  gchar *p = conf_path (), *dir = g_path_get_dirname (p);
  GKeyFile *k = g_key_file_new ();
  g_mkdir_with_parents (dir, 0700);
  g_key_file_load_from_file (k, p, G_KEY_FILE_KEEP_COMMENTS, NULL);
  g_key_file_set_integer (k, "desktop", key, v);
  g_key_file_save_to_file (k, p, NULL);
  g_key_file_unref (k);
  g_free (p); g_free (dir);
}

static guint auto_idle;

/* the current icon view, searched from the mapped toplevels (xfdesktop may replace its view) */
static GtkWidget *
current_icon_view (void)
{
  GtkWidget *found = NULL;
  GList *tops = gtk_window_list_toplevels ();
  for (GList *l = tops; l && !found; l = l->next)
    if (gtk_widget_get_mapped (l->data))
      find_icon_view (l->data, &found);
  g_list_free (tops);
  return found;
}

static gboolean
auto_arrange_idle (gpointer data)
{
  auto_idle = 0;
  GtkWidget *iv = last_iv && gtk_widget_get_mapped (last_iv) ? last_iv : current_icon_view ();
  if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
    g_message ("deskmenu: auto arrange tick (view %p)", (void *) iv);
  if (iv && conf_get ("auto-arrange", 0))
    arrange (iv, conf_get ("sort", SORT_NAME));
  return G_SOURCE_REMOVE;
}

static void
model_changed (void)
{
  if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
    g_message ("deskmenu: model changed (auto=%d)", conf_get ("auto-arrange", 0));
  if (!auto_idle && conf_get ("auto-arrange", 0))
    auto_idle = g_timeout_add (300, auto_arrange_idle, NULL);
}

static GtkTreeModel *hooked_model;

static void
hook_model (GtkWidget *iv)
{
  GtkTreeModel *m = X.get_model (iv);
  if (!m || m == hooked_model)
    return;
  if (hooked_model) {
    g_signal_handlers_disconnect_by_func (hooked_model, model_changed, NULL);
    g_object_remove_weak_pointer (G_OBJECT (hooked_model), (gpointer *) &hooked_model);
  }
  if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
    g_message ("deskmenu: hooked model %p", (void *) m);
  hooked_model = m;
  g_object_add_weak_pointer (G_OBJECT (m), (gpointer *) &hooked_model);
  g_signal_connect_swapped (m, "row-inserted", G_CALLBACK (model_changed), NULL);
  g_signal_connect_swapped (m, "row-deleted", G_CALLBACK (model_changed), NULL);
  model_changed ();
}

/* the model is set (and re-set after reloads and grid resizes) after the view is realized */
static void
view_model_notify (GObject *iv, GParamSpec *ps, gpointer data)
{
  hook_model (GTK_WIDGET (iv));
}

/* Auto Arrange: an icon the user drags elsewhere snaps back into the arranged order, like Win2K.
 * Our own moves are skipped; any later echo finds every icon in place and moves nothing. */

static void
view_icon_moved (void)
{
  if (!arranging)
    model_changed ();
}

/* ---- in-place rename (Win2K edits the label under the icon) */
typedef struct {
  GtkWidget *win, *entry;
  GFile *file;
  gboolean launcher, special, done;
  gchar *ext;          /* extension hidden by Folder Options: edited without it, kept on commit */
  gint cx, top, maxw;  /* root x of the label centre, top of the box, widest box (the slot) */
  gint minw, minh, curw; /* never smaller than at the start, so the label underneath stays covered */
  GtkWidget *iv;
  gint16 row, col;
  gint x, y;           /* where the icon lies */
} Rename;

static void renamed (Rename *r, GFile *to);
static void park (Rename *r);

static gboolean
bad_name (const gchar *s)
{
  return strpbrk (s, "\\/:*?\"<>|") != NULL;
}

static void
rename_finish (Rename *r, gboolean commit)
{
  if (r->done)
    return;
  r->done = TRUE;
  GdkSeat *seat = gdk_display_get_default_seat (gdk_display_get_default ());
  gdk_seat_ungrab (seat);
  GtkTextBuffer *buf = gtk_text_view_get_buffer (GTK_TEXT_VIEW (r->entry));
  GtkTextIter ts, te;
  gtk_text_buffer_get_bounds (buf, &ts, &te);
  gchar *txt = gtk_text_buffer_get_text (buf, &ts, &te, FALSE);
  g_strdelimit (txt, "\r\n\t", ' ');     /* a pasted line break is not part of a file name */
  g_strstrip (txt);
  gtk_widget_destroy (r->win);
  if (commit && *txt) {
    if (bad_name (txt)) {
      msgbox ("Rename", "A filename cannot contain any of the following characters:\n\t\\ / : * ? \" < > |",
              GTK_MESSAGE_ERROR);
    } else if (r->launcher) {
      gchar *path = g_file_get_path (r->file), *old = launcher_name (r->file);
      if (strcmp (old, txt)) {
        GKeyFile *k = g_key_file_new ();
        if (g_key_file_load_from_file (k, path, G_KEY_FILE_KEEP_COMMENTS | G_KEY_FILE_KEEP_TRANSLATIONS, NULL)) {
          gchar **keys = g_key_file_get_keys (k, G_KEY_FILE_DESKTOP_GROUP, NULL, NULL);
          for (gchar **kk = keys; kk && *kk; kk++)
            if (g_str_has_prefix (*kk, "Name["))
              g_key_file_remove_key (k, G_KEY_FILE_DESKTOP_GROUP, *kk, NULL);
          g_strfreev (keys);
          g_key_file_set_string (k, G_KEY_FILE_DESKTOP_GROUP, G_KEY_FILE_DESKTOP_KEY_NAME, txt);
          gchar *target = g_strdup (path);
          gboolean known = launcher_trusted (path);
          if (!r->special) {      /* shortcuts: the file name follows the name, like a .lnk */
            gchar *dir = g_path_get_dirname (path), *fn = g_strdup_printf ("%s.desktop", txt);
            g_free (target);
            target = g_build_filename (dir, fn, NULL);
            if (g_file_test (target, G_FILE_TEST_EXISTS)) {
              g_free (target);
              target = g_strdup (path);
            }
            g_free (dir); g_free (fn);
          }
          if (g_key_file_save_to_file (k, target, NULL)) {
            if (strcmp (target, path)) {
              GFile *n = g_file_new_for_path (target);
              park (r);
              g_unlink (path);
              renamed (r, n);
              g_object_unref (n);
            }
            g_chmod (target, 0755);
            if (known)
              trust_launcher (target);
          }
          g_free (target);
        }
        g_key_file_unref (k);
      }
      g_free (path); g_free (old);
    } else {
      gchar *oldname = g_file_get_basename (r->file);
      if (r->ext) {      /* Explorer: the hidden extension stays unless the new name already ends with it */
        gchar *ft = g_utf8_casefold (txt, -1), *fe = g_utf8_casefold (r->ext, -1);
        if (!g_str_has_suffix (ft, fe)) {
          gchar *t = g_strconcat (txt, r->ext, NULL);
          g_free (txt);
          txt = t;
        }
        g_free (ft); g_free (fe);
      }
      GError *e = NULL;
      if (strcmp (oldname, txt))
        park (r);
      GFile *n = strcmp (oldname, txt) ? g_file_set_display_name (r->file, txt, NULL, &e) : NULL;
      if (e) {
        /* Win2K shell32 wording (IDS_RENAME_ERROR family) */
        const gchar *why =
          g_error_matches (e, G_IO_ERROR, G_IO_ERROR_EXISTS)
            ? "A file with the name you specified already exists. Specify a different filename."
          : g_error_matches (e, G_IO_ERROR, G_IO_ERROR_PERMISSION_DENIED)
            ? "Access is denied.\n\nMake sure the disk is not full or write-protected and that the file is not currently in use."
          : e->message;
        /* the name as shown on the desktop: without the hidden extension */
        gint shown = r->ext && g_str_has_suffix (oldname, r->ext) ? (gint) (strlen (oldname) - strlen (r->ext)) : -1;
        gchar *msg = g_strdup_printf ("Cannot rename %.*s: %s", shown, oldname, why);
        renamed (r, r->file);
        msgbox ("Error Renaming File or Folder", msg, GTK_MESSAGE_ERROR);
        g_free (msg);
        g_error_free (e);
      }
      if (n) {
        renamed (r, n);
        g_object_unref (n);
      }
      g_free (oldname);
    }
  }
  g_free (txt);
  g_object_unref (r->file);
  g_free (r->ext);
  g_free (r);
}

static gboolean
rename_key (GtkWidget *w, GdkEventKey *ev, Rename *r)
{
  if (ev->keyval == GDK_KEY_Escape) {
    rename_finish (r, FALSE);
    return TRUE;
  }
  if (ev->keyval == GDK_KEY_Return || ev->keyval == GDK_KEY_KP_Enter) {
    rename_finish (r, TRUE);
    return TRUE;
  }
  return FALSE;
}

static gboolean
rename_button (GtkWidget *w, GdkEventButton *ev, Rename *r)
{
  /* clicks on xfdesktop's own windows come here through the GTK grab, clicks on other clients through the seat grab */
  gint ww, wh, ox, oy;
  gtk_window_get_size (GTK_WINDOW (r->win), &ww, &wh);
  gdk_window_get_origin (gtk_widget_get_window (r->win), &ox, &oy);
  if (ev->x_root < ox || ev->y_root < oy || ev->x_root >= ox + ww || ev->y_root >= oy + wh) {
    rename_finish (r, TRUE);     /* click elsewhere commits, like Win2K */
    return TRUE;
  }
  return FALSE;
}

static void
rename_grab (Rename *r)
{
  GdkSeat *seat = gdk_display_get_default_seat (gdk_display_get_default ());
  gdk_seat_grab (seat, gtk_widget_get_window (r->win), GDK_SEAT_CAPABILITY_ALL, TRUE, NULL, NULL, NULL, NULL);
}

static gboolean
rename_map (GtkWidget *w, GdkEvent *ev, Rename *r)
{
  rename_grab (r);
  gtk_grab_add (r->win);
  gtk_widget_grab_focus (r->entry);
  return FALSE;
}

/* width follows the text (plus room to type) up to the slot, then the text wraps; keep the box centred */
static void
rename_fit (Rename *r)
{
  if (r->done)
    return;
  GtkTextBuffer *buf = gtk_text_view_get_buffer (GTK_TEXT_VIEW (r->entry));
  GtkTextIter a, b;
  gtk_text_buffer_get_bounds (buf, &a, &b);
  gchar *t = gtk_text_buffer_get_text (buf, &a, &b, FALSE);
  PangoLayout *lay = gtk_widget_create_pango_layout (r->entry, *t ? t : " ");
  gint tw = 0, th = 0;
  pango_layout_get_pixel_size (lay, &tw, &th);
  g_object_unref (lay);
  g_free (t);
  gint w = MAX (CLAMP (tw + 8, 16, r->maxw), r->minw);
  r->curw = w;
  gtk_widget_set_size_request (r->entry, w, r->minh > 0 ? r->minh : -1);
  gtk_window_resize (GTK_WINDOW (r->win), 1, 1);     /* shrink back to the text when it gets shorter */
  gtk_window_move (GTK_WINDOW (r->win), r->cx - (w + 2) / 2, r->top);
}

static void
start_rename (GtkWidget *iv, gpointer icon)
{
  GFile *f = X.peek_file (icon);
  gint16 row = -1, col = -1;
  gint x0, y0, x1, tx, ty, ox, oy;
  if (!f || !X.get_pos (icon, &row, &col) || row < 0)
    return;
  gint ax, ay, bx, by;
  if (!icon_place (iv, row, col, &x0, &y0))
    return;
  x1 = x0 + 75;
  if (X.slot_to_widget (iv, 0, 0, &ax, &ay) && X.slot_to_widget (iv, 1, 1, &bx, &by)) {
    x1 = x0 + (bx - ax);
  }
  gtk_widget_translate_coordinates (iv, gtk_widget_get_toplevel (iv), 0, 0, &tx, &ty);
  gdk_window_get_origin (gtk_widget_get_window (gtk_widget_get_toplevel (iv)), &ox, &oy);

  Rename *r = g_new0 (Rename, 1);
  r->file = g_object_ref (f);
  r->iv = iv; r->row = row; r->col = col; r->x = x0; r->y = y0;
  r->launcher = is_launcher (f);
  r->special = r->launcher && launcher_kind (f) != K_LAUNCHER;
  gchar *name;
  if (r->launcher)
    name = launcher_name (f);
  else {
    GFileInfo *i = X.peek_info (icon);
    name = g_strdup (i ? g_file_info_get_display_name (i) : g_file_peek_path (f));
    if ((r->ext = hidden_ext (icon, name)))
      name[strlen (name) - strlen (r->ext)] = 0;
  }
  r->win = gtk_window_new (GTK_WINDOW_POPUP);
  gtk_window_set_type_hint (GTK_WINDOW (r->win), GDK_WINDOW_TYPE_HINT_POPUP_MENU);
  gtk_widget_set_name (r->win, "paneless-deskmenu-rename");
  gtk_container_set_border_width (GTK_CONTAINER (r->win), 1);     /* the 1 px black frame */
  /* Win2K's in-place edit is a multi-line edit control: centred text that wraps at the icon spacing and grows
   * downwards, sized to the text while it is short */
  r->entry = gtk_text_view_new ();
  gtk_widget_set_name (r->entry, "paneless-deskmenu-rename-entry");
  gtk_text_view_set_wrap_mode (GTK_TEXT_VIEW (r->entry), GTK_WRAP_WORD_CHAR);
  gtk_text_view_set_justification (GTK_TEXT_VIEW (r->entry), GTK_JUSTIFY_CENTER);
  gtk_text_view_set_accepts_tab (GTK_TEXT_VIEW (r->entry), FALSE);
  gtk_text_view_set_left_margin (GTK_TEXT_VIEW (r->entry), 1);
  gtk_text_view_set_right_margin (GTK_TEXT_VIEW (r->entry), 1);
  gtk_text_view_set_pixels_above_lines (GTK_TEXT_VIEW (r->entry), 2);   /* covers the selected label behind it */
  gtk_text_view_set_pixels_below_lines (GTK_TEXT_VIEW (r->entry), 2);
  gtk_text_buffer_set_text (gtk_text_view_get_buffer (GTK_TEXT_VIEW (r->entry)), name, -1);
  gtk_container_add (GTK_CONTAINER (r->win), r->entry);
  GtkCssProvider *css = gtk_css_provider_new ();
  gtk_css_provider_load_from_data (css,
    "#paneless-deskmenu-rename { background: #000000; padding: 0; }"
    "#paneless-deskmenu-rename-entry, #paneless-deskmenu-rename-entry text { background-color: #ffffff; color: #000000;"
    "  font: 8pt Tahoma; border: none; box-shadow: none; padding: 0; margin: 0; }"
    "#paneless-deskmenu-rename-entry text selection { background-color: #0a246a; color: #ffffff; }", -1, NULL);
  gtk_style_context_add_provider (gtk_widget_get_style_context (r->win), GTK_STYLE_PROVIDER (css), 801);
  gtk_style_context_add_provider (gtk_widget_get_style_context (r->entry), GTK_STYLE_PROVIDER (css), 801);
  g_object_unref (css);
  gint sw = x1 - x0;
  r->maxw = MAX (sw - 2, 24);
  r->cx = ox + tx + x0 + sw / 2;       /* the text stays where the label had it (dragicons/ grid, 75 px squares) */
  r->top = oy + ty + y0 + 35;
  rename_fit (r);
  r->minw = r->curw;
  gtk_widget_get_preferred_height_for_width (r->entry, r->curw, &r->minh, NULL);
  rename_fit (r);
  g_signal_connect_swapped (gtk_text_view_get_buffer (GTK_TEXT_VIEW (r->entry)), "changed", G_CALLBACK (rename_fit), r);
  g_signal_connect (r->entry, "key-press-event", G_CALLBACK (rename_key), r);
  g_signal_connect (r->win, "button-press-event", G_CALLBACK (rename_button), r);
  g_signal_connect (r->win, "map-event", G_CALLBACK (rename_map), r);
  gtk_widget_add_events (r->win, GDK_BUTTON_PRESS_MASK);
  gtk_widget_show_all (r->win);
  GtkTextBuffer *buf = gtk_text_view_get_buffer (GTK_TEXT_VIEW (r->entry));
  GtkTextIter bs, be;
  gtk_text_buffer_get_bounds (buf, &bs, &be);
  gtk_text_buffer_select_range (buf, &bs, &be);
  g_free (name);
}

/* wait for a new file to show up as an icon, place it where the menu was opened, then rename it */
typedef struct { GtkWidget *iv; GFile *file, *old; gint tries, row, col; } NewWait;   /* old: renamed from this */

static gpointer
selected_icon (GtkWidget *iv, gint *count)
{
  GList *sel = X.get_selected (iv);
  GtkTreeModel *m = X.get_model (iv);
  GtkTreeIter it;
  gpointer icon = NULL;
  *count = g_list_length (sel);
  if (*count == 1 && m && gtk_tree_model_get_iter (m, &it, sel->data))
    icon = X.filter_icon (m, &it);
  g_list_free_full (sel, (GDestroyNotify) gtk_tree_path_free);
  return icon;
}

static gboolean
new_wait_tick (gpointer data)
{
  NewWait *w = data;
  gpointer icon = icon_for_file (w->iv, w->file);
  if ((!icon || (w->old && icon_for_file (w->iv, w->old))) && ++w->tries < 30)
    return G_SOURCE_CONTINUE;
  if (icon) {
    if (w->row >= 0 && w->col >= 0) {
      GtkTreeModel *m;
      GList *rows = model_icons (w->iv, &m);
      gboolean busy = FALSE;
      IconRow *mine = NULL;
      for (GList *l = rows; l; l = l->next) {
        gint16 r, c;
        IconRow *ir = l->data;
        if (ir->icon == icon)
          mine = ir;
        else if (X.get_pos (ir->icon, &r, &c) && r == w->row && c == w->col)
          busy = TRUE;
      }
      gint16 r = -1, c = -1;
      gboolean there = mine && X.get_pos (icon, &r, &c) && r == w->row && c == w->col;
      if (mine && !busy && !there)
        move_icon (w->iv, m, mine, w->row, w->col);
      if (w->old && !busy && !there && ++w->tries < 30) {       /* the view may still count the old icon's slot as taken */
        g_list_free_full (rows, (GDestroyNotify) icon_row_free);
        return G_SOURCE_CONTINUE;
      }
      GtkTreeIter it;
      gint n = 0;
      if (w->old && mine && !selected_icon (w->iv, &n) && n == 0 && gtk_tree_model_get_iter (m, &it, mine->path))
        X.select_item (w->iv, &it);
      g_list_free_full (rows, (GDestroyNotify) icon_row_free);
    }
    if (!w->old)
      start_rename (w->iv, icon);
  }
  g_clear_object (&w->old);
  g_object_unref (w->file);
  g_free (w);
  return G_SOURCE_REMOVE;
}

/* xfdesktop never gives a removed icon's slot back to its successor, so the old icon first steps aside to the last free slot */
static void
park (Rename *r)
{
  GtkTreeModel *m;
  GList *rows = model_icons (r->iv, &m);
  IconRow *mine = NULL;
  gint nr, nc;
  grid_size (r->iv, &nr, &nc);
  gboolean *used = g_new0 (gboolean, nr * nc);
  for (GList *l = rows; l; l = l->next) {
    IconRow *ir = l->data;
    gint16 a, b;
    GFile *f = X.peek_file (ir->icon);
    if (f && g_file_equal (f, r->file))
      mine = ir;
    if (X.get_pos (ir->icon, &a, &b) && a >= 0 && b >= 0 && a < nr && b < nc)
      used[b * nr + a] = TRUE;
  }
  for (gint i = nr * nc - 1; mine && i >= 0; i--)
    if (!used[i]) {
      move_icon (NULL, m, mine, i % nr, i / nr);       /* for a moment only: not stored */
      break;
    }
  g_free (used);
  g_list_free_full (rows, (GDestroyNotify) icon_row_free);
}

/* xfdesktop drops the old icon and puts the new name in the next free slot, unselected: Win2K leaves it where it was */
static void
renamed (Rename *r, GFile *to)
{
  NewWait *w = g_new0 (NewWait, 1);
  w->iv = r->iv;
  w->file = g_object_ref (to);
  if (to != r->file && !r->launcher) {
    gchar *a = g_file_get_uri (r->file), *b = g_file_get_uri (to);
    explorer_action ("renamed", g_variant_new ("(ss)", a, b));
    g_free (a); g_free (b);
  }
  w->old = to == r->file ? g_file_new_for_path ("/nonexistent") : g_object_ref (r->file);
  w->row = r->row;
  w->col = r->col;
  if (X.pending && g_file_peek_path (to))        /* the renamed icon stays where it is */
    X.pending (r->iv, g_file_peek_path (to), r->row, r->col, r->x, r->y);
  g_timeout_add (50, new_wait_tick, w);
}

static void
created (Ctx *c, const gchar *path)
{
  if (!c->iv)
    return;
  NewWait *w = g_new0 (NewWait, 1);
  w->iv = c->iv;
  w->file = g_file_new_for_path (path);
  w->row = c->dest_row;
  w->col = c->dest_col;
  g_timeout_add (100, new_wait_tick, w);
}

#include "paneless-scraps.h"
#include "paneless-webdesk.h"

/* ---- actions */
enum {
  A_OPEN = 1, A_EXPLORE, A_SEARCH, A_MANAGE, A_MAPDRIVE, A_DISCONNECT, A_SHORTCUT, A_RENAME, A_PROPS,
  A_EMPTYTRASH, A_FINDCOMP, A_SENDTO_DESK, A_SENDTO_MAIL, A_SENDTO_DOCS, A_CUT, A_COPY, A_PASTE,
  A_PASTE_SHORTCUT, A_DELETE, A_OPENWITH, A_ARR_NAME, A_ARR_TYPE, A_ARR_SIZE, A_ARR_DATE, A_AUTOARRANGE,
  A_LINEUP, A_REFRESH, A_NEW_FOLDER, A_NEW_SHORTCUT, A_NEW_BRIEFCASE, A_NEW_BMP, A_NEW_WORDPAD, A_NEW_TXT,
  A_NEW_WAV, A_AD_CUSTOMIZE, A_AD_NEWITEM, A_AD_WEB, A_AD_ICONS, A_SENDTO, A_UNDO, A_SHARING, A_RUNAS, A_OPENBY,
  A_NEW_OTHER, A_AD_LOCK, A_AD_SYNC
};

static const gchar *
explore_alias (Kind k)
{
  switch (k) {
  case K_MYCOMPUTER: return "mycomputer";
  case K_MYDOCS: return "mydocs";
  case K_NETWORK: return "network";
  case K_RECYCLE: return "recycle";
  default: return NULL;
  }
}

static void
create_shortcut (Ctx *c)
{
  const gchar *desk = desktop_dir ();
  GList *plain = NULL;
  for (GList *l = c->files; l; l = l->next) {
    GFile *f = l->data;
    if (is_launcher (f)) {
      /* a copy of the launcher named "Shortcut to X" (Win2K puts it on the desktop) */
      gchar *src = g_file_get_path (f), *name = launcher_name (f);
      gchar *title = g_strdup_printf ("Shortcut to %s", name);
      gchar *dst = unique_child (desk, title, ".desktop");
      GKeyFile *k = g_key_file_new ();
      if (dst && g_key_file_load_from_file (k, src, G_KEY_FILE_KEEP_COMMENTS, NULL)) {
        gchar **keys = g_key_file_get_keys (k, G_KEY_FILE_DESKTOP_GROUP, NULL, NULL);
        for (gchar **kk = keys; kk && *kk; kk++)
          if (g_str_has_prefix (*kk, "Name["))
            g_key_file_remove_key (k, G_KEY_FILE_DESKTOP_GROUP, *kk, NULL);
        g_strfreev (keys);
        g_key_file_set_string (k, G_KEY_FILE_DESKTOP_GROUP, G_KEY_FILE_DESKTOP_KEY_NAME, title);
        if (g_key_file_save_to_file (k, dst, NULL)) {
          g_chmod (dst, 0755);
          if (launcher_trusted (src))
            trust_launcher (dst);
        }
      }
      g_key_file_unref (k);
      g_free (src); g_free (name); g_free (title); g_free (dst);
    } else
      plain = g_list_append (plain, f);
  }
  if (plain) {
    gchar *duri = g_filename_to_uri (desk, NULL, NULL);
    fm_call ("org.xfce.FileManager", "LinkInto",
             g_variant_new ("(s@assss)", desk, uri_array (plain), desk, display_name (), ""));
    g_free (duri);
    g_list_free (plain);
  }
}

static void
paste_shortcut_cb (GtkClipboard *cb, GtkSelectionData *sd, gpointer data)
{
  const gchar *desk = data;
  if (!sd || gtk_selection_data_get_length (sd) <= 0)
    return;
  gchar *txt = g_strndup ((const gchar *) gtk_selection_data_get_data (sd), gtk_selection_data_get_length (sd));
  gchar **lines = g_strsplit (txt, "\n", -1);
  GVariantBuilder b;
  g_variant_builder_init (&b, G_VARIANT_TYPE ("as"));
  gint n = 0;
  for (gint i = 1; lines[i]; i++)        /* line 0 is "copy" or "cut" */
    if (*g_strstrip (lines[i])) {
      g_variant_builder_add (&b, "s", lines[i]);
      n++;
    }
  if (n)
    fm_call ("org.xfce.FileManager", "LinkInto", g_variant_new ("(sassss)", desk, &b, desk, display_name (), ""));
  else
    g_variant_builder_clear (&b);
  g_strfreev (lines);
  g_free (txt);
}

static void
new_file (Ctx *c, const gchar *base, const gchar *ext, const gchar *data, gsize len)
{
  gchar *p = unique_child (desktop_dir (), base, ext);
  if (p && g_file_set_contents (p, data ? data : "", data ? (gssize) len : 0, NULL))
    created (c, p);
  g_free (p);
}

static const guchar EMPTY_BMP[] = {   /* 1x1 white 24-bit BMP */
  'B','M', 58,0,0,0, 0,0,0,0, 54,0,0,0, 40,0,0,0, 1,0,0,0, 1,0,0,0, 1,0, 24,0, 0,0,0,0, 4,0,0,0,
  0x13,0x0b,0,0, 0x13,0x0b,0,0, 0,0,0,0, 0,0,0,0, 0xff,0xff,0xff,0 };
static const guchar EMPTY_WAV[] = {   /* PCM 22050 Hz 8-bit mono, no samples */
  'R','I','F','F', 36,0,0,0, 'W','A','V','E', 'f','m','t',' ', 16,0,0,0, 1,0, 1,0, 0x22,0x56,0,0,
  0x22,0x56,0,0, 1,0, 8,0, 'd','a','t','a', 0,0,0,0 };

static void
on_activate (GtkMenuItem *mi, gpointer data)
{
  Ctx *c = g_object_get_data (G_OBJECT (mi), KEY_CTX);
  gint act = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (mi), KEY_ACT));
  GFile *f0 = c->files ? c->files->data : NULL;
  gchar *path0 = f0 ? g_file_get_path (f0) : NULL;
  const gchar *desk = desktop_dir ();
  gpointer clip = X.clip_get (gdk_display_get_default ());

  switch (act) {
  case A_OPEN:
    for (GList *l = c->files; l; l = l->next) {
      gchar *p = g_file_get_path (l->data), *u = g_file_get_uri (l->data);
      if (is_launcher (l->data))
        launch_desktop_file (p);
      else
        fm_call ("org.xfce.FileManager", "Launch", g_variant_new ("(sss)", u, display_name (), ""));
      g_free (p); g_free (u);
    }
    break;
  case A_EXPLORE: {
    const gchar *alias = explore_alias (c->kind);
    gchar *arg = alias ? g_strdup_printf ("/e,%s", alias) : g_strdup_printf ("/e,%s", path0);
    const gchar *argv[] = { "paneless-explorer", arg, NULL };
    spawn (argv);
    g_free (arg);
    break;
  }
  case A_SEARCH: {
    const gchar *where = c->kind == K_MYCOMPUTER ? NULL : c->kind == K_MYDOCS ? docs_dir () : path0;
    const gchar *argv[] = { "paneless-search", where, NULL };
    spawn (argv);
    break;
  }
  case A_FINDCOMP: {
    const gchar *argv[] = { "paneless-search", "--computers", NULL };
    spawn (argv);
    break;
  }
  case A_MANAGE: {
    const gchar *a1[] = { "compmgmt", NULL }, *a2[] = { "paneless-cpl", "compmgmt", NULL };
    spawn (have ("compmgmt") ? a1 : a2);
    break;
  }
  case A_MAPDRIVE: case A_DISCONNECT: {
    const gchar *argv[] = { HELPER, act == A_MAPDRIVE ? "mapdrive" : "disconnect", NULL };
    spawn (argv);
    break;
  }
  case A_SHORTCUT:
    create_shortcut (c);
    break;
  case A_RENAME:
    if (c->icons && c->iv)
      start_rename (c->iv, c->icons->data);
    break;
  case A_SHARING: {   /* the Sharing page of the folder's Properties (explorer/ show_properties) */
    gchar *u = path0 ? g_filename_to_uri (path0, NULL, NULL) : NULL;
    gchar *page = u ? g_strconcat (u, "#Sharing", NULL) : NULL;
    if (page)
      fm_call ("org.xfce.FileManager", "DisplayFileProperties", g_variant_new ("(sss)", page, display_name (), ""));
    g_free (page);
    g_free (u);
    break;
  }
  case A_PROPS:
    switch (c->kind) {
    case K_DESKTOP: launch_cpl ("desk"); break;
    case K_MYCOMPUTER: launch_cpl ("sysdm"); break;
    case K_IE: launch_cpl ("inetcpl"); break;
    case K_NETWORK: {
      const gchar *a1[] = { "paneless-ncpa", NULL };
      if (have ("paneless-ncpa")) spawn (a1); else launch_cpl ("ncpa");
      break;
    }
    case K_MYDOCS: {
      gchar *u = g_filename_to_uri (docs_dir (), NULL, NULL);
      fm_call ("org.xfce.FileManager", "DisplayFileProperties", g_variant_new ("(sss)", u, display_name (), ""));
      g_free (u);
      break;
    }
    case K_RECYCLE: {
      const gchar *argv[] = { HELPER, "recycleprops", NULL };
      spawn (argv);
      break;
    }
    case K_MULTI: {   /* one combined sheet ("readme.txt, ..."), like Win2K: FileManager1 takes a list */
      GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
      if (bus) {
        g_dbus_connection_call (bus, "org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
                                "org.freedesktop.FileManager1", "ShowItemProperties",
                                g_variant_new ("(@ass)", uri_array (c->files), ""),
                                NULL, G_DBUS_CALL_FLAGS_NONE, 120000, NULL, NULL, NULL);
        g_object_unref (bus);
      }
      break;
    }
    default: {
      gchar *u = g_file_get_uri (f0);
      fm_call ("org.xfce.FileManager", "DisplayFileProperties", g_variant_new ("(sss)", u, display_name (), ""));
      g_free (u);
    }
    }
    break;
  case A_EMPTYTRASH:
    fm_call ("org.xfce.Trash", "EmptyTrash", g_variant_new ("(ss)", display_name (), ""));
    break;
  case A_SENDTO: {
    GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
    if (bus) {
      g_dbus_connection_call (bus, "org.paneless.Explorer", "/org/paneless/Shell", "org.paneless.Shell", "SendTo",
                              g_variant_new ("(s@as)", (const gchar *) g_object_get_data (G_OBJECT (mi), "paneless-entry"), uri_array (c->files)),
                              NULL, G_DBUS_CALL_FLAGS_NONE, 5000, NULL, NULL, NULL);
      g_object_unref (bus);
    }
    break;
  }
  case A_UNDO:
    explorer_action ("undo", NULL);
    break;
  case A_SENDTO_DESK: {
    GList *plain = NULL;
    for (GList *l = c->files; l; l = l->next)
      plain = g_list_append (plain, l->data);
    fm_call ("org.xfce.FileManager", "LinkInto", g_variant_new ("(s@assss)", desk, uri_array (plain), desk, display_name (), ""));
    g_list_free (plain);
    break;
  }
  case A_SENDTO_MAIL: {
    GPtrArray *a = g_ptr_array_new_with_free_func (g_free);
    g_ptr_array_add (a, g_strdup ("xdg-email"));
    for (GList *l = c->files; l; l = l->next) {
      g_ptr_array_add (a, g_strdup ("--attach"));
      g_ptr_array_add (a, g_file_get_path (l->data));
    }
    g_ptr_array_add (a, NULL);
    spawn ((const gchar *const *) a->pdata);
    g_ptr_array_free (a, TRUE);
    break;
  }
  case A_SENDTO_DOCS:
    fm_call ("org.xfce.FileManager", "CopyInto", g_variant_new ("(s@assss)", desk, uri_array (c->files), docs_dir (), display_name (), ""));
    break;
  case A_CUT:
    X.clip_cut (clip, c->icons);
    break;
  case A_COPY:
    X.clip_copy (clip, c->icons);
    break;
  case A_PASTE: {
    GFile *target = (c->kind == K_FOLDER && f0) ? g_object_ref (f0) : g_file_new_for_path (desk);
    X.clip_paste (clip, target, c->desktop, NULL);
    g_object_unref (target);
    break;
  }
  case A_PASTE_SHORTCUT:
    gtk_clipboard_request_contents (gtk_clipboard_get (GDK_SELECTION_CLIPBOARD),
                                    gdk_atom_intern_static_string ("x-special/gnome-copied-files"),
                                    paste_shortcut_cb, (gpointer) desk);
    break;
  case A_DELETE:
    fm_call ("org.xfce.Trash", "MoveToTrash", g_variant_new ("(@asss)", uri_array (c->files), display_name (), ""));
    break;
  case A_RUNAS: {
    gchar *p = g_file_get_path (f0);
    if (p)
      spawn ((const gchar *const[]) { "paneless-cpl2", "runas", p, NULL });
    g_free (p);
    break;
  }
  case A_OPENBY: {
    GDesktopAppInfo *app = g_desktop_app_info_new (g_object_get_data (G_OBJECT (mi), "paneless-entry"));
    if (app) {
      GdkAppLaunchContext *lc = gdk_display_get_app_launch_context (gdk_display_get_default ());
      gdk_app_launch_context_set_timestamp (lc, gtk_get_current_event_time ());
      g_app_info_launch (G_APP_INFO (app), c->files, G_APP_LAUNCH_CONTEXT (lc), NULL);
      g_object_unref (lc);
      g_object_unref (app);
    }
    break;
  }
  case A_OPENWITH: {
    gchar *u = g_file_get_uri (f0);
    fm_call ("org.xfce.FileManager", "DisplayChooserDialog", g_variant_new ("(sbss)", u, FALSE, display_name (), ""));
    g_free (u);
    break;
  }
  case A_ARR_NAME: case A_ARR_TYPE: case A_ARR_SIZE: case A_ARR_DATE:
    conf_set ("sort", act - A_ARR_NAME);
    if (c->iv)
      arrange (c->iv, act - A_ARR_NAME);
    break;
  case A_AUTOARRANGE: {
    gboolean on = gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (mi));
    conf_set ("auto-arrange", on);
    if (on && c->iv)
      arrange (c->iv, conf_get ("sort", SORT_NAME));
    break;
  }
  case A_LINEUP:      /* every icon goes to its slot, the nearest free one */
    if (c->iv && X.line_up)
      X.line_up (c->iv);
    break;
  case A_REFRESH:     /* xfdesktop's own: it hides the view until all files are read; reloading only the model lets every icon take the first free slot */
    if (G_IS_ACTION_GROUP (g_application_get_default ()))
      g_action_group_activate_action (G_ACTION_GROUP (g_application_get_default ()), "reload", NULL);
    if (W.show)
      wd_run ("sync", NULL, NULL);
    break;
  case A_NEW_FOLDER: case A_NEW_BRIEFCASE: {
    gchar *p = unique_child (desk, act == A_NEW_FOLDER ? "New Folder" : "New Briefcase", "");
    if (p && (act == A_NEW_FOLDER ? g_mkdir (p, 0755) == 0 : make_briefcase (p)))
      created (c, p);
    g_free (p);
    break;
  }
  case A_NEW_SHORTCUT: {
    const gchar *argv[] = { HELPER, "newshortcut", desk, NULL };
    spawn (argv);
    break;
  }
  case A_NEW_BMP: new_file (c, "New Bitmap Image", ".bmp", (const gchar *) EMPTY_BMP, sizeof EMPTY_BMP); break;
  case A_NEW_WORDPAD: {
    static const gchar rtf[] = "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Times New Roman;}}\\f0\\fs20 \\par}";
    new_file (c, "New WordPad Document", ".rtf", rtf, sizeof rtf - 1);
    break;
  }
  case A_NEW_TXT: new_file (c, "New Text Document", ".txt", NULL, 0); break;
  case A_NEW_WAV: new_file (c, "New Wave Sound", ".wav", (const gchar *) EMPTY_WAV, sizeof EMPTY_WAV); break;
  case A_NEW_OTHER: {      /* an empty document of a Windows program's type (~/.local/share/paneless/shellnew, wine-types.py) */
    const gchar *file = g_object_get_data (G_OBJECT (mi), "paneless-entry");
    gchar *base = g_path_get_basename (file), *dot = strrchr (base, '.'), *data = NULL, *name;
    gsize len = 0;
    if (dot && g_file_get_contents (file, &data, &len, NULL)) {
      gchar *ext = g_strdup (dot);
      *dot = 0;
      name = g_strconcat ("New ", base, NULL);
      new_file (c, name, ext, data, len);
      g_free (name);
      g_free (ext);
      g_free (data);
    }
    g_free (base);
    break;
  }
  case A_AD_CUSTOMIZE: case A_AD_NEWITEM: {
    const gchar *argv[] = { "paneless-cpl2", act == A_AD_NEWITEM ? "webnew" : "display", act == A_AD_NEWITEM ? NULL : "Web", NULL };
    spawn (argv);
    break;
  }
  case A_AD_WEB: case A_AD_LOCK:
    wd_run (act == A_AD_WEB ? "show" : "lock", gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (mi)) ? "on" : "off", NULL);
    break;
  case A_AD_SYNC:
    wd_run ("sync", NULL, NULL);
    break;
  case A_AD_ICONS: {
    gboolean on = gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (mi));
    const gchar *argv[] = { "xfconf-query", "-c", "xfce4-desktop", "-p", "/desktop-icons/style", "-n", "-t", "int", "-s", on ? "2" : "0", NULL };
    spawn (argv);
    break;
  }
  }
  g_free (path0);
}

/* ---- menu building */
/* gpedit.msc: is this left out of the menu? */
static gboolean
item_off (gint act, Ctx *c)
{
  switch (act) {
  case A_SEARCH: return paneless_policy_on ("NoFind");
  case A_MANAGE: return paneless_policy_on ("NoManageMyComputerVerb");
  case A_MAPDRIVE: case A_DISCONNECT: return paneless_policy_on ("NoNetConnectDisconnect");
  case A_PROPS: return c && ((c->kind == K_MYCOMPUTER && paneless_policy_on ("NoPropertiesMyComputer")) ||
                             (c->kind == K_MYDOCS && paneless_policy_on ("NoPropertiesMyDocuments")));
  default: return FALSE;
  }
}

static GtkWidget *
item (GtkWidget *menu, const gchar *win_label, gint act, Ctx *c, gboolean bold, gboolean sensitive)
{
  /* Win2K "&" mnemonics -> GTK "_" */
  GString *s = g_string_new (NULL);
  for (const gchar *p = win_label; *p; p++) {
    if (*p == '&')
      g_string_append_c (s, '_');
    else if (*p == '_')
      g_string_append (s, "__");
    else
      g_string_append_c (s, *p);
  }
  GtkWidget *mi = gtk_menu_item_new_with_mnemonic (s->str);
  if (bold) {
    GtkWidget *l = gtk_bin_get_child (GTK_BIN (mi));
    gchar *esc = g_markup_escape_text (s->str, -1), *mk = g_strdup_printf ("<b>%s</b>", esc);
    gtk_label_set_markup_with_mnemonic (GTK_LABEL (l), mk);
    g_free (esc); g_free (mk);
  }
  g_string_free (s, TRUE);
  gtk_widget_set_sensitive (mi, sensitive);
  if (act) {
    g_object_set_data (G_OBJECT (mi), KEY_CTX, c);
    g_object_set_data (G_OBJECT (mi), KEY_ACT, GINT_TO_POINTER (act));
    g_signal_connect (mi, "activate", G_CALLBACK (on_activate), NULL);
  }
  if (act && item_off (act, c)) {
    GList *all = gtk_container_get_children (GTK_CONTAINER (menu)), *last = g_list_last (all);
    if ((act == A_PROPS || act == A_DISCONNECT) && last && GTK_IS_SEPARATOR_MENU_ITEM (last->data))
      gtk_widget_hide (last->data);                  /* the line above it, too */
    g_list_free (all);
    gtk_widget_set_no_show_all (mi, TRUE);
  } else
    gtk_widget_show (mi);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), mi);
  return mi;
}

static GtkWidget *
check (GtkWidget *menu, const gchar *win_label, gint act, Ctx *c, gboolean active, gboolean sensitive)
{
  gchar *l = g_strdup (win_label);
  for (gchar *p = l; *p; p++)
    if (*p == '&')
      *p = '_';
  GtkWidget *mi = gtk_check_menu_item_new_with_mnemonic (l);
  g_free (l);
  gtk_check_menu_item_set_active (GTK_CHECK_MENU_ITEM (mi), active);
  gtk_widget_set_sensitive (mi, sensitive);
  g_object_set_data (G_OBJECT (mi), KEY_CTX, c);
  g_object_set_data (G_OBJECT (mi), KEY_ACT, GINT_TO_POINTER (act));
  g_signal_connect (mi, "activate", G_CALLBACK (on_activate), NULL);
  gtk_widget_show (mi);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), mi);
  return mi;
}

static void
sep (GtkWidget *menu)
{
  GtkWidget *mi = gtk_separator_menu_item_new ();
  gtk_widget_show (mi);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), mi);
}

static GtkWidget *
sub (GtkWidget *menu, const gchar *win_label)
{
  GtkWidget *mi = item (menu, win_label, 0, NULL, FALSE, TRUE);
  GtkWidget *m = gtk_menu_new ();
  gtk_menu_item_set_submenu (GTK_MENU_ITEM (mi), m);
  return m;
}

/* an item with a small picture (Send To and New have them; the theme hides pictures in all other menus) */
static GtkWidget *
pic (GtkWidget *menu, const gchar *win_label, gint act, Ctx *c, gboolean sensitive, GtkWidget *img)
{
  static GtkCssProvider *css;
  if (!css) {
    css = gtk_css_provider_new ();
    gtk_css_provider_load_from_data (css, "image { opacity: 1; margin: 0; min-width: 16px; min-height: 16px; }", -1, NULL);
  }
  GString *s = g_string_new (NULL);
  for (const gchar *p = win_label; *p; p++)
    if (*p == '&' && act != A_SENDTO && act != A_OPENBY && act != A_NEW_OTHER)      /* a file's name keeps it */
      g_string_append_c (s, '_');
    else if (*p == '_')
      g_string_append (s, "__");
    else
      g_string_append_c (s, *p);
  G_GNUC_BEGIN_IGNORE_DEPRECATIONS
  GtkWidget *mi = gtk_image_menu_item_new_with_mnemonic (s->str);
  gtk_image_menu_item_set_image (GTK_IMAGE_MENU_ITEM (mi), img);
  gtk_image_menu_item_set_always_show_image (GTK_IMAGE_MENU_ITEM (mi), TRUE);
  G_GNUC_END_IGNORE_DEPRECATIONS
  g_string_free (s, TRUE);
  gtk_style_context_add_provider (gtk_widget_get_style_context (img), GTK_STYLE_PROVIDER (css), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
  gtk_widget_set_sensitive (mi, sensitive);
  g_object_set_data (G_OBJECT (mi), KEY_CTX, c);
  g_object_set_data (G_OBJECT (mi), KEY_ACT, GINT_TO_POINTER (act));
  g_signal_connect (mi, "activate", G_CALLBACK (on_activate), NULL);
  gtk_widget_show_all (mi);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), mi);
  return mi;
}

static GtkWidget *
icon (const gchar *name)
{
  return gtk_image_new_from_icon_name (name, GTK_ICON_SIZE_MENU);
}

/* a blank page with the shortcut arrow */
static GtkWidget *
link_icon (void)
{
  gint sc = gdk_monitor_get_scale_factor (gdk_display_get_monitor (gdk_display_get_default (), 0));
  GtkIconTheme *t = gtk_icon_theme_get_default ();
  GdkPixbuf *page = gtk_icon_theme_load_icon_for_scale (t, "application-octet-stream", 16, sc, GTK_ICON_LOOKUP_FORCE_SIZE, NULL);
  GdkPixbuf *arrow = gdk_pixbuf_new_from_file ("/usr/share/paneless/overlays/link-16.png", NULL);
  if (!page || !arrow) {
    g_clear_object (&page);
    g_clear_object (&arrow);
    return icon ("application-octet-stream");
  }
  GdkPixbuf *both = gdk_pixbuf_copy (page);
  gdk_pixbuf_composite (arrow, both, 0, 0, 16 * sc, 16 * sc, 0, 0, sc, sc, GDK_INTERP_NEAREST, 255);
  cairo_surface_t *s = gdk_cairo_surface_create_from_pixbuf (both, sc, NULL);
  GtkWidget *img = gtk_image_new_from_surface (s);
  cairo_surface_destroy (s);
  g_object_unref (both); g_object_unref (page); g_object_unref (arrow);
  return img;
}

/* a stick, card or diskette drive is there: Explorer knows its letter and name */
static gboolean
have_removable (void)
{
  GVolumeMonitor *vm = g_volume_monitor_get ();
  GList *l = g_volume_monitor_get_connected_drives (vm);
  gboolean any = FALSE;
  for (GList *i = l; i; i = i->next) {
    gchar *dev = g_drive_get_identifier (i->data, G_DRIVE_IDENTIFIER_KIND_UNIX_DEVICE);
    any = any || (g_drive_is_removable (i->data) && dev && !g_str_has_prefix (dev, "/dev/sr"));
    g_free (dev);
  }
  g_list_free_full (l, g_object_unref);
  g_object_unref (vm);
  return any;
}

/* what Explorer knows: the wording of Undo and the entries of the SendTo folder */
static GVariant *
ask_explorer (gboolean start)
{
  GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  if (!bus)
    return NULL;
  GVariant *r = g_dbus_connection_call_sync (bus, "org.paneless.Explorer", "/org/paneless/Shell", "org.paneless.Shell", "DesktopMenu", NULL,
                                             G_VARIANT_TYPE ("(sa(sss))"), start ? G_DBUS_CALL_FLAGS_NONE : G_DBUS_CALL_FLAGS_NO_AUTO_START, start ? 3000 : 500, NULL, NULL);
  g_object_unref (bus);
  return r;
}

static gint
by_name (gconstpointer a, gconstpointer b, gpointer u)
{
  return g_utf8_collate (*(gchar *const *) a, *(gchar *const *) b);
}

/* Explorer is not running: read the folder here.  FALSE: there is none yet */
static gboolean
send_to_folder (GtkWidget *m, Ctx *c)
{
  gchar *dir = g_build_filename (g_get_home_dir (), "SendTo", NULL);
  GDir *d = g_dir_open (dir, 0, NULL);
  GPtrArray *all = g_ptr_array_new_with_free_func (g_free);
  const gchar *n;
  while (d && (n = g_dir_read_name (d)))
    if (*n != '.')
      g_ptr_array_add (all, g_strdup (n));
  g_ptr_array_sort_with_data (all, by_name, NULL);
  for (guint i = 0; i < all->len; i++) {
    gchar *path = g_build_filename (dir, all->pdata[i], NULL), *name = NULL, *ic = NULL;
    if (g_str_has_suffix (path, ".desktop")) {
      GKeyFile *k = g_key_file_new ();
      if (g_key_file_load_from_file (k, path, 0, NULL)) {
        name = g_key_file_get_locale_string (k, "Desktop Entry", "Name", NULL, NULL);
        ic = g_key_file_get_string (k, "Desktop Entry", "Icon", NULL);
      }
      g_key_file_free (k);
    }
    GtkWidget *mi = pic (m, name ? name : all->pdata[i], A_SENDTO, c, TRUE,
                         icon (ic ? ic : g_file_test (path, G_FILE_TEST_IS_DIR) ? "folder" : "application-octet-stream"));
    g_object_set_data_full (G_OBJECT (mi), "paneless-entry", path, g_free);
    g_free (name);
    g_free (ic);
  }
  gboolean any = all->len > 0;
  g_ptr_array_free (all, TRUE);
  if (d)
    g_dir_close (d);
  g_free (dir);
  return any;
}

/* New >: the types of installed Windows programs that ask for it (HKCR\\.xyz\\ShellNew) */
static void
new_other (GtkWidget *nw, Ctx *c)
{
  gchar *dir = g_build_filename (g_get_user_data_dir (), "paneless", "shellnew", NULL);
  GDir *d = g_dir_open (dir, 0, NULL);
  GList *names = NULL;
  const gchar *n;
  while (d && (n = g_dir_read_name (d)))
    if (strrchr (n, '.') && *n != '.')
      names = g_list_insert_sorted (names, g_strdup (n), (GCompareFunc) g_ascii_strcasecmp);
  for (GList *l = names; l; l = l->next) {
    gchar *file = g_build_filename (dir, l->data, NULL), *ct = g_content_type_guess (l->data, NULL, 0, NULL);
    GIcon *g = g_content_type_get_icon (ct);
    gchar *label = g_strndup (l->data, strrchr (l->data, '.') - (gchar *) l->data);
    GtkWidget *mi = pic (nw, label, A_NEW_OTHER, c, TRUE, gtk_image_new_from_gicon (g, GTK_ICON_SIZE_MENU));
    g_object_set_data_full (G_OBJECT (mi), "paneless-entry", file, g_free);
    g_object_unref (g);
    g_free (label);
    g_free (ct);
  }
  g_list_free_full (names, g_free);
  if (d)
    g_dir_close (d);
  g_free (dir);
}

/* texts and pictures have Print, as in Explorer's own menu (explorer.py) */
static gboolean
can_print (Ctx *c)
{
  GFileInfo *i = c->files ? g_file_query_info (c->files->data, "standard::*", 0, NULL, NULL) : NULL;
  gchar *ct = effective_ctype (i);
  gboolean ok = ct && (g_str_has_prefix (ct, "text/") || g_str_has_prefix (ct, "image/"));
  GKeyFile *k = type_list ();                      /* not twice: a Windows program may bring its own Print */
  gchar **ids = ok ? g_key_file_get_string_list (k, "Actions", ct, NULL, NULL) : NULL;
  for (gchar **s = ids; s && *s; s++) {
    GDesktopAppInfo *a = g_desktop_app_info_new (*s);
    if (a && !g_ascii_strcasecmp (g_app_info_get_name (G_APP_INFO (a)), "Print"))
      ok = FALSE;
    g_clear_object (&a);
  }
  g_strfreev (ids);
  g_key_file_free (k);
  g_free (ct);
  g_clear_object (&i);
  return ok;
}

/* Shift was held for the right click: shell32's "Extended" verbs appear */
static gboolean
shift_held (void)
{
  GdkModifierType st = 0;
  gdk_window_get_device_position (gdk_get_default_root_window (), gdk_seat_get_pointer (gdk_display_get_default_seat (gdk_display_get_default ())), NULL, NULL, &st);
  return (st & GDK_SHIFT_MASK) != 0;
}

/* a shortcut to a program, or a Windows program */
static gboolean
is_program (Ctx *c)
{
  gchar *p = g_file_get_path (c->files->data);
  gboolean ok = FALSE;
  if (p && c->kind == K_LAUNCHER) {
    GKeyFile *k = g_key_file_new ();
    ok = g_key_file_load_from_file (k, p, 0, NULL) && g_key_file_has_key (k, "Desktop Entry", "Exec", NULL);
    g_key_file_free (k);
  } else if (p) {
    gchar *low = g_ascii_strdown (p, -1);
    ok = g_str_has_suffix (low, ".exe") || g_str_has_suffix (low, ".msi") || g_str_has_suffix (low, ".bat");
    g_free (low);
  }
  g_free (p);
  return ok;
}

static gint
by_app_name (gconstpointer a, gconstpointer b)
{
  return g_utf8_collate (g_app_info_get_display_name ((GAppInfo *) a), g_app_info_get_display_name ((GAppInfo *) b));
}

/* ---- right-click entries of installed Windows programs (7-Zip >, ...): the same as Explorer's winshell.py, asked of
   /usr/lib/paneless/wine/wine-shellmenu.py.  No such program, no list: nothing is asked. */
#define SHELLMENU "/usr/lib/paneless/wine/wine-shellmenu.py"

static gchar *
shellmenu_ask (const gchar *question, gdouble wait)
{
  struct sockaddr_un a = { .sun_family = AF_UNIX };
  gchar *path = g_build_filename (g_get_user_runtime_dir (), "paneless-shellmenu", NULL);
  gint64 end = g_get_monotonic_time () + (gint64) (wait * G_USEC_PER_SEC);
  gboolean started = FALSE;
  gchar *res = NULL;
  g_strlcpy (a.sun_path, path, sizeof a.sun_path);
  g_free (path);
  while (g_get_monotonic_time () < end) {
    int fd = socket (AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0)
      return NULL;
    if (!connect (fd, (struct sockaddr *) &a, sizeof a)) {
      GString *s = g_string_new (NULL);
      gsize n = strlen (question), o = 0;
      while (o < n) {
        ssize_t w = send (fd, question + o, n - o, MSG_NOSIGNAL);
        if (w <= 0)
          break;
        o += w;
      }
      for (;;) {
        struct pollfd pf = { fd, POLLIN, 0 };
        gint64 left = (end - g_get_monotonic_time ()) / 1000;
        gchar b[8192];
        ssize_t r;
        if (left <= 0 || poll (&pf, 1, left) <= 0 || (r = read (fd, b, sizeof b)) <= 0)
          break;
        g_string_append_len (s, b, r);
        if (!strcmp (s->str, ".\n") || g_str_has_suffix (s->str, "\n.\n")) {
          res = g_strndup (s->str, s->len - 2);
          break;
        }
      }
      g_string_free (s, TRUE);
      close (fd);
      return res;
    }
    close (fd);
    if (!started) {
      const gchar *argv[] = { SHELLMENU, "serve", NULL };
      started = TRUE;
      spawn (argv);
    }
    g_usleep (30000);
  }
  return NULL;
}

static gpointer
shellmenu_run (gpointer question)
{
  g_free (shellmenu_ask (question, 6));
  g_free (question);
  return NULL;
}

static void
on_shellmenu (GtkMenuItem *mi, gpointer id)
{
  (void) mi;
  g_thread_unref (g_thread_new ("shellmenu", shellmenu_run, g_strdup_printf ("RUN\t%s\n\n", (gchar *) id)));
}

/* the entries for the files of C, or for the desktop itself */
static gboolean
shellmenu_fill (GtkWidget *menu, Ctx *c, gboolean background)
{
  gchar *list = g_build_filename (g_get_user_data_dir (), "paneless", "shellmenu.list", NULL);
  gboolean some = FALSE, there = g_file_test (list, G_FILE_TEST_EXISTS);
  GtkWidget *where[8] = { menu };
  gint depth = 0;
  g_free (list);
  if (!there || (!background && !c->files))
    return FALSE;
  GString *q = g_string_new (shift_held () ? "MENU\t1\n" : "MENU\t0\n");
  if (background)
    g_string_append_printf (q, "B\t%s\n", desktop_dir ());
  for (GList *l = background ? NULL : c->files; l; l = l->next) {
    gchar *p = g_file_get_path (l->data);
    if (!p || strchr (p, '\n') || g_str_has_suffix (p, ".desktop")) {      /* My Computer and shortcuts have none */
      g_free (p);
      g_string_free (q, TRUE);
      return FALSE;
    }
    g_string_append_printf (q, "F\t%s\n", p);
    g_free (p);
  }
  g_string_append_c (q, '\n');
  gchar *answer = shellmenu_ask (q->str, 6);
  g_string_free (q, TRUE);
  gchar **lines = g_strsplit (answer ? answer : "", "\n", -1);
  g_free (answer);
  for (gchar **s = lines; *s; s++) {
    gchar **f = g_strsplit (*s, "\t", 6);
    gint d = g_strv_length (f) == 6 ? atoi (f[0]) : -1;
    if (d < 0 || d > depth) {
      g_strfreev (f);
      continue;
    }
    depth = d;
    if (*f[1] == 'S')
      sep (where[d]);
    else {
      GtkWidget *img = NULL, *mi;
      if (*f[4]) {
        GFile *file = g_file_new_for_path (f[4]);
        GIcon *g = g_file_icon_new (file);
        img = gtk_image_new_from_gicon (g, GTK_ICON_SIZE_MENU);
        g_object_unref (g);
        g_object_unref (file);
      }
      mi = img ? pic (where[d], f[5], 0, c, !strchr (f[3], 'd'), img) : item (where[d], f[5], 0, c, strchr (f[3], 'b') != NULL, !strchr (f[3], 'd'));
      some = TRUE;
      if (*f[1] == 'M' && d < 7) {
        where[d + 1] = gtk_menu_new ();
        gtk_menu_item_set_submenu (GTK_MENU_ITEM (mi), where[d + 1]);
        depth = d + 1;
      } else
        g_signal_connect_data (mi, "activate", G_CALLBACK (on_shellmenu), g_strdup (f[2]), (GClosureNotify) (void (*) (void)) g_free, 0);
    }
    g_strfreev (f);
  }
  g_strfreev (lines);
  return some;
}

/* the programs this kind of file was opened with before (openlist.py keeps them); none: only "Open With..." */
static void
open_with (GtkWidget *menu, Ctx *c)
{
  GKeyFile *k = type_list ();
  GFileInfo *i = g_file_query_info (c->files->data, "standard::*", 0, NULL, NULL);
  gchar *ct = effective_ctype (i), **ids = NULL;
  if (ct)
    ids = g_key_file_get_string_list (k, "Open With", ct, NULL, NULL);
  GList *apps = NULL;
  if (ids && *ids) {
    GAppInfo *usual = g_app_info_get_default_for_type (ct, FALSE);
    gchar **own = g_key_file_get_string_list (k, "Actions", ct, NULL, NULL);
    if (usual && own && g_strv_contains ((const gchar *const *) own, g_app_info_get_id (usual))) {      /* an action, not a program */
      gchar *open = g_key_file_get_string (k, "Open", ct, NULL);
      g_object_unref (usual);
      usual = open ? G_APP_INFO (g_desktop_app_info_new (open)) : NULL;
      g_free (open);
    }
    g_strfreev (own);
    if (usual)
      apps = g_list_append (apps, usual);
    for (gchar **s = ids; *s; s++) {
      gboolean had = FALSE;
      for (GList *l = apps; l; l = l->next)
        had = had || g_strcmp0 (g_app_info_get_id (l->data), *s) == 0;
      GDesktopAppInfo *a = had ? NULL : g_desktop_app_info_new (*s);
      if (a)
        apps = g_list_append (apps, a);
    }
  }
  if (apps) {
    GtkWidget *m = sub (menu, "Open Wit&h");
    apps = g_list_sort (apps, by_app_name);
    for (GList *l = apps; l; l = l->next) {
      GIcon *g = g_app_info_get_icon (l->data);
      GtkWidget *mi = pic (m, g_app_info_get_display_name (l->data), A_OPENBY, c, TRUE,
                           g ? gtk_image_new_from_gicon (g, GTK_ICON_SIZE_MENU) : icon ("application-x-executable"));
      g_object_set_data_full (G_OBJECT (mi), "paneless-entry", g_strdup (g_app_info_get_id (l->data)), g_free);
    }
    sep (m);
    item (m, "Choose Program...", A_OPENWITH, c, FALSE, TRUE);
  } else
    item (menu, "Open Wit&h...", A_OPENWITH, c, FALSE, TRUE);
  g_list_free_full (apps, g_object_unref);
  g_strfreev (ids);
  g_free (ct);
  g_clear_object (&i);
  g_key_file_free (k);
}

/* Open, then the actions made in Folder Options > File Types > Advanced; the usual one is bold */
static void
open_verbs (GtkWidget *m, Ctx *c)
{
  GKeyFile *k = type_list ();
  GFileInfo *i = g_file_query_info (c->files->data, "standard::*", 0, NULL, NULL);
  gchar *ct = effective_ctype (i), **ids = ct ? g_key_file_get_string_list (k, "Actions", ct, NULL, NULL) : NULL;
  GAppInfo *usual = ids && *ids ? g_app_info_get_default_for_type (ct, FALSE) : NULL;
  gchar *open = ids && *ids ? g_key_file_get_string (k, "Open", ct, NULL) : NULL;
  gboolean own = FALSE;
  for (gchar **s = ids; usual && s && *s; s++)
    own = own || !g_strcmp0 (*s, g_app_info_get_id (usual));
  gchar *word = ct ? g_key_file_get_string (k, "Open Name", ct, NULL) : NULL;
  GtkWidget *mi = item (m, word ? word : "&Open", own && open ? A_OPENBY : A_OPEN, c, !own, TRUE);
  g_free (word);
  if (own && open)
    g_object_set_data_full (G_OBJECT (mi), "paneless-entry", g_strdup (open), g_free);
  for (gchar **s = ids; s && *s; s++) {
    GDesktopAppInfo *a = g_desktop_app_info_new (*s);
    if (!a)
      continue;
    gchar *n = g_strdup (g_app_info_get_name (G_APP_INFO (a)));
    if (*n)
      *n = g_ascii_toupper (*n);
    mi = item (m, n, A_OPENBY, c, usual && !g_strcmp0 (*s, g_app_info_get_id (usual)), TRUE);
    g_object_set_data_full (G_OBJECT (mi), "paneless-entry", g_strdup (*s), g_free);
    g_free (n);
    g_object_unref (a);
  }
  g_free (open);
  g_clear_object (&usual);
  g_strfreev (ids);
  g_free (ct);
  g_clear_object (&i);
  g_key_file_free (k);
}

static void
send_to (GtkWidget *menu, Ctx *c)
{
  GtkWidget *m = sub (menu, "Se&nd To");
  GVariant *r = ask_explorer (have_removable ());
  if (r) {
    GVariantIter *it;
    const gchar *name, *gi, *entry;
    g_variant_get (r, "(&sa(sss))", NULL, &it);
    while (g_variant_iter_loop (it, "(&s&s&s)", &name, &gi, &entry)) {
      GIcon *g = *gi ? g_icon_new_for_string (gi, NULL) : NULL;
      GtkWidget *mi = pic (m, name, A_SENDTO, c, TRUE, g ? gtk_image_new_from_gicon (g, GTK_ICON_SIZE_MENU) : icon ("application-octet-stream"));
      g_object_set_data_full (G_OBJECT (mi), "paneless-entry", g_strdup (entry), g_free);
      g_clear_object (&g);
    }
    g_variant_iter_free (it);
    g_variant_unref (r);
    return;
  }
  if (send_to_folder (m, c))
    return;
  pic (m, "Desktop (create shortcut)", A_SENDTO_DESK, c, TRUE, icon ("user-desktop"));
  pic (m, "Mail Recipient", A_SENDTO_MAIL, c, have ("xdg-email"), icon ("internet-mail"));
  pic (m, "My Documents", A_SENDTO_DOCS, c, TRUE, icon ("folder-documents"));
}

static void
build_desktop (GtkWidget *m, Ctx *c)
{
  gboolean can_paste = X.clip_can (X.clip_get (gdk_display_get_default ()));
  GtkWidget *ad = sub (m, "Active &Desktop");
  item (ad, "&Customize My Desktop", A_AD_CUSTOMIZE, c, FALSE, TRUE);
  item (ad, "&New Desktop Item...", A_AD_NEWITEM, c, FALSE, TRUE);
  sep (ad);
  check (ad, "Show &Web Content", A_AD_WEB, c, W.show, TRUE);
  check (ad, "Show &Desktop Icons", A_AD_ICONS, c, c->iv && gtk_widget_get_mapped (c->iv), TRUE);
  check (ad, "Lock Desktop &Items", A_AD_LOCK, c, W.lock, W.show);
  item (ad, "S&ynchronize", A_AD_SYNC, c, FALSE, W.show);
  sep (m);
  GtkWidget *ar = sub (m, "Arrange &Icons");
  item (ar, "by &Name", A_ARR_NAME, c, FALSE, TRUE);
  item (ar, "by &Type", A_ARR_TYPE, c, FALSE, TRUE);
  item (ar, "by Si&ze", A_ARR_SIZE, c, FALSE, TRUE);
  item (ar, "by &Date", A_ARR_DATE, c, FALSE, TRUE);
  sep (ar);
  check (ar, "&Auto Arrange", A_AUTOARRANGE, c, conf_get ("auto-arrange", 0), TRUE);
  item (m, "&Line Up Icons", A_LINEUP, c, FALSE, !conf_get ("auto-arrange", 0));
  item (m, "R&efresh", A_REFRESH, c, FALSE, TRUE);
  sep (m);
  if (shellmenu_fill (m, c, TRUE))
    sep (m);
  item (m, "&Paste", A_PASTE, c, FALSE, can_paste);
  item (m, "Paste &Shortcut", A_PASTE_SHORTCUT, c, FALSE, files_can (X.clip_get (gdk_display_get_default ())));
  GVariant *r = ask_explorer (FALSE);
  if (r) {
    const gchar *undo;
    g_variant_get (r, "(&s@a(sss))", &undo, NULL);
    if (*undo) {
      gchar *l = g_strconcat ("&", undo, NULL);
      item (m, l, A_UNDO, c, FALSE, TRUE);
      g_free (l);
    }
    g_variant_unref (r);
  }
  sep (m);
  GtkWidget *nw = sub (m, "Ne&w");
  pic (nw, "&Folder", A_NEW_FOLDER, c, TRUE, icon ("folder"));
  pic (nw, "&Shortcut", A_NEW_SHORTCUT, c, TRUE, link_icon ());
  sep (nw);
  pic (nw, "Briefcase", A_NEW_BRIEFCASE, c, TRUE, icon ("paneless-briefcase"));
  pic (nw, "Bitmap Image", A_NEW_BMP, c, TRUE, icon ("image-bmp"));
  pic (nw, "WordPad Document", A_NEW_WORDPAD, c, TRUE, icon ("application-rtf"));
  pic (nw, "Text Document", A_NEW_TXT, c, TRUE, icon ("text-x-generic"));
  pic (nw, "Wave Sound", A_NEW_WAV, c, TRUE, icon ("audio-x-wav"));
  new_other (nw, c);
  sep (m);
  item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
}

static void
build (GtkWidget *m, Ctx *c)
{
  gboolean can_paste = X.clip_can (X.clip_get (gdk_display_get_default ()));
  switch (c->kind) {
  case K_DESKTOP:
    build_desktop (m, c);
    break;
  case K_MYCOMPUTER:
    item (m, "&Open", A_OPEN, c, TRUE, TRUE);
    item (m, "E&xplore", A_EXPLORE, c, FALSE, TRUE);
    item (m, "S&earch...", A_SEARCH, c, FALSE, TRUE);
    item (m, "Mana&ge", A_MANAGE, c, FALSE, TRUE);
    sep (m);
    item (m, "Map &Network Drive...", A_MAPDRIVE, c, FALSE, TRUE);
    item (m, "D&isconnect Network Drive...", A_DISCONNECT, c, FALSE, TRUE);
    sep (m);
    item (m, "Create &Shortcut", A_SHORTCUT, c, FALSE, TRUE);
    item (m, "Rena&me", A_RENAME, c, FALSE, TRUE);
    sep (m);
    item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
    break;
  case K_MYDOCS:
    item (m, "&Open", A_OPEN, c, TRUE, TRUE);
    item (m, "E&xplore", A_EXPLORE, c, FALSE, TRUE);
    item (m, "S&earch...", A_SEARCH, c, FALSE, TRUE);
    sep (m);
    send_to (m, c);
    sep (m);
    item (m, "&Copy", A_COPY, c, FALSE, TRUE);
    sep (m);
    item (m, "Create &Shortcut", A_SHORTCUT, c, FALSE, TRUE);
    item (m, "&Delete", A_DELETE, c, FALSE, TRUE);
    item (m, "Rena&me", A_RENAME, c, FALSE, TRUE);
    sep (m);
    item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
    break;
  case K_NETWORK:
    item (m, "&Open", A_OPEN, c, TRUE, TRUE);
    item (m, "E&xplore", A_EXPLORE, c, FALSE, TRUE);
    item (m, "&Find Computer...", A_FINDCOMP, c, FALSE, TRUE);
    sep (m);
    item (m, "Map &Network Drive...", A_MAPDRIVE, c, FALSE, TRUE);
    item (m, "D&isconnect Network Drive...", A_DISCONNECT, c, FALSE, TRUE);
    sep (m);
    item (m, "Create &Shortcut", A_SHORTCUT, c, FALSE, TRUE);
    item (m, "Rena&me", A_RENAME, c, FALSE, TRUE);
    sep (m);
    item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
    break;
  case K_RECYCLE:
    item (m, "&Open", A_OPEN, c, TRUE, TRUE);
    item (m, "E&xplore", A_EXPLORE, c, FALSE, TRUE);
    sep (m);
    item (m, "Empty Recycle &Bin", A_EMPTYTRASH, c, FALSE, trash_count () > 0);
    sep (m);
    item (m, "Create &Shortcut", A_SHORTCUT, c, FALSE, TRUE);
    sep (m);
    item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
    break;
  case K_IE:
    item (m, "&Open Home Page", A_OPEN, c, TRUE, TRUE);
    sep (m);
    item (m, "Create &Shortcut", A_SHORTCUT, c, FALSE, TRUE);
    item (m, "&Delete", A_DELETE, c, FALSE, TRUE);
    item (m, "Rena&me", A_RENAME, c, FALSE, TRUE);
    sep (m);
    item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
    break;
  case K_FOLDER:
    item (m, "&Open", A_OPEN, c, TRUE, TRUE);
    item (m, "E&xplore", A_EXPLORE, c, FALSE, TRUE);
    item (m, "S&earch...", A_SEARCH, c, FALSE, TRUE);
    sep (m);
    {
      gchar *dir = c->files ? g_file_get_path (c->files->data) : NULL;
      item (m, "S&haring...", A_SHARING, c, FALSE, dir && ! g_file_test (dir, G_FILE_TEST_IS_SYMLINK) && g_file_test ("/usr/sbin/smbd", G_FILE_TEST_EXISTS));
      g_free (dir);
    }
    shellmenu_fill (m, c, FALSE);
    sep (m);
    send_to (m, c);
    sep (m);
    item (m, "Cu&t", A_CUT, c, FALSE, TRUE);
    item (m, "&Copy", A_COPY, c, FALSE, TRUE);
    item (m, "&Paste", A_PASTE, c, FALSE, can_paste);
    sep (m);
    item (m, "Create &Shortcut", A_SHORTCUT, c, FALSE, TRUE);
    item (m, "&Delete", A_DELETE, c, FALSE, TRUE);
    item (m, "Rena&me", A_RENAME, c, FALSE, TRUE);
    sep (m);
    item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
    break;
  case K_LAUNCHER:
  case K_FILE:
  case K_MULTI:
    if (c->kind == K_FILE)
      open_verbs (m, c);
    else
      item (m, "&Open", A_OPEN, c, TRUE, TRUE);
    if (c->kind != K_MULTI && shift_held () && g_file_test ("/usr/lib/paneless/cpl2/runas.py", G_FILE_TEST_EXISTS) && is_program (c))
      item (m, "Run &as...", A_RUNAS, c, FALSE, TRUE);
    if (c->kind == K_FILE) {
      if (can_print (c))
        g_object_set_data (G_OBJECT (item (m, "&Print", A_SENDTO, c, FALSE, TRUE)), "paneless-entry", (gpointer) "print:");
      shellmenu_fill (m, c, FALSE);
      open_with (m, c);
    } else
      shellmenu_fill (m, c, FALSE);
    sep (m);
    send_to (m, c);
    sep (m);
    item (m, "Cu&t", A_CUT, c, FALSE, TRUE);
    item (m, "&Copy", A_COPY, c, FALSE, TRUE);
    sep (m);
    item (m, "Create &Shortcut", A_SHORTCUT, c, FALSE, TRUE);
    item (m, "&Delete", A_DELETE, c, FALSE, TRUE);
    if (c->kind != K_MULTI)
      item (m, "Rena&me", A_RENAME, c, FALSE, TRUE);
    sep (m);
    item (m, "P&roperties", A_PROPS, c, FALSE, TRUE);
    break;
  }
}

static void
grab_dest (GtkWidget *w, gpointer data)
{
  Ctx *c = data;
  gpointer r = g_object_get_data (G_OBJECT (w), "xfdesktop-file-icon-manager-dest-row");
  if (r && c->dest_row < 0) {
    c->dest_row = GPOINTER_TO_INT (r);
    c->dest_col = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (w), "xfdesktop-file-icon-manager-dest-col"));
  }
}

static void
remove_child (GtkWidget *w, gpointer menu)
{
  gtk_container_remove (GTK_CONTAINER (menu), w);
}

static void
rebuild (GtkWidget *menu, GList *icons)
{
  Ctx *c = g_new0 (Ctx, 1);
  c->dest_row = c->dest_col = -1;
  c->desktop = gtk_menu_get_attach_widget (GTK_MENU (menu));
  if (c->desktop)
    find_icon_view (c->desktop, &c->iv);
  for (GList *l = icons; l; l = l->next) {
    GFile *f = X.peek_file (l->data);
    if (!f)
      continue;
    c->icons = g_list_append (c->icons, g_object_ref (l->data));
    c->files = g_list_append (c->files, g_object_ref (f));
  }
  if (!c->files) {
    ctx_free (c);
    return;
  }
  GFile *f0 = c->files->data;
  GFile *desk = g_file_new_for_path (desktop_dir ());
  if (!c->files->next && g_file_equal (f0, desk))
    c->kind = K_DESKTOP;
  else if (c->files->next)
    c->kind = K_MULTI;
  else if (is_launcher (f0))
    c->kind = launcher_kind (f0);
  else {
    GFileInfo *i = X.peek_info (c->icons->data);
    c->kind = i && g_file_info_get_file_type (i) == G_FILE_TYPE_DIRECTORY ? K_FOLDER : K_FILE;
  }
  g_object_unref (desk);

  gtk_container_foreach (GTK_CONTAINER (menu), grab_dest, c);
  gtk_container_foreach (GTK_CONTAINER (menu), remove_child, menu);
  gtk_menu_set_reserve_toggle_size (GTK_MENU (menu), TRUE);
  g_object_set_data_full (G_OBJECT (menu), KEY_CTX, c, (GDestroyNotify) ctx_free);
  build (menu, c);
}

static gboolean
show_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GObject *o = g_value_get_object (&pv[0]);
  if (g_getenv ("PANELESS_DESKMENU_DEBUG2"))
    g_message ("deskmenu: show %s", G_OBJECT_TYPE_NAME (o));
  if (GTK_IS_MENU (o)) {
    GList *icons = g_object_get_data (o, "--xfdesktop-icon-list");
    if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
      g_message ("deskmenu: menu shown, icons=%p", (void *) icons);
    if (icons && !g_object_get_data (o, KEY_CTX))
      rebuild (GTK_WIDGET (o), icons);
  }
  return TRUE;
}

/* ---- keyboard and slow second click (keys/) */
static gboolean
send_key (GtkWidget *desktop, GdkEvent *e, guint keyval, guint state)
{
  GdkEvent *k = gdk_event_new (GDK_KEY_PRESS);
  GdkKeymapKey *keys = NULL;
  gint n = 0;
  k->key.window = g_object_ref (gtk_widget_get_window (desktop));
  k->key.time = gdk_event_get_time (e);
  k->key.keyval = keyval;
  k->key.state = state;
  if (gdk_keymap_get_entries_for_keyval (gdk_keymap_get_for_display (gdk_display_get_default ()), keyval, &keys, &n) && n)
    k->key.hardware_keycode = keys[0].keycode;
  g_free (keys);
  gdk_event_set_device (k, gdk_seat_get_keyboard (gdk_display_get_default_seat (gdk_display_get_default ())));
  gtk_widget_event (desktop, k);
  gdk_event_free (k);
  return TRUE;
}

/* My Computer, My Network Places and the Recycle Bin have no Delete or Cut in Win2K, the Recycle Bin no Rename either */
static gboolean
fixed_selected (GtkWidget *iv, gboolean only_recycle)
{
  GList *sel = X.get_selected (iv);
  GtkTreeModel *m = X.get_model (iv);
  GtkTreeIter it;
  gboolean r = FALSE;
  for (GList *l = sel; l && m && !r; l = l->next) {
    gpointer icon = gtk_tree_model_get_iter (m, &it, l->data) ? X.filter_icon (m, &it) : NULL;
    GFile *f = icon ? X.peek_file (icon) : NULL;
    Kind k = f && is_launcher (f) ? launcher_kind (f) : K_FILE;
    r = k == K_RECYCLE || (!only_recycle && (k == K_MYCOMPUTER || k == K_NETWORK));
  }
  g_list_free_full (sel, (GDestroyNotify) gtk_tree_path_free);
  return r;
}

static gboolean
desktop_key (GtkWidget *desktop, GdkEvent *e)
{
  guint k = e->key.keyval, m = e->key.state & (GDK_CONTROL_MASK | GDK_MOD1_MASK | GDK_SHIFT_MASK | GDK_MOD4_MASK);
  const gchar *help[] = { "paneless-help", NULL }, *search[] = { "paneless-search", NULL };
  GtkWidget *iv = NULL;
  gint n = 0;
  find_icon_view (desktop, &iv);
  gpointer icon = iv && gtk_widget_get_mapped (iv) ? selected_icon (iv, &n) : NULL;
  if (m == 0 && k == GDK_KEY_F2) {
    /* several selected: xfdesktop's rename window only gives an error for the system icons, so nothing happens */
    if (icon && !fixed_selected (iv, TRUE))
      start_rename (iv, icon);
    return TRUE;
  }
  if (m == 0 && k == GDK_KEY_F1) { spawn (help); return TRUE; }
  if (m == 0 && k == GDK_KEY_F3) { spawn (search); return TRUE; }
  if (n && (((k == GDK_KEY_Delete || k == GDK_KEY_KP_Delete) && (m & ~GDK_SHIFT_MASK) == 0) ||
            (m == GDK_CONTROL_MASK && strchr ("dDxX", (int) (k & 0x7f)) && k < 0x7f)) && fixed_selected (iv, FALSE))
    return TRUE;
  if (m == GDK_CONTROL_MASK && (k == GDK_KEY_z || k == GDK_KEY_Z)) {
    explorer_action ("undo", NULL);
    return TRUE;
  }
  if (m == GDK_CONTROL_MASK && (k == GDK_KEY_d || k == GDK_KEY_D))
    return n ? send_key (desktop, e, GDK_KEY_Delete, 0) : TRUE;
  if (m == GDK_MOD1_MASK && (k == GDK_KEY_Return || k == GDK_KEY_KP_Enter) && n == 0) {
    launch_cpl ("desk");
    return TRUE;
  }
  return FALSE;
}

static struct { gpointer icon; guint timer; gdouble x, y; } Slow;

static void
slow_cancel (void)
{
  if (Slow.timer)
    g_source_remove (Slow.timer);
  Slow.timer = 0;
  Slow.icon = NULL;
}

static gboolean
slow_fire (gpointer iv)
{
  gint n;
  gpointer icon = selected_icon (iv, &n);
  Slow.timer = 0;
  if (icon && icon == Slow.icon && !fixed_selected (iv, TRUE) && gtk_window_has_toplevel_focus (GTK_WINDOW (gtk_widget_get_toplevel (iv))))
    start_rename (iv, icon);
  Slow.icon = NULL;
  return G_SOURCE_REMOVE;
}

static gboolean
icon_view_event (GtkWidget *iv, GdkEvent *e, gpointer data)
{
  gint n, x0, y0;
  gint16 row, col;
  gdouble x, y;
  switch (e->type) {
  case GDK_BUTTON_PRESS:
    slow_cancel ();
    if (e->button.button == 3 && paneless_policy_on ("NoViewContextMenu"))
      return TRUE;
    if (e->button.button == 1 && !(e->button.state & (GDK_CONTROL_MASK | GDK_SHIFT_MASK | GDK_MOD1_MASK)) &&
        gtk_window_has_toplevel_focus (GTK_WINDOW (gtk_widget_get_toplevel (iv)))) {
      gpointer icon = selected_icon (iv, &n);
      /* only on the name: it starts under the 32 px icon */
      if (icon && X.get_pos (icon, &row, &col) && icon_place (iv, row, col, &x0, &y0) && e->button.x >= x0 && e->button.x < x0 + 75 &&
          e->button.y >= y0 + 36 && e->button.y < y0 + 75) {
        Slow.icon = icon; Slow.x = e->button.x_root; Slow.y = e->button.y_root;
      }
    }
    break;
  case GDK_2BUTTON_PRESS:
    slow_cancel ();
    if (e->button.button == 1 && e->button.state & GDK_MOD1_MASK && selected_icon (iv, &n))
      return send_key (gtk_widget_get_toplevel (iv), e, GDK_KEY_Return, GDK_MOD1_MASK);
    break;
  case GDK_MOTION_NOTIFY:
    if (Slow.icon && !Slow.timer && gdk_event_get_root_coords (e, &x, &y) && (ABS (x - Slow.x) > 4 || ABS (y - Slow.y) > 4))
      slow_cancel ();
    break;
  case GDK_BUTTON_RELEASE:
    if (e->button.button == 1 && Slow.icon && !Slow.timer) {
      gint ms = 500;
      g_object_get (gtk_widget_get_settings (iv), "gtk-double-click-time", &ms, NULL);
      Slow.timer = g_timeout_add (ms, slow_fire, iv);
    }
    break;
  default: ;
  }
  return FALSE;
}

/* With Show Desktop Icons off xfdesktop has no icon manager, and (desktop-menu show=false) pops up
 * nothing on a right-click. Win2K still shows the desktop menu then, so the icons can be turned back on. */
static gboolean
menu_destroy_idle (gpointer menu)
{
  gtk_widget_destroy (menu);
  return G_SOURCE_REMOVE;
}

static void
menu_deactivated (GtkWidget *menu)
{
  g_idle_add (menu_destroy_idle, menu);
}

static gboolean
desktop_press (GtkWidget *desktop, GdkEvent *e, gpointer data)
{
  GdkEventButton *ev = (GdkEventButton *) e;
  GtkWidget *iv = NULL;
  if (e->type == GDK_KEY_PRESS) {
    slow_cancel ();
    return desktop_key (desktop, e);
  }
  if (e->type != GDK_BUTTON_PRESS || ev->button != 3)
    return FALSE;
  if (paneless_policy_on ("NoViewContextMenu"))
    return TRUE;
  find_icon_view (desktop, &iv);
  if (iv && gtk_widget_get_mapped (iv))
    return FALSE;          /* xfdesktop's file icon manager handles it (and our show hook rebuilds it) */
  Ctx *c = g_new0 (Ctx, 1);
  c->dest_row = c->dest_col = -1;
  c->desktop = desktop;
  c->kind = K_DESKTOP;
  c->files = g_list_append (NULL, g_file_new_for_path (desktop_dir ()));
  GtkWidget *menu = gtk_menu_new ();
  gtk_menu_set_reserve_toggle_size (GTK_MENU (menu), TRUE);
  gtk_menu_attach_to_widget (GTK_MENU (menu), desktop, NULL);
  g_object_set_data_full (G_OBJECT (menu), KEY_CTX, c, (GDestroyNotify) ctx_free);
  build (menu, c);
  g_signal_connect (menu, "deactivate", G_CALLBACK (menu_deactivated), NULL);
  gtk_menu_popup_at_pointer (GTK_MENU (menu), e);
  return TRUE;
}

/* ---- pop-up descriptions
 * xfdesktop's own say "Type: Desktop entry, Size: 96 bytes" with a big picture. The system icons have the InfoTip of their CLSID
 * (shell32.dll, mydocs.dll, shdocvw.dll); for everything else Explorer is asked, which knows types, authors and shortcuts. The answer
 * comes later and is kept until the file changes: the desktop never waits for it. */
typedef struct { gchar *key, *text; gboolean busy; } Tip;
typedef struct { GWeakRef icon, iv; gchar *key; } TipAsk;
static GQuark tip_q;

static void
tip_free (Tip *t)
{
  g_free (t->key); g_free (t->text); g_free (t);
}

static void
tip_answer (GObject *bus, GAsyncResult *res, gpointer data)
{
  TipAsk *a = data;
  GVariant *r = g_dbus_connection_call_finish (G_DBUS_CONNECTION (bus), res, NULL);
  gpointer icon = g_weak_ref_get (&a->icon), iv = g_weak_ref_get (&a->iv);
  Tip *t = icon ? g_object_get_qdata (icon, tip_q) : NULL;
  if (t) {
    t->busy = FALSE;
    if (r) {
      g_free (t->key); g_free (t->text);
      t->key = g_strdup (a->key);
      g_variant_get (r, "(s)", &t->text);
      if (iv && *t->text)
        gtk_widget_trigger_tooltip_query (iv);
    }
  }
  g_clear_pointer (&r, g_variant_unref);
  g_clear_object (&icon); g_clear_object (&iv);
  g_weak_ref_clear (&a->icon); g_weak_ref_clear (&a->iv);
  g_free (a->key); g_free (a);
}

static const gchar *
tip_text (GtkWidget *iv, gpointer icon)
{
  GFile *f = X.peek_file (icon);
  GFileInfo *i = X.peek_info (icon);
  if (!f || !i)
    return NULL;
  if (is_launcher (f))
    switch (launcher_kind (f)) {
    case K_MYCOMPUTER: return "Displays the files and folders on your computer";
    case K_MYDOCS: return "Stores and manages documents";
    case K_NETWORK: return "Displays the computers on your network";
    case K_RECYCLE: return "Stores deleted items until you permanently remove them from your computer";
    case K_IE: return "Finds and displays information and Web sites on the Internet";
    default: ;
    }
  if (!tip_q)
    tip_q = g_quark_from_static_string ("paneless-deskmenu-tip");
  gchar *uri = g_file_get_uri (f);
  gchar *key = g_strdup_printf ("%" G_GUINT64_FORMAT " %" G_GUINT64_FORMAT " %s", g_file_info_get_attribute_uint64 (i, G_FILE_ATTRIBUTE_TIME_MODIFIED),
                                g_file_info_get_attribute_uint64 (i, G_FILE_ATTRIBUTE_STANDARD_SIZE), uri);
  Tip *t = g_object_get_qdata (icon, tip_q);
  if (!t) {
    t = g_new0 (Tip, 1);
    g_object_set_qdata_full (icon, tip_q, t, (GDestroyNotify) tip_free);
  }
  gboolean known = t->key && !strcmp (t->key, key);
  GDBusConnection *bus = known || t->busy ? NULL : g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  if (bus) {
    TipAsk *a = g_new0 (TipAsk, 1);
    g_weak_ref_init (&a->icon, icon);
    g_weak_ref_init (&a->iv, iv);
    a->key = g_strdup (key);
    t->busy = TRUE;
    g_dbus_connection_call (bus, "org.paneless.Explorer", "/org/paneless/Shell", "org.paneless.Shell", "InfoTip", g_variant_new ("(s)", uri),
                            G_VARIANT_TYPE ("(s)"), G_DBUS_CALL_FLAGS_NONE, 10000, NULL, tip_answer, a);
    g_object_unref (bus);
  }
  g_free (key); g_free (uri);
  return known && t->text && *t->text ? t->text : NULL;
}

static gboolean
icon_tooltip (GtkWidget *iv, GtkTreeIter *it, gint x, gint y, gboolean keyboard, GtkTooltip *tip, gpointer data)
{
  GtkTreeModel *m = X.get_model (iv);
  gpointer icon = m && it ? X.filter_icon (m, it) : NULL;
  const gchar *text = icon ? tip_text (iv, icon) : NULL;
  gint16 row, col;
  GdkRectangle a = { 0, 0, 75, 75 };
  if (!text)
    return FALSE;
  gtk_tooltip_set_text (tip, text);
  if (X.get_pos (icon, &row, &col) && icon_place (iv, row, col, &a.x, &a.y))
    gtk_tooltip_set_tip_area (tip, &a);
  return TRUE;
}

/* another font for the names of the icons (Appearance, Accessibility Wizard): xfdesktop keeps the size it measured for every name, so the
   names were cut off until the desktop started again. Its "icon-font-size-set" makes it measure all of them. */
static gboolean
names_measure (gpointer iv)
{
  gboolean own;
  g_object_set_data (iv, "paneless-measure", NULL);
  g_object_get (iv, "icon-font-size-set", &own, NULL);
  g_object_set (iv, "icon-font-size-set", !own, NULL);
  g_object_set (iv, "icon-font-size-set", own, NULL);
  return G_SOURCE_REMOVE;
}

static void
names_font (GtkWidget *iv, gpointer data)
{
  gchar *now = pango_font_description_to_string (pango_context_get_font_description (gtk_widget_get_pango_context (iv)));
  const gchar *was = g_object_get_data (G_OBJECT (iv), "paneless-font");
  if (was && strcmp (was, now) && !g_object_get_data (G_OBJECT (iv), "paneless-measure")) {
    g_object_set_data (G_OBJECT (iv), "paneless-measure", GINT_TO_POINTER (1));
    g_idle_add_full (G_PRIORITY_DEFAULT_IDLE, names_measure, g_object_ref (iv), g_object_unref);
  }
  g_object_set_data_full (G_OBJECT (iv), "paneless-font", now, g_free);
}

static gboolean
realize_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GObject *o = g_value_get_object (&pv[0]);
  if (!strcmp (G_OBJECT_TYPE_NAME (o), "XfceDesktop") && !g_object_get_data (o, "paneless-deskmenu-hooked")) {
    g_object_set_data (o, "paneless-deskmenu-hooked", GINT_TO_POINTER (1));
    /* "event" runs before "button-press-event", where xfdesktop's own handler is connected first */
    wd_hook (GTK_WIDGET (o));
    g_signal_connect (o, "event", G_CALLBACK (desktop_press), NULL);
  }
  if (!strcmp (G_OBJECT_TYPE_NAME (o), "XfdesktopIconView")) {
    if (last_iv != GTK_WIDGET (o)) {
      if (last_iv)
        g_object_remove_weak_pointer (G_OBJECT (last_iv), (gpointer *) &last_iv);
      last_iv = GTK_WIDGET (o);
      g_object_add_weak_pointer (o, (gpointer *) &last_iv);
    }
    if (!g_object_get_data (o, "paneless-deskmenu-hooked")) {
      g_object_set_data (o, "paneless-deskmenu-hooked", GINT_TO_POINTER (1));
      g_signal_connect (o, "notify::model", G_CALLBACK (view_model_notify), NULL);
      g_signal_connect_swapped (o, "icon-moved", G_CALLBACK (view_icon_moved), NULL);
      wd_hook (GTK_WIDGET (o));        /* before icon_view_event: a page's link or bar is not the desktop's background */
      g_signal_connect (o, "event", G_CALLBACK (icon_view_event), NULL);
      if (g_signal_lookup ("query-icon-tooltip", G_OBJECT_TYPE (o))) {
        g_signal_connect (o, "query-icon-tooltip", G_CALLBACK (icon_tooltip), NULL);
        g_object_set (o, "tooltip-icon-column", -1, "tooltip-text-column", -1, NULL);      /* no answer of ours: no box at all */
      }
      scrap_watch (GTK_WIDGET (o));
      g_signal_connect_after (o, "style-updated", G_CALLBACK (names_font), NULL);
      names_font (GTK_WIDGET (o), NULL);
    }
    hook_model (last_iv);
  }
  return TRUE;
}

/* Win2K menu check marks: a bare 7x7 tick (no box), white on the highlight, grey when disabled.
 * Applied to xfdesktop only (the theme draws menu check items as check boxes). */
#define D "/usr/local/lib/paneless/deskmenu/"
static const gchar CHECK_CSS[] =
  "menu > menuitem > check { background: none; border: none; box-shadow: none; -gtk-icon-source: none;"
  "  min-width: 7px; min-height: 7px; margin: 0 6px 0 -9px; padding: 0; }"   /* takes 4 px, as the theme's marks: names start 20 px from the edge */
  "menu > menuitem > check:checked { -gtk-icon-source: -gtk-scaled(url('" D "menucheck.png'), url('" D "menucheck@2.png')); }"
  "menu > menuitem:hover > check:checked { -gtk-icon-source: -gtk-scaled(url('" D "menucheck-white.png'), url('" D "menucheck-white@2.png')); }"
  "menu > menuitem > check:checked:disabled { -gtk-icon-source: -gtk-scaled(url('" D "menucheck-grey.png'), url('" D "menucheck-grey@2.png')); }";
#undef D

static void
add_css (void)
{
  GdkScreen *scr = gdk_screen_get_default ();
  if (!scr)
    return;
  GtkCssProvider *p = gtk_css_provider_new ();
  gtk_css_provider_load_from_data (p, CHECK_CSS, -1, NULL);
  gtk_style_context_add_provider_for_screen (scr, GTK_STYLE_PROVIDER (p), GTK_STYLE_PROVIDER_PRIORITY_USER - 50);
  g_object_unref (p);
}

G_MODULE_EXPORT void gtk_module_init (gint *argc, gchar ***argv);

/* ---- icon names on a wallpaper stand on the desktop colour, white or black, whichever can be read (Windows 2000) */
static GtkCssProvider *label_css;

static void
label_colour (gpointer channel)
{
  GHashTable *(*props) (gpointer, const gchar *) = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_get_properties");
  GHashTable *h = props ? props (channel, "/backdrop/screen0") : NULL;
  if (!h)
    return;
  GdkDisplay *dpy = gdk_display_get_default ();
  GdkMonitor *mon = gdk_display_get_primary_monitor (dpy) ? gdk_display_get_primary_monitor (dpy) : gdk_display_get_monitor (dpy, 0);
  gchar *want = g_strdup_printf ("/monitor%s/workspace0/rgba1", mon && gdk_monitor_get_model (mon) ? gdk_monitor_get_model (mon) : "");
  GHashTableIter it;
  gpointer k, v;
  GPtrArray *a = NULL;
  g_hash_table_iter_init (&it, h);
  while (g_hash_table_iter_next (&it, &k, &v))
    if (g_str_has_suffix (k, "/workspace0/rgba1") && G_VALUE_HOLDS (v, G_TYPE_PTR_ARRAY) && (!a || g_str_has_suffix (k, want)))
      a = g_value_get_boxed (v);
  if (a && a->len >= 3) {
    gint c[3];
    gboolean ok = TRUE;
    for (guint n = 0; n < 3; n++) {
      GValue *x = g_ptr_array_index (a, n);
      ok = ok && G_VALUE_HOLDS_DOUBLE (x);
      c[n] = ok ? CLAMP ((gint) (g_value_get_double (x) * 255 + 0.5), 0, 255) : 0;
    }
    gchar *css = g_strdup_printf ("XfdesktopIconView.view .label:not(:active):not(:selected) { background-image: none; background-color: rgb(%d,%d,%d); color: %s; }",
                                  c[0], c[1], c[2], 30 * c[0] + 59 * c[1] + 11 * c[2] > 12800 ? "#000000" : "#ffffff");
    if (ok)
      gtk_css_provider_load_from_data (label_css, css, -1, NULL);
    g_free (css);
  }
  g_free (want);
  g_hash_table_destroy (h);
}

static void
backdrop_changed (gpointer channel, const gchar *prop, const GValue *v, gpointer data)
{
  if (g_str_has_suffix (prop, "/rgba1"))
    label_colour (channel);
}

static gboolean
watch_label_colour (gpointer data)
{
  gpointer (*get) (const gchar *) = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_get");      /* xfdesktop has called xfconf_init by now */
  gpointer ch = get ? get ("xfce4-desktop") : NULL;
  if (!ch || !gdk_screen_get_default ())
    return FALSE;
  label_css = gtk_css_provider_new ();
  gtk_style_context_add_provider_for_screen (gdk_screen_get_default (), GTK_STYLE_PROVIDER (label_css), GTK_STYLE_PROVIDER_PRIORITY_USER - 50);
  g_signal_connect (ch, "property-changed", G_CALLBACK (backdrop_changed), NULL);
  label_colour (ch);
  return FALSE;
}

/* ---- Folder Options (shell2/ paneless-folderoptions): the same files and key Explorer reads, followed live */
static gboolean
read_hide_ext (void)
{
  gboolean v = TRUE;
  gchar *user = g_build_filename (g_get_user_config_dir (), "paneless", "folder-options.ini", NULL);
  const gchar *files[] = { "/etc/paneless/folder-options.ini", user };
  for (guint n = 0; n < G_N_ELEMENTS (files); n++) {
    GKeyFile *k = g_key_file_new ();
    if (g_key_file_load_from_file (k, files[n], G_KEY_FILE_NONE, NULL)) {
      gchar **groups = g_key_file_get_groups (k, NULL);
      for (gchar **g = groups; g && *g; g++) {
        gchar *s = g_key_file_get_value (k, *g, "hide_extensions", NULL);
        if (s) {
          g_strstrip (s);
          v = !g_ascii_strcasecmp (s, "true") || !strcmp (s, "1") || !g_ascii_strcasecmp (s, "yes");
          g_free (s);
        }
      }
      g_strfreev (groups);
    }
    g_key_file_unref (k);
  }
  g_free (user);
  return v;
}

static guint fo_idle;

static gboolean
folder_options_reload (gpointer data)
{
  fo_idle = 0;
  gboolean v = read_hide_ext ();
  GKeyFile *now = type_list ();
  gchar **a = types ? g_key_file_get_keys (types, "Always Show Extension", NULL, NULL) : NULL, **b = g_key_file_get_keys (now, "Always Show Extension", NULL, NULL);
  gchar *sa = a ? g_strjoinv (" ", a) : g_strdup (""), *sb = b ? g_strjoinv (" ", b) : g_strdup ("");
  gboolean same = v == hide_ext && !strcmp (sa, sb);
  g_free (sa); g_free (sb); g_strfreev (a); g_strfreev (b);
  g_clear_pointer (&types, g_key_file_unref);
  types = now;
  if (same)
    return G_SOURCE_REMOVE;
  hide_ext = v;
  GtkWidget *iv = last_iv && gtk_widget_get_mapped (last_iv) ? last_iv : current_icon_view ();
  GtkTreeModel *m;
  GList *rows = iv ? model_icons (iv, &m) : NULL;
  for (GList *l = rows; l; l = l->next)
    g_signal_emit_by_name (((IconRow *) l->data)->icon, "label-changed");
  g_list_free_full (rows, (GDestroyNotify) icon_row_free);
  model_changed ();        /* Auto Arrange by name follows the new labels */
  return G_SOURCE_REMOVE;
}

static void
folder_options_changed (void)
{
  if (!fo_idle)
    fo_idle = g_timeout_add (200, folder_options_reload, NULL);
}

static void
install_name_rules (void)
{
  GType (*rt) (void) = (gpointer) dlsym (RTLD_DEFAULT, "xfdesktop_regular_file_icon_get_type");
  GType (*ft) (void) = (gpointer) dlsym (RTLD_DEFAULT, "xfdesktop_file_icon_get_type");
  GTypeQuery qf, qr;
  if (!rt || !ft)
    return;
  g_type_query (ft (), &qf);
  g_type_query (rt (), &qr);
  if (qf.class_size != sizeof (FileIconClassLayout) || qr.class_size != sizeof (FileIconClassLayout)) {
    g_message ("deskmenu: unexpected xfdesktop icon class size (%u/%u), file names left as they are",
               qf.class_size, qr.class_size);
    return;
  }
  FileIconClassLayout *k = g_type_class_ref (rt ());
  if (!k->parent.peek_label || !k->get_gicon)
    return;
  orig_peek_label = k->parent.peek_label;
  k->parent.peek_label = w2k_peek_label;
  orig_get_gicon = k->get_gicon;
  k->get_gicon = w2k_get_gicon;
  icon_invalidate = (gpointer) dlsym (RTLD_DEFAULT, "xfdesktop_file_icon_invalidate_icon");
  icon_redraw = (gpointer) dlsym (RTLD_DEFAULT, "xfdesktop_icon_pixbuf_changed");
  if (k->is_hidden_file) {
    orig_is_hidden = k->is_hidden_file;
    k->is_hidden_file = w2k_is_hidden;
  }
  hide_ext = read_hide_ext ();
  types = type_list ();
  gchar *user = g_build_filename (g_get_user_config_dir (), "paneless", "folder-options.ini", NULL);
  const gchar *files[] = { "/etc/paneless/folder-options.ini", user };
  for (guint n = 0; n < G_N_ELEMENTS (files); n++) {
    GFile *f = g_file_new_for_path (files[n]);
    GFileMonitor *mon = g_file_monitor_file (f, G_FILE_MONITOR_WATCH_MOVES, NULL, NULL);
    if (mon)
      g_signal_connect (mon, "changed", G_CALLBACK (folder_options_changed), NULL);   /* kept for the process */
    g_object_unref (f);
  }
  g_free (user);
}

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  const gchar *prg = g_get_prgname ();
  if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
    g_message ("deskmenu: init in %s", prg ? prg : "(null)");
  if (g_getenv ("PANELESS_REAL_DESKMENU") || !prg || strcmp (prg, "xfdesktop"))
    return;
  if (!load_symbols ())
    return;
  add_css ();
  g_idle_add (watch_label_colour, NULL);
  install_name_rules ();
  g_type_class_ref (GTK_TYPE_WIDGET);    /* the signals exist only once the class is initialised */
  g_signal_add_emission_hook (g_signal_lookup ("show", GTK_TYPE_WIDGET), 0, show_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("realize", GTK_TYPE_WIDGET), 0, realize_hook, NULL, NULL);
  if (g_getenv ("PANELESS_DESKMENU_DEBUG"))
    g_message ("deskmenu: hooks on (show=%u)", g_signal_lookup ("show", GTK_TYPE_WIDGET));
}
