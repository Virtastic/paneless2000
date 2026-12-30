/* PANELESS keys: Windows 2000 keyboard behaviour for every GTK3 program.
 *
 *   Alt or F10 alone     menu mode: the first menu title is highlighted and the underlines appear, no menu opens yet;
 *                        Left/Right move, Down/Up/Enter open, a letter opens that menu, Esc/Alt/F10/click leave
 *   Alt in a dialog      the underlined letters appear at once and stay until the window closes (a window without a menu bar)
 *   Ctrl+(Shift+)Tab     next/previous property-sheet page (also Ctrl+PgDn/PgUp)
 *   plain letter         presses the button/option with that underlined letter while no text box or list has the focus
 *                        Never in a safety question: see letters_ok(). A dialog opts out with the style class
 *                        "paneless-no-letter-keys" on its window or on any widget in it. Alt+letter always works.
 *   F4                   opens/closes a drop-down list
 *   Ctrl+Z, Alt+Bksp     one-level Undo in text boxes (Undo again = redo), as the Windows edit control
 *   submenus             open after 400 ms of hovering, or with Right/Enter
 *   letters in a list    jump to the next line that starts with what is typed (new word after 1 s); GTK opens a search box
 *   right-click menu     the window under it keeps the keyboard as far as it knows, so a selected line stays navy (keep_focus)
 *   edit box menu        Undo | Cut Copy Paste Delete | Select All (user32.dll's edit menu; GTK adds "Insert Emoji", no Undo)
 *
 *   In marco (title bars): double-click on the system-menu icon closes the window. The first click opens the window menu, which
 *   takes the pointer, so marco itself never sees the second one.
 *
 * Loaded through GTK3_MODULES (/etc/X11/Xsession.d/67paneless-keys). LibreOffice, Firefox and Thunderbird do their own keyboard
 * handling and are left alone, xfdesktop is handled in deskmenu. PANELESS_REAL_KEYS=1 turns the module off.
 * Build: gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-keys.so paneless-keys-module.c \
 *        $(pkg-config --libs gtk+-3.0) */
#define GDK_DISABLE_DEPRECATION_WARNINGS
#include <gtk/gtk.h>
#include <gdk/gdkkeysyms.h>
#include <string.h>

#define MODS (GDK_CONTROL_MASK | GDK_MOD1_MASK | GDK_SHIFT_MASK | GDK_SUPER_MASK | GDK_META_MASK | GDK_MOD4_MASK)

/* ------------------------------------------------------------------ one-level undo (Windows edit control) */
typedef struct {
  gint ins_a, ins_b;            /* inserted range, ins_a < 0: none */
  gint del_at;                  /* where deleted text was, < 0: none */
  gchar *del;
  gboolean busy, fresh;         /* fresh: a deletion that an insertion at the same place joins (typing over a selection) */
  gulong h1, h2;
  GtkTextBuffer *buf;
} Undo;

static GQuark q_undo;

static void
undo_reset (Undo *u)
{
  u->ins_a = u->ins_b = u->del_at = -1;
  g_clear_pointer (&u->del, g_free);
  u->fresh = FALSE;
}

static void
undo_free (gpointer p)
{
  undo_reset (p);
  g_free (p);
}

static void
note_insert (Undo *u, gint pos, gint n)
{
  if (u->busy || n <= 0)
    return;
  if (u->ins_a >= 0 && pos == u->ins_b && !u->fresh)
    u->ins_b += n;
  else {
    if (!(u->fresh && u->del_at == pos))
      undo_reset (u);
    u->ins_a = pos;
    u->ins_b = pos + n;
  }
  u->fresh = FALSE;
}

static void
note_delete (Undo *u, gint a, gint b, const gchar *txt)
{
  if (u->busy || b <= a)
    return;
  if (u->ins_a >= 0 && b == u->ins_b && a >= u->ins_a && b - a == 1) {     /* Backspace over what was just typed */
    u->ins_b = a;
    return;
  }
  if (u->ins_a < 0 && u->del && b == u->del_at && b - a == 1) {        /* Backspace, Backspace, ... */
    gchar *s = g_strconcat (txt, u->del, NULL);
    g_free (u->del); u->del = s; u->del_at = a;
  } else if (u->ins_a < 0 && u->del && a == u->del_at && b - a == 1) {  /* Delete, Delete, ... */
    gchar *s = g_strconcat (u->del, txt, NULL);
    g_free (u->del); u->del = s;
  } else {
    undo_reset (u);
    u->del = g_strdup (txt); u->del_at = a;
  }
  u->fresh = TRUE;
}

static void
entry_insert (GtkEditable *e, const gchar *t, gint len, gint *pos, Undo *u)
{
  if (!gtk_widget_has_focus (GTK_WIDGET (e)) && !u->busy) { undo_reset (u); return; }
  note_insert (u, *pos, g_utf8_strlen (t, len));
}

static void
entry_delete (GtkEditable *e, gint a, gint b, Undo *u)
{
  if (!gtk_widget_has_focus (GTK_WIDGET (e)) && !u->busy) { undo_reset (u); return; }
  if (b < 0) b = gtk_entry_get_text_length (GTK_ENTRY (e));
  gchar *t = gtk_editable_get_chars (e, a, b);
  note_delete (u, a, b, t);
  g_free (t);
}

static void
buf_insert (GtkTextBuffer *b, GtkTextIter *it, gchar *t, gint len, Undo *u)
{
  note_insert (u, gtk_text_iter_get_offset (it), g_utf8_strlen (t, len));
}

static void
buf_delete (GtkTextBuffer *b, GtkTextIter *s, GtkTextIter *e, Undo *u)
{
  gchar *t = gtk_text_buffer_get_slice (b, s, e, TRUE);
  note_delete (u, gtk_text_iter_get_offset (s), gtk_text_iter_get_offset (e), t);
  g_free (t);
}

static gboolean
can_undo (GtkWidget *w)
{
  Undo *u = g_object_get_qdata (G_OBJECT (w), q_undo);
  return u && ((u->ins_a >= 0 && u->ins_b > u->ins_a) || u->del);
}

static void
do_undo (GtkWidget *w)
{
  Undo *u = g_object_get_qdata (G_OBJECT (w), q_undo);
  if (!u || !can_undo (w))
    return;
  gint at = u->ins_a >= 0 ? u->ins_a : u->del_at, nd = u->del ? g_utf8_strlen (u->del, -1) : 0;
  gchar *gone = NULL, *back = u->del;
  gint a = u->ins_a, b = u->ins_b;
  u->del = NULL;
  u->busy = TRUE;
  if (GTK_IS_ENTRY (w)) {
    GtkEditable *e = GTK_EDITABLE (w);
    if (a >= 0 && b > a) { gone = gtk_editable_get_chars (e, a, b); gtk_editable_delete_text (e, a, b); }
    gint p = at;
    if (back) gtk_editable_insert_text (e, back, -1, &p);
    gtk_editable_select_region (e, at, at + nd);
  } else {
    GtkTextBuffer *tb = gtk_text_view_get_buffer (GTK_TEXT_VIEW (w));
    GtkTextIter i, j;
    gtk_text_buffer_begin_user_action (tb);
    if (a >= 0 && b > a) {
      gtk_text_buffer_get_iter_at_offset (tb, &i, a);
      gtk_text_buffer_get_iter_at_offset (tb, &j, b);
      gone = gtk_text_buffer_get_slice (tb, &i, &j, TRUE);
      gtk_text_buffer_delete (tb, &i, &j);
    }
    gtk_text_buffer_get_iter_at_offset (tb, &i, at);
    if (back) gtk_text_buffer_insert (tb, &i, back, -1);
    gtk_text_buffer_get_iter_at_offset (tb, &i, at);
    gtk_text_buffer_get_iter_at_offset (tb, &j, at + nd);
    gtk_text_buffer_select_range (tb, &j, &i);
    gtk_text_buffer_end_user_action (tb);
    gtk_text_view_scroll_mark_onscreen (GTK_TEXT_VIEW (w), gtk_text_buffer_get_insert (tb));
  }
  u->busy = FALSE;
  undo_reset (u);                                   /* swap: Undo again = redo */
  if (back) { u->ins_a = at; u->ins_b = at + nd; }
  if (gone) { u->del = gone; u->del_at = at; }
  g_free (back);
}

static gboolean
is_a (GtkWidget *w, const gchar *type)
{
  GType t = g_type_from_name (type);
  return t && g_type_is_a (G_OBJECT_TYPE (w), t);
}

static gboolean
editable (GtkWidget *w)
{
  return GTK_IS_ENTRY (w) ? gtk_editable_get_editable (GTK_EDITABLE (w)) :
         GTK_IS_TEXT_VIEW (w) ? gtk_text_view_get_editable (GTK_TEXT_VIEW (w)) : FALSE;
}

/* On the widget itself, so a program's own Ctrl+Z accelerator (Notepad, WordPad) still comes first. */
static gboolean
edit_key (GtkWidget *w, GdkEventKey *ev, gpointer data)
{
  guint m = ev->state & MODS;
  if (((m == GDK_CONTROL_MASK && (ev->keyval == GDK_KEY_z || ev->keyval == GDK_KEY_Z)) ||
       (m == GDK_MOD1_MASK && ev->keyval == GDK_KEY_BackSpace)) && editable (w)) {
    if (can_undo (w))
      do_undo (w);
    return TRUE;
  }
  return FALSE;
}

/* ------------------------------------------------------------------ the edit box right-click menu */
static void
undo_item (GtkMenuItem *mi, GtkWidget *w)
{
  do_undo (w);
}

typedef struct { GtkWidget *menu; gint n; } Tidy;

static void
tidy_item (GtkWidget *c, gpointer data)
{
  Tidy *t = data;
  const gchar *l = GTK_IS_MENU_ITEM (c) ? gtk_menu_item_get_label (GTK_MENU_ITEM (c)) : NULL;
  if (++t->n > 6 && l && strstr (l, "Emoji"))
    gtk_container_remove (GTK_CONTAINER (t->menu), c);
}

static gboolean
popup_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *w = g_value_get_object (&pv[0]), *m = g_value_get_object (&pv[1]);
  if (!GTK_IS_MENU (m))
    return TRUE;
  Tidy t = { m, 0 };
  gtk_container_foreach (GTK_CONTAINER (m), tidy_item, &t);
  gtk_menu_set_reserve_toggle_size (GTK_MENU (m), TRUE);
  gtk_style_context_add_class (gtk_widget_get_style_context (m), "paneless-edit-menu");
  if (is_a (w, "GtkSourceView"))
    return TRUE;                                    /* adds its own Undo */
  GtkWidget *s = gtk_separator_menu_item_new (), *u = gtk_menu_item_new_with_mnemonic ("_Undo");
  gtk_widget_set_sensitive (u, editable (w) && can_undo (w));
  g_signal_connect_object (u, "activate", G_CALLBACK (undo_item), w, 0);
  gtk_menu_shell_prepend (GTK_MENU_SHELL (m), s);
  gtk_menu_shell_prepend (GTK_MENU_SHELL (m), u);
  gtk_widget_show (s);
  gtk_widget_show (u);
  return TRUE;
}

static void
buffer_changed (GtkWidget *w, GParamSpec *ps, Undo *u)
{
  if (u->buf) {
    g_signal_handler_disconnect (u->buf, u->h1);
    g_signal_handler_disconnect (u->buf, u->h2);
    g_object_remove_weak_pointer (G_OBJECT (u->buf), (gpointer *) &u->buf);
  }
  undo_reset (u);
  u->buf = gtk_text_view_get_buffer (GTK_TEXT_VIEW (w));
  if (!u->buf)
    return;
  g_object_add_weak_pointer (G_OBJECT (u->buf), (gpointer *) &u->buf);
  u->h1 = g_signal_connect (u->buf, "insert-text", G_CALLBACK (buf_insert), u);
  u->h2 = g_signal_connect (u->buf, "delete-range", G_CALLBACK (buf_delete), u);
}

static void
view_destroyed (GtkWidget *w, Undo *u)
{
  if (u->buf) {
    g_signal_handler_disconnect (u->buf, u->h1);
    g_signal_handler_disconnect (u->buf, u->h2);
    g_object_remove_weak_pointer (G_OBJECT (u->buf), (gpointer *) &u->buf);
    u->buf = NULL;
  }
}

static GQuark q_quiet;

/* a window opened or got the focus: letters typed from now on may still be meant for the window the user was in */
static void
quiet_from_now (GObject *win)
{
  gint64 *t = g_new (gint64, 1);
  *t = g_get_monotonic_time ();
  g_object_set_qdata_full (win, q_quiet, t, g_free);
}

/* A field that gets the keyboard has all its text selected. GTK puts the cursor at the end and so shows the end of a text that is
   longer than the field; Windows (EM_SETSEL 0, -1 without EM_SCROLLCARET) goes on showing its beginning. */
static gboolean
show_start (gpointer p)
{
  GtkEditable *e = p;
  gint a, b, len = gtk_entry_get_text_length (p), off = 0;
  g_object_get (p, "scroll-offset", &off, NULL);
  if (off > 0 && gtk_widget_has_focus (p) && gtk_editable_get_selection_bounds (e, &a, &b) && a == 0 && b == len
      && gtk_editable_get_position (e) == len)
    gtk_editable_select_region (e, len, 0);
  return FALSE;
}

static gboolean
focus_in_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GObject *o = g_value_get_object (&pv[0]);
  if (GTK_IS_WINDOW (o))
    quiet_from_now (o);
  if (GTK_IS_ENTRY (o))                    /* after the layout, before the drawing: nothing is seen to jump */
    g_idle_add_full (GTK_PRIORITY_RESIZE + 5, show_start, g_object_ref (o), g_object_unref);
  return TRUE;
}

/* F1 that nobody took: the first line of the Help menu, if it is one about help (not About) */
static GtkWidget *find_in (GtkWidget *win, GType t);

static gboolean
help_key (GtkWidget *win, GdkEventKey *ev, gpointer data)
{
  if (ev->keyval != GDK_KEY_F1 || (ev->state & gtk_accelerator_get_default_mod_mask ()))
    return FALSE;
  GtkWidget *bar = find_in (win, GTK_TYPE_MENU_BAR);
  if (!bar)
    return FALSE;
  GList *l = gtk_container_get_children (GTK_CONTAINER (bar)), *e = g_list_last (l);
  GtkWidget *sub = e && GTK_IS_MENU_ITEM (e->data) ? gtk_menu_item_get_submenu (e->data) : NULL;
  const gchar *t = sub ? gtk_menu_item_get_label (e->data) : NULL;
  gboolean done = FALSE;
  if (t && (!strcmp (t, "_Help") || !strcmp (t, "Help"))) {
    GList *m = gtk_container_get_children (GTK_CONTAINER (sub));
    if (m && GTK_IS_MENU_ITEM (m->data) && gtk_widget_get_sensitive (m->data) && !gtk_menu_item_get_submenu (m->data)) {
      gchar **p = g_strsplit (gtk_menu_item_get_label (m->data) ? gtk_menu_item_get_label (m->data) : "", "_", -1), *s = g_strjoinv ("", p);
      if (!strstr (s, "About") && (strstr (s, "Help") || strstr (s, "Contents") || strstr (s, "Topics"))) {
        gtk_menu_item_activate (m->data);
        done = TRUE;
      }
      g_free (s); g_strfreev (p);
    }
    g_list_free (m);
  }
  g_list_free (l);
  return done;
}

/* ------------------------------------------------------------------ typing in a list or tree */
static gboolean
next_row (GtkTreeView *tv, GtkTreeModel *m, GtkTreePath *p)     /* the line below, FALSE after the last one */
{
  GtkTreeIter it;
  if (gtk_tree_view_row_expanded (tv, p)) {
    gtk_tree_path_down (p);
    if (gtk_tree_model_get_iter (m, &it, p))
      return TRUE;
    gtk_tree_path_up (p);
  }
  for (;;) {
    gtk_tree_path_next (p);
    if (gtk_tree_model_get_iter (m, &it, p))
      return TRUE;
    if (gtk_tree_path_get_depth (p) < 2)
      return FALSE;
    gtk_tree_path_up (p);
  }
}

static gboolean
type_key (GtkWidget *w, GdkEventKey *ev, gpointer data)
{
  static GString *typed;
  static gpointer owner;
  static guint32 last;
  GtkTreeView *tv = GTK_TREE_VIEW (w);
  GtkTreeModel *m = gtk_tree_view_get_model (tv);
  gint col = gtk_tree_view_get_search_column (tv);
  guint mods = ev->state & MODS & ~GDK_SHIFT_MASK;
  if (!gtk_tree_view_get_enable_search (tv) || !m || col < 0)
    return FALSE;
  if (mods == GDK_CONTROL_MASK && (ev->keyval == GDK_KEY_f || ev->keyval == GDK_KEY_F))
    return TRUE;                                        /* GTK's search box again */
  gunichar c = gdk_keyval_to_unicode (ev->keyval);
  if (mods || !c || !g_unichar_isprint (c))
    return FALSE;
  if (!typed)
    typed = g_string_new (NULL);
  if (owner != w || ev->time - last > 1000)
    g_string_truncate (typed, 0);
  if (c == ' ' && !typed->len)
    return FALSE;                                       /* the space bar selects or ticks the line */
  owner = w;
  last = ev->time;
  g_string_append_unichar (typed, c);
  gchar *want = g_utf8_casefold (typed->str, -1), *first = g_utf8_next_char (want);
  gboolean same = TRUE;                                 /* "sss": the next line with s each time */
  for (gchar *q = first; *q; q = g_utf8_next_char (q))
    same = same && g_utf8_get_char (q) == g_utf8_get_char (want);
  if (same)
    *first = 0;
  GtkTreePath *p = NULL, *start;
  GtkTreeIter it;
  gtk_tree_view_get_cursor (tv, &p, NULL);
  if (!p)
    p = gtk_tree_path_new_first ();
  else if (same && !next_row (tv, m, p)) {
    gtk_tree_path_free (p);
    p = gtk_tree_path_new_first ();
  }
  start = gtk_tree_path_copy (p);
  gboolean hit = FALSE, wrapped = FALSE;
  while (gtk_tree_model_get_iter (m, &it, p)) {
    GValue v = G_VALUE_INIT, s = G_VALUE_INIT;
    gtk_tree_model_get_value (m, &it, col, &v);
    g_value_init (&s, G_TYPE_STRING);
    if (g_value_transform (&v, &s) && g_value_get_string (&s)) {
      gchar *have = g_utf8_casefold (g_value_get_string (&s), -1);
      hit = g_str_has_prefix (have, want);
      g_free (have);
    }
    g_value_unset (&s);
    g_value_unset (&v);
    if (hit)
      break;
    if (!next_row (tv, m, p)) {
      if (wrapped)
        break;
      wrapped = TRUE;
      gtk_tree_path_free (p);
      p = gtk_tree_path_new_first ();
    }
    if (wrapped && gtk_tree_path_compare (p, start) >= 0)
      break;
  }
  if (hit)
    gtk_tree_view_set_cursor (tv, p, NULL, FALSE);
  else
    gtk_widget_error_bell (w);
  gtk_tree_path_free (start);
  gtk_tree_path_free (p);
  g_free (want);
  return TRUE;
}

static gboolean
map_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GObject *o = g_value_get_object (&pv[0]);
  if (GTK_IS_WINDOW (o)) {
    quiet_from_now (o);
    if (!g_object_get_data (o, "paneless-help-key")) {
      g_object_set_data (o, "paneless-help-key", GINT_TO_POINTER (1));
      g_signal_connect_after (o, "key-press-event", G_CALLBACK (help_key), NULL);
    }
  }
  if (GTK_IS_TREE_VIEW (o) && !g_object_get_data (o, "paneless-type-key")) {
    g_object_set_data (o, "paneless-type-key", GINT_TO_POINTER (1));
    g_signal_connect (o, "key-press-event", G_CALLBACK (type_key), NULL);
  }
  gboolean e = GTK_IS_ENTRY (o);
  if ((!e && !GTK_IS_TEXT_VIEW (o)) || g_object_get_qdata (o, q_undo) || is_a (GTK_WIDGET (o), "GtkSourceView"))
    return TRUE;
  Undo *u = g_new0 (Undo, 1);
  undo_reset (u);
  g_object_set_qdata_full (o, q_undo, u, undo_free);
  g_signal_connect (o, "key-press-event", G_CALLBACK (edit_key), NULL);
  if (e) {
    g_signal_connect (o, "insert-text", G_CALLBACK (entry_insert), u);
    g_signal_connect (o, "delete-text", G_CALLBACK (entry_delete), u);
  } else {
    buffer_changed (GTK_WIDGET (o), NULL, u);
    g_signal_connect (o, "notify::buffer", G_CALLBACK (buffer_changed), u);
    g_signal_connect (o, "destroy", G_CALLBACK (view_destroyed), u);
  }
  return TRUE;
}

/* ------------------------------------------------------------------ menu mode (Alt or F10 alone) */
static struct { GtkWidget *win, *bar, *item; guint idle; } M;       /* active menu mode */
static GtkWidget *alt_win;                              /* Alt went down here and nothing else happened since */

static void
find_type (GtkWidget *w, gpointer data)
{
  gpointer *d = data;                                   /* { GType, result } */
  if (d[1] || !gtk_widget_get_mapped (w))
    return;
  if (g_type_is_a (G_OBJECT_TYPE (w), (GType) d[0])) {
    if (!GTK_IS_NOTEBOOK (w) || (gtk_notebook_get_show_tabs (GTK_NOTEBOOK (w)) && gtk_notebook_get_n_pages (GTK_NOTEBOOK (w)) > 1)) {
      d[1] = w;
      return;
    }
  }
  if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), find_type, data);
}

static GtkWidget *
find_in (GtkWidget *win, GType t)
{
  gpointer d[2] = { (gpointer) t, NULL };
  find_type (win, d);
  return d[1];
}

static void
menu_mode_highlight (GtkWidget *item)
{
  if (M.item)
    gtk_widget_unset_state_flags (M.item, GTK_STATE_FLAG_PRELIGHT);
  M.item = item;
  if (item)
    gtk_widget_set_state_flags (item, GTK_STATE_FLAG_PRELIGHT, FALSE);
}

static void
menu_mode_end (gboolean keep_underlines)
{
  if (!M.win)
    return;
  menu_mode_highlight (NULL);
  if (M.idle)
    g_source_remove (M.idle);
  M.idle = 0;
  if (!keep_underlines)
    gtk_window_set_mnemonics_visible (GTK_WINDOW (M.win), FALSE);
  g_object_remove_weak_pointer (G_OBJECT (M.win), (gpointer *) &M.win);
  g_object_remove_weak_pointer (G_OBJECT (M.bar), (gpointer *) &M.bar);
  M.win = M.bar = M.item = NULL;
}

static GList *
bar_items (void)
{
  GList *l = gtk_container_get_children (GTK_CONTAINER (M.bar)), *n;
  for (GList *i = l; i; i = n) {
    n = i->next;
    if (!gtk_widget_get_visible (i->data) || !gtk_widget_is_sensitive (i->data) || GTK_IS_SEPARATOR_MENU_ITEM (i->data))
      l = g_list_delete_link (l, i);
  }
  return l;
}

static gboolean
underlines_idle (gpointer data)
{
  M.idle = 0;
  if (M.win)
    gtk_window_set_mnemonics_visible (GTK_WINDOW (M.win), TRUE);
  return G_SOURCE_REMOVE;
}

static gboolean
menu_mode_begin (GtkWidget *win)
{
  GtkWidget *bar = find_in (win, GTK_TYPE_MENU_BAR);
  if (!bar)
    return FALSE;
  M.win = win;
  M.bar = bar;
  g_object_add_weak_pointer (G_OBJECT (win), (gpointer *) &M.win);
  g_object_add_weak_pointer (G_OBJECT (bar), (gpointer *) &M.bar);
  GList *l = bar_items ();
  if (!l) {
    menu_mode_end (FALSE);
    return FALSE;
  }
  gtk_window_set_mnemonics_visible (GTK_WINDOW (win), TRUE);
  M.idle = g_idle_add (underlines_idle, NULL);          /* GTK hides them again when it handles this Alt release */
  menu_mode_highlight (l->data);
  g_list_free (l);
  return TRUE;
}

static void
menu_mode_open (GtkWidget *item)
{
  menu_mode_end (TRUE);
  gtk_widget_mnemonic_activate (item, FALSE);           /* GTK's own keyboard way in: underlines on, first item selected */
}

static guint
item_mnemonic (GtkWidget *w)
{
  if (GTK_IS_LABEL (w))
    return gtk_label_get_mnemonic_keyval (GTK_LABEL (w));
  guint k = GDK_KEY_VoidSymbol;
  if (GTK_IS_CONTAINER (w)) {
    GList *l = gtk_container_get_children (GTK_CONTAINER (w));
    for (GList *i = l; i && k == GDK_KEY_VoidSymbol; i = i->next)
      k = item_mnemonic (i->data);
    g_list_free (l);
  }
  return k;
}

static gboolean
menu_mode_key (GdkEventKey *ev)
{
  guint k = gdk_keyval_to_lower (ev->keyval);
  if (ev->type != GDK_KEY_PRESS)
    return FALSE;
  if (ev->is_modifier)
    return FALSE;                                       /* Alt again: handled on release */
  GList *l = bar_items (), *cur = g_list_find (l, M.item);
  if (ev->state & (GDK_CONTROL_MASK | GDK_MOD1_MASK | GDK_SUPER_MASK) || !cur) {
    menu_mode_end (FALSE);
    g_list_free (l);
    return FALSE;
  }
  switch (k) {
  case GDK_KEY_Left: case GDK_KEY_KP_Left:
    menu_mode_highlight ((cur->prev ? cur->prev : g_list_last (l))->data);
    break;
  case GDK_KEY_Right: case GDK_KEY_KP_Right:
    menu_mode_highlight ((cur->next ? cur->next : l)->data);
    break;
  case GDK_KEY_Down: case GDK_KEY_Up: case GDK_KEY_KP_Down: case GDK_KEY_KP_Up: case GDK_KEY_Return: case GDK_KEY_KP_Enter:
    menu_mode_open (M.item);
    break;
  case GDK_KEY_Escape: case GDK_KEY_F10:
    menu_mode_end (FALSE);
    break;
  default: {
    GtkWidget *hit = NULL;
    for (GList *i = l; i && !hit; i = i->next)
      if (item_mnemonic (i->data) == k)
        hit = i->data;
    if (hit)
      menu_mode_open (hit);
    else if (g_unichar_isprint (gdk_keyval_to_unicode (k)))
      gtk_widget_error_bell (M.win);                    /* Windows beeps and stays in menu mode */
    else
      menu_mode_end (FALSE);
  } }
  g_list_free (l);
  return TRUE;
}

static gboolean
press_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  alt_win = NULL;
  menu_mode_end (FALSE);
  return TRUE;
}

static gboolean
focus_out_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  if (GTK_IS_WINDOW (g_value_get_object (&pv[0]))) {
    alt_win = NULL;
    menu_mode_end (FALSE);
  }
  return TRUE;
}

/* ------------------------------------------------------------------ underlined letters that stay
 * In Windows the first Alt sends WM_CHANGEUISTATE (UIS_CLEAR, UISF_HIDEACCEL) to a dialog, and nothing sets it again: the letters stay
 * until the window closes, also in the ones opened with the keyboard. GTK takes them away when Alt goes up or the focus leaves.
 * A window with a menu bar shows them in menu mode only, as there. */
static GQuark q_cues;                                   /* on the window: 1 watched, 2 the letters are on */

static gboolean
cues_again (gpointer win)
{
  if (GPOINTER_TO_INT (g_object_get_qdata (win, q_cues)) == 2 && gtk_widget_get_mapped (win))
    gtk_window_set_mnemonics_visible (win, TRUE);
  return G_SOURCE_REMOVE;
}

static void
cues_changed (GObject *win, GParamSpec *ps, gpointer data)
{
  if (gtk_window_get_mnemonics_visible (GTK_WINDOW (win))) {
    if (gtk_widget_get_mapped (GTK_WIDGET (win)) && !find_in (GTK_WIDGET (win), GTK_TYPE_MENU_BAR))
      g_object_set_qdata (win, q_cues, GINT_TO_POINTER (2));
  } else if (GPOINTER_TO_INT (g_object_get_qdata (win, q_cues)) == 2)   /* GTK is still busy hiding them: right after that, before the next frame */
    g_idle_add_full (G_PRIORITY_HIGH, cues_again, g_object_ref (win), g_object_unref);
}

static void
cues_forget (GtkWidget *win, gpointer data)              /* a dialog that is shown again is a new window there */
{
  g_object_set_qdata (G_OBJECT (win), q_cues, GINT_TO_POINTER (1));
}

static gboolean
cues_map_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *w = g_value_get_object (&pv[0]);
  if (GTK_IS_WINDOW (w) && gtk_window_get_window_type (GTK_WINDOW (w)) == GTK_WINDOW_TOPLEVEL && !g_object_get_qdata (G_OBJECT (w), q_cues)) {
    g_object_set_qdata (G_OBJECT (w), q_cues, GINT_TO_POINTER (1));
    g_signal_connect (w, "notify::mnemonics-visible", G_CALLBACK (cues_changed), NULL);
    g_signal_connect (w, "unmap", G_CALLBACK (cues_forget), NULL);
  }
  if (GTK_IS_WINDOW (w) && g_object_get_qdata (G_OBJECT (w), q_cues) && !find_in (w, GTK_TYPE_MENU_BAR)) {
    GdkEvent *e = gtk_get_current_event ();             /* UIS_INITIALIZE: opened with a key, the letters are there from the start */
    if (e && (e->type == GDK_KEY_PRESS || e->type == GDK_KEY_RELEASE))
      gtk_window_set_mnemonics_visible (GTK_WINDOW (w), TRUE);
    if (e)
      gdk_event_free (e);
  }
  return TRUE;
}

/* ------------------------------------------------------------------ all key events */
static gboolean
wants_letters (GtkWidget *f)
{
  return f && !(GTK_IS_BUTTON (f) || GTK_IS_NOTEBOOK (f) || GTK_IS_RANGE (f) || GTK_IS_WINDOW (f) || GTK_IS_LABEL (f) || GTK_IS_SWITCH (f));
}

/* Plain letters press buttons in Windows message boxes, but one stray "y" must not answer a safety question:
 *   - administrator (polkit) prompts, and dialogs with the style class NO_LETTERS on the window or on any widget in it: never
 *   - dialogs whose title or text asks about deleting, formatting, erasing, overwriting, permissions or passwords, or says
 *     "Are you sure": never (property sheets: by their title only)
 *   - every other dialog: not in the first 500 ms after it opened or got the focus, and while someone keeps typing, not
 *     until the keyboard has been quiet for 500 ms */
#define NO_LETTERS "paneless-no-letter-keys"
#define QUIET_US (500 * 1000)

typedef struct { gboolean stop, title_only; } Scan;

static gboolean
risky_text (const gchar *t)
{
  static GRegex *re;
  if (!re)
    re = g_regex_new ("\\b(delet(e|es|ed|ing)|eras(e|es|ed|ing)|format(ted|ting)?|wip(e|es|ed|ing)|overwrit(e|es|ten|ing)|replac(e|es|ed|ing)|"
                      "remov(e|es|ed|ing)|uninstall|destroy(s|ed)?|permanent(ly)?|lost|recycle bin|are you sure|allow|permissions?|"
                      "passwords?|administrators?|authenticat\\w*)\\b", G_REGEX_CASELESS | G_REGEX_OPTIMIZE, 0, NULL);
  return t && re && g_regex_match (re, t, 0, NULL);
}

static void
scan_dialog (GtkWidget *w, gpointer data)
{
  Scan *sc = data;
  if (sc->stop)
    return;
  if (gtk_style_context_has_class (gtk_widget_get_style_context (w), NO_LETTERS) ||
      (!sc->title_only && gtk_widget_get_mapped (w) && GTK_IS_LABEL (w) && risky_text (gtk_label_get_text (GTK_LABEL (w)))))
    sc->stop = TRUE;
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), scan_dialog, data);
}

static gboolean
letters_ok (GtkWidget *top)
{
  const gchar *prg = g_get_prgname ();
  gint64 *t = g_object_get_qdata (G_OBJECT (top), q_quiet), now = g_get_monotonic_time ();
  gboolean early = !t || now - *t < QUIET_US;
  if (early)
    quiet_from_now (G_OBJECT (top));
  if (early || (prg && strstr (prg, "polkit")) || risky_text (gtk_window_get_title (GTK_WINDOW (top))))
    return FALSE;
  Scan sc = { FALSE, find_in (top, GTK_TYPE_NOTEBOOK) != NULL };
  scan_dialog (top, &sc);
  return !sc.stop;
}

/* Arrow keys in a group of option buttons: next / previous one and round again at either end (GTK stops at the ends) */
static gint
by_place (gconstpointer a, gconstpointer b)
{
  GtkAllocation x, y;
  gtk_widget_get_allocation ((GtkWidget *) a, &x);
  gtk_widget_get_allocation ((GtkWidget *) b, &y);
  return ABS (x.y - y.y) > 4 ? x.y - y.y : x.x - y.x;
}

static gboolean
radio_step (GtkWidget *f, gint dir)
{
  GList *l = NULL, *i;
  for (GSList *g = gtk_radio_button_get_group (GTK_RADIO_BUTTON (f)); g; g = g->next)
    if (gtk_widget_get_mapped (g->data) && gtk_widget_is_sensitive (g->data) && gtk_widget_get_toplevel (g->data) == gtk_widget_get_toplevel (f))
      l = g_list_insert_sorted (l, g->data, by_place);
  i = g_list_find (l, f);
  i = !i ? NULL : dir > 0 ? (i->next ? i->next : l) : (i->prev ? i->prev : g_list_last (l));
  GtkWidget *to = i ? i->data : NULL;
  g_list_free (l);
  if (!to || to == f)
    return FALSE;
  gtk_widget_grab_focus (to);
  gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (to), TRUE);
  gtk_window_set_focus_visible (GTK_WINDOW (gtk_widget_get_toplevel (to)), TRUE);
  return TRUE;
}

/* ---- menus: Esc and Left go back one step (GTK closes everything on Esc and leaves the submenu standing on Left), and a letter also
 * finds an entry that has no underlined letter, by its first one: a single one is chosen, several are gone through */
static const gchar *
item_text (GtkWidget *w)
{
  if (GTK_IS_LABEL (w))
    return gtk_label_get_text (GTK_LABEL (w));
  const gchar *t = NULL;
  if (GTK_IS_CONTAINER (w)) {
    GList *l = gtk_container_get_children (GTK_CONTAINER (w));
    for (GList *i = l; i && !t; i = i->next)
      t = item_text (i->data);
    g_list_free (l);
  }
  return t;
}

static gboolean
menu_key (GtkMenuShell *s, GdkEventKey *ev)
{
  guint k = ev->keyval;
  GtkWidget *p;
  if (ev->type != GDK_KEY_PRESS || ev->is_modifier || (ev->state & MODS & ~GDK_SHIFT_MASK))
    return FALSE;
  while (!gtk_menu_shell_get_selected_item (s) && (p = gtk_menu_shell_get_parent_shell (s)) && GTK_IS_MENU (p))
    s = GTK_MENU_SHELL (p);                              /* a submenu that only hangs open: the keys are for the menu before it */
  if (!GTK_IS_MENU (s))
    return FALSE;
  p = gtk_menu_shell_get_parent_shell (s);
  gboolean left = k == GDK_KEY_Left || k == GDK_KEY_KP_Left;
  if (k == GDK_KEY_Escape || left) {
    if (p && GTK_IS_MENU (p)) {
      gtk_menu_shell_deselect (s);
      gtk_menu_popdown (GTK_MENU (s));
      return TRUE;
    }
    if (left || !p || !GTK_IS_MENU_BAR (p))
      return FALSE;
    /* below a menu bar: the menu closes, its title stays chosen */
    GtkWidget *win = gtk_widget_get_toplevel (p), *title = gtk_menu_shell_get_selected_item (GTK_MENU_SHELL (p));
    gtk_menu_shell_cancel (GTK_MENU_SHELL (p));
    if (title && GTK_IS_WINDOW (win) && menu_mode_begin (win) && M.bar == p)
      menu_mode_highlight (title);
    return TRUE;
  }
  gunichar c = g_unichar_tolower (gdk_keyval_to_unicode (k));
  if (!c || c == ' ' || !g_unichar_isgraph (c))
    return FALSE;
  GList *l = gtk_container_get_children (GTK_CONTAINER (s)), *hits = NULL;
  for (GList *i = l; i; i = i->next) {
    GtkWidget *w = i->data;
    if (!gtk_widget_get_visible (w) || GTK_IS_SEPARATOR_MENU_ITEM (w))
      continue;
    guint m = item_mnemonic (w);
    if (m == gdk_keyval_to_lower (k)) {                  /* underlined: GTK does it... */
      g_list_free (l);
      g_list_free (hits);
      if (gtk_menu_shell_get_selected_item (s) || !p)
        return FALSE;
      if (gtk_widget_is_sensitive (w))                   /* ...but gives the letter to the menu bar while nothing is marked (menu opened with the mouse) */
        gtk_widget_mnemonic_activate (w, FALSE);
      return TRUE;
    }
    const gchar *t = m == GDK_KEY_VoidSymbol && gtk_widget_is_sensitive (w) ? item_text (w) : NULL;
    if (t && *t && g_unichar_tolower (g_utf8_get_char (t)) == c)
      hits = g_list_append (hits, w);
  }
  g_list_free (l);
  if (!hits)
    return FALSE;
  GList *cur = g_list_find (hits, gtk_menu_shell_get_selected_item (s));
  GtkWidget *w = cur && cur->next ? cur->next->data : hits->data;
  gboolean one = !hits->next;
  g_list_free (hits);
  if (one)                                               /* as for an underlined letter: a submenu opens first, then its first entry is chosen */
    gtk_widget_mnemonic_activate (w, FALSE);
  else
    gtk_menu_shell_select_item (s, w);
  return TRUE;
}

/* Enter presses the button with the thick edge (OK), also from a check box, an option button, a text field or a list that has no use for Enter itself.
 * GTK would change the box, and swallow the key in a list. */
static gboolean
enter_is_ok (GtkWidget *top, GtkWidget *f)
{
  GtkWidget *d = gtk_window_get_default_widget (GTK_WINDOW (top));
  if (!d || d == f || !gtk_widget_is_sensitive (d) || !gtk_widget_get_mapped (d))
    return FALSE;
  if (GTK_IS_TREE_VIEW (f)) {
    static guint sig;
    if (!sig)
      sig = g_signal_lookup ("row-activated", GTK_TYPE_TREE_VIEW);
    if (g_signal_has_handler_pending (f, sig, 0, TRUE))
      return FALSE;
    gboolean edits = FALSE;
    GList *cols = gtk_tree_view_get_columns (GTK_TREE_VIEW (f));
    for (GList *c = cols; c; c = c->next) {
      GList *cells = gtk_cell_layout_get_cells (GTK_CELL_LAYOUT (c->data));
      for (GList *i = cells; i; i = i->next) {
        GtkCellRendererMode mode;
        g_object_get (i->data, "mode", &mode, NULL);
        edits = edits || mode == GTK_CELL_RENDERER_MODE_EDITABLE;
      }
      g_list_free (cells);
    }
    g_list_free (cols);
    if (edits)
      return FALSE;
  } else if (GTK_IS_ENTRY (f)) {                         /* a field nobody gave a use for Enter: neither GTK's own nor the program's */
    static guint act, key;
    if (!act) {
      act = g_signal_lookup ("activate", GTK_TYPE_ENTRY);
      key = g_signal_lookup ("key-press-event", GTK_TYPE_WIDGET);
    }
    g_signal_handlers_block_by_func (f, edit_key, NULL);  /* our own does not count */
    gboolean used = gtk_entry_get_activates_default (GTK_ENTRY (f)) || g_signal_has_handler_pending (f, act, 0, TRUE) ||
                    g_signal_has_handler_pending (f, key, 0, FALSE);
    g_signal_handlers_unblock_by_func (f, edit_key, NULL);
    if (used)
      return FALSE;
    if (GTK_IS_SPIN_BUTTON (f))
      gtk_spin_button_update (GTK_SPIN_BUTTON (f));
  } else if (!GTK_IS_CHECK_BUTTON (f) && !GTK_IS_SCALE (f) && !gtk_widget_get_ancestor (f, GTK_TYPE_COMBO_BOX))      /* a closed drop-down list: GTK would open it */
    return FALSE;
  return gtk_window_activate_default (GTK_WINDOW (top));
}

/* ------------------------------------------------------------------ input methods (Chinese, Japanese, Korean) */

static GQuark q_preedit;                                /* on a text field: characters are being composed in it */
#define SECOND_TIME (1 << 25)                           /* an input method hands a key back that it did not want: we have seen it already */

static gboolean
preedit_hook (GSignalInvocationHint *h, guint n, const GValue *v, gpointer data)
{
  const gchar *s = n > 1 ? g_value_get_string (v + 1) : NULL;
  g_object_set_qdata (g_value_get_object (v), q_preedit, GINT_TO_POINTER (s && *s ? 1 : 0));
  return TRUE;
}

/* While something is composed, Enter, Esc, F10 and the arrows belong to the input method. The older Chinese ones show it only in their own
   box; the taskbar, which draws that box, then puts a mark on the root window. */
static gboolean
composing (GtkWidget *f)
{
  static GtkSettings *set;
  static GdkAtom mark;
  gchar *im = NULL;
  gint len = 0;
  guchar *data = NULL;
  if (f && g_object_get_qdata (G_OBJECT (f), q_preedit))
    return TRUE;
  if (!set) {
    set = gtk_settings_get_default ();
    mark = gdk_atom_intern_static_string ("_PANELESS_COMPOSING");
  }
  g_object_get (set, "gtk-im-module", &im, NULL);
  if (im && !strcmp (im, "fcitx") && (GTK_IS_ENTRY (f) || GTK_IS_TEXT_VIEW (f)) &&
      gdk_property_get (gdk_get_default_root_window (), mark, GDK_NONE, 0, 4, FALSE, NULL, NULL, &len, &data))
    g_free (data);
  g_free (im);
  return len > 0;
}

static gboolean
snoop (GtkWidget *grab, GdkEventKey *ev, gpointer data)
{
  if (ev->state & SECOND_TIME)
    return FALSE;
  static gint own = -1;                                 /* the Start menu has its own rules */
  if (own < 0)
    own = !g_strcmp0 (g_get_prgname (), "paneless-startmenu");
  if (GTK_IS_MENU_SHELL (grab) && !own && menu_key (GTK_MENU_SHELL (grab), ev)) {
    alt_win = NULL;
    return TRUE;
  }
  if (data)                                             /* the desktop: menus only */
    return FALSE;
  gpointer ud = NULL;
  if (ev->window)
    gdk_window_get_user_data (ev->window, &ud);
  GtkWidget *top = ud ? gtk_widget_get_toplevel (ud) : NULL;
  if (!top || !GTK_IS_WINDOW (top) || GTK_IS_MENU_SHELL (grab) || gtk_window_get_window_type (GTK_WINDOW (top)) == GTK_WINDOW_POPUP) {
    alt_win = NULL;
    return FALSE;
  }
  if (gtk_widget_is_toplevel (grab) && grab != top)     /* another window of the program is modal */
    return FALSE;
  gboolean press = ev->type == GDK_KEY_PRESS;
  guint m = ev->state & MODS, k = ev->keyval;
  gboolean alt = k == GDK_KEY_Alt_L || k == GDK_KEY_Alt_R;

  if (!alt && !M.win && composing (gtk_window_get_focus (GTK_WINDOW (top)))) {
    alt_win = NULL;
    return FALSE;
  }
  if (alt) {
    if (press) {
      if (alt_win != top)
        alt_win = m == 0 ? top : NULL;
      if (alt_win && g_object_get_qdata (G_OBJECT (top), q_cues) && !find_in (top, GTK_TYPE_MENU_BAR))
        gtk_window_set_mnemonics_visible (GTK_WINDOW (top), TRUE);
    } else if (alt_win == top) {
      alt_win = NULL;
      if (M.win)
        menu_mode_end (FALSE);
      else
        menu_mode_begin (top);
    }
    return FALSE;
  }
  if (press)
    alt_win = NULL;
  if (M.win)
    return M.win == top ? menu_mode_key (ev) : FALSE;
  if (!press)
    return FALSE;

  GtkWidget *f = gtk_window_get_focus (GTK_WINDOW (top));
  if (k == GDK_KEY_F10 && m == 0)
    return menu_mode_begin (top);
  if ((k == GDK_KEY_Return || k == GDK_KEY_KP_Enter || k == GDK_KEY_ISO_Enter) && m == 0 && f && enter_is_ok (top, f))
    return TRUE;

  gint dir = 0;
  if ((m & ~GDK_SHIFT_MASK) == GDK_CONTROL_MASK && (k == GDK_KEY_Tab || k == GDK_KEY_ISO_Left_Tab || k == GDK_KEY_KP_Tab))
    dir = m & GDK_SHIFT_MASK ? -1 : 1;
  else if (m == GDK_CONTROL_MASK && (k == GDK_KEY_Page_Down || k == GDK_KEY_Page_Up))
    dir = k == GDK_KEY_Page_Down ? 1 : -1;
  if (dir) {
    GtkWidget *nb = f;
    while (nb && !(GTK_IS_NOTEBOOK (nb) && gtk_notebook_get_show_tabs (GTK_NOTEBOOK (nb)) && gtk_notebook_get_n_pages (GTK_NOTEBOOK (nb)) > 1))
      nb = gtk_widget_get_parent (nb);
    if (!nb)
      nb = find_in (top, GTK_TYPE_NOTEBOOK);
    if (nb) {
      gint c = gtk_notebook_get_n_pages (GTK_NOTEBOOK (nb)), i = gtk_notebook_get_current_page (GTK_NOTEBOOK (nb));
      gboolean on_tabs = f == nb;
      for (gint t = 0; t < c; t++) {
        i = (i + dir + c) % c;
        if (gtk_widget_get_visible (gtk_notebook_get_nth_page (GTK_NOTEBOOK (nb), i)))
          break;
      }
      gtk_notebook_set_current_page (GTK_NOTEBOOK (nb), i);
      f = gtk_window_get_focus (GTK_WINDOW (top));
      if (on_tabs)
        gtk_widget_grab_focus (nb);
      else if (!f || !gtk_widget_get_mapped (f))
        gtk_widget_child_focus (gtk_notebook_get_nth_page (GTK_NOTEBOOK (nb), i), GTK_DIR_TAB_FORWARD);
      gtk_window_set_focus_visible (GTK_WINDOW (top), TRUE);
      return TRUE;
    }
    return FALSE;
  }

  if (m == 0 && GTK_IS_RADIO_BUTTON (f) && gtk_toggle_button_get_mode (GTK_TOGGLE_BUTTON (f))) {
    if (k == GDK_KEY_Down || k == GDK_KEY_Right || k == GDK_KEY_KP_Down || k == GDK_KEY_KP_Right)
      return radio_step (f, 1);
    if (k == GDK_KEY_Up || k == GDK_KEY_Left || k == GDK_KEY_KP_Up || k == GDK_KEY_KP_Left)
      return radio_step (f, -1);
  }

  if (k == GDK_KEY_F4 && m == 0) {
    GtkWidget *c = f ? gtk_widget_get_ancestor (f, GTK_TYPE_COMBO_BOX) : NULL;
    if (c) {
      gboolean shown = FALSE;
      g_object_get (c, "popup-shown", &shown, NULL);
      if (shown) gtk_combo_box_popdown (GTK_COMBO_BOX (c)); else gtk_combo_box_popup (GTK_COMBO_BOX (c));
      return TRUE;
    }
    return FALSE;
  }

  /* IsDialogMessage: a plain letter is a mnemonic unless the focused control takes characters itself */
  if ((m & ~GDK_SHIFT_MASK) == 0 && !wants_letters (f) && !find_in (top, GTK_TYPE_MENU_BAR) &&
      (GTK_IS_DIALOG (top) || gtk_window_get_type_hint (GTK_WINDOW (top)) == GDK_WINDOW_TYPE_HINT_DIALOG || gtk_window_get_transient_for (GTK_WINDOW (top))) &&
      g_unichar_isalnum (gdk_keyval_to_unicode (k)) && letters_ok (top))
    return gtk_window_mnemonic_activate (GTK_WINDOW (top), gdk_keyval_to_lower (k), gtk_window_get_mnemonic_modifier (GTK_WINDOW (top)));
  return FALSE;
}

/* Submenus open 400 ms after the pointer stops on them (HIVEDEF.INF MenuShowDelay), and from the keyboard only with Right or
 * Enter; GTK opens them after 225 ms even while the arrow keys are only passing by. */
static gint
menu_delay (GtkMenuShell *m)
{
  GdkEvent *e = gtk_get_current_event ();
  gint d = e && (e->type == GDK_KEY_PRESS || e->type == GDK_KEY_RELEASE) ? G_MAXINT / 2 : 400;
  if (e)
    gdk_event_free (e);
  return d;
}

/* ------------------------------------------------------------------ marco: double-click on the system-menu icon */
static gint64 menu_shown;

static gboolean
marco_map_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  if (GTK_IS_MENU (g_value_get_object (&pv[0])))
    menu_shown = g_get_monotonic_time ();
  return TRUE;
}

static gboolean
marco_press_hook (GSignalInvocationHint *ih, guint n, const GValue *pv, gpointer data)
{
  GtkWidget *w = g_value_get_object (&pv[0]);
  GdkEventButton *e = g_value_get_boxed (&pv[1]);
  gint ms = 500, x, y;
  if (!GTK_IS_MENU (w) || !e || e->type != GDK_BUTTON_PRESS || e->button != 1 || !gtk_widget_get_realized (w))
    return TRUE;
  g_object_get (gtk_widget_get_settings (w), "gtk-double-click-time", &ms, NULL);
  gdk_window_get_origin (gtk_widget_get_window (gtk_widget_get_toplevel (w)), &x, &y);
  /* the menu hangs under the icon: the icon is the caption-high square just above the menu's top left corner */
  if (g_get_monotonic_time () - menu_shown < ms * 1000 && e->x_root >= x && e->x_root < x + 22 && e->y_root < y + 1 && e->y_root > y - 22) {
    gchar *argv[] = { "paneless-winkey", "close", NULL };
    menu_shown = 0;
    g_spawn_async (NULL, argv, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, NULL);
  }
  return TRUE;
}

static const gchar CSS[] =
  /* the theme paints every menu under a combo box white; its edit menu is an ordinary grey menu */
  "combobox window menu.paneless-edit-menu, menu.paneless-edit-menu { background-color: @menu_bg_color; border: 0 none; padding: 3px;"
  "  box-shadow: inset 2px 2px #ffffff, inset -2px -2px #808080, inset 1px 1px #d4d0c8, inset -1px -1px #404040; }"   /* as paneless-fixes.css */
  "combobox window menu.paneless-edit-menu > menuitem { padding: 1px 17px 3px 13px; min-height: 13px; }"
  "combobox window menu.paneless-edit-menu > menuitem:hover, combobox window menu.paneless-edit-menu > menuitem:hover label,"
  "menu.paneless-edit-menu > menuitem:hover label { color: #ffffff; }"
  "menu.paneless-edit-menu > menuitem:disabled, menu.paneless-edit-menu > menuitem:disabled label { color: #808080; text-shadow: 1px 1px #ffffff; }"
  "menu.paneless-edit-menu > menuitem:disabled:hover, menu.paneless-edit-menu > menuitem:disabled:hover label { color: #808080; text-shadow: none; }"
  /* the menu font, not the one of the text (Notepad's fixed font) */
  "menu.paneless-edit-menu, menu.paneless-edit-menu * { font-family: \"%s\"; font-size: %gpt; font-weight: normal; font-style: normal; }";

/* ------------------------------------------------------------------ a right-click menu does not take the focus
 * A GtkMenu that opens by itself grabs the keyboard on a window of its own, and X tells the window below that it lost the focus. GTK then draws
 * its selected lines grey and ends whatever ends "when the focus leaves" (a name being changed). In Windows a menu never takes the focus.
 * So that one message is kept back. If the focus has not come back when the menu is closed (another window took it), it is delivered then. */
static GdkEvent *held;
static guint held_id;

static gboolean
held_check (gpointer data)
{
  GdkEvent *ev = held;

  if (GTK_IS_MENU (gtk_grab_get_current ()))
    return G_SOURCE_CONTINUE;
  held = NULL;
  held_id = 0;
  if (ev) {
    if (!gdk_window_is_destroyed (ev->focus_change.window))
      gtk_main_do_event (ev);
    gdk_event_free (ev);
  }
  return G_SOURCE_REMOVE;
}

static void
keep_focus (GdkEvent *ev, gpointer data)
{
  if (ev->type == GDK_FOCUS_CHANGE && ev->focus_change.window) {
    if (!ev->focus_change.in && GTK_IS_MENU (gtk_grab_get_current ())) {
      if (held)
        gdk_event_free (held);
      held = gdk_event_copy (ev);
      if (!held_id)
        held_id = g_timeout_add (120, held_check, NULL);
      return;
    }
    if (held && held->focus_change.window == ev->focus_change.window)       /* it is back, or it really went */
      g_clear_pointer (&held, gdk_event_free);
  }
  gtk_main_do_event (ev);
}

static gboolean         /* a password box shows asterisks, as Windows 2000's (the round dots came with Windows XP) */
password_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *w = g_value_get_object (v);
  gboolean set = FALSE;

  if (GTK_IS_ENTRY (w) && !gtk_entry_get_visibility (GTK_ENTRY (w))) {
    g_object_get (w, "invisible-char-set", &set, NULL);
    if (!set)
      gtk_entry_set_invisible_char (GTK_ENTRY (w), '*');
  }
  return TRUE;
}

static gboolean         /* gtk_init sets GTK's own handler after the modules are loaded: ours goes in with the first window */
first_map_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  gdk_event_handler_set (keep_focus, NULL, NULL);
  return FALSE;
}

G_MODULE_EXPORT void gtk_module_init (gint *argc, gchar ***argv);

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  static const gchar *const skip[] = { "soffice", "oosplash", "libreoffice", "firefox", "thunderbird", "xfdesktop", "xfce4-panel", NULL };
  const gchar *prg = g_get_prgname ();
  static gboolean done;
  if (done || g_getenv ("PANELESS_REAL_KEYS"))
    return;
  if (prg && g_str_has_prefix (prg, "xfce4-panel") && gdk_screen_get_default ()) {   /* a minimized window's button looks like any other */
    GtkCssProvider *p = gtk_css_provider_new ();
    gtk_css_provider_load_from_data (p, ".label-hidden { opacity: 1; }", -1, NULL);
    gtk_style_context_add_provider_for_screen (gdk_screen_get_default (), GTK_STYLE_PROVIDER (p), GTK_STYLE_PROVIDER_PRIORITY_USER);
    g_object_unref (p);
    done = TRUE;
    return;
  }
  if (prg && g_str_has_prefix (prg, "xfdesktop")) {
    done = TRUE;
    gtk_key_snooper_install ((GtkKeySnoopFunc) snoop, GINT_TO_POINTER (1));
    return;
  }
  for (gint i = 0; skip[i]; i++)
    if (prg && g_str_has_prefix (prg, skip[i]))
      return;
  done = TRUE;
  g_type_class_ref (GTK_TYPE_WIDGET);                   /* the signals exist only once the class is initialised */
  if (!g_strcmp0 (prg, "marco")) {
    g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, marco_map_hook, NULL, NULL);
    g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, marco_press_hook, NULL, NULL);
    return;
  }
  q_undo = g_quark_from_static_string ("paneless-keys-undo");
  q_quiet = g_quark_from_static_string ("paneless-keys-quiet");
  q_cues = g_quark_from_static_string ("paneless-keys-cues");
  q_preedit = g_quark_from_static_string ("paneless-keys-preedit");
  g_type_class_ref (GTK_TYPE_ENTRY);
  g_type_class_ref (GTK_TYPE_TEXT_VIEW);
  GTK_MENU_SHELL_CLASS (g_type_class_ref (GTK_TYPE_MENU))->get_popup_delay = menu_delay;
  gtk_key_snooper_install ((GtkKeySnoopFunc) snoop, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, first_map_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, password_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, map_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, cues_map_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, press_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("focus-out-event", GTK_TYPE_WIDGET), 0, focus_out_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("focus-in-event", GTK_TYPE_WIDGET), 0, focus_in_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("populate-popup", GTK_TYPE_ENTRY), 0, popup_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("populate-popup", GTK_TYPE_TEXT_VIEW), 0, popup_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("preedit-changed", GTK_TYPE_ENTRY), 0, preedit_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("preedit-changed", GTK_TYPE_TEXT_VIEW), 0, preedit_hook, NULL, NULL);
  GdkScreen *scr = gdk_screen_get_default ();
  if (scr) {
    GtkCssProvider *p = gtk_css_provider_new ();
    gchar *fn = NULL, size[G_ASCII_DTOSTR_BUF_SIZE];
    g_object_get (gtk_settings_get_default (), "gtk-font-name", &fn, NULL);
    PangoFontDescription *d = pango_font_description_from_string (fn ? fn : "Tahoma 8");
    gdouble pt = pango_font_description_get_size (d) / (gdouble) PANGO_SCALE;
    gchar **part = g_strsplit (CSS, "%gpt", 2), *head = g_strdup_printf (part[0], pango_font_description_get_family (d) ? pango_font_description_get_family (d) : "Tahoma");
    gchar *css = g_strconcat (head, g_ascii_formatd (size, sizeof size, "%g", pt > 0 ? pt : 8), "pt", part[1], NULL);  /* never a decimal comma */
    gtk_css_provider_load_from_data (p, css, -1, NULL);
    g_free (css); g_free (head); g_strfreev (part); g_free (fn); pango_font_description_free (d);
    gtk_style_context_add_provider_for_screen (scr, GTK_STYLE_PROVIDER (p), GTK_STYLE_PROVIDER_PRIORITY_USER - 50);
    g_object_unref (p);
  }
}
