/* paneless-officedlg.c - GTK3 module, active only inside LibreOffice (soffice.bin): the last details of the Office 2000 boxes
 * that a .ui file or a message catalogue cannot do, because Word, Excel and PowerPoint share one file.
 *   - "Do you want to save the changes...": title and wording of the program the document belongs to
 *   - Options box: title "Options"
 *   - font size boxes show "12", not "12 pt" (field and list; LibreOffice reads both)
 *   - Find and Replace: the result line is plain text, without the blue bar, the blue "i" and the red cross
 *   - message boxes with one text have no empty second line
 *   - Y and N answer that question
 *   - Print box: laid out as Word 2000's (refs/word2000-print-csun.gif); LibreOffice's own controls are only moved, what Word
 *     did not show there is behind Options...; Status, Type, Where and Comment come from CUPS; grey = LibreOffice cannot do it
 *   - group boxes with an etched frame and plain captions, OK before Cancel, no search field in the Options box
 *   - the window without a document: an empty grey workspace instead of LibreOffice's Start Center
 *   - tooltips: the New button's own text instead of "private:factory/swriter", no shortcut keys (off by default in Office 2000)
 *   - About box (cui/ui/aboutdialog.ui is ours): name, icon, user and LibreOffice's real version
 * It never changes a button or what it does.
 * PANELESS_OFFICEDLG=0 turns it off. Build (needs GTK 3 headers, a built copy is shipped):
 *   gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-officedlg.so paneless-officedlg.c
 */
#include <gtk/gtk.h>
#include <gmodule.h>
#include <gdk/gdkx.h>
#include <atk/atk.h>
#include <stdlib.h>
#include <string.h>

static const gchar *
id_of (gpointer w)
{
  const gchar *n = GTK_IS_BUILDABLE (w) ? gtk_buildable_get_name (GTK_BUILDABLE (w)) : NULL;
  return n ? n : "";
}

static int last_program (void);
static const gchar *app_names[] = { "Microsoft Word", "Microsoft Excel", "Microsoft PowerPoint" };

static const gchar *
program_of (GtkWindow *dialog)
{
  static const gchar *names[] = { "Microsoft Word", "Microsoft Excel", "Microsoft PowerPoint" };
  GtkWindow *p = dialog;
  for (int depth = 0; depth < 8 && p && (p = gtk_window_get_transient_for (p)); depth++) {
    const gchar *t = gtk_window_get_title (p);
    /* "Document1 - Microsoft Word", but "Microsoft Excel - Book1": a file may itself be called "Microsoft Word" */
    if (g_str_has_prefix (id_of (p), "DocRecovery"))         /* after a crash there is no window of the program yet */
      return app_names[last_program ()];
    if (t && (g_str_has_suffix (t, " - Microsoft Word") || g_str_equal (t, names[0])))      /* the latter: no document open */
      return names[0];
    for (int i = 1; t && i < 3; i++)
      if (g_str_has_prefix (t, names[i]))
        return names[i];
  }
  return NULL;
}

/* GTK lays a message box out inside its "show", before any hook of ours: so this runs while LibreOffice fills the box in.
 * The .ui file has Word's text (real one: refs/word2000-close-question-csun.gif):
 * Word: ...the changes you made to Document1?      Excel, PowerPoint: ...the changes you made to 'Book1'?
 * The name may still be LibreOffice's placeholder $(DOC) here; it is filled in afterwards, between our quotes. */
static void
save_question (GtkWindow *w, GParamSpec *p, gpointer d)
{
  static const gchar head[] = "Do you want to save the changes you made to ";
  const gchar *app = program_of (w);
  gchar *text = NULL;
  if (!app)
    return;
  if (g_strcmp0 (gtk_window_get_title (w), app))
    gtk_window_set_title (w, app);
  if (g_str_equal (app, "Microsoft Word") || g_object_get_data (G_OBJECT (w), "paneless-quoted"))
    return;
  g_object_get (w, "text", &text, NULL);
  if (text && g_str_has_prefix (text, head) && g_str_has_suffix (text, "?") && strlen (text) > sizeof head) {
    gchar *name = g_strndup (text + sizeof head - 1, strlen (text) - (sizeof head - 1) - 1);
    gchar *ours = g_strdup_printf ("%s'%s'?", head, name);
    g_object_set_data (G_OBJECT (w), "paneless-quoted", w);
    g_object_set (w, "text", ours, NULL);
    g_free (ours);
    g_free (name);
  }
  g_free (text);
}

static void
options_title (GtkWindow *w, GParamSpec *p, gpointer d)
{
  if (g_strcmp0 (gtk_window_get_title (w), "Options"))
    gtk_window_set_title (w, "Options");
}

/* "10.5 pt" -> "10.5"; NULL = not such a text */
static gchar *
bare_size (const gchar *t)
{
  gsize n = t ? strspn (t, "0123456789.,") : 0;
  return n && n < 8 && !strcmp (t + n, " pt") ? g_strndup (t, n) : NULL;
}

static gboolean
in_size_box (GtkWidget *w)
{
  for (int i = 0; w && i < 5; i++, w = gtk_widget_get_parent (w))
    if (g_str_equal (id_of (w), "fontsizecombobox") || g_str_equal (id_of (w), "FontSizeBox"))
      return TRUE;
  return FALSE;
}

static gboolean
on_changed (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  gpointer w = g_value_get_object (v);
  if (GTK_IS_ENTRY (w)) {
    gchar *s = bare_size (gtk_entry_get_text (w));
    if (s && in_size_box (w)) {
      int pos = gtk_editable_get_position (GTK_EDITABLE (w));
      gtk_entry_set_text (w, s);
      gtk_editable_set_position (GTK_EDITABLE (w), pos);
    }
    g_free (s);
  }
  return TRUE;
}

static void
cell_text (GObject *cell, GParamSpec *p, gpointer d)
{
  gchar *t = NULL, *s;
  g_object_get (cell, "text", &t, NULL);
  if ((s = bare_size (t)))
    g_object_set (cell, "text", s, NULL);
  g_free (s);
  g_free (t);
}

/* the list of a size box: only what is drawn changes, LibreOffice's own rows keep "12 pt" */
static void
size_list (GtkTreeView *tv)
{
  GtkTreeModel *m = gtk_tree_view_get_model (tv);
  GtkTreeIter it;
  if (!m || g_object_get_data (G_OBJECT (tv), "paneless-size") || !gtk_tree_model_get_iter_first (m, &it))
    return;
  gboolean yes = FALSE;
  for (int c = 0; c < gtk_tree_model_get_n_columns (m) && !yes; c++)
    if (gtk_tree_model_get_column_type (m, c) == G_TYPE_STRING) {
      gchar *t = NULL, *s;
      gtk_tree_model_get (m, &it, c, &t, -1);
      yes = (s = bare_size (t)) != NULL;
      g_free (s);
      g_free (t);
    }
  if (!yes)
    return;
  g_object_set_data (G_OBJECT (tv), "paneless-size", tv);
  GList *cols = gtk_tree_view_get_columns (tv);
  for (GList *l = cols; l; l = l->next) {
    GList *cells = gtk_cell_layout_get_cells (l->data);
    for (GList *k = cells; k; k = k->next)
      if (GTK_IS_CELL_RENDERER_TEXT (k->data))
        g_signal_connect (k->data, "notify::text", G_CALLBACK (cell_text), NULL);
    g_list_free (cells);
  }
  g_list_free (cols);
}

static void
plain (GtkWidget *w, gpointer d)
{
  static GtkCssProvider *css;
  if (!css) {
    css = gtk_css_provider_new ();
    gtk_css_provider_load_from_data (css, "* { background: none; background-color: transparent; border: none; color: #000; }", -1, NULL);
  }
  gtk_style_context_add_provider (gtk_widget_get_style_context (w), GTK_STYLE_PROVIDER (css), 10000);
  if (g_str_equal (id_of (w), "searchicon")) {
    gtk_widget_set_no_show_all (w, TRUE);
    gtk_widget_set_opacity (w, 0);
    gtk_image_clear (GTK_IMAGE (w));
    g_object_set (w, "margin-start", 0, "margin-end", 0, NULL);
  }
  if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), plain, NULL);
}

/* Y and N answer the question, as in every Windows message box: they press the button with that underlined letter. keys/ does
 * this for all other programs but stays out of LibreOffice. Same guard as there: a letter still meant for the document must
 * not throw the work away, so nothing counts until the box has had the focus and the keyboard has been quiet for 500 ms. */
static void
quiet_from_now (GtkWidget *w)
{
  gint64 *t = g_new (gint64, 1);
  *t = g_get_monotonic_time ();
  g_object_set_data_full (G_OBJECT (w), "paneless-quiet", t, g_free);
}

static gboolean
box_focus (GtkWidget *w, GdkEvent *ev, gpointer d)
{
  quiet_from_now (w);
  return FALSE;
}

static gboolean
box_key (GtkWidget *w, GdkEventKey *ev, gpointer d)
{
  gint64 *t = g_object_get_data (G_OBJECT (w), "paneless-quiet");
  guint k = gdk_keyval_to_lower (ev->keyval);
  if ((ev->state & gtk_accelerator_get_default_mod_mask () & ~GDK_SHIFT_MASK) || !g_unichar_isalnum (gdk_keyval_to_unicode (k)))
    return FALSE;
  if (!t || g_get_monotonic_time () - *t < 500 * 1000) {
    quiet_from_now (w);
    return TRUE;
  }
  gtk_window_mnemonic_activate (GTK_WINDOW (w), k, gtk_window_get_mnemonic_modifier (GTK_WINDOW (w)));
  return TRUE;
}

/* Find and Replace: no red cross in the field; the line below says it */
static void
no_cross (GObject *entry, GParamSpec *p, gpointer d)
{
  if (gtk_entry_get_icon_storage_type (GTK_ENTRY (entry), GTK_ENTRY_ICON_SECONDARY) != GTK_IMAGE_EMPTY)
    gtk_entry_set_icon_from_icon_name (GTK_ENTRY (entry), GTK_ENTRY_ICON_SECONDARY, NULL);
}

/* ---- Office 2000 layout: only places, frames and captions change; every control stays LibreOffice's own object ---- */
static void
group_look (GtkWidget *f, GtkWidget *c)
{
  gtk_frame_set_shadow_type (GTK_FRAME (f), GTK_SHADOW_ETCHED_IN);
  gtk_frame_set_label_align (GTK_FRAME (f), 0, 0.5);
  gtk_style_context_add_class (gtk_widget_get_style_context (f), "paneless-group");
  gtk_widget_set_margin_start (c, MAX (8, gtk_widget_get_margin_start (c)));
  gtk_widget_set_margin_end (c, 8);
  gtk_widget_set_margin_bottom (c, 8);
}

static void
group_box (GtkWidget *f)
{
  GtkWidget *l = gtk_frame_get_label_widget (GTK_FRAME (f)), *c = gtk_bin_get_child (GTK_BIN (f));
  if (!GTK_IS_LABEL (l) || !gtk_label_get_attributes (GTK_LABEL (l)) || !c || !GTK_IS_DIALOG (gtk_widget_get_toplevel (f)))
    return;                     /* LibreOffice's group captions are the labels with bold attributes */
  gtk_label_set_attributes (GTK_LABEL (l), NULL);
  group_look (f, c);
}

static void
group_boxes (GtkWidget *w, gpointer d)
{
  if (GTK_IS_FRAME (w))
    group_box (w);
  else if (GTK_IS_LABEL (w) && gtk_label_get_attributes (GTK_LABEL (w))) {      /* "Find:" and other bold captions */
    PangoAttrIterator *i = pango_attr_list_get_iterator (gtk_label_get_attributes (GTK_LABEL (w)));
    PangoAttribute *a = pango_attr_iterator_get (i, PANGO_ATTR_WEIGHT);
    gboolean bold = a && ((PangoAttrInt *) a)->value > PANGO_WEIGHT_NORMAL;
    pango_attr_iterator_destroy (i);
    if (bold && !GTK_IS_FRAME (gtk_widget_get_parent (w)))
      gtk_label_set_attributes (GTK_LABEL (w), NULL);
  }
  if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), group_boxes, NULL);
}

static gboolean
fit (gpointer w)
{
  gtk_window_resize (GTK_WINDOW (w), 1, 1);           /* as small as its content */
  g_object_unref (w);
  return G_SOURCE_REMOVE;
}

/* "Cancel, OK" -> "OK, Cancel" (and Apply, Reset behind them) */
static void
ok_first (GtkWidget *box)
{
  static const char *const order[] = { "ok", "cancel", "apply", "reset" };
  GList *l, *all = gtk_container_get_children (GTK_CONTAINER (box));
  gboolean ok = FALSE, cancel = FALSE;
  for (l = all; l; l = l->next) {
    ok |= g_str_equal (id_of (l->data), "ok");
    cancel |= g_str_equal (id_of (l->data), "cancel");
  }
  if (ok && cancel)
    for (guint i = 0; i < G_N_ELEMENTS (order); i++)
      for (l = all; l; l = l->next)
        if (g_str_equal (id_of (l->data), order[i]))
          gtk_box_reorder_child (GTK_BOX (box), l->data, -1);
  g_list_free (all);
}

static void
collect (GtkWidget *w, gpointer ids)
{
  if (*id_of (w) && !g_hash_table_contains (ids, id_of (w)))
    g_hash_table_insert (ids, g_strdup (id_of (w)), w);
  if (g_str_equal (id_of (w), "customcontents"))
    return;                     /* the program's own page uses some of the same names */
  if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), collect, ids);
}

static void
put (GtkWidget *grid, GtkWidget *w, int x, int y, int wide)
{
  GtkWidget *old = gtk_widget_get_parent (w);
  g_object_ref (w);
  if (old)
    gtk_container_remove (GTK_CONTAINER (old), w);
  gtk_grid_attach (GTK_GRID (grid), w, x, y, wide, 1);
  g_object_unref (w);
}

/* LibreOffice draws its own box in place of each combo box and keeps the hidden original inside it: move the whole box */
static GtkWidget *
combo (GtkWidget *w)
{
  GtkWidget *up = gtk_widget_get_parent (w);
  return up && GTK_IS_COMBO_BOX (w) && !gtk_widget_get_visible (w) && GTK_IS_BOX (up) && g_str_equal (id_of (up), "box") ? up : w;
}

static GtkWidget *
new_grid (void)
{
  GtkWidget *g = gtk_grid_new ();
  gtk_grid_set_row_spacing (GTK_GRID (g), 5);
  gtk_grid_set_column_spacing (GTK_GRID (g), 8);
  gtk_widget_show (g);
  return g;
}

static GtkWidget *
new_label (const char *t)
{
  GtkWidget *l = gtk_label_new (t);
  gtk_label_set_xalign (GTK_LABEL (l), 0);
  gtk_widget_show (l);
  return l;
}

static void
fill (GtkWidget *frame, GtkWidget *child, const char *caption)     /* the old content must be empty by now */
{
  GtkWidget *old = gtk_bin_get_child (GTK_BIN (frame)), *l = gtk_frame_get_label_widget (GTK_FRAME (frame));
  if (old)
    gtk_widget_hide (old), g_object_ref (old), gtk_container_remove (GTK_CONTAINER (frame), old),
    g_object_set_data_full (G_OBJECT (frame), "paneless-old", old, g_object_unref);     /* LibreOffice may still point at it */
  gtk_container_add (GTK_CONTAINER (frame), child);
  if (GTK_IS_LABEL (l)) {
    gtk_label_set_text (GTK_LABEL (l), caption);
    gtk_label_set_attributes (GTK_LABEL (l), NULL);
  }
  group_look (frame, child);
}

/* ---- the "?" button of the title bar (helpbtn/, same rules and same yellow box as paneless_helpbtn.py): the next click on
 * something shows what it is for. The texts are LibreOffice's own descriptions, or the ones given with "paneless-help" ---- */
typedef struct { GtkWidget *win; GdkSeat *seat; gulong event; guint again; } Help;
enum { SH = 6, HL = 20, HT = 7, HR = 11, HB = 9 };

static void
collect_child (GtkWidget *w, GList **kids)
{
  *kids = g_list_prepend (*kids, w);
}

static GtkWidget *
widget_at (GtkWidget *win, GtkWidget *in, int x, int y)
{
  GtkWidget *best = in;
  GList *kids = NULL;
  if (!GTK_IS_CONTAINER (in))
    return in;
  gtk_container_forall (GTK_CONTAINER (in), (GtkCallback) collect_child, &kids);
  for (GList *k = kids; k; k = k->next) {
    int cx, cy;
    if (gtk_widget_get_mapped (k->data) && gtk_widget_translate_coordinates (k->data, win, 0, 0, &cx, &cy) && x >= cx && y >= cy &&
        x < cx + gtk_widget_get_allocated_width (k->data) && y < cy + gtk_widget_get_allocated_height (k->data))
      best = widget_at (win, k->data, x, y);
  }
  g_list_free (kids);
  return best;
}

static const char *
help_text (GtkWidget *w)
{
  for (; w && !GTK_IS_WINDOW (w); w = gtk_widget_get_parent (w)) {
    const char *t = g_object_get_data (G_OBJECT (w), "paneless-help");
    GtkWidget *to = GTK_IS_LABEL (w) ? gtk_label_get_mnemonic_widget (GTK_LABEL (w)) : NULL;
    if (!t && to)
      t = g_object_get_data (G_OBJECT (to), "paneless-help");
    if (!t || !*t)
      t = atk_object_get_description (gtk_widget_get_accessible (w));
    if ((!t || !*t) && to)
      t = atk_object_get_description (gtk_widget_get_accessible (to));
    if (t && *t)
      return t;
  }
  return "No Help topic is associated with this item.";
}

static gboolean
help_draw (GtkWidget *w, cairo_t *cr, PangoLayout *l)
{
  int bw = gtk_widget_get_allocated_width (w) - SH, bh = gtk_widget_get_allocated_height (w) - SH;
  GdkPixbuf *back = g_object_get_data (G_OBJECT (w), "back");
  if (back) {
    double k = (double) (bw + SH) / gdk_pixbuf_get_width (back);
    cairo_save (cr);
    cairo_scale (cr, k, k);
    gdk_cairo_set_source_pixbuf (cr, back, 0, 0);
    cairo_pattern_set_filter (cairo_get_source (cr), CAIRO_FILTER_NEAREST);
    cairo_paint (cr);
    cairo_restore (cr);
  }
  cairo_set_source_rgb (cr, 0, 0, 0);
  for (int y = SH; y < bh + SH; y++)
    for (int x = y < bh ? bw : SH; x < bw + SH; x++)
      if ((x + y) % 2 == 0)
        cairo_rectangle (cr, x, y, 1, 1);
  cairo_rectangle (cr, 0, 0, bw, bh);
  cairo_fill (cr);
  cairo_rectangle (cr, 1, 1, bw - 2, bh - 2);
  cairo_set_source_rgb (cr, .753, .753, .753);
  cairo_fill (cr);
  cairo_rectangle (cr, 2, 2, bw - 4, bh - 4);
  cairo_set_source_rgb (cr, 1, 1, 225 / 255.);
  cairo_fill (cr);
  cairo_set_source_rgb (cr, 0, 0, 0);
  cairo_move_to (cr, HL, HT);
  pango_cairo_show_layout (cr, l);
  return TRUE;
}

/* The shadow lets every second pixel of what lies below through. Not as holes in the window: X hands more than 256 pieces to the display
   driver one by one, each waits for a refresh, and screen, mouse and keyboard stood still for 15 seconds. So a copy of the screen. */
static void
help_back (GtkWidget *w, gpointer d)
{
  int x, y;
  gtk_window_get_position (GTK_WINDOW (w), &x, &y);
  GdkPixbuf *p = gdk_pixbuf_get_from_window (gdk_get_default_root_window (), x, y, gtk_widget_get_allocated_width (w),
                                             gtk_widget_get_allocated_height (w));
  if (p)
    g_object_set_data_full (G_OBJECT (w), "back", p, g_object_unref);
}

static gboolean
help_close (GtkWidget *w, GdkEvent *ev, gpointer d)
{
  gdk_seat_ungrab (gdk_display_get_default_seat (gtk_widget_get_display (w)));
  gtk_grab_remove (w);
  gtk_widget_destroy (w);
  return TRUE;
}

static gboolean
help_grab (GtkWidget *w, GdkEvent *ev, gpointer d)
{
  gdk_seat_grab (gdk_display_get_default_seat (gtk_widget_get_display (w)), gtk_widget_get_window (w),
                 GDK_SEAT_CAPABILITY_ALL_POINTING | GDK_SEAT_CAPABILITY_KEYBOARD, FALSE, NULL, NULL, NULL, NULL);
  return FALSE;
}

static void
help_show (GtkWidget *win, const char *text, int rx, int ry)
{
  GtkWidget *w = gtk_window_new (GTK_WINDOW_POPUP);
  PangoLayout *l = gtk_widget_create_pango_layout (w, text);
  PangoFontDescription *fd = pango_font_description_from_string ("Tahoma 8");
  GdkRectangle m;
  int tw, th, bw, bh;
  pango_layout_set_font_description (l, fd);
  pango_font_description_free (fd);
  pango_layout_set_width (l, 245 * PANGO_SCALE);
  pango_layout_get_pixel_size (l, &tw, &th);
  bw = HL + tw + HR, bh = HT + th + HB;
  gtk_window_set_transient_for (GTK_WINDOW (w), GTK_WINDOW (win));
  gtk_widget_set_app_paintable (w, TRUE);
  gtk_widget_set_size_request (w, bw + SH, bh + SH);
  gtk_widget_add_events (w, GDK_BUTTON_PRESS_MASK | GDK_KEY_PRESS_MASK | GDK_STRUCTURE_MASK);
  g_object_set_data_full (G_OBJECT (w), "layout", l, g_object_unref);
  g_signal_connect (w, "draw", G_CALLBACK (help_draw), l);
  g_signal_connect (w, "realize", G_CALLBACK (help_back), NULL);
  g_signal_connect (w, "map-event", G_CALLBACK (help_grab), NULL);
  g_signal_connect (w, "button-press-event", G_CALLBACK (help_close), NULL);
  g_signal_connect (w, "key-press-event", G_CALLBACK (help_close), NULL);
  gdk_monitor_get_workarea (gdk_display_get_monitor_at_point (gtk_widget_get_display (win), rx, ry), &m);
  gtk_window_move (GTK_WINDOW (w), CLAMP (rx - bw / 2, m.x, MAX (m.x, m.x + m.width - bw - SH)),
                   ry + 4 + bh + SH > m.y + m.height ? ry - 4 - bh - SH : ry + 4);
  gtk_widget_show (w);
  gtk_grab_add (w);             /* the box below is modal: without this the click that closes ours would go there */
}

static void
help_stop (Help *h)
{
  if (h->event)
    g_signal_handler_disconnect (h->win, h->event);
  h->event = 0;
  gdk_seat_ungrab (h->seat);
}

static gboolean
help_event (GtkWidget *w, GdkEvent *ev, Help *h)
{
  if (ev->type == GDK_GRAB_BROKEN)
    help_stop (h);
  else if (ev->type == GDK_KEY_PRESS && ev->key.keyval == GDK_KEY_Escape)
    help_stop (h);
  else if (ev->type == GDK_BUTTON_PRESS) {
    int ox, oy, x, y;
    help_stop (h);
    gdk_window_get_origin (gtk_widget_get_window (w), &ox, &oy);
    x = ev->button.x_root - ox, y = ev->button.y_root - oy;
    if (x >= 0 && y >= 0 && x < gtk_widget_get_allocated_width (w) && y < gtk_widget_get_allocated_height (w))
      help_show (w, help_text (widget_at (w, w, x, y)), ev->button.x_root, ev->button.y_root);
  }
  return ev->type == GDK_KEY_PRESS || ev->type == GDK_KEY_RELEASE || ev->type == GDK_BUTTON_PRESS || ev->type == GDK_BUTTON_RELEASE ||
         ev->type == GDK_2BUTTON_PRESS || ev->type == GDK_3BUTTON_PRESS;
}

static gboolean
help_start (gpointer d)
{
  Help *h = d;
  GdkDisplay *disp = gtk_widget_get_display (h->win);
  if (h->event || !gtk_widget_get_mapped (h->win)) {
    h->again = 0;
    return G_SOURCE_REMOVE;
  }
  h->seat = gdk_display_get_default_seat (disp);
  GdkCursor *c = gdk_cursor_new_from_name (disp, "help");
  GdkGrabStatus st = gdk_seat_grab (h->seat, gtk_widget_get_window (h->win), GDK_SEAT_CAPABILITY_ALL_POINTING | GDK_SEAT_CAPABILITY_KEYBOARD,
                                    FALSE, c, NULL, NULL, NULL);
  if (c)
    g_object_unref (c);
  if (st == GDK_GRAB_SUCCESS)
    h->event = g_signal_connect (h->win, "event", G_CALLBACK (help_event), h);
  else if (!h->again)            /* marco still holds the pointer: once more */
    h->again = g_timeout_add (80, help_start, h);
  return G_SOURCE_REMOVE;
}

static gboolean
help_asked (GtkWidget *w, GdkEventProperty *ev, Help *h)
{
  if (ev->state == GDK_PROPERTY_NEW_VALUE && ev->atom == gdk_atom_intern_static_string ("_PANELESS_CONTEXT_HELP")) {
    if (h->again)
      g_source_remove (h->again);
    h->again = 0;
    help_start (h);
  }
  return FALSE;
}

static void
help_button (GtkWidget *w, gpointer d)          /* once the window exists: ask marco for the "?" */
{
  GdkWindow *g = gtk_widget_get_window (w);
  if (!g || !GDK_IS_X11_WINDOW (g))
    return;
  Display *dpy = GDK_WINDOW_XDISPLAY (g);
  Atom help = XInternAtom (dpy, "_NET_WM_CONTEXT_HELP", False), *old = NULL, all[16];
  int n = 0;
  gdk_window_set_events (g, gdk_window_get_events (g) | GDK_PROPERTY_CHANGE_MASK);
  if (XGetWMProtocols (dpy, GDK_WINDOW_XID (g), &old, &n) && n < 16) {
    memcpy (all, old, n * sizeof (Atom));
    all[n] = help;
    XSetWMProtocols (dpy, GDK_WINDOW_XID (g), all, n + 1);
  }
  if (old)
    XFree (old);
}

static void
help_free (gpointer d)
{
  Help *h = d;
  if (h->again)
    g_source_remove (h->again);
  g_free (h);
}

static void
help_on (GtkWidget *w)
{
  Help *h = g_new0 (Help, 1);
  h->win = w;
  g_object_set_data_full (G_OBJECT (w), "paneless-help-mode", h, help_free);
  g_signal_connect (w, "property-notify-event", G_CALLBACK (help_asked), h);
  g_signal_connect_after (w, "realize", G_CALLBACK (help_button), NULL);
  if (gtk_widget_get_realized (w))
    help_button (w, NULL);
}

static GtkWidget *
new_mnemonic (const char *t, GtkWidget *to)
{
  GtkWidget *l = new_label ("");
  gtk_label_set_text_with_mnemonic (GTK_LABEL (l), t);
  if (to)
    gtk_label_set_mnemonic_widget (GTK_LABEL (l), to);
  return l;
}

static GtkWidget *
group (const char *caption, GtkWidget *child)
{
  GtkWidget *f = gtk_frame_new (caption);
  gtk_container_add (GTK_CONTAINER (f), child);
  group_look (f, child);
  gtk_widget_show (child);
  gtk_widget_show (f);
  return f;
}

static void
move_to (GtkWidget *w, GtkWidget *box)
{
  GtkWidget *old = gtk_widget_get_parent (w);
  g_object_ref (w);
  if (old)
    gtk_container_remove (GTK_CONTAINER (old), w);
  gtk_box_pack_start (GTK_BOX (box), w, FALSE, FALSE, 0);
  g_object_unref (w);
}

/* ---- what the print system knows about a printer: Status, Type, Where, Comment ---- */
typedef struct { char *name, *value; } CupsOption;                         /* cups_option_t and cups_dest_t of <cups/cups.h> */
typedef struct { char *name, *instance; int is_default, num_options; CupsOption *options; } CupsDest;

typedef struct
{
  GtkWidget *dlg, *lo_status, *box, *status, *type, *where, *comment;
  GHashTable *printers;         /* name -> { status, type, where, comment } */
  gchar *shown;
  guint timer;
} Printers;

/* the port names of the Printers folder (shellfolders/ printadmin.py, port_name) */
static gchar *
port_of (const char *uri)
{
  const char *rest = strstr (uri, "://");
  gchar *host, *out;
  if (g_str_has_prefix (uri, "parallel:"))
    return g_strdup ("LPT1:");
  if (g_str_has_prefix (uri, "serial:"))
    return g_strdup ("COM1:");
  if (g_str_has_prefix (uri, "usb:") || g_str_has_prefix (uri, "hp:/usb"))
    return g_strdup ("USB001");
  if (g_str_has_prefix (uri, "file:"))
    return g_strdup ("FILE:");
  if (!rest)
    return g_strdup ("");
  host = g_strndup (rest + 3, strcspn (rest + 3, "/?"));
  if (strrchr (host, '@'))                                     /* never show a user name or password */
    memmove (host, strrchr (host, '@') + 1, strlen (strrchr (host, '@')));
  if (g_str_has_prefix (uri, "socket:"))
    host[strcspn (host, ":")] = 0, out = g_strconcat ("IP_", host, NULL);
  else if (g_str_has_prefix (uri, "dnssd:")) {
    gchar *n = g_uri_unescape_string (host, NULL), *e = n ? strstr (n, "._") : NULL;
    if (e)
      *e = 0;
    out = n ? n : g_strdup ("");
  }
  else
    out = g_strdup (host);
  g_free (host);
  return out;
}

static void
ask_cups (GTask *task, gpointer src, gpointer data, GCancellable *c)
{
  GHashTable *h = g_hash_table_new_full (g_str_hash, g_str_equal, g_free, (GDestroyNotify) g_strfreev);
  GModule *m = g_module_open ("libcups.so.2", G_MODULE_BIND_LAZY);
  int (*get) (CupsDest **) = NULL;
  void (*done) (int, CupsDest *) = NULL;
  CupsDest *d = NULL;
  if (m && g_module_symbol (m, "cupsGetDests", (gpointer *) &get) && g_module_symbol (m, "cupsFreeDests", (gpointer *) &done)) {
    int n = get (&d);
    for (int i = 0; i < n; i++) {
      const char *state = "", *model = "", *uri = "", *info = "";
      for (int k = 0; k < d[i].num_options; k++) {
        CupsOption *o = d[i].options + k;
        if (!strcmp (o->name, "printer-state")) state = o->value;
        else if (!strcmp (o->name, "printer-make-and-model")) model = o->value;
        else if (!strcmp (o->name, "device-uri")) uri = o->value;
        else if (!strcmp (o->name, "printer-info")) info = o->value;
      }
      gchar **v = g_new0 (gchar *, 5);
      v[0] = g_strdup (*state == '3' ? "Idle" : *state == '4' ? "Printing" : *state == '5' ? "Paused" : "");
      v[1] = g_strdup (model);
      v[2] = port_of (uri);
      v[3] = g_strdup (strcmp (info, d[i].name) ? info : "");
      g_hash_table_replace (h, g_strdup (d[i].name), v);
    }
    done (n, d);
  }
  g_task_return_pointer (task, h, (GDestroyNotify) g_hash_table_unref);
}

static void
find_view (GtkWidget *w, gpointer found)
{
  if (GTK_IS_CELL_VIEW (w))
    *(GtkWidget **) found = w;
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), find_view, found);
}

static gchar *
chosen (GtkWidget *box)
{
  GtkWidget *view = NULL;
  gchar *t = NULL;
  if (GTK_IS_COMBO_BOX_TEXT (box))
    return gtk_combo_box_text_get_active_text (GTK_COMBO_BOX_TEXT (box));
  find_view (box, &view);
  GtkTreePath *p = view ? gtk_cell_view_get_displayed_row (GTK_CELL_VIEW (view)) : NULL;
  GtkTreeModel *m = view ? gtk_cell_view_get_model (GTK_CELL_VIEW (view)) : NULL;
  GtkTreeIter it;
  if (p && m && gtk_tree_model_get_iter (m, &it, p))
    for (int c = 0; c < gtk_tree_model_get_n_columns (m) && !t; c++)
      if (gtk_tree_model_get_column_type (m, c) == G_TYPE_STRING)
        gtk_tree_model_get (m, &it, c, &t, -1);
  if (p)
    gtk_tree_path_free (p);
  return t;
}

static gboolean
show_printer (gpointer data)
{
  Printers *p = data;
  gchar *name = chosen (p->box);
  if (!p->shown || g_strcmp0 (name, p->shown)) {
    gchar **v = name && p->printers ? g_hash_table_lookup (p->printers, name) : NULL;
    gtk_label_set_text (GTK_LABEL (p->status), v && *v[0] ? v[0] : gtk_label_get_text (GTK_LABEL (p->lo_status)));
    gtk_label_set_text (GTK_LABEL (p->type), v ? v[1] : "");
    gtk_label_set_text (GTK_LABEL (p->where), v ? v[2] : "");
    gtk_label_set_text (GTK_LABEL (p->comment), v ? v[3] : "");
    g_free (p->shown);
    p->shown = g_strdup (name ? name : "");
  }
  g_free (name);
  return G_SOURCE_CONTINUE;
}

static void
cups_said (GObject *dlg, GAsyncResult *res, gpointer d)
{
  Printers *p = g_object_get_data (dlg, "paneless-printers");
  GHashTable *h = g_task_propagate_pointer (G_TASK (res), NULL);
  if (p && h) {
    p->printers = h;
    g_clear_pointer (&p->shown, g_free);
    show_printer (p);
  }
  else if (h)
    g_hash_table_unref (h);
}

static void
printers_gone (GtkWidget *dlg, Printers *p)     /* the labels die with the box */
{
  if (p->timer)
    g_source_remove (p->timer);
  p->timer = 0;
  g_object_set_data (G_OBJECT (dlg), "paneless-printers", NULL);
  if (p->printers)
    g_hash_table_unref (p->printers);
  g_free (p->shown);
  g_free (p);
}

/* ---- the two little piles of paper beside Collate, drawn as Word 2000 shows them ---- */
static gboolean
draw_piles (GtkWidget *w, cairo_t *cr, GtkWidget *collate)
{
  gboolean on = gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (collate));
  int piles = on ? 2 : 3, sheets = on ? 3 : 2;
  PangoLayout *l = gtk_widget_create_pango_layout (w, "");
  PangoFontDescription *fd = pango_font_description_from_string ("Tahoma 6");
  pango_layout_set_font_description (l, fd);
  pango_font_description_free (fd);
  cairo_set_line_width (cr, 1);
  for (int p = 0; p < piles; p++)
    for (int k = sheets - 1; k >= 0; k--) {
      double x = p * (on ? 52 : 38) + k * (on ? 6 : 12), y = (sheets - 1 - k) * 12 + (on ? 0 : 6);
      char n[2] = { '1' + (on ? k : p), 0 };
      int tw, th;
      cairo_rectangle (cr, x + .5, y + .5, 18, 23);
      cairo_set_source_rgb (cr, 1, 1, 1);
      cairo_fill_preserve (cr);
      cairo_set_source_rgb (cr, 0, 0, 0);
      cairo_stroke (cr);
      pango_layout_set_text (l, n, 1);
      pango_layout_get_pixel_size (l, &tw, &th);
      cairo_move_to (cr, x + 17 - tw, y + 23 - th);
      pango_cairo_show_layout (cr, l);
    }
  g_object_unref (l);
  return FALSE;
}

/* ---- Page range: Word's four choices in front of LibreOffice's three (Current page = Pages with the number of the page
 * the cursor is on, which LibreOffice puts into the field itself when the box opens) ---- */
typedef struct { GtkWidget *all, *current, *pages, *selection, *lo_all, *lo_pages, *lo_selection, *entry; gchar *page; gboolean busy; } Range;

static void
range_chosen (GtkToggleButton *b, Range *r)
{
  GtkWidget *w = GTK_WIDGET (b);
  if (!gtk_toggle_button_get_active (b))
    return;
  if (w == r->current)
    gtk_entry_set_text (GTK_ENTRY (r->entry), r->page);
  r->busy = TRUE;               /* LibreOffice puts the cursor into the field now; only the user's own click there means "Pages" */
  gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (w == r->all ? r->lo_all : w == r->selection ? r->lo_selection : r->lo_pages), TRUE);
  if (w == r->current)
    gtk_widget_grab_focus (w);
  r->busy = FALSE;
}

static void
range_was_set (GtkToggleButton *lo, Range *r)            /* by LibreOffice itself */
{
  GtkWidget *w = GTK_WIDGET (lo), *mine = w == r->lo_all ? r->all : w == r->lo_selection ? r->selection : r->pages;
  if (gtk_toggle_button_get_active (lo) &&
      !(mine == r->pages && r->current && gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (r->current))))
    gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (mine), TRUE);
}

static void
field_open (GtkWidget *entry, GParamSpec *p, gpointer d)          /* Word's field can always be typed in; doing so means "Pages" */
{
  if (!gtk_widget_get_sensitive (entry))
    gtk_widget_set_sensitive (entry, TRUE);
}

static gboolean
field_focus (GtkWidget *entry, GdkEvent *ev, Range *r)
{
  if (!r->busy)
    gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (r->pages), TRUE);
  return FALSE;
}

static void
range_free (gpointer d, GObject *gone)
{
  g_free (((Range *) d)->page);
  g_free (d);
}

static void
pages_text (GtkWidget *box)                               /* "1" -> "1 page", "4" -> "4 pages": the ids stay */
{
  GtkWidget *view = NULL;
  GtkTreeModel *m = NULL;
  GtkTreeIter it;
  find_view (box, &view);
  if (view)
    m = gtk_cell_view_get_model (GTK_CELL_VIEW (view));
  else if (GTK_IS_COMBO_BOX (box))
    m = gtk_combo_box_get_model (GTK_COMBO_BOX (box));
  if (!m || gtk_tree_model_get_column_type (m, 0) != G_TYPE_STRING || !gtk_tree_model_get_iter_first (m, &it))
    return;
  do {
    gchar *t = NULL;
    gtk_tree_model_get (m, &it, 0, &t, -1);
    if (t && *t && strspn (t, "0123456789") == strlen (t)) {
      gchar *u = g_strdup_printf ("%s page%s", t, g_str_equal (t, "1") ? "" : "s");
      if (GTK_IS_LIST_STORE (m))
        gtk_list_store_set (GTK_LIST_STORE (m), &it, 0, u, -1);
      else if (GTK_IS_TREE_STORE (m))
        gtk_tree_store_set (GTK_TREE_STORE (m), &it, 0, u, -1);
      g_free (u);
    }
    g_free (t);
  } while (gtk_tree_model_iter_next (m, &it));
}

static GtkWidget *
fixed_combo (const char *text)                           /* a choice Word had and LibreOffice has not: grey */
{
  GtkWidget *c = gtk_combo_box_text_new ();
  gtk_combo_box_text_append_text (GTK_COMBO_BOX_TEXT (c), text);
  gtk_combo_box_set_active (GTK_COMBO_BOX (c), 0);
  gtk_widget_set_sensitive (c, FALSE);
  gtk_widget_show (c);
  return c;
}

static void
options_open (GtkButton *b, GtkWidget *more)
{
  gtk_window_present (GTK_WINDOW (more));
}

static void
options_close (GtkWidget *more, gint answer, gpointer d)
{
  gtk_widget_hide (more);
}

static void
print_layout (GtkWidget *dlg)
{
  static const char *const need[] = { "box11", "box2", "box10", "tabcontrol", "customcontents", "scrolledwindow", "frPrinterName", "printersbox",
    "labelstatus", "status", "setup", "frPrintRange", "rbAllPages", "rbRangePages", "pagerange", "rbRangeSelection", "labelcopies", "copycount",
    "exRangeExpander", "gdCopiesExtra", "fromwhich", "printextrabox", "singlejobs", "collate", "collateimage", "includeevenodd", "evenoddbox",
    "layoutframe", "labelorientation", "labelsize", "pageorientationbox", "papersizebox", "exLayoutExpander", "expandpagegrid",
    "pagespersheetbox", "help", "ok", "cancel" };
  GHashTable *ids = g_hash_table_new_full (g_str_hash, g_str_equal, g_free, NULL);
  collect (dlg, ids);
  for (guint i = 0; i < G_N_ELEMENTS (need); i++)
    if (!g_hash_table_lookup (ids, need[i])) {        /* another LibreOffice: leave its box as it is */
      g_message ("paneless-officedlg: Print box has no %s, layout left alone", need[i]);
      g_hash_table_destroy (ids);
      return;
    }
#define W(id) ((GtkWidget *) g_hash_table_lookup (ids, id))
  gboolean word = g_strcmp0 (program_of (GTK_WINDOW (dlg)), "Microsoft Word") == 0;
  GtkWidget *page = W ("box11"), *g, *row, *left, *b, *l;

  /* what LibreOffice still sets but nobody sees */
  GtkWidget *away = gtk_box_new (GTK_ORIENTATION_VERTICAL, 0);
  gtk_widget_set_no_show_all (away, TRUE);
  gtk_box_pack_start (GTK_BOX (page), away, FALSE, FALSE, 0);

  /* Printer */
  Printers *p = g_new0 (Printers, 1);
  p->dlg = dlg;
  p->lo_status = W ("status");
  p->box = combo (W ("printersbox"));
  g = new_grid ();
  gtk_grid_set_row_spacing (GTK_GRID (g), 2);
  put (g, new_mnemonic ("_Name:", p->box), 0, 0, 1);
  put (g, p->box, 1, 0, 1);
  put (g, W ("setup"), 2, 0, 1);
  gtk_widget_set_margin_bottom (p->box, 3);
  gtk_widget_set_margin_bottom (W ("setup"), 3);
  static const char *const names[] = { "Status:", "Type:", "Where:", "Comment:" };
  GtkWidget **labels[] = { &p->status, &p->type, &p->where, &p->comment };
  for (int i = 0; i < 4; i++) {
    put (g, new_label (names[i]), 0, i + 1, 1);
    put (g, *labels[i] = new_label (""), 1, i + 1, i == 2 ? 1 : 2);
    gtk_label_set_ellipsize (GTK_LABEL (*labels[i]), PANGO_ELLIPSIZE_END);
  }
  b = gtk_check_button_new_with_mnemonic ("Print to fi_le");
  gtk_widget_set_sensitive (b, FALSE);
  gtk_widget_show (b);
  put (g, b, 2, 3, 1);
  move_to (W ("labelstatus"), away);
  move_to (W ("status"), away);
  gtk_widget_set_hexpand (p->box, TRUE);
  fill (W ("frPrinterName"), g, "Printer");
  g_object_set_data (G_OBJECT (dlg), "paneless-printers", p);
  g_signal_connect (dlg, "destroy", G_CALLBACK (printers_gone), p);
  show_printer (p);
  p->timer = g_timeout_add (300, show_printer, p);
  GTask *task = g_task_new (dlg, NULL, cups_said, NULL);
  g_task_run_in_thread (task, ask_cups);
  g_object_unref (task);

  /* Page range | Copies */
  gboolean slides = !g_strcmp0 (program_of (GTK_WINDOW (dlg)), "Microsoft PowerPoint");
  Range *r = g_new0 (Range, 1);
  r->lo_all = W ("rbAllPages"), r->lo_pages = W ("rbRangePages"), r->lo_selection = W ("rbRangeSelection"), r->entry = W ("pagerange");
  r->page = g_strdup (gtk_entry_get_text (GTK_ENTRY (r->entry)));
  r->all = gtk_radio_button_new_with_mnemonic (NULL, "_All");
  if (word && *r->page && strspn (r->page, "0123456789") == strlen (r->page))
    r->current = gtk_radio_button_new_with_mnemonic_from_widget (GTK_RADIO_BUTTON (r->all), "Curr_ent page");
  r->selection = gtk_radio_button_new_with_mnemonic_from_widget (GTK_RADIO_BUTTON (r->all), "_Selection");
  r->pages = gtk_radio_button_new_with_mnemonic_from_widget (GTK_RADIO_BUTTON (r->all), word ? "Pa_ges:" : slides ? "Sl_ides:" : "Pa_ge(s):");
  g_object_bind_property (r->lo_selection, "sensitive", r->selection, "sensitive", G_BINDING_SYNC_CREATE);
  g_object_bind_property (r->lo_selection, "visible", r->selection, "visible", G_BINDING_SYNC_CREATE);
  GtkWidget *mine[] = { r->all, r->current, r->pages, r->selection }, *lo[] = { r->lo_all, r->lo_pages, r->lo_selection };
  for (int i = 0; i < 3; i++) {
    move_to (lo[i], away);
    range_was_set (GTK_TOGGLE_BUTTON (lo[i]), r);
    g_signal_connect (lo[i], "toggled", G_CALLBACK (range_was_set), r);
  }
  for (int i = 0; i < 4; i++)
    if (mine[i]) {
      if (mine[i] != r->selection)
        gtk_widget_show (mine[i]);
      g_signal_connect (mine[i], "toggled", G_CALLBACK (range_chosen), r);
    }
  if (r->current && gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (r->all)))
    gtk_entry_set_text (GTK_ENTRY (r->entry), "");
  g_signal_connect (r->entry, "notify::sensitive", G_CALLBACK (field_open), NULL);
  g_signal_connect (r->entry, "focus-in-event", G_CALLBACK (field_focus), r);
  gtk_entry_set_placeholder_text (GTK_ENTRY (r->entry), NULL);
  field_open (r->entry, NULL, NULL);
  g_object_weak_ref (G_OBJECT (r->entry), range_free, r);
  g = new_grid ();
  put (g, r->all, 0, 0, 2);
  if (r->current)
    put (g, r->current, 0, 1, 2);
  put (g, r->selection, 2, r->current ? 1 : 0, 1);
  put (g, r->pages, 0, 2, 1);
  put (g, r->entry, 1, 2, 2);
  put (g, new_label (slides ? "Enter slide numbers and/or slide ranges\nseparated by commas.  For example, 1,3,5-12" :
                     "Enter page numbers and/or page ranges\nseparated by commas.  For example, 1,3,5-12"), 0, 3, 3);
  gtk_widget_set_hexpand (r->entry, TRUE);

  row = gtk_box_new (GTK_ORIENTATION_HORIZONTAL, 8);
  GtkWidget *range = W ("frPrintRange"), *zoom = W ("layoutframe"), *range_more = W ("exRangeExpander"), *layout_more = W ("exLayoutExpander"),
            *range_grid = W ("gdCopiesExtra"), *layout_grid = W ("expandpagegrid");
  left = new_grid ();
  gtk_grid_set_column_spacing (GTK_GRID (left), 14);
  put (left, W ("labelcopies"), 0, 0, 1);
  put (left, W ("copycount"), 1, 0, 1);
  l = gtk_drawing_area_new ();
  gtk_widget_set_size_request (l, 110, 50);
  gtk_widget_set_margin_top (l, 6);
  gtk_widget_show (l);
  g_signal_connect (l, "draw", G_CALLBACK (draw_piles), W ("collate"));
  g_signal_connect_swapped (W ("collate"), "toggled", G_CALLBACK (gtk_widget_queue_draw), l);
  put (left, l, 0, 1, 1);
  put (left, W ("collate"), 1, 1, 1);
  gtk_widget_set_valign (W ("collate"), GTK_ALIGN_CENTER);
  move_to (W ("collateimage"), away);
  /* the two arrows go; what was behind them moves into Options */
  GtkWidget *extra = gtk_box_new (GTK_ORIENTATION_VERTICAL, 8), *own = gtk_box_new (GTK_ORIENTATION_VERTICAL, 8);
  move_to (range_grid, extra);
  move_to (layout_grid, extra);
  move_to (range_more, away);
  move_to (layout_more, away);

  /* Print what, Print | Zoom: taken out of the old boxes first */
  GtkWidget *what = new_grid (), *z = new_grid (), *paper = new_grid ();
  gtk_widget_set_margin_top (what, 14);
  if (word && !gtk_widget_get_visible (W ("fromwhich"))) {
    put (what, new_label ("Print what:"), 0, 0, 1);
    put (what, fixed_combo ("Document"), 1, 0, 1);
  }
  put (what, W ("fromwhich"), 0, 1, 1);
  if (GTK_IS_LABEL (W ("fromwhich"))) {
    gtk_label_set_xalign (GTK_LABEL (W ("fromwhich")), 0);
    gtk_label_set_text_with_mnemonic (GTK_LABEL (W ("fromwhich")), "Print _what:");
  }
  put (what, combo (W ("printextrabox")), 1, 1, 1);
  put (what, W ("includeevenodd"), 0, 2, 1);
  put (what, combo (W ("evenoddbox")), 1, 2, 1);
  gtk_widget_set_hexpand (combo (W ("evenoddbox")), TRUE);
  gtk_label_set_xalign (GTK_LABEL (W ("includeevenodd")), 0);
  gtk_label_set_text_with_mnemonic (GTK_LABEL (W ("includeevenodd")), "P_rint:");
  pages_text (combo (W ("pagespersheetbox")));
  put (z, new_mnemonic ("Pages per s_heet:", NULL), 0, 0, 1);
  put (z, combo (W ("pagespersheetbox")), 1, 0, 1);
  put (z, new_label ("Scale to paper size:"), 0, 1, 1);
  put (z, fixed_combo ("No Scaling"), 1, 1, 1);
  put (paper, W ("labelsize"), 0, 0, 1);
  put (paper, combo (W ("papersizebox")), 1, 0, 1);
  put (paper, W ("labelorientation"), 0, 1, 1);
  put (paper, combo (W ("pageorientationbox")), 1, 1, 1);
  gtk_widget_set_hexpand (combo (W ("papersizebox")), TRUE);
  gtk_label_set_xalign (GTK_LABEL (W ("labelsize")), 0);
  gtk_label_set_xalign (GTK_LABEL (W ("labelorientation")), 0);

  g_object_ref (range); gtk_container_remove (GTK_CONTAINER (gtk_widget_get_parent (range)), range);
  g_object_ref (zoom); gtk_container_remove (GTK_CONTAINER (gtk_widget_get_parent (zoom)), zoom);
  fill (range, g, word ? "Page range" : "Print range");
  fill (zoom, z, "Zoom");
  gtk_box_pack_start (GTK_BOX (row), range, TRUE, TRUE, 0);
  gtk_box_pack_start (GTK_BOX (row), group ("Copies", left), TRUE, TRUE, 0);
  gtk_widget_show (row);
  gtk_box_pack_start (GTK_BOX (page), row, FALSE, FALSE, 0);
  row = gtk_box_new (GTK_ORIENTATION_HORIZONTAL, 8);
  gtk_box_pack_start (GTK_BOX (row), what, TRUE, TRUE, 0);
  gtk_box_pack_start (GTK_BOX (row), zoom, TRUE, TRUE, 0);
  gtk_widget_show (row);
  gtk_box_pack_start (GTK_BOX (page), row, FALSE, FALSE, 0);
  g_object_unref (range); g_object_unref (zoom);

  /* Options...: a second box named "Print" with one tab, as in Word. LibreOffice's own switches keep working in there */
  GtkWidget *more = gtk_dialog_new_with_buttons ("Print", GTK_WINDOW (dlg), GTK_DIALOG_MODAL | GTK_DIALOG_DESTROY_WITH_PARENT, "OK",
                                                 GTK_RESPONSE_OK, NULL);
  GtkWidget *tabs = gtk_notebook_new (), *columns = gtk_box_new (GTK_ORIENTATION_HORIZONTAL, 10);
  GList *all = gtk_container_get_children (GTK_CONTAINER (W ("customcontents")));
  for (GList *i = all; i; i = i->next)
    move_to (i->data, own);
  if (all) {
    gtk_box_pack_start (GTK_BOX (columns), own, TRUE, TRUE, 0);
    gtk_widget_show (own);
  }
  else
    g_object_unref (g_object_ref_sink (own));
  g_list_free (all);
  gtk_box_pack_start (GTK_BOX (extra), group ("Paper", paper), FALSE, FALSE, 0);
  put (range_grid, W ("singlejobs"), 1, 3, 1);
  GtkWidget *grids[] = { range_grid, layout_grid };
  static const char *const captions[] = { "Paper sides and order", "Margins, borders and brochure" };
  for (int i = 0; i < 2; i++) {
    g_object_ref (grids[i]);
    gtk_container_remove (GTK_CONTAINER (extra), grids[i]);
    gtk_box_pack_start (GTK_BOX (extra), group (captions[i], grids[i]), FALSE, FALSE, 0);
    g_object_unref (grids[i]);
  }
  gtk_box_pack_start (GTK_BOX (columns), extra, TRUE, TRUE, 0);
  gtk_widget_show (extra);
  g_object_set (columns, "margin", 10, NULL);
  gtk_widget_show (columns);
  gtk_notebook_append_page (GTK_NOTEBOOK (tabs), columns, new_label ("Print"));
  gtk_widget_show (tabs);
  gtk_container_set_border_width (GTK_CONTAINER (more), 6);
  gtk_window_set_resizable (GTK_WINDOW (more), FALSE);
  gtk_dialog_set_default_response (GTK_DIALOG (more), GTK_RESPONSE_OK);
  gtk_box_pack_start (GTK_BOX (gtk_dialog_get_content_area (GTK_DIALOG (more))), tabs, TRUE, TRUE, 0);
  g_signal_connect (more, "response", G_CALLBACK (options_close), NULL);
  g_signal_connect (more, "delete-event", G_CALLBACK (gtk_widget_hide_on_delete), NULL);

  /* no tabs, no preview, no Help: Word had Options... in that corner (File > Print Preview shows the pages) */
  GtkWidget *help = W ("help"), *buttons = gtk_widget_get_parent (help), *options = gtk_button_new_with_mnemonic ("_Options...");
  gtk_box_pack_start (GTK_BOX (buttons), options, FALSE, FALSE, 0);
  if (GTK_IS_BUTTON_BOX (buttons))
    gtk_button_box_set_child_secondary (GTK_BUTTON_BOX (buttons), options, TRUE);
  gtk_button_set_use_underline (GTK_BUTTON (W ("ok")), FALSE);          /* Alt+O is Options in Word */
  gtk_button_set_label (GTK_BUTTON (W ("ok")), "OK");
  gtk_button_set_use_underline (GTK_BUTTON (W ("cancel")), FALSE);      /* and Alt+C the number of copies */
  gtk_button_set_label (GTK_BUTTON (W ("cancel")), "Cancel");
  gtk_label_set_text_with_mnemonic (GTK_LABEL (W ("labelcopies")), "Number of _copies:");
  gtk_label_set_mnemonic_widget (GTK_LABEL (W ("labelcopies")), W ("copycount"));
  gtk_widget_show (options);
  g_signal_connect (options, "clicked", G_CALLBACK (options_open), more);
  gtk_widget_hide (help);
  gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (W ("previewbox")), FALSE);
  gtk_widget_hide (W ("box2"));
  gtk_widget_hide (W ("box10"));
  gtk_notebook_set_current_page (GTK_NOTEBOOK (W ("tabcontrol")), 0);
  gtk_notebook_set_show_tabs (GTK_NOTEBOOK (W ("tabcontrol")), FALSE);
  gtk_notebook_set_show_border (GTK_NOTEBOOK (W ("tabcontrol")), FALSE);

  GtkWidget *sw = W ("scrolledwindow");
  if (GTK_IS_VIEWPORT (gtk_bin_get_child (GTK_BIN (sw))))
    gtk_viewport_set_shadow_type (GTK_VIEWPORT (gtk_bin_get_child (GTK_BIN (sw))), GTK_SHADOW_NONE);
  gtk_scrolled_window_set_shadow_type (GTK_SCROLLED_WINDOW (sw), GTK_SHADOW_NONE);
  gtk_scrolled_window_set_policy (GTK_SCROLLED_WINDOW (sw), GTK_POLICY_NEVER, GTK_POLICY_NEVER);
  gtk_style_context_add_class (gtk_widget_get_style_context (sw), "paneless-flat");
  for (GtkWidget *u = page; u && u != dlg; u = gtk_widget_get_parent (u))
  {
    gtk_widget_set_size_request (u, -1, -1);          /* LibreOffice asks for room for its longer page */
    g_object_set (u, "margin", 0, NULL);
    if (GTK_IS_CONTAINER (u))
      gtk_container_set_border_width (GTK_CONTAINER (u), 0);
  }
  gtk_container_set_border_width (GTK_CONTAINER (dlg), 5);
  static const struct { int n; const char *text; } own_help[] = {
    { 0, "Prints the entire document." }, { 1, "Prints only the page that contains the insertion point." },
    { 2, "Prints the pages you type in the box, for example 1,3,5-12." }, { 3, "Prints only what is selected." } };
  for (guint i = 0; i < G_N_ELEMENTS (own_help); i++)
    if (mine[own_help[i].n])
      g_object_set_data (G_OBJECT (mine[own_help[i].n]), "paneless-help", (gpointer) own_help[i].text);
  g_object_set_data (G_OBJECT (options), "paneless-help", "Shows more settings: paper, both sides of the paper, order, borders and what to print.");
  help_on (dlg);
  help_on (more);
  g_idle_add (fit, g_object_ref (dlg));
#undef W
  g_hash_table_destroy (ids);
}

/* "About Microsoft Word": says which program it stands for and which one it really is */
static void
about_box (GtkWidget *w)
{
  static const struct { const char *app, *icon; } P[] = {
    { "Microsoft Word", "msoffice-winword" }, { "Microsoft Excel", "msoffice-excel" }, { "Microsoft PowerPoint", "msoffice-powerpnt" } };
  const gchar *app = program_of (GTK_WINDOW (w)), *icon = "msoffice-winword";
  GHashTable *ids = g_hash_table_new_full (g_str_hash, g_str_equal, g_free, NULL);
  collect (w, ids);
  GtkWidget *name = g_hash_table_lookup (ids, "paneless-name"), *image = g_hash_table_lookup (ids, "paneless-icon"),
            *version = g_hash_table_lookup (ids, "lbVersionString");
  GList *views = NULL;
  if (name && image && GTK_IS_LABEL (name) && GTK_IS_IMAGE (image)) {
    for (guint i = 0; app && i < G_N_ELEMENTS (P); i++)
      if (g_str_equal (app, P[i].app))
        icon = P[i].icon;
    if (!app)
      app = "Microsoft Office";
    gchar *title = g_strdup_printf ("About %s", app), *v = NULL;
    gchar *text = g_strdup_printf ("Microsoft\302\256 %s 2000\n\nThis product is licensed to:\n%s\n%s", app + strlen ("Microsoft "),
                                   g_strcmp0 (g_get_real_name (), "Unknown") ? g_get_real_name () : g_get_user_name (), g_get_host_name ());
    gtk_window_set_title (GTK_WINDOW (w), title);
    gtk_label_set_text (GTK_LABEL (name), text);
    gtk_image_set_from_icon_name (GTK_IMAGE (image), icon, GTK_ICON_SIZE_DND);
    gtk_image_set_pixel_size (GTK_IMAGE (image), 32);
    if (version && GTK_IS_LABEL (version)) {
      v = g_strdup (gtk_label_get_text (GTK_LABEL (version)));
      v[strcspn (v, " \n")] = 0;
    }
    /* the text field is the only one in the box */
    views = gtk_container_get_children (GTK_CONTAINER (gtk_widget_get_parent (name)));
    for (GList *l = views; l; l = l->next) {
      GtkWidget *tv = GTK_IS_SCROLLED_WINDOW (l->data) ? gtk_bin_get_child (GTK_BIN (l->data)) : NULL;
      if (tv && GTK_IS_TEXT_VIEW (tv)) {
        gchar *b = g_strdup_printf ("This window looks like %s 2000. The program behind it is LibreOffice%s%s, made by The Document Foundation and its contributors.\n"
                                    "It is free software under the Mozilla Public License. Updates come through Windows Update.", app, v && *v ? " " : "", v ? v : "");
        gtk_text_buffer_set_text (gtk_text_view_get_buffer (GTK_TEXT_VIEW (tv)), b, -1);
        g_free (b);
      }
    }
    g_list_free (views);
    g_free (v);
    g_free (text);
    g_free (title);
  }
  g_hash_table_destroy (ids);
}

/* Spelling: without the parts Word 2000 did not have (F1 still opens Help; text language: Tools > Language) */
static void
spelling (GtkWidget *w)
{
  static const char *const off[] = { "help", "toolbar", "languageft", "languagelb" };
  GHashTable *ids = g_hash_table_new_full (g_str_hash, g_str_equal, g_free, NULL);
  collect (w, ids);
  for (guint i = 0; i < G_N_ELEMENTS (off); i++) {
    GtkWidget *x = g_hash_table_lookup (ids, off[i]);
    if (x && g_str_equal (off[i], "languagelb"))
      x = combo (x);            /* LibreOffice shows its own list in its place */
    if (x) {
      gtk_widget_set_no_show_all (x, TRUE);
      gtk_widget_hide (x);
    }
  }
  g_hash_table_destroy (ids);
}

/* ---- the window without a document
 * Office 2000 keeps its window, menus and toolbar when the last document is closed (or none was recovered) and shows an empty
 * workspace. LibreOffice shows its Start Center there: its contents stay hidden, the window carries the name and icon of the program
 * that was open last, and of the three menus Table, Data and Slide Show (office/tools/make-startmodule.py) only that program's. */
static int last_app = -1;                                    /* 0 Word, 1 Excel, 2 PowerPoint */
static const gchar *app_icons[] = { "libreoffice-writer", "libreoffice-calc", "libreoffice-impress" };
static const gchar *app_menus[] = { "Table", "Data", "Slide Show" };

static int
last_program (void)
{
  if (last_app < 0) {
    const gchar *e = g_getenv ("PANELESS_OFFICE_APP");
    last_app = !g_strcmp0 (e, "excel") ? 1 : !g_strcmp0 (e, "powerpoint") ? 2 : 0;
  }
  return last_app;
}

static int
window_program (gpointer win)                                   /* PowerPoint started beside Word: paneless_options.py names its window */
{
  if (g_str_equal (gtk_widget_get_name (win), "paneless-powerpoint"))
    last_app = 2;
  return last_program ();
}

static void
menu_pick (GtkWidget *w, gpointer win)                       /* looks for the menu bar; all menus are back once a document is there */
{
  if (GTK_IS_MENU_BAR (w)) {
    GList *kids = gtk_container_get_children (GTK_CONTAINER (w));
    gboolean empty = g_object_get_data (win, "paneless-empty") != NULL;
    int program = empty ? window_program (win) : 0;
    for (GList *l = kids; l; l = l->next) {
      gchar *t = GTK_IS_MENU_ITEM (l->data) ? g_strdup (gtk_menu_item_get_label (l->data)) : NULL;
      gboolean hide = FALSE;
      if (!t)
        continue;
      for (gchar *a = t, *b = t; ; a++)
        if (*a != '_' && !(*b++ = *a))
          break;
      for (int i = 0; i < 3; i++)
        hide |= empty && i != program && g_str_equal (t, app_menus[i]);
      if (hide || g_object_get_data (l->data, "paneless-off")) {
        g_object_set_data (l->data, "paneless-off", hide ? w : NULL);
        gtk_widget_set_visible (l->data, !hide);
      }
      g_free (t);
    }
    g_list_free (kids);
  } else if (GTK_IS_CONTAINER (w) && !g_str_equal (id_of (w), "StartCenter"))
    gtk_container_forall (GTK_CONTAINER (w), menu_pick, win);
}

static gboolean
menu_later (gpointer win)
{
  g_object_set_data (win, "paneless-pick", NULL);
  menu_pick (win, win);
  return G_SOURCE_REMOVE;
}

static void
menu_soon (GtkWidget *win)
{
  if (!g_object_get_data (G_OBJECT (win), "paneless-pick")) {
    g_object_set_data (G_OBJECT (win), "paneless-pick", win);
    g_idle_add_full (G_PRIORITY_HIGH_IDLE, menu_later, g_object_ref (win), g_object_unref);
  }
}

static void
frame_name (GtkWindow *w, GParamSpec *p, gpointer d)
{
  const gchar *t = gtk_window_get_title (w), *i = gtk_window_get_icon_name (w);
  if (g_object_get_data (G_OBJECT (w), "paneless-empty")) {
    int program = window_program (w);
    if (g_strcmp0 (t, app_names[program]))
      gtk_window_set_title (w, app_names[program]);
    if (g_strcmp0 (i, app_icons[program]))
      gtk_window_set_icon_name (w, app_icons[program]);
  } else if (t && g_str_has_suffix (t, " - Microsoft Word"))
    last_app = 0;
  else if (t && g_str_has_prefix (t, "Microsoft Excel - "))
    last_app = 1;
  else if (t && g_str_has_prefix (t, "Microsoft PowerPoint - "))
    last_app = 2;
}

/* Ctrl+N, Ctrl+O...: LibreOffice's Start Center heard them, hidden it does not. The keys stand in the menus: the item that shows the
 * pressed one does its work. */
typedef struct { guint key; GdkModifierType mods; GtkWidget *item; } Shortcut;

static void
shortcut_label (GtkWidget *w, gpointer d)
{
  Shortcut *s = d;
  guint key = 0;
  GdkModifierType mods = 0;
  if (GTK_IS_ACCEL_LABEL (w)) {
    gtk_accel_label_get_accel (GTK_ACCEL_LABEL (w), &key, &mods);
    if (key && gdk_keyval_to_lower (key) == s->key && mods == s->mods)
      s->item = gtk_widget_get_ancestor (w, GTK_TYPE_MENU_ITEM);
  } else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), shortcut_label, d);
}

static void
shortcut_find (GtkWidget *w, gpointer d)
{
  Shortcut *s = d;
  if (s->item)
    return;
  if (GTK_IS_MENU_ITEM (w)) {
    GtkWidget *sub = gtk_menu_item_get_submenu (GTK_MENU_ITEM (w));
    if (sub)
      gtk_container_foreach (GTK_CONTAINER (sub), shortcut_find, d);
    else
      shortcut_label (w, d);
  } else if (GTK_IS_CONTAINER (w) && !g_str_equal (id_of (w), "StartCenter"))
    gtk_container_forall (GTK_CONTAINER (w), shortcut_find, d);
}

static gboolean
workspace_key (GtkWidget *win, GdkEventKey *ev, gpointer d)
{
  Shortcut s = { gdk_keyval_to_lower (ev->keyval), ev->state & gtk_accelerator_get_default_mod_mask (), NULL };
  if (!g_object_get_data (G_OBJECT (win), "paneless-empty") || !(s.mods & GDK_CONTROL_MASK))
    return FALSE;
  shortcut_find (win, &s);
  if (!s.item || !gtk_widget_is_sensitive (s.item))
    return FALSE;
  gtk_menu_item_activate (GTK_MENU_ITEM (s.item));
  return TRUE;
}

static void
workspace_gone (GtkWidget *w, gpointer win)
{
  if (GTK_IS_WINDOW (win)) {
    g_object_set_data (win, "paneless-empty", NULL);
    gtk_widget_set_name (win, NULL);
    menu_soon (win);
  }
}

static void
workspace_child (GtkWidget *w, gpointer d)
{
  gtk_widget_set_no_show_all (w, TRUE);
  g_signal_connect (w, "show", G_CALLBACK (gtk_widget_hide), NULL);
  gtk_widget_hide (w);
}

static void
workspace (GtkWidget *w)                                     /* w: the Start Center's outermost box */
{
  GtkWidget *win = gtk_widget_get_toplevel (w);
  if (!g_object_get_data (G_OBJECT (w), "paneless-workspace")) {
    GtkCssProvider *css = gtk_css_provider_new ();
    g_object_set_data (G_OBJECT (w), "paneless-workspace", w);
    gtk_css_provider_load_from_data (css, "* { background: #808080; box-shadow: inset 1px 1px #808080, inset -1px -1px #ffffff, inset 2px 2px #404040, inset -2px -2px #d4d0c8; }", -1, NULL);
    gtk_style_context_add_provider (gtk_widget_get_style_context (w), GTK_STYLE_PROVIDER (css), 900);
    g_object_unref (css);
    gtk_container_foreach (GTK_CONTAINER (w), workspace_child, NULL);
  }
  if (GTK_IS_WINDOW (win) && !g_object_get_data (G_OBJECT (win), "paneless-empty")) {
    g_object_set_data (G_OBJECT (win), "paneless-empty", w);
    g_signal_connect_object (w, "unmap", G_CALLBACK (workspace_gone), win, 0);
    g_signal_connect_object (w, "destroy", G_CALLBACK (workspace_gone), win, 0);
    if (!g_object_get_data (G_OBJECT (win), "paneless-keys")) {
      g_object_set_data (G_OBJECT (win), "paneless-keys", win);
      g_signal_connect (win, "key-press-event", G_CALLBACK (workspace_key), NULL);
    }
    frame_name (GTK_WINDOW (win), NULL, NULL);
    menu_soon (win);
  }
}

/* ---- the windows after a crash */
static gboolean
recovery_key (GtkWidget *w, GdkEventKey *ev, gpointer d)     /* Enter is the default button's, also in a list */
{
  GtkWidget *f = gtk_window_get_focus (GTK_WINDOW (w));
  if ((ev->keyval == GDK_KEY_Return || ev->keyval == GDK_KEY_KP_Enter) && GTK_IS_TREE_VIEW (f))
    return gtk_window_activate_default (GTK_WINDOW (w));
  return FALSE;
}

static void
folder_shown (GtkEntry *real, GParamSpec *p, GtkEntry *ours) /* /home/user -> C:\home\user */
{
  gchar *t = g_strconcat ("C:", gtk_entry_get_text (real), NULL);
  if (t[2] == '/' && !gtk_widget_has_focus (GTK_WIDGET (ours))) {
    g_strdelimit (t, "/", '\\');
    gtk_entry_set_text (ours, t);
  }
  g_free (t);
}

static void
folder_typed (GtkEntry *ours, GtkEntry *real)
{
  const gchar *t = gtk_entry_get_text (ours);
  gchar *s;
  if (!gtk_widget_has_focus (GTK_WIDGET (ours)))
    return;
  s = g_strdelimit (g_strdup (g_ascii_strncasecmp (t, "C:", 2) ? t : t + 2), "\\", '/');
  gtk_entry_set_text (real, s);
  g_free (s);
}

static void
folder_field (GtkWidget *real)                               /* LibreOffice reads its field again: it stays, hidden, behind one with Windows' path */
{
  GtkWidget *box = gtk_widget_get_parent (real), *ours;
  GList *labels, *l;
  if (g_object_get_data (G_OBJECT (real), "paneless-folder") || !GTK_IS_BOX (box))
    return;
  g_object_set_data (G_OBJECT (real), "paneless-folder", real);
  ours = gtk_entry_new ();
  gtk_entry_set_activates_default (GTK_ENTRY (ours), TRUE);
  gtk_box_pack_start (GTK_BOX (box), ours, TRUE, TRUE, 0);
  gtk_box_reorder_child (GTK_BOX (box), ours, 0);
  folder_shown (GTK_ENTRY (real), NULL, GTK_ENTRY (ours));
  g_signal_connect_object (real, "notify::text", G_CALLBACK (folder_shown), ours, 0);
  g_signal_connect_object (ours, "changed", G_CALLBACK (folder_typed), real, 0);
  labels = gtk_widget_list_mnemonic_labels (real);
  for (l = labels; l; l = l->next)
    if (GTK_IS_LABEL (l->data))
      gtk_label_set_mnemonic_widget (l->data, ours);
  g_list_free (labels);
  gtk_widget_set_no_show_all (real, TRUE);
  gtk_widget_hide (real);
  gtk_widget_show (ours);
}

static void
no_splash (GtkWidget *w)                                     /* started with --nologo: an empty grey area without a frame */
{
  cairo_region_t *none = cairo_region_create ();
  gtk_window_set_accept_focus (GTK_WINDOW (w), FALSE);
  gtk_widget_shape_combine_region (w, none);
  gtk_widget_input_shape_combine_region (w, none);
  cairo_region_destroy (none);
}

static gboolean
tip_keys (void)                                 /* Tools > Customize > Options > Show shortcut keys in ScreenTips (paneless_customize.py writes it) */
{
  static gchar *path;
  GKeyFile *f = g_key_file_new ();
  gchar *v = NULL;
  gboolean on;
  if (!path)
    path = g_build_filename (g_get_user_config_dir (), "paneless", "office.ini", NULL);
  if (g_key_file_load_from_file (f, path, G_KEY_FILE_NONE, NULL))
    v = g_key_file_get_string (f, "tips", "shortcuts", NULL);
  on = v && g_str_equal (v, "yes");
  g_free (v);
  g_key_file_free (f);
  return on;
}

/* The New button has no controller of its own (office/INTEGRATION.md, round 3), so LibreOffice puts its state, an address, into the tooltip. */
static void
tip_text (GtkLabel *l, GParamSpec *p, gpointer d)
{
  const gchar *t = gtk_label_get_text (l), *k;
  if (g_str_has_prefix (t, "private:factory/"))
    gtk_label_set_text (l, strstr (t, "/swriter") ? "New Blank Document" : "New");
  else if (g_str_equal (t, "Print Directly") || g_str_equal (t, "Print Directly (Generic Printer)"))       /* no printer yet */
    gtk_label_set_text (l, "Print");
  else if (g_str_has_prefix (t, "Print Directly (")) {
    gchar *s = g_strconcat ("Print", t + strlen ("Print Directly"), NULL);
    gtk_label_set_text (l, s);
    g_free (s);
  }
  else if (g_str_has_suffix (t, ")") && !strchr (t, '\n') && (k = g_strrstr (t, " (")) && k > t &&
           (g_str_has_prefix (k, " (Ctrl+") || g_str_has_prefix (k, " (Shift+") || g_str_has_prefix (k, " (Alt+") || (k[2] == 'F' && g_ascii_isdigit (k[3]))) && !tip_keys ()) {
    gchar *s = g_strndup (t, k - t);
    gtk_label_set_text (l, s);
    g_free (s);
  }
}

#include "sheet-tabs.h"
#include "save-failed.h"

/* A document that is not there any more. LibreOffice: "/home/user/x.doc does not exist."; Word 2000's words: Microsoft KB 224016; Excel's: the Office
 * 2007 form of its article 325573 (the original could not be read). PowerPoint's own words were not found: LibreOffice's sentence, with the Windows path. */
static void
missing_file (GObject *label, GParamSpec *p, gpointer d)
{
  GtkWindow *w = d;
  static const gchar tail[] = " does not exist.";
  const gchar *app = program_of (w);
  gchar *text = NULL, *name, *win, *ours, *c;
  if (g_object_get_data (G_OBJECT (w), "paneless-missing"))
    return;
  text = g_strdup (gtk_label_get_text (GTK_LABEL (label)));
  if (save_failed (G_OBJECT (label), w, app, text)) {
    g_free (text);
    return;
  }
  if (text && text[0] == '/' && !strchr (text, '\n') && g_str_has_suffix (text, tail)) {
    g_object_set_data (G_OBJECT (w), "paneless-missing", w);
    if (!app)                                                  /* started with that document: there is no window yet */
      app = app_names[last_program ()];
    gtk_window_set_title (w, app);
    name = g_strndup (text, strlen (text) - (sizeof tail - 1));
    if (g_str_has_prefix (name, "/media/") || g_str_has_prefix (name, "/mnt/") || g_str_has_prefix (name, "/run/"))
      win = g_path_get_basename (name);                        /* on another drive: its letter is not known here */
    else {
      win = g_strconcat ("C:", name, NULL);
      for (c = win; *c; c++)
        if (*c == '/')
          *c = '\\';
    }
    if (g_str_equal (app, app_names[0]))
      ours = g_strdup_printf ("The document name or path is not valid. Try these suggestions:\n* Check the file permissions for the document or drive.\n"
                              "* Use the File Open dialog box to locate the document.\n(%s)", win);
    else if (g_str_equal (app, app_names[1])) {
      gchar *base = g_path_get_basename (name);
      ours = g_strdup_printf ("'%s' could not be found. Check the spelling of the file name, and verify that the file location is correct.\n\n"
                              "If you are trying to open the file from your list of most recently used files on the File menu, make sure that the file "
                              "has not been renamed, moved, or deleted.", base);
      g_free (base);
    } else
      ours = g_strconcat (win, tail, NULL);
    gtk_label_set_text (GTK_LABEL (label), ours);
    g_free (ours);
    g_free (win);
    g_free (name);
  }
  g_free (text);
}

/* the buttons of the question arrive in the box while it is being built */
static gboolean
on_hierarchy (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  gpointer w = g_value_get_object (v);
  if (GTK_IS_MENU_ITEM (w) && gtk_widget_get_parent (w) && g_object_get_data (G_OBJECT (gtk_widget_get_parent (w)), "paneless-ours") && !g_object_get_data (G_OBJECT (w), "paneless-row"))
    gtk_widget_hide (w);        /* LibreOffice fills its list of toolbars again while ours is in it */
  /* gtk_message_dialog_new() writes its text straight into the label, after the box and its buttons are there: no notify::text */
  if (GTK_IS_LABEL (w) && GTK_IS_MESSAGE_DIALOG (gtk_widget_get_toplevel (w)) && !g_object_get_data (G_OBJECT (w), "paneless-text")) {
    g_object_set_data (G_OBJECT (w), "paneless-text", w);
    g_signal_connect_object (w, "notify::label", G_CALLBACK (missing_file), gtk_widget_get_toplevel (w), 0);
  }
  if (GTK_IS_BUTTON (w)) {
    GtkWidget *top = gtk_widget_get_toplevel (w);
    if (GTK_IS_MESSAGE_DIALOG (top) && g_str_equal (id_of (top), "QuerySaveDialog") && !g_object_get_data (G_OBJECT (top), "paneless-save")) {
      g_object_set_data (G_OBJECT (top), "paneless-save", top);
      g_signal_connect (top, "notify::transient-for", G_CALLBACK (save_question), NULL);
      g_signal_connect (top, "notify::text", G_CALLBACK (save_question), NULL);
      g_signal_connect (top, "map-event", G_CALLBACK (box_focus), NULL);
      g_signal_connect (top, "focus-in-event", G_CALLBACK (box_focus), NULL);
      g_signal_connect (top, "key-press-event", G_CALLBACK (box_key), NULL);
    }
  }
  return TRUE;
}

/* Right-click menus. LibreOffice leaves out what is not possible at the place, Office 2000 shows it greyed: Cut and Copy with nothing selected, Paste
   with nothing to paste, the second indent command of a list. Its spelling menu has up to eight suggestions and an "Ignore" for this one place; Word 2000 had five, in bold, and
   only "Ignore All". Called before GTK works out the size and the place of the menu. */
static gchar *
row_name (GtkWidget *row)
{
  gchar *s = NULL, *r, *w;
  if (g_object_class_find_property (G_OBJECT_GET_CLASS (row), "text"))
    g_object_get (row, "text", &s, NULL);
  if (!s)
    s = g_strdup (GTK_IS_SEPARATOR_MENU_ITEM (row) ? NULL : gtk_menu_item_get_label (GTK_MENU_ITEM (row)));
  if (!s)
    return g_strdup ("");
  for (r = w = s; *r; r++)
    if (*r != '_')
      *w++ = *r;
  *w = 0;
  return s;
}

static void
grey_row (GtkWidget *menu, const gchar *text, const gchar *picture, gint at)
{
  GType type = g_type_from_name ("GtkModelMenuItem");
  gchar *path = g_strdup_printf ("/usr/share/paneless/officedlg/%s.png", picture);
  GdkPixbuf *pb = gdk_pixbuf_new_from_file (path, NULL);
  GtkWidget *row;
  g_free (path);
  if (type && pb) {
    row = g_object_new (type, "text", text, "icon", pb, NULL);
    gtk_widget_set_sensitive (row, FALSE);
    gtk_menu_shell_insert (GTK_MENU_SHELL (menu), row, at);
    gtk_widget_show (row);
  }
  g_clear_object (&pb);
}

static void
bold_label (GtkWidget *w, gpointer data)
{
  if (GTK_IS_LABEL (w)) {
    PangoAttrList *l = pango_attr_list_new ();
    pango_attr_list_insert (l, pango_attr_weight_new (PANGO_WEIGHT_BOLD));
    gtk_label_set_attributes (GTK_LABEL (w), l);
    pango_attr_list_unref (l);
  } else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), bold_label, NULL);
}

static void menu_tick (GtkWidget *w);

/* The list of toolbars. Office 2000 has Standard and Formatting first, then the others by name, then Customize..., and the same list on a right click on
   a toolbar or the menu bar. LibreOffice sorts them all by name, adds "Reset" and "Lock Toolbars", and has a menu of its own on toolbars and none on the
   menu bar. Its own rows stay where they are, unseen (GTK finds them by their place), ours stand behind them and press them. */
static guint pressed;                           /* the last mouse button that went down */

static void
find_bar (GtkWidget *w, gpointer found)
{
  if (GTK_IS_MENU_BAR (w))
    *(GtkWidget **) found = w;
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), find_bar, found);
}

static GtkWidget *
row_named (GtkWidget *menu, const gchar *name)
{
  GList *rows = menu ? gtk_container_get_children (GTK_CONTAINER (menu)) : NULL, *l;
  GtkWidget *found = NULL;
  for (l = rows; l && !found; l = l->next) {
    gchar *s = row_name (l->data);
    if (g_str_equal (s, name) && !g_object_get_data (l->data, "paneless-row"))
      found = l->data;
    g_free (s);
  }
  g_list_free (rows);
  return found;
}

static GtkWidget *
toolbar_list (GtkWidget *win, gboolean fresh)           /* View > Toolbars of this window */
{
  GtkWidget *bar = NULL, *view, *row;
  if (!win)
    return NULL;
  find_bar (win, &bar);
  row = bar ? row_named (bar, "View") : NULL;
  view = row ? gtk_menu_item_get_submenu (GTK_MENU_ITEM (row)) : NULL;
  if (!view)
    return NULL;
  if (fresh && !gtk_widget_get_visible (view)) {        /* LibreOffice sets the ticks when the menus open: their windows stay closed here */
    gtk_widget_show (view);
    if ((row = row_named (view, "Toolbars")) && gtk_menu_item_get_submenu (GTK_MENU_ITEM (row))) {
      g_object_set_data (G_OBJECT (gtk_menu_item_get_submenu (GTK_MENU_ITEM (row))), "paneless-asked", row);
      gtk_widget_show (gtk_menu_item_get_submenu (GTK_MENU_ITEM (row)));
    }
    if ((row = row_named (view, "Toolbars")) && gtk_menu_item_get_submenu (GTK_MENU_ITEM (row))) {
      gtk_widget_hide (gtk_menu_item_get_submenu (GTK_MENU_ITEM (row)));
      g_object_set_data (G_OBJECT (gtk_menu_item_get_submenu (GTK_MENU_ITEM (row))), "paneless-asked", NULL);
    }
    gtk_widget_hide (view);
  }
  row = row_named (view, "Toolbars");
  return row ? gtk_menu_item_get_submenu (GTK_MENU_ITEM (row)) : NULL;
}

static GtkWidget *
original (gpointer row)
{
  GtkWidget *win = g_object_get_data (row, "paneless-window");
  return row_named (win ? toolbar_list (win, FALSE) : g_object_get_data (row, "paneless-list"), g_object_get_data (row, "paneless-row"));
}

static gboolean
follow (gpointer row)                                   /* LibreOffice says a moment later which toolbars are there: the tick comes by itself */
{
  GtkWidget *it = original (row);
  gint left = GPOINTER_TO_INT (g_object_get_data (row, "paneless-left")) - 1;
  if (it && gtk_widget_get_sensitive (it) && GTK_IS_CHECK_MENU_ITEM (it) && !g_str_equal (g_object_get_data (row, "paneless-row"), "Customize...")) {
    gboolean on = gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (it));
    if (on != gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (row))) {
      g_object_set (row, "toggled", on, NULL);
      menu_tick (row);
    }
  }
  g_object_set_data (row, "paneless-left", GINT_TO_POINTER (left));
  return left > 0 && gtk_widget_get_parent (row) ? G_SOURCE_CONTINUE : G_SOURCE_REMOVE;
}

static gboolean
press_later (gpointer row)                              /* after the menu has closed */
{
  GtkWidget *it = original (row);
  if (it)
    gtk_menu_item_activate (GTK_MENU_ITEM (it));
  return G_SOURCE_REMOVE;
}

static void
toolbar_row (GtkWidget *row, gpointer d)
{
  g_idle_add_full (G_PRIORITY_DEFAULT_IDLE, press_later, g_object_ref (row), g_object_unref);
}

static void
toolbar_rows (GtkWidget *menu, GtkWidget *list, GtkWidget *win)
{
  GType type = g_type_from_name ("GtkModelMenuItem");
  GList *rows = gtk_container_get_children (GTK_CONTAINER (menu)), *from, *l;
  gint pass;
  if (!type)
    return;
  g_object_set_data (G_OBJECT (menu), "paneless-ours", menu);
  for (l = rows; l; l = l->next)
    if (g_object_get_data (l->data, "paneless-row"))
      gtk_widget_destroy (l->data);
    else
      gtk_widget_hide (l->data);
  g_list_free (rows);
  from = gtk_container_get_children (GTK_CONTAINER (list));
  for (pass = 0; pass < 4; pass++) {
    if (pass == 3) {
      GtkWidget *line = gtk_separator_menu_item_new ();
      g_object_set_data (G_OBJECT (line), "paneless-row", "");
      gtk_menu_shell_append (GTK_MENU_SHELL (menu), line);
      gtk_widget_show (line);
    }
    for (l = from; l; l = l->next) {
      gchar *s = row_name (l->data);
      gint at = g_str_equal (s, "Standard") ? 0 : g_str_equal (s, "Formatting") ? 1 : g_str_equal (s, "Customize...") ? 3 : 2;
      if (*s && at == pass && !g_object_get_data (l->data, "paneless-row") && !g_str_equal (s, "Reset") && !g_str_equal (s, "Lock Toolbars")) {
        gboolean on = GTK_IS_CHECK_MENU_ITEM (l->data) && gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (l->data));
        GtkWidget *row = g_object_new (type, "text", at == 3 ? "_Customize..." : s, "action-role", at == 3 ? 0 : 1, "toggled", on, NULL);
        g_object_set_data_full (G_OBJECT (row), "paneless-row", g_strdup (s), g_free);
        g_object_set_data (G_OBJECT (row), "paneless-left", GINT_TO_POINTER (15));
        g_timeout_add_full (G_PRIORITY_HIGH, 20, follow, g_object_ref (row), g_object_unref);
        if (win)
          g_object_set_data_full (G_OBJECT (row), "paneless-window", g_object_ref (win), g_object_unref);
        else
          g_object_set_data_full (G_OBJECT (row), "paneless-list", g_object_ref (list), g_object_unref);
        g_signal_connect (row, "activate", G_CALLBACK (toolbar_row), NULL);
        gtk_menu_shell_append (GTK_MENU_SHELL (menu), row);
        gtk_widget_show (row);
      }
      g_free (s);
    }
  }
  g_list_free (from);
}

static GtkWidget *free_menu;                    /* the toolbar whose menu is opening, see free_menu_open() */
static void free_menu_rows (GtkWidget *menu);
static GtkWidget *last_frame;                   /* the document window a button went down in */

static gboolean
bar_click (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *w = g_value_get_object (v), *win = gtk_widget_get_toplevel (w), *bar, *list, *menu;
  GdkEvent *e = g_value_get_boxed (v + 1);
  pressed = e->button.button;
  if (!GTK_IS_WINDOW (win) || gtk_window_get_window_type (GTK_WINDOW (win)) != GTK_WINDOW_TOPLEVEL)
    return TRUE;
  g_set_weak_pointer (&last_frame, win);
  bar = GTK_IS_MENU_BAR (w) ? w : gtk_widget_get_ancestor (w, GTK_TYPE_MENU_BAR);
  if (e->type != GDK_BUTTON_PRESS || pressed != 3 || !bar || gtk_menu_shell_get_selected_item (GTK_MENU_SHELL (bar)) || !(list = toolbar_list (win, TRUE)))
    return TRUE;
  menu = gtk_menu_new ();
  g_object_set_data (G_OBJECT (menu), "paneless-rows", menu);
  gtk_menu_attach_to_widget (GTK_MENU (menu), win, NULL);
  toolbar_rows (menu, list, win);
  g_signal_connect (menu, "selection-done", G_CALLBACK (gtk_widget_destroy), NULL);
  gtk_menu_popup_at_pointer (GTK_MENU (menu), e);
  return TRUE;
}

/* a row that goes, together with the line above it when nothing is left between that line and the next one (or the end) */
static void
drop_row (GtkWidget *menu, const gchar *name)
{
  GtkWidget *row = row_named (menu, name), *above = NULL;
  GList *rows, *l;
  gboolean seen = FALSE, first = TRUE;
  if (!row)
    return;
  gtk_widget_hide (row);
  rows = gtk_container_get_children (GTK_CONTAINER (menu));
  for (l = rows; l; l = l->next) {
    if (l->data == row)
      seen = TRUE;
    else if (GTK_IS_SEPARATOR_MENU_ITEM (l->data)) {
      if (seen)
        break;
      above = gtk_widget_get_visible (l->data) ? l->data : NULL;
      first = TRUE;
    } else if (gtk_widget_get_visible (l->data))
      first = FALSE;
  }
  if (first && above)
    gtk_widget_hide (above);
  g_list_free (rows);
}

/* The right-click menus inside an opened chart. LibreOffice builds them in its code: other rows for every part, in its own words. Excel 2000's rows, letters
   and order are those of Microsoft's list of its command bars (KB 213552: Object/Plot, Plot Area, Series, Floor and Walls, Trendline, Format Axis). Ours press
   LibreOffice's row where it has one ("=..."), else the entry of the chart's menu bar ("Menu/Entry", office/tools/make-chartmenu.py), whose state they follow. */
struct chart_row { const gchar *text, *picture, *from; };
#define SOURCE { "Chart _Type...", "charttype", "Chart/Chart Type..." }, { "_Source Data...", NULL, "Chart/Source Data..." }
#define CLEAR { "Cle_ar", NULL, "Edit/Clear/All" }
#define PLACE { "Chart _Options...", NULL, "Chart/Chart Options..." }, { "_Location...", NULL, "Chart/Location..." }, { "" }, \
              { "3-D _View...", NULL, "Chart/3-D View..." }, { "Ch_art Window", NULL, "View/Chart Window" }, { "" }
static const struct chart_row
  chart_area[] = { { "" }, SOURCE, PLACE, { "Cu_t", "cut", "=Cut" }, { "_Copy", "copy", "=Copy" }, { "_Paste", "paste", "=Paste" }, CLEAR, { "" },
                   { "Bring to Fron_t", "front", "Chart/Bring to Front" }, { "Send to Bac_k", "back", "Chart/Send to Back" }, { "" },
                   { "Assig_n Macro...", NULL, "" }, { NULL } },
  chart_plot[] = { { "" }, SOURCE, PLACE, CLEAR, { NULL } },
  chart_series[] = { { "" }, SOURCE, { "Add T_rendline...", NULL, "Chart/Add Trendline..." }, { "" }, CLEAR, { NULL } },
  chart_floor[] = { { "" }, { "3-D _View...", NULL, "Chart/3-D View..." }, CLEAR, { NULL } },
  chart_other[] = { { "" }, CLEAR, { NULL } };
static const struct { const gchar *theirs, *ours; const struct chart_row *rows; } chart_parts[] = {
  { "Format Chart Area...", "F_ormat Chart Area...", chart_area }, { "Format Wall...", "F_ormat Plot Area...", chart_plot },
  { "Format Data Series...", "F_ormat Data Series...", chart_series }, { "Format Data Point...", "F_ormat Data Point...", chart_series },
  { "Format Floor...", "F_ormat Floor...", chart_floor }, { "Format Axis...", "F_ormat Axis...", chart_other },
  { "Format Major Grid...", "F_ormat Gridlines...", chart_other }, { "Format Minor Grid...", "F_ormat Gridlines...", chart_other },
  { "Format Title...", "F_ormat Chart Title...", chart_other }, { "Format Legend...", "F_ormat Legend...", chart_other },
  { "Format Legend Entry...", "F_ormat Legend Entry...", chart_other }, { "Format Data Labels...", "F_ormat Data Labels...", chart_other },
  { "Format Single Data Label...", "F_ormat Data Labels...", chart_other }, { "Format Trend Line...", "F_ormat Trendline...", chart_other },
  { "Format Mean Value Line...", "F_ormat Trendline...", chart_other }, { "Format X Error Bars...", "F_ormat Error Bars...", chart_other },
  { "Format Y Error Bars...", "F_ormat Error Bars...", chart_other }, { "Format Data Table...", "F_ormat Data Table...", chart_other },
  { "Format Stock Loss...", "F_ormat Down Bars...", chart_other }, { "Format Stock Gain...", "F_ormat Up Bars...", chart_other },
};

static void
axis_title (GtkWidget *w, gpointer found)       /* the list of the chart's parts, in its toolbar, says which title is chosen */
{
  if (GTK_IS_ENTRY (w) && g_str_has_suffix (gtk_entry_get_text (GTK_ENTRY (w)), "Axis Title"))
    *(gboolean *) found = TRUE;
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), axis_title, found);
}

static GtkWidget *
bar_entry (GtkWidget *win, const gchar *path, gboolean fresh)   /* an entry of the window's menu bar by its names */
{
  GtkWidget *at = NULL, *row = NULL;
  gchar **names = g_strsplit (path, "/", 0), **n;
  find_bar (win, &at);
  for (n = names; at && *n; n++) {
    row = row_named (at, *n);
    at = row ? gtk_menu_item_get_submenu (GTK_MENU_ITEM (row)) : NULL;
    if (at && fresh && !gtk_widget_get_visible (at)) {          /* LibreOffice asks for the states when a menu opens: its window stays closed */
      g_object_set_data (G_OBJECT (at), "paneless-asked", at);
      gtk_widget_show (at);
      gtk_widget_hide (at);
      g_object_set_data (G_OBJECT (at), "paneless-asked", NULL);
    }
  }
  if (n && *n)
    row = NULL;
  g_strfreev (names);
  return row;
}

static GtkWidget *
chart_original (gpointer row)
{
  const gchar *from = g_object_get_data (row, "paneless-row");
  return *from == '=' ? row_named (g_object_get_data (row, "paneless-list"), from + 1) : *from ? bar_entry (g_object_get_data (row, "paneless-window"), from, FALSE) : NULL;
}

static gboolean
chart_follow (gpointer row)
{
  GtkWidget *it = chart_original (row);
  gint left = GPOINTER_TO_INT (g_object_get_data (row, "paneless-left")) - 1;
  gtk_widget_set_sensitive (row, it && gtk_widget_get_sensitive (it));
  g_object_set_data (row, "paneless-left", GINT_TO_POINTER (left));
  return left > 0 && gtk_widget_get_parent (row) ? G_SOURCE_CONTINUE : G_SOURCE_REMOVE;
}

static gboolean
chart_press (gpointer row)
{
  GtkWidget *it = chart_original (row);
  if (it)
    gtk_menu_item_activate (GTK_MENU_ITEM (it));
  return G_SOURCE_REMOVE;
}

static void
chart_pressed (GtkWidget *row, gpointer d)
{
  const gchar *from = g_object_get_data (G_OBJECT (row), "paneless-row");
  if (*from == '=')                                             /* at once: LibreOffice's menu is gone afterwards */
    chart_press (row);
  else
    g_idle_add_full (G_PRIORITY_DEFAULT_IDLE, chart_press, g_object_ref (row), g_object_unref);
}

static void
chart_put (GtkWidget *menu, GtkWidget *win, const gchar *text, const gchar *picture, const gchar *from)
{
  GtkWidget *row;
  GdkPixbuf *pb = NULL;
  if (!*text)
    row = gtk_separator_menu_item_new ();
  else {
    if (picture) {
      gchar *path = g_strdup_printf ("/usr/share/paneless/officedlg/%s.png", picture);
      pb = gdk_pixbuf_new_from_file (path, NULL);
      g_free (path);
    }
    row = g_object_new (g_type_from_name ("GtkModelMenuItem"), "text", text, pb ? "icon" : NULL, pb, NULL);
    g_clear_object (&pb);
    g_object_set_data (G_OBJECT (row), "paneless-list", menu);
    g_object_set_data_full (G_OBJECT (row), "paneless-window", g_object_ref (win), g_object_unref);
    g_object_set_data (G_OBJECT (row), "paneless-left", GINT_TO_POINTER (15));
    g_signal_connect (row, "activate", G_CALLBACK (chart_pressed), NULL);
  }
  g_object_set_data_full (G_OBJECT (row), "paneless-row", g_strdup (from ? from : ""), g_free);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), row);
  gtk_widget_show (row);
  if (*text) {
    if (from && *from && *from != '=')
      bar_entry (win, from, TRUE);
    chart_follow (row);
    g_timeout_add_full (G_PRIORITY_HIGH, 20, chart_follow, g_object_ref (row), g_object_unref);
  }
}

static gboolean
chart_menu (GtkWidget *menu)
{
  GList *rows, *l;
  const struct chart_row *r;
  gchar *from = NULL;
  gint i, part = -1;
  if (!last_frame || !g_type_from_name ("GtkModelMenuItem") || !row_named (menu, "Data Ranges...") || !bar_entry (last_frame, "Chart/Chart Options...", FALSE))
    return FALSE;
  rows = gtk_container_get_children (GTK_CONTAINER (menu));
  for (l = rows; l && part < 0; l = l->next) {
    gchar *s = row_name (l->data);
    for (i = 0; part < 0 && i < (gint) G_N_ELEMENTS (chart_parts); i++)
      if (g_str_equal (s, chart_parts[i].theirs))
        part = i;
    g_free (s);
  }
  if (part >= 0) {
    const gchar *text = chart_parts[part].ours;
    gboolean axis = FALSE;
    g_object_set_data (G_OBJECT (menu), "paneless-ours", menu);
    for (l = rows; l; l = l->next)
      gtk_widget_hide (l->data);
    if (g_str_equal (text, "F_ormat Chart Title...")) {
      axis_title (last_frame, &axis);
      if (axis)
        text = "F_ormat Axis Title...";
    }
    from = g_strconcat ("=", chart_parts[part].theirs, NULL);
    chart_put (menu, last_frame, text, "format", from);
    g_free (from);
    for (r = chart_parts[part].rows; r->text; r++)
      chart_put (menu, last_frame, r->text, r->picture, r->from);
  }
  g_list_free (rows);
  return part >= 0;
}

static void
context_menu (GtkWidget *menu)
{
  GList *rows, *l;
  gint i, less = -1, more = -1, words = 0;
  gboolean spelling_menu = FALSE, there[3] = { FALSE, FALSE, FALSE }, text = FALSE;
  static const gchar *const edit[3][3] = { { "Cut", "Cu_t", "cut" }, { "Copy", "_Copy", "copy" }, { "Paste", "_Paste", "paste" } };
  GtkWidget *ignore = NULL, *list;
  if (g_str_equal (gtk_widget_get_name (menu), "office-customize-menu"))      /* Tools > Customize shows a menu to be changed: paneless_customize.py */
    return;
  if (GTK_IS_MENU_ITEM (gtk_menu_get_attach_widget (GTK_MENU (menu))) && row_named (menu, "Chart Options...")) {        /* Excel 2000 has them in the right-click menu only */
    static const gchar *const only[] = { "Bring to Front", "Send to Back" };
    for (i = 0; i < 2; i++)
      if (row_named (menu, only[i]))
        gtk_widget_hide (row_named (menu, only[i]));
    return;
  }
  if (GTK_IS_MENU_ITEM (gtk_menu_get_attach_widget (GTK_MENU (menu))) && row_named (menu, "Lock Toolbars") && !g_object_get_data (G_OBJECT (menu), "paneless-asked"))
    toolbar_rows (menu, menu, NULL);
  if (GTK_IS_MENU_ITEM (gtk_menu_get_attach_widget (GTK_MENU (menu))) || g_object_get_data (G_OBJECT (menu), "paneless-rows"))
    return;                                  /* a menu of the menu bar or a submenu */
  if (free_menu && row_named (menu, "Visible Buttons")) {
    g_object_set_data (G_OBJECT (menu), "paneless-rows", menu);
    free_menu_rows (menu);
    return;
  }
  g_object_set_data (G_OBJECT (menu), "paneless-rows", menu);
  if (pressed == 3 && row_named (menu, "Customize Toolbar...") && (list = toolbar_list (last_frame, TRUE))) {
    toolbar_rows (menu, list, last_frame);
    return;
  }
  if (chart_menu (menu))
    return;
  /* Word 2000: on a link the submenu "Hyperlink" stands in place of the command; no Synonyms there, nor in a list (Microsoft KB 229749) */
  if ((list = row_named (menu, "Hyperlink")) && gtk_menu_item_get_submenu (GTK_MENU_ITEM (list)) && gtk_widget_get_visible (list)) {
    drop_row (menu, "Hyperlink...");
    drop_row (menu, "Synonyms");
  }
  if (row_named (menu, "Increase Indent") || row_named (menu, "Decrease Indent"))
    drop_row (menu, "Synonyms");
  rows = gtk_container_get_children (GTK_CONTAINER (menu));
  if (GTK_IS_ENTRY (gtk_menu_get_attach_widget (GTK_MENU (menu))) || row_named (menu, "Insert Emoji")) {      /* a text field: GTK's emoji, LibreOffice's character box */
    for (l = rows; l; l = l->next) {
      gchar *s = row_name (l->data);
      if (g_str_equal (s, "Insert Emoji") || g_str_has_prefix (s, "Special Character"))
        gtk_widget_hide (l->data);
      g_free (s);
    }
    g_list_free (rows);
    return;
  }
  for (l = rows, i = 0; l; l = l->next, i++) {
    gchar *s = row_name (l->data);
    gint k;
    for (k = 0; k < 3; k++)
      if (g_str_equal (s, edit[k][0]))
        there[k] = TRUE;
    if (i == 0)                              /* all three left out: text in Word and PowerPoint, an empty slide */
      text = g_str_equal (s, "Font...") || g_str_equal (s, "Ruler") || g_str_has_suffix (s, "crease Indent");
    if (g_str_equal (s, "Decrease Indent"))
      less = i;
    else if (g_str_equal (s, "Increase Indent"))
      more = i;
    else if (g_str_equal (s, "Ignore"))
      ignore = l->data;
    else if (g_str_equal (s, "Ignore All"))
      spelling_menu = TRUE;
    g_free (s);
  }
  if (spelling_menu) {
    if (ignore)
      gtk_widget_hide (ignore);
    for (l = rows; l && !GTK_IS_SEPARATOR_MENU_ITEM (l->data) && l->data != ignore; l = l->next)
      if (gtk_widget_get_visible (l->data)) {
        if (++words > 5)
          gtk_widget_hide (l->data);
        else if (gtk_widget_is_sensitive (l->data))
          bold_label (l->data, NULL);
      }
  }
  if (less >= 0 && more < 0)
    grey_row (menu, "_Increase Indent", "indent", less + 1);
  else if (more >= 0 && less < 0)
    grey_row (menu, "_Decrease Indent", "outdent", more);
  if (!spelling_menu && (text || there[0] || there[1] || there[2])) {
    if (text) {
      GtkWidget *line = gtk_separator_menu_item_new ();
      gtk_menu_shell_insert (GTK_MENU_SHELL (menu), line, 0);
      gtk_widget_show (line);
    }
    for (i = 0; i < 3; i++)
      if (!there[i])
        grey_row (menu, edit[i][1], edit[i][2], i);
  }
  g_list_free (rows);
}

/* ---- a toolbar that lies free. LibreOffice paints its title itself, grey, with the arrow and the cross at the right end. Office 2000's is 15 px high in
   the title bars' colour: a white arrow at the left, the name in plain letters, a raised button with the cross at the right (measured on a picture of
   Word 2000's "Tables and Borders", qa/round21/office/INTEGRATION.md). Painted over LibreOffice's; a click on our arrow or cross goes to its own. */
static gboolean
free_bar (GtkWidget *win)
{
  return GTK_IS_WINDOW (win) && gtk_window_get_window_type (GTK_WINDOW (win)) == GTK_WINDOW_TOPLEVEL && !gtk_window_get_decorated (GTK_WINDOW (win))
         && gtk_window_get_type_hint (GTK_WINDOW (win)) == GDK_WINDOW_TYPE_HINT_TOOLBAR;
}

static void
colour (cairo_t *cr, GtkWidget *w, const gchar *name, const gchar *otherwise)
{
  GdkRGBA c;
  if (!gtk_style_context_lookup_color (gtk_widget_get_style_context (w), name, &c))
    gdk_rgba_parse (&c, otherwise);
  gdk_cairo_set_source_rgba (cr, &c);
}

static void
block (cairo_t *cr, gdouble x, gdouble y, gdouble w, gdouble h)
{
  cairo_rectangle (cr, x, y, w, h);
  cairo_fill (cr);
}

static gboolean
free_bar_draw (GtkWidget *sheet, cairo_t *cr, gpointer d)
{
  static const gchar *const cross[] = { "##  ##", " #### ", "  ##  ", " #### ", "##  ##" };
  GtkWidget *win = gtk_widget_get_toplevel (sheet);
  gint w = gtk_widget_get_allocated_width (sheet), h = gtk_widget_get_allocated_height (sheet), x, y, b = w - 16;
  const gchar *name = gtk_window_get_title (GTK_WINDOW (win));
  if (!free_bar (win))
    return FALSE;
  cairo_set_antialias (cr, CAIRO_ANTIALIAS_NONE);
  colour (cr, win, "bg_color", "#d4d0c8");
  block (cr, 0, 0, w, 23);
  block (cr, 0, 0, 3, h);
  block (cr, w - 3, 0, 3, h);
  block (cr, 0, h - 2, w, 2);
  colour (cr, win, "border_bright", "#ffffff");
  block (cr, 0, 0, w - 1, 1);
  block (cr, 0, 0, 1, h - 1);
  colour (cr, win, "border_shade", "#808080");
  block (cr, w - 2, 1, 1, h - 2);
  block (cr, 1, h - 2, w - 2, 1);
  colour (cr, win, "border_dark", "#404040");
  block (cr, w - 1, 0, 1, h);
  block (cr, 0, h - 1, w, 1);
  colour (cr, win, "selected_bg_color", "#0a246a");
  block (cr, 3, 3, w - 7, 15);
  colour (cr, win, "selected_fg_color", "#ffffff");
  for (y = 0; y < 4; y++)
    block (cr, 6 + y, 9 + y, 7 - 2 * y, 1);
  if (name && b > 24) {
    PangoLayout *l = gtk_widget_create_pango_layout (win, name);
    PangoFontDescription *f = pango_font_description_from_string ("Tahoma");
    pango_font_description_set_absolute_size (f, 11 * PANGO_SCALE);
    pango_layout_set_font_description (l, f);
    cairo_save (cr);
    cairo_rectangle (cr, 19, 3, b - 20, 15);
    cairo_clip (cr);
    cairo_move_to (cr, 19, 15 - PANGO_PIXELS (pango_layout_get_baseline (l)));
    pango_cairo_show_layout (cr, l);
    cairo_restore (cr);
    pango_font_description_free (f);
    g_object_unref (l);
  }
  colour (cr, win, "border_dark", "#404040");
  block (cr, b, 4, 11, 13);
  colour (cr, win, "border_bright", "#ffffff");
  block (cr, b, 4, 10, 12);
  colour (cr, win, "border_shade", "#808080");
  block (cr, b + 1, 5, 9, 11);
  colour (cr, win, "bg_color", "#d4d0c8");
  block (cr, b + 1, 5, 8, 10);
  colour (cr, win, "fg_color", "#000000");
  for (y = 0; y < 5; y++)
    for (x = 0; x < 6; x++)
      if (cross[y][x] == '#')
        block (cr, b + 2 + x, 8 + y, 1, 1);
  return FALSE;
}

static void
free_bar_watch (GtkWidget *w, gpointer win)
{
  if (GTK_IS_EVENT_BOX (w)) {
    if (!g_object_get_data (G_OBJECT (w), "paneless-free")) {
      g_object_set_data (G_OBJECT (w), "paneless-free", w);
      g_signal_connect_after (w, "draw", G_CALLBACK (free_bar_draw), NULL);
      g_signal_connect_object (win, "notify::title", G_CALLBACK (gtk_widget_queue_draw), w, G_CONNECT_SWAPPED);
    }
  } else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), free_bar_watch, win);
}

/* The arrow opens LibreOffice's menu of that toolbar with Office 2000's one line in it, "Add or Remove Buttons"; "Customize..." stands at the end of the
   list of buttons. It opens when the button of the mouse is up again: a menu that opens away from the pointer would close at once. */
static gboolean
free_menu_place (gpointer menu)
{
  GtkWidget *bar = free_menu, *top = gtk_widget_get_toplevel (menu);
  gint x, y;
  g_clear_weak_pointer (&free_menu);
  if (!bar || !gtk_widget_get_mapped (menu) || !gtk_widget_get_window (bar))
    return G_SOURCE_REMOVE;
  gdk_window_get_origin (gtk_widget_get_window (bar), &x, &y);
  gtk_window_move (GTK_WINDOW (top), x + 3, y + 18);
  return G_SOURCE_REMOVE;
}

static void
free_menu_customize (GtkWidget *row, gpointer original)
{
  gtk_menu_item_activate (original);
}

static void
free_menu_rows (GtkWidget *menu)
{
  GList *rows = gtk_container_get_children (GTK_CONTAINER (menu)), *l;
  GtkWidget *buttons = row_named (menu, "Visible Buttons"), *customize = row_named (menu, "Customize Toolbar..."), *list, *row;
  for (l = rows; l; l = l->next)
    if (l->data != buttons)
      gtk_widget_hide (l->data);
  g_list_free (rows);
  g_object_set (buttons, "text", "_Add or Remove Buttons", NULL);
  if (customize && (list = gtk_menu_item_get_submenu (GTK_MENU_ITEM (buttons))) && !row_named (list, "Customize...")) {
    row = gtk_separator_menu_item_new ();
    gtk_menu_shell_append (GTK_MENU_SHELL (list), row);
    gtk_widget_show (row);
    row = g_object_new (g_type_from_name ("GtkModelMenuItem"), "text", "_Customize...", NULL);
    g_signal_connect_object (row, "activate", G_CALLBACK (free_menu_customize), customize, 0);
    gtk_menu_shell_append (GTK_MENU_SHELL (list), row);
    gtk_widget_show (row);
  }
  g_idle_add_full (G_PRIORITY_HIGH, free_menu_place, g_object_ref (menu), g_object_unref);
}

static gboolean
free_menu_open (gpointer sheet)
{
  GdkEvent *e;
  if (!gtk_widget_get_mapped (sheet))
    return G_SOURCE_REMOVE;
  e = gdk_event_new (GDK_BUTTON_PRESS);
  e->button.window = g_object_ref (gtk_widget_get_window (sheet));
  e->button.time = GDK_CURRENT_TIME;
  e->button.button = 1;
  e->button.x = gtk_widget_get_allocated_width (sheet) - 31;
  e->button.y = 12;
  gdk_event_set_device (e, gdk_seat_get_pointer (gdk_display_get_default_seat (gtk_widget_get_display (sheet))));
  g_set_weak_pointer (&free_menu, sheet);
  gtk_main_do_event (e);
  gdk_event_free (e);
  return G_SOURCE_REMOVE;
}

/* LibreOffice's cross lies 14 px from the right end, its arrow 31 px: a click on our cross is moved there before LibreOffice sees it, one on our title
   where LibreOffice has them goes to the edge above them, which moves the toolbar too */
static gboolean
free_bar_click (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  static gboolean on_arrow;
  GtkWidget *w = g_value_get_object (v);
  GdkEventButton *e = g_value_get_boxed (v + 1);
  gint width = gtk_widget_get_allocated_width (w);
  if (!g_object_get_data (G_OBJECT (w), "paneless-free") || !free_bar (gtk_widget_get_toplevel (w)) || e->window != gtk_widget_get_window (w) || e->button != 1
      || free_menu)
    return TRUE;
  if (e->type == GDK_BUTTON_RELEASE && on_arrow) {
    on_arrow = FALSE;
    e->button = 9;                                      /* LibreOffice knows no such button */
    g_idle_add_full (G_PRIORITY_DEFAULT_IDLE, free_menu_open, g_object_ref (w), g_object_unref);
    return TRUE;
  }
  if (e->y < 3 || e->y >= 18)
    return TRUE;
  if (e->x >= width - 16 && e->x < width - 5) {
    e->x = width - 14; e->y = 12;
  } else if (e->x < 16) {
    on_arrow = e->type == GDK_BUTTON_PRESS;
    e->button = 9;
  } else if (e->x >= width - 42)
    e->y = 4;
  return TRUE;
}

static gboolean
on_show (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  gpointer w = g_value_get_object (v);
  if (GTK_IS_TREE_VIEW (w))
    size_list (w);
  else if (GTK_IS_MENU (w))
    context_menu (w);
  else if (GTK_IS_LABEL (w) && !g_object_get_data (w, "paneless-tip") && g_str_equal (G_OBJECT_TYPE_NAME (gtk_widget_get_toplevel (w)), "GtkTooltipWindow")) {
    g_object_set_data (w, "paneless-tip", w);
    g_signal_connect (w, "notify::label", G_CALLBACK (tip_text), NULL);
    tip_text (w, NULL, NULL);
  }
  else if (GTK_IS_LABEL (w) && g_str_equal (id_of (w), "secondary_label") && !*gtk_label_get_text (w))
    gtk_widget_hide (w);        /* LibreOffice shows it empty: the box gets too high and the text is not level with the icon */
  else if (GTK_IS_WINDOW (w)) {
    const gchar *id = id_of (w);
    const gchar *t = gtk_window_get_title (w), *app = GTK_IS_MESSAGE_DIALOG (w) ? program_of (w) : NULL;
    if (GTK_IS_MESSAGE_DIALOG (w) && !app)                      /* no window yet: the program that is starting */
      app = app_names[last_program ()];
    if (app && (!t || !*t || g_str_equal (t, "Windows")))       /* Office 2000's message boxes carry the program's name */
      gtk_window_set_title (w, app);
    if (!GTK_IS_DIALOG (w) && gtk_window_get_window_type (w) == GTK_WINDOW_TOPLEVEL && !g_object_get_data (w, "paneless-frame")) {
      g_object_set_data (w, "paneless-frame", w);
      g_signal_connect (w, "notify::title", G_CALLBACK (frame_name), NULL);
      g_signal_connect (w, "notify::is-active", G_CALLBACK (frame_active), NULL);
      g_signal_connect (w, "notify::icon-name", G_CALLBACK (frame_name), NULL);
      frame_name (w, NULL, NULL);
    }
    if (gtk_window_get_type_hint (w) == GDK_WINDOW_TYPE_HINT_SPLASHSCREEN)
      no_splash (w);
    if (g_str_has_prefix (id, "DocRecovery") && !g_object_get_data (w, "paneless-recovery")) {
      g_object_set_data (w, "paneless-recovery", w);
      gtk_window_set_icon_name (w, app_icons[last_program ()]);         /* taskbar button */
      g_signal_connect (w, "key-press-event", G_CALLBACK (recovery_key), NULL);
    }
    if (g_str_equal (id, "SpellingDialog"))
      spelling (w);
    if (g_str_equal (id, "OptionsDialog") && !g_object_get_data (w, "paneless-title")) {
      g_object_set_data (w, "paneless-title", w);
      g_signal_connect (w, "notify::title", G_CALLBACK (options_title), NULL);
      options_title (w, NULL, NULL);
    }
    if (g_str_equal (id, "PrintDialog") && !g_object_get_data (w, "paneless-layout")) {
      g_object_set_data (w, "paneless-layout", w);
      print_layout (w);
    }
    if (g_str_equal (id, "AboutDialog") && !g_object_get_data (w, "paneless-about")) {
      g_object_set_data (w, "paneless-about", w);
      about_box (w);
    }
    if (GTK_IS_DIALOG (w))
      group_boxes (w, NULL);
  }
  return TRUE;
}

/* Office 2000's menus: beside a picture or a tick the navy bar begins after its button. The theme (PANELESS-Office) cannot see what a row holds, so
   the row gets a class here. */
static void
mark_row (GtkWidget *row, const gchar *name, gboolean on)
{
  GtkStyleContext *c = gtk_widget_get_style_context (row);
  if (on)
    gtk_style_context_add_class (c, name);
  else
    gtk_style_context_remove_class (c, name);
}

static void
menu_tick (GtkWidget *w)
{
  mark_row (w, "paneless-ticked", gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (w)));
}

/* The pictures in a menu. LibreOffice hands the menu a 16 px picture, which GTK enlarges smoothly on a 200 % screen and only makes paler when the
   command is greyed. Here it is enlarged dot by dot, as Windows' own small pictures are everywhere else, and greyed as Office 2000 did it (and as greyed
   text looks): the dark dots in the shadow colour with a white edge below and to the right. Asked again whenever the menu opens or the command
   changes its state; the first picture is kept, because LibreOffice puts a new one in only when the picture itself changes. */
#define PIC 16
static GdkPixbuf *
greyed (GdkPixbuf *pb)
{
  GdkPixbuf *src = gdk_pixbuf_add_alpha (pb, FALSE, 0, 0, 0);
  gint w = gdk_pixbuf_get_width (src), h = gdk_pixbuf_get_height (src), x, y, step;
  GdkPixbuf *out = gdk_pixbuf_new (GDK_COLORSPACE_RGB, TRUE, 8, w, h);
  guchar *s = gdk_pixbuf_get_pixels (src), *d = gdk_pixbuf_get_pixels (out);
  gint sr = gdk_pixbuf_get_rowstride (src), dr = gdk_pixbuf_get_rowstride (out);
  gdk_pixbuf_fill (out, 0);
  for (step = 1; step >= 0; step--)          /* the white edge first, the grey dots over it */
    for (y = 0; y + step < h; y++)
      for (x = 0; x + step < w; x++) {
        guchar *a = s + y * sr + 4 * x, *b = d + (y + step) * dr + 4 * (x + step);
        if (a[3] > 127 && (a[0] * 30 + a[1] * 59 + a[2] * 11) / 100 < 176) {
          b[0] = b[1] = b[2] = step ? 255 : 128;
          b[3] = 255;
        }
      }
  g_object_unref (src);
  return out;
}

static void
menu_picture (GtkWidget *w)
{
  gint k = gtk_widget_get_scale_factor (w);
  GtkImageType kind = gtk_image_get_storage_type (GTK_IMAGE (w));
  GdkPixbuf *pb = NULL, *now, *big;
  cairo_surface_t *s;
  GtkWidget *row = gtk_widget_get_ancestor (w, GTK_TYPE_MENU_ITEM);
  if (!row)
    return;
  mark_row (row, "paneless-picture", kind != GTK_IMAGE_EMPTY);
  if (GTK_IS_BOX (gtk_widget_get_parent (w)))
    gtk_box_set_spacing (GTK_BOX (gtk_widget_get_parent (w)), 0);   /* the text starts where it does in a row without a picture */
  if (kind == GTK_IMAGE_PIXBUF) {
    if ((pb = gtk_image_get_pixbuf (GTK_IMAGE (w))))
      g_object_ref (pb);
  } else if (kind == GTK_IMAGE_GICON) {
    GIcon *icon = NULL;
    gtk_image_get_gicon (GTK_IMAGE (w), &icon, NULL);
    if (GDK_IS_PIXBUF (icon))                /* one of ours, see context_menu() */
      pb = g_object_ref (GDK_PIXBUF (icon));
    else if (G_IS_BYTES_ICON (icon)) {
      GInputStream *in = g_loadable_icon_load (G_LOADABLE_ICON (icon), PIC, NULL, NULL, NULL);
      if (in) {
        pb = gdk_pixbuf_new_from_stream (in, NULL, NULL);
        g_object_unref (in);
      }
    }
  } else if (kind == GTK_IMAGE_SURFACE && (pb = g_object_get_data (G_OBJECT (w), "paneless-picture"))) {
    if (GPOINTER_TO_INT (g_object_get_data (G_OBJECT (w), "paneless-drawn")) == 1 + gtk_widget_is_sensitive (w))
      return;                                /* only the highlight moved */
    g_object_ref (pb);
  }
  if (!pb)
    return;
  if (gdk_pixbuf_get_width (pb) <= 24 && gdk_pixbuf_get_height (pb) <= 24) {
    if (kind != GTK_IMAGE_SURFACE)
      g_object_set_data_full (G_OBJECT (w), "paneless-picture", g_object_ref (pb), g_object_unref);
    now = gtk_widget_is_sensitive (w) ? g_object_ref (pb) : greyed (pb);
    big = gdk_pixbuf_scale_simple (now, gdk_pixbuf_get_width (pb) * k, gdk_pixbuf_get_height (pb) * k, GDK_INTERP_NEAREST);
    s = gdk_cairo_surface_create_from_pixbuf (big, k, NULL);
    gtk_image_set_from_surface (GTK_IMAGE (w), s);
    g_object_set_data (G_OBJECT (w), "paneless-drawn", GINT_TO_POINTER (1 + gtk_widget_is_sensitive (w)));
    cairo_surface_destroy (s);
    g_object_unref (big);
    g_object_unref (now);
    if (!g_object_get_data (G_OBJECT (w), "paneless-watched")) {
      g_object_set_data (G_OBJECT (w), "paneless-watched", w);
      g_signal_connect (w, "state-flags-changed", G_CALLBACK (menu_picture), NULL);
    }
  }
  g_object_unref (pb);
}

static gboolean
on_map (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  gpointer w = g_value_get_object (v);
  if (free_bar (w))
    free_bar_watch (w, w);
  else if (GTK_IS_IMAGE (w))
    menu_picture (w);
  else if (GTK_IS_CHECK_MENU_ITEM (w)) {
    if (!g_object_get_data (w, "paneless-watched")) {
      g_object_set_data (w, "paneless-watched", w);
      g_signal_connect (w, "toggled", G_CALLBACK (menu_tick), NULL);
    }
    menu_tick (w);
  }
  else if (GTK_IS_TREE_VIEW (w))
    size_list (w);
  else if (GTK_IS_CONTAINER (w) && g_str_equal (id_of (w), "StartCenter"))
    workspace (w);
  else if (GTK_IS_MENU_ITEM (w) && GTK_IS_MENU_BAR (gtk_widget_get_parent (w)))
    menu_soon (gtk_widget_get_toplevel (w));
  else if (GTK_IS_BOX (w) && g_str_equal (id_of (w), "searchbox"))
    plain (w, NULL);
  else if (GTK_IS_BOX (w) && g_str_equal (id_of (w), "TabButtons"))
    sheet_tabs (w);
  else if (GTK_IS_FRAME (w))
    group_box (w);
  else if (GTK_IS_BUTTON_BOX (w) && GTK_IS_DIALOG (gtk_widget_get_toplevel (w)))
    ok_first (w);
  else if (GTK_IS_ENTRY (w) && gtk_widget_get_parent (w) && g_str_equal (id_of (gtk_widget_get_parent (w)), "TabBarEdit"))
    tab_name (w, NULL, NULL);
  else if (GTK_IS_ENTRY (w) && g_str_equal (id_of (w), "savedir") && g_str_equal (id_of (gtk_widget_get_toplevel (w)), "DocRecoveryBrokenDialog"))
    folder_field (w);
  else if (GTK_IS_ENTRY (w) && g_str_equal (id_of (w), "searchEntry") && g_str_equal (id_of (gtk_widget_get_toplevel (w)), "OptionsDialog"))
    gtk_widget_hide (w);        /* Office 2000 had none; the tree below shows every page */
  else if (GTK_IS_ENTRY (w) && g_str_equal (id_of (gtk_widget_get_toplevel (w)), "FindReplaceDialog") && !g_object_get_data (w, "paneless-cross")) {
    g_object_set_data (w, "paneless-cross", w);
    g_signal_connect (w, "notify::secondary-icon-storage-type", G_CALLBACK (no_cross), NULL);
    no_cross (w, NULL, NULL);
  }
  return TRUE;
}

/* ---- a letter in a menu that was opened with the mouse: GTK gives it to the menu bar as long as no row is marked (Format, then P, opened File).
 * The same rule as menu_key() of the keys module, which stays out of Office */
static guint
row_letter (GtkWidget *w)
{
  if (GTK_IS_LABEL (w))
    return gtk_label_get_mnemonic_keyval (GTK_LABEL (w));
  guint k = GDK_KEY_VoidSymbol;
  if (GTK_IS_CONTAINER (w)) {
    GList *l = gtk_container_get_children (GTK_CONTAINER (w));
    for (GList *i = l; i && k == GDK_KEY_VoidSymbol; i = i->next)
      k = row_letter (i->data);
    g_list_free (l);
  }
  return k;
}

static gboolean
menu_letter (GtkWidget *grab, GdkEventKey *ev, gpointer data)
{
  if (ev->type != GDK_KEY_PRESS || ev->is_modifier || (ev->state & (GDK_CONTROL_MASK | GDK_MOD1_MASK)) || !GTK_IS_MENU_SHELL (grab))
    return FALSE;
  gunichar c = gdk_keyval_to_unicode (ev->keyval);
  if (!g_unichar_isalnum (c))
    return FALSE;
  GtkWidget *s = grab, *i, *sub;
  while ((i = gtk_menu_shell_get_selected_item (GTK_MENU_SHELL (s))) && (sub = gtk_menu_item_get_submenu (GTK_MENU_ITEM (i))) && gtk_widget_get_mapped (sub))
    s = sub;
  if (!GTK_IS_MENU (s) || i)                              /* a marked row: GTK does it right */
    return FALSE;
  while ((i = gtk_menu_shell_get_parent_shell (GTK_MENU_SHELL (s))) && GTK_IS_MENU (i))
    s = i;                                                /* a submenu that only hangs open */
  if (!i)
    return FALSE;
  GList *l = gtk_container_get_children (GTK_CONTAINER (s));
  GtkWidget *hit = NULL;
  for (GList *n = l; n && !hit; n = n->next)
    if (gtk_widget_get_visible (n->data) && !GTK_IS_SEPARATOR_MENU_ITEM (n->data) && row_letter (n->data) == gdk_keyval_to_lower (ev->keyval))
      hit = n->data;
  g_list_free (l);
  if (hit && gtk_widget_is_sensitive (hit))
    gtk_widget_mnemonic_activate (hit, FALSE);
  return TRUE;                                            /* no such row: nothing happens, as in Windows */
}

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  const gchar *prg = g_get_prgname (), *e = g_getenv ("PANELESS_OFFICEDLG");
  gchar *exe = g_file_read_link ("/proc/self/exe", NULL);
  gboolean lo = (prg && strstr (prg, "soffice")) || (exe && strstr (exe, "/soffice.bin"));
  g_free (exe);
  if (!lo || (e && !strcmp (e, "0")))
    return;
  g_type_class_ref (GTK_TYPE_WIDGET);
  g_type_class_ref (GTK_TYPE_ENTRY);
G_GNUC_BEGIN_IGNORE_DEPRECATIONS
  gtk_key_snooper_install ((GtkKeySnoopFunc) menu_letter, NULL);
G_GNUC_END_IGNORE_DEPRECATIONS
  g_signal_add_emission_hook (g_signal_lookup ("show", GTK_TYPE_WIDGET), 0, on_show, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("hierarchy-changed", GTK_TYPE_WIDGET), 0, on_hierarchy, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, on_map, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("changed", GTK_TYPE_EDITABLE), 0, on_changed, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, tab_click, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, tab_mouse, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-release-event", GTK_TYPE_WIDGET), 0, tab_mouse, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("motion-notify-event", GTK_TYPE_WIDGET), 0, tab_mouse, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("drag-motion", GTK_TYPE_WIDGET), 0, tab_dragged, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("drag-drop", GTK_TYPE_WIDGET), 0, tab_dragged, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, bar_click, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, free_bar_click, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-release-event", GTK_TYPE_WIDGET), 0, free_bar_click, NULL, NULL);
}

G_MODULE_EXPORT const gchar *
g_module_check_init (GModule *m)
{
  g_module_make_resident (m);
  return NULL;
}
