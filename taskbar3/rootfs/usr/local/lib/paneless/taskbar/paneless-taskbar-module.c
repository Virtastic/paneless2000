/*
 * What Windows 2000's taskbar can do and xfce4-panel cannot, for xfce4-panel 4.20 without a change to its source.
 *
 * A GTK3 module (GTK3_MODULES, /etc/X11/Xsession.d/69paneless-taskbar); it returns at once in every program but xfce4-panel.
 *
 *  Taskbar buttons   Ctrl+click picks several; the right-click menu then works on all of them (explorer.exe menu 209).
 *                    Something dragged that rests on a button brings its window up; letting go there says why that does
 *                    nothing (explorer.exe string 711).  The tooltip comes only when the text is cut off.  A button cannot
 *                    be dragged to another place.
 *  Start button      Something dragged that rests on it opens the Start menu, let go on it makes a shortcut at its top.
 *  Taskbar           Its empty part can be dragged to another edge of the screen, its inner edge makes it higher.
 *  Taskbar menu      The Toolbars submenu works; on the handle or title of a toolbar the toolbar's own commands come first
 *                    (browselc.dll menus 258, 256, 257).
 *
 * The toolbars themselves (Desktop, Links, Address, any folder) are the panel plugin in paneless-toolbar.c.
 * Turned off by PANELESS_NO_TASKBAR.
 */
#include <dlfcn.h>
#include <string.h>
#include <gdk/gdkx.h>
#include <gtk/gtk.h>
#include <X11/Xatom.h>
#include "paneless-toolbar.h"
#include "paneless-policy.h"

#define TASKBAR "paneless-taskbar"

static void (*plugin_set_small) (gpointer plugin, gboolean small);
static gpointer (*channel_get) (const gchar *name);
static gboolean (*set_string) (gpointer channel, const gchar *prop, const gchar *value);
static gboolean (*set_uint) (gpointer channel, const gchar *prop, guint32 value);
static guint32 (*get_uint) (gpointer channel, const gchar *prop, guint32 def);

enum { BOTTOM, TOP, LEFT, RIGHT };
static GtkWidget *panel, *start;       /* the taskbar window; the Start button */
static GSList *picked;                 /* taskbar buttons chosen with Ctrl+click */
static int edge = BOTTOM;

/* ---- helpers */
static gboolean
is (gpointer w, const gchar *type)
{
  return w && !strcmp (G_OBJECT_TYPE_NAME (w), type);
}

static void
run (const gchar *const *argv)
{
  g_spawn_async (NULL, (gchar **) argv, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, NULL);
}

static void
verb (GtkWidget *mi, gpointer v)
{
  gchar **a = g_strsplit (v, "|", -1), *args[8] = { TASKBAR };
  for (gint i = 0; a[i] && i < 6; i++)
    args[i + 1] = a[i];
  run ((const gchar *const *) args);
  g_strfreev (a);
}

static guint32
now (void)
{
  return gdk_x11_get_server_time (gdk_get_default_root_window ());
}

static void
start_action (const gchar *name, GVariant *param)
{
  GDBusConnection *bus = g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  GVariantBuilder b, d;
  if (!bus)
    return;
  g_variant_builder_init (&b, G_VARIANT_TYPE ("av"));
  if (param)
    g_variant_builder_add (&b, "v", param);
  g_variant_builder_init (&d, G_VARIANT_TYPE ("a{sv}"));
  g_dbus_connection_call (bus, "org.paneless.StartMenu", "/org/paneless/StartMenu", "org.gtk.Actions", "Activate",
                          g_variant_new ("(sava{sv})", name, &b, &d), NULL, G_DBUS_CALL_FLAGS_NO_AUTO_START, 3000, NULL, NULL, NULL);
  g_object_unref (bus);
}

static guint
buttons_down (void)
{
  GdkModifierType m = 0;
  GdkWindow *root = gdk_get_default_root_window ();
  gdk_window_get_device_position (root, gdk_seat_get_pointer (gdk_display_get_default_seat (gdk_display_get_default ())), NULL, NULL, &m);
  return m & (GDK_BUTTON1_MASK | GDK_BUTTON2_MASK | GDK_BUTTON3_MASK);
}

static gboolean
pointer_over (GtkWidget *w)
{
  gint x, y;
  if (!gtk_widget_get_window (w))
    return FALSE;
  gdk_window_get_device_position (gtk_widget_get_window (w), gdk_seat_get_pointer (gdk_display_get_default_seat (gdk_display_get_default ())), &x, &y, NULL);
  GtkAllocation a;
  gtk_widget_get_allocation (w, &a);
  if (!gtk_widget_get_has_window (w)) {
    x -= a.x; y -= a.y;
  }
  return x >= 0 && y >= 0 && x < a.width && y < a.height;
}

/* the window of a taskbar button: what the button gives away when it is dragged (GtkSelectionData is not public) */
typedef struct { GdkAtom selection, target, type; gint format; guchar *data; gint length; GdkDisplay *display; } Sel;

static gulong
window_of (GtkWidget *button)
{
  Sel s = { 0 };
  gulong id = 0;
  s.target = gdk_atom_intern_static_string ("application/x-wnck-window-id");
  s.display = gdk_display_get_default ();
  g_signal_emit_by_name (button, "drag-data-get", NULL, &s, 0, 0);
  if (s.data && s.length == sizeof id)
    memcpy (&id, s.data, sizeof id);
  g_free (s.data);
  return id;
}

/* ---- several taskbar buttons at once */
static void
show_picked (GtkWidget *b, gboolean on)
{
  if (on || gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (b)))
    gtk_widget_set_state_flags (b, GTK_STATE_FLAG_CHECKED, FALSE);
  else
    gtk_widget_unset_state_flags (b, GTK_STATE_FLAG_CHECKED);
}

static void
unpick (gpointer data, GObject *gone)
{
  picked = g_slist_remove (picked, gone);
}

static void
pick (GtkWidget *b, gboolean on)
{
  gboolean was = g_slist_find (picked, b) != NULL;
  if (on && !was) {
    picked = g_slist_append (picked, b);
    g_object_weak_ref (G_OBJECT (b), unpick, NULL);
  } else if (!on && was) {
    picked = g_slist_remove (picked, b);
    g_object_weak_unref (G_OBJECT (b), unpick, NULL);
  }
  show_picked (b, on);
}

static void
pick_none (void)
{
  while (picked)
    pick (picked->data, FALSE);
}

static void
picked_do (GtkWidget *mi, gpointer v)
{
  GPtrArray *a = g_ptr_array_new_with_free_func (g_free);
  g_ptr_array_add (a, g_strdup (TASKBAR));
  g_ptr_array_add (a, g_strdup (v));
  for (GSList *l = picked; l; l = l->next)
    g_ptr_array_add (a, g_strdup_printf ("0x%lx", window_of (l->data)));
  g_ptr_array_add (a, NULL);
  run ((const gchar *const *) a->pdata);
  g_ptr_array_free (a, TRUE);
  pick_none ();
}

static GtkWidget *
item (GtkWidget *menu, const gchar *label, GCallback cb, gpointer data, gboolean on)
{
  GtkWidget *mi = gtk_menu_item_new_with_mnemonic (label);
  gtk_widget_set_sensitive (mi, on);
  if (cb)
    g_signal_connect (mi, "activate", cb, data);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), mi);
  return mi;
}

static void
sep (GtkWidget *menu)
{
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());
}

static gboolean
destroy_later (gpointer w)
{
  gtk_widget_destroy (w);
  return G_SOURCE_REMOVE;
}

static void
menu_done (GtkWidget *menu, gpointer data)
{
  g_idle_add (destroy_later, menu);
}

static void
picked_menu (GtkWidget *b, GdkEvent *ev)
{
  GtkWidget *m = gtk_menu_new ();
  item (m, "C_ascade", G_CALLBACK (picked_do), "cascade", TRUE);
  item (m, "Tile _Horizontally", G_CALLBACK (picked_do), "tileh", TRUE);
  item (m, "Tile _Vertically", G_CALLBACK (picked_do), "tilev", TRUE);
  sep (m);
  item (m, "_Restore", G_CALLBACK (picked_do), "restore", TRUE);
  item (m, "Mi_nimize", G_CALLBACK (picked_do), "minimizethese", TRUE);
  item (m, "Ma_ximize", NULL, NULL, FALSE);         /* grey in Windows 2000 as well */
  sep (m);
  item (m, "_Close", G_CALLBACK (picked_do), "closethese", TRUE);
  gtk_widget_show_all (m);
  gtk_menu_attach_to_widget (GTK_MENU (m), b, NULL);
  g_signal_connect (m, "selection-done", G_CALLBACK (menu_done), NULL);
  gtk_menu_popup_at_pointer (GTK_MENU (m), ev);
}

static gboolean
task_event (GtkWidget *b, GdkEvent *ev, gpointer data)
{
  static gboolean eat;                 /* the release that belongs to a press we took */
  GdkEventButton *e = (GdkEventButton *) ev;
  if (ev->type == GDK_BUTTON_RELEASE && eat) {
    eat = FALSE;
    return TRUE;
  }
  if (ev->type != GDK_BUTTON_PRESS)
    return FALSE;
  guint mods = e->state & gtk_accelerator_get_default_mod_mask ();
  if (e->button == 1 && mods == GDK_CONTROL_MASK) {
    if (!picked) {                     /* the window in front was the first one chosen */
      GList *l = gtk_container_get_children (GTK_CONTAINER (gtk_widget_get_parent (b)));
      for (GList *i = l; i; i = i->next)
        if (i->data != b && GTK_IS_TOGGLE_BUTTON (i->data) && gtk_widget_get_visible (i->data)
            && g_object_get_data (i->data, "mt-task") && gtk_toggle_button_get_active (i->data))
          pick (i->data, TRUE);
      g_list_free (l);
      pick (b, TRUE);
    } else
      pick (b, !g_slist_find (picked, b));
    return eat = TRUE;
  }
  if (e->button == 3 && g_slist_find (picked, b) && picked->next) {
    picked_menu (b, ev);
    return eat = TRUE;
  }
  pick_none ();
  return FALSE;
}

static void
task_toggled (GtkWidget *b, gpointer data)
{
  if (picked && gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (b)))
    pick_none ();                      /* another window came to the front */
}

/* ---- something is dragged over a taskbar button */
static guint raise_timer;
static GtkWidget *raise_button;

static void
raise_stop (void)
{
  if (raise_timer)
    g_source_remove (raise_timer);
  raise_timer = 0;
}

static gboolean
raise_now (gpointer data)
{
  raise_timer = 0;
  gulong id = raise_button && buttons_down () ? window_of (raise_button) : 0;
  Display *d = GDK_DISPLAY_XDISPLAY (gdk_display_get_default ());
  if (id) {
    XEvent e = { 0 };                  /* as a pager: the source of the drag has the focus and keeps the pointer */
    e.xclient.type = ClientMessage;
    e.xclient.window = id;
    e.xclient.message_type = XInternAtom (d, "_NET_ACTIVE_WINDOW", False);
    e.xclient.format = 32;
    e.xclient.data.l[0] = 2;
    e.xclient.data.l[1] = now ();
    XSendEvent (d, DefaultRootWindow (d), False, SubstructureRedirectMask | SubstructureNotifyMask, &e);
    XFlush (d);
  }
  return G_SOURCE_REMOVE;
}

static void
raise_over (GtkWidget *b)
{
  if (raise_button == b)
    return;
  raise_stop ();
  raise_button = b;
  if (b && !gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (b)))
    raise_timer = g_timeout_add (500, raise_now, NULL);
}

/* The last step of a drag can get lost: the program it comes from sends none while it waits for our answer. So look ourselves. */
static guint look_timer;
static gint look_away;

static gboolean
look_under (gpointer list)
{
  GtkWidget *hit = NULL;
  if (buttons_down ()) {
    GList *l = gtk_container_get_children (GTK_CONTAINER (list));
    for (GList *i = l; i && !hit; i = i->next)
      if (g_object_get_data (i->data, "mt-task") && gtk_widget_get_mapped (i->data) && pointer_over (i->data))
        hit = i->data;
    g_list_free (l);
    raise_over (hit);
    look_away = hit ? 0 : look_away + 1;
    if (look_away < 10)
      return G_SOURCE_CONTINUE;
  }
  look_timer = 0;
  g_object_unref (list);
  return G_SOURCE_REMOVE;
}

static gboolean
task_drag_motion (GtkWidget *b, GdkDragContext *c, gint x, gint y, guint t, gpointer data)
{
  raise_over (b);
  look_away = 0;
  if (!look_timer)
    look_timer = g_timeout_add (100, look_under, g_object_ref (gtk_widget_get_parent (b)));
  gdk_drag_status (c, 0, t);
  return TRUE;
}

static gboolean
task_dropped (gpointer b)
{
  if (GTK_IS_WIDGET (b) && !buttons_down () && pointer_over (b)) {
    GtkWidget *d = gtk_message_dialog_new (NULL, 0, GTK_MESSAGE_INFO, GTK_BUTTONS_OK, "%s",
      "You cannot drag an item onto a button on the taskbar.\n\nHowever, if you do this without releasing the mouse button, "
      "the window will open and you can then drag the item into the window.");
    gtk_window_set_title (GTK_WINDOW (d), "Taskbar");
    gtk_window_set_position (GTK_WINDOW (d), GTK_WIN_POS_CENTER);
    g_signal_connect (d, "response", G_CALLBACK (gtk_widget_destroy), NULL);
    gtk_window_present_with_time (GTK_WINDOW (d), now ());
  }
  g_object_unref (b);
  return G_SOURCE_REMOVE;
}

static void
task_drag_leave (GtkWidget *b, GdkDragContext *c, guint t, gpointer data)
{
  if (raise_button == b) {             /* GTK reports the new button first, then that the old one was left */
    raise_stop ();
    raise_button = NULL;
  }
  g_timeout_add (60, task_dropped, g_object_ref (b));       /* let go here? nothing else tells: we refuse the drop */
}

/* ---- tooltips of taskbar buttons */
static void
find_label (GtkWidget *w, gpointer out)
{
  if (GTK_IS_LABEL (w))
    *(GtkWidget **) out = w;
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), find_label, out);
}

static gboolean
task_tooltip (GtkWidget *b, gint x, gint y, gboolean kb, GtkTooltip *tip, gpointer data)
{
  GtkWidget *l = NULL;
  find_label (b, &l);
  if (l && !pango_layout_is_ellipsized (gtk_label_get_layout (GTK_LABEL (l))))
    g_signal_stop_emission_by_name (b, "query-tooltip");
  return FALSE;
}

static void
hook_task (GtkWidget *b)
{
  static const GtkTargetEntry t[] = { { "text/uri-list", 0, 0 } };
  if (g_object_get_data (G_OBJECT (b), "mt-task"))
    return;
  g_object_set_data (G_OBJECT (b), "mt-task", GINT_TO_POINTER (1));
  /* the panel's own answer (it activates with an old time, which the window manager refuses, or minimizes the window in front) */
  g_signal_handlers_disconnect_matched (b, G_SIGNAL_MATCH_ID, g_signal_lookup ("drag-motion", GTK_TYPE_WIDGET), 0, NULL, NULL, NULL);
  gtk_drag_source_unset (b);
  gtk_drag_dest_set (b, 0, t, 1, GDK_ACTION_COPY | GDK_ACTION_MOVE | GDK_ACTION_LINK);
  g_signal_connect (b, "event", G_CALLBACK (task_event), NULL);
  g_signal_connect (b, "toggled", G_CALLBACK (task_toggled), NULL);
  g_signal_connect (b, "drag-motion", G_CALLBACK (task_drag_motion), NULL);
  g_signal_connect (b, "drag-leave", G_CALLBACK (task_drag_leave), NULL);
  g_signal_connect (b, "query-tooltip", G_CALLBACK (task_tooltip), NULL);
}

/* ---- something is dragged over the Start button */
static guint start_timer;

static gboolean
start_open (gpointer data)
{
  start_timer = 0;
  start_action ("drag-open", NULL);
  return G_SOURCE_REMOVE;
}

static gboolean
start_drag_motion (GtkWidget *b, GdkDragContext *c, gint x, gint y, guint t, gpointer data)
{
  static gint64 last;
  gint64 n = g_get_monotonic_time ();
  GdkDragAction a = gdk_drag_context_get_actions (c);
  if (!start_timer && n - last > 700000)
    start_timer = g_timeout_add (500, start_open, NULL);
  last = n;
  gdk_drag_status (c, a & GDK_ACTION_LINK ? GDK_ACTION_LINK : a & GDK_ACTION_COPY ? GDK_ACTION_COPY : GDK_ACTION_MOVE, t);
  return TRUE;
}

static void
start_drag_leave (GtkWidget *b, GdkDragContext *c, guint t, gpointer data)
{
  if (start_timer)
    g_source_remove (start_timer);
  start_timer = 0;
}

static gboolean
start_drag_drop (GtkWidget *b, GdkDragContext *c, gint x, gint y, guint t, gpointer data)
{
  gtk_drag_get_data (b, c, gdk_atom_intern_static_string ("text/uri-list"), t);
  g_signal_stop_emission_by_name (b, "drag-drop");
  return TRUE;
}

static void
start_drag_data (GtkWidget *b, GdkDragContext *c, gint x, gint y, GtkSelectionData *d, guint info, guint t, gpointer data)
{
  gchar **u = gtk_selection_data_get_uris (d);
  g_signal_stop_emission_by_name (b, "drag-data-received");
  if (u && *u)
    start_action ("drop", g_variant_new_strv ((const gchar *const *) u, -1));
  gtk_drag_finish (c, u && *u, FALSE, t);
  g_strfreev (u);
}

/* where the Start button is: the Start menu opens next to it */
static void
tell_start (void)
{
  static gchar *old;
  gint x, y;
  if (!start || !gtk_widget_get_realized (start))
    return;
  GtkAllocation a;
  gtk_widget_get_allocation (start, &a);
  gdk_window_get_origin (gtk_widget_get_window (start), &x, &y);
  gchar *s = g_strdup_printf ("%d %d %d %d %d\n", x + a.x, y + a.y, a.width, a.height, edge);
  if (g_strcmp0 (s, old)) {
    gchar *p = g_build_filename (g_get_user_runtime_dir (), "paneless-start-button", NULL);
    g_file_set_contents (p, s, -1, NULL);
    g_free (p);
    g_free (old);
    old = s;
  } else
    g_free (s);
}

static void panel_edge (void);

/* the panel moves its window a moment after this, without telling (Auto hide): look again until it stands still */
static gint looks;

static gboolean
tell_again (gpointer data)
{
  tell_start ();
  return --looks > 0;
}

static void
tell_soon (void)
{
  if (looks <= 0)
    g_timeout_add (25, tell_again, NULL);
  looks = 16;
}

static void
start_allocated (GtkWidget *b, GdkRectangle *r, gpointer data)
{
  tell_start ();
  tell_soon ();
}

static gboolean
place_later (gpointer data)
{
  if (panel)
    panel_edge ();
  return G_SOURCE_REMOVE;
}

/* "Always on top" off: the taskbar is a window like the others. They cover it; a click on it or the Start menu brings it to
 * the front, the next window that becomes active covers it again. */
static void
taskbar_front (gboolean front)
{
  gboolean top = TRUE;
  if (!panel)
    return;
  g_object_get (panel, "enable-struts", &top, NULL);
  gtk_window_set_keep_below (GTK_WINDOW (panel), !top && !front);
}

static gboolean
pressed (GSignalInvocationHint *h, guint n, const GValue *v, gpointer data)
{
  GtkWidget *w = g_value_get_object (v);
  if (panel && GTK_IS_WIDGET (w) && gtk_widget_get_toplevel (w) == panel)
    taskbar_front (TRUE);
  return TRUE;
}

static void
on_top_changed (GObject *o, GParamSpec *p, gpointer data)
{
  taskbar_front (FALSE);
}

static GdkFilterReturn
root_event (GdkXEvent *xev, GdkEvent *ev, gpointer data)
{
  static Atom active;
  static Window last;
  XPropertyEvent *e = &((XEvent *) xev)->xproperty;
  if (e->type != PropertyNotify || !panel)
    return GDK_FILTER_CONTINUE;
  if (!active)
    active = XInternAtom (e->display, "_NET_ACTIVE_WINDOW", False);
  if (e->atom == active) {
    Atom t;
    int f;
    unsigned long n = 0, more;
    unsigned char *v = NULL;
    if (XGetWindowProperty (e->display, e->window, active, 0, 1, False, XA_WINDOW, &t, &f, &n, &more, &v) == Success && v && n == 1) {
      Window w = *(Window *) v;
      if (w && w != last && w != GDK_WINDOW_XID (gtk_widget_get_window (panel)))
        taskbar_front (FALSE);
      last = w;
    }
    if (v)
      XFree (v);
  }
  return GDK_FILTER_CONTINUE;
}

/* Auto hide: the taskbar comes up with the Start menu (Ctrl+Esc, Windows key) and stays until the menu closes */
static void
hold_taskbar (gboolean on)
{
  static gboolean held;
  static GtkWidget *plugin;
  void (*block) (GtkWidget *, gboolean) = dlsym (RTLD_DEFAULT, "xfce_panel_plugin_block_autohide");
  if (on == held || !block)
    return;
  if (on) {
    for (plugin = start; plugin && !is (plugin, "XfceLauncherPlugin"); plugin = gtk_widget_get_parent (plugin));
    if (!plugin)
      return;
    g_object_add_weak_pointer (G_OBJECT (plugin), (gpointer *) &plugin);
  }
  held = on;
  if (on) {
    taskbar_front (TRUE);
    pick_none ();
  }
  if (plugin) {
    block (plugin, on);
    if (!on)
      g_object_remove_weak_pointer (G_OBJECT (plugin), (gpointer *) &plugin);
  }
}

static void
start_menu_said (GDBusConnection *c, const gchar *sender, const gchar *path, const gchar *iface, const gchar *sig, GVariant *v, gpointer data)
{
  gboolean on = FALSE;
  if (g_variant_is_of_type (v, G_VARIANT_TYPE ("(b)")))
    g_variant_get (v, "(b)", &on);
  hold_taskbar (on);
}

static void
start_menu_gone (GDBusConnection *c, const gchar *name, gpointer data)
{
  hold_taskbar (FALSE);
}

static void
hook_start (GtkWidget *b)
{
  static const GtkTargetEntry t[] = { { "text/uri-list", 0, 0 } };
  if (start == b)
    return;
  start = b;
  g_object_add_weak_pointer (G_OBJECT (b), (gpointer *) &start);
  g_signal_handlers_disconnect_matched (b, G_SIGNAL_MATCH_ID, g_signal_lookup ("drag-motion", GTK_TYPE_WIDGET), 0, NULL, NULL, NULL);
  g_signal_handlers_disconnect_matched (b, G_SIGNAL_MATCH_ID, g_signal_lookup ("drag-drop", GTK_TYPE_WIDGET), 0, NULL, NULL, NULL);
  g_signal_handlers_disconnect_matched (b, G_SIGNAL_MATCH_ID, g_signal_lookup ("drag-data-received", GTK_TYPE_WIDGET), 0, NULL, NULL, NULL);
  gtk_drag_dest_set (b, 0, t, 1, GDK_ACTION_COPY | GDK_ACTION_MOVE | GDK_ACTION_LINK);
  g_signal_connect (b, "drag-motion", G_CALLBACK (start_drag_motion), NULL);
  g_signal_connect (b, "drag-leave", G_CALLBACK (start_drag_leave), NULL);
  g_signal_connect (b, "drag-drop", G_CALLBACK (start_drag_drop), NULL);
  g_signal_connect (b, "drag-data-received", G_CALLBACK (start_drag_data), NULL);
  g_signal_connect_after (b, "size-allocate", G_CALLBACK (start_allocated), NULL);
  g_timeout_add (300, place_later, NULL);
  static gboolean told;
  GDBusConnection *bus = told ? NULL : g_bus_get_sync (G_BUS_TYPE_SESSION, NULL, NULL);
  if (bus) {
    told = TRUE;
    g_dbus_connection_signal_subscribe (bus, "org.paneless.StartMenu", "org.paneless.StartMenu", "Shown", "/org/paneless/StartMenu",
                                        NULL, G_DBUS_SIGNAL_FLAGS_NONE, start_menu_said, NULL, NULL);
    g_bus_watch_name_on_connection (bus, "org.paneless.StartMenu", G_BUS_NAME_WATCHER_FLAGS_NONE, NULL, start_menu_gone, NULL, NULL);
    g_object_unref (bus);
  }
}

/* ---- the taskbar itself: other edge, other height */
static enum { NOTHING, MOVE, SIZE } drag_kind;
static gint drag_x, drag_y;
static gboolean drag_on;

static void
panel_edge (void)                       /* which edge it lies on, from its own shape and place */
{
  GdkRectangle g;
  gint x, y, w = gtk_widget_get_allocated_width (panel), h = gtk_widget_get_allocated_height (panel);
  GdkWindow *win = gtk_widget_get_window (panel);
  if (!win)
    return;
  gdk_window_get_origin (win, &x, &y);
  gdk_monitor_get_geometry (gdk_display_get_monitor_at_window (gtk_widget_get_display (panel), win), &g);
  if (w >= h)
    edge = y + h / 2 < g.y + g.height / 2 ? TOP : BOTTOM;
  else
    edge = x + w / 2 < g.x + g.width / 2 ? LEFT : RIGHT;
  GtkStyleContext *sc = gtk_widget_get_style_context (panel);
  if (edge >= LEFT)
    gtk_style_context_add_class (sc, "paneless-vertical");
  else
    gtk_style_context_remove_class (sc, "paneless-vertical");
  tell_start ();
}

/* on a taskbar of several rows the Start button and Quick Launch stay in the first one (the panel would stack them) */
static GSList *pieces;
static gint rows_now = 1;

static gboolean
place_pieces (gpointer data)
{
  gint row = get_uint (channel_get ("xfce4-panel"), "/panels/panel-1/size", 27);
  gboolean tall = rows_now > 1 && edge < LEFT;
  for (GSList *l = pieces; l; l = l->next) {
    GtkWidget *c = gtk_bin_get_child (GTK_BIN (l->data));
    if (edge < LEFT || !start || !gtk_widget_is_ancestor (start, l->data))
      plugin_set_small (l->data, !tall);      /* upright the Start button has the whole width: the launcher's own choice */
    if (c) {
      gtk_widget_set_valign (c, tall ? GTK_ALIGN_START : GTK_ALIGN_FILL);
      gtk_widget_set_size_request (c, -1, tall ? row : -1);
    }
  }
  return G_SOURCE_REMOVE;
}

static void
piece_gone (gpointer data, GObject *w)
{
  pieces = g_slist_remove (pieces, w);
}

/* the edge towards the desktop: a window of 3 pixels without contents lies over the plugins there */
static GdkWindow *rim;
static gint rim_edge = -1;

static void
place_rim (void)
{
  gint w = gtk_widget_get_allocated_width (panel), h = gtk_widget_get_allocated_height (panel);
  GdkWindow *win = gtk_widget_get_window (panel);
  if (!win)
    return;
  if (!rim) {
    GdkWindowAttr a = { 0 };
    a.window_type = GDK_WINDOW_CHILD;
    a.wclass = GDK_INPUT_ONLY;
    a.width = a.height = 3;
    a.event_mask = GDK_BUTTON_PRESS_MASK | GDK_BUTTON_RELEASE_MASK | GDK_POINTER_MOTION_MASK;
    rim = gdk_window_new (win, &a, 0);
    gtk_widget_register_window (panel, rim);
  }
  if (edge != rim_edge) {
    GdkCursor *c = gdk_cursor_new_from_name (gtk_widget_get_display (panel), edge >= LEFT ? "ew-resize" : "ns-resize");
    gdk_window_set_cursor (rim, c);
    g_clear_object (&c);
    rim_edge = edge;
  }
  gdk_window_move_resize (rim, edge == RIGHT || edge < LEFT ? 0 : w - 3, edge == TOP ? h - 3 : 0, edge >= LEFT ? 3 : w, edge >= LEFT ? h : 3);
  gdk_window_show (rim);
  gdk_window_raise (rim);
}

static void
panel_unrealized (GtkWidget *w, gpointer data)
{
  if (rim) {
    gtk_widget_unregister_window (w, rim);
    gdk_window_destroy (rim);
  }
  rim = NULL;
  rim_edge = -1;
}

static void
dock (gint to)
{
  static const gchar *const pos[] = { "p=8;x=0;y=0", "p=11;x=0;y=0", "p=5;x=0;y=0", "p=1;x=0;y=0" };
  gpointer c = channel_get ("xfce4-panel");
  guint rows = get_uint (c, "/panels/panel-1/nrows", 1);
  if (to == edge)
    return;
  gboolean was = edge >= LEFT, is_v = to >= LEFT;
  edge = to;
  set_string (c, "/panels/panel-1/position", pos[to]);
  if (was != is_v) {
    set_uint (c, "/panels/panel-1/mode", is_v ? 2 : 0);
    /* upright it is as wide as a small taskbar button with text; flat it gets its old height back */
    static guint flat = 1;
    if (is_v)
      flat = rows;
    set_uint (c, "/panels/panel-1/nrows", is_v ? 3 : flat);
  }
}

static gboolean
panel_press (GtkWidget *w, GdkEventButton *e, gpointer data)
{
  if (e->button != 1 || e->type != GDK_BUTTON_PRESS || e->state & gtk_accelerator_get_default_mod_mask ())
    return FALSE;
  pick_none ();
  drag_kind = e->window == rim ? SIZE : MOVE;
  drag_x = e->x_root;
  drag_y = e->y_root;
  drag_on = FALSE;
  GdkCursor *cur = drag_kind == SIZE ? gdk_cursor_new_from_name (gtk_widget_get_display (w), edge >= LEFT ? "ew-resize" : "ns-resize") : NULL;
  if (gdk_seat_grab (gdk_event_get_seat ((GdkEvent *) e), gtk_widget_get_window (w), GDK_SEAT_CAPABILITY_ALL_POINTING, FALSE, cur,
                     (GdkEvent *) e, NULL, NULL) != GDK_GRAB_SUCCESS)
    drag_kind = NOTHING;
  g_clear_object (&cur);
  return TRUE;
}

static gboolean
panel_motion (GtkWidget *w, GdkEventMotion *e, gpointer data)
{
  if (drag_kind == NOTHING)
    return FALSE;
  gint x = e->x_root, y = e->y_root;
  if (!drag_on && ABS (x - drag_x) < 5 && ABS (y - drag_y) < 5)
    return TRUE;
  drag_on = TRUE;
  GdkRectangle g;
  gdk_monitor_get_geometry (gdk_display_get_monitor_at_window (gtk_widget_get_display (w), gtk_widget_get_window (w)), &g);
  if (drag_kind == MOVE) {
    /* the nearest edge, measured in parts of the screen */
    gdouble d[4] = { (gdouble) (g.y + g.height - y) / g.height, (gdouble) (y - g.y) / g.height,
                     (gdouble) (x - g.x) / g.width, (gdouble) (g.x + g.width - x) / g.width };
    int to = 0;
    for (int i = 1; i < 4; i++)
      if (d[i] < d[to])
        to = i;
    dock (to);
  } else {
    gpointer c = channel_get ("xfce4-panel");
    guint size = get_uint (c, "/panels/panel-1/size", 27), rows = get_uint (c, "/panels/panel-1/nrows", 1);
    gint thick = edge == BOTTOM ? g.y + g.height - y : edge == TOP ? y - g.y : edge == LEFT ? x - g.x : g.x + g.width - x;
    gint most = (edge >= LEFT ? g.width : g.height) / 2 / size;         /* half of the screen */
    guint want = CLAMP ((thick + (gint) size / 2) / (gint) size, 1, MIN (most, 6));
    if (edge >= LEFT)
      want = MAX (want, 2);
    if (want != rows)
      set_uint (c, "/panels/panel-1/nrows", want);
  }
  return TRUE;
}

static gboolean
panel_release (GtkWidget *w, GdkEventButton *e, gpointer data)
{
  if (drag_kind == NOTHING || e->button != 1)
    return FALSE;
  drag_kind = NOTHING;
  gdk_seat_ungrab (gdk_event_get_seat ((GdkEvent *) e));
  return TRUE;
}

static void
panel_allocated (GtkWidget *w, GdkRectangle *r, gpointer data)
{
  tell_soon ();
  static gint done = 0;
  panel_edge ();
  place_rim ();
  rows_now = get_uint (channel_get ("xfce4-panel"), "/panels/panel-1/nrows", 1);
  if (done != rows_now * 2 + (edge >= LEFT)) {
    done = rows_now * 2 + (edge >= LEFT);
    if (plugin_set_small)
      g_idle_add (place_pieces, NULL);
  }
}

static gboolean
panel_configured (GtkWidget *w, GdkEvent *e, gpointer data)
{
  panel_edge ();
  tell_soon ();
  return FALSE;
}

/* "Disable context menus for the taskbar" (gpedit.msc): the right button goes nowhere, not on the Start button, a window's button or the clock */
static void
right_press (GtkGesture *g, gint n, gdouble x, gdouble y, gpointer data)
{
  gtk_gesture_set_state (g, paneless_policy_on ("NoTrayContextMenu") ? GTK_EVENT_SEQUENCE_CLAIMED : GTK_EVENT_SEQUENCE_DENIED);
}

static void
hook_panel (GtkWidget *w)
{
  if (panel)
    return;
  panel = w;
  g_object_add_weak_pointer (G_OBJECT (w), (gpointer *) &panel);
  gtk_widget_add_events (w, GDK_POINTER_MOTION_MASK | GDK_BUTTON_MOTION_MASK | GDK_BUTTON_RELEASE_MASK);
  GtkGesture *right = gtk_gesture_multi_press_new (w);         /* lives as long as the taskbar */
  gtk_gesture_single_set_button (GTK_GESTURE_SINGLE (right), 3);
  gtk_event_controller_set_propagation_phase (GTK_EVENT_CONTROLLER (right), GTK_PHASE_CAPTURE);
  g_signal_connect (right, "pressed", G_CALLBACK (right_press), NULL);
  g_signal_connect (w, "button-press-event", G_CALLBACK (panel_press), NULL);
  g_signal_connect (w, "motion-notify-event", G_CALLBACK (panel_motion), NULL);
  g_signal_connect (w, "button-release-event", G_CALLBACK (panel_release), NULL);
  g_signal_connect_after (w, "size-allocate", G_CALLBACK (panel_allocated), NULL);
  g_signal_connect (w, "unrealize", G_CALLBACK (panel_unrealized), NULL);
  g_signal_connect_after (w, "configure-event", G_CALLBACK (panel_configured), NULL);
  GdkWindow *root = gdk_get_default_root_window ();
  gdk_window_set_events (root, gdk_window_get_events (root) | GDK_PROPERTY_CHANGE_MASK);
  gdk_window_add_filter (root, root_event, NULL);
  g_signal_connect (w, "notify::enable-struts", G_CALLBACK (on_top_changed), NULL);
  g_signal_connect (w, "realize", G_CALLBACK (on_top_changed), NULL);
  taskbar_front (FALSE);
}

/* ---- the taskbar menu */
static GtkWidget *
menu_item_named (GtkWidget *menu, const gchar *label)
{
  GtkWidget *r = NULL;
  GList *l = gtk_container_get_children (GTK_CONTAINER (menu));
  for (GList *i = l; i && !r; i = i->next)
    if (GTK_IS_MENU_ITEM (i->data) && !g_strcmp0 (gtk_menu_item_get_label (i->data), label))
      r = i->data;
  g_list_free (l);
  return r;
}

static GtkWidget *
insert (GtkWidget *menu, const gchar *label, gint *at, gint kind, gboolean on, gboolean active)     /* kind: 0 plain, 1 tick, 2 dot */
{
  GtkWidget *mi = kind ? gtk_check_menu_item_new_with_mnemonic (label) : gtk_menu_item_new_with_mnemonic (label);
  if (kind) {
    gtk_check_menu_item_set_draw_as_radio (GTK_CHECK_MENU_ITEM (mi), kind == 2);
    gtk_check_menu_item_set_active (GTK_CHECK_MENU_ITEM (mi), active);
  }
  gtk_widget_set_sensitive (mi, on);
  gtk_menu_shell_insert (GTK_MENU_SHELL (menu), mi, (*at)++);
  return mi;
}

/* a toolbar of ours: the plugin gives its command function */
static void
tool_do (GtkWidget *mi, gpointer v)
{
  GtkWidget *p = g_object_get_data (G_OBJECT (mi), "mt-plugin");
  ToolbarDo f = p ? g_object_get_data (G_OBJECT (p), "mt-do") : NULL;
  if (f)
    f (p, v);
}

static void
tool_item (GtkWidget *mi, GtkWidget *plugin, const gchar *v)
{
  g_object_set_data (G_OBJECT (mi), "mt-plugin", plugin);
  g_signal_connect (mi, "activate", G_CALLBACK (tool_do), (gpointer) v);
}

static void
close_answer (GtkDialog *d, gint r, gpointer v)
{
  if (r == GTK_RESPONSE_OK)
    verb (NULL, v);
  gtk_widget_destroy (GTK_WIDGET (d));
}

/* browselc.dll 12288, 12290, 12291 */
static void
ask_close (GtkWidget *mi, gpointer v)
{
  const gchar *name = g_object_get_data (G_OBJECT (mi), "mt-name");
  GtkWidget *d = gtk_message_dialog_new (NULL, 0, GTK_MESSAGE_WARNING, GTK_BUTTONS_OK_CANCEL,
    "You have chosen to close the \"%s\" toolbar.\n\nTo add a toolbar to your desktop, right-click an existing toolbar, "
    "point to Toolbars, and then click an item.", name);
  gtk_window_set_title (GTK_WINDOW (d), "Confirm Toolbar Close");
  gtk_window_set_position (GTK_WINDOW (d), GTK_WIN_POS_CENTER);
  g_signal_connect_data (d, "response", G_CALLBACK (close_answer), g_strdup (v), (GClosureNotify) g_free, 0);
  gtk_window_present_with_time (GTK_WINDOW (d), now ());
}

static gboolean
plugin_name_ok (GtkWidget *w)
{
  static GType t;
  if (!t)
    t = g_type_from_name ("XfcePanelPlugin");
  return t && g_type_is_a (G_OBJECT_TYPE (w), t);
}

static GtkWidget *
plugin_at (GdkEvent *ev, gint *px, gint *py)
{
  GtkWidget *w = ev ? gtk_get_event_widget (ev) : NULL;
  gdouble rx, ry;
  gint ox, oy;
  while (w && !plugin_name_ok (w))
    w = gtk_widget_get_parent (w);
  if (w && gdk_event_get_root_coords (ev, &rx, &ry)) {
    gdk_window_get_origin (gtk_widget_get_window (w), &ox, &oy);
    GtkAllocation a;
    gtk_widget_get_allocation (w, &a);
    *px = rx - ox - (gtk_widget_get_has_window (w) ? 0 : a.x);
    *py = ry - oy - (gtk_widget_get_has_window (w) ? 0 : a.y);
  }
  return w;
}

static gboolean
toolbar_there (const gchar *kind)
{
  gchar *p = g_build_filename (g_get_user_config_dir (), "paneless", "toolbars.conf", NULL);
  GKeyFile *k = g_key_file_new ();
  gboolean r = FALSE;
  if (g_key_file_load_from_file (k, p, G_KEY_FILE_NONE, NULL)) {
    gchar **g = g_key_file_get_groups (k, NULL);
    for (gchar **i = g; *i && !r; i++) {
      gchar *v = g_key_file_get_string (k, *i, "Kind", NULL);
      r = !g_strcmp0 (v, kind);
      g_free (v);
    }
    g_strfreev (g);
  }
  g_key_file_unref (k);
  g_free (p);
  return r;
}

static void
tick_toolbar (GtkWidget *sub, const gchar *label, const gchar *kind, gint pos)
{
  GtkWidget *old = menu_item_named (sub, label);
  gboolean on = toolbar_there (kind);
  gint at = pos;
  if (!old)
    return;
  gtk_widget_destroy (old);
  GtkWidget *mi = insert (sub, label, &at, 1, TRUE, on);
  g_signal_connect_data (mi, "activate", G_CALLBACK (verb), g_strconcat ("toolbar|", on ? "remove|" : "add|", kind, NULL),
                         (GClosureNotify) g_free, 0);
  gtk_widget_show (mi);
}

static gboolean
menu_shown (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *m = g_value_get_object (pv), *t, *sub, *mi, *p;
  if (!GTK_IS_MENU (m) || g_object_get_data (G_OBJECT (m), "mt-done") || !(t = menu_item_named (m, "_Toolbars")))
    return TRUE;
  g_object_set_data (G_OBJECT (m), "mt-done", GINT_TO_POINTER (1));
  sub = gtk_menu_item_get_submenu (GTK_MENU_ITEM (t));
  tick_toolbar (sub, "_Address", "address", 0);
  tick_toolbar (sub, "_Links", "links", 1);
  tick_toolbar (sub, "_Desktop", "desktop", 2);
  if ((mi = menu_item_named (sub, "_New Toolbar..."))) {
    gtk_widget_set_sensitive (mi, TRUE);
    g_signal_connect (mi, "activate", G_CALLBACK (verb), "toolbar|new");
  }

  gint x = 0, y = 0, at = 0;
  GdkEvent *ev = gtk_get_current_event ();
  if ((p = plugin_at (ev, &x, &y))) {
    ToolbarDo own = g_object_get_data (G_OBJECT (p), "mt-do");
    gboolean quick = !own && is (p, "XfceShowDesktopPlugin") && x < QUICK_HANDLE;
    if (own || quick) {
      guint st = own ? own (p, "state") : TOOL_SMALL;
      if (!(st & TOOL_NOVIEW)) {
        GtkWidget *view = insert (m, "_View", &at, 0, TRUE, FALSE), *vm = gtk_menu_new ();
        gint v = 0;
        mi = insert (vm, "Lar_ge", &v, 2, own != NULL, !(st & TOOL_SMALL));
        tool_item (mi, p, "large");
        mi = insert (vm, "S_mall", &v, 2, TRUE, st & TOOL_SMALL);
        tool_item (mi, p, "small");
        gtk_menu_item_set_submenu (GTK_MENU_ITEM (view), vm);
        tool_item (insert (m, "Show Te_xt", &at, 1, own != NULL, st & TOOL_TEXT), p, "text");
        tool_item (insert (m, "Re_fresh", &at, 0, own != NULL, FALSE), p, "refresh");
        tool_item (insert (m, "_Open", &at, 0, own != NULL, FALSE), p, "open");
      }
      tool_item (insert (m, "Sho_w Title", &at, 1, own != NULL, st & TOOL_TITLE), p, "title");
      gtk_menu_shell_insert (GTK_MENU_SHELL (m), gtk_separator_menu_item_new (), at);
      sep (m);
      const gchar *name = own ? g_object_get_data (G_OBJECT (p), "mt-name") : "Quick Launch";
      mi = item (m, "_Close", NULL, NULL, TRUE);
      g_object_set_data_full (G_OBJECT (mi), "mt-name", g_strdup (name), g_free);
      g_signal_connect_data (mi, "activate", G_CALLBACK (ask_close),
                             own ? g_strdup_printf ("toolbar|remove|%s", (gchar *) g_object_get_data (G_OBJECT (p), "mt-id")) : g_strdup ("quicklaunch"),
                             (GClosureNotify) g_free, 0);
    }
  }
  if (ev)
    gdk_event_free (ev);
  gtk_container_foreach (GTK_CONTAINER (m), (GtkCallback) gtk_widget_show_all, NULL);
  return TRUE;
}

/* a right click on the handle of Quick Launch (drawn by the theme on Show Desktop's button) is for the toolbar, not the button */
static gboolean
handle_event (GtkWidget *w, GdkEvent *ev, gpointer plugin)
{
  gint x = -1, y;
  if (ev->type != GDK_BUTTON_PRESS || ev->button.button != 3 || !plugin_at (ev, &x, &y) || x >= QUICK_HANDLE)
    return FALSE;
  g_signal_stop_emission_by_name (w, "event");
  gboolean r = FALSE;
  g_signal_emit_by_name (plugin, "button-press-event", ev, &r);
  return TRUE;
}

/* ---- a folder let go on the empty part of the taskbar becomes a toolbar */
static void
empty_dropped (GtkWidget *w, GdkDragContext *c, gint x, gint y, GtkSelectionData *d, guint info, guint t, gpointer data)
{
  gchar **u = gtk_selection_data_get_uris (d), *path = u && *u ? g_filename_from_uri (*u, NULL, NULL) : NULL;
  if (path && g_file_test (path, G_FILE_TEST_IS_DIR)) {
    const gchar *a[] = { TASKBAR, "toolbar", "add", "folder", path, NULL };
    run (a);
  }
  g_free (path);
  g_strfreev (u);
}

/* ---- finding the widgets */
static void
hook_buttons (GtkWidget *w, gpointer plugin)
{
  if (GTK_IS_BUTTON (w)) {
    if (is (plugin, "XfceShowDesktopPlugin") && !g_object_get_data (G_OBJECT (w), "mt-handle")) {
      g_object_set_data (G_OBJECT (w), "mt-handle", GINT_TO_POINTER (1));
      g_signal_connect (w, "event", G_CALLBACK (handle_event), plugin);
    }
    if (is (plugin, "XfceLauncherPlugin") && !strcmp (gtk_widget_get_name (plugin), "launcher-5") && !is (w, "XfceArrowButton"))
      hook_start (w);
  } else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), hook_buttons, plugin);
}

static gboolean
realized (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *w = g_value_get_object (pv), *p = gtk_widget_get_parent (w);
  if (GTK_IS_TOGGLE_BUTTON (w) && is (p, "XfceTasklist"))
    hook_task (w);
  else if (is (w, "XfcePanelWindow"))
    hook_panel (w);
  else if (is (w, "SeparatorPlugin") || is (w, "XfceSeparatorPlugin")) {
    static const GtkTargetEntry t[] = { { "text/uri-list", 0, 0 } };
    gtk_drag_dest_set (w, GTK_DEST_DEFAULT_ALL & ~GTK_DEST_DEFAULT_HIGHLIGHT, t, 1, GDK_ACTION_LINK | GDK_ACTION_COPY | GDK_ACTION_MOVE);
    g_signal_connect (w, "drag-data-received", G_CALLBACK (empty_dropped), NULL);
  } else if (is (w, "XfceShowDesktopPlugin") || is (w, "XfceLauncherPlugin")) {
    gtk_container_forall (GTK_CONTAINER (w), hook_buttons, w);
    if (!g_slist_find (pieces, w)) {
      pieces = g_slist_append (pieces, w);
      g_object_weak_ref (G_OBJECT (w), piece_gone, NULL);
    }
    if (rows_now > 1 && plugin_set_small)
      g_idle_add (place_pieces, NULL);
  }
  return TRUE;
}

static const gchar css[] =
  /* upright: the task list compares its width with the taskbar's and shows nothing if its handle or a margin makes it smaller */
  ".paneless-vertical #tasklist-3 > box, .paneless-vertical #tasklist-3 { margin: 0; padding: 0; border: none; border-image: none; }"
  ".paneless-vertical .tasklist .toggle label { margin: 0 4px 0 -7px; }";

/* The notification area runs in a program of its own (wrapper-2.0). The theme draws the left line of its frame for a taskbar of
 * one row; on a higher one it is as long as the frame. */
static void
tray_allocated (GtkWidget *w, GdkRectangle *r, gpointer data)
{
  static GtkCssProvider *cp;
  static gint last;
  gint h = r->height > 40 ? r->height : 0;
  if (h == last)
    return;
  last = h;
  if (!cp) {
    cp = gtk_css_provider_new ();
    gtk_style_context_add_provider_for_screen (gtk_widget_get_screen (w), GTK_STYLE_PROVIDER (cp), GTK_STYLE_PROVIDER_PRIORITY_USER + 1);
  }
  gchar *c = h ? g_strdup_printf ("#systray-1 > box { background-size: 1px %dpx; padding-top: 3px; }", h - 6) : g_strdup ("");
  gtk_css_provider_load_from_data (cp, c, -1, NULL);
  g_free (c);
}

static gboolean
tray_realized (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *w = g_value_get_object (pv);
  if (!strcmp (gtk_widget_get_name (w), "systray-1") && !g_object_get_data (G_OBJECT (w), "mt-tray")) {
    g_object_set_data (G_OBJECT (w), "mt-tray", GINT_TO_POINTER (1));
    g_signal_connect_after (w, "size-allocate", G_CALLBACK (tray_allocated), NULL);
  }
  return TRUE;
}

G_MODULE_EXPORT void gtk_module_init (gint *argc, gchar ***argv);

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  const gchar *prg = g_get_prgname ();
  if (!prg || g_getenv ("PANELESS_NO_TASKBAR"))
    return;
  if (!strcmp (prg, "wrapper-2.0")) {
    g_type_class_ref (GTK_TYPE_WIDGET);
    g_signal_add_emission_hook (g_signal_lookup ("realize", GTK_TYPE_WIDGET), 0, tray_realized, NULL, NULL);
    return;
  }
  if (strcmp (prg, "xfce4-panel"))
    return;
  plugin_set_small = (gpointer) dlsym (RTLD_DEFAULT, "xfce_panel_plugin_set_small");
  channel_get = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_get");
  set_string = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_set_string");
  set_uint = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_set_uint");
  get_uint = (gpointer) dlsym (RTLD_DEFAULT, "xfconf_channel_get_uint");
  if (!channel_get || !set_string || !set_uint || !get_uint)
    return;
  g_type_class_ref (GTK_TYPE_WIDGET);
  g_signal_add_emission_hook (g_signal_lookup ("realize", GTK_TYPE_WIDGET), 0, realized, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("show", GTK_TYPE_WIDGET), 0, menu_shown, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, pressed, NULL, NULL);
  GtkCssProvider *cp = gtk_css_provider_new ();
  gtk_css_provider_load_from_data (cp, css, -1, NULL);
  if (gdk_screen_get_default ())
    gtk_style_context_add_provider_for_screen (gdk_screen_get_default (), GTK_STYLE_PROVIDER (cp), GTK_STYLE_PROVIDER_PRIORITY_USER + 1);
  g_object_unref (cp);
}
