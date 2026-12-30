/* Excel 2000's slanted sheet tabs. LibreOffice paints flat ones on the canvas of the whole window; right after it this pass reads where they lie
   (a change of colour in the first line, or a grey stroke between two of them), keeps what stands in them and draws the shapes measured on
   office/refs/wikipedia-office2000-win2000.png: 15 lines, the first one grey, edges one pixel to the side every two lines, each tab over its right neighbour,
   the chosen one over both, and the small raised boxes that divide the row and split the sheet. paneless_layout.py puts the row and the scroll bar in their
   places. Excel's tabs are 11 px narrower than LibreOffice's (51 for "Sheet1"): each is drawn further left than it lies, and tab_mouse() brings the pointer
   back to where LibreOffice has it. The colours are those of the colour scheme. Anything it cannot read stays as LibreOffice painted it. */

#define TAB_FIRST 4                     /* from the buttons to the first tab */
#define TAB_LESS 11
#define TAB_BG tab_face
#define TAB_SHADE tab_shade
#define TAB_BLACK tab_ink
#define TAB_WHITE tab_bright
static guint32 tab_face = 0xffd4d0c8u, tab_shade = 0xff808080u, tab_ink = 0xff000000u, tab_bright = 0xffffffffu;
#define TAB_SPLIT 0xff949088u           /* LibreOffice's shadow colour */

/* left, right: where it is drawn; from, to: where LibreOffice has it; move: from its letters to ours */
typedef struct { int left, right, from, to, move; guint32 fill; gboolean on; } SheetTab;

static guint32
tab_scheme (GtkWidget *w, const gchar *name, guint32 otherwise)
{
  GdkRGBA c;
  if (!gtk_style_context_lookup_color (gtk_widget_get_style_context (w), name, &c))
    return otherwise;
  return 0xff000000u | (guint32) (c.red * 255 + .5) << 16 | (guint32) (c.green * 255 + .5) << 8 | (guint32) (c.blue * 255 + .5);
}

static guint32
tab_pixel (const guchar *d, int stride, int x, int y)
{
  return *(const guint32 *) (d + y * stride + x * 4) | 0xff000000u;
}

static gboolean
tab_stroke (const guchar *d, int stride, int x, int s, int w)
{
  int y;
  guint32 c = tab_pixel (d, stride, x, 6 * s), face = tab_pixel (d, stride, x, 0);
  if (c == TAB_BLACK || c == TAB_WHITE || c == face)            /* letters are black, and have black beside them */
    return FALSE;
  for (y = 6 * s; y < 9 * s; y++) {           /* at 2x it begins at 11, not at 10 */
    guint32 l = x > 0 ? tab_pixel (d, stride, x - 1, y) : face, r = x + 1 < w ? tab_pixel (d, stride, x + 1, y) : face;
    if (tab_pixel (d, stride, x, y) != c || (l != c && l != face) || (r != c && r != face))
      return FALSE;
  }
  return TRUE;
}

/* the boundaries, in pixels of the screen; returns the number of tabs */
static int
tab_read (const guchar *d, int stride, int w, int h, int s, SheetTab *tab, int max)
{
  int n = 0, x, start = 0, bar = -1, end = -1;
  guint32 now = tab_pixel (d, stride, 0, 0), c;
  /* where the sheet has the colour of the buttons (High Contrast Black) LibreOffice draws a coloured bar under the chosen tab */
  for (x = 0; x < w; x++) {
    c = tab_pixel (d, stride, x, h - 2 * s);
    if (bar < 0 && c != TAB_BG && c != TAB_SHADE && c != TAB_BLACK && c != TAB_WHITE)
      bar = x;
    if (bar >= 0 && end < 0 && c != tab_pixel (d, stride, bar, h - 2 * s)) {
      if (x - bar > 12 * s)
        end = x;
      else
        bar = -1;
    }
  }
  for (x = 1; x < w && n < max; x++) {
    gboolean stroke, edge = end > 0 && (x == bar || x == end);
    c = tab_pixel (d, stride, x, 0);
    stroke = tab_stroke (d, stride, x, s, w);
    if (c == now && !stroke && !edge)
      continue;
    if (x - start > 4 * s) {
      tab[n].left = start; tab[n].right = x; tab[n].fill = now; tab[n].on = end > 0 ? start == bar : now != TAB_BG; n++;
    }
    if (stroke)
      while (x + 1 < w && tab_stroke (d, stride, x + 1, s, w))
        x++;
    start = stroke ? x + 1 : x;
    now = tab_pixel (d, stride, MIN (start, w - 1), 0);
  }
  /* what is left: nothing behind the last tab, or a tab the window cuts off */
  if (n < max && start < w - 4 * s) {
    gboolean text = now != TAB_BG;
    int y;
    for (x = start; x < w && !text; x++)
      for (y = 4 * s; y < 14 * s && y < h && !text; y++)
        text = tab_pixel (d, stride, x, y) == TAB_BLACK;
    if (text) {
      tab[n].left = start; tab[n].right = w + 20 * s; tab[n].fill = now; tab[n].on = end > 0 ? start == bar : now != TAB_BG; n++;
    }
  }
  return n;
}

static void
tab_paint (const guchar *in, guchar *out, int stride, int w, int h, int s, const SheetTab *t)
{
  int x, y, last = h - s;
  int down = (t->on ? 1 : 2) * s;           /* LibreOffice sets the names higher than Excel */
  for (y = 0; y < h; y++) {
    int line = y / s;
    int a = t->left + (line / 2 - 4) * s, b = t->right + (4 - line / 2) * s;    /* the black pixel on each side */
    guint32 *o = (guint32 *) (out + y * stride);
    for (x = MAX (a, 0); x < b + s && x < w; x++) {
      guint32 c = t->fill;
      if (line == 0)
        c = !t->on ? TAB_SHADE : x < a + s || x >= b ? TAB_SHADE : t->fill;
      else if (x < a + s || x >= b)
        c = TAB_BLACK;
      else if (y >= last || (!t->on && x >= b - s))
        c = TAB_SHADE;
      else if (x < a + 2 * s)
        c = TAB_WHITE;
      else if (x > t->left && x < t->right - s && y >= down + s && y < last - s)
        c = x - t->move > t->from && x - t->move < MIN (t->to, w) ? tab_pixel (in, stride, x - t->move, y - down) : t->fill;
      o[x] = c;
    }
  }
}

/* a small raised box: white, face, grey and black at its right (and at the bottom when it lies) */
static void
tab_box (cairo_t *cr, int x, int y, int w, int h)
{
  const guint32 grey[3] = { TAB_WHITE, TAB_BG, TAB_SHADE };
  int i;
  cairo_set_source_rgb (cr, 0, 0, 0);
  cairo_rectangle (cr, x, y, w, h);
  cairo_fill (cr);
  for (i = 2; i >= 0; i--) {
    int left = i == 1, right = i == 2 ? 1 : 2;
    cairo_set_source_rgb (cr, (grey[i] >> 16 & 255) / 255., (grey[i] >> 8 & 255) / 255., (grey[i] & 255) / 255.);
    if (w < h)
      cairo_rectangle (cr, x + left, y + left, w - left - right, h - left);
    else
      cairo_rectangle (cr, x + left, y + left, w - left, h - left - right);
    cairo_fill (cr);
  }
}

static gboolean
tab_again (gpointer canvas)
{
  GtkWidget *box = g_object_get_data (canvas, "paneless-tabs");
  int x, y;
  g_object_set_data (canvas, "paneless-tabs-idle", NULL);
  if (box && gtk_widget_get_mapped (canvas) && gtk_widget_translate_coordinates (box, canvas, 0, 0, &x, &y))
    gtk_widget_queue_draw_area (canvas, x, y, gtk_widget_get_allocated_width (canvas) - x, gtk_widget_get_allocated_height (box));
  g_object_unref (canvas);
  return G_SOURCE_REMOVE;
}

static void
tab_ask (GtkWidget *canvas, guint ms)
{
  if (!g_object_get_data (G_OBJECT (canvas), "paneless-tabs-idle"))
    g_object_set_data (G_OBJECT (canvas), "paneless-tabs-idle",
                       GUINT_TO_POINTER (ms ? g_timeout_add (ms, tab_again, g_object_ref (canvas)) : g_idle_add (tab_again, g_object_ref (canvas))));
}

/* the whole row, and not only the box around several pieces */
static gboolean
tab_covered (cairo_t *cr, const GdkRectangle *r)
{
  cairo_rectangle_list_t *l = cairo_copy_clip_rectangle_list (cr);
  cairo_region_t *all = cairo_region_create ();
  gboolean yes;
  int i;
  for (i = 0; l->status == CAIRO_STATUS_SUCCESS && i < l->num_rectangles; i++) {
    cairo_rectangle_int_t p = { l->rectangles[i].x, l->rectangles[i].y, l->rectangles[i].width, l->rectangles[i].height };
    cairo_region_union_rectangle (all, &p);
  }
  yes = cairo_region_contains_rectangle (all, r) == CAIRO_REGION_OVERLAP_IN;
  cairo_region_destroy (all);
  cairo_rectangle_list_destroy (l);
  return yes;
}

/* for tab_mouse: the number, then left, right, from, to of each, in pixels of the window */
static void
tab_keep (GtkWidget *canvas, const SheetTab *tab, int n, int s)
{
  int *k = g_new (int, 1 + 4 * n), i;
  k[0] = n;
  for (i = 0; i < n; i++) {
    k[1 + 4 * i] = tab[i].left / s; k[2 + 4 * i] = tab[i].right / s;
    k[3 + 4 * i] = tab[i].from / s; k[4 + 4 * i] = tab[i].to / s;
  }
  g_object_set_data_full (G_OBJECT (canvas), "paneless-tabs-at", k, g_free);
}

/* from a place in the row to the one LibreOffice has there */
static gdouble
tab_theirs (GtkWidget *canvas, gdouble x)
{
  const int *k = g_object_get_data (G_OBJECT (canvas), "paneless-tabs-at");
  int i;
  if (!k || !k[0] || x < k[1])
    return x;
  for (i = 0; i < k[0]; i++, k += 4)
    if (x < k[2])
      return k[3] + 1 + (x - k[1]) * (k[4] - k[3] - 2) / MAX (1, k[2] - k[1]);
  return x + k[0] - k[-2];                      /* behind the last one */
}

/* the row under the pointer: its canvas, and where it begins */
static GtkWidget *
tab_row (GtkWidget *w, gdouble px, gdouble py, int *x)
{
  GtkWidget *canvas = GTK_IS_EVENT_BOX (w) ? gtk_bin_get_child (GTK_BIN (w)) : NULL, *box = canvas ? g_object_get_data (G_OBJECT (canvas), "paneless-tabs") : NULL;
  int y;
  if (!box || !gtk_widget_get_mapped (box) || !gtk_widget_translate_coordinates (box, w, gtk_widget_get_allocated_width (box), 0, x, &y)
      || px < *x || py < y || py >= y + gtk_widget_get_allocated_height (box))
    return NULL;
  return canvas;
}

/* The second press of a double click is kept back until the button is up again.  LibreOffice asks for the pointer once more when the field for the name
   appears, finds it beside the place we gave, and would take that for the beginning of a drag. */
static GdkEvent *tab_twice;

static gboolean
tab_again_now (gpointer w)
{
  GdkEvent *e = tab_twice;
  tab_twice = NULL;
  if (e && gtk_widget_get_mapped (w)) {
    gtk_widget_event (w, e);
    e->type = GDK_BUTTON_RELEASE;
    e->button.state |= GDK_BUTTON1_MASK;
    gtk_widget_event (w, e);
  }
  if (e)
    gdk_event_free (e);
  g_object_unref (w);
  return G_SOURCE_REMOVE;
}

static gboolean
tab_mouse (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *w = g_value_get_object (v), *canvas;
  GdkEvent *e = g_value_get_boxed (v + 1);
  gdouble px, py, by;
  int x;
  if (e && tab_twice && e->type == GDK_BUTTON_RELEASE && GTK_IS_EVENT_BOX (w) && e->any.window == tab_twice->any.window && !(e->button.state & GDK_MOD1_MASK)) {
    e->type = GDK_NOTHING;
    g_idle_add_full (G_PRIORITY_HIGH, tab_again_now, g_object_ref (w), NULL);
    return TRUE;
  }
  if (!e || !GTK_IS_EVENT_BOX (w) || e->any.window != gtk_widget_get_window (w) || !gdk_event_get_coords (e, &px, &py) || !(canvas = tab_row (w, px, py, &x)))
    return TRUE;
  by = x + tab_theirs (canvas, px - x) - px;
  if (e->type == GDK_MOTION_NOTIFY) {
    e->motion.x += by; e->motion.x_root += by;
  } else {                                      /* LibreOffice reckons from both where its window lies */
    e->button.x += by; e->button.x_root += by;
  }
  return TRUE;
}

/* a tab that is dragged to another place: widget, context, x, y, time */
static gboolean
tab_dragged (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *canvas;
  int x, px = g_value_get_int (v + 2);
  if ((canvas = tab_row (g_value_get_object (v), px, g_value_get_int (v + 3), &x)))
    g_value_set_int ((GValue *) v + 2, x + (int) tab_theirs (canvas, px - x));
  return TRUE;
}

/* the field for a new name lies where LibreOffice has the tab */
static gboolean
tab_name_place (gpointer w)
{
  GtkWidget *in = w, *canvas = gtk_widget_get_parent (w), *box = NULL;
  const int *k;
  while (canvas && !(box = g_object_get_data (G_OBJECT (canvas), "paneless-tabs"))) {
    in = canvas;
    canvas = gtk_widget_get_parent (canvas);
  }
  if (box && GTK_IS_FIXED (canvas) && (k = g_object_get_data (G_OBJECT (canvas), "paneless-tabs-at"))) {
    int x, y, bx, by, i, wide;
    gtk_container_child_get (GTK_CONTAINER (canvas), in, "x", &x, "y", &y, NULL);
    gtk_widget_translate_coordinates (box, canvas, gtk_widget_get_allocated_width (box), 0, &bx, &by);
    wide = gtk_widget_get_allocated_width (in);
    for (i = 0; i < k[0]; i++)
      if (x - bx + wide / 2 >= k[3 + 4 * i] && x - bx + wide / 2 < k[4 + 4 * i]) {
        gtk_widget_set_size_request (in, MIN (wide, k[2 + 4 * i] - k[1 + 4 * i] + 2), gtk_widget_get_allocated_height (in));
        gtk_fixed_move (GTK_FIXED (canvas), in, bx + k[1 + 4 * i] - 1, y);
        break;
      }
  }
  g_object_unref (w);
  return G_SOURCE_REMOVE;
}

static gboolean tab_busy;

static gboolean
tab_alone (GtkWidget *canvas, cairo_t *cr, gpointer data)       /* LibreOffice's picture without what lies on it */
{
  return tab_busy;
}

static void
tab_look (GtkWidget *w, gpointer found)
{
  GtkWidget **f = found;
  if (*f || !gtk_widget_get_visible (w))
    return;
  if (GTK_IS_BOX (w) && gtk_widget_get_mapped (w) && g_object_get_data (G_OBJECT (w), "paneless-seen"))
    *f = w;
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), tab_look, found);
}

/* A worksheet that is open for editing inside another one has a row of its own on the same canvas; when it is closed, the row of the workbook counts again */
static GtkWidget *
tab_buttons (GtkWidget *canvas)
{
  GtkWidget *box = g_object_get_data (G_OBJECT (canvas), "paneless-tabs"), *other = NULL;
  if (!box || (gtk_widget_get_mapped (box) && gtk_widget_is_ancestor (box, canvas)))
    return box;
  gtk_container_forall (GTK_CONTAINER (canvas), tab_look, &other);
  if (other)
    g_object_set_data_full (G_OBJECT (canvas), "paneless-tabs", g_object_ref (other), g_object_unref);
  return other;
}

static gboolean
tab_draw (GtkWidget *canvas, cairo_t *cr, gpointer data)
{
  GtkWidget *box = tab_buttons (canvas);
  GdkWindow *win = gtk_widget_get_window (canvas);
  GdkRectangle r, clip;
  cairo_surface_t *in, *out;
  SheetTab tab[128];
  cairo_t *c;
  GList *kids, *l;
  int s, n, i, x, y, w, h, stride, room = 0;

  if (tab_busy || !box || !win || !gtk_widget_get_mapped (box) || !gtk_widget_translate_coordinates (box, canvas, 0, 0, &r.x, &r.y))
    return FALSE;
  s = gtk_widget_get_scale_factor (canvas);
  tab_face = tab_scheme (box, "bg_color", 0xffd4d0c8u);
  tab_shade = tab_scheme (box, "border_shade", 0xff808080u);
  tab_ink = tab_scheme (box, "fg_color", 0xff000000u);
  tab_bright = tab_scheme (box, "border_bright", 0xffffffffu);
  r.x += gtk_widget_get_allocated_width (box);
  r.width = gtk_widget_get_allocated_width (canvas) - r.x;
  r.height = gtk_widget_get_allocated_height (box);
  kids = gtk_container_get_children (GTK_CONTAINER (canvas));
  for (l = kids; l; l = l->next) {              /* the scroll bar in the same row, and the box that splits the sheet at its end */
    GdkRectangle a;
    gtk_widget_get_allocation (l->data, &a);
    if (!gtk_widget_get_mapped (l->data) || a.y != r.y || a.height != r.height || a.x < r.x + 8 || a.width < 20)
      continue;
    if (a.x - r.x < r.width) {
      r.width = a.x - r.x;
      room = 5;
    }
    a.x += a.width;
    a.width = 5;
    if (gdk_cairo_get_clip_rectangle (cr, &clip) && gdk_rectangle_intersect (&clip, &a, NULL))
      tab_box (cr, a.x, a.y, 5, a.height);
  }
  g_list_free (kids);
  if (r.width < 8 || r.height < 14 || !gdk_cairo_get_clip_rectangle (cr, &clip) || !gdk_rectangle_intersect (&clip, &r, NULL))
    return FALSE;
  /* LibreOffice's own picture of the whole row, whatever part is being drawn now */
  w = r.width * s; h = r.height * s;
  in = cairo_image_surface_create (CAIRO_FORMAT_ARGB32, w, h);
  out = cairo_image_surface_create (CAIRO_FORMAT_ARGB32, w, h);
  cairo_surface_set_device_scale (in, s, s);
  cairo_surface_set_device_scale (out, s, s);
  c = cairo_create (in);
  cairo_translate (c, -r.x, -r.y);
  tab_busy = TRUE;
  gtk_widget_draw (gtk_widget_get_parent (canvas), c);          /* the event box around the canvas is what LibreOffice paints on */
  tab_busy = FALSE;
  cairo_destroy (c);
  cairo_surface_flush (in);
  cairo_surface_flush (out);
  stride = cairo_image_surface_get_stride (in);
  if (*(const guint32 *) (cairo_image_surface_get_data (in)) >> 24 != 0xff) {
    int tries = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (canvas), "paneless-tabs-tries"));
    if (tries < 50) {                           /* a new workbook: not painted yet */
      g_object_set_data (G_OBJECT (canvas), "paneless-tabs-tries", GINT_TO_POINTER (tries + 1));
      tab_ask (canvas, 40);
    }
    cairo_surface_destroy (in);
    cairo_surface_destroy (out);
    return FALSE;
  }
  g_object_set_data (G_OBJECT (canvas), "paneless-tabs-tries", NULL);
  n = tab_read (cairo_image_surface_get_data (in), stride, w, h, s, tab, G_N_ELEMENTS (tab));
  /* LibreOffice asks only for the tab that changed, and the slants reach into its neighbours: then the whole row once more */
  {
    guint sum = 5381;
    const guint32 *p = (const guint32 *) cairo_image_surface_get_data (in);
    for (i = 0; i < w * h; i++)
      sum = sum * 33 ^ p[i];
    if (tab_covered (cr, &r))
      g_object_set_data (G_OBJECT (canvas), "paneless-tabs-sum", GUINT_TO_POINTER (sum));
    else if (GPOINTER_TO_UINT (g_object_get_data (G_OBJECT (canvas), "paneless-tabs-sum")) != sum)
      tab_ask (canvas, 0);
  }
  for (i = 1; i < n; i++)
    if (tab[i].left > tab[i - 1].right + 2 * s) {       /* LibreOffice is not ready with its picture: tabs lie side by side */
      n = 0;
      tab_ask (canvas, 40);
    }
  if (n > 0) {
    guchar *d = cairo_image_surface_get_data (out);
    for (y = 0; y < h; y++)
      for (x = 0; x < w; x++)
        *(guint32 *) (d + y * stride + x * 4) = y < s && x < w - (room ? room + 1 : 0) * s ? TAB_SHADE : TAB_BG;
    for (i = 0; i < n; i++) {
      gboolean cut = tab[i].right > w;
      tab[i].from = tab[i].left; tab[i].to = tab[i].right;
      tab[i].left += (TAB_FIRST - TAB_LESS * i) * s;
      if (!cut)
        tab[i].right += (TAB_FIRST - TAB_LESS * (i + 1)) * s;
      tab[i].move = (TAB_FIRST - TAB_LESS * i - (tab[i].on ? 7 : 6)) * s;
    }
    tab_keep (canvas, tab, n, s);
    for (i = n - 1; i >= 0; i--)
      if (!tab[i].on)
        tab_paint (cairo_image_surface_get_data (in), d, stride, w, h, s, &tab[i]);
    for (i = n - 1; i >= 0; i--)
      if (tab[i].on)
        tab_paint (cairo_image_surface_get_data (in), d, stride, w, h, s, &tab[i]);
    cairo_surface_mark_dirty (out);
    cairo_save (cr);
    kids = gtk_container_get_children (GTK_CONTAINER (canvas));
    cairo_set_fill_rule (cr, CAIRO_FILL_RULE_EVEN_ODD);
    cairo_new_path (cr);
    gdk_cairo_rectangle (cr, &r);
    for (l = kids; l; l = l->next) {
      GdkRectangle a;
      if (!gtk_widget_get_mapped (l->data))
        continue;
      gtk_widget_get_allocation (l->data, &a);
      if (gdk_rectangle_intersect (&a, &r, &a))
        gdk_cairo_rectangle (cr, &a);
    }
    g_list_free (kids);
    cairo_clip (cr);
    cairo_set_source_surface (cr, out, r.x, r.y);
    cairo_pattern_set_filter (cairo_get_source (cr), CAIRO_FILTER_NEAREST);
    cairo_paint (cr);
    if (room)
      tab_box (cr, r.x + r.width - room, r.y + 1, room, r.height - 1);
    cairo_restore (cr);
  }
  cairo_surface_destroy (in);
  cairo_surface_destroy (out);
  return FALSE;
}

/* Excel lets the name be typed in the tab itself after a double click; LibreOffice does so with Alt and one click, and opens a box otherwise */
static gboolean
tab_click (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  static guint32 before;
  static gdouble bx, by;
  GtkWidget *w = g_value_get_object (v), *canvas, *box;
  GdkEventButton *e = g_value_get_boxed (v + 1);
  GtkSettings *set;
  int x, y, ms = 400, far = 5;
  if (!e || e->type != GDK_BUTTON_PRESS || e->button != 1 || !GTK_IS_EVENT_BOX (w))
    return TRUE;
  canvas = gtk_bin_get_child (GTK_BIN (w));
  box = canvas ? g_object_get_data (G_OBJECT (canvas), "paneless-tabs") : NULL;
  if (!box || !gtk_widget_get_mapped (box) || e->window != gtk_widget_get_window (w)
      || !gtk_widget_translate_coordinates (box, w, gtk_widget_get_allocated_width (box), 0, &x, &y)
      || e->x < x || e->y < y || e->y >= y + gtk_widget_get_allocated_height (box) || (e->state & gtk_accelerator_get_default_mod_mask ()))
    return TRUE;
  set = gtk_widget_get_settings (w);
  g_object_get (set, "gtk-double-click-time", &ms, "gtk-double-click-distance", &far, NULL);
  if (before && e->time - before < (guint) ms && ABS (e->x - bx) <= far && ABS (e->y - by) <= far) {
    g_clear_pointer (&tab_twice, gdk_event_free);
    tab_twice = gdk_event_copy ((GdkEvent *) e);
    tab_twice->button.state |= GDK_MOD1_MASK;
    e->type = GDK_NOTHING;
    before = 0;
  } else {
    before = e->time; bx = e->x; by = e->y;
  }
  return TRUE;
}

/* the field for a new name: no frame, and LibreOffice's fixed letter colour goes, or a selected name would be black on black */
static gboolean
tab_colour (PangoAttribute *a, gpointer data)
{
  return a->klass->type == PANGO_ATTR_FOREGROUND;
}

static void
tab_name (gpointer w, GParamSpec *p, gpointer data)
{
  static gboolean busy;
  PangoAttrList *l = gtk_entry_get_attributes (w), *gone;
  if (!g_object_get_data (w, "paneless-tabname")) {
    g_object_set_data (w, "paneless-tabname", w);
    gtk_style_context_add_class (gtk_widget_get_style_context (w), "paneless-tabname");
    g_signal_connect (w, "notify::attributes", G_CALLBACK (tab_name), NULL);
    g_idle_add (tab_name_place, g_object_ref (w));
  }
  if (!l || busy)
    return;
  l = pango_attr_list_copy (l);
  gone = pango_attr_list_filter (l, tab_colour, NULL);
  if (gone) {
    busy = TRUE;
    gtk_entry_set_attributes (w, l);
    busy = FALSE;
    pango_attr_list_unref (gone);
  }
  pango_attr_list_unref (l);
}

/* `box` holds the four buttons beside the tabs (svt/ui/tabbuttons.ui) */
static void
sheet_tabs (GtkWidget *box)
{
  GtkWidget *w = box;
  if (g_object_get_data (G_OBJECT (box), "paneless-seen"))
    return;
  while (w && !g_str_equal (G_OBJECT_TYPE_NAME (w), "OOoFixed"))
    w = gtk_widget_get_parent (w);
  if (!w)
    return;
  g_object_set_data (G_OBJECT (box), "paneless-seen", w);
  if (!g_object_get_data (G_OBJECT (w), "paneless-tabs-on")) {
    g_object_set_data (G_OBJECT (w), "paneless-tabs-on", w);
    g_signal_connect (w, "draw", G_CALLBACK (tab_alone), NULL);
    g_signal_connect_after (w, "draw", G_CALLBACK (tab_draw), NULL);
  }
  g_object_set_data_full (G_OBJECT (w), "paneless-tabs", g_object_ref (box), g_object_unref);
}
