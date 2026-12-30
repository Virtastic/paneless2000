/*
 * Windows 2000's right-click menus of the Start button and of the Quick Launch buttons, for xfce4-panel 4.20.
 *
 * A GTK3 module (GTK3_MODULES, /etc/X11/Xsession.d/69paneless-panelmenus). It returns at once in every program but
 * xfce4-panel. There it listens to the "event" signal of the launcher and Show Desktop buttons, which GTK emits before
 * "button-press-event": a right click is answered here, everything else goes on to the panel. So the taskbar menu
 * (panel patch 2004) stays on the empty taskbar, the clock and the notification area, and the window menu (2006) on the
 * taskbar buttons.
 *
 * Start (labels: explorer.exe of the Windows 2000 CD):  Open, Explore, Search... | Open All Users, Explore All Users
 * Quick Launch (labels: shell32.dll, as in deskmenu/):  the menu of a shortcut. It works on the launcher file in
 *   ~/.config/xfce4/panel/launcher-N/. Create Shortcut is greyed: the panel has one file per button, so a second
 *   shortcut in that folder would not become a button. Show Desktop is no file: only Open works there.
 */
#include <dlfcn.h>
#include <string.h>
#include <gdk/gdkx.h>
#include <gio/gdesktopappinfo.h>
#include <glib/gstdio.h>
#include <gtk/gtk.h>

#define ALL_USERS "/usr/share/paneless/All Users/Start Menu"
#define START_ID "paneless-startmenu.desktop"
#define DG G_KEY_FILE_DESKTOP_GROUP

static gint (*plugin_id) (gpointer plugin);
static void (*plugin_remove) (gpointer plugin);
static void (*plugin_register_menu) (gpointer plugin, GtkMenu *menu);

enum { A_OPEN = 1, A_EXPLORE, A_SEARCH, A_OPEN_ALL, A_EXPLORE_ALL,
       Q_OPEN, Q_SHOWDESK, Q_DESKTOP, Q_MAIL, Q_DOCS, Q_CUT, Q_COPY, Q_DELETE, Q_RENAME, Q_PROPS };

typedef struct {
  GtkWidget *plugin;
  gchar *file;          /* the launcher file, NULL for Start and Show Desktop */
} Ctx;

static void
ctx_free (gpointer p)
{
  Ctx *c = p;
  if (c->plugin)
    g_object_remove_weak_pointer (G_OBJECT (c->plugin), (gpointer *) &c->plugin);
  g_free (c->file);
  g_free (c);
}

/* ---- starting things: always with the time of the click, else the new window opens behind the others */
static GdkAppLaunchContext *
launch_context (void)
{
  GdkAppLaunchContext *lc = gdk_display_get_app_launch_context (gdk_display_get_default ());
  guint32 t = gtk_get_current_event_time ();
  if (t == GDK_CURRENT_TIME)
    t = gdk_x11_get_server_time (gdk_get_default_root_window ());
  gdk_app_launch_context_set_timestamp (lc, t);
  return lc;
}

static void
launch (GAppInfo *ai)
{
  GError *e = NULL;
  GdkAppLaunchContext *lc = launch_context ();
  if (!g_app_info_launch (ai, NULL, G_APP_LAUNCH_CONTEXT (lc), &e)) {
    g_message ("panelmenus: %s", e->message);
    g_error_free (e);
  }
  g_object_unref (lc);
}

static void
run (const gchar *prog, const gchar *arg)
{
  gchar *q = g_shell_quote (arg), **parts = g_strsplit (q, "%", -1), *esc = g_strjoinv ("%%", parts);
  gchar *cmd = g_strdup_printf ("%s %s", prog, esc);
  GAppInfo *ai = g_app_info_create_from_commandline (cmd, prog, G_APP_INFO_CREATE_SUPPORTS_STARTUP_NOTIFICATION, NULL);
  if (ai) {
    launch (ai);
    g_object_unref (ai);
  }
  g_free (q); g_strfreev (parts); g_free (esc); g_free (cmd);
}

/* ~/Start Menu: made at logon by branding-user-setup, read by the Start menu; made again if it was deleted */
static gchar *
user_start_menu (void)
{
  gchar *d = g_build_filename (g_get_home_dir (), "Start Menu", NULL);
  gchar *p = g_build_filename (d, "Programs", NULL);
  g_mkdir_with_parents (p, 0755);
  g_free (p);
  return d;
}

static void
explorer (const gchar *folder, gboolean tree)
{
  gchar *a = g_strconcat (tree ? "/e," : "", folder, NULL);
  run ("paneless-explorer", a);
  g_free (a);
}

/* org.xfce.FileManager / org.xfce.Trash = our Explorer (deskmenu/ calls it the same way) */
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

static const gchar *
display_name (void)
{
  return gdk_display_get_name (gdk_display_get_default ());
}

/* "_TIME<time of the click>": Explorer gives it to the window it opens */
static const gchar *
stamp (void)
{
  static gchar s[32];
  g_snprintf (s, sizeof s, "panelmenus_TIME%u", gtk_get_current_event_time ());
  return s;
}

static GVariant *
uris (const gchar *file)
{
  const gchar *v[] = { NULL, NULL };
  gchar *u = g_filename_to_uri (file, NULL, NULL);
  v[0] = u;
  GVariant *r = g_variant_new_strv (v, 1);
  g_free (u);
  return r;
}

/* ---- the launcher file */
/* the file of this button: the one .desktop file in the launcher's folder (NULL if there is none or more than one) */
static gchar *
launcher_file (gpointer plugin)
{
  gchar *dir = g_strdup_printf ("%s/xfce4/panel/launcher-%d", g_get_user_config_dir (), plugin_id (plugin)), *r = NULL;
  GDir *d = g_dir_open (dir, 0, NULL);
  const gchar *n;
  gint count = 0;
  while (d && (n = g_dir_read_name (d)))
    if (g_str_has_suffix (n, ".desktop") && ++count == 1)
      r = g_build_filename (dir, n, NULL);
  if (d)
    g_dir_close (d);
  g_free (dir);
  if (count != 1)
    g_clear_pointer (&r, g_free);
  return r;
}

static gchar *
launcher_name (const gchar *file)
{
  GKeyFile *k = g_key_file_new ();
  gchar *n = NULL;
  if (g_key_file_load_from_file (k, file, G_KEY_FILE_NONE, NULL))
    n = g_key_file_get_locale_string (k, DG, "Name", NULL, NULL);
  g_key_file_unref (k);
  return n ? n : g_path_get_basename (file);
}

/* write FROM to TO under another name */
static gboolean
write_named (const gchar *from, const gchar *to, const gchar *name)
{
  GKeyFile *k = g_key_file_new ();
  gboolean ok = g_key_file_load_from_file (k, from, G_KEY_FILE_KEEP_COMMENTS | G_KEY_FILE_KEEP_TRANSLATIONS, NULL);
  if (ok) {
    gchar **keys = g_key_file_get_keys (k, DG, NULL, NULL);
    for (gchar **p = keys; p && *p; p++)
      if (g_str_has_prefix (*p, "Name["))
        g_key_file_remove_key (k, DG, *p, NULL);
    g_strfreev (keys);
    g_key_file_set_string (k, DG, "Name", name);
    ok = g_key_file_save_to_file (k, to, NULL);
  }
  g_key_file_unref (k);
  return ok;
}

/* a free "NAME.desktop", "NAME (2).desktop", ... in DIR */
static gchar *
free_name (const gchar *dir, const gchar *name)
{
  gchar *safe = g_strdelimit (g_strdup (name), "/", '-');
  for (gint i = 1; i < 1000; i++) {
    gchar *n = i == 1 ? g_strdup_printf ("%s.desktop", safe) : g_strdup_printf ("%s (%d).desktop", safe, i);
    gchar *p = g_build_filename (dir, n, NULL);
    g_free (n);
    if (!g_file_test (p, G_FILE_TEST_EXISTS)) {
      g_free (safe);
      return p;
    }
    g_free (p);
  }
  g_free (safe);
  return NULL;
}

/* Send To: a copy of the shortcut. On the desktop it must carry xfdesktop's trust mark, else it asks before starting. */
static void
send_copy (const gchar *file, GUserDirectory where, gboolean trust)
{
  const gchar *dir = g_get_user_special_dir (where);
  gchar *name = launcher_name (file), *to = free_name (dir ? dir : g_get_home_dir (), name), *data = NULL;
  gsize len = 0;
  if (to && write_named (file, to, name)) {
    g_chmod (to, 0755);
    if (trust && g_file_get_contents (to, &data, &len, NULL)) {
      gchar *sum = g_compute_checksum_for_data (G_CHECKSUM_SHA256, (const guchar *) data, len);
      GFile *f = g_file_new_for_path (to);
      g_file_set_attribute_string (f, "metadata::xfce-exe-checksum", sum, G_FILE_QUERY_INFO_NONE, NULL, NULL);
      g_object_unref (f);
      g_free (sum); g_free (data);
    }
  }
  g_free (name); g_free (to);
}

/* ---- Cut and Delete: when the file has really gone, its button goes too (Windows shows the folder's contents) */
static gboolean
gone_check (gpointer plugin)
{
  g_object_steal_data (plugin, "pm-check");
  gchar *dir = g_strdup_printf ("%s/xfce4/panel/launcher-%d", g_get_user_config_dir (), plugin_id (plugin));
  GDir *d = g_dir_open (dir, 0, NULL);
  const gchar *n;
  gboolean left = FALSE;
  while (d && (n = g_dir_read_name (d)))
    left |= g_str_has_suffix (n, ".desktop");
  if (d)
    g_dir_close (d);
  g_free (dir);
  if (!left)
    plugin_remove (plugin);
  return G_SOURCE_REMOVE;
}

static void
source_gone (gpointer id)
{
  g_source_remove (GPOINTER_TO_UINT (id));
}

static void
dir_changed (GFileMonitor *m, GFile *a, GFile *b, GFileMonitorEvent ev, gpointer plugin)
{
  if (ev == G_FILE_MONITOR_EVENT_DELETED || ev == G_FILE_MONITOR_EVENT_MOVED_OUT)
    g_object_set_data_full (plugin, "pm-check", GUINT_TO_POINTER (g_timeout_add (500, gone_check, plugin)), source_gone);
}

/* only after a Cut or Delete from this menu, or a drag: a setup script that rewrites the launcher must not lose the button */
static void
watch (GtkWidget *plugin, const gchar *file)
{
  if (g_object_get_data (G_OBJECT (plugin), "pm-monitor"))
    return;
  gchar *dir = g_path_get_dirname (file);
  GFile *f = g_file_new_for_path (dir);
  GFileMonitor *m = g_file_monitor_directory (f, G_FILE_MONITOR_WATCH_MOVES, NULL, NULL);
  if (m) {
    g_signal_connect_object (m, "changed", G_CALLBACK (dir_changed), plugin, 0);
    g_object_set_data_full (G_OBJECT (plugin), "pm-monitor", m, g_object_unref);
  }
  g_object_unref (f);
  g_free (dir);
}

/* ---- clipboard, in the form Explorer and xfdesktop use */
typedef struct { gchar *uri; gboolean cut; } Clip;

static void
clip_get (GtkClipboard *cb, GtkSelectionData *sd, guint info, gpointer data)
{
  Clip *c = data;
  if (info == 0) {
    gchar *s = g_strdup_printf ("%s\n%s", c->cut ? "cut" : "copy", c->uri);
    gtk_selection_data_set (sd, gtk_selection_data_get_target (sd), 8, (const guchar *) s, strlen (s));
    g_free (s);
  } else {
    gchar *v[] = { c->uri, NULL };
    gtk_selection_data_set_uris (sd, v);
  }
}

static void
clip_clear (GtkClipboard *cb, gpointer data)
{
  g_free (((Clip *) data)->uri);
  g_free (data);
}

static void
to_clipboard (const gchar *file, gboolean cut)
{
  static const GtkTargetEntry t[] = { { "x-special/gnome-copied-files", 0, 0 }, { "text/uri-list", 0, 1 } };
  Clip *c = g_new (Clip, 1);
  c->uri = g_filename_to_uri (file, NULL, NULL);
  c->cut = cut;
  gtk_clipboard_set_with_data (gtk_clipboard_get (GDK_SELECTION_CLIPBOARD), t, 2, clip_get, clip_clear, c);
}

/* ---- Rename: the taskbar has no room for an edit box, so a small dialog asks for the name */
static void
rename_response (GtkDialog *d, gint r, gpointer entry)
{
  const gchar *file = g_object_get_data (G_OBJECT (d), "file");
  if (r == GTK_RESPONSE_OK) {
    gchar *name = g_strstrip (g_strdup (gtk_entry_get_text (GTK_ENTRY (entry)))), *old = launcher_name (file);
    const gchar *msg = NULL;
    if (*name && strpbrk (name, "\\/:*?\"<>|"))
      msg = "A file name cannot contain any of the following characters:\n\\ / : * ? \" < > |";
    else if (*name && strcmp (name, old) && !write_named (file, file, name))
      msg = "Cannot rename this item: Access is denied.";
    g_free (name); g_free (old);
    if (msg) {
      GtkWidget *b = gtk_message_dialog_new (GTK_WINDOW (d), GTK_DIALOG_MODAL, GTK_MESSAGE_ERROR, GTK_BUTTONS_OK, "%s", msg);
      gtk_window_set_title (GTK_WINDOW (b), "Rename");
      g_signal_connect (b, "response", G_CALLBACK (gtk_widget_destroy), NULL);
      gtk_widget_show (b);
      return;
    }
  }
  gtk_widget_destroy (GTK_WIDGET (d));
}

static void
rename_dialog (const gchar *file)
{
  GtkWidget *d = gtk_dialog_new (), *box = gtk_box_new (GTK_ORIENTATION_VERTICAL, 6), *e = gtk_entry_new ();
  GtkWidget *l = gtk_label_new_with_mnemonic ("_New name:");
  gchar *name = launcher_name (file);
  gtk_window_set_title (GTK_WINDOW (d), "Rename");
  gtk_window_set_resizable (GTK_WINDOW (d), FALSE);
  gtk_window_set_skip_taskbar_hint (GTK_WINDOW (d), TRUE);
  gtk_window_set_position (GTK_WINDOW (d), GTK_WIN_POS_CENTER);
  gtk_dialog_add_buttons (GTK_DIALOG (d), "OK", GTK_RESPONSE_OK, "Cancel", GTK_RESPONSE_CANCEL, NULL);
  gtk_dialog_set_default_response (GTK_DIALOG (d), GTK_RESPONSE_OK);
  gtk_label_set_xalign (GTK_LABEL (l), 0);
  gtk_label_set_mnemonic_widget (GTK_LABEL (l), e);
  gtk_entry_set_text (GTK_ENTRY (e), name);
  gtk_entry_set_width_chars (GTK_ENTRY (e), 40);
  gtk_entry_set_activates_default (GTK_ENTRY (e), TRUE);
  gtk_container_set_border_width (GTK_CONTAINER (box), 11);
  gtk_box_pack_start (GTK_BOX (box), l, FALSE, FALSE, 0);
  gtk_box_pack_start (GTK_BOX (box), e, FALSE, FALSE, 0);
  gtk_container_add (GTK_CONTAINER (gtk_dialog_get_content_area (GTK_DIALOG (d))), box);
  g_object_set_data_full (G_OBJECT (d), "file", g_strdup (file), g_free);
  g_signal_connect (d, "response", G_CALLBACK (rename_response), e);
  gtk_widget_show_all (box);
  gtk_widget_realize (d);
  gdk_window_set_functions (gtk_widget_get_window (d), GDK_FUNC_MOVE | GDK_FUNC_CLOSE);
  gtk_widget_grab_focus (e);
  guint32 t = gtk_get_current_event_time ();
  gtk_window_present_with_time (GTK_WINDOW (d), t ? t : gdk_x11_get_server_time (gdk_get_default_root_window ()));
  g_free (name);
}

/* ---- menu */
static void
on_activate (GtkWidget *mi, gpointer act)
{
  Ctx *c = g_object_get_data (G_OBJECT (gtk_widget_get_toplevel (mi)), "pm-ctx");
  gchar *home = NULL;
  if (!c)
    c = g_object_get_data (G_OBJECT (mi), "pm-ctx");
  switch (GPOINTER_TO_INT (act)) {
  case A_OPEN: explorer (home = user_start_menu (), FALSE); break;
  case A_EXPLORE: explorer (home = user_start_menu (), TRUE); break;
  case A_SEARCH: run ("paneless-search", home = user_start_menu ()); break;
  case A_OPEN_ALL: explorer (ALL_USERS, FALSE); break;
  case A_EXPLORE_ALL: explorer (ALL_USERS, TRUE); break;
  case Q_SHOWDESK: {
    GtkWidget *b = c->plugin ? gtk_bin_get_child (GTK_BIN (c->plugin)) : NULL;
    if (GTK_IS_BUTTON (b))
      gtk_button_clicked (GTK_BUTTON (b));
    break;
  }
  case Q_OPEN: {
    GDesktopAppInfo *ai = g_desktop_app_info_new_from_filename (c->file);
    if (ai) {
      launch (G_APP_INFO (ai));
      g_object_unref (ai);
    }
    break;
  }
  case Q_DESKTOP: send_copy (c->file, G_USER_DIRECTORY_DESKTOP, TRUE); break;
  case Q_DOCS: send_copy (c->file, G_USER_DIRECTORY_DOCUMENTS, FALSE); break;
  case Q_MAIL: run ("xdg-email --attach", c->file); break;
  case Q_CUT:
    if (c->plugin)
      watch (c->plugin, c->file);
    to_clipboard (c->file, TRUE);
    break;
  case Q_COPY: to_clipboard (c->file, FALSE); break;
  case Q_DELETE:       /* Explorer asks first (Confirm File Delete), then moves the file to the Recycle Bin */
    if (c->plugin)
      watch (c->plugin, c->file);
    fm_call ("org.xfce.Trash", "MoveToTrash", g_variant_new ("(@asss)", uris (c->file), display_name (), stamp ()));
    break;
  case Q_RENAME: rename_dialog (c->file); break;
  case Q_PROPS: {
    gchar *u = g_filename_to_uri (c->file, NULL, NULL);
    fm_call ("org.xfce.FileManager", "DisplayFileProperties", g_variant_new ("(sss)", u, display_name (), stamp ()));
    g_free (u);
    break;
  }
  }
  g_free (home);
}

static GtkWidget *
item (GtkWidget *menu, const gchar *label, gint act, Ctx *c, gboolean bold, gboolean on)
{
  GtkWidget *mi = gtk_menu_item_new_with_mnemonic (label);
  if (bold) {
    gchar *m = g_strconcat ("<b>", label, "</b>", NULL);
    gtk_label_set_markup_with_mnemonic (GTK_LABEL (gtk_bin_get_child (GTK_BIN (mi))), m);
    g_free (m);
  }
  gtk_widget_set_sensitive (mi, on);
  if (act) {
    g_object_set_data (G_OBJECT (mi), "pm-ctx", c);
    g_signal_connect (mi, "activate", G_CALLBACK (on_activate), GINT_TO_POINTER (act));
  }
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), mi);
  return mi;
}

static void
sep (GtkWidget *menu)
{
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());
}

static gboolean
have (const gchar *prog)
{
  gchar *p = g_find_program_in_path (prog);
  g_free (p);
  return p != NULL;
}

static void
build_start (GtkWidget *m, Ctx *c)
{
  gboolean all = g_file_test (ALL_USERS, G_FILE_TEST_IS_DIR);
  item (m, "_Open", A_OPEN, c, TRUE, TRUE);
  item (m, "E_xplore", A_EXPLORE, c, FALSE, TRUE);
  item (m, "S_earch...", A_SEARCH, c, FALSE, have ("paneless-search"));
  sep (m);
  item (m, "O_pen All Users", A_OPEN_ALL, c, FALSE, all);
  item (m, "E_xplore All Users", A_EXPLORE_ALL, c, FALSE, all);
}

static void
build_shortcut (GtkWidget *m, Ctx *c)
{
  gboolean f = c->file != NULL;
  gboolean w = f && g_access (c->file, W_OK) == 0;
  item (m, "_Open", f ? Q_OPEN : Q_SHOWDESK, c, TRUE, TRUE);
  sep (m);
  GtkWidget *s = item (m, "Se_nd To", 0, NULL, FALSE, f);
  if (f) {
    GtkWidget *sm = gtk_menu_new ();
    item (sm, "Desktop (create shortcut)", Q_DESKTOP, c, FALSE, TRUE);
    item (sm, "Mail Recipient", Q_MAIL, c, FALSE, have ("xdg-email"));
    item (sm, "My Documents", Q_DOCS, c, FALSE, TRUE);
    gtk_menu_item_set_submenu (GTK_MENU_ITEM (s), sm);
  }
  sep (m);
  item (m, "Cu_t", Q_CUT, c, FALSE, w);
  item (m, "_Copy", Q_COPY, c, FALSE, f);
  sep (m);
  item (m, "Create _Shortcut", 0, NULL, FALSE, FALSE);
  item (m, "_Delete", Q_DELETE, c, FALSE, w);
  item (m, "Rena_me", Q_RENAME, c, FALSE, w);
  sep (m);
  item (m, "P_roperties", Q_PROPS, c, FALSE, f);
}

static void
tooltip_back (GtkWidget *menu, GtkWidget *button)
{
  gtk_widget_set_has_tooltip (button, TRUE);
}

static gboolean
destroy_later (gpointer menu)
{
  gtk_widget_destroy (menu);
  return G_SOURCE_REMOVE;
}

static void
done (GtkWidget *menu, gpointer data)
{
  g_idle_add (destroy_later, menu);
}

static gboolean
on_event (GtkWidget *w, GdkEvent *ev, gpointer plugin)
{
  GdkEventButton *b = (GdkEventButton *) ev;
  if (ev->type != GDK_BUTTON_PRESS)
    return FALSE;
  /* the same clicks as the panel's own menu: right button, or Ctrl + left */
  guint mods = b->state & gtk_accelerator_get_default_mod_mask ();
  if (b->button != 3 && !(b->button == 1 && mods == GDK_CONTROL_MASK))
    return FALSE;
  gboolean desk = !strcmp (G_OBJECT_TYPE_NAME (plugin), "XfceShowDesktopPlugin");
  gchar *file = desk ? NULL : launcher_file (plugin);
  if (!desk && !file)
    return FALSE;               /* no file, or a launcher with a list of several: the taskbar menu as before */

  GtkWidget *menu = gtk_menu_new ();
  Ctx *c = g_new0 (Ctx, 1);
  c->plugin = plugin;
  c->file = file;
  g_object_add_weak_pointer (G_OBJECT (plugin), (gpointer *) &c->plugin);
  g_object_set_data_full (G_OBJECT (menu), "pm-ctx", c, ctx_free);
  if (file && g_str_has_suffix (file, "/" START_ID))
    build_start (menu, c);
  else
    build_shortcut (menu, c);
  gtk_widget_show_all (menu);
  if (gtk_widget_get_has_tooltip (w)) {
    gtk_widget_set_has_tooltip (w, FALSE);
    g_signal_connect_object (menu, "deactivate", G_CALLBACK (tooltip_back), w, 0);
  }
  gtk_menu_attach_to_widget (GTK_MENU (menu), plugin, NULL);
  g_signal_connect (menu, "selection-done", G_CALLBACK (done), NULL);
  if (plugin_register_menu)
    plugin_register_menu (plugin, GTK_MENU (menu));
  gtk_menu_popup_at_pointer (GTK_MENU (menu), ev);
  return TRUE;
}

/* dragged away (xfce4-panel patch 2009): the button goes when its file does */
static void
on_drag (GtkWidget *w, GdkDragContext *c, gpointer plugin)
{
  gchar *file = launcher_file (plugin);
  if (file)
    watch (plugin, file);
  g_free (file);
}

static void
hook_child (GtkWidget *w, gpointer plugin)
{
  if (GTK_IS_BUTTON (w) && !g_object_get_data (G_OBJECT (w), "pm-hooked")) {
    g_object_set_data (G_OBJECT (w), "pm-hooked", GINT_TO_POINTER (1));
    g_signal_connect_object (w, "event", G_CALLBACK (on_event), plugin, 0);
    g_signal_connect_object (w, "drag-begin", G_CALLBACK (on_drag), plugin, 0);
  }
  if (GTK_IS_CONTAINER (w) && !GTK_IS_BUTTON (w))
    gtk_container_forall (GTK_CONTAINER (w), hook_child, plugin);
}

static gboolean
realize_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *w = g_value_get_object (pv);
  const gchar *t = G_OBJECT_TYPE_NAME (w);
  if (!strcmp (t, "XfceLauncherPlugin") || !strcmp (t, "XfceShowDesktopPlugin"))
    gtk_container_forall (GTK_CONTAINER (w), hook_child, w);
  return TRUE;
}

G_MODULE_EXPORT void gtk_module_init (gint *argc, gchar ***argv);

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  const gchar *prg = g_get_prgname ();
  if (!prg || strcmp (prg, "xfce4-panel") || g_getenv ("PANELESS_NO_PANELMENUS"))
    return;
  plugin_id = (gpointer) dlsym (RTLD_DEFAULT, "xfce_panel_plugin_get_unique_id");
  plugin_remove = (gpointer) dlsym (RTLD_DEFAULT, "xfce_panel_plugin_remove");
  plugin_register_menu = (gpointer) dlsym (RTLD_DEFAULT, "xfce_panel_plugin_register_menu");
  if (!plugin_id || !plugin_remove)
    return;
  g_type_class_ref (GTK_TYPE_WIDGET);
  g_signal_add_emission_hook (g_signal_lookup ("realize", GTK_TYPE_WIDGET), 0, realize_hook, NULL, NULL);
}
