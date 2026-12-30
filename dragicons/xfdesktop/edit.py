import re
f='src/src/xfdesktop-icon-view.c'; s=open(f).read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
inc=re.search(r'#include "xfdesktop-icon-view.h"\n',s); assert inc
s=s.replace(inc.group(0),inc.group(0)+'#include "xfdesktop-file-icon-model-filter.h"\n#include "xfdesktop-icon.h"\n',1)
r('''    gint row;
    gint col;

    GdkRectangle icon_extents;''','''    gint row;
    gint col;
    gint dx;  // Windows 2000: icons lie where they are dropped; distance
    gint dy;  // from the grid slot, in pixels

    GdkRectangle icon_extents;''')
r('''    gboolean drag_dropped;
    gint drag_drop_row;''','''    gboolean dragging_icons;  // icons of this view are being dragged
    ViewItem *drop_item;      // a drop would go onto this icon
    gboolean drag_dropped;
    gint drag_drop_row;''')
r('''static void free_dragged_icons(gpointer data);''','''static void xfdesktop_icon_view_drag_end(GtkWidget *widget,
                                         GdkDragContext *context);
static void free_dragged_icons(gpointer data);''')
r('''    widget_class->drag_motion = xfdesktop_icon_view_drag_motion;''','''    widget_class->drag_end = xfdesktop_icon_view_drag_end;
    widget_class->drag_motion = xfdesktop_icon_view_drag_motion;''')
# ---- free positions
free='''/* Windows 2000: an icon stays exactly where it is dropped.  The grid remains
 * underneath (every icon owns the nearest free slot); the distance from that
 * slot is kept per icon in ~/.config/xfce4/desktop/free-positions. */
typedef struct {
    gint row, col, dx, dy;
} FreePos;

static GHashTable *free_positions = NULL;

static gchar *
free_positions_file(void) {
    return g_build_filename(g_get_user_config_dir(), "xfce4", "desktop", "free-positions", NULL);
}

static void
free_positions_load(void) {
    if (free_positions != NULL) {
        return;
    }
    free_positions = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, g_free);
    gchar *path = free_positions_file(), *text = NULL;
    if (g_file_get_contents(path, &text, NULL, NULL)) {
        // one line per icon: row col dx dy escaped-name
        gchar **lines = g_strsplit(text, "\\n", -1);
        for (gchar **l = lines; *l != NULL; ++l) {
            FreePos p;
            gint used = 0;
            if (sscanf(*l, "%d %d %d %d %n", &p.row, &p.col, &p.dx, &p.dy, &used) == 4 && used > 0) {
                gchar *name = g_strcompress(*l + used);
                g_hash_table_replace(free_positions, name, g_memdup2(&p, sizeof(p)));
            }
        }
        g_strfreev(lines);
        g_free(text);
    }
    g_free(path);
}

static void
free_positions_save(void) {
    GString *text = g_string_new(NULL);
    GHashTableIter it;
    gpointer key, value;
    g_hash_table_iter_init(&it, free_positions);
    while (g_hash_table_iter_next(&it, &key, &value)) {
        FreePos *p = value;
        gchar *name = g_strescape(key, NULL);
        g_string_append_printf(text, "%d %d %d %d %s\\n", p->row, p->col, p->dx, p->dy, name);
        g_free(name);
    }
    gchar *path = free_positions_file(), *dir = g_path_get_dirname(path);
    g_mkdir_with_parents(dir, 0700);
    GError *error = NULL;
    if (!g_file_set_contents(path, text->str, text->len, &error)) {
        g_warning("Failed to save icon positions: %s", error->message);
        g_error_free(error);
    }
    g_free(dir);
    g_free(path);
    g_string_free(text, TRUE);
}

static const gchar *
view_item_name(XfdesktopIconView *icon_view, ViewItem *item) {
    GtkTreeIter iter;
    if (XFDESKTOP_IS_FILE_ICON_MODEL_FILTER(icon_view->model) && view_item_get_iter(item, icon_view->model, &iter)) {
        XfdesktopFileIcon *icon = xfdesktop_file_icon_model_filter_get_icon(XFDESKTOP_FILE_ICON_MODEL_FILTER(icon_view->model), &iter);
        return icon != NULL ? xfdesktop_icon_peek_identifier(XFDESKTOP_ICON(icon)) : NULL;
    }
    return NULL;
}

static void
view_item_find_offset(XfdesktopIconView *icon_view, ViewItem *item) {
    const gchar *name = view_item_name(icon_view, item);
    free_positions_load();
    FreePos *p = name != NULL ? g_hash_table_lookup(free_positions, name) : NULL;
    item->dx = item->dy = 0;
    if (p != NULL && p->row == item->row && p->col == item->col) {
        gint x, y;
        if (xfdesktop_icon_view_slot_coords_to_widget_coords(icon_view, item->row, item->col, &x, &y)) {
            // stay on the screen when it is smaller than before
            gint w = gtk_widget_get_allocated_width(GTK_WIDGET(icon_view)) - (gint)SLOT_SIZE;
            gint h = gtk_widget_get_allocated_height(GTK_WIDGET(icon_view)) - (gint)SLOT_SIZE;
            item->dx = CLAMP(x + p->dx, 0, MAX(w, 0)) - x;
            item->dy = CLAMP(y + p->dy, 0, MAX(h, 0)) - y;
        }
    }
}

/* the free slot whose place is nearest to (x, y) */
static gboolean
nearest_free_slot(XfdesktopIconView *icon_view, gint x, gint y, gint *row, gint *col) {
    gint64 best = G_MAXINT64;
    for (gint c = 0; c < icon_view->ncols; ++c) {
        for (gint r = 0; r < icon_view->nrows; ++r) {
            gint sx, sy;
            if (icon_view->grid_layout[c * icon_view->nrows + r] == NULL
                && xfdesktop_icon_view_slot_coords_to_widget_coords(icon_view, r, c, &sx, &sy))
            {
                gint64 d = (gint64)(sx - x) * (sx - x) + (gint64)(sy - y) * (sy - y);
                if (d < best) {
                    best = d;
                    *row = r;
                    *col = c;
                }
            }
        }
    }
    return best != G_MAXINT64;
}

/* For the desktop's menus (deskmenu module): Line Up Icons, Arrange Icons. */
G_MODULE_EXPORT void
xfdesktop_icon_view_line_up(XfdesktopIconView *icon_view) {
    g_return_if_fail(XFDESKTOP_IS_ICON_VIEW(icon_view));
    free_positions_load();
    g_hash_table_remove_all(free_positions);
    free_positions_save();
    for (GList *l = icon_view->items; l != NULL; l = l->next) {
        ViewItem *item = l->data;
        if (item->placed && (item->dx != 0 || item->dy != 0)) {
            xfdesktop_icon_view_queue_draw_item(icon_view, item);
            item->dx = item->dy = 0;
            xfdesktop_icon_view_invalidate_item(icon_view, item, TRUE);
        }
    }
}

/* How far the icon in this slot lies from it (in-place rename). */
G_MODULE_EXPORT void
xfdesktop_icon_view_get_slot_offset(XfdesktopIconView *icon_view, gint row, gint col, gint *dx, gint *dy) {
    g_return_if_fail(XFDESKTOP_IS_ICON_VIEW(icon_view));
    ViewItem *item = icon_view->grid_layout != NULL && row >= 0 && row < icon_view->nrows && col >= 0 && col < icon_view->ncols
        ? xfdesktop_icon_view_item_in_slot(icon_view, row, col)
        : NULL;
    *dx = item != NULL ? item->dx : 0;
    *dy = item != NULL ? item->dy : 0;
}

/* A file that is about to appear (dropped, renamed) gets its place in advance: (x, y) = top left of its slot. */
G_MODULE_EXPORT void
xfdesktop_icon_view_set_pending_place(XfdesktopIconView *icon_view, const gchar *name, gint row, gint col, gint x, gint y) {
    g_return_if_fail(XFDESKTOP_IS_ICON_VIEW(icon_view) && name != NULL);
    gint sx, sy;
    if (xfdesktop_icon_view_slot_coords_to_widget_coords(icon_view, row, col, &sx, &sy)) {
        FreePos p = { .row = row, .col = col, .dx = x - sx, .dy = y - sy };
        free_positions_load();
        g_hash_table_replace(free_positions, g_strdup(name), g_memdup2(&p, sizeof(p)));
        free_positions_save();
    }
}

typedef struct {
    ViewItem *item;
    gint x, y;
} MovedItem;

/* Moves the selected icons by as much as the pointer moved. */
void
xfdesktop_icon_view_drop_selected(XfdesktopIconView *icon_view, gint x, gint y) {
    g_return_if_fail(XFDESKTOP_IS_ICON_VIEW(icon_view));
    gint mx = x - icon_view->press_start_x, my = y - icon_view->press_start_y;
    gint w = MAX(gtk_widget_get_allocated_width(GTK_WIDGET(icon_view)) - (gint)SLOT_SIZE, 0);
    gint h = MAX(gtk_widget_get_allocated_height(GTK_WIDGET(icon_view)) - (gint)SLOT_SIZE, 0);
    ViewItem *cursor = icon_view->cursor;
    GArray *moved = g_array_new(FALSE, FALSE, sizeof(MovedItem));

    for (GList *l = icon_view->items; l != NULL; l = l->next) {
        ViewItem *item = l->data;
        gint sx, sy;
        if (item->selected && item->placed
            && xfdesktop_icon_view_slot_coords_to_widget_coords(icon_view, item->row, item->col, &sx, &sy))
        {
            MovedItem m = {
                .item = item,
                .x = CLAMP(sx + item->dx + mx, 0, w),
                .y = CLAMP(sy + item->dy + my, 0, h),
            };
            g_array_append_val(moved, m);
        }
    }
    for (guint i = 0; i < moved->len; ++i) {
        xfdesktop_icon_view_unplace_item(icon_view, g_array_index(moved, MovedItem, i).item);
    }
    free_positions_load();
    for (guint i = 0; i < moved->len; ++i) {
        MovedItem *m = &g_array_index(moved, MovedItem, i);
        const gchar *name = view_item_name(icon_view, m->item);
        gint row, col, sx, sy;
        if (nearest_free_slot(icon_view, m->x, m->y, &row, &col)) {
            if (name != NULL && xfdesktop_icon_view_slot_coords_to_widget_coords(icon_view, row, col, &sx, &sy)) {
                FreePos p = { .row = row, .col = col, .dx = m->x - sx, .dy = m->y - sy };
                g_hash_table_replace(free_positions, g_strdup(name), g_memdup2(&p, sizeof(p)));
            }
            xfdesktop_icon_view_place_item_at(icon_view, m->item, row, col);
        }
    }
    free_positions_save();
    // They stay selected.
    for (guint i = 0; i < moved->len; ++i) {
        xfdesktop_icon_view_select_item_internal(icon_view, g_array_index(moved, MovedItem, i).item, TRUE);
    }
    if (cursor != NULL && cursor->placed) {
        xfdesktop_icon_view_set_cursor(icon_view, cursor, FALSE);
    }
    g_array_free(moved, TRUE);
}

/* The icon a drop would go onto looks selected. */
void
xfdesktop_icon_view_set_drop_target(XfdesktopIconView *icon_view, gint x, gint y, gboolean on) {
    g_return_if_fail(XFDESKTOP_IS_ICON_VIEW(icon_view));
    ViewItem *item = on ? xfdesktop_icon_view_widget_coords_to_item_internal(icon_view, x, y) : NULL;
    if (item != icon_view->drop_item) {
        if (icon_view->drop_item != NULL) {
            xfdesktop_icon_view_queue_draw_item(icon_view, icon_view->drop_item);
        }
        icon_view->drop_item = item;
        if (item != NULL) {
            xfdesktop_icon_view_queue_draw_item(icon_view, item);
        }
    }
}

/* Windows 2000's drag picture: every selected icon with its name (black), as
 * they lie on the desktop, held where the pointer took them.  The drag module
 * makes it see-through. */
static cairo_surface_t *
drag_picture(XfdesktopIconView *icon_view) {
    GtkWidget *widget = GTK_WIDGET(icon_view);
    gint scale = gtk_widget_get_scale_factor(widget);
    cairo_region_t *all = cairo_region_create();
    for (GList *l = icon_view->items; l != NULL; l = l->next) {
        ViewItem *item = l->data;
        if (item->selected && item->placed) {
            cairo_region_union(all, item->icon_slot_region);
        }
    }
    cairo_rectangle_int_t box;
    cairo_region_get_extents(all, &box);
    cairo_region_destroy(all);
    if (box.width <= 0 || box.height <= 0) {
        return NULL;
    }

    cairo_surface_t *surface = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, box.width * scale, box.height * scale);
    cairo_surface_set_device_scale(surface, scale, scale);
    cairo_t *cr = cairo_create(surface);
    cairo_translate(cr, -box.x, -box.y);

    static GtkCssProvider *css = NULL;
    GtkStyleContext *style_context = gtk_widget_get_style_context(widget);
    if (css == NULL) {
        css = gtk_css_provider_new();
        gtk_css_provider_load_from_data(css,
                                        "XfdesktopIconView.view.drag-picture, XfdesktopIconView.view.drag-picture.label {"
                                        " background: none; background-color: transparent; border-color: transparent;"
                                        " box-shadow: none; text-shadow: none; color: #000; }",
                                        -1, NULL);
        gtk_style_context_add_provider_for_screen(gtk_widget_get_screen(widget),
                                                  GTK_STYLE_PROVIDER(css),
                                                  GTK_STYLE_PROVIDER_PRIORITY_USER + 100);
    }
    gtk_style_context_save(style_context);
    gtk_style_context_add_class(style_context, "drag-picture");
    gtk_style_context_set_state(style_context, GTK_STATE_FLAG_NORMAL);
    GdkRectangle area = GDK_RECT_FROM_CAIRO(&box);
    for (GList *l = icon_view->items; l != NULL; l = l->next) {
        ViewItem *item = l->data;
        if (item->selected && item->placed) {
            xfdesktop_icon_view_set_cell_properties(icon_view, item);
            xfdesktop_icon_view_draw_item_cell(icon_view, style_context, cr, &area, item, icon_view->icon_renderer, 0, &item->icon_extents);
            xfdesktop_icon_view_draw_item_cell(icon_view, style_context, cr, &area, item, icon_view->text_renderer, 0, &item->text_extents);
        }
    }
    xfdesktop_icon_view_unset_cell_properties(icon_view);
    gtk_style_context_restore(style_context);
    cairo_destroy(cr);

    cairo_surface_set_device_offset(surface,
                                    -(icon_view->press_start_x - box.x) * scale,
                                    -(icon_view->press_start_y - box.y) * scale);
    return surface;
}

static void
xfdesktop_icon_view_drag_begin(GtkWidget *widget,
                               GdkDragContext *context)
{'''
r('''static void
xfdesktop_icon_view_drag_begin(GtkWidget *widget,
                               GdkDragContext *context)
{''',free)
r('''    surface = xfdesktop_icon_view_get_surface_for_item(icon_view, item);
    if (surface != NULL) {
        gtk_drag_set_icon_surface(context, surface);''','''    icon_view->dragging_icons = TRUE;
    surface = drag_picture(icon_view);
    if (surface != NULL) {
        gtk_drag_set_icon_surface(context, surface);''')
r('''static void
free_dragged_icons(gpointer data) {''','''static void
xfdesktop_icon_view_drag_end(GtkWidget *widget, GdkDragContext *context) {
    XfdesktopIconView *icon_view = XFDESKTOP_ICON_VIEW(widget);
    icon_view->dragging_icons = FALSE;
    xfdesktop_icon_view_set_drop_target(icon_view, 0, 0, FALSE);
}

static void
free_dragged_icons(gpointer data) {''')
# motion / drop of our own icons onto the empty desktop: anywhere, no grid
r('''    gint drag_drop_row = -1, drag_drop_col = -1;
    gboolean on_grid =''','''    if (icon_view->dragging_icons
        && gtk_drag_get_source_widget(context) == widget
        && xfdesktop_icon_view_is_plain_move(context)
        && gtk_drag_dest_find_target(widget, context, icon_view->dest_targets) == gdk_atom_intern(XFDESKTOP_ICON_NAME, FALSE))
    {
        xfdesktop_icon_view_set_drop_target(icon_view, x, y, FALSE);
        if (xfdesktop_icon_view_widget_coords_to_item_internal(icon_view, x, y) == NULL) {
            gdk_drag_status(context, GDK_ACTION_MOVE, time_);
            return TRUE;
        } else {
            return FALSE;
        }
    }

    gint drag_drop_row = -1, drag_drop_col = -1;
    gboolean on_grid =''')
r('''    if (target == gdk_atom_intern(XFDESKTOP_ICON_NAME, FALSE)
        // We have to find''','''    if (icon_view->dragging_icons
        && gtk_drag_get_source_widget(context) == widget
        && xfdesktop_icon_view_is_plain_move(context)
        && target == gdk_atom_intern(XFDESKTOP_ICON_NAME, FALSE))
    {
        gboolean empty = xfdesktop_icon_view_widget_coords_to_item_internal(icon_view, x, y) == NULL;
        if (empty) {
            xfdesktop_icon_view_drop_selected(icon_view, x, y);
        }
        icon_view->drag_dropped = FALSE;
        gtk_drag_finish(context, empty, FALSE, time_);
        return TRUE;
    }

    if (target == gdk_atom_intern(XFDESKTOP_ICON_NAME, FALSE)
        // We have to find''')
r('''static gboolean
xfdesktop_icon_view_drag_motion(GtkWidget *widget,
                                GdkDragContext *context,
                                gint x,
                                gint y,
                                guint time_)
{''','''/* Not Ctrl (copy), Ctrl+Shift (shortcut) or the right button (menu). */
gboolean
xfdesktop_icon_view_is_plain_move(GdkDragContext *context) {
    GdkDragAction actions = gdk_drag_context_get_actions(context);
    return (actions & GDK_ACTION_MOVE) != 0 && (actions & GDK_ACTION_ASK) == 0;
}

static gboolean
xfdesktop_icon_view_drag_motion(GtkWidget *widget,
                                GdkDragContext *context,
                                gint x,
                                gint y,
                                guint time_)
{''')
r('''    xfdesktop_icon_view_unset_highlight(icon_view);
}

static gsize''','''    xfdesktop_icon_view_unset_highlight(icon_view);
    xfdesktop_icon_view_set_drop_target(icon_view, 0, 0, FALSE);
}

static gsize''')
# geometry
r('item->col * icon_view->xspacing + rect->x;','item->col * icon_view->xspacing + item->dx + rect->x;')
r('item->row * icon_view->yspacing + rect->y;','item->row * icon_view->yspacing + item->dy + rect->y;')
r('''        item->col = col;
        item->placed = TRUE;
''','''        item->col = col;
        item->placed = TRUE;
        view_item_find_offset(icon_view, item);
''')
r('''    if (icon_view->item_under_pointer == item) {
        icon_view->item_under_pointer = NULL;
    }

    if (icon_view->cursor == item) {''','''    if (icon_view->item_under_pointer == item) {
        icon_view->item_under_pointer = NULL;
    }

    if (icon_view->drop_item == item) {
        icon_view->drop_item = NULL;
    }

    if (icon_view->cursor == item) {''')
r('    if (G_UNLIKELY(item->selected)) {\n        state |=','    if (G_UNLIKELY(item->selected || item == icon_view->drop_item)) {\n        state |=')
r('''    gint row, col;

    if (xfdesktop_icon_view_widget_coords_to_slot_coords(icon_view, wx, wy, &row, &col)) {
        return xfdesktop_icon_view_item_in_slot(icon_view, row, col);
    } else {
        return NULL;
    }

}''','''    // Icons lie anywhere; the last one drawn is on top.  Icons that are being
    // dragged do not count: they can be dropped on their old place.
    for (GList *l = g_list_last(icon_view->items); l != NULL; l = l->prev) {
        ViewItem *item = l->data;
        if (item->placed
            && !(icon_view->dragging_icons && item->selected)
            && cairo_region_contains_point(item->icon_slot_region, wx, wy))
        {
            return item;
        }
    }
    return NULL;
}''')
r('''    priority_buckets = g_hash_table_new(g_direct_hash, g_direct_equal);
''','''    xfdesktop_icon_view_line_up(icon_view);

    priority_buckets = g_hash_table_new(g_direct_hash, g_direct_equal);
''')
r('''static inline ViewItem *xfdesktop_icon_view_item_in_slot(''','''static gboolean xfdesktop_icon_view_queue_draw_item(XfdesktopIconView *icon_view,
                                                    ViewItem *item);
static void xfdesktop_icon_view_set_cell_properties(XfdesktopIconView *icon_view,
                                                    ViewItem *item);
static void xfdesktop_icon_view_unset_cell_properties(XfdesktopIconView *icon_view);
static void xfdesktop_icon_view_draw_item_cell(XfdesktopIconView *icon_view,
                                               GtkStyleContext *style_context,
                                               cairo_t *cr,
                                               GdkRectangle *area,
                                               ViewItem *item,
                                               GtkCellRenderer *renderer,
                                               GtkCellRendererState flags,
                                               GdkRectangle *cell_extents);
static inline ViewItem *xfdesktop_icon_view_item_in_slot(''')
open(f,'w').write(s)
h='src/src/xfdesktop-icon-view.h'; t=open(h).read(); a='G_END_DECLS'; assert t.count(a)==1
t=t.replace(a,'''void xfdesktop_icon_view_line_up(XfdesktopIconView *icon_view);
void xfdesktop_icon_view_get_slot_offset(XfdesktopIconView *icon_view, gint row, gint col, gint *dx, gint *dy);
void xfdesktop_icon_view_set_pending_place(XfdesktopIconView *icon_view, const gchar *name, gint row, gint col, gint x, gint y);
void xfdesktop_icon_view_drop_selected(XfdesktopIconView *icon_view, gint x, gint y);
void xfdesktop_icon_view_set_drop_target(XfdesktopIconView *icon_view, gint x, gint y, gboolean on);
gboolean xfdesktop_icon_view_is_plain_move(GdkDragContext *context);

'''+a); open(h,'w').write(t)
f='src/src/xfdesktop-file-icon-manager.c'; s=open(f).read()
own='''/* Icons of the desktop dropped on its empty space: the icon view moves them
 * itself, but not with Ctrl, Ctrl+Shift or the right button. */
static gboolean
icon_view_moves_them(MonitorData *mdata, GtkWidget *icon_view, GdkDragContext *context) {
    return mdata->fmanager->icon_on_drop_dest == mdata->fmanager->desktop_icon
        && (gtk_drag_get_source_widget(context) != icon_view || xfdesktop_icon_view_is_plain_move(context));
}

static gboolean
xfdesktop_file_icon_manager_drag_motion(GtkWidget *icon_view,
                                        GdkDragContext *context,
                                        gint x,
                                        gint y,
                                        guint time_,
                                        MonitorData *mdata)
{'''
r('''static gboolean
xfdesktop_file_icon_manager_drag_motion(GtkWidget *icon_view,
                                        GdkDragContext *context,
                                        gint x,
                                        gint y,
                                        guint time_,
                                        MonitorData *mdata)
{''',own)
r('''    } else if (target == xfdesktop_icon_view_get_icon_drag_target()
               && mdata->fmanager->icon_on_drop_dest == mdata->fmanager->desktop_icon)
''','''    } else if (target == xfdesktop_icon_view_get_icon_drag_target()
               && icon_view_moves_them(mdata, icon_view, context))
''')
r('''            if (info == xfdesktop_icon_view_get_icon_drag_info()
                && mdata->fmanager->icon_on_drop_dest != mdata->fmanager->desktop_icon)''','''            if (info == xfdesktop_icon_view_get_icon_drag_info()
                && !icon_view_moves_them(mdata, icon_view, context))''',2)
r('''            && mdata->fmanager->icon_on_drop_dest == mdata->fmanager->desktop_icon))
''','''            && icon_view_moves_them(mdata, icon_view, context)))
''')
m=re.search(r'static void\nhandle_drag_highlight\(.*?\n}\n',s,re.S); s=s.replace(m.group(0),'''static void
handle_drag_highlight(XfdesktopIconView *icon_view, gint x, gint y, GdkDragAction action) {
    // Windows 2000: the icon under the pointer looks selected, the empty
    // desktop shows nothing.
    xfdesktop_icon_view_set_drop_target(icon_view, x, y, action != 0);
}
''')
# right button > Move Here on the desktop itself: only the place changes
r('''        if (selected_action != 0) {
            if (g_file_has_uri_scheme(tfile, "trash")) {''','''        if (selected_action == GDK_ACTION_MOVE
            && mdata->fmanager->icon_on_drop_dest == mdata->fmanager->desktop_icon
            && gtk_drag_get_source_widget(context) == GTK_WIDGET(icon_view))
        {
            xfdesktop_icon_view_drop_selected(icon_view, x, y);
            drop_ok = TRUE;
        } else if (selected_action != 0) {
            if (g_file_has_uri_scheme(tfile, "trash")) {''')
# files dropped from elsewhere lie where they were dropped (the icon under the pointer)
r('''                                                                              cur_row,
                                                                              cur_col,
                                                                              0);
                            g_object_unref(pending_file);''','''                                                                              cur_row,
                                                                              cur_col,
                                                                              0);
                            if (l == file_list) {
                                xfdesktop_icon_view_set_pending_place(icon_view, g_file_peek_path(pending_file), cur_row, cur_col, x - 37, y - 18);
                            }
                            g_object_unref(pending_file);''')
# the menu of a right-button drag, in shell32's words and order (no pictures)
r('''        { GDK_ACTION_COPY, N_("Copy _Here"), "stock_folder-copy" },
        { GDK_ACTION_MOVE, N_("_Move Here"), "stock_folder-move" },
        { GDK_ACTION_LINK, N_("_Link Here"), "insert-link" },''','''        { GDK_ACTION_MOVE, N_("_Move Here"), "stock_folder-move" },
        { GDK_ACTION_COPY, N_("_Copy Here"), "stock_folder-copy" },
        { GDK_ACTION_LINK, N_("Create _Shortcut(s) Here"), "insert-link" },''')
open(f,'w').write(s)
# several files dropped at once keep their arrangement; Explorer notes it at the start of the drag (views.py _drag_begin)
f='src/src/xfdesktop-file-icon-manager.c'; s=open(f).read()
r('''                GList *dest_file_list = NULL;
                for (GList *l = file_list; l != NULL; l = l->next) {
                    gchar *dest_basename''','''                if (cur_row != -1 && cur_col != -1) {
                    place_dropped_files(icon_view, tfile, file_list, x, y);
                }

                GList *dest_file_list = NULL;
                for (GList *l = file_list; l != NULL; l = l->next) {
                    gchar *dest_basename''')
r('''                            if (l == file_list) {
                                xfdesktop_icon_view_set_pending_place(icon_view, g_file_peek_path(pending_file), cur_row, cur_col, x - 37, y - 18);
                            }
''','''                            gint row, col;
                            if (xfdesktop_icon_view_get_pending_slot(icon_view, g_file_peek_path(pending_file), &row, &col)) {
                                xfdesktop_icon_position_configs_set_icon_position(mdata->fmanager->position_configs,
                                                                                  mdata->position_config,
                                                                                  g_file_peek_path(pending_file),
                                                                                  row,
                                                                                  col,
                                                                                  0);
                            }
''')
r('''static gboolean
handle_files_drop_data(MonitorData *mdata,''','''/* Files dropped on the desktop lie where they were let go, side by side as in
 * the window they come from. */
static void
place_dropped_files(XfdesktopIconView *icon_view, GFile *folder, GList *files, gint x, gint y) {
    guint n = g_list_length(files), i = 0;
    gchar **names = g_new0(gchar *, n + 1);
    gint *xs = g_new0(gint, n), *ys = g_new0(gint, n);
    gboolean *exact = g_new0(gboolean, n);
    GHashTable *offsets = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, NULL);
    gchar *path = g_build_filename(g_get_user_runtime_dir(), "paneless-drag-offsets", NULL), *text = NULL;
    if (g_file_get_contents(path, &text, NULL, NULL)) {
        // one line per file: distance of its icon from the pointer, address
        gchar **lines = g_strsplit(text, "\\n", -1);
        for (gchar **l = lines; *l != NULL; ++l) {
            gint dx, dy, used = 0;
            if (sscanf(*l, "%d %d %n", &dx, &dy, &used) == 2 && used > 0) {
                dx = CLAMP(dx, -16000, 16000);
                dy = CLAMP(dy, -16000, 16000);
                g_hash_table_replace(offsets, g_strdup(*l + used), GINT_TO_POINTER((dx + 16384) * 32768 + dy + 16384));
            }
        }
        g_strfreev(lines);
        g_free(text);
    }
    g_free(path);
    for (GList *l = files; l != NULL; l = l->next, ++i) {
        gchar *uri = g_file_get_uri(l->data), *base = g_file_get_basename(l->data);
        GFile *file = g_file_get_child(folder, base);
        gint packed = GPOINTER_TO_INT(g_hash_table_lookup(offsets, uri));
        names[i] = g_file_get_path(file);
        xs[i] = x - 37;
        ys[i] = y - 18;
        exact[i] = i == 0;
        if (packed != 0) {
            xs[i] += packed / 32768 - 16384;
            ys[i] += packed % 32768 - 16384;
            exact[i] = TRUE;
        }
        g_object_unref(file);
        g_free(base);
        g_free(uri);
    }
    xfdesktop_icon_view_set_pending_places(icon_view, n, names, xs, ys, exact);
    g_hash_table_destroy(offsets);
    g_strfreev(names);
    g_free(xs);
    g_free(ys);
    g_free(exact);
}

static gboolean
handle_files_drop_data(MonitorData *mdata,''')
# a file lies on the drive of its folder (on an overlay, as in the try-out session, it has another number)
r('''                if (src_file_info != NULL) {
                    g_object_unref(src_file_info);
                }

                DBG("parent_writable''','''                if (src_file_info != NULL) {
                    if (!on_same_filesystem && g_file_info_get_file_type(src_file_info) == G_FILE_TYPE_REGULAR) {
                        GFile *folder = g_file_get_parent(src_file);
                        GFileInfo *folder_info = folder != NULL
                            ? g_file_query_info(folder, "id::filesystem", G_FILE_QUERY_INFO_NONE, NULL, NULL)
                            : NULL;
                        if (folder_info != NULL) {
                            on_same_filesystem = files_are_on_same_filesystem(folder_info, dest_file_info);
                            g_object_unref(folder_info);
                        }
                        g_clear_object(&folder);
                    }
                    g_object_unref(src_file_info);
                }

                DBG("parent_writable''')
r('g_file_query_info(src_file, "id::filesystem", G','g_file_query_info(src_file, "standard::type,id::filesystem", G')
open(f,'w').write(s)
f='src/src/xfdesktop-icon-view.h'; s=open(f).read()
i=s.rindex('G_END_DECLS')
s=s[:i]+'''void xfdesktop_icon_view_set_pending_places(XfdesktopIconView *icon_view, guint n, gchar **names, const gint *xs, const gint *ys, const gboolean *exact);
gboolean xfdesktop_icon_view_get_pending_slot(XfdesktopIconView *icon_view, const gchar *name, gint *row, gint *col);

'''+s[i:]
open(f,'w').write(s)
f='src/src/xfdesktop-icon-view.c'; s=open(f).read()
r('''typedef struct {
    ViewItem *item;
    gint x, y;
} MovedItem;
''','''void
xfdesktop_icon_view_set_pending_places(XfdesktopIconView *icon_view, guint n, gchar **names, const gint *xs, const gint *ys, const gboolean *exact) {
    g_return_if_fail(XFDESKTOP_IS_ICON_VIEW(icon_view) && icon_view->grid_layout != NULL);
    gint w = MAX(gtk_widget_get_allocated_width(GTK_WIDGET(icon_view)) - (gint)SLOT_SIZE, 0);
    gint h = MAX(gtk_widget_get_allocated_height(GTK_WIDGET(icon_view)) - (gint)SLOT_SIZE, 0);
    gint *taken = g_new(gint, n);
    guint n_taken = 0;
    free_positions_load();
    for (guint i = 0; i < n; ++i) {
        gint row, col, sx, sy, x = CLAMP(xs[i], 0, w), y = CLAMP(ys[i], 0, h);
        if (names[i] != NULL && nearest_free_slot(icon_view, x, y, &row, &col)
            && xfdesktop_icon_view_slot_coords_to_widget_coords(icon_view, row, col, &sx, &sy))
        {
            FreePos p = { .row = row, .col = col, .dx = exact[i] ? x - sx : 0, .dy = exact[i] ? y - sy : 0 };
            g_hash_table_replace(free_positions, g_strdup(names[i]), g_memdup2(&p, sizeof(p)));
            // only while the next ones look for a slot
            taken[n_taken] = col * icon_view->nrows + row;
            icon_view->grid_layout[taken[n_taken++]] = GINT_TO_POINTER(1);
        }
    }
    for (guint i = 0; i < n_taken; ++i) {
        icon_view->grid_layout[taken[i]] = NULL;
    }
    g_free(taken);
    free_positions_save();
}

gboolean
xfdesktop_icon_view_get_pending_slot(XfdesktopIconView *icon_view, const gchar *name, gint *row, gint *col) {
    free_positions_load();
    FreePos *p = name != NULL ? g_hash_table_lookup(free_positions, name) : NULL;
    if (p != NULL) {
        *row = p->row;
        *col = p->col;
    }
    return p != NULL;
}

typedef struct {
    ViewItem *item;
    gint x, y;
} MovedItem;
''')
open(f,'w').write(s)
# the desktop asks for the file manager's service once, at logon, and never again when that fails
f='src/src/xfdesktop-file-utils.c'; s=open(f).read()
for t,v,iface,name,obj in (('XfdesktopTrash','trash','xfdesktop_trash','org.xfce.FileManager','/org/xfce/FileManager'),
        ('XfdesktopFileManager','filemanager','xfdesktop_file_manager','org.xfce.FileManager','/org/xfce/FileManager'),
        ('XfdesktopFileManager1','filemanager_fdo','xfdesktop_file_manager1','org.freedesktop.FileManager1','/org/freedesktop/FileManager1')):
    r(f'''_proxy(void)
{{
    return dbus_{v}_proxy;''',f'''_proxy(void)
{{
    if (dbus_{v}_proxy == NULL && dbus_gconn != NULL) {{
        GError *error = NULL;
        dbus_{v}_proxy = {iface}_proxy_new_sync(dbus_gconn, G_DBUS_PROXY_FLAGS_DO_NOT_LOAD_PROPERTIES, "{name}", "{obj}", NULL, &error);
        if (error != NULL) {{
            g_warning("{name}: %s", error->message);
            g_error_free(error);
        }}
    }}
    return dbus_{v}_proxy;''')
for v,fn in (('trash','xfdesktop_trash_proxy_new_finish'),('filemanager','xfdesktop_file_manager_proxy_new_finish'),('filemanager_fdo','xfdesktop_file_manager1_proxy_new_finish')):
    s,n=re.subn(r'dbus_'+v+r'_proxy = '+fn+r' ?\(res, NULL\);','''GError *error = NULL;
    dbus_'''+v+'_proxy = '+fn+'''(res, &error);
    if (error != NULL) {
        g_warning("'''+v+''' service: %s", error->message);
        g_error_free(error);
    }''',s); assert n==1,(v,n)
open(f,'w').write(s)
# --- the desktop's own icons (Recycle Bin, My Documents: .desktop files that start Explorer) and shortcuts to folders take drops
f='src/src/xfdesktop-file-icon-manager.c'; s=open(f).read()
r('''static GdkDragAction
select_drag_action(MonitorData *mdata, GdkDragContext *context, GList *src_files, guint time_, gboolean do_ask) {
    GFile *dest_file = xfdesktop_file_icon_peek_file(mdata->fmanager->icon_on_drop_dest);
    GFileInfo *dest_file_info = xfdesktop_file_icon_peek_file_info(mdata->fmanager->icon_on_drop_dest);
''','''/* The word or path after "paneless-explorer" in the command of a .desktop file, else NULL. */
static gchar *
explorer_argument(GFile *file) {
    const gchar *path = file != NULL ? g_file_peek_path(file) : NULL;
    gchar *result = NULL;

    if (path != NULL && g_str_has_suffix(path, ".desktop")) {
        GKeyFile *key = g_key_file_new();
        gchar *exec = NULL;
        gchar **argv = NULL;
        gint argc = 0;

        if (g_key_file_load_from_file(key, path, G_KEY_FILE_NONE, NULL)) {
            exec = g_key_file_get_string(key, G_KEY_FILE_DESKTOP_GROUP, G_KEY_FILE_DESKTOP_KEY_EXEC, NULL);
        }
        if (exec != NULL && g_shell_parse_argv(exec, &argc, &argv, NULL)
            && argc == 2 && g_strcmp0(argv[0], "paneless-explorer") == 0)
        {
            result = g_strdup(argv[1]);
        }
        g_strfreev(argv);
        g_free(exec);
        g_key_file_unref(key);
    }

    return result;
}

/* Where a drop on ICON goes: the file itself, or for Recycle Bin, My Documents and shortcuts to folders the folder behind it.
 * FALSE for My Computer and My Network Places, which take nothing. Free both. */
static gboolean
drop_place(XfdesktopFileIcon *icon, GFile **file, GFileInfo **info) {
    GFile *own_file = xfdesktop_file_icon_peek_file(icon);
    GFileInfo *own_info = xfdesktop_file_icon_peek_file_info(icon);
    gchar *argument = explorer_argument(own_file);
    gboolean result = TRUE;

    *file = NULL;
    *info = NULL;

    if (argument == NULL) {
        *file = own_file != NULL ? g_object_ref(own_file) : NULL;
        *info = own_info != NULL ? g_object_ref(own_info) : NULL;
    } else if (g_strcmp0(argument, "recycle") == 0) {
        *file = g_file_new_for_uri("trash:///");
        *info = g_file_info_new();
        g_file_info_set_file_type(*info, G_FILE_TYPE_DIRECTORY);
        g_file_info_set_attribute_boolean(*info, G_FILE_ATTRIBUTE_ACCESS_CAN_WRITE, TRUE);
        g_file_info_set_attribute_boolean(*info, G_FILE_ATTRIBUTE_ACCESS_CAN_EXECUTE, FALSE);
        g_file_info_set_attribute_string(*info, G_FILE_ATTRIBUTE_ID_FILESYSTEM, "trash");
    } else {
        const gchar *path = g_strcmp0(argument, "mydocs") == 0 ? g_get_user_special_dir(G_USER_DIRECTORY_DOCUMENTS)
            : g_path_is_absolute(argument) ? argument : NULL;
        if (path != NULL) {
            *file = g_file_new_for_path(path);
            *info = g_file_query_info(*file, "standard::*,access::*,id::filesystem", G_FILE_QUERY_INFO_NONE, NULL, NULL);
        }
        result = *info != NULL;
    }
    g_free(argument);

    if (!result) {
        g_clear_object(file);
    }
    return result && *file != NULL && *info != NULL;
}

static gboolean
info_is_writable_directory(GFileInfo *info) {
    return g_file_info_get_file_type(info) == G_FILE_TYPE_DIRECTORY
        && (!g_file_info_has_attribute(info, G_FILE_ATTRIBUTE_ACCESS_CAN_WRITE)
            || g_file_info_get_attribute_boolean(info, G_FILE_ATTRIBUTE_ACCESS_CAN_WRITE));
}

static GdkDragAction
select_drag_action_for(MonitorData *mdata, GdkDragContext *context, GList *src_files, guint time_, gboolean do_ask,
                       GFile *dest_file, GFileInfo *dest_file_info);

static GdkDragAction
select_drag_action(MonitorData *mdata, GdkDragContext *context, GList *src_files, guint time_, gboolean do_ask) {
    GFile *own_file = xfdesktop_file_icon_peek_file(mdata->fmanager->icon_on_drop_dest);
    GFile *dest_file;
    GFileInfo *dest_file_info;
    GdkDragAction action = 0;

    if (drop_place(mdata->fmanager->icon_on_drop_dest, &dest_file, &dest_file_info)) {
        gboolean trash = g_file_has_uri_scheme(dest_file, "trash");
        gboolean refuse = FALSE;
        for (GList *l = src_files; l != NULL && !refuse; l = l->next) {
            // nothing onto itself; My Computer, My Network Places and the Recycle Bin cannot be deleted
            gchar *argument = trash ? explorer_argument(l->data) : NULL;
            refuse = (own_file != NULL && g_file_equal(l->data, own_file))
                || g_strcmp0(argument, "recycle") == 0
                || g_strcmp0(argument, "mycomputer") == 0
                || g_strcmp0(argument, "network") == 0;
            g_free(argument);
        }
        if (!refuse) {
            action = select_drag_action_for(mdata, context, src_files, time_, do_ask, dest_file, dest_file_info);
        }
    }
    g_clear_object(&dest_file);
    g_clear_object(&dest_file_info);
    return action;
}

static GdkDragAction
select_drag_action_for(MonitorData *mdata, GdkDragContext *context, GList *src_files, guint time_, gboolean do_ask,
                       GFile *dest_file, GFileInfo *dest_file_info) {
''')
r('''    if (icon_is_writable_directory(mdata->fmanager->icon_on_drop_dest)) {
        // Mask out''','''    if (info_is_writable_directory(dest_file_info)) {
        // Mask out''')
r('''    GFile *tfile = xfdesktop_file_icon_peek_file(mdata->fmanager->icon_on_drop_dest);
    GFileInfo *tinfo = xfdesktop_file_icon_peek_file_info(mdata->fmanager->icon_on_drop_dest);
    if (tfile != NULL && tinfo != NULL) {
        XfdesktopIconView *icon_view = xfdesktop_icon_view_holder_get_icon_view(mdata->holder);
        GtkWidget *toplevel''','''    GFile *tfile = NULL;
    GFileInfo *tinfo = NULL;
    if (drop_place(mdata->fmanager->icon_on_drop_dest, &tfile, &tinfo)) {
        XfdesktopIconView *icon_view = xfdesktop_icon_view_holder_get_icon_view(mdata->holder);
        GtkWidget *toplevel''')
i=s.index("handle_files_drop_data(MonitorData *mdata,\n",s.index("GFile *tfile = NULL;")-900); j=s.index("\n}\n",i)
body=s[i:j]
assert body.count("} else if (icon_is_writable_directory(mdata->fmanager->icon_on_drop_dest)) {")==1 and body.count("    return drop_ok;")==1,body[-600:]
body=body.replace("} else if (icon_is_writable_directory(mdata->fmanager->icon_on_drop_dest)) {","} else if (info_is_writable_directory(tinfo)) {").replace("    return drop_ok;","    g_clear_object(&tfile);\n    g_clear_object(&tinfo);\n\n    return drop_ok;")
s=s[:i]+body+s[j:]
# the first answer to a drag is the right one: before, it was "no" until the pointer moved again (a quick drop was lost)
r('''            gtk_drag_get_data(icon_view, context, target, time_);
            gdk_drag_status(context, 0, time_);
            return TRUE;''','''            mdata->fmanager->drag_x = x;
            mdata->fmanager->drag_y = y;
            gtk_drag_get_data(icon_view, context, target, time_);
            return TRUE;''')
r('''    gboolean drag_data_received;
''','''    gboolean drag_data_received;
    gint drag_x, drag_y;
''')
r('''        if (mdata->fmanager->drag_dropped) {
            gboolean success = FALSE;''','''        if (!mdata->fmanager->drag_dropped) {
            GdkDragAction action = mdata->fmanager->drag_data_received
                ? select_drag_action(mdata, context, mdata->fmanager->dragged_files, time_, FALSE)
                : 0;
            handle_drag_highlight(XFDESKTOP_ICON_VIEW(icon_view), mdata->fmanager->drag_x, mdata->fmanager->drag_y, action);
            gdk_drag_status(context, action, time_);
            if (mdata->fmanager->drag_data_received) {
                // the icon view's own handler comes next and would say "no" because the slot is taken
                g_signal_stop_emission_by_name(icon_view, "drag-data-received");
            }
        }

        if (mdata->fmanager->drag_dropped) {
            gboolean success = FALSE;''')
open(f,'w').write(s)
# --- the place of a drop belongs to the file that comes into being ("Copy of X"), never to one that is already there
f='src/src/xfdesktop-file-icon-manager.c'; s=open(f).read()
r('''/* Files dropped on the desktop lie where they were let go, side by side as in
 * the window they come from. */
static void
place_dropped_files(XfdesktopIconView *icon_view, GFile *folder, GList *files, gint x, gint y) {''','''/* The name that the file manager (fileops.py) will give to SOURCE in FOLDER. NULL: no new icon, a file of that name is replaced. */
static gchar *
new_name_in(GFile *folder, GFile *source, GdkDragAction action) {
    gchar *base = g_file_get_basename(source), *name = NULL;
    GFile *parent = g_file_get_parent(source);
    gboolean same = parent != NULL && g_file_equal(parent, folder);
    gboolean second = action == GDK_ACTION_LINK || (action == GDK_ACTION_COPY && same);

    for (gint n = 0; n < 1000 && name == NULL; ++n) {
        if (!second) {
            name = g_strdup(base);
        } else if (action == GDK_ACTION_LINK) {
            name = n == 0 ? g_strdup_printf("Shortcut to %s", base) : g_strdup_printf("Shortcut (%d) to %s", n + 1, base);
        } else {
            name = n == 0 ? g_strdup_printf("Copy of %s", base) : g_strdup_printf("Copy (%d) of %s", n + 1, base);
        }
        GFile *file = g_file_get_child(folder, name);
        gboolean taken = g_file_query_exists(file, NULL);
        g_object_unref(file);
        if (taken) {
            g_clear_pointer(&name, g_free);
            if (!second) {
                break;
            }
        }
    }
    g_clear_object(&parent);
    g_free(base);
    return name;
}

/* Files dropped on the desktop lie where they were let go, side by side as in
 * the window they come from. */
static void
place_dropped_files(XfdesktopIconView *icon_view, GFile *folder, GList *files, gint x, gint y, GdkDragAction action) {''')
r('''    for (GList *l = files; l != NULL; l = l->next, ++i) {
        gchar *uri = g_file_get_uri(l->data), *base = g_file_get_basename(l->data);
''','''    for (GList *l = files; l != NULL; l = l->next) {
        gchar *base = new_name_in(folder, l->data, action);
        if (base == NULL) {
            continue;
        }
        gchar *uri = g_file_get_uri(l->data);
''')
r('''            exact[i] = TRUE;
        }
        g_object_unref(file);
        g_free(base);
        g_free(uri);
''','''            exact[i] = TRUE;
        }
        ++i;
        g_object_unref(file);
        g_free(base);
        g_free(uri);
''')
r('xfdesktop_icon_view_set_pending_places(icon_view, n, names, xs, ys, exact);','xfdesktop_icon_view_set_pending_places(icon_view, i, names, xs, ys, exact);')
r('place_dropped_files(icon_view, tfile, file_list, x, y);','place_dropped_files(icon_view, tfile, file_list, x, y, selected_action);')
r('''                        if (cur_row != -1 && cur_col != -1) {
                            GFile *pending_file = g_file_get_child(tfile, dest_basename);
''','''                        gchar *new_name = cur_row != -1 && cur_col != -1 ? new_name_in(tfile, l->data, selected_action) : NULL;
                        if (new_name != NULL) {
                            GFile *pending_file = g_file_get_child(tfile, new_name);
                            g_free(new_name);
''')
open(f,'w').write(s)
# --- mouse as in Windows: no menu on Shift+click, no window list on the middle button; an icon's menu comes when the right button is let go
f='src/src/xfdesktop-application.c'; s=open(f).read()
r('''        if(button == 3 || (button == 1 && (state & GDK_SHIFT_MASK))) {
            /* no icons''','''        if(button == 3) {
            /* no icons''')
i=s.index("        } else if(button == 2 || (button == 1 && (state & GDK_SHIFT_MASK)"); j=s.index("            return TRUE;\n        }\n",i)
s=s[:i]+s[j+len("            return TRUE;\n"):]
open(f,'w').write(s)
f='src/src/xfdesktop-icon-view.c'; s=open(f).read()
r('''                && evt->button == GDK_BUTTON_PRIMARY
                && (evt->state & GDK_SHIFT_MASK) == 0)
''','''                && evt->button == GDK_BUTTON_PRIMARY)
''')
r('''            if(evt->button == 3 || (evt->button == 1 && (evt->state & GDK_SHIFT_MASK))) {
                // Allow''','''            if(evt->button == 3) {
                // Allow''')
r('''                                                              MAX(225, delay),
''','''                                                              MAX(G_MAXINT, delay),  // only when the button is let go
''')
open(f,'w').write(s)
# --- shortcuts: Windows 2000's own arrow at the bottom left, on program shortcuts too; no lock or link emblems
f='src/src/xfdesktop-regular-file-icon.c'; s=open(f).read()
i=s.index("    /* load the unreadable emblem if necessary */"); j=s.index("    return gicon;\n}",i)
s=s[:i]+'''    if (is_shortcut(regular_icon)) {
        g_object_set_data(G_OBJECT(gicon), "paneless-shortcut", GINT_TO_POINTER(1));
    }

'''+s[j:]
r('''static GIcon *
xfdesktop_regular_file_icon_get_gicon(XfdesktopFileIcon *icon)
{''','''/* Links and .desktop files, but not the desktop's own icons: My Computer, Recycle Bin..., Internet Explorer. */
static gboolean
is_shortcut(XfdesktopRegularFileIcon *regular_icon) {
    if (g_file_info_get_attribute_boolean(regular_icon->file_info, G_FILE_ATTRIBUTE_STANDARD_IS_SYMLINK)) {
        return TRUE;
    }
    const gchar *path = g_file_peek_path(regular_icon->file);
    if (path == NULL || !g_str_has_suffix(path, ".desktop") || g_str_has_suffix(path, "/Internet Explorer.desktop")) {
        return FALSE;
    }
    GKeyFile *key = g_key_file_new();
    gchar *exec = NULL;
    if (g_key_file_load_from_file(key, path, G_KEY_FILE_NONE, NULL)) {
        exec = g_key_file_get_string(key, G_KEY_FILE_DESKTOP_GROUP, G_KEY_FILE_DESKTOP_KEY_EXEC, NULL);
    }
    gboolean own = g_strcmp0(exec, "paneless-explorer recycle") == 0 || g_strcmp0(exec, "paneless-explorer mydocs") == 0
        || g_strcmp0(exec, "paneless-explorer network") == 0 || g_strcmp0(exec, "paneless-explorer mycomputer") == 0;
    g_free(exec);
    g_key_file_unref(key);
    return !own;
}

static GIcon *
xfdesktop_regular_file_icon_get_gicon(XfdesktopFileIcon *icon)
{''')
open(f,'w').write(s)
f='src/src/xfdesktop-icon-view.c'; s=open(f).read()
r('''                    if (G_LIKELY(pix != NULL)) {
                        if (icon_view->icon_opacity_column != -1) {''','''                    if (pix != NULL && g_object_get_data(G_OBJECT(icon), "paneless-shortcut") != NULL) {
                        static GdkPixbuf *arrow = NULL;
                        if (arrow == NULL) {
                            arrow = gdk_pixbuf_new_from_file("/usr/share/paneless/overlays/link-32.png", NULL);
                        }
                        gint side = 32 * scale_factor, width = gdk_pixbuf_get_width(pix), height = gdk_pixbuf_get_height(pix);
                        if (arrow != NULL && width >= 11 * scale_factor && height >= 11 * scale_factor) {
                            GdkPixbuf *copy = gdk_pixbuf_add_alpha(pix, FALSE, 0, 0, 0);  // the theme's picture is shared
                            gint x0 = 0, y0 = MAX(height - side, 0);
                            gdk_pixbuf_composite(arrow, copy, x0, y0, MIN(side, width), MIN(side, height),
                                                 x0, height - side, scale_factor, scale_factor, GDK_INTERP_NEAREST, 255);
                            g_object_unref(pix);
                            pix = copy;
                        }
                    }

                    if (G_LIKELY(pix != NULL)) {
                        if (icon_view->icon_opacity_column != -1) {''')
open(f,'w').write(s)

# ---- the grid: 75 px in both directions from the top left corner, as in Windows 2000 (stock: MIN_MARGIN, rest spread over the rows)
f='src/src/xfdesktop-icon-view.c'; s=open(f).read()
r('''    gint new_nrows = MAX((allocation->height - MIN_MARGIN * 2) / SLOT_SIZE, 0);
    gint new_ncols = MAX((allocation->width - MIN_MARGIN * 2) / SLOT_SIZE, 0);''','''    gint new_nrows = MAX(allocation->height / SLOT_SIZE, 0);
    gint new_ncols = MAX(allocation->width / SLOT_SIZE, 0);''')
r('''        gint xrest = allocation->width - grid_params->ncols * SLOT_SIZE;
        grid_params->xspacing = new_ncols > 1 ? (xrest - MIN_MARGIN * 2) / (new_ncols - 1) : 1;
        grid_params->xmargin = (xrest - (grid_params->ncols - 1) * grid_params->xspacing) / 2;

        gint yrest = allocation->height - grid_params->nrows * SLOT_SIZE;
        grid_params->yspacing = new_nrows > 1 ? (yrest - MIN_MARGIN * 2) / (new_nrows - 1) : 1;
        grid_params->ymargin = (yrest - (grid_params->nrows - 1) * grid_params->yspacing) / 2;
''','''        grid_params->xspacing = grid_params->yspacing = 0;
        grid_params->xmargin = grid_params->ymargin = 0;
''')
open(f,'w').write(s)

r('''    item->text_extents.y = icon_view->slot_padding + ICON_SIZE + icon_view->slot_padding;''',
'''    item->text_extents.y = icon_view->slot_padding + ICON_SIZE + icon_view->slot_padding + 1;  // as measured in Windows 2000''')
# a selected icon is half its own colours, half the selection colour; an icon under the pointer does not change
r('''                gtk_style_context_get_color(style_context, GTK_STATE_FLAG_ACTIVE, &color);
                cairo_set_operator(cr, CAIRO_OPERATOR_ATOP);
                cairo_set_source_rgba(cr, color.red, color.green, color.blue, 0.4);''','''                if (!gtk_style_context_lookup_color(style_context, "theme_selected_bg_color", &color)) {
                    gdk_rgba_parse(&color, "#0a246a");
                }
                cairo_set_operator(cr, CAIRO_OPERATOR_ATOP);
                cairo_set_source_rgba(cr, color.red, color.green, color.blue, 0.5);''')
r('''    if (((flags & (GTK_CELL_RENDERER_SELECTED | GTK_CELL_RENDERER_PRELIT | GTK_CELL_RENDERER_INSENSITIVE)) != 0)) {''',
'''    if (((flags & (GTK_CELL_RENDERER_SELECTED | GTK_CELL_RENDERER_INSENSITIVE)) != 0)) {''')
r('''            if ((flags & GTK_CELL_RENDERER_PRELIT) != 0) {
                cairo_set_operator(cr, CAIRO_OPERATOR_COLOR_DODGE);
                cairo_set_source_rgb(cr, 0.2, 0.2, 0.2);
                cairo_mask_surface(cr, surface, 0, 0);
            }

''','')
open(f,'w').write(s)
