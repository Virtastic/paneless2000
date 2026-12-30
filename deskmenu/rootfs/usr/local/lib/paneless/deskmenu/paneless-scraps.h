/* Scraps on the desktop: part of paneless-deskmenu-module.c. Text dropped on the desktop or pasted there becomes a file
 * "WordPad Document Scrap '...'.shs"; paneless-scrap --new (explorer/ scraps.py) gives it its name and writes it. */
static const gchar *const SCRAP_RTF[] = { "text/rtf", "application/rtf", "text/richtext", "Rich Text Format", NULL };
static const gchar *const SCRAP_TEXT[] = { "UTF8_STRING", "text/plain;charset=utf-8", "text/plain", "STRING", "TEXT", NULL };
static const gchar *const SCRAP_FILES[] = { "text/uri-list", "x-special/gnome-copied-files", "XFDESKTOP_ICON", "text/x-moz-url",
                                            "_NETSCAPE_URL", NULL };

#define SCRAP_INFO 0x5254

typedef struct { GdkAtom rtf, text; GtkSelectionData *got_rtf; gint x, y; } Scrap;

/* which of the offered formats to ask for; FALSE: files, an address or nothing readable */
static gboolean
scrap_pick (GdkAtom *a, gint n, Scrap *s)
{
  gint rtf = 99, text = 99;
  gboolean files = FALSE;
  for (gint i = 0; i < n; i++) {
    gchar *name = gdk_atom_name (a[i]);
    files = files || g_strv_contains (SCRAP_FILES, name);
    for (gint k = 0; SCRAP_RTF[k]; k++)
      if (k < rtf && !strcmp (name, SCRAP_RTF[k]))
        rtf = k;
    for (gint k = 0; SCRAP_TEXT[k]; k++)
      if (k < text && !strcmp (name, SCRAP_TEXT[k]))
        text = k;
    g_free (name);
  }
  if (s) {
    s->rtf = rtf < 99 ? gdk_atom_intern (SCRAP_RTF[rtf], FALSE) : GDK_NONE;
    s->text = text < 99 ? gdk_atom_intern (SCRAP_TEXT[text], FALSE) : GDK_NONE;
  }
  return !files && text < 99;
}

static gboolean
scrap_offered (GdkDragContext *ctx, Scrap *s)
{
  GList *l = gdk_drag_context_list_targets (ctx);
  gint n = 0;
  GdkAtom *a = g_new (GdkAtom, g_list_length (l) + 1);
  for (; l; l = l->next)
    a[n++] = GDK_POINTER_TO_ATOM (l->data);
  gboolean ok = scrap_pick (a, n, s);
  g_free (a);
  return ok;
}

typedef struct { GtkWidget *iv; gint x, y; GBytes *b; gchar *dir; } Make;

/* the name is known (one line, the full path): the icon is to lie where the text was dropped, then the file is made */
static void
scrap_named (GObject *p, GAsyncResult *r, gpointer d)
{
  Make *k = d;
  GBytes *out = NULL;
  if (g_subprocess_communicate_finish (G_SUBPROCESS (p), r, &out, NULL, NULL) && out && k->iv) {
    gchar *path = g_strndup (g_bytes_get_data (out, NULL), g_bytes_get_size (out));
    gint row, col;
    if (*g_strchomp (path) && X.widget_to_slot (k->iv, k->x, k->y, &row, &col)) {
      X.pending (k->iv, path, row, col, k->x - 37, k->y - 18);
      NewWait *w = g_new0 (NewWait, 1);                 /* moves it there once it is on the desktop, as after a rename */
      w->iv = k->iv;
      w->file = g_file_new_for_path (path);
      w->old = g_file_new_for_path ("/nonexistent");
      w->row = row;
      w->col = col;
      g_timeout_add (100, new_wait_tick, w);
    }
    g_free (path);
  }
  if (out)
    g_bytes_unref (out);
  GSubprocess *n = g_subprocess_new (G_SUBPROCESS_FLAGS_STDIN_PIPE, NULL, "paneless-scrap", "--new", k->dir, NULL);
  if (n) {
    g_subprocess_communicate_async (n, k->b, NULL, NULL, NULL);     /* keeps itself alive until it is done */
    g_object_unref (n);
  }
  if (k->iv)
    g_object_remove_weak_pointer (G_OBJECT (k->iv), (gpointer *) &k->iv);
  g_bytes_unref (k->b);
  g_free (k->dir);
  g_free (k);
}

/* "<bytes of RTF>\n", the RTF, the text: through a pipe, so nothing of it is in the list of processes. iv, x, y: dropped there */
static void
scrap_make (GtkSelectionData *rtf, const gchar *text, GFile *folder, GtkWidget *iv, gint x, gint y)
{
  gsize n = rtf && gtk_selection_data_get_length (rtf) > 0 ? gtk_selection_data_get_length (rtf) : 0;
  if (!n && !(text && *text))
    return;
  GString *s = g_string_new (NULL);
  g_string_printf (s, "%" G_GSIZE_FORMAT "\n", n);
  if (n)
    g_string_append_len (s, (const gchar *) gtk_selection_data_get_data (rtf), n);
  if (text)
    g_string_append (s, text);
  Make *k = g_new0 (Make, 1);
  k->b = g_string_free_to_bytes (s);
  k->dir = folder ? g_file_get_path (folder) : g_strdup (g_get_user_special_dir (G_USER_DIRECTORY_DESKTOP));
  if (!k->dir)
    k->dir = g_strdup ("");
  k->x = x; k->y = y;
  if (iv && X.pending) {
    k->iv = iv;
    g_object_add_weak_pointer (G_OBJECT (iv), (gpointer *) &k->iv);
  }
  GSubprocess *p = g_subprocess_new (G_SUBPROCESS_FLAGS_STDIN_PIPE | G_SUBPROCESS_FLAGS_STDOUT_PIPE, NULL, "paneless-scrap", "--name", k->dir, NULL);
  if (p) {
    g_subprocess_communicate_async (p, k->b, NULL, scrap_named, k);
    g_object_unref (p);
  } else {
    g_bytes_unref (k->b);
    if (k->iv)
      g_object_remove_weak_pointer (G_OBJECT (iv), (gpointer *) &k->iv);
    g_free (k->dir);
    g_free (k);
  }
}

/* ---- dropped */
static void
scrap_free (gpointer d)
{
  Scrap *s = d;
  if (s->got_rtf)
    gtk_selection_data_free (s->got_rtf);
  g_free (s);
}

/* GTK only hands over what is in the widget's list; xfdesktop takes for its own whatever is there, so it is there only for a moment */
static void
scrap_targets (GtkWidget *w, Scrap *s)
{
  GtkTargetList *l = gtk_drag_dest_get_target_list (w);
  guint info;
  if (!l)
    return;
  if (s) {
    if (s->rtf != GDK_NONE && !gtk_target_list_find (l, s->rtf, &info))
      gtk_target_list_add (l, s->rtf, 0, SCRAP_INFO);
    if (!gtk_target_list_find (l, s->text, &info))
      gtk_target_list_add (l, s->text, 0, SCRAP_INFO);
    return;
  }
  for (gint k = 0; k < 2; k++)
    for (const gchar *const *n = k ? SCRAP_RTF : SCRAP_TEXT; *n; n++) {
      GdkAtom a = gdk_atom_intern (*n, FALSE);
      if (gtk_target_list_find (l, a, &info) && info == SCRAP_INFO)
        gtk_target_list_remove (l, a);
    }
}

static gboolean
scrap_motion (GtkWidget *w, GdkDragContext *ctx, gint x, gint y, guint time, gpointer d)
{
  if (!scrap_offered (ctx, NULL))
    return FALSE;
  scrap_targets (w, NULL);
  gdk_drag_status (ctx, GDK_ACTION_COPY, time);
  return TRUE;
}

static gboolean
scrap_drop (GtkWidget *w, GdkDragContext *ctx, gint x, gint y, guint time, gpointer d)
{
  Scrap *s = g_new0 (Scrap, 1);
  if (!scrap_offered (ctx, s)) {
    g_free (s);
    return FALSE;
  }
  g_object_set_data_full (G_OBJECT (ctx), "paneless-scrap", s, scrap_free);
  s->x = x; s->y = y;
  scrap_targets (w, s);
  gtk_drag_get_data (w, ctx, s->rtf != GDK_NONE ? s->rtf : s->text, time);
  return TRUE;
}

static void
scrap_received (GtkWidget *w, GdkDragContext *ctx, gint x, gint y, GtkSelectionData *sd, guint info, guint time, gpointer d)
{
  Scrap *s = g_object_get_data (G_OBJECT (ctx), "paneless-scrap");
  if (!s)
    return;
  g_signal_stop_emission_by_name (w, "drag-data-received");
  if (s->rtf != GDK_NONE && gtk_selection_data_get_target (sd) == s->rtf) {
    s->got_rtf = gtk_selection_data_copy (sd);
    s->rtf = GDK_NONE;
    gtk_drag_get_data (w, ctx, s->text, time);
    return;
  }
  scrap_targets (w, NULL);
  gchar *text = (gchar *) gtk_selection_data_get_text (sd);
  gtk_drag_finish (ctx, text || s->got_rtf, FALSE, time);
  scrap_make (s->got_rtf, text, NULL, w, s->x, s->y);
  g_free (text);
}

/* ---- pasted: these two stand in front of xfdesktop's own */
static clip_can_t files_can;
static clip_paste_t files_paste;

static gboolean
scrap_on_clipboard (Scrap *s)
{
  GdkAtom *a = NULL;
  gint n = 0;
  gboolean ok = gtk_clipboard_wait_for_targets (gtk_clipboard_get (GDK_SELECTION_CLIPBOARD), &a, &n) && scrap_pick (a, n, s);
  g_free (a);
  return ok;
}

static gboolean
scrap_can (gpointer mgr)
{
  return files_can (mgr) || scrap_on_clipboard (NULL);
}

static void
scrap_paste (gpointer mgr, GFile *target, GtkWidget *w, GClosure *c)
{
  Scrap s = { 0 };
  if (files_can (mgr) || !scrap_on_clipboard (&s)) {
    files_paste (mgr, target, w, c);
    return;
  }
  GtkClipboard *cb = gtk_clipboard_get (GDK_SELECTION_CLIPBOARD);
  GtkSelectionData *rtf = s.rtf != GDK_NONE ? gtk_clipboard_wait_for_contents (cb, s.rtf) : NULL;
  gchar *text = gtk_clipboard_wait_for_text (cb);
  scrap_make (rtf, text, target, NULL, 0, 0);
  g_free (text);
  if (rtf)
    gtk_selection_data_free (rtf);
}

/* a new icon view (realize_hook) */
static void
scrap_watch (GtkWidget *iv)
{
  if (!files_can) {
    files_can = X.clip_can;
    files_paste = X.clip_paste;
    X.clip_can = scrap_can;
    X.clip_paste = scrap_paste;
  }
  g_signal_connect (iv, "drag-motion", G_CALLBACK (scrap_motion), NULL);
  g_signal_connect (iv, "drag-drop", G_CALLBACK (scrap_drop), NULL);
  g_signal_connect (iv, "drag-data-received", G_CALLBACK (scrap_received), NULL);
}
