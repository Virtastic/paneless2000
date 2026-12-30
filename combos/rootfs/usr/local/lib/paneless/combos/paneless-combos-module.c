/* PANELESS combos: Windows 2000 drop-down list behaviour for every GTK3 GtkComboBox.
 *
 * paneless-combos.css switches GtkComboBox to list mode (-GtkComboBox-appears-as-list), so the
 * list opens directly BELOW the field, as wide as the field (GTK's menu mode pops a menu over
 * the field with the active item centred on it). This module adds what CSS cannot do:
 *   1. 13 px item pitch (Tahoma 8 line height): ypad 0 / xpad 1 on the combo's text cells
 *      (text 1 px into the focus highlight of the closed field; the list adds 1 px via CSS).
 *   2. at most 8 visible items, a vertical scrollbar for the rest (Win2K default drop height).
 *   3. the dialog's default push button keeps its black ring (and Enter presses it) while a
 *      drop-down list, check box or radio button has the focus: GTK3 makes every GtkButton
 *      receives-default, so focusing the combo's internal toggle button or a check box moved
 *      the "default" state off the OK button. In Win2K only push buttons take the default.
 *   4. the open list shows the chosen item, and a letter goes to the next item that begins with it.
 * Loaded via GTK3_MODULES (/etc/X11/Xsession.d/65paneless-combos). PANELESS_REAL_COMBOS=1 disables it.
 * Build: gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-combos.so \
 *        paneless-combos-module.c $(pkg-config --libs gtk+-3.0)
 */
#include <gtk/gtk.h>
#include <stdlib.h>
#include <string.h>

#define MAX_ITEMS 8
#define KEY_DONE "paneless-combos-done"
#define KEY_ROWS "paneless-combos-rows"

static GSList *combos;   /* realized combo boxes (weak) */

static void
combo_gone (gpointer data, GObject *where)
{
  combos = g_slist_remove (combos, where);
}

/* the list popup is private to GtkComboBox: find its owner by model + toplevel */
static GtkWidget *
combo_for_popup (GtkWidget *popup, GtkTreeModel *model)
{
  GtkWindow *top = gtk_window_get_transient_for (GTK_WINDOW (popup));
  GSList *l;

  for (l = combos; l; l = l->next)
    if (gtk_combo_box_get_model (l->data) == model &&
        (!top || gtk_widget_get_toplevel (l->data) == GTK_WIDGET (top)))
      return l->data;
  return NULL;
}

/* a combo box with a field to type in; the dialogs of cpl2/ make plain lists with a read-only field */
static gboolean
can_type (GtkComboBox *combo)
{
  GtkWidget *field = gtk_combo_box_get_has_entry (combo) ? gtk_bin_get_child (GTK_BIN (combo)) : NULL;

  return field && (!GTK_IS_EDITABLE (field) || gtk_editable_get_editable (GTK_EDITABLE (field)));
}

static void
combo_cells_flat (GtkComboBox *combo)
{
  GList *cells, *l;

  if (g_object_get_data (G_OBJECT (combo), KEY_DONE))
    return;
  if (gtk_combo_box_get_wrap_width (combo) > 0)   /* grid (palette) combos stay as they are */
    return;
  g_object_set_data (G_OBJECT (combo), KEY_DONE, GINT_TO_POINTER (1));
  cells = gtk_cell_layout_get_cells (GTK_CELL_LAYOUT (combo));
  for (l = cells; l; l = l->next)
    if (GTK_IS_CELL_RENDERER_TEXT (l->data))
      g_object_set (l->data, "xpad", 1, "ypad", 0, NULL);
  g_list_free (cells);
}

/* GTK resets the policy to NEVER every time it positions the list: keep a scrollbar */
static void
policy_changed (GtkScrolledWindow *sw, GParamSpec *pspec, gpointer data)
{
  GtkPolicyType h, v;

  if (!GPOINTER_TO_INT (g_object_get_data (G_OBJECT (sw), KEY_ROWS)))
    return;
  gtk_scrolled_window_get_policy (sw, &h, &v);
  if (v == GTK_POLICY_NEVER)
    gtk_scrolled_window_set_policy (sw, h, GTK_POLICY_ALWAYS);
}

/* the next item after FROM that begins with the letter C (lower case); FALSE: none */
static gboolean
next_item (GtkCellLayout *cl, GtkTreeModel *model, gint from, gunichar c, GtkTreeIter *it)
{
  GList *cells, *l;
  gint col = -1, n, i;

  cells = gtk_cell_layout_get_cells (cl);
  for (l = cells; l && col < 0; l = l->next)
    if (GTK_IS_CELL_RENDERER_TEXT (l->data))
      col = gtk_cell_area_attribute_get_column (gtk_cell_layout_get_area (cl), l->data, "text");
  g_list_free (cells);
  if (col < 0 || gtk_tree_model_get_column_type (model, col) != G_TYPE_STRING)
    return FALSE;
  n = gtk_tree_model_iter_n_children (model, NULL);
  for (i = 1; i <= n; i++)
    {
      gchar *s = NULL;
      gboolean hit;

      if (!gtk_tree_model_iter_nth_child (model, it, NULL, (from + i + n) % n))
        continue;
      gtk_tree_model_get (model, it, col, &s, -1);
      hit = s && g_unichar_tolower (g_utf8_get_char (s)) == c;
      g_free (s);
      if (hit)
        return TRUE;
    }
  return FALSE;
}

static GtkTreePath *
popup_chosen (GtkTreeView *tree)
{
  GtkTreeModel *model;
  GtkTreeIter it;

  if (!gtk_tree_selection_get_selected (gtk_tree_view_get_selection (tree), &model, &it))
    return NULL;
  return gtk_tree_model_get_path (model, &it);
}

/* the list opens with the chosen item in sight (GTK scrolls before the list has its size) */
static gboolean
popup_in_sight (gpointer data)
{
  GtkTreePath *path = gtk_widget_get_mapped (data) ? popup_chosen (data) : NULL;

  if (path)
    {
      gtk_tree_view_scroll_to_cell (data, path, NULL, FALSE, 0, 0);
      gtk_tree_path_free (path);
    }
  return G_SOURCE_REMOVE;
}

/* letters in the open list move the highlight, as on the closed field ("event": GTK's own key handler takes all keys) */
static gboolean
popup_key (GtkWidget *w, GdkEvent *event, gpointer data)
{
  GdkEventKey *ev = &event->key;
  GtkTreeView *tree = GTK_TREE_VIEW (w);
  GtkTreeModel *model = gtk_tree_view_get_model (tree);
  GtkTreeViewColumn *column = gtk_tree_view_get_column (tree, 0);
  GtkTreePath *path;
  GtkTreeIter it;
  gunichar c;
  gint from = -1;

  if (event->type != GDK_KEY_PRESS)
    return FALSE;
  c = g_unichar_tolower (gdk_keyval_to_unicode (ev->keyval));
  if (!c || !g_unichar_isgraph (c) || !model || !column || ev->state & (GDK_CONTROL_MASK | GDK_MOD1_MASK))
    return FALSE;
  path = popup_chosen (tree);
  if (path)
    {
      from = gtk_tree_path_get_indices (path)[0];
      gtk_tree_path_free (path);
    }
  if (next_item (GTK_CELL_LAYOUT (column), model, from, c, &it))
    {
      path = gtk_tree_model_get_path (model, &it);
      gtk_tree_view_set_cursor (tree, path, NULL, FALSE);
      gtk_tree_path_free (path);
    }
  return TRUE;
}

static void
popup_limit (GtkWidget *popup)
{
  GtkWidget *sw, *tree, *combo;
  GtkTreeModel *model;
  gint n, tree_min, tree_nat, row_h, sw_min, sw_nat, w, h;

  sw = gtk_bin_get_child (GTK_BIN (popup));
  if (!GTK_IS_SCROLLED_WINDOW (sw))
    return;
  tree = gtk_bin_get_child (GTK_BIN (sw));
  if (!GTK_IS_TREE_VIEW (tree))
    return;
  model = gtk_tree_view_get_model (GTK_TREE_VIEW (tree));
  if (!model)
    return;
  combo = combo_for_popup (popup, model);
  if (combo && GTK_IS_COMBO_BOX (combo))
    combo_cells_flat (GTK_COMBO_BOX (combo));

  n = gtk_tree_model_iter_n_children (model, NULL);
  if (!g_object_get_data (G_OBJECT (sw), "paneless-combos-hooked"))
    {
      g_object_set_data (G_OBJECT (sw), "paneless-combos-hooked", GINT_TO_POINTER (1));
      g_signal_connect (sw, "notify::vscrollbar-policy", G_CALLBACK (policy_changed), NULL);
    }
  /* the frame stays, but GTK makes the list anew when the theme changes */
  if (!g_object_get_data (G_OBJECT (tree), "paneless-combos-hooked") && (!combo || !can_type (GTK_COMBO_BOX (combo))))
    {
      g_object_set_data (G_OBJECT (tree), "paneless-combos-hooked", GINT_TO_POINTER (1));
      g_signal_connect (tree, "event", G_CALLBACK (popup_key), NULL);
    }
  if (n <= MAX_ITEMS)
    {
      g_object_set_data (G_OBJECT (sw), KEY_ROWS, GINT_TO_POINTER (0));
      gtk_scrolled_window_set_min_content_height (GTK_SCROLLED_WINDOW (sw), -1);
      return;
    }

  gtk_widget_get_preferred_height (tree, &tree_min, &tree_nat);
  row_h = MAX (tree_min, tree_nat) / n;
  if (row_h <= 0)
    return;
  g_object_set_data (G_OBJECT (sw), KEY_ROWS, GINT_TO_POINTER (MAX_ITEMS));
  gtk_scrolled_window_set_min_content_height (GTK_SCROLLED_WINDOW (sw), MAX_ITEMS * row_h);
  gtk_scrolled_window_set_max_content_height (GTK_SCROLLED_WINDOW (sw), MAX_ITEMS * row_h);
  policy_changed (GTK_SCROLLED_WINDOW (sw), NULL, NULL);
  g_idle_add_full (G_PRIORITY_LOW, popup_in_sight, g_object_ref (tree), g_object_unref);

  /* this popup was already sized by GTK (before our policy): fix it up before it maps */
  gtk_widget_get_preferred_height (sw, &sw_min, &sw_nat);
  gtk_widget_get_size_request (popup, &w, &h);
  if (h < 0 || sw_min < h)
    gtk_widget_set_size_request (popup, w, sw_min);
  /* GTK repositions the list (also when it opens upwards) on the combo's next allocation */
  if (combo)
    gtk_widget_queue_resize (combo);
}

static gboolean
show_hook (GSignalInvocationHint *ihint, guint n, const GValue *params, gpointer data)
{
  GObject *obj = g_value_get_object (&params[0]);
  const char *name;

  if (!GTK_IS_WINDOW (obj))
    return TRUE;
  name = gtk_widget_get_name (GTK_WIDGET (obj));
  if (name && strcmp (name, "gtk-combobox-popup-window") == 0)
    popup_limit (GTK_WIDGET (obj));
  return TRUE;
}

/* a letter goes to the next item that begins with it, as in every Win2K drop-down list */
static gboolean
combo_letter (GtkComboBox *combo, guint keyval)
{
  gunichar c = g_unichar_tolower (gdk_keyval_to_unicode (keyval));
  GtkTreeModel *model = gtk_combo_box_get_model (combo);
  GtkTreeIter it;

  if (!c || !g_unichar_isgraph (c) || !model)
    return FALSE;
  if (next_item (GTK_CELL_LAYOUT (combo), model, gtk_combo_box_get_active (combo), c, &it))
    gtk_combo_box_set_active_iter (combo, &it);
  return TRUE;
}

/* Win2K drop-down list keys: Enter on the closed list presses the dialog's default
 * button (GTK pops the list up instead); F4 opens the list; letters choose an item. */
static gboolean
combo_key (GtkWidget *w, GdkEventKey *ev, gpointer combo)
{
  GtkWidget *top;

  if (!GTK_IS_COMBO_BOX (combo) || can_type (GTK_COMBO_BOX (combo)))
    return FALSE;
  if (ev->state & (GDK_CONTROL_MASK | GDK_MOD1_MASK))
    return FALSE;
  switch (ev->keyval)
    {
    case GDK_KEY_Return: case GDK_KEY_KP_Enter: case GDK_KEY_ISO_Enter:
      top = gtk_widget_get_toplevel (GTK_WIDGET (combo));
      if (GTK_IS_WINDOW (top))
        {
          GtkWidget *def = gtk_window_get_default_widget (GTK_WINDOW (top));
          /* not gtk_window_activate_default(): it activates the focused button instead */
          if (def && def != w && gtk_widget_is_sensitive (def))
            return gtk_widget_activate (def);
        }
      return FALSE;
    case GDK_KEY_F4:
      gtk_combo_box_popup (GTK_COMBO_BOX (combo));
      return TRUE;
    default:
      return combo_letter (GTK_COMBO_BOX (combo), ev->keyval);
    }
}

static void
combo_key_connect (GtkWidget *child, gpointer combo)
{
  if (GTK_IS_BUTTON (child))
    gtk_widget_set_receives_default (child, FALSE);   /* the list is not a push button (3.) */
  if (GTK_IS_BUTTON (child) && !g_object_get_data (G_OBJECT (child), "paneless-combo-key"))
    {
      g_object_set_data (G_OBJECT (child), "paneless-combo-key", GINT_TO_POINTER (1));
      g_signal_connect (child, "key-press-event", G_CALLBACK (combo_key), combo);
    }
  else if (GTK_IS_CONTAINER (child) && !GTK_IS_BUTTON (child))
    gtk_container_forall (GTK_CONTAINER (child), combo_key_connect, combo);   /* button is in an internal box */
}

static gboolean
realize_hook (GSignalInvocationHint *ihint, guint n, const GValue *params, gpointer data)
{
  GObject *obj = g_value_get_object (&params[0]);

  if (GTK_IS_COMBO_BOX (obj))
    {
      combo_cells_flat (GTK_COMBO_BOX (obj));
      gtk_container_forall (GTK_CONTAINER (obj), combo_key_connect, obj);
      if (!g_slist_find (combos, obj))
        {
          combos = g_slist_prepend (combos, obj);
          g_object_weak_ref (obj, combo_gone, NULL);
        }
    }
  else if (GTK_IS_CHECK_BUTTON (obj))   /* check boxes + radio buttons (3.) */
    gtk_widget_set_receives_default (GTK_WIDGET (obj), FALSE);
  return TRUE;
}

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  const char *off = g_getenv ("PANELESS_REAL_COMBOS");

  if (off && *off && strcmp (off, "0") != 0)
    return;
  g_type_class_unref (g_type_class_ref (GTK_TYPE_WINDOW));
  g_type_class_unref (g_type_class_ref (GTK_TYPE_COMBO_BOX));
  g_type_class_unref (g_type_class_ref (GTK_TYPE_CHECK_BUTTON));
  g_signal_add_emission_hook (g_signal_lookup ("show", GTK_TYPE_WIDGET), 0, show_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("realize", GTK_TYPE_WIDGET), 0, realize_hook, NULL, NULL);
}

G_MODULE_EXPORT const gchar *
g_module_check_init (GModule *module)
{
  g_module_make_resident (module);
  return NULL;
}
