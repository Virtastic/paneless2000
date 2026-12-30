/* Active Desktop: web pages and pictures under the icons (part of paneless-deskmenu-module.c, xfdesktop only).
 * Nothing of a page runs in here. paneless-webdesk (cpl2/) has every page drawn in a closed box and writes ~/.cache/paneless/webdesk/desktop.ini:
 * where each item is, its picture and its links. This file paints them before the icons, opens a link that is clicked in Internet Explorer,
 * and shows the bar and the frame an item is moved and sized with. Off (as in a fresh system) it does nothing but watch that one file. */
#define WD_PROG "/usr/local/bin/paneless-webdesk"
#define WD_BAR 18
#define WD_EDGE 4

typedef struct { gint x, y, w, h; gchar *url; } WdLink;
typedef struct { gchar *id; gint x, y, w, h; gchar *full; cairo_surface_t *pic; GArray *links; } WdItem;
typedef enum { WD_NONE, WD_PAGE, WD_LINK, WD_BARPART, WD_MENU, WD_SPLIT, WD_COVER, WD_CLOSE, WD_SIZE } WdPart;

static struct {
  GPtrArray *items;
  gboolean show, lock;
  gint64 next;
  GFileMonitor *mon;
  guint timer, reload, screen;
  WdItem *hot;                 /* the item whose bar is shown */
  gint part, side;             /* under the pointer; side: 1 left, 2 right, 4 top, 8 bottom */
  WdItem *held;                /* being moved or sized */
  gint held_part, held_side, dx, dy, x0, y0, w0, h0, cur;
  WdLink *pressed;
} W;

static void
wd_item_free (gpointer p)
{
  WdItem *i = p;
  for (guint n = 0; n < i->links->len; n++)
    g_free (g_array_index (i->links, WdLink, n).url);
  g_array_free (i->links, TRUE);
  if (i->pic)
    cairo_surface_destroy (i->pic);
  g_free (i->full);
  g_free (i->id);
  g_free (i);
}

static gchar *
wd_layout (void)
{
  return g_build_filename (g_get_user_cache_dir (), "paneless", "webdesk", "desktop.ini", NULL);
}

static void
wd_run (const gchar *a, const gchar *b, const gchar *c)
{
  const gchar *argv[] = { WD_PROG, a, b, c, NULL };
  spawn (argv);
}

static void
wd_redraw (void)
{
  GList *l = gtk_window_list_toplevels ();
  for (GList *i = l; i; i = i->next)
    if (!strcmp (G_OBJECT_TYPE_NAME (i->data), "XfceDesktop"))
      gtk_widget_queue_draw (i->data);
  g_list_free (l);
}

static gboolean
wd_tick (gpointer data)
{
  gint64 now = g_get_real_time () / G_USEC_PER_SEC;
  W.timer = 0;
  if (!W.show || !W.next)
    return G_SOURCE_REMOVE;
  if (now >= W.next) {
    wd_run ("due", NULL, NULL);
    W.next = now + 900;                /* it writes the layout anew when it has fetched something */
  }
  W.timer = g_timeout_add_seconds (CLAMP (W.next - now + 1, 5, 900), wd_tick, NULL);     /* at least four times an hour: the clock of a timer stands still while the computer sleeps */
  return G_SOURCE_REMOVE;
}

static void
wd_load (void)
{
  gchar *path = wd_layout ();
  GKeyFile *k = g_key_file_new ();
  GPtrArray *items = g_ptr_array_new_with_free_func (wd_item_free);
  gchar *hot = W.hot ? g_strdup (W.hot->id) : NULL;
  gboolean was = W.show;
  W.show = FALSE;
  W.next = 0;
  if (g_key_file_load_from_file (k, path, G_KEY_FILE_NONE, NULL)) {
    W.show = g_key_file_get_boolean (k, "Desktop", "Show", NULL);
    W.lock = g_key_file_get_boolean (k, "Desktop", "Lock", NULL);
    W.next = g_key_file_get_int64 (k, "Desktop", "Next", NULL);
    gchar **ids = W.show ? g_key_file_get_string_list (k, "Desktop", "Items", NULL, NULL) : NULL;
    for (gchar **id = ids; id && *id; id++) {
      gsize n = 0;
      gint *r = g_key_file_get_integer_list (k, *id, "Rect", &n, NULL);
      if (r && n == 4 && r[2] > 0 && r[3] > 0 && r[2] < 20000 && r[3] < 20000) {
        WdItem *i = g_new0 (WdItem, 1);
        i->id = g_strdup (*id);
        i->x = r[0]; i->y = r[1]; i->w = r[2]; i->h = r[3];
        i->full = g_key_file_get_string (k, *id, "Full", NULL);
        i->links = g_array_new (FALSE, FALSE, sizeof (WdLink));
        gchar *pic = g_key_file_get_string (k, *id, "Picture", NULL);
        gint sf = CLAMP (g_key_file_get_integer (k, *id, "Scale", NULL), 1, 4);
        if (pic) {
          i->pic = cairo_image_surface_create_from_png (pic);
          if (cairo_surface_status (i->pic) != CAIRO_STATUS_SUCCESS)
            g_clear_pointer (&i->pic, cairo_surface_destroy);
          else
            cairo_surface_set_device_scale (i->pic, sf, sf);
        }
        g_free (pic);
        for (gint m = 0; m < 400; m++) {
          gchar *key = g_strdup_printf ("L%d", m), *v = g_key_file_get_string (k, *id, key, NULL);
          g_free (key);
          if (!v)
            break;
          gchar **p = g_strsplit (v, ";", 5);
          if (g_strv_length (p) == 5) {
            WdLink l = { atoi (p[0]), atoi (p[1]), atoi (p[2]), atoi (p[3]), g_strdup (p[4]) };
            g_array_append_val (i->links, l);
          }
          g_strfreev (p);
          g_free (v);
        }
        g_ptr_array_add (items, i);
      }
      g_free (r);
    }
    g_strfreev (ids);
  }
  g_key_file_unref (k);
  g_free (path);
  W.hot = W.held = NULL;
  W.pressed = NULL;
  W.part = W.side = 0;
  if (W.items)
    g_ptr_array_unref (W.items);
  W.items = items;
  for (guint n = 0; hot && n < items->len; n++)
    if (!strcmp (((WdItem *) items->pdata[n])->id, hot))
      W.hot = items->pdata[n];
  g_free (hot);
  if (W.timer)
    g_source_remove (W.timer);
  W.timer = 0;
  if (W.show && W.next)
    W.timer = g_timeout_add_seconds (1, wd_tick, NULL);
  if (W.show || was)
    wd_redraw ();
}

static gboolean
wd_reload (gpointer data)
{
  if (W.held) return G_SOURCE_CONTINUE;          /* not while the mouse holds an item */
  W.reload = 0;
  wd_load ();
  return G_SOURCE_REMOVE;
}

static void
wd_changed (void)
{
  if (!W.reload)
    W.reload = g_timeout_add (120, wd_reload, NULL);
}

static gboolean
wd_screen (gpointer data)
{
  W.screen = 0;
  if (W.show)
    wd_run ("update", NULL, NULL);
  return G_SOURCE_REMOVE;
}

static void
wd_screen_changed (void)
{
  if (W.screen)
    g_source_remove (W.screen);
  W.screen = g_timeout_add_seconds (3, wd_screen, NULL);
}

/* ---- painting */
static void
wd_shade (cairo_t *cr, const GdkRGBA *c, gdouble k)
{
  if (k > 1)
    cairo_set_source_rgb (cr, 1, 1, 1);
  else
    cairo_set_source_rgb (cr, c->red * k, c->green * k, c->blue * k);
}

static void
wd_raised (cairo_t *cr, const GdkRGBA *c, gint x, gint y, gint w, gint h, gboolean down)
{
  wd_shade (cr, c, 1); cairo_rectangle (cr, x, y, w, h); cairo_fill (cr);
  wd_shade (cr, c, down ? .5 : 2); cairo_rectangle (cr, x, y, w - 1, 1); cairo_rectangle (cr, x, y, 1, h - 1); cairo_fill (cr);
  wd_shade (cr, c, down ? 2 : .5); cairo_rectangle (cr, x, y + h - 1, w, 1); cairo_rectangle (cr, x + w - 1, y, 1, h); cairo_fill (cr);
}

/* the four buttons of the bar: menu at the left; split, cover (or restore), close at the right */
static gint
wd_button_x (WdItem *i, WdPart p)
{
  return p == WD_MENU ? i->x + 4 : i->x + i->w - 4 - 16 * (p == WD_CLOSE ? 1 : p == WD_COVER ? 2 : 3);
}

static void
wd_glyph (cairo_t *cr, WdItem *i, WdPart p)
{
  static const gchar *G[] = {
    [WD_MENU] = "........." "........." "........." "#######.." ".#####..." "..###...." "...#....." "........." ".........",
    [WD_CLOSE] = "........." ".##...##." "..##.##.." "...###..." "....#...." "...###..." "..##.##.." ".##...##." ".........",
    [WD_COVER] = "#########" "#########" "#.......#" "#.......#" "#.......#" "#.......#" "#.......#" "#########" ".........",
    [WD_SPLIT] = "#########" "#########" "#..#....#" "#..#....#" "#..#....#" "#..#....#" "#..#....#" "#########" ".........",
    [WD_SIZE] = "..#######" "..#######" "..#.....#" "#######.#" "#######.#" "#.....#.#" "#.....###" "#.....#.." "#######..",      /* restore */
  };
  gboolean restore = (p == WD_COVER && !g_strcmp0 (i->full, "cover")) || (p == WD_SPLIT && !g_strcmp0 (i->full, "split"));
  const gchar *g = G[restore ? WD_SIZE : p];
  gint x = wd_button_x (i, p) + 3, y = i->y + 5;
  cairo_set_source_rgb (cr, 0, 0, 0);
  for (gint n = 0; n < 81; n++)
    if (g[n] == '#')
      cairo_rectangle (cr, x + n % 9, y + n / 9, 1, 1);
  cairo_fill (cr);
}

static void
wd_paint (GtkWidget *w, cairo_t *cr)
{
  GtkAllocation a;
  gtk_widget_get_allocation (w, &a);
  cairo_save (cr);
  if (!GTK_IS_WINDOW (w))
    cairo_translate (cr, -a.x, -a.y);
  cairo_set_antialias (cr, CAIRO_ANTIALIAS_NONE);
  for (guint n = 0; n < W.items->len; n++) {
    WdItem *i = W.items->pdata[n];
    cairo_save (cr);
    cairo_rectangle (cr, i->x, i->y, i->w, i->h);
    cairo_clip (cr);
    if (i->pic) {
      cairo_set_source_rgb (cr, 1, 1, 1);
      cairo_paint (cr);
      cairo_set_source_surface (cr, i->pic, i->x, i->y);
      cairo_pattern_set_filter (cairo_get_source (cr), CAIRO_FILTER_NEAREST);
      cairo_paint (cr);
    } else if (g_strcmp0 (i->full, "wallpaper")) {                   /* still on its way, or it cannot be shown */
      cairo_set_source_rgb (cr, 1, 1, 1);
      cairo_paint (cr);
    }
    cairo_restore (cr);
  }
  if (W.hot && !W.lock) {
    WdItem *i = W.hot;
    GdkRGBA c = { .831, .816, .784, 1 };
    gtk_style_context_lookup_color (gtk_widget_get_style_context (w), "theme_bg_color", &c);
    if (g_strcmp0 (i->full, "cover") && g_strcmp0 (i->full, "split")) {
      for (gint e = 0; e < WD_EDGE; e++) {
        wd_shade (cr, &c, e == 0 ? 2 : e == WD_EDGE - 1 ? .5 : 1);
        cairo_rectangle (cr, i->x + e, i->y + e, i->w - 2 * e, 1); cairo_rectangle (cr, i->x + e, i->y + e, 1, i->h - 2 * e);
        cairo_fill (cr);
        wd_shade (cr, &c, e == 0 ? .5 : e == WD_EDGE - 1 ? 2 : 1);
        cairo_rectangle (cr, i->x + e, i->y + i->h - 1 - e, i->w - 2 * e, 1); cairo_rectangle (cr, i->x + i->w - 1 - e, i->y + e, 1, i->h - 2 * e);
        cairo_fill (cr);
      }
    }
    wd_raised (cr, &c, i->x, i->y, i->w, WD_BAR, FALSE);
    for (gint p = WD_MENU; p <= WD_CLOSE; p++) {
      if (W.part == p)
        wd_raised (cr, &c, wd_button_x (i, p), i->y + 2, 15, 14, FALSE);
      wd_glyph (cr, i, p);
    }
  }
  cairo_restore (cr);
}

static gboolean
wd_primary (GtkWidget *w)
{
  GdkDisplay *d = gtk_widget_get_display (w);
  GdkMonitor *m = gdk_display_get_primary_monitor (d);
  GdkRectangle g;
  gint x, y;
  if (!m)
    m = gdk_display_get_monitor (d, 0);
  if (!m || !gtk_widget_get_window (gtk_widget_get_toplevel (w)))
    return FALSE;
  gdk_monitor_get_geometry (m, &g);
  gdk_window_get_origin (gtk_widget_get_window (gtk_widget_get_toplevel (w)), &x, &y);
  return x == g.x && y == g.y;
}

static gboolean
wd_draw (GtkWidget *w, cairo_t *cr, gpointer data)
{
  if (W.show && W.items && W.items->len && wd_primary (w)) {
    if (GTK_IS_WINDOW (w)) {                                         /* only while there are no icons: else they would lie under the pages */
      GtkWidget *iv = NULL;
      find_icon_view (w, &iv);
      if (iv && gtk_widget_get_mapped (iv))
        return FALSE;
    }
    wd_paint (w, cr);
  }
  return FALSE;
}

/* ---- the mouse */
static WdLink *
wd_link_at (WdItem *i, gint x, gint y)
{
  for (guint n = 0; i && i->pic && n < i->links->len; n++) {
    WdLink *l = &g_array_index (i->links, WdLink, n);
    if (x >= i->x + l->x && x < i->x + l->x + l->w && y >= i->y + l->y && y < i->y + l->y + l->h)
      return l;
  }
  return NULL;
}

static gboolean
wd_icon_at (GtkWidget *iv, gint x, gint y)
{
  GtkTreeModel *m;
  gboolean hit = FALSE;
  GList *rows = model_icons (iv, &m);
  for (GList *l = rows; l && !hit; l = l->next) {
    gint16 row, col;
    gint x0, y0;
    if (X.get_pos (((IconRow *) l->data)->icon, &row, &col) && icon_place (iv, row, col, &x0, &y0))
      hit = x >= x0 && x < x0 + 75 && y >= y0 && y < y0 + 66;
  }
  g_list_free_full (rows, (GDestroyNotify) icon_row_free);
  return hit;
}

/* what is under the pointer; the item that lies on top wins */
static WdItem *
wd_at (GtkWidget *w, gint x, gint y, gint *part, gint *side)
{
  *part = WD_NONE;
  *side = 0;
  for (gint n = (gint) W.items->len - 1; n >= 0; n--) {
    WdItem *i = W.items->pdata[n];
    if (x < i->x || y < i->y || x >= i->x + i->w || y >= i->y + i->h)
      continue;
    if (!GTK_IS_WINDOW (w) && wd_icon_at (w, x, y))
      return NULL;
    *part = WD_PAGE;
    gboolean wall = !g_strcmp0 (i->full, "wallpaper"), full = wall || !g_strcmp0 (i->full, "cover") || !g_strcmp0 (i->full, "split");
    if (!wall && !W.lock) {
      gint s = full ? 0 : (x < i->x + WD_EDGE) | (x >= i->x + i->w - WD_EDGE) << 1 | (y < i->y + 2) << 2 | (y >= i->y + i->h - WD_EDGE) << 3;
      if (s) {
        *part = WD_SIZE;
        *side = s;
        return i;
      }
      if (y < i->y + WD_BAR) {
        *part = WD_BARPART;
        for (gint p = WD_MENU; p <= WD_CLOSE; p++)
          if (x >= wd_button_x (i, p) && x < wd_button_x (i, p) + 16)
            *part = p;
        return i;
      }
    }
    if (wd_link_at (i, x, y))
      *part = WD_LINK;
    return i;
  }
  return NULL;
}

static void
wd_cursor (GtkWidget *w, gint kind)
{
  static const gchar *N[] = { NULL, "pointer", "ew-resize", "ns-resize", "nwse-resize", "nesw-resize", "move" };
  if (kind == W.cur)
    return;
  W.cur = kind;
  GdkCursor *c = N[kind] ? gdk_cursor_new_from_name (gtk_widget_get_display (w), N[kind]) : NULL;
  gdk_window_set_cursor (gtk_widget_get_window (w), c);
  if (c)
    g_object_unref (c);
}

static void
wd_menu_item (GtkMenuItem *mi, gpointer what)
{
  const gchar *id = g_object_get_data (G_OBJECT (gtk_widget_get_parent (GTK_WIDGET (mi))), "wd-id");
  gchar *x = g_strdup_printf ("%d", W.w0);
  if (!strcmp (what, "customize")) {
    const gchar *argv[] = { "paneless-cpl2", "display", "Web", NULL };
    spawn (argv);
  } else if (!strcmp (what, "properties")) {
    const gchar *argv[] = { "paneless-cpl2", "webitem", id, NULL };
    spawn (argv);
  } else
    wd_run (what, id, !strcmp (what, "split") ? x : NULL);
  g_free (x);
}

static GtkWidget *
wd_menu_add (GtkWidget *m, const gchar *label, const gchar *what, gboolean on)
{
  GtkWidget *mi = label ? gtk_menu_item_new_with_mnemonic (label) : gtk_separator_menu_item_new ();
  gtk_widget_set_sensitive (mi, on);
  if (what)
    g_signal_connect (mi, "activate", G_CALLBACK (wd_menu_item), (gpointer) what);
  gtk_widget_show (mi);
  gtk_menu_shell_append (GTK_MENU_SHELL (m), mi);
  return mi;
}

/* the right edge of the icons: "Split Desktop With Icons" begins there */
static gint
wd_icons_width (GtkWidget *iv)
{
  gint w = 75;
  GtkTreeModel *m;
  GList *rows = GTK_IS_WINDOW (iv) ? NULL : model_icons (iv, &m);
  for (GList *l = rows; l; l = l->next) {
    gint16 row, col;
    gint x0, y0;
    if (X.get_pos (((IconRow *) l->data)->icon, &row, &col) && icon_place (iv, row, col, &x0, &y0))
      w = MAX (w, x0 + 75);
  }
  g_list_free_full (rows, (GDestroyNotify) icon_row_free);
  return w;
}

static void
wd_menu (GtkWidget *w, WdItem *i, GdkEvent *e)
{
  GtkWidget *m = gtk_menu_new ();
  gboolean split = !g_strcmp0 (i->full, "split"), cover = !g_strcmp0 (i->full, "cover");
  g_object_set_data_full (G_OBJECT (m), "wd-id", g_strdup (i->id), g_free);
  W.w0 = wd_icons_width (w);
  wd_menu_add (m, "Make A_vailable Offline", NULL, FALSE);           /* its picture always is */
  wd_menu_add (m, "S_ynchronize", "sync", TRUE);
  wd_menu_add (m, "_Properties", "properties", TRUE);
  wd_menu_add (m, NULL, NULL, TRUE);
  wd_menu_add (m, "Customize My _Desktop", "customize", TRUE);
  wd_menu_add (m, NULL, NULL, TRUE);
  wd_menu_add (m, "Open in _New Window", "open", TRUE);
  wd_menu_add (m, NULL, NULL, TRUE);
  wd_menu_add (m, "_Restore", "restore", split || cover);
  wd_menu_add (m, "Sp_lit Desktop With Icons", "split", !split);
  wd_menu_add (m, "C_over Desktop", "cover", !cover);
  wd_menu_add (m, NULL, NULL, TRUE);
  wd_menu_add (m, "_Close", "close", TRUE);
  gtk_menu_attach_to_widget (GTK_MENU (m), w, NULL);
  GdkRectangle r = { wd_button_x (i, WD_MENU), i->y + 1, 16, WD_BAR - 2 };
  gtk_menu_popup_at_rect (GTK_MENU (m), gtk_widget_get_window (w), &r, GDK_GRAVITY_SOUTH_WEST, GDK_GRAVITY_NORTH_WEST, e);
}

static void
wd_press_button (GtkWidget *w, WdItem *i, gint part, GdkEvent *e)
{
  gchar *x = g_strdup_printf ("%d", wd_icons_width (w));
  if (part == WD_MENU)
    wd_menu (w, i, e);
  else if (part == WD_CLOSE)
    wd_run ("close", i->id, NULL);
  else if (part == WD_COVER)
    wd_run (g_strcmp0 (i->full, "cover") ? "cover" : "restore", i->id, NULL);
  else if (part == WD_SPLIT)
    wd_run (g_strcmp0 (i->full, "split") ? "split" : "restore", i->id, x);
  g_free (x);
}

static void
wd_hot (WdItem *i, gint part)
{
  if (i != W.hot || part != W.part) {
    W.hot = i;
    W.part = part;
    wd_redraw ();
  }
}

static gboolean
wd_event (GtkWidget *w, GdkEvent *e, gpointer data)
{
  gdouble rx, ry;
  gint ox, oy, part, side;
  if (!W.show || !W.items || !W.items->len || (e->type != GDK_MOTION_NOTIFY && e->type != GDK_BUTTON_PRESS && e->type != GDK_BUTTON_RELEASE &&
                                               e->type != GDK_2BUTTON_PRESS && e->type != GDK_LEAVE_NOTIFY))
    return FALSE;
  if (GTK_IS_WINDOW (w)) {                       /* with icons the icon view has seen it already */
    GtkWidget *iv = NULL;
    find_icon_view (w, &iv);
    if (iv && gtk_widget_get_mapped (iv))
      return FALSE;
  }
  if (!wd_primary (w) || !gdk_event_get_root_coords (e, &rx, &ry))
    return FALSE;
  gdk_window_get_origin (gtk_widget_get_window (gtk_widget_get_toplevel (w)), &ox, &oy);
  gint x = rx - ox, y = ry - oy;
  if (e->type == GDK_LEAVE_NOTIFY) {
    if (!W.held && e->crossing.mode == GDK_CROSSING_NORMAL) {
      wd_hot (NULL, 0);
      wd_cursor (w, 0);
    }
    return FALSE;
  }
  if (W.held) {
    WdItem *i = W.held;
    if (e->type == GDK_MOTION_NOTIFY) {
      gint dx = x - W.dx, dy = y - W.dy, sw = gtk_widget_get_allocated_width (gtk_widget_get_toplevel (w)), sh = gtk_widget_get_allocated_height (gtk_widget_get_toplevel (w));
      if (W.held_part == WD_BARPART) {
        i->x = CLAMP (W.x0 + dx, 24 - i->w, sw - 24);
        i->y = CLAMP (W.y0 + dy, 0, sh - 40);
      } else {
        if (W.held_side & 1) { i->x = MIN (W.x0 + dx, W.x0 + W.w0 - 80); i->w = W.w0 + W.x0 - i->x; }
        if (W.held_side & 2) i->w = MAX (80, W.w0 + dx);
        if (W.held_side & 4) { i->y = CLAMP (W.y0 + dy, 0, W.y0 + W.h0 - 40); i->h = W.h0 + W.y0 - i->y; }
        if (W.held_side & 8) i->h = MAX (40, W.h0 + dy);
      }
      wd_redraw ();
    } else if (e->type == GDK_BUTTON_RELEASE && e->button.button == 1) {
      W.held = NULL;
      if (i->x != W.x0 || i->y != W.y0 || i->w != W.w0 || i->h != W.h0) {
        gchar *n[4] = { g_strdup_printf ("%d", i->x), g_strdup_printf ("%d", i->y), g_strdup_printf ("%d", i->w), g_strdup_printf ("%d", i->h) };
        const gchar *argv[] = { WD_PROG, "place", i->id, n[0], n[1], n[2], n[3], NULL };
        spawn (argv);
        for (gint m = 0; m < 4; m++)
          g_free (n[m]);
      }
    }
    return TRUE;
  }
  if (e->type == GDK_MOTION_NOTIFY && e->motion.state & (GDK_BUTTON1_MASK | GDK_BUTTON3_MASK))
    return W.pressed != NULL;                    /* a rubber band or an icon being dragged */
  WdItem *i = wd_at (w, x, y, &part, &side);
  if (e->type == GDK_MOTION_NOTIFY) {
    gboolean bar = i && part >= WD_BARPART;
    wd_hot (bar ? i : NULL, bar ? part : 0);
    wd_cursor (w, part == WD_LINK ? 1 : part != WD_SIZE ? 0 : side == 1 || side == 2 ? 2 : side == 4 || side == 8 ? 3 : side == 5 || side == 10 ? 4 : 5);
    return FALSE;
  }
  if (e->type == GDK_BUTTON_RELEASE && W.pressed) {
    WdLink *l = wd_link_at (i, x, y);
    if (l == W.pressed)
      wd_run ("link", i->id, l->url);
    W.pressed = NULL;
    return TRUE;
  }
  if (!i || part <= WD_PAGE)
    return FALSE;
  if (e->type == GDK_2BUTTON_PRESS)
    return TRUE;
  if (e->type == GDK_BUTTON_PRESS && e->button.button == 3 && part >= WD_BARPART) {
    wd_menu (w, i, e);
    return TRUE;
  }
  if (e->type != GDK_BUTTON_PRESS || e->button.button != 1)
    return FALSE;
  if (part == WD_LINK)
    W.pressed = wd_link_at (i, x, y);
  else if (part == WD_SIZE || (part == WD_BARPART && g_strcmp0 (i->full, "cover") && g_strcmp0 (i->full, "split"))) {
    W.held = i;
    W.held_part = part; W.held_side = side;
    W.dx = x; W.dy = y; W.x0 = i->x; W.y0 = i->y; W.w0 = i->w; W.h0 = i->h;
  } else if (part != WD_BARPART)
    wd_press_button (w, i, part, e);
  return TRUE;
}

/* ---- the first time a desktop or its icons appear */
static void
wd_hook (GtkWidget *w)
{
  if (!W.mon) {
    gchar *path = wd_layout ();
    GFile *f = g_file_new_for_path (path);
    gchar *dir = g_path_get_dirname (path);
    g_mkdir_with_parents (dir, 0700);
    W.mon = g_file_monitor_file (f, G_FILE_MONITOR_WATCH_MOVES, NULL, NULL);
    if (W.mon)
      g_signal_connect (W.mon, "changed", G_CALLBACK (wd_changed), NULL);
    g_signal_connect (gtk_widget_get_screen (w), "size-changed", G_CALLBACK (wd_screen_changed), NULL);
    g_signal_connect (gtk_widget_get_screen (w), "monitors-changed", G_CALLBACK (wd_screen_changed), NULL);
    g_object_unref (f);
    g_free (dir);
    g_free (path);
    wd_load ();
    wd_run ("start", NULL, NULL);
  }
  if (GTK_IS_WINDOW (w)) {
    gtk_widget_add_events (w, GDK_POINTER_MOTION_MASK | GDK_LEAVE_NOTIFY_MASK);
    g_signal_connect_after (w, "draw", G_CALLBACK (wd_draw), NULL);
  } else
    g_signal_connect (w, "draw", G_CALLBACK (wd_draw), NULL);
  g_signal_connect (w, "event", G_CALLBACK (wd_event), NULL);
}
