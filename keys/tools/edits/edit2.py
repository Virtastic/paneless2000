import sys
b=sys.argv[1]+'/'
f='deskmenu/rootfs/usr/local/lib/paneless/deskmenu/paneless-deskmenu-module.c'
s=open(b+f).read()
def sub(o,n):
    global s
    assert s.count(o)==1,(o[:70],s.count(o)); s=s.replace(o,n)
sub(''' * Rename is an in-place edit box over the icon label, like Win2K. PANELESS_REAL_DESKMENU=1 disables it.
''',''' * Rename is an in-place edit box over the icon label, like Win2K. PANELESS_REAL_DESKMENU=1 disables it.
 * Keys (keys/): F2 or a slow second click on the name renames in place, F1 Help, F3 Search, Ctrl+D deletes, Alt+Enter with
 * nothing selected opens Display Properties, Alt+double-click opens Properties.
''')
sub('''typedef void (*model_reload_t) (gpointer model);
''','''typedef void (*model_reload_t) (gpointer model);
typedef GList *(*get_selected_t) (gpointer iv);       /* GtkTreePath */
''')
sub('''  model_reload_t model_reload; peek_label_t peek_label;
} X;
''','''  model_reload_t model_reload; peek_label_t peek_label; get_selected_t get_selected;
} X;
''')
sub('''  S (model_reload, "xfdesktop_file_icon_model_reload");
''','''  S (model_reload, "xfdesktop_file_icon_model_reload");
  S (get_selected, "xfdesktop_icon_view_get_selected_items");
''')
sub('''/* With Show Desktop Icons off xfdesktop has no icon manager''','''/* ---- keyboard and slow second click (keys/) */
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
    if (icon)
      start_rename (iv, icon);
    return TRUE;
  }
  if (m == 0 && k == GDK_KEY_F1) { spawn (help); return TRUE; }
  if (m == 0 && k == GDK_KEY_F3) { spawn (search); return TRUE; }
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
  if (icon && icon == Slow.icon && gtk_window_has_toplevel_focus (GTK_WINDOW (gtk_widget_get_toplevel (iv))))
    start_rename (iv, icon);
  Slow.icon = NULL;
  return G_SOURCE_REMOVE;
}

static gboolean
icon_view_event (GtkWidget *iv, GdkEvent *e, gpointer data)
{
  gint n, r, c, x0, y0;
  gint16 row, col;
  gdouble x, y;
  switch (e->type) {
  case GDK_BUTTON_PRESS:
    slow_cancel ();
    if (e->button.button == 1 && !(e->button.state & (GDK_CONTROL_MASK | GDK_SHIFT_MASK | GDK_MOD1_MASK)) &&
        gtk_window_has_toplevel_focus (GTK_WINDOW (gtk_widget_get_toplevel (iv)))) {
      gpointer icon = selected_icon (iv, &n);
      /* only on the name: it starts under the 32 px icon */
      if (icon && X.get_pos (icon, &row, &col) && X.widget_to_slot (iv, (gint) e->button.x, (gint) e->button.y, &r, &c) &&
          r == row && c == col && X.slot_to_widget (iv, row, col, &x0, &y0) && e->button.y >= y0 + 36) {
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

/* With Show Desktop Icons off xfdesktop has no icon manager''')
# the module's own F2 block (03-deskmenu-names) moves into desktop_key
i=s.index('''  if (e->type == GDK_KEY_PRESS && ((GdkEventKey *) e)->keyval == GDK_KEY_F2 &&'''); j=s.index('''  if (e->type != GDK_BUTTON_PRESS || ev->button != 3)''',i)
s=s[:i]+s[j:]
sub('''  GtkWidget *iv = NULL;
  if (e->type != GDK_BUTTON_PRESS || ev->button != 3)
    return FALSE;
''','''  GtkWidget *iv = NULL;
  if (e->type == GDK_KEY_PRESS) {
    slow_cancel ();
    return desktop_key (desktop, e);
  }
  if (e->type != GDK_BUTTON_PRESS || ev->button != 3)
    return FALSE;
''')
sub('''      g_signal_connect_swapped (o, "icon-moved", G_CALLBACK (view_icon_moved), NULL);
''','''      g_signal_connect_swapped (o, "icon-moved", G_CALLBACK (view_icon_moved), NULL);
      g_signal_connect (o, "event", G_CALLBACK (icon_view_event), NULL);
''')
open(b+f,'w').write(s)
s=open(b+f).read()
sub('''typedef GList *(*get_selected_t) (gpointer iv);       /* GtkTreePath */
''','''typedef GList *(*get_selected_t) (gpointer iv);       /* GtkTreePath */
typedef void (*select_item_t) (gpointer iv, GtkTreeIter *iter);
''')
sub('''get_selected_t get_selected;
}''','''get_selected_t get_selected; select_item_t select_item;
}''')
sub('''  S (get_selected, "xfdesktop_icon_view_get_selected_items");
''','''  S (get_selected, "xfdesktop_icon_view_get_selected_items");
  S (select_item, "xfdesktop_icon_view_select_item");
''')
sub('''  gint minw, minh, curw; /* never smaller than at the start, so the label underneath stays covered */
} Rename;
''','''  gint minw, minh, curw; /* never smaller than at the start, so the label underneath stays covered */
  GtkWidget *iv;
  gint16 row, col;
} Rename;

static void renamed (Rename *r, GFile *to);
''')
sub('''            if (strcmp (target, path))
              g_unlink (path);
''','''            if (strcmp (target, path)) {
              GFile *n = g_file_new_for_path (target);
              g_unlink (path);
              renamed (r, n);
              g_object_unref (n);
            }
''')
sub('''      if (n)
        g_object_unref (n);
      g_free (oldname);
''','''      if (n) {
        renamed (r, n);
        g_object_unref (n);
      }
      g_free (oldname);
''')
sub('''  r->file = g_object_ref (f);
  r->launcher = is_launcher (f);
''','''  r->file = g_object_ref (f);
  r->iv = iv; r->row = row; r->col = col;
  r->launcher = is_launcher (f);
''')
sub('''typedef struct { GtkWidget *iv; GFile *file; gint tries, row, col; } NewWait;
''','''typedef struct { GtkWidget *iv; GFile *file, *old; gint tries, row, col; } NewWait;   /* old: renamed from this */
''')
sub('''  gpointer icon = icon_for_file (w->iv, w->file);
  if (!icon && ++w->tries < 30)
    return G_SOURCE_CONTINUE;
''','''  gpointer icon = icon_for_file (w->iv, w->file);
  if ((!icon || (w->old && icon_for_file (w->iv, w->old))) && ++w->tries < 30)
    return G_SOURCE_CONTINUE;
''')
sub('''        move_icon (m, mine, w->row, w->col);
      g_list_free_full (rows, (GDestroyNotify) icon_row_free);
    }
    start_rename (w->iv, icon);
  }
  g_object_unref (w->file);
''','''        move_icon (m, mine, w->row, w->col);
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
''')
# selected_icon has to come before new_wait_tick
a=s.index("static gpointer\nselected_icon"); e=s.index("static gboolean\nsend_key")
fn=s[a:e]; s=s[:a]+s[e:]
sub('''static gboolean
new_wait_tick (gpointer data)
''',fn+'''static gboolean
new_wait_tick (gpointer data)
''')
sub('''static void
created (Ctx *c, const gchar *path)
''','''/* xfdesktop drops the old icon and puts the new name in the next free slot, unselected: Win2K leaves it where it was */
static void
renamed (Rename *r, GFile *to)
{
  NewWait *w = g_new0 (NewWait, 1);
  w->iv = r->iv;
  w->file = g_object_ref (to);
  w->old = g_object_ref (r->file);
  w->row = r->row;
  w->col = r->col;
  g_timeout_add (50, new_wait_tick, w);
}

static void
created (Ctx *c, const gchar *path)
''')
open(b+f,'w').write(s)
s=open(b+f).read()
sub('''      if (mine && !busy)
        move_icon (m, mine, w->row, w->col);
      GtkTreeIter it;
''','''      gint16 r = -1, c = -1;
      gboolean there = mine && X.get_pos (icon, &r, &c) && r == w->row && c == w->col;
      if (mine && !busy && !there)
        move_icon (m, mine, w->row, w->col);
      if (w->old && !busy && !there && ++w->tries < 30) {       /* the view may still count the old icon's slot as taken */
        g_list_free_full (rows, (GDestroyNotify) icon_row_free);
        return G_SOURCE_CONTINUE;
      }
      GtkTreeIter it;
''')
open(b+f,'w').write(s)
s=open(b+f).read()
sub('''static gboolean
desktop_key (GtkWidget *desktop, GdkEvent *e)
{
''','''/* My Computer, My Network Places and the Recycle Bin have no Delete or Cut in Win2K, the Recycle Bin no Rename either */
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
''')
sub('''    if (icon)
      start_rename (iv, icon);
    return TRUE;
''','''    if (icon && !fixed_selected (iv, TRUE))
      start_rename (iv, icon);
    return TRUE;
''')
sub('''  if (icon && icon == Slow.icon &&''','''  if (icon && icon == Slow.icon && !fixed_selected (iv, TRUE) &&''')
sub('''  if (m == GDK_CONTROL_MASK && (k == GDK_KEY_d || k == GDK_KEY_D))
''','''  if (n && (((k == GDK_KEY_Delete || k == GDK_KEY_KP_Delete) && (m & ~GDK_SHIFT_MASK) == 0) ||
            (m == GDK_CONTROL_MASK && strchr ("dDxX", (int) (k & 0x7f)) && k < 0x7f)) && fixed_selected (iv, FALSE))
    return TRUE;
  if (m == GDK_CONTROL_MASK && (k == GDK_KEY_d || k == GDK_KEY_D))
''')
open(b+f,'w').write(s)
s=open(b+f).read()
sub('''static void renamed (Rename *r, GFile *to);
''','''static void renamed (Rename *r, GFile *to);
static void park (Rename *r);
''')
sub('''              GFile *n = g_file_new_for_path (target);
              g_unlink (path);
''','''              GFile *n = g_file_new_for_path (target);
              park (r);
              g_unlink (path);
''')
sub('''      GError *e = NULL;
      GFile *n = strcmp (oldname, txt)''','''      GError *e = NULL;
      if (strcmp (oldname, txt))
        park (r);
      GFile *n = strcmp (oldname, txt)''')
sub('''/* xfdesktop drops the old icon and puts''','''/* xfdesktop never gives a removed icon's slot back to its successor, so the old icon first steps aside to the last free slot */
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
      move_icon (m, mine, i % nr, i / nr);
      break;
    }
  g_free (used);
  g_list_free_full (rows, (GDestroyNotify) icon_row_free);
}

/* xfdesktop drops the old icon and puts''')
# a rename that fails puts the icon back
sub('''        msgbox ("Error Renaming File or Folder", msg, GTK_MESSAGE_ERROR);
''','''        renamed (r, r->file);
        msgbox ("Error Renaming File or Folder", msg, GTK_MESSAGE_ERROR);
''')
sub('''  w->old = g_object_ref (r->file);
''','''  w->old = to == r->file ? g_file_new_for_path ("/nonexistent") : g_object_ref (r->file);
''')
open(b+f,'w').write(s)
s=open(b+f).read()
sub('''static GVariant *
uri_array (GList *files)
''','''/* an action of the Explorer process, which keeps the undo record for file operations */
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
''')
sub('''  w->old = to == r->file ?''','''  if (to != r->file && !r->launcher) {
    gchar *a = g_file_get_uri (r->file), *b = g_file_get_uri (to);
    explorer_action ("renamed", g_variant_new ("(ss)", a, b));
    g_free (a); g_free (b);
  }
  w->old = to == r->file ?''')
sub('''  if (m == GDK_CONTROL_MASK && (k == GDK_KEY_d || k == GDK_KEY_D))
''','''  if (m == GDK_CONTROL_MASK && (k == GDK_KEY_z || k == GDK_KEY_Z)) {
    explorer_action ("undo", NULL);
    return TRUE;
  }
  if (m == GDK_CONTROL_MASK && (k == GDK_KEY_d || k == GDK_KEY_D))
''')
sub('''F1 Help, F3 Search, Ctrl+D deletes,''','''F1 Help, F3 Search, Ctrl+D deletes, Ctrl+Z undoes,''')
open(b+f,'w').write(s)
