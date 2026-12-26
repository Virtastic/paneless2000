/* Excel 2000's slanted sheet tabs. LibreOffice paints flat ones on the canvas of the whole window; right after it this pass reads where they lie
   (a change of colour in the third line, or a grey stroke between two of them), keeps what stands in them and draws the shapes measured on
   office-excel/refs/excel2000-empty-sheet-versionmuseum.gif: edges one pixel to the side every two lines, each tab over its right neighbour, the chosen one over
   both. Children of the canvas (the field for a new name) are left alone. Anything it cannot read stays as LibreOffice painted it. */

#define TAB_BG 0xffd4d0c8u
#define TAB_SHADE 0xff808080u
#define TAB_BLACK 0xff000000u
#define TAB_WHITE 0xffffffffu

typedef struct { int left, right; guint32 fill; } SheetTab;

static guint32
tab_pixel (const guchar *d, int stride, int x, int y)
{
  return *(const guint32 *) (d + y * stride + x * 4) | 0xff000000u;
}

static gboolean
tab_stroke (const guchar *d, int stride, int x, int s, int h)
{
  int from = 6 * s, to = MIN (13 * s, h), y;
  guint32 c = tab_pixel (d, stride, x, from);
  if (c == TAB_BLACK || c == TAB_WHITE || c == tab_pixel (d, stride, x, 2 * s))         /* letters are black; a stroke does not reach the top */
    return FALSE;
  for (y = from; y < to; y++)
    if (tab_pixel (d, stride, x, y) != c)
      return FALSE;
  return TRUE;
}

/* the boundaries, in pixels of the screen; returns the number of tabs */
static int
tab_read (const guchar *d, int stride, int w, int h, int s, SheetTab *tab, int max)
{
  int n = 0, x, start = 0;
  guint32 now = tab_pixel (d, stride, 0, 2 * s);
  for (x = 1; x < w && n < max; x++) {
    guint32 c = tab_pixel (d, stride, x, 2 * s);
    gboolean stroke = tab_stroke (d, stride, x, s, h);
    if (c == now && !stroke)
      continue;
    if (x - start > 4 * s) {
      tab[n].left = start; tab[n].right = x; tab[n].fill = now; n++;
    }
    if (stroke)
      while (x + 1 < w && tab_stroke (d, stride, x + 1, s, h))
        x++;
    start = stroke ? x + 1 : x;
    now = tab_pixel (d, stride, MIN (start, w - 1), 2 * s);
  }
  /* what is left: nothing behind the last tab, or a tab the window cuts off */
  if (n < max && start < w - 4 * s) {
    gboolean text = now != TAB_BG;
    int y;
    for (x = start; x < w && !text; x++)
      for (y = 4 * s; y < 14 * s && y < h && !text; y++)
        text = tab_pixel (d, stride, x, y) == TAB_BLACK;
    if (text) {
      tab[n].left = start; tab[n].right = w + 20 * s; tab[n].fill = now; n++;
    }
  }
  return n;
}

static void
tab_paint (const guchar *in, guchar *out, int stride, int w, int h, int s, const SheetTab *t)
{
  int x, y, last = h - s, lines = h / s;
  for (y = 0; y < h; y++) {
    int line = y / s, half = lines / 4;
    int a = t->left + (line / 2 - half) * s, b = t->right + (half - line / 2) * s;       /* the black pixel on each side */
    guint32 *o = (guint32 *) (out + y * stride);
    for (x = MAX (a, 0); x < b + s && x < w; x++) {
      guint32 c = t->fill;
      if (x < a + s || x >= b)
        c = TAB_BLACK;
      else if (y >= last)
        c = TAB_SHADE;
      else if (x < a + 2 * s)
        c = TAB_WHITE;
      else if (x > t->left && x < t->right && y >= s && y < last - 3 * s)
        c = tab_pixel (in, stride, x, y);
      o[x] = c;
    }
  }
}

static gboolean
tab_again (gpointer canvas)
{
  GtkWidget *box = g_object_get_data (canvas, "ment2k-tabs");
  int x, y;
  g_object_set_data (canvas, "ment2k-tabs-idle", NULL);
  if (box && gtk_widget_get_mapped (canvas) && gtk_widget_translate_coordinates (box, canvas, 0, 0, &x, &y))
    gtk_widget_queue_draw_area (canvas, x, y, gtk_widget_get_allocated_width (canvas) - x, gtk_widget_get_allocated_height (box));
  g_object_unref (canvas);
  return G_SOURCE_REMOVE;
}

static void
tab_ask (GtkWidget *canvas, guint ms)
{
  if (!g_object_get_data (G_OBJECT (canvas), "ment2k-tabs-idle"))
    g_object_set_data (G_OBJECT (canvas), "ment2k-tabs-idle",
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

static gboolean
tab_draw (GtkWidget *canvas, cairo_t *cr, gpointer data)
{
  static gboolean busy;
  GtkWidget *box = g_object_get_data (G_OBJECT (canvas), "ment2k-tabs");
  GdkWindow *win = gtk_widget_get_window (canvas);
  GdkRectangle r, clip;
  cairo_surface_t *in, *out;
  SheetTab tab[128];
  cairo_t *c;
  GList *kids, *l;
  int s, n, i, x, y, w, h, stride;

  if (busy || !box || !win || !gtk_widget_get_mapped (box) || !gtk_widget_translate_coordinates (box, canvas, 0, 0, &r.x, &r.y))
    return FALSE;
  s = gtk_widget_get_scale_factor (canvas);
  r.x += gtk_widget_get_allocated_width (box);
  r.width = gtk_widget_get_allocated_width (canvas) - r.x;
  r.height = gtk_widget_get_allocated_height (box);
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
  busy = TRUE;
  gtk_widget_draw (gtk_widget_get_parent (canvas), c);          /* the event box around the canvas is what LibreOffice paints on */
  busy = FALSE;
  cairo_destroy (c);
  cairo_surface_flush (in);
  cairo_surface_flush (out);
  stride = cairo_image_surface_get_stride (in);
  if (*(const guint32 *) (cairo_image_surface_get_data (in) + 2 * s * stride) >> 24 != 0xff) {
    int tries = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (canvas), "ment2k-tabs-tries"));
    if (tries < 50) {                           /* a new workbook: not painted yet */
      g_object_set_data (G_OBJECT (canvas), "ment2k-tabs-tries", GINT_TO_POINTER (tries + 1));
      tab_ask (canvas, 40);
    }
    cairo_surface_destroy (in);
    cairo_surface_destroy (out);
    return FALSE;
  }
  g_object_set_data (G_OBJECT (canvas), "ment2k-tabs-tries", NULL);
  n = tab_read (cairo_image_surface_get_data (in), stride, w, h, s, tab, G_N_ELEMENTS (tab));
  /* LibreOffice asks only for the tab that changed, and the slants reach into its neighbours: then the whole row once more */
  {
    guint sum = 5381;
    const guint32 *p = (const guint32 *) cairo_image_surface_get_data (in);
    for (i = 0; i < w * h; i++)
      sum = sum * 33 ^ p[i];
    if (tab_covered (cr, &r))
      g_object_set_data (G_OBJECT (canvas), "ment2k-tabs-sum", GUINT_TO_POINTER (sum));
    else if (GPOINTER_TO_UINT (g_object_get_data (G_OBJECT (canvas), "ment2k-tabs-sum")) != sum)
      tab_ask (canvas, 0);
  }
  if (n > 0) {
    guchar *d = cairo_image_surface_get_data (out);
    for (y = 0; y < h; y++)
      for (x = 0; x < w; x++)
        *(guint32 *) (d + y * stride + x * 4) = TAB_BG;
    if (tab[0].left < 5 * s)
      tab[0].left += 5 * s;                     /* the first one begins at the buttons, not under them */
    for (i = n - 1; i >= 0; i--)
      if (tab[i].fill == TAB_BG)
        tab_paint (cairo_image_surface_get_data (in), d, stride, w, h, s, &tab[i]);
    for (i = n - 1; i >= 0; i--)
      if (tab[i].fill != TAB_BG)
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
  box = canvas ? g_object_get_data (G_OBJECT (canvas), "ment2k-tabs") : NULL;
  if (!box || !gtk_widget_get_mapped (box) || e->window != gtk_widget_get_window (w)
      || !gtk_widget_translate_coordinates (box, w, gtk_widget_get_allocated_width (box), 0, &x, &y)
      || e->x < x || e->y < y || e->y >= y + gtk_widget_get_allocated_height (box) || (e->state & gtk_accelerator_get_default_mod_mask ()))
    return TRUE;
  set = gtk_widget_get_settings (w);
  g_object_get (set, "gtk-double-click-time", &ms, "gtk-double-click-distance", &far, NULL);
  if (before && e->time - before < (guint) ms && ABS (e->x - bx) <= far && ABS (e->y - by) <= far) {
    e->state |= GDK_MOD1_MASK;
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
  if (!g_object_get_data (w, "ment2k-tabname")) {
    g_object_set_data (w, "ment2k-tabname", w);
    gtk_style_context_add_class (gtk_widget_get_style_context (w), "ment2k-tabname");
    g_signal_connect (w, "notify::attributes", G_CALLBACK (tab_name), NULL);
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
  if (g_object_get_data (G_OBJECT (box), "ment2k-seen"))
    return;
  while (w && !g_str_equal (G_OBJECT_TYPE_NAME (w), "OOoFixed"))
    w = gtk_widget_get_parent (w);
  if (!w)
    return;
  g_object_set_data (G_OBJECT (box), "ment2k-seen", w);
  if (!g_object_get_data (G_OBJECT (w), "ment2k-tabs-on")) {
    g_object_set_data (G_OBJECT (w), "ment2k-tabs-on", w);
    g_signal_connect_after (w, "draw", G_CALLBACK (tab_draw), NULL);
  }
  g_object_set_data_full (G_OBJECT (w), "ment2k-tabs", g_object_ref (box), g_object_unref);
}
