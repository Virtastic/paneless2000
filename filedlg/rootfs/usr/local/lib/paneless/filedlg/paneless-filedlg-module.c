/* paneless-filedlg-module.c - GTK3 module: GtkFileChooserDialog (and GtkFileChooserNative, which
 * falls back to it outside a sandbox), GtkPrintUnixDialog and GtkPageSetupUnixDialog are shown as
 * the Windows 2000 common dialogs (Open / Save As / Browse for Folder / Print / Page Setup).
 *
 * How: the "show" class handler of the three dialog classes is overridden. Instead of mapping
 * the GTK dialog, the module runs /usr/local/lib/paneless/filedlg/paneless-filedlg (Python/GTK3)
 * asynchronously with the dialog's state (action, title, folder, name, filters, settings...),
 * reads its answer from a pipe, pushes the answer into the GTK dialog and emits "response".
 * gtk_dialog_run() and response-signal users both work: the GTK dialog simply never maps.
 * File results are returned through the dialog's GtkFileChooser interface (get_files /
 * get_current_folder are wrapped and answer from per-dialog data while a result is stored),
 * so they are exact and synchronous, without waiting for GtkFileChooserWidget to load a folder.
 *
 * Loaded through GTK3_MODULES (/etc/X11/Xsession.d/64paneless-filedlg), appended after branding's
 * libpaneless-about.so and theme-fixes' libpaneless-msgbox.so.
 * PANELESS_REAL_FILECHOOSER=1 disables it (per app or per session); so does a missing helper.
 * Header-free like the other PANELESS modules (the image has gcc, not libgtk-3-dev).
 * Build: gcc -shared -fPIC -O2 -Wall -o libpaneless-filedlg.so paneless-filedlg-module.c
 */
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>

typedef unsigned long GType;
typedef int gboolean;
typedef void *gpointer;
typedef char gchar;
typedef unsigned int guint;
typedef int gint;
typedef double gdouble;
typedef unsigned long gsize;
typedef void (*GCallback)(void);
typedef struct _GList { gpointer data; struct _GList *next, *prev; } GList;
typedef struct _GSList { gpointer data; struct _GSList *next; } GSList;
typedef struct _GString { gchar *str; gsize len; gsize allocated_len; } GString;
typedef struct _GPtrArray { gpointer *pdata; guint len; } GPtrArray;
typedef gboolean (*GSourceFunc)(gpointer);
typedef gboolean (*GUnixFDSourceFunc)(gint fd, guint condition, gpointer data);
typedef void (*GPrintSettingsFunc)(const gchar *key, const gchar *value, gpointer data);

/* glib / gobject */
extern GType g_type_from_name(const gchar *name);
extern gpointer g_type_class_ref(GType type);
extern gpointer g_type_interface_peek(gpointer klass, GType iface);
extern gboolean g_type_check_instance_is_a(gpointer instance, GType type);
extern void g_signal_override_class_handler(const gchar *signal_name, GType instance_type, GCallback h);
extern void g_signal_chain_from_overridden_handler(gpointer instance, ...);
extern gpointer g_object_get_data(gpointer object, const gchar *key);
extern void g_object_set_data_full(gpointer object, const gchar *key, gpointer data, void (*destroy)(gpointer));
extern void g_object_set_data(gpointer object, const gchar *key, gpointer data);
extern gpointer g_object_ref(gpointer object);
extern void g_object_unref(gpointer object);
extern gboolean g_spawn_async_with_pipes(const gchar *wd, gchar **argv, gchar **envp, gint flags,
                                         gpointer setup, gpointer data, gint *pid, gint *in, gint *out,
                                         gint *err, gpointer *error);
extern guint g_unix_fd_add(gint fd, guint condition, GUnixFDSourceFunc f, gpointer data);
extern guint g_timeout_add(guint ms, GSourceFunc f, gpointer data);
extern GPtrArray *g_ptr_array_new(void);
extern void g_ptr_array_add(GPtrArray *a, gpointer p);
extern gpointer *g_ptr_array_free(GPtrArray *a, gboolean free_seg);
extern GString *g_string_new(const gchar *init);
extern GString *g_string_append_len(GString *s, const gchar *v, long len);
extern gchar *g_string_free(GString *s, gboolean free_segment);
extern gchar *g_strdup(const gchar *s);
extern gchar *g_strdup_printf(const gchar *fmt, ...);
extern gchar **g_strsplit(const gchar *s, const gchar *delim, gint max);
extern void g_strfreev(gchar **v);
extern void g_free(gpointer p);
extern void g_slist_free(GSList *l);
extern GSList *g_slist_append(GSList *l, gpointer d);
extern void g_slist_free_full(GSList *l, void (*f)(gpointer));
extern gpointer g_variant_ref_sink(gpointer v);
extern gchar *g_variant_print(gpointer v, gboolean type_annotate);
extern void g_variant_unref(gpointer v);
extern gpointer g_file_new_for_uri(const gchar *uri);
extern gpointer g_file_new_for_path(const gchar *path);
extern gpointer g_file_get_parent(gpointer file);
extern gchar *g_file_get_path(gpointer file);
extern gchar *g_ascii_dtostr(gchar *buf, gint len, gdouble d);
extern gdouble g_ascii_strtod(const gchar *s, gchar **end);
extern const gchar *g_getenv(const gchar *name);
extern gboolean g_file_test(const gchar *path, gint test);

/* gtk / gdk */
extern GType gtk_file_chooser_get_type(void);
extern GType gtk_file_chooser_dialog_get_type(void);
extern GType gtk_print_unix_dialog_get_type(void);
extern GType gtk_page_setup_unix_dialog_get_type(void);
extern gint gtk_file_chooser_get_action(gpointer c);
extern gboolean gtk_file_chooser_get_select_multiple(gpointer c);
extern gboolean gtk_file_chooser_get_do_overwrite_confirmation(gpointer c);
extern gchar *gtk_file_chooser_get_current_name(gpointer c);
extern GSList *gtk_file_chooser_list_filters(gpointer c);
extern gpointer gtk_file_chooser_get_filter(gpointer c);
extern void gtk_file_chooser_set_filter(gpointer c, gpointer f);
extern gpointer gtk_file_filter_to_gvariant(gpointer f);
extern const gchar *gtk_window_get_title(gpointer w);
extern gpointer gtk_window_get_transient_for(gpointer w);
extern GList *gtk_window_list_toplevels(void);
extern gboolean gtk_window_is_active(gpointer w);
extern gboolean gtk_widget_get_visible(gpointer w);
extern gpointer gtk_widget_get_window(gpointer w);
extern gpointer gtk_dialog_get_widget_for_response(gpointer d, gint id);
extern void gtk_dialog_response(gpointer d, gint id);
extern gpointer gtk_dialog_get_content_area(gpointer d);
extern gboolean gtk_widget_get_realized(gpointer w);
extern void gtk_widget_realize(gpointer w);
extern guint g_signal_lookup(const gchar *name, GType itype);
extern GType gtk_dialog_get_type(void);
extern unsigned long g_signal_handler_find(gpointer instance, gint mask, guint signal_id, guint detail,
                                           gpointer closure, gpointer func, gpointer data);
extern void g_signal_handler_block(gpointer instance, unsigned long id);
extern void g_signal_handler_unblock(gpointer instance, unsigned long id);
extern GList *gtk_container_get_children(gpointer c);
extern void g_list_free(GList *l);
extern GType gtk_container_get_type(void);
extern void g_signal_emit_by_name(gpointer instance, const gchar *signal, ...);
extern const gchar *gtk_button_get_label(gpointer b);
extern GType gdk_x11_window_get_type(void) __attribute__((weak));
extern unsigned long gdk_x11_window_get_xid(gpointer w) __attribute__((weak));
/* print */
extern gpointer gtk_print_unix_dialog_get_settings(gpointer d);
extern void gtk_print_unix_dialog_set_settings(gpointer d, gpointer s);
extern gboolean gtk_print_unix_dialog_get_has_selection(gpointer d);
extern gint gtk_print_unix_dialog_get_current_page(gpointer d);
extern gpointer gtk_print_unix_dialog_get_selected_printer(gpointer d);
extern const gchar *gtk_printer_get_name(gpointer p);
extern void gtk_print_settings_foreach(gpointer s, GPrintSettingsFunc f, gpointer d);
extern void gtk_print_settings_set(gpointer s, const gchar *k, const gchar *v);
extern const gchar *gtk_print_settings_get(gpointer s, const gchar *k);
extern gpointer gtk_print_settings_new(void);
/* page setup */
extern gpointer gtk_page_setup_unix_dialog_get_page_setup(gpointer d);
extern void gtk_page_setup_unix_dialog_set_page_setup(gpointer d, gpointer ps);
extern gpointer gtk_page_setup_unix_dialog_get_print_settings(gpointer d);
extern void gtk_page_setup_unix_dialog_set_print_settings(gpointer d, gpointer s);
extern gpointer gtk_page_setup_new(void);
extern gpointer gtk_page_setup_get_paper_size(gpointer ps);
extern gint gtk_page_setup_get_orientation(gpointer ps);
extern gdouble gtk_page_setup_get_top_margin(gpointer ps, gint unit);
extern gdouble gtk_page_setup_get_bottom_margin(gpointer ps, gint unit);
extern gdouble gtk_page_setup_get_left_margin(gpointer ps, gint unit);
extern gdouble gtk_page_setup_get_right_margin(gpointer ps, gint unit);
extern void gtk_page_setup_set_paper_size(gpointer ps, gpointer size);
extern void gtk_page_setup_set_orientation(gpointer ps, gint o);
extern void gtk_page_setup_set_top_margin(gpointer ps, gdouble m, gint unit);
extern void gtk_page_setup_set_bottom_margin(gpointer ps, gdouble m, gint unit);
extern void gtk_page_setup_set_left_margin(gpointer ps, gdouble m, gint unit);
extern void gtk_page_setup_set_right_margin(gpointer ps, gdouble m, gint unit);
extern const gchar *gtk_paper_size_get_name(gpointer size);
extern gpointer gtk_paper_size_new(const gchar *name);
extern void gtk_paper_size_free(gpointer size);

#define HELPER "/usr/local/lib/paneless/filedlg/paneless-filedlg"
enum { RESP_NONE = -1, RESP_REJECT = -2, RESP_ACCEPT = -3, RESP_DELETE = -4, RESP_OK = -5, RESP_CANCEL = -6,
       RESP_CLOSE = -7, RESP_YES = -8, RESP_NO = -9, RESP_APPLY = -10 };
enum { ACT_OPEN, ACT_SAVE, ACT_SELECT_FOLDER, ACT_CREATE_FOLDER };
enum { UNIT_INCH = 2 };
#define G_IO_IN 1
#define G_IO_HUP 16
#define G_IO_ERR 8
#define G_FILE_TEST_IS_EXECUTABLE 8

static const char *K_RESULT = "paneless-filedlg-files";   /* GSList* of GFile (owned) */
static const char *K_FOLDER = "paneless-filedlg-folder";  /* GFile* (owned) */
static const char *K_WANTED = "paneless-filedlg-wanted";  /* GFile* (owned): the folder to start in */
static const char *K_BUSY = "paneless-filedlg-busy";

typedef enum { KIND_FILE, KIND_PRINT, KIND_PAGESETUP } Kind;
typedef struct { Kind kind; gpointer dialog; GString *buf; gint fd; } Job;

/* ---------------------------------------------------------------- GtkFileChooser iface wrap */
/* GtkFileChooserIface (gtk/gtkfilechooserprivate.h, 3.24): GTypeInterface, then
 * set_current_folder, get_current_folder, set_current_name, get_current_name, select_file,
 * unselect_file, select_all, unselect_all, get_files, ... */
typedef struct {
    GType g_type, g_instance_type;
    gint (*set_current_folder)(gpointer chooser, gpointer file, gpointer *error);
    gpointer (*get_current_folder)(gpointer chooser);
    gpointer set_current_name, get_current_name;
    gint (*select_file)(gpointer chooser, gpointer file, gpointer *error);
    gpointer unselect_file, select_all, unselect_all;
    GSList *(*get_files)(gpointer chooser);
} ChooserIface;

static gpointer (*orig_get_current_folder)(gpointer);
static GSList *(*orig_get_files)(gpointer);
static gint (*orig_set_current_folder)(gpointer, gpointer, gpointer *);
static gint (*orig_select_file)(gpointer, gpointer, gpointer *);

/* GTK looks at a folder in the background before get_current_folder answers with it: a program that sets the folder
 * and shows the dialog at once got My Documents. The wish is kept here. */
static gint wrap_set_current_folder(gpointer chooser, gpointer file, gpointer *error)
{
    if (file)
        g_object_set_data_full(chooser, K_WANTED, g_object_ref(file), g_object_unref);
    return orig_set_current_folder(chooser, file, error);
}

static gint wrap_select_file(gpointer chooser, gpointer file, gpointer *error)
{
    gpointer up = file ? g_file_get_parent(file) : NULL;
    if (up)
        g_object_set_data_full(chooser, K_WANTED, up, g_object_unref);
    return orig_select_file(chooser, file, error);
}

static GSList *wrap_get_files(gpointer chooser)
{
    GSList *res = g_object_get_data(chooser, K_RESULT), *out = NULL, *l;
    if (!res)
        return orig_get_files ? orig_get_files(chooser) : NULL;
    for (l = res; l; l = l->next)
        out = g_slist_append(out, g_object_ref(l->data));
    return out;
}

static gpointer wrap_get_current_folder(gpointer chooser)
{
    gpointer f = g_object_get_data(chooser, K_FOLDER);
    if (!f)
        return orig_get_current_folder ? orig_get_current_folder(chooser) : NULL;
    return g_object_ref(f);
}

/* GtkFileChooserDialog's own "response" handler (response_cb, connected in its instance init,
 * from the UI template) swallows accept responses unless its hidden
 * GtkFileChooserWidget agrees, which it would not: its own selection is empty. Block it while
 * the accept response is emitted. */
static gint accept_id(gpointer dialog);
static void file_accept(gpointer d)
{
    guint sig = g_signal_lookup("response", gtk_dialog_get_type());
    /* response_cb: bound from the dialog's UI template (user data = the dialog), or connected
     * with NULL data in older 3.x; either way it is the first such handler */
    unsigned long hid = g_signal_handler_find(d, 1 | 16 /* MATCH_ID | MATCH_DATA */, sig, 0, NULL, NULL, d);
    if (!hid)
        hid = g_signal_handler_find(d, 1 | 16, sig, 0, NULL, NULL, NULL);
    if (g_getenv("PANELESS_FILEDLG_DEBUG"))
        fprintf(stderr, "paneless-filedlg: accept id %d hid %lu realized %d\n", accept_id(d), hid, gtk_widget_get_realized(d));
    if (hid)
        g_signal_handler_block(d, hid);
    gtk_dialog_response(d, accept_id(d));
    if (g_getenv("PANELESS_FILEDLG_DEBUG"))
        fprintf(stderr, "paneless-filedlg: responded\n");
    if (hid)
        g_signal_handler_unblock(d, hid);
}

static void free_files(gpointer l) { g_slist_free_full((GSList *)l, g_object_unref); }

/* ---------------------------------------------------------------- helpers */
static void argv_add(GPtrArray *a, const char *s) { g_ptr_array_add(a, g_strdup(s)); }

/* A program that names no owner (Word's window without a document) means the window it is working in: without one the box
 * would have a taskbar button of its own */
static gpointer active_window(gpointer dialog)
{
    GList *l, *all = gtk_window_list_toplevels();
    gpointer found = NULL;
    for (l = all; l && !found; l = l->next)
        if (l->data != dialog && gtk_widget_get_visible(l->data) && gtk_window_is_active(l->data))
            found = l->data;
    g_list_free(all);
    return found;
}

static void add_parent(GPtrArray *a, gpointer dialog)
{
    gpointer parent = gtk_window_get_transient_for(dialog), gw;
    if (!parent)
        parent = active_window(dialog);
    if (!parent || !gdk_x11_window_get_type || !gdk_x11_window_get_xid)
        return;
    gw = gtk_widget_get_window(parent);
    if (gw && g_type_check_instance_is_a(gw, gdk_x11_window_get_type())) {
        gchar *s = g_strdup_printf("x11:%lx", gdk_x11_window_get_xid(gw));
        argv_add(a, "--parent");
        argv_add(a, s);
        g_free(s);
    }
}

static const gchar *accept_label(gpointer dialog)
{
    static const gint ids[] = { RESP_ACCEPT, RESP_OK, RESP_YES, RESP_APPLY };
    for (unsigned i = 0; i < sizeof ids / sizeof ids[0]; i++) {
        gpointer b = gtk_dialog_get_widget_for_response(dialog, ids[i]);
        if (b)
            return gtk_button_get_label(b);
    }
    return NULL;
}

static gint accept_id(gpointer dialog)
{
    static const gint ids[] = { RESP_ACCEPT, RESP_OK, RESP_YES, RESP_APPLY };
    for (unsigned i = 0; i < sizeof ids / sizeof ids[0]; i++)
        if (gtk_dialog_get_widget_for_response(dialog, ids[i]))
            return ids[i];
    return RESP_ACCEPT;
}

static gint cancel_id(gpointer dialog)
{
    static const gint ids[] = { RESP_CANCEL, RESP_CLOSE, RESP_NO, RESP_REJECT };
    for (unsigned i = 0; i < sizeof ids / sizeof ids[0]; i++)
        if (gtk_dialog_get_widget_for_response(dialog, ids[i]))
            return ids[i];
    return RESP_DELETE;
}

static void settings_to_argv(const gchar *key, const gchar *value, gpointer data)
{
    gchar *s = g_strdup_printf("%s=%s", key, value);
    argv_add((GPtrArray *)data, "--set");
    argv_add((GPtrArray *)data, s);
    g_free(s);
}

static gboolean label_is_mnemonic_free(const gchar *l) { return l && *l; }

/* strip GTK mnemonics ("_Open" -> "Open") */
static gchar *plain(const gchar *l)
{
    gchar *o = g_strdup(l), *d = o;
    for (const gchar *s = l; *s; s++) {
        if (*s == '_' && s[1] == '_') { *d++ = '_'; s++; continue; }
        if (*s == '_') continue;
        *d++ = *s;
    }
    *d = 0;
    return o;
}

/* ---------------------------------------------------------------- results */
static void apply_file_result(Job *job, gchar **lines)
{
    gpointer d = job->dialog;
    GSList *files = NULL;
    gint filter = -1;
    if (!lines[0] || strcmp(lines[0], "OK") != 0) {
        gtk_dialog_response(d, cancel_id(d));
        return;
    }
    for (gchar **l = lines + 1; *l; l++) {
        if (!strncmp(*l, "URI ", 4))
            files = g_slist_append(files, g_file_new_for_uri(*l + 4));
        else if (!strncmp(*l, "FILTER ", 7))
            filter = atoi(*l + 7);
    }
    if (!files) {
        gtk_dialog_response(d, cancel_id(d));
        return;
    }
    if (filter >= 0) {
        GSList *fl = gtk_file_chooser_list_filters(d);
        gint i = 0;
        for (GSList *x = fl; x; x = x->next, i++)
            if (i == filter)
                gtk_file_chooser_set_filter(d, x->data);
        g_slist_free(fl);
    }
    g_object_set_data_full(d, K_RESULT, files, free_files);
    if (gtk_file_chooser_get_action(d) == ACT_SELECT_FOLDER || gtk_file_chooser_get_action(d) == ACT_CREATE_FOLDER)
        g_object_set_data_full(d, K_FOLDER, g_object_ref(files->data), g_object_unref);
    else
        g_object_set_data_full(d, K_FOLDER, g_file_get_parent(files->data), g_object_unref);
    if (g_object_get_data(d, K_FOLDER))                         /* shown again, it opens where the last file was */
        g_object_set_data_full(d, K_WANTED, g_object_ref(g_object_get_data(d, K_FOLDER)), g_object_unref);
    file_accept(d);
}

typedef struct { gpointer dialog; gchar *printer; gint tries; } PrintWait;

static gboolean print_wait_cb(gpointer data)
{
    PrintWait *w = data;
    gpointer p = gtk_print_unix_dialog_get_selected_printer(w->dialog);
    if (g_getenv("PANELESS_FILEDLG_DEBUG"))
        fprintf(stderr, "paneless-filedlg: want [%s] selected [%s] try %d\n", w->printer ? w->printer : "",
                p ? gtk_printer_get_name(p) : "(none)", w->tries);
    if ((p && (!w->printer || !strcmp(gtk_printer_get_name(p), w->printer))) || ++w->tries > 100) {
        gtk_dialog_response(w->dialog, p ? RESP_OK : RESP_CANCEL);
        g_object_unref(w->dialog);
        g_free(w->printer);
        free(w);
        return 0;
    }
    return 1;
}

static void apply_print_result(Job *job, gchar **lines)
{
    gpointer d = job->dialog, s;
    gchar *printer = NULL;
    gboolean to_file = 0;
    if (!lines[0] || strcmp(lines[0], "OK") != 0) {
        gtk_dialog_response(d, RESP_CANCEL);
        return;
    }
    s = gtk_print_unix_dialog_get_settings(d);   /* new copy */
    if (!s)
        s = gtk_print_settings_new();
    for (gchar **l = lines + 1; *l; l++) {
        if (strncmp(*l, "SET ", 4))
            continue;
        gchar *kv = *l + 4, *tab = strchr(kv, '\t');
        if (!tab)
            continue;
        *tab = 0;
        if (!strcmp(kv, "paneless-print-to-file")) { to_file = 1; continue; }
        if (!strcmp(kv, "printer")) { g_free(printer); printer = g_strdup(tab + 1); }
        gtk_print_settings_set(s, kv, tab + 1);
    }
    if (to_file) {
        /* GTK's file backend printer; its name is translated, so use the environment override
         * when the session is not English */
        const gchar *fp = g_getenv("PANELESS_PRINT_TO_FILE_PRINTER");
        g_free(printer);
        printer = g_strdup(fp && *fp ? fp : "Print to File");
        gtk_print_settings_set(s, "printer", printer);
    }
    gtk_print_unix_dialog_set_settings(d, s);
    g_object_unref(s);
    PrintWait *w = calloc(1, sizeof *w);
    w->dialog = g_object_ref(d);
    w->printer = printer;
    g_timeout_add(50, print_wait_cb, w);
}

static void apply_pagesetup_result(Job *job, gchar **lines)
{
    gpointer d = job->dialog, ps, size = NULL;
    if (!lines[0] || strcmp(lines[0], "OK") != 0) {
        gtk_dialog_response(d, RESP_CANCEL);
        return;
    }
    ps = gtk_page_setup_new();
    for (gchar **l = lines + 1; *l; l++) {
        if (!strncmp(*l, "PAPER ", 6)) {
            size = gtk_paper_size_new(*l + 6);
            gtk_page_setup_set_paper_size(ps, size);
            gtk_paper_size_free(size);
        } else if (!strncmp(*l, "ORIENTATION ", 12)) {
            gtk_page_setup_set_orientation(ps, !strcmp(*l + 12, "landscape") ? 1 : 0);
        } else if (!strncmp(*l, "MARGINS ", 8)) {
            gchar **m = g_strsplit(*l + 8, ",", 4);
            if (m[0] && m[1] && m[2] && m[3]) {
                gtk_page_setup_set_top_margin(ps, g_ascii_strtod(m[0], NULL), UNIT_INCH);
                gtk_page_setup_set_bottom_margin(ps, g_ascii_strtod(m[1], NULL), UNIT_INCH);
                gtk_page_setup_set_left_margin(ps, g_ascii_strtod(m[2], NULL), UNIT_INCH);
                gtk_page_setup_set_right_margin(ps, g_ascii_strtod(m[3], NULL), UNIT_INCH);
            }
            g_strfreev(m);
        } else if (!strncmp(*l, "SET printer\t", 12)) {
            gpointer s = gtk_page_setup_unix_dialog_get_print_settings(d);
            if (!s)
                s = gtk_print_settings_new();
            gtk_print_settings_set(s, "printer", *l + 12);
            gtk_page_setup_unix_dialog_set_print_settings(d, s);
            g_object_unref(s);
        }
    }
    gtk_page_setup_unix_dialog_set_page_setup(d, ps);
    g_object_unref(ps);
    gtk_dialog_response(d, RESP_OK);
}

static gboolean job_read(gint fd, guint cond, gpointer data)
{
    Job *job = data;
    char buf[4096];
    ssize_t n = (cond & G_IO_IN) ? read(fd, buf, sizeof buf) : 0;
    if (n > 0) {
        g_string_append_len(job->buf, buf, n);
        return 1;
    }
    close(fd);
    gchar *text = g_string_free(job->buf, 0);
    if (g_getenv("PANELESS_FILEDLG_DEBUG"))
        fprintf(stderr, "paneless-filedlg: helper said [%s]\n", text);
    gchar **lines = g_strsplit(text, "\n", -1);
    g_object_set_data(job->dialog, K_BUSY, NULL);
    if (job->kind == KIND_FILE)
        apply_file_result(job, lines);
    else if (job->kind == KIND_PRINT)
        apply_print_result(job, lines);
    else
        apply_pagesetup_result(job, lines);
    g_strfreev(lines);
    g_free(text);
    g_object_unref(job->dialog);
    free(job);
    return 0;
}

static gboolean spawn_job(gpointer dialog, Kind kind, GPtrArray *a)
{
    gint out = -1;
    gchar **argv;
    g_ptr_array_add(a, NULL);
    argv = (gchar **)g_ptr_array_free(a, 0);
    gboolean ok = g_spawn_async_with_pipes(NULL, argv, NULL, 0, NULL, NULL, NULL, NULL, &out, NULL, NULL);
    g_strfreev(argv);
    if (!ok)
        return 0;
    Job *job = calloc(1, sizeof *job);
    job->kind = kind;
    job->dialog = g_object_ref(dialog);
    job->buf = g_string_new("");
    job->fd = out;
    g_object_set_data(dialog, K_BUSY, (gpointer)1);
    /* callers such as GtkFileChooserNative use the dialog's GdkWindow right after showing it
     * (startup id): give it one, without mapping it */
    gtk_widget_realize(dialog);
    g_unix_fd_add(out, G_IO_IN | G_IO_HUP | G_IO_ERR, job_read, job);
    return 1;
}

static gboolean disabled(void)
{
    const gchar *e = g_getenv("PANELESS_REAL_FILECHOOSER");
    return (e && *e && strcmp(e, "0")) || !g_file_test(HELPER, G_FILE_TEST_IS_EXECUTABLE);
}

/* ---------------------------------------------------------------- show overrides */
static void file_show(gpointer dialog)
{
    if (disabled()) {
        g_signal_chain_from_overridden_handler(dialog);
        return;
    }
    if (g_object_get_data(dialog, K_BUSY))
        return;
    g_object_set_data(dialog, K_RESULT, NULL);
    g_object_set_data(dialog, K_FOLDER, NULL);
    GPtrArray *a = g_ptr_array_new();
    gint action = gtk_file_chooser_get_action(dialog);
    argv_add(a, HELPER);
    argv_add(a, "--mode");
    argv_add(a, action == ACT_SAVE ? "save" : (action == ACT_OPEN ? "open" : "folder"));
    const gchar *t = gtk_window_get_title(dialog);
    if (t && *t) { argv_add(a, "--title"); argv_add(a, t); }
    add_parent(a, dialog);
    if (gtk_file_chooser_get_select_multiple(dialog))
        argv_add(a, "--multiple");
    if (action == ACT_SAVE && !gtk_file_chooser_get_do_overwrite_confirmation(dialog))
        argv_add(a, "--no-overwrite-confirm");
    gpointer cf = g_object_get_data(dialog, K_WANTED);
    if (cf)
        g_object_ref(cf);
    else if (orig_get_current_folder)
        cf = orig_get_current_folder(dialog);
    if (cf) {
        gchar *p = g_file_get_path(cf);
        if (p) { argv_add(a, "--folder"); argv_add(a, p); g_free(p); }
        g_object_unref(cf);
    }
    if (action == ACT_SAVE) {
        gchar *n = gtk_file_chooser_get_current_name(dialog);
        if (n && *n) { argv_add(a, "--name"); argv_add(a, n); }
        g_free(n);
    }
    GSList *fl = gtk_file_chooser_list_filters(dialog);
    gpointer cur = gtk_file_chooser_get_filter(dialog);
    gint i = 0, curi = -1;
    for (GSList *x = fl; x; x = x->next, i++) {
        gpointer v = g_variant_ref_sink(gtk_file_filter_to_gvariant(x->data));
        gchar *s = g_variant_print(v, 0);
        argv_add(a, "--filter-variant");
        argv_add(a, s);
        g_free(s);
        g_variant_unref(v);
        if (x->data == cur)
            curi = i;
    }
    g_slist_free(fl);
    if (curi >= 0) {
        gchar *s = g_strdup_printf("%d", curi);
        argv_add(a, "--current-filter");
        argv_add(a, s);
        g_free(s);
    }
    const gchar *al = accept_label(dialog);
    if (label_is_mnemonic_free(al)) {
        gchar *p = plain(al);
        argv_add(a, "--accept-label");
        argv_add(a, p);
        g_free(p);
    }
    if (!spawn_job(dialog, KIND_FILE, a))
        g_signal_chain_from_overridden_handler(dialog);
}

static void print_show(gpointer dialog)
{
    if (disabled()) {
        g_signal_chain_from_overridden_handler(dialog);
        return;
    }
    if (g_object_get_data(dialog, K_BUSY))
        return;
    GPtrArray *a = g_ptr_array_new();
    argv_add(a, HELPER);
    argv_add(a, "--mode");
    argv_add(a, "print");
    add_parent(a, dialog);
    gpointer s = gtk_print_unix_dialog_get_settings(dialog);
    if (s) {
        gtk_print_settings_foreach(s, settings_to_argv, a);
        g_object_unref(s);
    }
    if (gtk_print_unix_dialog_get_has_selection(dialog))
        argv_add(a, "--has-selection");
    gint cp = gtk_print_unix_dialog_get_current_page(dialog);
    if (cp >= 0) {
        gchar *c = g_strdup_printf("%d", cp);
        argv_add(a, "--current-page");
        argv_add(a, c);
        g_free(c);
    }
    if (!spawn_job(dialog, KIND_PRINT, a))
        g_signal_chain_from_overridden_handler(dialog);
}

static void pagesetup_show(gpointer dialog)
{
    if (disabled()) {
        g_signal_chain_from_overridden_handler(dialog);
        return;
    }
    if (g_object_get_data(dialog, K_BUSY))
        return;
    GPtrArray *a = g_ptr_array_new();
    char b1[32], b2[32], b3[32], b4[32];
    argv_add(a, HELPER);
    argv_add(a, "--mode");
    argv_add(a, "pagesetup");
    const gchar *t = gtk_window_get_title(dialog);
    if (t && *t) { argv_add(a, "--title"); argv_add(a, t); }
    add_parent(a, dialog);
    gpointer ps = gtk_page_setup_unix_dialog_get_page_setup(dialog);
    if (ps) {
        gpointer size = gtk_page_setup_get_paper_size(ps);
        if (size) { argv_add(a, "--paper"); argv_add(a, gtk_paper_size_get_name(size)); }
        argv_add(a, "--orientation");
        argv_add(a, gtk_page_setup_get_orientation(ps) == 1 ? "landscape" : "portrait");
        gchar *m = g_strdup_printf("%s,%s,%s,%s",
            g_ascii_dtostr(b1, 32, gtk_page_setup_get_top_margin(ps, UNIT_INCH)),
            g_ascii_dtostr(b2, 32, gtk_page_setup_get_bottom_margin(ps, UNIT_INCH)),
            g_ascii_dtostr(b3, 32, gtk_page_setup_get_left_margin(ps, UNIT_INCH)),
            g_ascii_dtostr(b4, 32, gtk_page_setup_get_right_margin(ps, UNIT_INCH)));
        argv_add(a, "--margins");
        argv_add(a, m);
        g_free(m);
    }
    if (!spawn_job(dialog, KIND_PAGESETUP, a))
        g_signal_chain_from_overridden_handler(dialog);
}

/* ---------------------------------------------------------------- module entry */
void gtk_module_init(gint *argc, gchar ***argv)
{
    (void)argc; (void)argv;
    const gchar *e = g_getenv("PANELESS_REAL_FILECHOOSER");
    if (e && *e && strcmp(e, "0"))
        return;
    GType fcd = gtk_file_chooser_dialog_get_type();
    gpointer klass = g_type_class_ref(fcd);
    ChooserIface *iface = g_type_interface_peek(klass, gtk_file_chooser_get_type());
    if (iface && iface->get_files && iface->get_current_folder) {
        orig_get_files = iface->get_files;
        orig_get_current_folder = iface->get_current_folder;
        iface->get_files = wrap_get_files;
        iface->get_current_folder = wrap_get_current_folder;
        if (iface->set_current_folder && iface->select_file) {
            orig_set_current_folder = iface->set_current_folder;
            orig_select_file = iface->select_file;
            iface->set_current_folder = wrap_set_current_folder;
            iface->select_file = wrap_select_file;
        }
        g_signal_override_class_handler("show", fcd, (GCallback)file_show);
    }
    g_type_class_ref(gtk_print_unix_dialog_get_type());
    g_signal_override_class_handler("show", gtk_print_unix_dialog_get_type(), (GCallback)print_show);
    g_type_class_ref(gtk_page_setup_unix_dialog_get_type());
    g_signal_override_class_handler("show", gtk_page_setup_unix_dialog_get_type(), (GCallback)pagesetup_show);
}

/* keep the module resident: GTK must not unload it while vtables point into it */
const char *g_module_check_init(gpointer module);
extern void g_module_make_resident(gpointer module);
const char *g_module_check_init(gpointer module)
{
    g_module_make_resident(module);
    return NULL;
}
