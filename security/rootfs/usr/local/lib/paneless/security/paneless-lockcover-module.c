/* libpaneless-lockcover.so: the colour of light-locker's cover window.
 *
 * light-locker covers the screen of a locked session with a full-screen window of its own ("GSWindow": black, later a padlock and "This session
 * is locked"). It is seen for the seconds until the logon screen is there: after standby, after hibernation, when the logon screen had to be
 * started anew, and once more for a moment after unlocking. This GTK module, loaded into light-locker only (/usr/local/bin/light-locker), paints
 * it in the blue that the logon screen and the X server before it have, so that "Computer Locked" is the first thing that appears.
 *
 * Why not "Computer Locked" already here: this window ignores Ctrl+Alt+Del, and its last picture is seen again for an instant when the session
 * has been unlocked (the X server keeps the pixels of the time before it was switched away).
 *
 * It changes the paint and nothing else. When to lock, the window itself, the keyboard and mouse grab, the switch to the logon screen and the
 * unlocking stay light-locker's and LightDM's. If the window is not built as expected (another version), light-locker's own page stays.
 *
 * tools/build.sh builds it. */
#include <gtk/gtk.h>
#include <string.h>

static gboolean draw(GtkWidget *w, cairo_t *cr, gpointer data)
{
    cairo_set_source_rgb(cr, 58 / 255., 110 / 255., 165 / 255.);          /* #3A6EA5, as w2k.DESKTOP */
    cairo_paint(cr);
    return TRUE;
}

static gboolean shown(GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
    GtkWidget *w = g_value_get_object(&v[0]), *area;

    if (strcmp(G_OBJECT_TYPE_NAME(w), "GSWindow") || !GTK_IS_BIN(w) || g_object_get_data(G_OBJECT(w), "paneless-lockcover"))
        return TRUE;
    area = gtk_bin_get_child(GTK_BIN(w));
    if (!area || !GTK_IS_DRAWING_AREA(area))
        return TRUE;
    g_object_set_data(G_OBJECT(w), "paneless-lockcover", w);
    g_signal_handlers_block_matched(area, G_SIGNAL_MATCH_ID, g_signal_lookup("draw", GTK_TYPE_WIDGET), 0, NULL, NULL, NULL);
    g_signal_connect(area, "draw", G_CALLBACK(draw), NULL);
    return TRUE;                              /* stay: light-locker makes its windows anew for every lock */
}

__attribute__((visibility("default"))) int gtk_module_init(int *argc, char ***argv)
{
    static gboolean done;

    if (done || g_strcmp0(g_get_prgname(), "light-locker"))
        return 0;
    done = TRUE;
    g_type_class_ref(GTK_TYPE_WIDGET);
    g_signal_add_emission_hook(g_signal_lookup("show", GTK_TYPE_WIDGET), 0, shown, NULL, NULL);
    return 0;
}
