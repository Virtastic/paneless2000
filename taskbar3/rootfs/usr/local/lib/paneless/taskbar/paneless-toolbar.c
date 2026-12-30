/*
 * A toolbar on the taskbar, as Windows 2000 has them: Desktop, Links, any folder (New Toolbar...), and Address.
 *
 * An xfce4-panel plugin (paneless-toolbar.desktop). What it shows is in ~/.config/paneless/toolbars.conf, one group per plugin
 * number; toolbars.py adds and removes them. Its menu (View, Show Text, Refresh, Open, Show Title, Close) is made by
 * libpaneless-taskbar.so, which calls command () below through the data "mt-do".
 *
 * A folder toolbar shows the real folder and follows it. Its handle is dragged to make it wider; what does not fit is behind
 * the double arrow. Files dropped on it go into the folder, as a shortcut if they are programs.
 */
#include <gio/gdesktopappinfo.h>
#include <string.h>
#include <gdk/gdkx.h>
#include <gtk/gtk.h>
#include <dlfcn.h>
#include "paneless-toolbar.h"
#include "paneless-exts.h"

/* libxfce4panel-2.0 */
typedef struct _XfcePanelPlugin XfcePanelPlugin;
extern GType xfce_panel_plugin_get_type (void);
extern gint xfce_panel_plugin_get_unique_id (XfcePanelPlugin *);
extern gint xfce_panel_plugin_get_size (XfcePanelPlugin *);
extern gint xfce_panel_plugin_get_mode (XfcePanelPlugin *);
extern void xfce_panel_plugin_add_action_widget (XfcePanelPlugin *, GtkWidget *);
extern void xfce_panel_plugin_register_menu (XfcePanelPlugin *, GtkMenu *);
extern void xfce_panel_plugin_block_autohide (XfcePanelPlugin *, gboolean);

#define HANDLE 9
#define ROW 22
#define CHEVRON 11

typedef struct {
  XfcePanelPlugin *plugin;
  gchar *group, *kind, *name;
  GFile *folder;
  GFileMonitor *monitor;
  gboolean small, text, title;
  gint width;                   /* 0 = as wide as its contents, but at most 160 */
  GtkWidget *fixed, *handle, *label, *chevron, *entry, *go;
  GList *items;                 /* GtkButton */
  gint shown;                   /* how many fit */
  gboolean drawn_small;
  guint refresh_id;
  gdouble grab_x;
  gint grab_width;
} Bar;

/* ---- settings */
static gchar *
conf_file (void)
{
  return g_build_filename (g_get_user_config_dir (), "paneless", "toolbars.conf", NULL);
}

static void
load (Bar *b)
{
  gchar *f = conf_file (), *path;
  GKeyFile *k = g_key_file_new ();
  GError *e = NULL;
  g_key_file_load_from_file (k, f, G_KEY_FILE_NONE, NULL);
  b->kind = g_key_file_get_string (k, b->group, "Kind", NULL);
  b->name = g_key_file_get_string (k, b->group, "Name", NULL);
  if ((path = g_key_file_get_string (k, b->group, "Path", NULL)))
    b->folder = g_file_new_for_path (path);
  if (!b->name)
    b->name = g_strdup ("New Toolbar");
  b->small = g_key_file_get_boolean (k, b->group, "Small", &e) || e;
  g_clear_error (&e);
  b->text = g_key_file_get_boolean (k, b->group, "Text", &e) || e;
  g_clear_error (&e);
  b->title = g_key_file_get_boolean (k, b->group, "Title", &e) || e;
  g_clear_error (&e);
  b->width = g_key_file_get_integer (k, b->group, "Width", NULL);
  g_free (path);
  g_free (f);
  g_key_file_unref (k);
}

static void
save (Bar *b)
{
  gchar *f = conf_file ();
  GKeyFile *k = g_key_file_new ();
  g_key_file_load_from_file (k, f, G_KEY_FILE_NONE, NULL);
  if (g_key_file_has_group (k, b->group)) {
    g_key_file_set_boolean (k, b->group, "Small", b->small);
    g_key_file_set_boolean (k, b->group, "Text", b->text);
    g_key_file_set_boolean (k, b->group, "Title", b->title);
    g_key_file_set_integer (k, b->group, "Width", b->width);
    g_key_file_save_to_file (k, f, NULL);
  }
  g_free (f);
  g_key_file_unref (k);
}

/* ---- Explorer and starting things */
static gchar *
startup_id (void)
{
  return g_strdup_printf ("taskbar_TIME%u", gdk_x11_get_server_time (gdk_get_default_root_window ()));
}

static void
explorer (const gchar *iface, const gchar *method, GVariant *args)
{
  GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  if (!bus)
    return;
  g_dbus_connection_call (bus, "org.xfce.FileManager", "/org/xfce/FileManager", iface, method, args, NULL, 0, G_MAXINT, NULL, NULL, NULL);
  g_object_unref (bus);
}

static void
file_verb (const gchar *iface, const gchar *method, GFile *f)
{
  gchar *uri = g_file_get_uri (f), *id = startup_id ();
  explorer (iface, method, g_variant_new ("(sss)", uri, "", id));
  g_free (uri);
  g_free (id);
}

static void
open_file (GFile *f)
{
  GdkAppLaunchContext *c = gdk_display_get_app_launch_context (gdk_display_get_default ());
  gchar *path = g_file_get_path (f), *uri = g_file_get_uri (f);
  gdk_app_launch_context_set_timestamp (c, gdk_x11_get_server_time (gdk_get_default_root_window ()));
  GDesktopAppInfo *a = path && g_str_has_suffix (path, ".desktop") ? g_desktop_app_info_new_from_filename (path) : NULL;
  if (g_file_query_file_type (f, 0, NULL) == G_FILE_TYPE_DIRECTORY)
    file_verb ("org.xfce.FileManager", "DisplayFolder", f);
  else if (a)
    g_app_info_launch (G_APP_INFO (a), NULL, G_APP_LAUNCH_CONTEXT (c), NULL);
  else if (!g_app_info_launch_default_for_uri (uri, G_APP_LAUNCH_CONTEXT (c), NULL))
    file_verb ("org.xfce.FileManager", "Launch", f);        /* Explorer says why, or asks for a program */
  g_clear_object (&a);
  g_object_unref (c);
  g_free (path);
  g_free (uri);
}

/* ---- the items */
static GFile *
file_of (gpointer w)
{
  return g_object_get_data (G_OBJECT (w), "file");
}

static void
item_open (GtkWidget *w, gpointer data)
{
  open_file (file_of (w));
}

static void
item_menu_verb (GtkWidget *mi, gpointer v)
{
  GFile *f = file_of (mi);
  if (!strcmp (v, "open"))
    open_file (f);
  else if (!strcmp (v, "explore"))
    file_verb ("org.xfce.FileManager", "DisplayFolder", f);
  else if (!strcmp (v, "rename"))
    file_verb ("org.xfce.FileManager", "RenameFile", f);
  else if (!strcmp (v, "properties"))
    file_verb ("org.xfce.FileManager", "DisplayFileProperties", f);
  else {
    gchar *uri = g_file_get_uri (f), *id = startup_id ();
    const gchar *l[] = { uri, NULL };
    explorer ("org.xfce.Trash", "MoveToTrash", g_variant_new ("(^asss)", l, "", id));     /* asks first */
    g_free (uri);
    g_free (id);
  }
}

static void
add_verb (GtkWidget *menu, const gchar *label, GFile *f, const gchar *v)
{
  GtkWidget *mi = gtk_menu_item_new_with_mnemonic (label);
  if (!strcmp (v, "open")) {           /* the default command is bold */
    PangoAttrList *l = pango_attr_list_new ();
    pango_attr_list_insert (l, pango_attr_weight_new (PANGO_WEIGHT_BOLD));
    gtk_label_set_attributes (GTK_LABEL (gtk_bin_get_child (GTK_BIN (mi))), l);
    pango_attr_list_unref (l);
  }
  g_object_set_data_full (G_OBJECT (mi), "file", g_object_ref (f), g_object_unref);
  g_signal_connect (mi, "activate", G_CALLBACK (item_menu_verb), (gpointer) v);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), mi);
}

static gboolean
later_destroy (gpointer w)
{
  gtk_widget_destroy (w);
  return G_SOURCE_REMOVE;
}

static void
menu_gone (GtkWidget *m, gpointer data)
{
  g_idle_add (later_destroy, m);
}

static gboolean
item_press (GtkWidget *w, GdkEventButton *e, Bar *b)
{
  if (e->button != 3 || e->type != GDK_BUTTON_PRESS)
    return FALSE;
  GtkWidget *m = gtk_menu_new ();
  GFile *f = file_of (w);
  add_verb (m, "_Open", f, "open");
  if (g_file_query_file_type (f, 0, NULL) == G_FILE_TYPE_DIRECTORY)
    add_verb (m, "E_xplore", f, "explore");
  gtk_menu_shell_append (GTK_MENU_SHELL (m), gtk_separator_menu_item_new ());
  add_verb (m, "_Delete", f, "delete");
  add_verb (m, "Rena_me", f, "rename");
  gtk_menu_shell_append (GTK_MENU_SHELL (m), gtk_separator_menu_item_new ());
  add_verb (m, "P_roperties", f, "properties");
  gtk_widget_show_all (m);
  gtk_menu_attach_to_widget (GTK_MENU (m), GTK_WIDGET (b->plugin), NULL);
  xfce_panel_plugin_register_menu (b->plugin, GTK_MENU (m));
  g_signal_connect (m, "selection-done", G_CALLBACK (menu_gone), NULL);
  gtk_menu_popup_at_pointer (GTK_MENU (m), (GdkEvent *) e);
  return TRUE;
}

static void
item_drag_data (GtkWidget *w, GdkDragContext *c, GtkSelectionData *d, guint info, guint t, gpointer data)
{
  gchar *u[] = { g_file_get_uri (file_of (w)), NULL };
  gtk_selection_data_set_uris (d, u);
  g_free (u[0]);
}

/* Folder Options: the same files and key Explorer reads */
static gboolean
hide_ext (void)
{
  gboolean v = TRUE;
  gchar *user = g_build_filename (g_get_user_config_dir (), "paneless", "folder-options.ini", NULL);
  const gchar *files[] = { "/etc/paneless/folder-options.ini", user };
  for (guint n = 0; n < G_N_ELEMENTS (files); n++) {
    GKeyFile *k = g_key_file_new ();
    gchar **g = g_key_file_load_from_file (k, files[n], G_KEY_FILE_NONE, NULL) ? g_key_file_get_groups (k, NULL) : NULL;
    for (gchar **p = g; p && *p; p++) {
      gchar *s = g_key_file_get_value (k, *p, "hide_extensions", NULL);
      if (s)
        v = !g_ascii_strncasecmp (g_strstrip (s), "true", 4) || !strcmp (s, "1") || !g_ascii_strncasecmp (s, "yes", 3);
      g_free (s);
    }
    g_strfreev (g);
    g_key_file_unref (k);
  }
  g_free (user);
  return v;
}

static gchar *
shown_name (GFileInfo *i, GFile *f, GIcon **icon)
{
  gchar *path = g_file_get_path (f), *r = NULL, *dot;
  if (path && g_str_has_suffix (path, ".desktop")) {
    GDesktopAppInfo *a = g_desktop_app_info_new_from_filename (path);
    if (a) {
      r = g_strdup (g_app_info_get_name (G_APP_INFO (a)));
      GIcon *g = g_app_info_get_icon (G_APP_INFO (a));
      if (g)
        *icon = g_object_ref (g);
      g_object_unref (a);
    }
  }
  if (!r) {
    r = g_strdup (g_file_info_get_display_name (i));
    /* "Hide file extensions for known file types" */
    if (hide_ext () && g_file_info_get_file_type (i) != G_FILE_TYPE_DIRECTORY && (dot = strrchr (r, '.')) && dot != r && strlen (dot) <= 9
        && !exts_nameless (g_file_info_get_content_type (i), r) && !exts_shown (g_file_info_get_content_type (i), r))
      *dot = 0;
  }
  if (!*icon && g_file_info_get_file_type (i) == G_FILE_TYPE_REGULAR)
    *icon = exts_icon (g_file_info_get_content_type (i), g_file_info_get_display_name (i));
  if (!*icon && g_file_info_get_icon (i))
    *icon = g_object_ref (g_file_info_get_icon (i));
  g_free (path);
  return r;
}

/* the desktop's own icons come first, in Windows' order */
static gint
rank (gconstpointer w)
{
  static const gchar *const first[] = { "My Documents.desktop", "My Computer.desktop", "My Network Places.desktop",
                                        "Recycle Bin.desktop", "Internet Explorer.desktop" };
  gchar *n = g_file_get_basename (g_object_get_data ((GObject *) w, "file"));
  gint r = G_N_ELEMENTS (first);
  for (guint i = 0; i < G_N_ELEMENTS (first); i++)
    if (!g_strcmp0 (n, first[i]))
      r = i;
  g_free (n);
  return r;
}

static gint
by_name (gconstpointer a, gconstpointer b)
{
  gint ra = rank (a), rb = rank (b);
  if (ra != rb)
    return ra - rb;
  gint da = GPOINTER_TO_INT (g_object_get_data ((GObject *) a, "dir")), db = GPOINTER_TO_INT (g_object_get_data ((GObject *) b, "dir"));
  if (da != db)
    return db - da;
  gchar *x = g_utf8_casefold (g_object_get_data ((GObject *) a, "name"), -1), *y = g_utf8_casefold (g_object_get_data ((GObject *) b, "name"), -1);
  gint r = g_utf8_collate (x, y);
  g_free (x);
  g_free (y);
  return r;
}

static void layout (Bar *b);

/* large icons have no room on a taskbar of one row */
static gboolean
small_now (Bar *b)
{
  return b->small || (xfce_panel_plugin_get_mode (b->plugin) != 2 && xfce_panel_plugin_get_size (b->plugin) < 45);
}

static void
fill (Bar *b)
{
  static const GtkTargetEntry t[] = { { "text/uri-list", 0, 0 } };
  g_list_free_full (b->items, (GDestroyNotify) gtk_widget_destroy);
  b->items = NULL;
  b->drawn_small = small_now (b);
  GFileEnumerator *en = b->folder ? g_file_enumerate_children (b->folder, "standard::*", 0, NULL, NULL) : NULL;
  GFileInfo *i;
  while (en && (i = g_file_enumerator_next_file (en, NULL, NULL))) {
    if (!g_file_info_get_is_hidden (i) && !g_file_info_get_is_backup (i)) {
      GFile *f = g_file_enumerator_get_child (en, i);
      GIcon *icon = NULL;
      gchar *name = shown_name (i, f, &icon);
      GtkWidget *w = gtk_button_new (), *box = gtk_box_new (GTK_ORIENTATION_HORIZONTAL, 3), *img = gtk_image_new_from_gicon (icon, GTK_ICON_SIZE_MENU);
      gtk_image_set_pixel_size (GTK_IMAGE (img), b->drawn_small ? 16 : 32);
      gtk_box_pack_start (GTK_BOX (box), img, FALSE, FALSE, 0);
      if (b->text) {
        GtkWidget *l = gtk_label_new (name);
        gtk_label_set_ellipsize (GTK_LABEL (l), PANGO_ELLIPSIZE_END);
        gtk_label_set_max_width_chars (GTK_LABEL (l), 24);
        gtk_box_pack_start (GTK_BOX (box), l, FALSE, FALSE, 0);
      } else
        gtk_widget_set_tooltip_text (w, name);
      gtk_container_add (GTK_CONTAINER (w), box);
      gtk_button_set_relief (GTK_BUTTON (w), GTK_RELIEF_NONE);
      gtk_widget_set_can_focus (w, FALSE);
      gtk_style_context_add_class (gtk_widget_get_style_context (w), "paneless-tool");
      g_object_set_data_full (G_OBJECT (w), "file", f, g_object_unref);
      g_object_set_data_full (G_OBJECT (w), "name", name, g_free);
      g_object_set_data_full (G_OBJECT (w), "icon", icon, g_object_unref);
      g_object_set_data (G_OBJECT (w), "dir", GINT_TO_POINTER (g_file_info_get_file_type (i) == G_FILE_TYPE_DIRECTORY));
      g_signal_connect (w, "clicked", G_CALLBACK (item_open), NULL);
      g_signal_connect (w, "button-press-event", G_CALLBACK (item_press), b);
      gtk_drag_source_set (w, GDK_BUTTON1_MASK, t, 1, GDK_ACTION_COPY | GDK_ACTION_MOVE | GDK_ACTION_LINK);
      if (icon)
        gtk_drag_source_set_icon_gicon (w, icon);
      g_signal_connect (w, "drag-data-get", G_CALLBACK (item_drag_data), NULL);
      gtk_widget_show_all (w);
      gtk_fixed_put (GTK_FIXED (b->fixed), w, 0, 0);
      b->items = g_list_insert_sorted (b->items, w, by_name);
    }
    g_object_unref (i);
  }
  g_clear_object (&en);
  layout (b);
}

static gboolean
refill (gpointer d)
{
  Bar *b = d;
  b->refresh_id = 0;
  fill (b);
  return G_SOURCE_REMOVE;
}

static void
changed (GFileMonitor *m, GFile *f, GFile *o, GFileMonitorEvent e, Bar *b)
{
  if (!b->refresh_id)
    b->refresh_id = g_timeout_add (300, refill, b);
}

/* ---- where everything goes */
static gint
natural (GtkWidget *w)
{
  GtkRequisition r;
  gtk_widget_get_preferred_size (w, NULL, &r);
  return r.width;
}

static void
put (Bar *b, GtkWidget *w, gint x, gint y, gint wd, gint ht)
{
  gtk_widget_set_size_request (w, wd, ht);
  gtk_fixed_move (GTK_FIXED (b->fixed), w, x, y);
  gtk_widget_show (w);
}

static void
layout (Bar *b)
{
  gint size = xfce_panel_plugin_get_size (b->plugin);
  gboolean upright = xfce_panel_plugin_get_mode (b->plugin) == 2;
  gint row = b->drawn_small || b->entry ? ROW : 38, x = HANDLE, y = upright ? 2 : b->drawn_small || b->entry ? 3 : (size - 38) / 2, all = 0, width, height, n = 0;
  if (size < 10)
    return;
  gtk_widget_set_visible (b->label, b->title);
  if (b->title) {
    gtk_widget_set_size_request (b->label, -1, ROW);
    gint w = natural (b->label);
    put (b, b->label, x + 1, upright ? y : 3, w, ROW);
    x += w + 5;
  }
  if (b->entry) {
    width = upright ? size : b->width ? b->width : 220;
    if (upright && b->title) {
      x = HANDLE;
      y += ROW;
    }
    gint gw = natural (b->go);
    put (b, b->entry, x, y, MAX (40, width - x - gw - 3), 21);
    put (b, b->go, width - gw - 1, y, gw, 21);
    height = upright ? y + ROW + 2 : size;
  } else {
    for (GList *l = b->items; l; l = l->next) {
      gtk_widget_set_size_request (l->data, -1, -1);
      gtk_widget_show (l->data);
      all += natural (l->data);
    }
    gint rows = upright ? 1 : MAX (1, (size - 4) / row);
    width = upright ? size : b->width ? b->width : MIN (x + all + 2, x + 160);
    width = MAX (width, x + CHEVRON + 12);
    gint x0 = x, line = 0;
    if (upright && b->title) {
      x0 = x = HANDLE;
      y += ROW;
    }
    gboolean full = FALSE;
    for (GList *l = b->items; l; l = l->next) {
      gint w = natural (l->data);
      if (upright) {
        full = full || n >= 8;
        if (!full) {
          put (b, l->data, x0, y, MIN (w, size - x0 - 2), row);
          y += row;
        }
      } else if (!full) {
        gint room = width - 2 - (l->next || line + 1 < rows ? (line + 1 == rows ? CHEVRON : 0) : 0);
        if (x + w > room && x > x0 && line + 1 < rows) {
          line++;
          x = x0;
          room = width - 2 - (line + 1 == rows ? CHEVRON : 0);
        }
        if (x + w > room) {
          if (x == x0)                    /* always at least a piece of one */
            w = room - x;
          else
            full = TRUE;
        }
        if (!full) {
          put (b, l->data, x, y + line * row, w, row);
          x += w;
        }
      }
      if (full)
        gtk_widget_hide (l->data);
      else
        n++;
    }
    height = upright ? y + 3 : size;
    if (full)
      put (b, b->chevron, width - CHEVRON - 1, upright ? y - row : 3, CHEVRON, ROW);
    else
      gtk_widget_hide (b->chevron);
  }
  b->shown = n;
  put (b, b->handle, 0, 0, HANDLE, upright ? ROW + 2 : size);
  gtk_widget_set_size_request (GTK_WIDGET (b->plugin), width, height);
  gtk_widget_queue_resize (b->fixed);
}

static gboolean
size_changed (XfcePanelPlugin *p, gint size, Bar *b)
{
  if (!b->entry && b->drawn_small != small_now (b))
    fill (b);
  else
    layout (b);
  return TRUE;
}

static void
mode_changed (XfcePanelPlugin *p, gint mode, Bar *b)
{
  size_changed (p, 0, b);
}

/* ---- the handle: the taskbar's own look (a raised line), dragged it makes the toolbar wider */
static gboolean
handle_draw (GtkWidget *w, cairo_t *cr, gpointer d)
{
  gint h = gtk_widget_get_allocated_height (w);
  static const struct { gint x, w, y; gdouble c; } line[] = { { 1, 1, 2, .502 }, { 2, 1, 2, 1. }, { 5, 1, 4, 1. }, { 6, 1, 4, 1. }, { 7, 1, 4, .502 } };
  for (guint i = 0; i < G_N_ELEMENTS (line); i++) {
    cairo_set_source_rgb (cr, line[i].c, line[i].c, line[i].c);
    cairo_rectangle (cr, line[i].x, line[i].y, line[i].w, h - 2 * line[i].y);
    cairo_fill (cr);
  }
  return TRUE;
}

static gboolean
handle_event (GtkWidget *w, GdkEvent *ev, Bar *b)
{
  if (ev->type == GDK_BUTTON_PRESS && ev->button.button == 1) {
    b->grab_x = ev->button.x_root;
    b->grab_width = gtk_widget_get_allocated_width (GTK_WIDGET (b->plugin));
    return TRUE;
  }
  if (ev->type == GDK_MOTION_NOTIFY && b->grab_width && xfce_panel_plugin_get_mode (b->plugin) != 2) {
    gint want = CLAMP (b->grab_width + (gint) (b->grab_x - ev->motion.x_root), 40, 1000);
    if (want != b->width) {
      b->width = want;
      layout (b);
    }
    return TRUE;
  }
  if (ev->type == GDK_BUTTON_RELEASE && ev->button.button == 1) {
    b->grab_width = 0;
    save (b);
    return TRUE;
  }
  return FALSE;
}

static void
handle_realized (GtkWidget *w, gpointer d)
{
  GdkCursor *c = gdk_cursor_new_from_name (gtk_widget_get_display (w), "ew-resize");
  gdk_window_set_cursor (gtk_widget_get_window (w), c);
  g_clear_object (&c);
}

/* ---- the double arrow */
static gboolean
chevron_draw (GtkWidget *w, cairo_t *cr, gpointer d)
{
  static const gint px[][2] = { { 0, 0 }, { 1, 0 }, { 1, 1 }, { 2, 1 }, { 2, 2 }, { 3, 2 }, { 1, 3 }, { 2, 3 }, { 0, 4 }, { 1, 4 } };
  gint y = 5;
  cairo_set_source_rgb (cr, 0, 0, 0);
  for (guint i = 0; i < G_N_ELEMENTS (px); i++) {
    cairo_rectangle (cr, 2 + px[i][0], y + px[i][1], 1, 1);
    cairo_rectangle (cr, 6 + px[i][0], y + px[i][1], 1, 1);
  }
  cairo_fill (cr);
  return FALSE;
}

static void
chevron_clicked (GtkWidget *w, Bar *b)
{
  GtkWidget *m = gtk_menu_new ();
  for (GList *l = g_list_nth (b->items, b->shown); l; l = l->next) {
    GtkWidget *mi = gtk_menu_item_new (), *box = gtk_box_new (GTK_ORIENTATION_HORIZONTAL, 6),
              *img = gtk_image_new_from_gicon (g_object_get_data (l->data, "icon"), GTK_ICON_SIZE_MENU);
    gtk_image_set_pixel_size (GTK_IMAGE (img), 16);
    gtk_style_context_add_class (gtk_widget_get_style_context (img), "paneless-tool-icon");
    gtk_box_pack_start (GTK_BOX (box), img, FALSE, FALSE, 0);
    gtk_box_pack_start (GTK_BOX (box), gtk_label_new (g_object_get_data (l->data, "name")), FALSE, FALSE, 0);
    gtk_container_add (GTK_CONTAINER (mi), box);
    g_object_set_data_full (G_OBJECT (mi), "file", g_object_ref (file_of (l->data)), g_object_unref);
    g_signal_connect (mi, "activate", G_CALLBACK (item_open), NULL);
    gtk_menu_shell_append (GTK_MENU_SHELL (m), mi);
  }
  gtk_widget_show_all (m);
  gtk_menu_attach_to_widget (GTK_MENU (m), w, NULL);
  xfce_panel_plugin_register_menu (b->plugin, GTK_MENU (m));
  g_signal_connect (m, "selection-done", G_CALLBACK (menu_gone), NULL);
  gtk_menu_popup_at_widget (GTK_MENU (m), w, GDK_GRAVITY_NORTH_WEST, GDK_GRAVITY_SOUTH_WEST, NULL);
}

/* ---- files dropped on a folder toolbar */
static void
dropped (GtkWidget *w, GdkDragContext *c, gint x, gint y, GtkSelectionData *d, guint info, guint t, Bar *b)
{
  gchar **u = gtk_selection_data_get_uris (d), *to = g_file_get_uri (b->folder), *id = startup_id ();
  GPtrArray *link = g_ptr_array_new (), *move = g_ptr_array_new ();
  for (gchar **i = u; i && *i; i++) {
    GFile *f = g_file_new_for_uri (*i), *dir = g_file_get_parent (f);
    gchar *path = g_file_get_path (f);
    if (!dir || !g_file_equal (dir, b->folder))
      g_ptr_array_add (path && !g_str_has_suffix (path, ".desktop") && g_file_test (path, G_FILE_TEST_IS_EXECUTABLE)
                       && !g_file_test (path, G_FILE_TEST_IS_DIR) ? link : move, *i);
    g_free (path);
    g_clear_object (&dir);
    g_object_unref (f);
  }
  gboolean copy = gdk_drag_context_get_selected_action (c) == GDK_ACTION_COPY && !(gdk_drag_context_get_actions (c) & GDK_ACTION_MOVE);
  if (link->len) {
    g_ptr_array_add (link, NULL);
    explorer ("org.xfce.FileManager", "LinkInto", g_variant_new ("(s^assss)", "", link->pdata, to, "", id));
  }
  if (move->len) {
    g_ptr_array_add (move, NULL);
    explorer ("org.xfce.FileManager", copy ? "CopyInto" : "MoveInto", g_variant_new ("(s^assss)", "", move->pdata, to, "", id));
  }
  g_ptr_array_free (link, TRUE);
  g_ptr_array_free (move, TRUE);
  g_strfreev (u);
  g_free (to);
  g_free (id);
}

/* ---- Address */
static void
address_go (GtkWidget *w, Bar *b)
{
  const gchar *t = gtk_entry_get_text (GTK_ENTRY (b->entry));
  GVariantBuilder a, d;
  GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  if (!*t || !bus)
    return;
  g_variant_builder_init (&a, G_VARIANT_TYPE ("av"));
  g_variant_builder_add (&a, "v", g_variant_new_string (t));
  g_variant_builder_init (&d, G_VARIANT_TYPE ("a{sv}"));
  /* the program behind Start > Run opens it: the same names and paths work */
  g_dbus_connection_call (bus, "org.paneless.StartMenu", "/org/paneless/StartMenu", "org.gtk.Actions", "Activate",
                          g_variant_new ("(sava{sv})", "open-text", &a, &d), NULL, 0, 5000, NULL, NULL, NULL);
  g_object_unref (bus);
}

/* "event" comes before the entry's own gestures. xfce_panel_plugin_focus_widget () asks the window manager with a mask it does not
 * listen to, so the taskbar takes the keyboard itself */
static gboolean
entry_event (GtkWidget *w, GdkEvent *ev, Bar *b)
{
  static gboolean eat;
  if (ev->type == GDK_BUTTON_RELEASE && eat) {
    eat = FALSE;
    return TRUE;
  }
  if (ev->type != GDK_BUTTON_PRESS || ev->button.button != 1 || gtk_widget_has_focus (w))
    return FALSE;
  GdkWindow *top = gtk_widget_get_window (gtk_widget_get_toplevel (w));
  XSetInputFocus (GDK_WINDOW_XDISPLAY (top), GDK_WINDOW_XID (top), RevertToPointerRoot, ev->button.time);
  gtk_widget_grab_focus (w);            /* the first click marks all of it, as in Windows */
  return eat = TRUE;
}

/* large icons need a taskbar of two rows, and Windows makes it higher for them */
static void
two_rows (void)
{
  gpointer (*channel) (const gchar *) = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_get");
  guint32 (*get) (gpointer, const gchar *, guint32) = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_get_uint");
  gboolean (*set) (gpointer, const gchar *, guint32) = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_set_uint");
  if (channel && get && set && get (channel ("xfce4-panel"), "/panels/panel-1/nrows", 1) < 2)
    set (channel ("xfce4-panel"), "/panels/panel-1/nrows", 2);
}

/* ---- the commands of the menu */
static guint
command (GtkWidget *plugin, const gchar *c)
{
  Bar *b = g_object_get_data (G_OBJECT (plugin), "mt-bar");
  if (!strcmp (c, "state"))
    return (b->small ? TOOL_SMALL : 0) | (b->text ? TOOL_TEXT : 0) | (b->title ? TOOL_TITLE : 0) | (b->entry ? TOOL_NOVIEW : 0);
  if (!strcmp (c, "open") && b->folder)
    file_verb ("org.xfce.FileManager", "DisplayFolder", b->folder);
  else if (!strcmp (c, "large") || !strcmp (c, "small")) {
    b->small = c[0] == 's';
    if (!b->small)
      two_rows ();
  }
  else if (!strcmp (c, "text"))
    b->text = !b->text;
  else if (!strcmp (c, "title"))
    b->title = !b->title;
  save (b);
  if (b->entry)
    layout (b);
  else
    fill (b);
  return 0;
}

static void
gone (XfcePanelPlugin *p, Bar *b)
{
  if (b->refresh_id)
    g_source_remove (b->refresh_id);
  g_clear_object (&b->monitor);
  g_clear_object (&b->folder);
  g_list_free (b->items);
  g_free (b->group);
  g_free (b->kind);
  g_free (b->name);
  g_free (b);
}

static const gchar css[] =
  "menu menuitem image.paneless-tool-icon { opacity: 1; margin: 0; }"        /* the theme hides pictures in menus */
  "button.paneless-tool { padding: 2px 3px; margin: 0; min-height: 0; min-width: 0; border: 1px solid transparent; border-image: none;"
  "  background: none; box-shadow: none; }"
  "button.paneless-tool:hover { border-color: #ffffff #808080 #808080 #ffffff; }"
  "button.paneless-tool:active { border-color: #808080 #ffffff #ffffff #808080; padding: 3px 2px 1px 4px; }";

static void
build (XfcePanelPlugin *p, gpointer data)
{
  static const GtkTargetEntry t[] = { { "text/uri-list", 0, 0 } };
  static gboolean once;
  Bar *b = g_new0 (Bar, 1);
  g_signal_handlers_disconnect_by_func (p, build, data);
  b->plugin = p;
  b->group = g_strdup_printf ("%d", xfce_panel_plugin_get_unique_id (p));
  load (b);
  g_object_set_data (G_OBJECT (p), "mt-bar", b);
  g_object_set_data (G_OBJECT (p), "mt-do", command);
  g_object_set_data (G_OBJECT (p), "mt-name", b->name);
  g_object_set_data (G_OBJECT (p), "mt-id", b->group);
  if (!once) {
    GtkCssProvider *cp = gtk_css_provider_new ();
    gtk_css_provider_load_from_data (cp, css, -1, NULL);
    gtk_style_context_add_provider_for_screen (gdk_screen_get_default (), GTK_STYLE_PROVIDER (cp), GTK_STYLE_PROVIDER_PRIORITY_USER + 1);
    g_object_unref (cp);
    once = TRUE;
  }
  b->fixed = gtk_fixed_new ();
  gtk_container_add (GTK_CONTAINER (p), b->fixed);
  b->handle = gtk_event_box_new ();
  gtk_event_box_set_visible_window (GTK_EVENT_BOX (b->handle), TRUE);
  gtk_widget_set_app_paintable (b->handle, TRUE);
  gtk_widget_add_events (b->handle, GDK_BUTTON_PRESS_MASK | GDK_BUTTON_RELEASE_MASK | GDK_BUTTON1_MOTION_MASK);
  g_signal_connect (b->handle, "draw", G_CALLBACK (handle_draw), NULL);
  g_signal_connect (b->handle, "event", G_CALLBACK (handle_event), b);
  g_signal_connect (b->handle, "realize", G_CALLBACK (handle_realized), NULL);
  gtk_fixed_put (GTK_FIXED (b->fixed), b->handle, 0, 0);
  b->label = gtk_label_new (b->name);
  gtk_fixed_put (GTK_FIXED (b->fixed), b->label, 0, 0);
  if (!g_strcmp0 (b->kind, "address")) {
    b->entry = gtk_entry_new ();
    gtk_entry_set_width_chars (GTK_ENTRY (b->entry), 4);
    g_signal_connect (b->entry, "activate", G_CALLBACK (address_go), b);
    g_signal_connect (b->entry, "event", G_CALLBACK (entry_event), b);
    gtk_fixed_put (GTK_FIXED (b->fixed), b->entry, 0, 0);
    b->go = gtk_button_new_with_label ("Go");
    gtk_button_set_relief (GTK_BUTTON (b->go), GTK_RELIEF_NONE);
    gtk_style_context_add_class (gtk_widget_get_style_context (b->go), "paneless-tool");
    gtk_widget_set_can_focus (b->go, FALSE);
    g_signal_connect (b->go, "clicked", G_CALLBACK (address_go), b);
    gtk_fixed_put (GTK_FIXED (b->fixed), b->go, 0, 0);
  } else {
    b->chevron = gtk_button_new ();
    gtk_button_set_relief (GTK_BUTTON (b->chevron), GTK_RELIEF_NONE);
    gtk_style_context_add_class (gtk_widget_get_style_context (b->chevron), "paneless-tool");
    gtk_widget_set_can_focus (b->chevron, FALSE);
    g_signal_connect_after (b->chevron, "draw", G_CALLBACK (chevron_draw), NULL);
    g_signal_connect (b->chevron, "clicked", G_CALLBACK (chevron_clicked), b);
    gtk_fixed_put (GTK_FIXED (b->fixed), b->chevron, 0, 0);
    if (b->folder && (b->monitor = g_file_monitor_directory (b->folder, 0, NULL, NULL)))
      g_signal_connect (b->monitor, "changed", G_CALLBACK (changed), b);
    gtk_drag_dest_set (GTK_WIDGET (p), GTK_DEST_DEFAULT_ALL & ~GTK_DEST_DEFAULT_HIGHLIGHT, t, 1, GDK_ACTION_MOVE | GDK_ACTION_COPY | GDK_ACTION_LINK);
    g_signal_connect (p, "drag-data-received", G_CALLBACK (dropped), b);
  }
  gtk_widget_show_all (b->fixed);
  g_signal_connect (p, "size-changed", G_CALLBACK (size_changed), b);
  g_signal_connect (p, "mode-changed", G_CALLBACK (mode_changed), b);
  g_signal_connect (p, "free-data", G_CALLBACK (gone), b);
  if (b->entry)
    layout (b);
  else
    fill (b);
}

G_MODULE_EXPORT XfcePanelPlugin *xfce_panel_module_construct (const gchar *, gint, const gchar *, const gchar *, gchar **, GdkScreen *);

G_MODULE_EXPORT XfcePanelPlugin *
xfce_panel_module_construct (const gchar *name, gint id, const gchar *display_name, const gchar *comment, gchar **args, GdkScreen *screen)
{
  XfcePanelPlugin *p = g_object_new (xfce_panel_plugin_get_type (), "name", name, "unique-id", id, "display-name", display_name,
                                     "comment", comment, "arguments", args, NULL);
  g_signal_connect_after (p, "realize", G_CALLBACK (build), NULL);
  return p;
}
