/* libpaneless-prompt.so - GTK3 module for gcr-prompter only (popups/): GNOME's password prompt laid out like a Windows 2000
 * password dialog. 32x32 icon at the top left, plain Tahoma 8 text that wraps, OK before Cancel at the bottom right, only
 * the close button in the caption, and never a window without a title. Nothing about the password itself is touched.
 * Loaded by ./gcr-prompter (the D-Bus service), so no other program pays for it.  Header-free like the other paneless modules:
 *   gcc -shared -fPIC -O2 -Wall -o libpaneless-prompt.so paneless-prompt-module.c
 * GTK's functions resolve from the program that loads the module. */
#include <stdlib.h>
#include <string.h>

typedef void *P;
typedef struct _GList { P data; struct _GList *next, *prev; } GList;
typedef void (*CB)(P, P);
extern unsigned long gtk_dialog_get_type(void), gtk_image_get_type(void), gtk_label_get_type(void), gtk_container_get_type(void),
    gtk_button_get_type(void), gtk_level_bar_get_type(void), gtk_progress_bar_get_type(void);
extern int g_type_check_instance_is_a(P, unsigned long);
extern const char *g_type_name_from_instance(P);
extern P g_type_class_ref(unsigned long);
extern void g_signal_override_class_handler(const char *, unsigned long, P);
extern void g_signal_chain_from_overridden_handler(P, ...);
extern unsigned long g_signal_connect_data(P, const char *, P, P, P, int);
extern P gtk_dialog_get_action_area(P), gtk_dialog_get_content_area(P), gtk_widget_get_window(P), gtk_widget_get_parent(P);
extern void gtk_container_forall(P, CB, P);
extern GList *gtk_container_get_children(P);
extern void g_list_free(GList *);
extern void gtk_box_reorder_child(P, P, int), gtk_box_set_spacing(P, int);
extern void gtk_widget_set_size_request(P, int, int);
extern void gtk_image_set_pixel_size(P, int), gtk_widget_set_valign(P, int), gtk_widget_hide(P);
extern void gtk_label_set_text(P, const char *), gtk_button_set_label(P, const char *), gtk_label_set_attributes(P, P), gtk_label_set_line_wrap(P, int), gtk_label_set_max_width_chars(P, int), gtk_label_set_xalign(P, float);
extern const char *gtk_button_get_label(P), *gtk_label_get_text(P), *gtk_window_get_title(P);
extern void gtk_window_set_title(P, const char *), gtk_window_set_resizable(P, int), gdk_window_set_functions(P, int);
extern void gtk_window_set_position(P, int);
extern P gtk_widget_get_style_context(P);
extern void gtk_style_context_add_class(P, const char *);

/* The texts come from gnome-keyring-daemon and gcr-ssh-agent, which never set a gettext domain: they are always English and no
 * message catalog can reach them. %s stands for the keyring or key name and is carried over. */
static const char *const WORDS[][2] = {
    {"Unlock Login Keyring",
     "Protected Storage"},
    {"Unlock Keyring",
     "Protected Storage"},
    {"Authentication required",
     "A program is requesting access to a protected item."},
    {"Unlock",
     "OK"},
    {"Continue",
     "OK"},
    {"New Keyring Password",
     "Protected Storage"},
    {"Change Keyring Password",
     "Protected Storage"},
    {"New Password Required",
     "Protected Storage"},
    {"Change Password",
     "Protected Storage"},
    {"New password required",
     "A program is creating a protected item."},
    {"The login keyring did not get unlocked when you logged into your computer.",
     "Your saved passwords were not opened when you logged on. Type your password to let Windows use them."},
    {"The password you use to log in to your computer no longer matches that of your login keyring.",
     "Your saved passwords are still protected by your old password. Type your old password to let Windows use them."},
    {"An application wants access to the keyring “%s”, but it is locked",
     "Type the password for \"%s\" to let the program use the passwords that are saved there."},
    {"Automatically unlock this keyring whenever I’m logged in",
     "Remember password"},
    {"Automatically unlock this certificate whenever I’m logged in",
     "Remember password"},
    {"Automatically unlock whenever I’m logged in",
     "Remember password"},
    {"The original password was incorrect",
     "The old password is incorrect. Please retype it."},
    {"The password was incorrect.",
     "The password is incorrect. Please retype your password."},
    {"Enter the old password for the “%s” keyring",
     "Type the old password for \"%s\"."},
    {"An application wants to change the password for the “%s” keyring. Enter the old password for it.",
     "A program is changing the password that protects \"%s\". Type the old password."},
    {"Choose a new password for the “%s” keyring",
     "Type a new password for \"%s\"."},
    {"An application wants to change the password for the “%s” keyring. Choose the new password you want to use for it.",
     "A program is changing the password that protects \"%s\". Type the new password you want to use."},
    {"Choose password for new keyring",
     "A program is creating a protected item."},
    {"An application wants to create a new keyring called “%s”. Choose the password you want to use for it.",
     "Type a password to protect the passwords that will be saved in \"%s\"."},
    {"Store passwords unencrypted?",
     "Do you want to save your passwords without protection?"},
    {"By choosing to use a blank password, your stored passwords will not be safely encrypted. They will be accessible by anyone with access to your files.",
     "You did not type a password. Anyone who can open your files will be able to read the passwords that are saved there."},
    {"In order to prepare “%s” for storage of certificates or keys, a password is required",
     "Type a password to protect the certificates and keys that will be saved in \"%s\"."},
    {"Unlock private key",
     "Protected Storage"},
    {"Enter password to unlock the private key",
     "A program is requesting access to your private key."},
    {"An application wants access to the private key “%s”, but it is locked",
     "Type the password for the private key \"%s\" to let the program use it."},
    {"Automatically unlock this key whenever I’m logged in",
     "Remember password"},
    {"Unlock password for: %s",
     "Password for private key: %s"},
    {"The unlock password was incorrect",
     "The password is incorrect. Please retype your password."},
    /* gpg-agent, through pinentry-gnome3; its other texts only change "passphrase" to "password" (below) */
    {"_Save in password manager",
     "Remember password"},
    {"Bad Passphrase",
     "The password is incorrect. Please retype your password."},
    {"Bad Passphrase (try %s)",
     "The password is incorrect (try %s). Please retype your password."},
    {"Please enter the passphrase to unlock the OpenPGP secret key:%s",
     "Type the password for your private key:%s"}
};

static char *reword(const char *t)
{
    unsigned i;
    for (i = 0; t && i < sizeof WORDS / sizeof *WORDS; i++) {
        const char *from = WORDS[i][0], *to = WORDS[i][1], *arg = strstr(from, "%s");
        size_t pre, post, len = strlen(t);
        char *out;
        if (!arg) {
            if (!strcmp(t, from))
                return strdup(to);
            continue;
        }
        pre = (size_t)(arg - from);
        post = strlen(arg + 2);
        if (len < pre + post || strncmp(t, from, pre) || strcmp(t + len - post, arg + 2))
            continue;
        t += pre;
        len -= pre + post;
        if (!strncmp(t, " Enter passphrase for ", 22) || !strncmp(t, "Enter passphrase for ", 21)) {   /* OpenSSH's own question */
            const char *f = strstr(t, " for ") + 5;
            len -= (size_t)(f - t);
            t = f;
            while (len && (t[len - 1] == ' ' || t[len - 1] == ':'))
                len--;
        }
        out = malloc(strlen(to) + len + 1);
        if (!out)
            return 0;
        pre = (size_t)(strstr(to, "%s") - to);
        memcpy(out, to, pre);
        memcpy(out + pre, t, len);
        strcpy(out + pre + len, to + pre + 2);
        return out;
    }
    if (t && strstr(t, "assphrase")) {
        char *out = malloc(strlen(t) + 1), *o = out;
        while (out && *t) {
            if (!strncmp(t, "assphrase", 9)) {
                memcpy(o, "assword", 7);
                o += 7;
                t += 9;
            } else
                *o++ = *t++;
        }
        if (out)
            *o = 0;
        return out;
    }
    return 0;
}

static int is(P w, unsigned long t) { return g_type_check_instance_is_a(w, t); }

static void label_changed(P w)
{
    char *n = reword(gtk_label_get_text(w));
    if (n) {
        gtk_label_set_text(w, n);
        free(n);
    }
    if (strlen(gtk_label_get_text(w)) > 30) {
        gtk_label_set_line_wrap(w, 1);
        gtk_label_set_max_width_chars(w, 52);
    }
}

static void button_changed(P w)
{
    char *n = reword(gtk_button_get_label(w));
    if (n) {
        gtk_button_set_label(w, n);
        free(n);
    }
}

static void walk(P w, P unused)
{
    (void)unused;
    if (is(w, gtk_image_get_type())) {
        gtk_image_set_pixel_size(w, 32);
        gtk_widget_set_valign(w, 1);                                  /* GTK_ALIGN_START */
    } else if (is(w, gtk_label_get_type())) {
        gtk_label_set_attributes(w, 0);                               /* no big or bold headline */
        gtk_label_set_xalign(w, 0.0f);
        if (!is(gtk_widget_get_parent(w), gtk_button_get_type())) {
            label_changed(w);
            g_signal_connect_data(w, "notify::label", (P)label_changed, 0, 0, 0);
        }
    } else if (is(w, gtk_button_get_type())) {                        /* also the "remember" check box */
        button_changed(w);
        g_signal_connect_data(w, "notify::label", (P)button_changed, 0, 0, 0);
    } else if (is(w, gtk_level_bar_get_type()) || is(w, gtk_progress_bar_get_type())) {
        gtk_widget_hide(w);                                           /* password strength meter: not a Win2K thing */
    }
    if (is(w, gtk_container_get_type()) && !is(w, gtk_button_get_type()))
        gtk_container_forall(w, (CB)walk, 0);
}

static void title(P dlg)
{
    gtk_style_context_add_class(gtk_widget_get_style_context(dlg), "paneless-no-letter-keys");   /* keys/: never answered by a plain letter */
    const char *t = gtk_window_get_title(dlg);
    char *n = reword(t);
    const char *at = t && *t == '[' ? strstr(t, "]@") : 0;             /* gpg-agent: "[1234]@COMPUTER (gpg -d file)" */
    if (at && strspn(t + 1, "0123456789") == (size_t)(at - t - 1))
        gtk_window_set_title(dlg, "Enter Password");
    else if (n || !t || !*t)
        gtk_window_set_title(dlg, n ? n : "Protected Storage");
    free(n);
}

static void dialog_show(P dlg)                                        /* before GTK measures the window */
{
    P area;
    GList *kids, *l;
    int n = 0;
    if (!strcmp(g_type_name_from_instance(dlg), "GcrPromptDialog")) {
        area = gtk_dialog_get_action_area(dlg);
        walk(gtk_dialog_get_content_area(dlg), 0);
        kids = gtk_container_get_children(area);
        for (l = kids; l; l = l->next)
            n++;
        for (l = kids; l; l = l->next) {
            gtk_widget_set_size_request(l->data, 75, 23);
            gtk_box_reorder_child(area, l->data, --n);                /* OK, Cancel */
        }
        g_list_free(kids);
        gtk_box_set_spacing(area, 6);
        title(dlg);
    }
    g_signal_chain_from_overridden_handler(dlg);
}

static void dialog_realize(P dlg)
{
    P win;
    if (!strcmp(g_type_name_from_instance(dlg), "GcrPromptDialog")) {
        gtk_window_set_position(dlg, 1);                              /* GTK_WIN_POS_CENTER */
        title(dlg);
        g_signal_connect_data(dlg, "notify::title", (P)title, 0, 0, 0);
    }
    g_signal_chain_from_overridden_handler(dlg);
    win = gtk_widget_get_window(dlg);
    if (win && !strcmp(g_type_name_from_instance(dlg), "GcrPromptDialog"))
        gdk_window_set_functions(win, (1 << 2) | (1 << 5));           /* move, close */
}

void gtk_module_init(int *argc, char ***argv)
{
    (void)argc; (void)argv;
    g_type_class_ref(gtk_dialog_get_type());
    g_signal_override_class_handler("show", gtk_dialog_get_type(), (P)dialog_show);
    g_signal_override_class_handler("realize", gtk_dialog_get_type(), (P)dialog_realize);
}

const char *g_module_check_init(P module)
{
    extern void g_module_make_resident(P);
    g_module_make_resident(module);
    return 0;
}
