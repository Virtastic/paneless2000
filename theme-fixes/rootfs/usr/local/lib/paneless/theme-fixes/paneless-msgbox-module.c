/* paneless-msgbox-module.c - GTK3 module: every GtkMessageDialog is laid out like a
 * Windows 2000 MessageBox():
 *   - message-type icon (32x32) top-left, text left-aligned beside it, no bold/large primary text
 *   - only the Close caption button (Motif WM functions: move + close)
 *   - buttons 75x23 (logical), centred, Win2K order (OK/Yes first: GTK puts the affirmative
 *     button last, so the action area is reversed)
 * yad (the games installer/launcher dialogs) gets the same Close-only caption on every
 * top-level window: they are Win2K-style message boxes/dialogs, but not transient, so marco
 * would draw Minimize. PANELESS_DIALOG_CLOSE_ONLY=1 forces this for any other GTK3 app.
 * Loaded through GTK3_MODULES (/etc/X11/Xsession.d/63paneless-msgbox), next to branding's
 * libpaneless-about.so. PANELESS_GTK_MSGBOX=0 disables it for one app/session.
 * Header-free like branding/paneless-about-module.c (the image has gcc, not libgtk-3-dev).
 * Build: gcc -shared -fPIC -O2 -Wall -o libpaneless-msgbox.so paneless-msgbox-module.c
 */
#include <stdlib.h>
#include <string.h>

typedef unsigned long GType;
typedef int gboolean;
typedef void *gpointer;
typedef char gchar;
typedef unsigned int guint;
typedef int gint;
typedef void (*GCallback)(void);
typedef struct _GList { gpointer data; struct _GList *next, *prev; } GList;
typedef struct { int x, y, width, height; } Rect;
extern void gtk_widget_hide(gpointer w);
extern guint gtk_container_get_border_width(gpointer c);
extern void g_free(gpointer p);

extern GType gtk_message_dialog_get_type(void);
extern gpointer gtk_dialog_get_action_area(gpointer dialog);
extern gpointer gtk_message_dialog_get_message_area(gpointer dialog);
extern gpointer gtk_message_dialog_get_image(gpointer dialog);
extern void gtk_button_box_set_layout(gpointer bbox, gint layout);
extern gboolean gtk_button_box_get_child_secondary(gpointer bbox, gpointer child);
extern void gtk_box_reorder_child(gpointer box, gpointer child, gint position);
extern void gtk_box_set_spacing(gpointer box, gint spacing);
extern GList *gtk_container_get_children(gpointer container);
extern void g_list_free(GList *list);
extern guint g_list_length(GList *list);
extern void gtk_widget_set_size_request(gpointer w, gint width, gint height);
extern void gtk_widget_set_halign(gpointer w, gint align);
extern void gtk_widget_set_valign(gpointer w, gint align);
extern void gtk_widget_set_hexpand(gpointer w, gboolean e);
extern void gtk_widget_show(gpointer w);
extern gpointer gtk_widget_get_parent(gpointer w);
extern gboolean gtk_widget_get_visible(gpointer w);
extern void gtk_label_set_xalign(gpointer label, float x);
extern void gtk_label_set_justify(gpointer label, gint j);
extern void gtk_label_set_attributes(gpointer label, gpointer attrs);
extern gboolean gtk_label_get_use_markup(gpointer label);
extern GType gtk_label_get_type(void);
extern GType gtk_button_get_type(void);
extern gboolean g_type_check_instance_is_a(gpointer instance, GType type);
extern void gtk_image_set_from_icon_name(gpointer image, const gchar *name, gint size);
extern void gtk_image_set_pixel_size(gpointer image, gint size);
extern void g_object_get(gpointer object, const gchar *first, ...);
extern gpointer g_object_get_data(gpointer object, const gchar *key);
extern void g_object_set_data(gpointer object, const gchar *key, gpointer data);
extern void g_signal_override_class_handler(const gchar *signal_name, GType instance_type,
                                            GCallback class_handler);
extern void g_signal_chain_from_overridden_handler(gpointer instance, ...);
extern gpointer g_type_class_ref(GType type);
extern gpointer gtk_widget_get_window(gpointer w);
extern void gtk_widget_get_preferred_height(gpointer w, gint *min, gint *nat);
extern void gtk_widget_set_margin_start(gpointer w, gint m);
extern void gtk_widget_set_margin_end(gpointer w, gint m);
extern void gtk_widget_set_margin_top(gpointer w, gint m);
extern void gtk_widget_set_margin_bottom(gpointer w, gint m);
extern void g_object_set(gpointer object, const gchar *first, ...);
extern gpointer gtk_dialog_get_content_area(gpointer dialog);
extern void gtk_window_set_focus_visible(gpointer window, gboolean v);
extern void gtk_container_set_border_width(gpointer c, guint w);
extern void gdk_window_set_functions(gpointer window, gint functions);
extern GType gtk_window_get_type(void);
extern gint gtk_window_get_window_type(gpointer window);
extern gboolean gtk_window_get_resizable(gpointer window);
extern const gchar *g_get_prgname(void);
extern GType gtk_dialog_get_type(void);
extern gpointer gtk_widget_get_style_context(gpointer w);
extern void gtk_style_context_add_class(gpointer context, const gchar *name);
extern gpointer gtk_css_provider_new(void);
extern gboolean gtk_css_provider_load_from_data(gpointer provider, const gchar *data, long length, gpointer error);
extern gpointer gdk_screen_get_default(void);
extern void gtk_style_context_add_provider_for_screen(gpointer screen, gpointer provider, guint priority);
extern GType gtk_image_get_type(void);
extern GType gtk_container_get_type(void);
extern const gchar *gtk_label_get_label(gpointer label);
extern void gtk_label_set_markup(gpointer label, const gchar *markup);
extern const gchar *gtk_window_get_title(gpointer window);
extern void gtk_window_set_title(gpointer window, const gchar *title);

enum { ALIGN_FILL, ALIGN_START, ALIGN_END, ALIGN_CENTER };
#define BUTTONBOX_CENTER 5
#define ICON_SIZE_DIALOG 6
#define JUSTIFY_LEFT 0
#ifndef HBOX_LEFT
#define HBOX_LEFT 5
#endif
#ifndef HBOX_TOP
#define HBOX_TOP 6
#endif
#ifndef HBOX_BOTTOM
#define HBOX_BOTTOM 6
#endif
#ifndef AREA_TOP
#define AREA_TOP 1
#endif
#ifndef AREA_BOTTOM
#define AREA_BOTTOM 5
#endif
#define ICON_PX 32
#ifndef HBOX_SPACING
#define HBOX_SPACING 19
#endif

static void win2k_layout(gpointer dlg)
{
    gpointer area, msg, img;
    GList *kids, *l;
    gint type = 4, n, i;

    if (g_object_get_data(dlg, "paneless-msgbox"))
        return;
    g_object_set_data(dlg, "paneless-msgbox", (gpointer)1);

    /* buttons: centred, 75x23, reversed into Win2K order */
    area = gtk_dialog_get_action_area(dlg);
    if (area) {
        gtk_button_box_set_layout(area, BUTTONBOX_CENTER);
        gtk_box_set_spacing(area, 6);
        gtk_widget_set_halign(area, ALIGN_CENTER);
        gtk_widget_set_margin_top(area, AREA_TOP);
        gtk_widget_set_margin_bottom(area, AREA_BOTTOM);
        kids = gtk_container_get_children(area);
        n = (gint)g_list_length(kids);
        for (l = kids, i = n - 1; l; l = l->next, i--) {
            if (g_type_check_instance_is_a(l->data, gtk_button_get_type()))
                gtk_widget_set_size_request(l->data, 75, 23);
            gtk_box_reorder_child(area, l->data, i);
        }
        g_list_free(kids);
    }

    /* text: left-aligned, plain (GTK makes the primary text bold/large when there is
     * secondary text; Win2K message boxes use one plain Tahoma 8 paragraph) */
    msg = gtk_message_dialog_get_message_area(dlg);
    if (msg) {
        gtk_widget_set_halign(msg, ALIGN_START);
        gtk_widget_set_valign(msg, ALIGN_START);
        /* Win2K MessageBox metrics: icon 11px in from the client edge, text at x 65 of the window */
        {
            gpointer hbox = gtk_widget_get_parent(msg);
            if (hbox) {
                gpointer content = gtk_dialog_get_content_area(dlg);
                gtk_container_set_border_width(dlg, 0);
                if (content) { gtk_container_set_border_width(content, 0); gtk_box_set_spacing(content, 0); }
                gtk_box_set_spacing(hbox, HBOX_SPACING);
                gtk_widget_set_margin_start(hbox, HBOX_LEFT);
                gtk_widget_set_margin_end(hbox, HBOX_LEFT);
                gtk_widget_set_margin_top(hbox, HBOX_TOP);
                gtk_widget_set_margin_bottom(hbox, HBOX_BOTTOM);
            }
        }
        kids = gtk_container_get_children(msg);
        for (l = kids; l; l = l->next) {
            if (!g_type_check_instance_is_a(l->data, gtk_label_get_type()))
                continue;
            gtk_label_set_xalign(l->data, 0.0f);
            gtk_label_set_justify(l->data, JUSTIFY_LEFT);
            gtk_widget_set_halign(l->data, ALIGN_START);
            if (!gtk_label_get_use_markup(l->data))
                gtk_label_set_attributes(l->data, NULL);
        }
        g_list_free(kids);
    }

    /* icon top-left (GTK 3.24 hides the message-type image) */
    img = gtk_message_dialog_get_image(dlg);
    g_object_get(dlg, "message-type", &type, NULL);
    if (img && type == 4) {                      /* no picture asked for: GTK shows the one for "missing" */
        gint kind = 0;
        gchar *name = NULL;
        g_object_get(img, "storage-type", &kind, "icon-name", &name, NULL);
        if (kind == 0 || (name && !strcmp(name, "image-missing")))
            gtk_widget_hide(img);
        g_free(name);
    }
    if (img && type >= 0 && type <= 3) {
        static const char *names[] = { "dialog-information", "dialog-warning",
                                       "dialog-question", "dialog-error" };
        if (!gtk_widget_get_visible(img))
            gtk_image_set_from_icon_name(img, names[type], ICON_SIZE_DIALOG);
        gtk_image_set_pixel_size(img, 32);
        gtk_widget_set_margin_start(img, 0); gtk_widget_set_margin_end(img, 0);
        gtk_widget_set_margin_top(img, 0); gtk_widget_set_margin_bottom(img, 0);
        gtk_widget_set_valign(img, ALIGN_START);
        gtk_widget_set_halign(img, ALIGN_START);
        gtk_widget_show(img);
    }
}

/* one or two lines of text stand level with the middle of the icon (measured: Logon Message, refs in claudewin/) */
static void win2k_level(gpointer dlg, gint nat)
{
    gpointer msg = gtk_message_dialog_get_message_area(dlg), img = gtk_message_dialog_get_image(dlg);
    gint low;
    if (!msg)
        return;
    low = nat < ICON_PX && img && gtk_widget_get_visible(img);
    gtk_widget_set_valign(msg, low ? ALIGN_CENTER : ALIGN_START);
}

extern gpointer gtk_widget_create_pango_layout(gpointer w, const gchar *text);
extern gpointer pango_font_description_from_string(const gchar *name);
extern void pango_font_description_free(gpointer desc);
extern void pango_layout_set_font_description(gpointer layout, gpointer desc);
extern void pango_layout_get_pixel_size(gpointer layout, gint *width, gint *height);
extern void g_object_unref(gpointer object);
extern gpointer pango_layout_copy(gpointer layout);
typedef struct { gpointer layout; gint start, length; gpointer runs; guint paragraph; } Line;      /* PangoLayoutLine; bit 0: begins a paragraph */
extern gint pango_layout_get_line_count(gpointer layout);
extern gpointer pango_layout_get_line_readonly(gpointer layout, gint n);
extern void pango_layout_line_get_pixel_extents(gpointer line, void *ink, void *logical);
extern void pango_layout_set_width(gpointer layout, gint width);
extern void pango_layout_set_wrap(gpointer layout, gint wrap);
extern gpointer gtk_label_get_layout(gpointer label);
extern void gtk_label_set_line_wrap(gpointer label, gboolean wrap);
extern void gtk_label_set_line_wrap_mode(gpointer label, gint mode);
extern void gtk_label_set_width_chars(gpointer label, gint n);
extern void gtk_label_set_max_width_chars(gpointer label, gint n);
extern void gtk_widget_get_preferred_width(gpointer w, gint *min, gint *nat);
extern void gdk_monitor_get_workarea(gpointer monitor, void *rect);
extern gpointer gdk_display_get_default(void);
extern gpointer gdk_display_get_primary_monitor(gpointer display);
extern gpointer gdk_display_get_monitor(gpointer display, gint n);

/* user32's rule for message boxes: never narrower than the title and two caption buttons (18 px each); a very long title ends in "..." */
#define TITLE_MOST 760
static void title_room(gpointer dlg)
{
    const gchar *title = gtk_window_get_title(dlg);
    gpointer area = gtk_dialog_get_content_area(dlg), lay, font;
    gint w = 0, h = 0, have = 0;
    if (!title || !*title || !area || gtk_window_get_resizable(dlg) || gtk_window_get_window_type(dlg) != 0)
        return;
    lay = gtk_widget_create_pango_layout(dlg, title);
    font = pango_font_description_from_string("Tahoma Bold 8");
    pango_layout_set_font_description(lay, font);
    pango_layout_get_pixel_size(lay, &w, &h);
    pango_font_description_free(font);
    g_object_unref(lay);
    w += 2 * 18;
    g_object_get(area, "width-request", &have, NULL);
    if (w > TITLE_MOST)
        w = TITLE_MOST;
    if (w > have)
        gtk_widget_set_size_request(area, w, -1);
}

/* user32's own arithmetic (SoftModalMessageBox in the CD's user32.dll; the same as in our Wine's msgbox.c), dialog units of Tahoma 8 = 6 x 13:
 * the box may take 5/8 of the work area, a text too high for the screen 6/8 and then all of it; the text begins 47 px further right beside a picture;
 * 15 px before the text, 7 behind it; never narrower than the title and two buttons, or the push buttons and 22 px. Height = 62 + the higher of picture
 * and text. Checked against the real Logon Message (494 x 126 on a screen of 800 x 600). */
static gint user32_size(gpointer dlg)          /* returns the height of the text */
{
    gpointer msg = gtk_message_dialog_get_message_area(dlg), img = gtk_message_dialog_get_image(dlg);
    gpointer content = gtk_dialog_get_content_area(dlg), area = gtk_dialog_get_action_area(dlg), hbox, lay, mon;
    GList *kids, *l;
    Rect work = {0, 0, 1280, 772};
    gint pic, part, i, n, w = 0, h = 0, most = 0, room, high, min = 0, nat = 0;
    if (!msg || !content)
        return 0;
    pic = img && gtk_widget_get_visible(img);
    hbox = gtk_widget_get_parent(msg);
    if (hbox) {
        gtk_widget_set_margin_start(hbox, HBOX_LEFT + (pic ? 0 : 4));
        gtk_widget_set_margin_end(hbox, HBOX_LEFT - 4);
    }
    mon = gdk_display_get_primary_monitor(gdk_display_get_default());
    if (!mon)
        mon = gdk_display_get_monitor(gdk_display_get_default(), 0);
    if (mon)
        gdk_monitor_get_workarea(mon, &work);
    kids = gtk_container_get_children(msg);
    for (part = 5; ; part += part == 5 ? 1 : 2) {
        room = (work.width * part + 4) / 8 - 6 - (pic ? 47 : 0) - 22;
        most = high = 0;
        for (l = kids; l; l = l->next) {
            if (!gtk_widget_get_visible(l->data))
                continue;
            if (!g_type_check_instance_is_a(l->data, gtk_label_get_type())) {      /* a field or check box below the text */
                gtk_widget_get_preferred_height(l->data, &min, &nat);
                high += nat;
                continue;
            }
            lay = pango_layout_copy(gtk_label_get_layout(l->data));
            pango_layout_set_width(lay, room * 1024);
            pango_layout_set_wrap(lay, 2);       /* PANGO_WRAP_WORD_CHAR */
            pango_layout_get_pixel_size(lay, &w, &h);
            for (i = 0, n = pango_layout_get_line_count(lay); i + 1 < n; i++) {      /* a line broken here is as wide as with the space at its */
                Rect line = {0, 0, 0, 0};                                          /* end: 4 px in the real picture */
                if (((const Line *)pango_layout_get_line_readonly(lay, i + 1))->paragraph & 1)
                    continue;
                pango_layout_line_get_pixel_extents(pango_layout_get_line_readonly(lay, i), NULL, &line);
                if (line.width + 4 > w && line.width + 4 <= room) w = line.width + 4;
            }
            g_object_unref(lay);
            if (w > most) most = w;
            high += h;
        }
        if (part == 8 || high + 62 + 25 <= work.height)
            break;
    }
    for (l = kids; l; l = l->next)
        if (g_type_check_instance_is_a(l->data, gtk_label_get_type())) {
            gtk_label_set_line_wrap(l->data, 1);
            gtk_label_set_line_wrap_mode(l->data, 2);
            gtk_label_set_width_chars(l->data, -1);
            gtk_label_set_max_width_chars(l->data, 1);      /* the size request decides, not GTK's guess */
            gtk_widget_set_size_request(l->data, most, -1);
        }
    g_list_free(kids);
    if (area) {
        gtk_widget_get_preferred_width(area, &min, &nat);
        gtk_widget_set_size_request(content, nat - 2 * (gint)gtk_container_get_border_width(area) + 22, -1);
    }
    return high;
}

static void dialog_show(gpointer dlg)
{
    title_room(dlg);
    g_signal_chain_from_overridden_handler(dlg);
}

static void msgbox_show(gpointer dlg)
{
    const gchar *title = gtk_window_get_title(dlg);
    const gchar *prg = g_get_prgname();
    if (prg && !strcmp(prg, "xfce4-power-manager"))      /* opens by itself: a letter typed elsewhere must not answer it (keys/) */
        gtk_style_context_add_class(gtk_widget_get_style_context(dlg), "paneless-no-letter-keys");
    if (!title || !*title)                       /* e.g. xfce4-power-manager's questions: never an empty title bar */
        gtk_window_set_title(dlg, "Windows");
    win2k_layout(dlg);
    win2k_level(dlg, user32_size(dlg));
    title_room(dlg);
    g_signal_chain_from_overridden_handler(dlg);
}

/* MB_YESNO: Yes and No, no Cancel.  user32 then greys the Close button, and Esc and Alt+F4 do nothing: the question wants an answer.
 * (GTK sends "delete-event" for Esc, which programs take for No, LibreOffice's recovery question even for Yes.)  Questions about deleting and
 * replacing files are dialogs of shell32 in Windows and none of ours is a GtkMessageDialog. */
extern const gchar *gtk_button_get_label(gpointer button);
static gboolean wants_answer(gpointer dlg)        /* by the names: programs number their buttons as they like */
{
    GList *kids = gtk_container_get_children(gtk_dialog_get_action_area(dlg)), *l;
    int yes = 0, no = 0, all = 0;
    for (l = kids; l; l = l->next) {
        const gchar *t;
        if (!g_type_check_instance_is_a(l->data, gtk_button_get_type()))
            continue;
        t = gtk_button_get_label(l->data);
        all++;
        yes += t && (!strcmp(t, "_Yes") || !strcmp(t, "Yes"));
        no += t && (!strcmp(t, "_No") || !strcmp(t, "No"));
    }
    g_list_free(kids);
    return all == 2 && yes == 1 && no == 1;
}

static void msgbox_close(gpointer dlg)            /* the key binding of Esc */
{
    if (!wants_answer(dlg))
        g_signal_chain_from_overridden_handler(dlg);
}

static gboolean msgbox_event(gpointer dlg, gpointer event)
{
    gboolean ret = 0;
    if (*(int *)event == 0 && wants_answer(dlg))  /* GDK_DELETE: before GtkDialog's own handler of "delete-event" */
        return 1;
    g_signal_chain_from_overridden_handler(dlg, event, &ret);
    return ret;
}

/* Win2K message boxes have only the Close caption button (no minimize/maximize): tell the
 * window manager through the Motif WM hints, which marco honours */
static void msgbox_realize(gpointer dlg)
{
    gpointer win;
    g_signal_chain_from_overridden_handler(dlg);
    win = gtk_widget_get_window(dlg);
    if (win)
        gdk_window_set_functions(win, (1 << 2) | (1 << 5)); /* GDK_FUNC_MOVE | GDK_FUNC_CLOSE */
}

/* yad: every top-level window is a dialog -> Close only (+ resize border if resizable) */
static void dialog_window_realize(gpointer w)
{
    gpointer win;
    g_signal_chain_from_overridden_handler(w);
    if (gtk_window_get_window_type(w) != 0)          /* GTK_WINDOW_POPUP: menus, combo lists */
        return;
    win = gtk_widget_get_window(w);
    if (win)                                         /* GDK_FUNC_MOVE | GDK_FUNC_CLOSE (| RESIZE) */
        gdk_window_set_functions(win, (1 << 2) | (1 << 5) | (gtk_window_get_resizable(w) ? (1 << 1) : 0));
}

/* Win2K always draws the dotted focus rectangle (GTK only after keyboard use) */
static void msgbox_map(gpointer dlg)
{
    gpointer win = gtk_widget_get_window(dlg);
    if (win && wants_answer(dlg))                 /* here, as others set the functions after "realize"; bit 6 = greyed Close (marco 1016) */
        gdk_window_set_functions(win, (1 << 2) | (1 << 6));
    g_signal_chain_from_overridden_handler(dlg);
    gtk_window_set_focus_visible(dlg, 1);
}

/* system-config-printer, nm-applet and the VPN password window put their windows together by hand (GtkDialog + big picture + bold heading that repeats the
 * title): the same MessageBox layout for those */
static void plain_children(gpointer w)
{
    GList *kids = gtk_container_get_children(w), *l;
    for (l = kids; l; l = l->next) {
        if (g_type_check_instance_is_a(l->data, gtk_image_get_type())) {
            gchar *stock = NULL;
            g_object_get(l->data, "stock", &stock, NULL);
            if (stock && !strncmp(stock, "gtk-dialog-", 11))     /* the pixel size counts for icon names only */
                gtk_image_set_from_icon_name(l->data, stock + 4, ICON_SIZE_DIALOG);
            free(stock);
            gtk_image_set_pixel_size(l->data, 32);
            gtk_widget_set_valign(l->data, ALIGN_START);
        } else if (g_type_check_instance_is_a(l->data, gtk_label_get_type())) {
            const gchar *t = gtk_label_get_label(l->data), *rest = t ? strstr(t, "</span>\n\n") : NULL;
            if (rest && !strncmp(t, "<span", 5)) {
                char *copy = strdup(rest + 9);
                gtk_label_set_markup(l->data, copy);
                free(copy);
            }
        } else if (g_type_check_instance_is_a(l->data, gtk_container_get_type()) &&
                   !g_type_check_instance_is_a(l->data, gtk_button_get_type()))
            plain_children(l->data);
    }
    g_list_free(kids);
}

static void handmade_show(gpointer dlg)
{
    gpointer area;
    GList *kids, *l;
    gint i;
    static gpointer css;

    if (!css) {                                  /* no pink fields: an empty network key is not an error yet */
        css = gtk_css_provider_new();
        gtk_css_provider_load_from_data(css, "entry.error { background-color: @theme_base_color; color: @theme_text_color; }", -1, NULL);
        gtk_style_context_add_provider_for_screen(gdk_screen_get_default(), css, 700);
    }
    if (!g_type_check_instance_is_a(dlg, gtk_message_dialog_get_type()) && !gtk_window_get_resizable(dlg) &&
        !g_object_get_data(dlg, "paneless-msgbox")) {
        g_object_set_data(dlg, "paneless-msgbox", (gpointer)1);
        gtk_style_context_add_class(gtk_widget_get_style_context(dlg), "paneless-no-letter-keys");
        plain_children(gtk_dialog_get_content_area(dlg));
        if ((area = gtk_dialog_get_action_area(dlg))) {
            gtk_button_box_set_layout(area, BUTTONBOX_CENTER);
            gtk_box_set_spacing(area, 6);
            gtk_widget_set_halign(area, ALIGN_CENTER);
            kids = gtk_container_get_children(area);
            for (l = kids, i = (gint)g_list_length(kids) - 1; l; l = l->next, i--)
                gtk_box_reorder_child(area, l->data, i);
            g_list_free(kids);
        }
    }
    title_room(dlg);
    g_signal_chain_from_overridden_handler(dlg);
}

static void handmade_realize(gpointer dlg)
{
    gpointer win;
    g_signal_chain_from_overridden_handler(dlg);
    if (!gtk_window_get_resizable(dlg) && (win = gtk_widget_get_window(dlg)))
        gdk_window_set_functions(win, (1 << 2) | (1 << 5));
}

/* ---- Windows' own drawing details that GTK's CSS cannot do (every GTK3 program) ----
 * Focus rectangle of buttons, check boxes and radio buttons: black where x + y (inside the widget) is odd, so the corner
 * of a button's rectangle stays empty as in every real picture; 4 px inside a push button, round the
 * text of a check box. GTK's dotted outline is smoothed and comes out grey. Buttons whose theme rule has no dotted outline
 * (tool bars, combo boxes) are left alone. Style class: paneless-dots.
 * Menus: all shortcut texts of a menu start at the same left edge (GTK puts them against the right edge), 3 px further from
 * the names than GTK's. Style class: paneless-accel (3 px padding at the right).
 * Scroll bars: the arrows go grey only when there is nothing to scroll, not at either end. Style class: paneless-full. */
extern void gtk_style_context_get(gpointer context, guint state, ...);
extern guint gtk_style_context_get_state(gpointer context);
extern void gtk_style_context_remove_class(gpointer context, const gchar *name);
extern gboolean gtk_style_context_has_class(gpointer context, const gchar *name);
extern gboolean gtk_widget_has_visible_focus(gpointer w);
extern void gtk_widget_get_allocation(gpointer w, Rect *r);
extern gpointer gtk_bin_get_child(gpointer bin);
extern GType gtk_check_button_get_type(void), gtk_scrollbar_get_type(void);
extern gpointer gtk_range_get_adjustment(gpointer range);
extern double gtk_adjustment_get_upper(gpointer a), gtk_adjustment_get_lower(gpointer a), gtk_adjustment_get_page_size(gpointer a);
extern void cairo_save(gpointer cr), cairo_restore(gpointer cr), cairo_fill(gpointer cr);
extern void cairo_rectangle(gpointer cr, double x, double y, double w, double h);
extern void cairo_set_source_rgb(gpointer cr, double r, double g, double b);
extern gpointer gtk_label_get_layout(gpointer label);
extern void gtk_label_get_layout_offsets(gpointer label, gint *x, gint *y);
extern void pango_layout_get_pixel_size(gpointer layout, gint *w, gint *h);
#define BORDER_STYLE_DOTTED 5

static void dotted_rect(gpointer cr, int x, int y, int w, int h)
{
    int i;
    if (w < 2 || h < 2)
        return;
    cairo_save(cr);
    cairo_set_source_rgb(cr, 0, 0, 0);
    for (i = x; i < x + w; i++) {
        if ((i + y) & 1)
            cairo_rectangle(cr, i, y, 1, 1);
        if ((i + y + h - 1) & 1)
            cairo_rectangle(cr, i, y + h - 1, 1, 1);
    }
    for (i = y + 1; i < y + h - 1; i++) {
        if ((i + x) & 1)
            cairo_rectangle(cr, x, i, 1, 1);
        if ((i + x + w - 1) & 1)
            cairo_rectangle(cr, x + w - 1, i, 1, 1);
    }
    cairo_fill(cr);
    cairo_restore(cr);
}

static gboolean button_draw(gpointer w, gpointer cr)
{
    gboolean ret = 0, focus = gtk_widget_has_visible_focus(w);
    gpointer ctx = gtk_widget_get_style_context(w), child;
    gboolean check = g_type_check_instance_is_a(w, gtk_check_button_get_type());
    Rect a, r;
    if (focus && gtk_style_context_has_class(ctx, "w2k-dots"))      /* claudewin/ draws its own */
        focus = 0;
    if (focus && !gtk_style_context_has_class(ctx, "paneless-dots")) {
        gint style = 0;
        gtk_style_context_get(ctx, gtk_style_context_get_state(ctx), "outline-style", &style, NULL);
        if (check || style == BORDER_STYLE_DOTTED)
            gtk_style_context_add_class(ctx, "paneless-dots");
        else
            focus = 0;
    }
    g_signal_chain_from_overridden_handler(w, cr, &ret);
    if (!focus)
        return ret;
    gtk_widget_get_allocation(w, &a);
    if (!check) {
        if (a.width > 12 && a.height > 12)
            dotted_rect(cr, 4, 4, a.width - 8, a.height - 8);
    } else if ((child = gtk_bin_get_child(w)) && gtk_widget_get_visible(child)) {
        gtk_widget_get_allocation(child, &r);
        if (g_type_check_instance_is_a(child, gtk_label_get_type())) {      /* round the text, not the whole width */
            gtk_label_get_layout_offsets(child, &r.x, &r.y);
            pango_layout_get_pixel_size(gtk_label_get_layout(child), &r.width, &r.height);
            r.x--; r.y--; r.width += 2; r.height += 3;      /* 16 px for one line: room for the underlined letter (4 real pictures) */
        }
        dotted_rect(cr, r.x - a.x, r.y - a.y, r.width, r.height);
    }
    return ret;
}

extern gboolean gtk_label_get_use_underline(gpointer label), gtk_widget_is_sensitive(gpointer w), gtk_window_get_mnemonics_visible(gpointer window);
extern const gchar *gtk_label_get_label(gpointer label);
extern gpointer gtk_widget_get_toplevel(gpointer w);
extern void pango_layout_index_to_pos(gpointer layout, int index, Rect *pos);
extern int pango_layout_get_baseline(gpointer layout);

/* The underlined letter of a greyed text: GTK leaves it out, Windows draws it like the text, grey with a white shadow */
static gboolean label_draw(gpointer w, gpointer cr)
{
    gboolean ret = 0;
    if (!gtk_widget_is_sensitive(w) && gtk_label_get_use_underline(w) && !gtk_label_get_use_markup(w)) {
        gpointer top = gtk_widget_get_toplevel(w), lay;
        const gchar *t = gtk_label_get_label(w);
        int i, n = 0, x, y, k;
        for (i = 0; t && t[i]; i++, n++) {
            if (t[i] == '_' && t[++i] != '_')
                break;
        }
        if (t && t[i] && i && top && g_type_check_instance_is_a(top, gtk_window_get_type()) && gtk_window_get_mnemonics_visible(top)) {
            Rect a, p;
            lay = gtk_label_get_layout(w);
            gtk_widget_get_allocation(w, &a);
            gtk_label_get_layout_offsets(w, &x, &y);
            pango_layout_index_to_pos(lay, n, &p);
            if (p.y / 1024 == 0) {                                      /* a letter in the first line */
                x += (p.x + 512) / 1024 - a.x;
                y += (pango_layout_get_baseline(lay) + 512) / 1024 + 1 - a.y;
                cairo_save(cr);
                for (k = 1; k >= 0; k--) {
                    cairo_set_source_rgb(cr, k ? 1 : 128 / 255., k ? 1 : 128 / 255., k ? 1 : 128 / 255.);
                    cairo_rectangle(cr, x + k, y + k, (p.width + 512) / 1024, 1);
                    cairo_fill(cr);
                }
                cairo_restore(cr);
            }
        }
    }
    g_signal_chain_from_overridden_handler(w, cr, &ret);
    return ret;
}

extern GType gtk_accel_label_get_type(void), gtk_menu_get_type(void), gtk_menu_item_get_type(void), gtk_menu_shell_get_type(void), gtk_box_get_type(void);
extern guint gtk_accel_label_get_accel_width(gpointer label);
extern void gtk_widget_get_preferred_width(gpointer w, gint *min, gint *nat);
extern gpointer gtk_widget_get_ancestor(gpointer w, GType type);
extern gint gtk_widget_get_direction(gpointer w);
extern void cairo_clip(gpointer cr), cairo_translate(gpointer cr, double x, double y);

static int accel_width(gpointer w)
{
    int max = 0, n;
    GList *kids, *l;
    if (!w || !gtk_widget_get_visible(w))
        return 0;
    if (g_type_check_instance_is_a(w, gtk_accel_label_get_type()))
        return (int)gtk_accel_label_get_accel_width(w);
    if (g_type_check_instance_is_a(w, gtk_menu_item_get_type()))
        return accel_width(gtk_bin_get_child(w));
    if (!g_type_check_instance_is_a(w, gtk_box_get_type()))          /* an item with a picture: a box */
        return 0;
    kids = gtk_container_get_children(w);
    for (l = kids; l; l = l->next)
        if ((n = accel_width(l->data)) > max)
            max = n;
    g_list_free(kids);
    return max;
}

#define ACCEL_BACK 1                      /* of the class' 3 px (paneless-fixes.css): the shortcut goes back over 1, 2 stay free */
static int accel_mark(gpointer w, int set)              /* set < 0: any shortcut in here?  else: class paneless-accel on or off */
{
    int any = 0, nat;
    GList *kids, *l;
    if (!w)
        return 0;
    if (g_type_check_instance_is_a(w, gtk_accel_label_get_type())) {
        if (set > 0)
            gtk_style_context_add_class(gtk_widget_get_style_context(w), "paneless-accel");
        else if (!set)
            gtk_style_context_remove_class(gtk_widget_get_style_context(w), "paneless-accel");
        else
            gtk_widget_get_preferred_width(w, NULL, &nat);           /* GTK works the shortcut's width out here */
        return gtk_accel_label_get_accel_width(w) > 0;
    }
    if (g_type_check_instance_is_a(w, gtk_menu_item_get_type()))
        return accel_mark(gtk_bin_get_child(w), set);
    if (g_type_check_instance_is_a(w, gtk_box_get_type()) || g_type_check_instance_is_a(w, gtk_menu_shell_get_type())) {
        kids = gtk_container_get_children(w);
        for (l = kids; l; l = l->next)
            any |= accel_mark(l->data, set);
        g_list_free(kids);
    }
    return any;
}

static void menu_show(gpointer w)                       /* all names of a menu with shortcuts get the 3 px, as the widest one counts */
{
    accel_mark(w, accel_mark(w, -1));
    g_signal_chain_from_overridden_handler(w);
}

static gboolean accel_draw(gpointer w, gpointer cr)
{
    gboolean ret = 0;
    gpointer item = gtk_widget_get_ancestor(w, gtk_menu_item_get_type()), menu = item ? gtk_widget_get_parent(item) : NULL;
    int mine = (int)gtk_accel_label_get_accel_width(w), max = 0, n, gap;
    GList *kids, *l;
    Rect a;
    gap = gtk_style_context_has_class(gtk_widget_get_style_context(w), "paneless-accel") ? ACCEL_BACK : 0;
    if (mine > 0 && menu && g_type_check_instance_is_a(menu, gtk_menu_shell_get_type()) && gtk_widget_get_direction(w) != 2) {
        kids = gtk_container_get_children(menu);
        for (l = kids; l; l = l->next)
            if ((n = accel_width(l->data)) > max)
                max = n;
        g_list_free(kids);
    }
    gtk_widget_get_allocation(w, &a);
    if (max <= 0 || (max <= mine && !gap) || max >= a.width) {
        g_signal_chain_from_overridden_handler(w, cr, &ret);
        return ret;
    }
    cairo_save(cr);                                  /* the item's name */
    cairo_rectangle(cr, 0, 0, a.width - max - 2 * gap, a.height);
    cairo_clip(cr);
    g_signal_chain_from_overridden_handler(w, cr, &ret);
    cairo_restore(cr);
    cairo_save(cr);                                  /* the shortcut, moved to the left */
    cairo_rectangle(cr, a.width - max - 2 * gap, 0, max + 2 * gap, a.height);
    cairo_clip(cr);
    cairo_translate(cr, mine - max + gap, 0);
    g_signal_chain_from_overridden_handler(w, cr, &ret);
    cairo_restore(cr);
    return ret;
}

static gboolean scrollbar_draw(gpointer w, gpointer cr)
{
    gboolean ret = 0;
    gpointer adj = gtk_range_get_adjustment(w), ctx = gtk_widget_get_style_context(w);
    gboolean full = adj && gtk_adjustment_get_upper(adj) - gtk_adjustment_get_lower(adj) <= gtk_adjustment_get_page_size(adj);
    if (full != gtk_style_context_has_class(ctx, "paneless-full")) {
        if (full)
            gtk_style_context_add_class(ctx, "paneless-full");
        else
            gtk_style_context_remove_class(ctx, "paneless-full");
    }
    g_signal_chain_from_overridden_handler(w, cr, &ret);
    return ret;
}

/* ---- the Start button (xfce4-panel only) ----
 * Windows opens the Start menu when the mouse button goes DOWN, and the Start button stays down until the menu closes. The
 * panel's launcher starts a helper when the button comes UP again, so ours went down, up and down once more. Here the press
 * itself asks the resident Start menu over D-Bus; class "paneless-down" keeps the button down until the menu's own picture of
 * the pressed button (paneless-startmenu, PressedStartButton) lies on top.
 * Signal "event", because the launcher starts its item on every release over it, also when the press was not its own: a second
 * click closed the menu (GTK, on the press) and the release opened it again. */
typedef struct { int type; gpointer window; signed char send_event; unsigned int time; double x, y; double *axes;
                 unsigned int state; unsigned int button; } PressEvent;             /* = GdkEventButton */
extern const gchar *gtk_widget_get_name(gpointer w);
extern void gtk_widget_queue_draw(gpointer w);
extern gpointer gdk_event_get_seat(gpointer event);
extern void gdk_seat_ungrab(gpointer seat);
extern guint g_timeout_add(guint ms, gboolean (*f)(gpointer), gpointer data);
extern gboolean g_source_remove(guint id);
extern gpointer g_object_ref(gpointer o);
extern void g_object_unref(gpointer o);
extern gpointer g_bus_get_sync(int type, gpointer cancellable, gpointer *error);
extern gpointer g_variant_new_parsed(const gchar *format, ...);
extern void g_variant_unref(gpointer v);
extern void g_error_free(gpointer e);
extern void g_dbus_connection_call(gpointer c, const gchar *name, const gchar *path, const gchar *iface, const gchar *method,
                                   gpointer params, gpointer reply, int flags, int timeout, gpointer cancellable,
                                   void (*done)(gpointer, gpointer, gpointer), gpointer data);
extern gpointer g_dbus_connection_call_finish(gpointer c, gpointer res, gpointer *error);
extern gboolean g_spawn_command_line_async(const gchar *cmd, gpointer *error);
static guint start_timer;

static gboolean start_up(gpointer button)
{
    start_timer = 0;
    gtk_style_context_remove_class(gtk_widget_get_style_context(button), "paneless-down");
    return 0;
}

static void start_asked(gpointer bus, gpointer res, gpointer button)
{
    gpointer err = NULL, r = g_dbus_connection_call_finish(bus, res, &err);
    if (r)
        g_variant_unref(r);
    else {                                     /* the Start menu is not running: start it */
        if (err)
            g_error_free(err);
        g_spawn_command_line_async("paneless-startmenu --toggle", NULL);
    }
    if (start_timer)
        g_source_remove(start_timer);
    start_timer = g_timeout_add(r ? 200 : 1500, start_up, button);
    g_object_unref(button);
}

static gboolean button_event(gpointer w, gpointer event)
{
    PressEvent *ev = event;
    gboolean ret = 0;
    gpointer p, bus;
    if (ev->type >= 4 && ev->type <= 7 && ev->button == 1 && !(ev->state & (4 | 8)))    /* press, double, triple, release; no Ctrl or Alt */
        for (p = w; p; p = gtk_widget_get_parent(p)) {
            if (strcmp(gtk_widget_get_name(p), "launcher-5"))
                continue;
            if (ev->type != 4)                                                      /* only the press counts */
                return 1;
            if (!(bus = g_bus_get_sync(2, NULL, NULL)))                             /* G_BUS_TYPE_SESSION, already open */
                break;
            gtk_style_context_add_class(gtk_widget_get_style_context(w), "paneless-down");
            gtk_widget_queue_draw(w);
            gdk_seat_ungrab(gdk_event_get_seat(event));                             /* the menu needs the pointer now */
            g_dbus_connection_call(bus, "org.paneless.StartMenu", "/org/paneless/StartMenu", "org.gtk.Actions", "Activate",
                                   g_variant_new_parsed("('press', @av [], @a{sv} {})"), NULL, 1 /* NO_AUTO_START */, 3000, NULL,
                                   start_asked, g_object_ref(w));
            g_object_unref(bus);
            return 1;
        }
    g_signal_chain_from_overridden_handler(w, event, &ret);
    return ret;
}

void gtk_module_init(gint *argc, gchar ***argv)
{
    const char *e = getenv("PANELESS_GTK_MSGBOX");
    (void)argc; (void)argv;
    if (e && !strcmp(e, "0"))
        return;
    g_type_class_ref(gtk_message_dialog_get_type());
    g_signal_override_class_handler("show", gtk_message_dialog_get_type(), (GCallback)msgbox_show);
    g_signal_override_class_handler("map", gtk_message_dialog_get_type(), (GCallback)msgbox_map);
    g_signal_override_class_handler("realize", gtk_message_dialog_get_type(), (GCallback)msgbox_realize);
    g_signal_override_class_handler("close", gtk_message_dialog_get_type(), (GCallback)msgbox_close);
    g_signal_override_class_handler("event", gtk_message_dialog_get_type(), (GCallback)msgbox_event);
    g_type_class_ref(gtk_check_button_get_type());
    g_type_class_ref(gtk_scrollbar_get_type());
    g_type_class_ref(gtk_accel_label_get_type());
    g_signal_override_class_handler("draw", gtk_button_get_type(), (GCallback)button_draw);
    g_signal_override_class_handler("draw", gtk_scrollbar_get_type(), (GCallback)scrollbar_draw);
    g_signal_override_class_handler("draw", gtk_label_get_type(), (GCallback)label_draw);
    g_signal_override_class_handler("draw", gtk_accel_label_get_type(), (GCallback)accel_draw);
    g_type_class_ref(gtk_menu_get_type());
    g_signal_override_class_handler("show", gtk_menu_get_type(), (GCallback)menu_show);
    {
        const char *prg = g_get_prgname(), *all = getenv("PANELESS_DIALOG_CLOSE_ONLY");
        if (prg && !strcmp(prg, "xfce4-panel"))
            g_signal_override_class_handler("event", gtk_button_get_type(), (GCallback)button_event);
        if (prg && (!strncmp(prg, "scp-dbus-service", 16) || !strncmp(prg, "system-config-printer", 21) ||
                    !strcmp(prg, "nm-applet") || !strcmp(prg, "nm-pptp-auth-dialog"))) {
            g_type_class_ref(gtk_dialog_get_type());
            g_signal_override_class_handler("show", gtk_dialog_get_type(), (GCallback)handmade_show);
            g_signal_override_class_handler("realize", gtk_dialog_get_type(), (GCallback)handmade_realize);
        } else {
            g_type_class_ref(gtk_dialog_get_type());
            g_signal_override_class_handler("show", gtk_dialog_get_type(), (GCallback)dialog_show);
        }
        if ((prg && !strcmp(prg, "yad")) || (all && !strcmp(all, "1"))) {
            g_type_class_ref(gtk_window_get_type());
            g_signal_override_class_handler("realize", gtk_window_get_type(), (GCallback)dialog_window_realize);
        }
    }
}

const gchar *g_module_check_init(gpointer module)
{
    extern void g_module_make_resident(gpointer module);
    g_module_make_resident(module);
    return NULL;
}
