/* Windows 2000's drag picture for every GTK3 program: the dragged icons with their names, see-through, held where they were grabbed.
 *
 * GTK puts the picture into a small window of its own. Without a compositing manager (this desktop has none, on purpose) such a window is
 * a solid tile. So the window is made invisible, and its picture is mixed with what is on the screen and painted straight onto it, as
 * Windows 2000 did (UpdateLayeredWindow in software).
 *
 * Strength of the picture, from Windows 2000's shell32.dll (5.00, SP4):
 *   up to 200 x 200 pixels: 120/255 everywhere
 *   larger:                 176.78 * (1 - |dx| / mx) * (1 - |dy| / my), dx,dy = distance from the pointer, mx,my = to the farther edge
 *
 * What lies under the picture is kept in UNDER. XDamage tells when a program paints there; the pixels that are no longer ours are then
 * the new background. PANELESS_NO_DRAG=1 turns the module off for one program.
 *
 * Build: gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0 x11 xdamage) -o libpaneless-drag.so paneless-drag-module.c \
 *            $(pkg-config --libs gtk+-3.0 x11 xdamage)
 */
#include <gtk/gtk.h>
#include <gdk/gdkx.h>
#include <X11/Xutil.h>
#include <X11/extensions/Xdamage.h>
#include <string.h>
#include <stdlib.h>

typedef struct {
  GtkWidget *win;
  Display *dpy;
  Window root;
  GC gc;
  int sw, sh, scale;          /* screen in device pixels */
  int x, y, w, h;             /* the picture on the screen */
  guint32 *img;               /* premultiplied, strength applied */
  guint32 *under, *shown;     /* w x h; what is below, what we painted */
  gboolean painted, ready;    /* ready: img is made */
  int late;
  Damage damage;
  int damage_event;
  guint poll;
} Ghost;

static Ghost *G;
static Display *own;
static void (*orig_map) (GtkWidget *);
static void (*orig_unmap) (GtkWidget *);

static inline guint32
mix (guint32 bg, guint32 p)
{
  guint a = 255 - (p >> 24), r, g, b;
  if (a == 255)
    return bg & 0xffffff;
#define CH(s) ({ guint t = ((bg >> s) & 255) * a + 128; ((p >> s) & 255) + ((t + (t >> 8)) >> 8); })
  r = CH (16); g = CH (8); b = CH (0);
#undef CH
  return MIN (r, 255) << 16 | MIN (g, 255) << 8 | MIN (b, 255);
}

/* copy the part of (x,y,w,h) that is on the screen into BUF (w x h) */
static void
grab (Ghost *g, int x, int y, int w, int h, guint32 *buf)
{
  int x0 = MAX (x, 0), y0 = MAX (y, 0), x1 = MIN (x + w, g->sw), y1 = MIN (y + h, g->sh);
  if (x1 <= x0 || y1 <= y0)
    return;
  XImage *im = XGetImage (g->dpy, g->root, x0, y0, x1 - x0, y1 - y0, AllPlanes, ZPixmap);
  if (!im)
    return;
  for (int j = 0; j < y1 - y0; j++) {
    guint32 *s = (guint32 *) (im->data + j * im->bytes_per_line), *d = buf + (y0 - y + j) * w + (x0 - x);
    for (int i = 0; i < x1 - x0; i++)
      d[i] = s[i] & 0xffffff;
  }
  XDestroyImage (im);
}

static void
put (Ghost *g, int x, int y, int w, int h, guint32 *buf)
{
  XImage *im = XCreateImage (g->dpy, DefaultVisual (g->dpy, DefaultScreen (g->dpy)), DefaultDepth (g->dpy, DefaultScreen (g->dpy)),
                             ZPixmap, 0, (char *) buf, w, h, 32, w * 4);
  if (!im)
    return;
  im->byte_order = G_BYTE_ORDER == G_LITTLE_ENDIAN ? LSBFirst : MSBFirst;
  XPutImage (g->dpy, g->root, g->gc, im, 0, 0, x, y, w, h);
  im->data = NULL;
  XDestroyImage (im);
}

/* what programs painted over us since the last time is the new background; TRUE if there was any */
static gboolean
take_changes (Ghost *g)
{
  gboolean any = FALSE;
  size_t n = (size_t) g->w * g->h;
  guint32 *now = g_memdup2 (g->shown, n * 4);
  grab (g, g->x, g->y, g->w, g->h, now);
  for (size_t i = 0; i < n; i++)
    if (now[i] != g->shown[i]) {
      g->under[i] = now[i];
      any = TRUE;
    }
  g_free (now);
  return any;
}

static void
blend_all (Ghost *g)
{
  for (size_t i = 0, n = (size_t) g->w * g->h; i < n; i++)
    g->shown[i] = mix (g->under[i], g->img[i]);
}

static void
move_to (Ghost *g, int x, int y)
{
  if (g->painted && x == g->x && y == g->y)
    return;
  XGrabServer (g->dpy);
  if (!g->painted) {
    g->x = x; g->y = y;
    grab (g, x, y, g->w, g->h, g->under);
    blend_all (g);
    put (g, x, y, g->w, g->h, g->shown);
    g->painted = TRUE;
  } else {
    int ox = g->x, oy = g->y, ux = MIN (ox, x), uy = MIN (oy, y), uw = MAX (ox, x) + g->w - ux, uh = MAX (oy, y) + g->h - uy;
    take_changes (g);
    if (abs (x - ox) >= g->w || abs (y - oy) >= g->h) {
      put (g, ox, oy, g->w, g->h, g->under);
      grab (g, x, y, g->w, g->h, g->under);
      g->x = x; g->y = y;
      blend_all (g);
      put (g, x, y, g->w, g->h, g->shown);
    } else {                  /* old and new place in one go: no flicker */
      guint32 *u = g_malloc0 ((size_t) uw * uh * 4);
      grab (g, ux, uy, uw, uh, u);
      for (int j = 0; j < g->h; j++)
        memcpy (u + (oy - uy + j) * (size_t) uw + (ox - ux), g->under + (size_t) j * g->w, g->w * 4);
      g->x = x; g->y = y;
      for (int j = 0; j < g->h; j++)
        memcpy (g->under + (size_t) j * g->w, u + (y - uy + j) * (size_t) uw + (x - ux), g->w * 4);
      blend_all (g);
      for (int j = 0; j < g->h; j++)
        memcpy (u + (y - uy + j) * (size_t) uw + (x - ux), g->shown + (size_t) j * g->w, g->w * 4);
      put (g, ux, uy, uw, uh, u);
      g_free (u);
    }
  }
  XUngrabServer (g->dpy);
  XFlush (g->dpy);
}

/* did a program paint where the picture is? */
static void
refresh (Ghost *g)
{
  gboolean any = FALSE;
  while (XPending (g->dpy)) {
    XEvent e;
    XNextEvent (g->dpy, &e);
    if (g->damage && e.type == g->damage_event + XDamageNotify) {
      XDamageNotifyEvent *d = (XDamageNotifyEvent *) &e;
      any |= d->area.x < g->x + g->w && d->area.x + d->area.width > g->x && d->area.y < g->y + g->h && d->area.y + d->area.height > g->y;
    }
  }
  if (!any || !g->painted)
    return;
  XGrabServer (g->dpy);
  if (take_changes (g)) {
    blend_all (g);
    put (g, g->x, g->y, g->w, g->h, g->shown);
  }
  XUngrabServer (g->dpy);
  XFlush (g->dpy);
}

static void
ghost_end (void)
{
  Ghost *g = G;
  if (!g)
    return;
  G = NULL;
  if (g->poll)
    g_source_remove (g->poll);
  if (g->painted) {
    XGrabServer (g->dpy);
    take_changes (g);
    put (g, g->x, g->y, g->w, g->h, g->under);
    XUngrabServer (g->dpy);
  }
  if (g->damage)
    XDamageDestroy (g->dpy, g->damage);
  XFreeGC (g->dpy, g->gc);
  XSync (g->dpy, True);
  g_free (g->img); g_free (g->under); g_free (g->shown);
  g_free (g);
}

/* the strength of the picture depends on where the pointer holds it */
static void
strength (Ghost *g, double hx, double hy)
{
  double mx = MAX (MAX (hx, g->w - hx), 1), my = MAX (MAX (hy, g->h - hy), 1);
  gboolean fade = g->w > 200 * g->scale || g->h > 200 * g->scale;
  for (int j = 0; j < g->h; j++) {
    guint32 *o = g->img + (size_t) j * g->w;
    double fy = 1 - ABS (j - hy) / my;
    for (int i = 0; i < g->w; i++) {
      guint32 v = o[i], a = fade ? (guint32) CLAMP (176.78 * fy * (1 - ABS (i - hx) / mx), 0, 255) : 120;
      if (v)
#define M(q) ((((v >> q) & 255) * a + 127) / 255 << q)
        o[i] = M (24) | M (16) | M (8) | M (0);
#undef M
    }
  }
  g->ready = TRUE;
}

/* Windows 2000 shows no picture for dragged text, and none when a program gives none (GTK then uses a sheet of paper) */
static gboolean
no_picture (GtkWidget *child)
{
  if (GTK_IS_IMAGE (child) && gtk_image_get_storage_type (GTK_IMAGE (child)) == GTK_IMAGE_ICON_NAME) {
    const gchar *n = NULL;
    gtk_image_get_icon_name (GTK_IMAGE (child), &n, NULL);
    return g_strcmp0 (n, "text-x-generic") == 0;
  }
  return FALSE;
}

static gboolean text_drag;    /* set by drag-begin of a text field */

/* the picture GTK has put into its window; FALSE = none (yet) */
static gboolean
picture (Ghost *g)
{
  GtkWidget *child = gtk_bin_get_child (GTK_BIN (g->win));
  GtkRequisition rq;
  GtkAllocation al = { 0, };
  cairo_surface_t *s;
  cairo_t *cr;
  if (child) {                /* gtk_drag_set_icon_name, ..._widget */
    if (no_picture (child))
      return FALSE;
    gtk_widget_get_preferred_size (child, NULL, &rq);
    al.width = rq.width; al.height = rq.height;
    gtk_widget_size_allocate (child, &al);
  } else {                    /* gtk_drag_set_icon_surface, ..._pixbuf: a window of its own inside GTK's */
    /* laid out here: GTK does it later, and draws nothing before that */
    gtk_widget_get_preferred_size (g->win, NULL, &rq);
    al.width = rq.width; al.height = rq.height;
    gtk_widget_size_allocate (g->win, &al);
  }
  if (al.width < 2 || al.height < 2)
    return FALSE;
  g->w = al.width * g->scale; g->h = al.height * g->scale;
  s = cairo_image_surface_create (CAIRO_FORMAT_ARGB32, g->w, g->h);
  cairo_surface_set_device_scale (s, g->scale, g->scale);
  cr = cairo_create (s);
  if (child)
    gtk_widget_draw (child, cr);
  else {
    /* without a compositing manager GTK paints the theme's window colour below the picture */
    GtkCssProvider *css = gtk_css_provider_new ();
    gtk_css_provider_load_from_data (css, "* { background: none; background-color: transparent; border: none; box-shadow: none; }", -1, NULL);
    gtk_style_context_add_provider (gtk_widget_get_style_context (g->win), GTK_STYLE_PROVIDER (css), 900);
    g_object_unref (css);
    gtk_widget_draw (g->win, cr);
  }
  cairo_destroy (cr);
  cairo_surface_flush (s);
  g->img = g_malloc0 ((size_t) g->w * g->h * 4);
  g->under = g_malloc0 ((size_t) g->w * g->h * 4);
  g->shown = g_malloc0 ((size_t) g->w * g->h * 4);
  guchar *d = cairo_image_surface_get_data (s);
  int st = cairo_image_surface_get_stride (s);
  for (int j = 0; j < g->h; j++)
    memcpy (g->img + (size_t) j * g->w, d + (size_t) j * st, g->w * 4);
  cairo_surface_destroy (s);
  return TRUE;
}

/* follow GTK's (invisible) window: GDK moves it with the pointer and tells nobody. The picture goes when the button is let go, not
 * when the drop is done: a drop can take long (a question about replacing a file), and GTK would let the picture fly back */
static gboolean
follow (gpointer data)
{
  Ghost *g = G;
  Window r, c;
  int rx, ry, wx, wy, x, y;
  unsigned mask = 0;
  if (!g)
    return G_SOURCE_REMOVE;
  XQueryPointer (g->dpy, g->root, &r, &c, &rx, &ry, &wx, &wy, &mask);
  if (!(mask & (Button1Mask | Button2Mask | Button3Mask)) || !gtk_widget_get_window (g->win)) {
    g->poll = 0;
    ghost_end ();
    return G_SOURCE_REMOVE;
  }
  if (!g->img && !picture (g))
    return G_SOURCE_CONTINUE;
  gdk_window_get_origin (gtk_widget_get_window (g->win), &x, &y);       /* asks the server: GDK's own notes are not kept up to date */
  x *= g->scale; y *= g->scale;
  if (!g->ready) {            /* GTK has not put its window at the pointer yet */
    int far = 64 * g->scale;
    if ((rx < x - far || ry < y - far || rx > x + g->w + far || ry > y + g->h + far) && ++g->late < 25)
      return G_SOURCE_CONTINUE;
    strength (g, CLAMP (rx - x, 0, g->w), CLAMP (ry - y, 0, g->h));
  }
  move_to (g, x, y);
  refresh (g);
  return G_SOURCE_CONTINUE;
}

/* GTK shows its window first and fills it afterwards: here only the window goes away */
static void
ghost_begin (GtkWidget *win)
{
  GdkWindow *gw = gtk_widget_get_window (win);
  XWindowAttributes ra;
  int err;
  Ghost *g;

  ghost_end ();
  if (text_drag)
    return;
  /* a connection of our own: on GDK's, the taskbar died ("xcb_xlib_threads_sequence_lost", it mixes Xlib and XCB) */
  if (!own && !(own = XOpenDisplay (DisplayString (GDK_WINDOW_XDISPLAY (gw)))))
    return;
  g = g_new0 (Ghost, 1);
  g->win = win;
  g->scale = gtk_widget_get_scale_factor (win);
  g->dpy = own;
  g->root = DefaultRootWindow (g->dpy);
  if (DefaultDepth (g->dpy, DefaultScreen (g->dpy)) < 24 || !XGetWindowAttributes (g->dpy, g->root, &ra)) {
    g_free (g);
    return;
  }
  g->sw = ra.width; g->sh = ra.height;
  XGCValues gv = { .subwindow_mode = IncludeInferiors, .graphics_exposures = False };
  g->gc = XCreateGC (g->dpy, g->root, GCSubwindowMode | GCGraphicsExposures, &gv);
  if (XDamageQueryExtension (g->dpy, &g->damage_event, &err)) {
    int ma = 1, mi = 1;
    XDamageQueryVersion (g->dpy, &ma, &mi);
    g->damage = XDamageCreate (g->dpy, g->root, XDamageReportRawRectangles);
  }
  G = g;
  g->poll = g_timeout_add_full (GDK_PRIORITY_EVENTS + 5, 8, follow, NULL, NULL);
}

static gboolean
is_drag_window (GtkWidget *w)
{
  return GTK_IS_WINDOW (w) && gtk_window_get_window_type (GTK_WINDOW (w)) == GTK_WINDOW_POPUP &&
         gtk_window_get_type_hint (GTK_WINDOW (w)) == GDK_WINDOW_TYPE_HINT_DND;
}

static void
my_map (GtkWidget *w)
{
  gboolean ours = is_drag_window (w) && GDK_IS_X11_DISPLAY (gtk_widget_get_display (w)) &&
                  !gdk_screen_is_composited (gtk_widget_get_screen (w));
  if (ours) {                 /* never seen as a tile, not even for a moment */
    cairo_region_t *none = cairo_region_create ();
    gtk_widget_realize (w);
    gdk_window_shape_combine_region (gtk_widget_get_window (w), none, 0, 0);
    gdk_window_input_shape_combine_region (gtk_widget_get_window (w), none, 0, 0);
    cairo_region_destroy (none);
  }
  orig_map (w);
  if (ours)
    ghost_begin (w);
}

static void
my_unmap (GtkWidget *w)
{
  if (G && G->win == w)
    ghost_end ();
  orig_unmap (w);
}

/* ---- the pointer. GDK shows the plain arrow where nothing can be dropped; Windows shows the crossed circle */
static guint pointer_wait;

static gboolean
set_pointer (gpointer context)
{
  GdkDragAction a = gdk_drag_context_get_selected_action (context);
  GdkDevice *dev = gdk_drag_context_get_device (context);
  GdkDisplay *d = dev ? gdk_device_get_display (dev) : NULL;
  const char *name = a == 0 || !gdk_drag_context_get_dest_window (context) ? "no-drop" : a == GDK_ACTION_COPY ? "dnd-copy" :
                     a == GDK_ACTION_LINK ? "dnd-link" : "dnd-move";
  GdkWindow *w = NULL;
  gboolean owner = FALSE;
  pointer_wait = 0;
  /* the same grab again with another pointer, as GDK does it itself */
  G_GNUC_BEGIN_IGNORE_DEPRECATIONS
  if (d && gdk_device_grab_info_libgtk_only (d, dev, &w, &owner) && w) {
    GdkCursor *c = gdk_cursor_new_from_name (d, name);
    if (c) {
      gdk_device_grab (dev, w, GDK_OWNERSHIP_APPLICATION, owner, GDK_POINTER_MOTION_MASK | GDK_BUTTON_RELEASE_MASK, c, GDK_CURRENT_TIME);
      g_object_unref (c);
    }
  }
  G_GNUC_END_IGNORE_DEPRECATIONS
  return G_SOURCE_REMOVE;
}

static void
pointer_stop (void)
{
  if (pointer_wait)
    g_source_remove (pointer_wait);
  pointer_wait = 0;
}

static void
action_changed (GdkDragContext *context, GdkDragAction a, gpointer data)
{
  pointer_stop ();
  if (a)
    set_pointer (context);
  else                        /* every step from one window to the next says "no" for a moment: no flicker */
    pointer_wait = g_timeout_add_full (G_PRIORITY_DEFAULT, 60, set_pointer, g_object_ref (context), g_object_unref);
}

static gboolean
begin_hook (GSignalInvocationHint *h, guint n, const GValue *v, gpointer data)
{
  GObject *o = g_value_get_object (v);
  GObject *context = n > 1 ? g_value_get_object (v + 1) : NULL;
  if (GDK_IS_DRAG_CONTEXT (context) && GTK_IS_WIDGET (o) && GDK_IS_X11_DISPLAY (gtk_widget_get_display (GTK_WIDGET (o)))) {
    g_signal_connect_after (context, "action-changed", G_CALLBACK (action_changed), NULL);
    action_changed (GDK_DRAG_CONTEXT (context), 0, NULL);      /* nothing is said while it stays at "no" from the start */
  }
  text_drag = GTK_IS_ENTRY (o) || GTK_IS_TEXT_VIEW (o) || GTK_IS_LABEL (o);
  return TRUE;
}

static gboolean
end_hook (GSignalInvocationHint *h, guint n, const GValue *v, gpointer data)
{
  ghost_end ();
  pointer_stop ();
  text_drag = FALSE;
  return TRUE;
}

G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  const char *off = g_getenv ("PANELESS_NO_DRAG");
  GtkWidgetClass *c;
  if (off && *off && strcmp (off, "0") != 0)
    return;
  c = g_type_class_ref (GTK_TYPE_WINDOW);       /* kept: the class must not go away */
  if (c->map == my_map)
    return;
  orig_map = c->map; orig_unmap = c->unmap;
  c->map = my_map; c->unmap = my_unmap;
  g_signal_add_emission_hook (g_signal_lookup ("drag-begin", GTK_TYPE_WIDGET), 0, begin_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("drag-end", GTK_TYPE_WIDGET), 0, end_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("drag-failed", GTK_TYPE_WIDGET), 0, end_hook, NULL, NULL);
}

G_MODULE_EXPORT const gchar *
g_module_check_init (GModule *module)
{
  g_module_make_resident (module);
  return NULL;
}
