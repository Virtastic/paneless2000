/* PANELESS a11y: names, roles, states and values for controls that our programs draw themselves (GTK3 module, ATK).
 *
 * A GtkDrawingArea says nothing to a screen reader. This module gives GtkDrawingArea, GtkEventBox and GtkLayout (and everything derived from them)
 * an accessible of our own that can be told
 *   - what the whole widget is:           paneless_a11y_self (widget, role, states, name, description)
 *   - which controls are painted on it:   paneless_a11y_items (widget, lines), one line a control:
 *       key TAB role TAB x TAB y TAB width TAB height TAB states TAB value TAB min TAB max TAB name TAB description
 *     roles are ATK's names ("push button", "check box", "slider", "list item" ...), states are letters:
 *       f can have the focus  F has it   c can be checked  C checked   P pressed   s can be selected  S selected
 *       e can be opened  E open   d greyed   p can be pressed (the reader's "press")   r read only
 * Programs in Python use paneless_a11y.py (dist-packages). Nothing is worked out before somebody asks: the first question of a screen
 * reader (or of the checker) sends "paneless-a11y-ask" to the widget; from then on paneless_a11y_asked() is true and the program keeps the list
 * fresh. A press by the reader comes as "paneless-a11y-press" with the key of the control ("" = the widget itself).
 *
 * In xfdesktop the icons of the desktop are such a list, in the taskbar the clock and the notification icons get their names.
 * gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-a11y.so paneless-a11y-module.c $(pkg-config --libs gtk+-3.0) -ldl */
#define _GNU_SOURCE
#include <gtk/gtk.h>
#include <gtk/gtk-a11y.h>
#include <atk/atk.h>
#include <dlfcn.h>
#include <string.h>
#include <stdlib.h>

#define API __attribute__ ((visibility ("default")))

static guint sig_press, sig_ask;
static GQuark info_q;

/* ------------------------------------------------------------ one painted control */
typedef struct {
  AtkObject parent;
  GtkWidget *w;                 /* weak */
  gchar *key, *states;
  gint x, y, width, height;
  gdouble value, min, max;
} Item;
typedef struct { AtkObjectClass parent; } ItemClass;

typedef struct {
  GPtrArray *items;             /* Item, ref'd */
  gchar *states;
  gboolean asked, filling;
  guint due;                    /* a drawing was seen: ask the program again */
} Info;

static GType item_get_type (void);
static GType vitem_get_type (void);
static gpointer item_parent;
#define ITEM(o) ((Item *) (o))
#define IS_ITEM(o) (G_TYPE_CHECK_INSTANCE_TYPE ((o), item_get_type ()))

static const struct { gchar c; AtkStateType s; } LETTERS[] = {
  { 'f', ATK_STATE_FOCUSABLE }, { 'F', ATK_STATE_FOCUSED }, { 'c', ATK_STATE_CHECKABLE }, { 'C', ATK_STATE_CHECKED }, { 'P', ATK_STATE_PRESSED },
  { 's', ATK_STATE_SELECTABLE }, { 'S', ATK_STATE_SELECTED }, { 'e', ATK_STATE_EXPANDABLE }, { 'E', ATK_STATE_EXPANDED }, { 'r', ATK_STATE_READ_ONLY } };

static gboolean
has (const gchar *states, gchar c)
{
  return states && strchr (states, c) != NULL;
}

static gboolean
shown (Item *i)
{
  return i->w && gtk_widget_get_mapped (i->w);
}

static AtkStateSet *
item_states (AtkObject *o)
{
  Item *i = ITEM (o);
  AtkStateSet *s = ATK_OBJECT_CLASS (item_parent)->ref_state_set (o);
  if (!i->w) {
    atk_state_set_add_state (s, ATK_STATE_DEFUNCT);
    return s;
  }
  gboolean widget_on = gtk_widget_is_sensitive (i->w), focus = gtk_widget_has_focus (i->w) || !gtk_widget_get_can_focus (i->w);
  atk_state_set_add_state (s, ATK_STATE_VISIBLE);
  if (shown (i))
    atk_state_set_add_state (s, ATK_STATE_SHOWING);
  if (!has (i->states, 'd') && widget_on) {
    atk_state_set_add_state (s, ATK_STATE_ENABLED);
    atk_state_set_add_state (s, ATK_STATE_SENSITIVE);
  }
  for (guint k = 0; k < G_N_ELEMENTS (LETTERS); k++)
    if (has (i->states, LETTERS[k].c) && (LETTERS[k].c != 'F' || focus))
      atk_state_set_add_state (s, LETTERS[k].s);
  return s;
}

static Info *info_of (GtkWidget *w);

static gint
item_index (AtkObject *o)
{
  Item *i = ITEM (o);
  Info *f = i->w ? info_of (i->w) : NULL;
  guint n = 0;
  return f && g_ptr_array_find (f->items, o, &n) ? (gint) n : -1;
}

static void
item_finalize (GObject *o)
{
  Item *i = ITEM (o);
  if (i->w)
    g_object_remove_weak_pointer (G_OBJECT (i->w), (gpointer *) &i->w);
  g_free (i->key);
  g_free (i->states);
  G_OBJECT_CLASS (item_parent)->finalize (o);
}

static void
item_class_init (gpointer c, gpointer d)
{
  item_parent = g_type_class_peek_parent (c);
  ATK_OBJECT_CLASS (c)->ref_state_set = item_states;
  ATK_OBJECT_CLASS (c)->get_index_in_parent = item_index;
  G_OBJECT_CLASS (c)->finalize = item_finalize;
}

/* where the widget's own drawing begins, on the screen or in its window */
static gboolean
origin (GtkWidget *w, AtkCoordType t, gint *x, gint *y)
{
  GdkWindow *g = gtk_widget_get_window (w);
  *x = *y = 0;
  if (!g)
    return FALSE;
  gdk_window_get_origin (g, x, y);
  if (!gtk_widget_get_has_window (w)) {
    GtkAllocation a;
    gtk_widget_get_allocation (w, &a);
    *x += a.x; *y += a.y;
  }
  if (t != ATK_XY_SCREEN) {
    gint tx, ty;
    gdk_window_get_origin (gdk_window_get_toplevel (g), &tx, &ty);
    *x -= tx; *y -= ty;
  }
  return TRUE;
}

static void
item_extents (AtkComponent *c, gint *x, gint *y, gint *w, gint *h, AtkCoordType t)
{
  Item *i = ITEM (c);
  gint ox = 0, oy = 0;
  gboolean ok = i->w && origin (i->w, t, &ox, &oy);
  if (x) *x = ok ? ox + i->x : -1;
  if (y) *y = ok ? oy + i->y : -1;
  if (w) *w = i->width;
  if (h) *h = i->height;
}

static gboolean
item_contains (AtkComponent *c, gint x, gint y, AtkCoordType t)
{
  gint ix, iy, w, h;
  item_extents (c, &ix, &iy, &w, &h, t);
  return x >= ix && x < ix + w && y >= iy && y < iy + h;
}

static AtkObject *
item_at (AtkComponent *c, gint x, gint y, AtkCoordType t)
{
  return item_contains (c, x, y, t) ? g_object_ref (ATK_OBJECT (c)) : NULL;
}

static void
item_component (gpointer iface, gpointer d)
{
  AtkComponentIface *i = iface;
  i->get_extents = item_extents;
  i->contains = item_contains;
  i->ref_accessible_at_point = item_at;
}

typedef struct { GtkWidget *w; gchar *key; } Press;
static gboolean
press_idle (gpointer d)
{
  Press *p = d;
  if (p->w && gtk_widget_is_sensitive (p->w))
    g_signal_emit (p->w, sig_press, 0, p->key);
  if (p->w)
    g_object_remove_weak_pointer (G_OBJECT (p->w), (gpointer *) &p->w);
  g_free (p->key);
  g_free (p);
  return G_SOURCE_REMOVE;
}

static void
press (GtkWidget *w, const gchar *key)          /* later: a press may open a box, and the reader waits for the answer */
{
  Press *p = g_new0 (Press, 1);
  p->w = w;
  p->key = g_strdup (key);
  g_object_add_weak_pointer (G_OBJECT (w), (gpointer *) &p->w);
  g_idle_add (press_idle, p);
}

static gint item_n_actions (AtkAction *a) { return has (ITEM (a)->states, 'p') ? 1 : 0; }
static const gchar *action_name (AtkAction *a, gint n) { return n ? NULL : "press"; }
static gboolean
item_do (AtkAction *a, gint n)
{
  Item *i = ITEM (a);
  if (n || !i->w || !has (i->states, 'p') || has (i->states, 'd'))
    return FALSE;
  press (i->w, i->key);
  return TRUE;
}
static void
item_action (gpointer iface, gpointer d)
{
  AtkActionIface *i = iface;
  i->get_n_actions = item_n_actions;
  i->get_name = action_name;
  i->do_action = item_do;
}

static void v_get (AtkValue *v, gdouble *x, gchar **t) { if (x) *x = ITEM (v)->value; if (t) *t = NULL; }
static AtkRange *v_range (AtkValue *v) { return atk_range_new (ITEM (v)->min, ITEM (v)->max, NULL); }
static void
vitem_value (gpointer iface, gpointer d)
{
  AtkValueIface *i = iface;
  i->get_value_and_text = v_get;
  i->get_range = v_range;
}

static GType
item_get_type (void)
{
  static GType t;
  if (!t) {
    GTypeInfo ti = { sizeof (ItemClass), NULL, NULL, item_class_init, NULL, NULL, sizeof (Item), 0, NULL, NULL };
    GInterfaceInfo c = { item_component, NULL, NULL }, a = { item_action, NULL, NULL };
    t = g_type_register_static (ATK_TYPE_OBJECT, "PanelessA11yItem", &ti, 0);
    g_type_add_interface_static (t, ATK_TYPE_COMPONENT, &c);
    g_type_add_interface_static (t, ATK_TYPE_ACTION, &a);
  }
  return t;
}

static GType
vitem_get_type (void)
{
  static GType t;
  if (!t) {
    GTypeInfo ti = { sizeof (ItemClass), NULL, NULL, NULL, NULL, NULL, sizeof (Item), 0, NULL, NULL };
    GInterfaceInfo v = { vitem_value, NULL, NULL };
    t = g_type_register_static (item_get_type (), "PanelessA11yValue", &ti, 0);
    g_type_add_interface_static (t, ATK_TYPE_VALUE, &v);
  }
  return t;
}

/* ------------------------------------------------------------ the widget's accessible, twice: for GtkDrawingArea and for GtkEventBox */
static void
info_free (gpointer d)
{
  Info *f = d;
  if (f->due)
    g_source_remove (f->due);
  g_ptr_array_unref (f->items);
  g_free (f->states);
  g_free (f);
}

static Info *
info_of (GtkWidget *w)
{
  Info *f = g_object_get_qdata (G_OBJECT (w), info_q);
  if (!f) {
    f = g_new0 (Info, 1);
    f->items = g_ptr_array_new_with_free_func (g_object_unref);
    g_object_set_qdata_full (G_OBJECT (w), info_q, f, info_free);
  }
  return f;
}

static gboolean
ask_again (gpointer d)
{
  Info *f = info_of (d);
  f->due = 0;
  g_signal_emit (d, sig_ask, 0);                         /* what is different now is told */
  return G_SOURCE_REMOVE;
}

/* what is painted anew has changed, so the program is asked again a moment later: no program has to say so itself.
 * Only from the first question of a reader on, and only for the widgets it asked about. */
static gboolean
drawn_anew (GSignalInvocationHint *h, guint n, const GValue *v, gpointer d)
{
  GtkWidget *w = g_value_get_object (v);
  Info *f = w ? g_object_get_qdata (G_OBJECT (w), info_q) : NULL;
  if (f && f->asked && !f->due)
    f->due = g_timeout_add (30, ask_again, w);          /* removed with the widget: info_free */
  return TRUE;
}

static Info *
asking (AtkObject *o, GtkWidget **w)
{
  static gulong hook;
  *w = gtk_accessible_get_widget (GTK_ACCESSIBLE (o));
  if (!*w)
    return NULL;
  Info *f = info_of (*w);
  if (!f->asked) {
    f->asked = TRUE;
    if (!hook)
      hook = g_signal_add_emission_hook (g_signal_lookup ("draw", GTK_TYPE_WIDGET), 0, drawn_anew, NULL, NULL);
    f->filling = TRUE;
    g_signal_emit (*w, sig_ask, 0);
    f->filling = FALSE;
  }
  return f;
}

#define PARENT(o, type) ((type *) g_type_class_peek_static (g_type_parent (own_type (o))))
static GType area_type, box_type, icons_type;
static GType
own_type (gpointer o)
{
  GType t = G_OBJECT_TYPE (o);
  while (t && t != area_type && t != box_type && t != icons_type)
    t = g_type_parent (t);
  return t;
}

static gint
drawn_n (AtkObject *o)
{
  GtkWidget *w;
  Info *f = asking (o, &w);
  AtkObjectClass *p = PARENT (o, AtkObjectClass);
  return (f ? (gint) f->items->len : 0) + (p->get_n_children ? p->get_n_children (o) : 0);
}

static AtkObject *
drawn_child (AtkObject *o, gint n)
{
  GtkWidget *w;
  Info *f = asking (o, &w);
  gint mine = f ? (gint) f->items->len : 0;
  if (n < 0)
    return NULL;
  if (n < mine)
    return g_object_ref (g_ptr_array_index (f->items, n));
  AtkObjectClass *p = PARENT (o, AtkObjectClass);
  return p->ref_child ? p->ref_child (o, n - mine) : NULL;
}

static const gchar *
drawn_name (AtkObject *o)
{
  GtkWidget *w;
  asking (o, &w);
  return PARENT (o, AtkObjectClass)->get_name (o);
}

static AtkRole
drawn_role (AtkObject *o)
{
  GtkWidget *w;
  Info *f = asking (o, &w);
  AtkRole r = PARENT (o, AtkObjectClass)->get_role (o);
  /* A picture, a line or a frame: nobody can press it, it never has the focus and the program says nothing about it. It is no control then,
   * and the reader passes over it as over every separator. */
  if (r == ATK_ROLE_DRAWING_AREA && w && f && !f->items->len && !gtk_widget_get_can_focus (w)
      && !(gtk_widget_get_events (w) & (GDK_BUTTON_PRESS_MASK | GDK_KEY_PRESS_MASK))) {
    const gchar *n = PARENT (o, AtkObjectClass)->get_name (o);
    if (!n || !*n)
      return ATK_ROLE_SEPARATOR;
  }
  return r;
}

static AtkStateSet *
drawn_states (AtkObject *o)
{
  GtkWidget *w;
  Info *f = asking (o, &w);
  AtkStateSet *s = PARENT (o, AtkObjectClass)->ref_state_set (o);
  if (f && f->states) {
    for (guint k = 0; k < G_N_ELEMENTS (LETTERS); k++)
      if (LETTERS[k].c != 'F' && LETTERS[k].c != 'f' && has (f->states, LETTERS[k].c))
        atk_state_set_add_state (s, LETTERS[k].s);
    if (has (f->states, 'd')) {
      atk_state_set_remove_state (s, ATK_STATE_ENABLED);
      atk_state_set_remove_state (s, ATK_STATE_SENSITIVE);
    }
  }
  return s;
}

static void
drawn_class_init (gpointer c, gpointer d)
{
  AtkObjectClass *a = c;
  a->get_n_children = drawn_n;
  a->ref_child = drawn_child;
  a->ref_state_set = drawn_states;
  a->get_name = drawn_name;
  a->get_role = drawn_role;
}

static AtkObject *
drawn_at (AtkComponent *c, gint x, gint y, AtkCoordType t)
{
  GtkWidget *w;
  Info *f = asking (ATK_OBJECT (c), &w);
  for (gint n = f ? (gint) f->items->len - 1 : -1; n >= 0; n--)
    if (item_contains (g_ptr_array_index (f->items, n), x, y, t))
      return g_object_ref (g_ptr_array_index (f->items, n));
  AtkComponentIface *p = g_type_interface_peek (g_type_class_peek_static (g_type_parent (own_type (c))), ATK_TYPE_COMPONENT);
  AtkObject *o = p && p->ref_accessible_at_point ? p->ref_accessible_at_point (c, x, y, t) : NULL;
  if (o)
    return o;
  gint ox, oy;
  if (!w || !origin (w, t, &ox, &oy))
    return NULL;
  return x >= ox && y >= oy && x < ox + gtk_widget_get_allocated_width (w) && y < oy + gtk_widget_get_allocated_height (w) ? g_object_ref (ATK_OBJECT (c)) : NULL;
}
static void drawn_component (gpointer iface, gpointer d) { ((AtkComponentIface *) iface)->ref_accessible_at_point = drawn_at; }

static gint
drawn_n_actions (AtkAction *a)
{
  GtkWidget *w = gtk_accessible_get_widget (GTK_ACCESSIBLE (a));
  Info *f = w ? g_object_get_qdata (G_OBJECT (w), info_q) : NULL;
  return f && has (f->states, 'p') ? 1 : 0;
}
static gboolean
drawn_do (AtkAction *a, gint n)
{
  GtkWidget *w = gtk_accessible_get_widget (GTK_ACCESSIBLE (a));
  if (n || !drawn_n_actions (a) || has (info_of (w)->states, 'd'))
    return FALSE;
  press (w, "");
  return TRUE;
}
static void
drawn_action (gpointer iface, gpointer d)
{
  AtkActionIface *i = iface;
  i->get_n_actions = drawn_n_actions;
  i->get_name = action_name;
  i->do_action = drawn_do;
}

static GType
drawn_type (GType parent, const gchar *name)
{
  GTypeQuery q;
  g_type_query (parent, &q);
  GTypeInfo ti = { q.class_size, NULL, NULL, drawn_class_init, NULL, NULL, q.instance_size, 0, NULL, NULL };
  GInterfaceInfo c = { drawn_component, NULL, NULL }, a = { drawn_action, NULL, NULL };
  GType t = g_type_register_static (parent, name, &ti, 0);
  g_type_add_interface_static (t, ATK_TYPE_COMPONENT, &c);
  if (!g_type_is_a (parent, ATK_TYPE_ACTION))
    g_type_add_interface_static (t, ATK_TYPE_ACTION, &a);
  return t;
}

/* ------------------------------------------------------------ what programs call */
API int
paneless_a11y_asked (GtkWidget *w)
{
  Info *f = g_object_get_qdata (G_OBJECT (w), info_q);
  return f && f->asked;
}

static void
tell_states (AtkObject *o, const gchar *was, const gchar *now)
{
  for (guint k = 0; k < G_N_ELEMENTS (LETTERS); k++)
    if (has (was, LETTERS[k].c) != has (now, LETTERS[k].c) && LETTERS[k].c != 'F')
      atk_object_notify_state_change (o, LETTERS[k].s, has (now, LETTERS[k].c));
  if (has (was, 'd') != has (now, 'd'))
    atk_object_notify_state_change (o, ATK_STATE_SENSITIVE, !has (now, 'd'));
}

static AtkRole
role_of (const gchar *n)
{
  AtkRole r = n && *n ? atk_role_for_name (n) : ATK_ROLE_INVALID;
  if (n && !strcmp (n, "push button"))          /* newer ATK calls it "button" */
    return ATK_ROLE_PUSH_BUTTON;
  if (n && !strcmp (n, "status bar"))
    return ATK_ROLE_STATUSBAR;
  return r == ATK_ROLE_INVALID ? ATK_ROLE_UNKNOWN : r;
}

API void
paneless_a11y_self (GtkWidget *w, const char *role, const char *states, const char *name, const char *descr)
{
  AtkObject *o = gtk_widget_get_accessible (w);
  if (!o)
    return;
  if (role && *role && o->role != role_of (role)) {
    atk_object_set_role (o, role_of (role));
    o->role = role_of (role);                                   /* ATK leaves it out where drawn_role() already says "separator" by itself */
  }
  if (name && g_strcmp0 (atk_object_get_name (o), name))
    atk_object_set_name (o, name);
  if (descr && g_strcmp0 (atk_object_get_description (o), descr))
    atk_object_set_description (o, descr);
  if (states) {
    Info *f = info_of (w);
    if (g_strcmp0 (f->states, states)) {
      gchar *was = f->states;
      f->states = g_strdup (states);
      tell_states (o, was, states);
      g_free (was);
    }
  }
}

static void
tell_focus (GtkWidget *w)
{
  Info *f = info_of (w);
  AtkObject *o = gtk_widget_get_accessible (w);
  for (guint n = 0; n < f->items->len; n++) {
    Item *i = g_ptr_array_index (f->items, n);
    if (has (i->states, 'F') && gtk_widget_has_focus (w)) {
      atk_object_notify_state_change (ATK_OBJECT (i), ATK_STATE_FOCUSED, TRUE);
      g_signal_emit_by_name (o, "active-descendant-changed", i);
      return;
    }
  }
}

static gboolean
focus_in (GtkWidget *w, GdkEvent *e, gpointer d)
{
  if (paneless_a11y_asked (w)) {
    g_signal_emit (w, sig_ask, 0);                       /* which part has the focus now */
    tell_focus (w);
  }
  return FALSE;
}

API void
paneless_a11y_items (GtkWidget *w, const char *lines)
{
  AtkObject *o = gtk_widget_get_accessible (w);
  if (!o || !own_type (o))
    return;
  Info *f = info_of (w);
  gchar **ls = g_strsplit (lines, "\n", -1);
  GPtrArray *was = f->items, *now = g_ptr_array_new_with_free_func (g_object_unref);
  GHashTable *old = g_hash_table_new (g_str_hash, g_str_equal);
  gboolean moved = FALSE, focus = FALSE, told = f->asked && !f->filling;
  for (guint n = 0; n < was->len; n++)
    g_hash_table_insert (old, ITEM (g_ptr_array_index (was, n))->key, g_ptr_array_index (was, n));
  GPtrArray *fresh = g_ptr_array_new ();
  f->items = now;
  for (gchar **l = ls; *l; l++) {
    gchar **v = g_strsplit (*l, "\t", 12);
    if (g_strv_length (v) < 11) {
      g_strfreev (v);
      continue;
    }
    gboolean valued = v[7][0] != 0;
    AtkRole role = role_of (v[1]);
    Item *i = g_hash_table_lookup (old, v[0]);
    if (i && (atk_object_get_role (ATK_OBJECT (i)) != role || valued != (G_OBJECT_TYPE (i) == vitem_get_type ())))
      i = NULL;
    if (i) {
      g_hash_table_remove (old, v[0]);
      g_object_ref (i);
    } else {
      i = g_object_new (valued ? vitem_get_type () : item_get_type (), NULL);
      i->key = g_strdup (v[0]);
      i->w = w;
      g_object_add_weak_pointer (G_OBJECT (w), (gpointer *) &i->w);
      atk_object_set_role (ATK_OBJECT (i), role);
      atk_object_set_parent (ATK_OBJECT (i), o);
      g_ptr_array_add (fresh, i);
      moved = TRUE;
    }
    g_ptr_array_add (now, i);
    i->x = atoi (v[2]); i->y = atoi (v[3]); i->width = atoi (v[4]); i->height = atoi (v[5]);
    if (g_strcmp0 (atk_object_get_name (ATK_OBJECT (i)), v[10]))
      atk_object_set_name (ATK_OBJECT (i), v[10]);
    if (v[11] && g_strcmp0 (atk_object_get_description (ATK_OBJECT (i)), v[11]))
      atk_object_set_description (ATK_OBJECT (i), v[11]);
    i->min = valued ? g_ascii_strtod (v[8], NULL) : 0;
    i->max = valued ? g_ascii_strtod (v[9], NULL) : 0;
    gdouble x = valued ? g_ascii_strtod (v[7], NULL) : 0;
    gboolean change = x != i->value;
    i->value = x;
    if (g_strcmp0 (i->states, v[6])) {
      gchar *b = i->states;
      i->states = g_strdup (v[6]);
      if (told && !g_ptr_array_find (fresh, i, NULL))
        tell_states (ATK_OBJECT (i), b, i->states);
      if (has (i->states, 'F') && !has (b, 'F'))
        focus = TRUE;
      g_free (b);
    }
    if (change && told && valued)
      g_object_notify (G_OBJECT (i), "accessible-value");         /* the bridge to the readers listens to this one only */
    g_strfreev (v);
  }
  GHashTableIter it;
  gpointer gone;
  g_hash_table_iter_init (&it, old);
  while (g_hash_table_iter_next (&it, NULL, &gone)) {
    guint n = 0;
    g_ptr_array_find (was, gone, &n);
    if (told)
      g_signal_emit_by_name (o, "children-changed::remove", n, gone);
    atk_object_notify_state_change (gone, ATK_STATE_DEFUNCT, TRUE);
    moved = TRUE;
  }
  if (told && moved)
    for (guint n = 0; n < fresh->len; n++) {
      guint at = 0;
      g_ptr_array_find (now, g_ptr_array_index (fresh, n), &at);
      g_signal_emit_by_name (o, "children-changed::add", at, g_ptr_array_index (fresh, n));
    }
  g_ptr_array_unref (fresh);
  g_hash_table_unref (old);
  g_ptr_array_unref (was);
  g_strfreev (ls);
  if (!g_object_get_data (G_OBJECT (w), "paneless-a11y-focus")) {
    g_object_set_data (G_OBJECT (w), "paneless-a11y-focus", w);
    g_signal_connect_after (w, "focus-in-event", G_CALLBACK (focus_in), NULL);
  }
  if (focus && told)
    tell_focus (w);
}

/* something to be read that is no control: a result, the state of a game */
API void
paneless_a11y_say (GtkWidget *w, const char *text)
{
  AtkObject *o = gtk_widget_get_accessible (w);
  if (o && text && *text)
    g_signal_emit_by_name (o, g_signal_lookup ("notification", ATK_TYPE_OBJECT) ? "notification" : "announcement", text, 1 /* polite */);
}

/* ------------------------------------------------------------ xfdesktop: the icons of the desktop */
static struct {
  GtkTreeModel *(*model) (gpointer iv);
  gpointer (*icon) (gpointer filter, GtkTreeIter *it);
  const gchar *(*label) (gpointer icon);
  gboolean (*pos) (gpointer icon, gint16 *row, gint16 *col);
  gboolean (*place) (gpointer iv, gint row, gint col, gint *x, gint *y);
  void (*offset) (gpointer iv, gint row, gint col, gint *dx, gint *dy);
  GList *(*selected) (gpointer iv);
  void (*select) (gpointer iv, GtkTreeIter *it);
  void (*unselect_all) (gpointer iv);
} X;

static gchar *
plain (const gchar *s)
{
  return g_strdelimit (g_strdup (s ? s : ""), "\t\n\r", ' ');
}

static void
desktop_fill (GtkWidget *iv)
{
  GtkTreeModel *m = X.model (iv);
  GString *s = g_string_new (NULL);
  GList *sel = X.selected (iv);
  GtkTreeIter it;
  if (m && gtk_tree_model_get_iter_first (m, &it))
    do {
      gpointer icon = X.icon (m, &it);
      gint16 r = 0, c = 0;
      gint x = 0, y = 0, dx = 0, dy = 0;
      if (!icon || !X.pos (icon, &r, &c) || !X.place (iv, r, c, &x, &y))
        continue;
      if (X.offset)
        X.offset (iv, r, c, &dx, &dy);
      GtkTreePath *p = gtk_tree_model_get_path (m, &it);
      gboolean on = FALSE;
      for (GList *l = sel; l && !on; l = l->next)
        on = !gtk_tree_path_compare (l->data, p);
      gboolean only = on && !sel->next;
      gchar *key = gtk_tree_path_to_string (p), *name = plain (X.label (icon));
      g_string_append_printf (s, "%s:%s\ticon\t%d\t%d\t75\t75\tfsp%s%s\t\t\t\t%s\t\n", key, name, x + dx, y + dy, on ? "S" : "", only ? "F" : "", name);
      g_free (key);
      g_free (name);
      gtk_tree_path_free (p);
    } while (gtk_tree_model_iter_next (m, &it));
  g_list_free_full (sel, (GDestroyNotify) gtk_tree_path_free);
  paneless_a11y_items (iv, s->str);
  g_string_free (s, TRUE);
}

static gboolean
desktop_later (gpointer iv)
{
  g_object_set_data (iv, "paneless-a11y-later", NULL);
  if (gtk_widget_get_mapped (iv))
    desktop_fill (iv);
  g_object_unref (iv);
  return G_SOURCE_REMOVE;
}

static void
desktop_changed (GtkWidget *iv)
{
  if (paneless_a11y_asked (iv) && !g_object_get_data (G_OBJECT (iv), "paneless-a11y-later")) {
    g_object_set_data (G_OBJECT (iv), "paneless-a11y-later", iv);
    g_timeout_add (60, desktop_later, g_object_ref (iv));
  }
}

static void
desktop_press (GtkWidget *iv, const gchar *key, gpointer d)
{
  GtkTreeModel *m = X.model (iv);
  GtkTreeIter it;
  gchar *path = g_strndup (key, strcspn (key, ":"));
  if (m && gtk_tree_model_get_iter_from_string (m, &it, path)) {
    if (X.unselect_all)
      X.unselect_all (iv);
    X.select (iv, &it);
    g_signal_emit_by_name (iv, "icon-activated");
  }
  g_free (path);
}

static gboolean
desktop_view (GtkWidget *iv)
{
  if (!X.model) {
#define S(f, n) if (!(X.f = dlsym (RTLD_DEFAULT, "xfdesktop_" n))) { X.model = NULL; return FALSE; }
    S (icon, "file_icon_model_filter_get_icon");
    S (label, "icon_peek_label");
    S (pos, "icon_get_position");
    S (place, "icon_view_slot_coords_to_widget_coords");
    S (selected, "icon_view_get_selected_items");
    S (select, "icon_view_select_item");
    S (model, "icon_view_get_model");
#undef S
    X.offset = dlsym (RTLD_DEFAULT, "xfdesktop_icon_view_get_slot_offset");
    X.unselect_all = dlsym (RTLD_DEFAULT, "xfdesktop_icon_view_unselect_all");
  }
  if (!icons_type) {
    icons_type = drawn_type (GTK_IS_CONTAINER (iv) ? GTK_TYPE_CONTAINER_ACCESSIBLE : GTK_TYPE_WIDGET_ACCESSIBLE, "PanelessA11yDesktop");
    gtk_widget_class_set_accessible_type (GTK_WIDGET_GET_CLASS (iv), icons_type);
  }
  if (g_object_get_data (G_OBJECT (iv), "paneless-a11y"))
    return TRUE;
  g_object_set_data (G_OBJECT (iv), "paneless-a11y", iv);
  paneless_a11y_self (iv, "layered pane", NULL, "Desktop", NULL);
  g_signal_connect (iv, "paneless-a11y-ask", G_CALLBACK (desktop_fill), NULL);
  g_signal_connect (iv, "paneless-a11y-press", G_CALLBACK (desktop_press), NULL);
  if (g_signal_lookup ("icon-selection-changed", G_OBJECT_TYPE (iv)))
    g_signal_connect (iv, "icon-selection-changed", G_CALLBACK (desktop_changed), NULL);
  g_signal_connect (iv, "size-allocate", G_CALLBACK (desktop_changed), NULL);
  GtkTreeModel *m = X.model (iv);
  if (m)
    for (const gchar *const *n = (const gchar *const[]) { "row-inserted", "row-deleted", "row-changed", NULL }; *n; n++)
      g_signal_connect_object (m, *n, G_CALLBACK (desktop_changed), iv, G_CONNECT_SWAPPED);
  return TRUE;
}

/* ------------------------------------------------------------ taskbar: the clock's button says the time, not the hidden date line */
static void
clock_text (GtkWidget *w, gpointer out)
{
  if (GTK_IS_LABEL (w) && gtk_widget_get_visible (w) && strchr (gtk_label_get_text (GTK_LABEL (w)), ':'))
    *(const gchar **) out = gtk_label_get_text (GTK_LABEL (w));
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), clock_text, out);
}
static void
clock_now (GtkLabel *l, GParamSpec *p, gpointer button)
{
  const gchar *t = NULL;
  clock_text (button, &t);
  if (t)
    paneless_a11y_self (button, NULL, NULL, t, NULL);
}
static void
clock_labels (GtkWidget *w, gpointer button)
{
  if (GTK_IS_LABEL (w))
    g_signal_connect_object (w, "notify::label", G_CALLBACK (clock_now), button, 0);
  else if (GTK_IS_CONTAINER (w))
    gtk_container_forall (GTK_CONTAINER (w), clock_labels, button);
}

static gboolean
shown_hook (GSignalInvocationHint *h, guint n, const GValue *v, gpointer d)
{
  GtkWidget *w = g_value_get_object (v);
  const gchar *t = G_OBJECT_TYPE_NAME (w);
  if (!strcmp (t, "XfdesktopIconView"))
    desktop_view (w);
  else if (!strcmp (t, "RsttoImageViewer"))                     /* Imaging's page */
    paneless_a11y_self (w, "image", NULL, "Picture", NULL);
  else if (!strcmp (t, "GtkTrayIcon")) {
    GtkWidget *c = gtk_bin_get_child (GTK_BIN (w));             /* the picture has the name of its icon */
    gchar *tip = c ? gtk_widget_get_tooltip_text (c) : NULL;
    if (!tip)
      tip = gtk_widget_get_tooltip_text (w);
    const gchar *title = gtk_window_get_title (GTK_WINDOW (w));
    if (c && (title || tip))
      paneless_a11y_self (c, NULL, NULL, title ? title : tip, tip && g_strcmp0 (tip, title) ? tip : NULL);
    g_free (tip);
  } else if (GTK_IS_TOGGLE_BUTTON (w) && gtk_widget_get_parent (w) && strstr (G_OBJECT_TYPE_NAME (gtk_widget_get_parent (w)), "Clock")
             && !g_object_get_data (G_OBJECT (w), "paneless-a11y")) {
    g_object_set_data (G_OBJECT (w), "paneless-a11y", w);
    clock_labels (w, w);
    clock_now (NULL, NULL, w);
  }
  return TRUE;
}

/* ------------------------------------------------------------ lists and texts that fill a window have no text beside them: they take the
 * window's title, a field inside a drop-down list takes that one's name or description. Only where the program gave no name itself. */
static const gchar *(*old_name[4]) (AtkObject *);
static const gchar *
name_or (AtkObject *o, gint k)
{
  const gchar *n = old_name[k] ? old_name[k] (o) : NULL;
  GtkWidget *w = GTK_IS_ACCESSIBLE (o) ? gtk_accessible_get_widget (GTK_ACCESSIBLE (o)) : NULL;
  if ((n && *n) || !w)
    return n;
  if (k == 3) {
    GtkWidget *c = gtk_widget_get_ancestor (w, GTK_TYPE_COMBO_BOX);
    return c ? atk_object_get_name (gtk_widget_get_accessible (c)) : n;
  }
  GtkWidget *top = gtk_widget_get_toplevel (w);
  return GTK_IS_WINDOW (top) ? gtk_window_get_title (GTK_WINDOW (top)) : n;
}
static const gchar *name_0 (AtkObject *o) { return name_or (o, 0); }
static const gchar *name_1 (AtkObject *o) { return name_or (o, 1); }
static const gchar *name_2 (AtkObject *o) { return name_or (o, 2); }
static const gchar *name_3 (AtkObject *o) { return name_or (o, 3); }

static void
name_lists (void)
{
  static const gchar *(*fn[4]) (AtkObject *) = { name_0, name_1, name_2, name_3 };
  GType t[4] = { GTK_TYPE_TREE_VIEW_ACCESSIBLE, GTK_TYPE_TEXT_VIEW_ACCESSIBLE, GTK_TYPE_ICON_VIEW_ACCESSIBLE, GTK_TYPE_ENTRY_ACCESSIBLE };
  for (gint i = 0; i < 4; i++) {
    AtkObjectClass *c = g_type_class_ref (t[i]);
    old_name[i] = c->get_name;
    c->get_name = fn[i];
  }
}

/* ------------------------------------------------------------ start */
API void
paneless_a11y_init (void)
{
  static gboolean done;
  if (done || !g_type_from_name ("GtkWidget"))
    return;
  if (g_type_from_name ("PanelessA11yArea"))
    return;
  done = TRUE;
  info_q = g_quark_from_static_string ("paneless-a11y-info");
  sig_press = g_signal_new ("paneless-a11y-press", GTK_TYPE_WIDGET, G_SIGNAL_RUN_LAST, 0, NULL, NULL, NULL, G_TYPE_NONE, 1, G_TYPE_STRING);
  sig_ask = g_signal_new ("paneless-a11y-ask", GTK_TYPE_WIDGET, G_SIGNAL_RUN_LAST, 0, NULL, NULL, NULL, G_TYPE_NONE, 0);
  g_type_class_ref (GTK_TYPE_WIDGET_ACCESSIBLE);
  g_type_class_ref (GTK_TYPE_CONTAINER_ACCESSIBLE);
  area_type = drawn_type (GTK_TYPE_WIDGET_ACCESSIBLE, "PanelessA11yArea");
  box_type = drawn_type (GTK_TYPE_CONTAINER_ACCESSIBLE, "PanelessA11yBox");
  GtkWidgetClass *a = g_type_class_ref (GTK_TYPE_DRAWING_AREA), *b = g_type_class_ref (GTK_TYPE_EVENT_BOX), *l = g_type_class_ref (GTK_TYPE_LAYOUT);
  gtk_widget_class_set_accessible_type (a, area_type);
  gtk_widget_class_set_accessible_role (a, ATK_ROLE_DRAWING_AREA);
  gtk_widget_class_set_accessible_type (b, box_type);
  gtk_widget_class_set_accessible_role (b, ATK_ROLE_PANEL);
  gtk_widget_class_set_accessible_type (l, box_type);           /* Explorer's list and tree */
  name_lists ();
  const gchar *n = g_get_prgname ();
  if (!g_strcmp0 (n, "xfdesktop") || !g_strcmp0 (n, "xfce4-panel") || !g_strcmp0 (n, "ristretto") || (n && strstr (n, "tray")))
    g_signal_add_emission_hook (g_signal_lookup ("map", GTK_TYPE_WIDGET), 0, shown_hook, NULL, NULL);
}

API void
gtk_module_init (gint *argc, gchar ***argv)
{
  paneless_a11y_init ();
}

API const gchar *
g_module_check_init (GModule *m)
{
  g_module_make_resident (m);
  return NULL;
}
