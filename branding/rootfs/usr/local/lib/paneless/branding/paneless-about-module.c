/* paneless-about-module.c - GTK3 module: every GtkAboutDialog becomes the Windows 2000
 * "About <program>" box (ShellAbout), drawn by /usr/local/bin/winver.
 *
 * Windows 2000 applications (Notepad, Explorer, Paint, ...) show the shared
 * "About Windows"-style dialog from Help > About. GTK/Xfce apps show a GtkAboutDialog
 * with Xfce/GNOME credits instead. This module overrides the "show" class handler of
 * GtkAboutDialog: instead of mapping the dialog it spawns
 *     winver --gtk-about <program-name> --icon <logo-icon-name>
 * and answers the dialog with GTK_RESPONSE_DELETE_EVENT so the app cleans up normally.
 *
 * Loaded through GTK3_MODULES (see /etc/X11/Xsession.d/62paneless-branding).
 * Set PANELESS_REAL_ABOUT=1 to get the original dialogs back for one app/session.
 *
 * Deliberately header-free (the image has gcc but not libgtk-3-dev): the few GLib/GTK
 * entry points used are declared below and resolved from the already-loaded libgtk-3.
 * Build:  gcc -shared -fPIC -O2 -Wall -o libpaneless-about.so paneless-about-module.c
 */
#include <stdlib.h>

typedef unsigned long GType;
typedef int gboolean;
typedef void *gpointer;
typedef char gchar;
typedef unsigned int guint;
typedef int gint;
typedef void (*GCallback)(void);
typedef gboolean (*GSourceFunc)(gpointer);
typedef struct _GError GError;

extern GType gtk_about_dialog_get_type(void);
extern const gchar *gtk_about_dialog_get_program_name(gpointer about);
extern const gchar *gtk_about_dialog_get_logo_icon_name(gpointer about);
extern void gtk_dialog_response(gpointer dialog, gint response_id);
extern void g_signal_override_class_handler(const gchar *signal_name, GType instance_type,
                                            GCallback class_handler);
extern void g_signal_chain_from_overridden_handler(gpointer instance, ...);
extern guint g_idle_add(GSourceFunc function, gpointer data);
extern gpointer g_object_ref(gpointer object);
extern void g_object_unref(gpointer object);
extern const gchar *g_get_prgname(void);
extern gboolean g_spawn_async(const gchar *working_directory, gchar **argv, gchar **envp,
                              int flags, gpointer child_setup, gpointer user_data,
                              gint *child_pid, GError **error);
extern void g_clear_error(GError **err);
extern gpointer g_type_class_ref(GType type);
extern void gtk_widget_realize(gpointer widget);

#define GTK_RESPONSE_DELETE_EVENT (-4)
#define G_SPAWN_SEARCH_PATH (1 << 2)

static gboolean answer_dialog(gpointer about)
{
    gtk_dialog_response(about, GTK_RESPONSE_DELETE_EVENT);
    g_object_unref(about);
    return 0; /* G_SOURCE_REMOVE */
}

static void about_show(gpointer about)
{
    const gchar *name = gtk_about_dialog_get_program_name(about);
    const gchar *icon = gtk_about_dialog_get_logo_icon_name(about);
    GError *err = NULL;
    gchar *argv[] = {
        "winver", "--gtk-about", (gchar *)(name && *name ? name : (g_get_prgname() ? g_get_prgname() : "")),
        "--icon", (gchar *)(icon ? icon : ""), NULL
    };

    if (getenv("PANELESS_REAL_ABOUT") ||
        !g_spawn_async(NULL, argv, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, &err)) {
        if (err)
            g_clear_error(&err);
        g_signal_chain_from_overridden_handler(about); /* fall back to the real dialog */
        return;
    }
    /* gtk_show_about_dialog() presents the box right after showing it and ends the program (g_assert) if it has no window: it gets one, never seen */
    gtk_widget_realize(about);
    g_idle_add(answer_dialog, g_object_ref(about));
}

/* GTK calls this when the module is loaded */
void gtk_module_init(gint *argc, gchar ***argv)
{
    (void)argc;
    (void)argv;
    if (getenv("PANELESS_REAL_ABOUT"))
        return;
    /* class_ref initialises GtkWidget/GtkWindow/GtkDialog first, which registers
     * "show"; the reference is kept for the life of the process */
    g_type_class_ref(gtk_about_dialog_get_type());
    g_signal_override_class_handler("show", gtk_about_dialog_get_type(), (GCallback)about_show);
}

/* keep GTK from unloading us (the overridden handler lives in this .so) */
const gchar *g_module_check_init(gpointer module)
{
    extern void g_module_make_resident(gpointer module);
    g_module_make_resident(module);
    return NULL;
}
