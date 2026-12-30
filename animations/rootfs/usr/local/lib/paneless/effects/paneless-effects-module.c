/* Paneless 2000: the Windows 2000 menu, tooltip and drop-down list animations for every GTK3 program, without a compositor.
 *
 * What Windows 2000 does (win32k.sys and user32.dll on the CD, default UserPreferencesMask 9E 3E 00 80):
 *   menus            fade in, 175 ms; with "Scroll effect" they slide open instead
 *   chosen menu item stays alone on the screen and fades out, 350 ms (selection fade)
 *   tooltips         fade in, 135 ms ("Scroll effect": slide)
 *   drop-down lists  slide open, 165 ms, downwards or upwards
 * A fade begins at 40/255 of its way (alpha 40 for fade-in, 215 for fade-out), so it lasts 84 % of these times on the screen.
 *
 * Fade in and slide: the background below the pop-up is copied (inside the X server) just before the window appears, the
 * window appears without a background of its own (no flash), and its own draw blends the copy over the finished content.
 * Everything is drawn by GTK as usual, so a highlight that moves during the fade is right in every frame. The first
 * click or key ends it at once. Selection fade: a small window of its own with the picture of the item, drawn by a
 * short-lived thread with its own X connection, so it runs evenly while the program is busy with the command.
 * That thread uses Xlib and XRender only, never cairo or GDK: see select_begin.
 *
 * Tooltips also get their Windows 2000 lifetime: gone after ten double-click times (5 s; every movement on the same tool
 * starts them anew) or with a click, and not back before the pointer has left the tool.
 *
 * Costs nothing while nothing moves: no timer, no thread, no copy is kept without an open menu.
 * Switch: ~/.config/paneless/menu-effect holds fade, scroll or none (Display Properties > Effects); no file = fade.
 * Word, Excel and PowerPoint have a choice of their own for menus, as Office 2000 has (Tools > Customize > Options > Menu animations):
 * ~/.config/paneless/office.ini, [menus] animation = none, random, unfold (from the corner) or slide (from the edge); no file = none.
 * PANELESS_NO_EFFECTS=1 turns the module off for one program.
 * Build: gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-effects.so paneless-effects-module.c \
 *            $(pkg-config --libs gtk+-3.0) -lX11 -lXext -lXrender -lpthread
 */
#include <gtk/gtk.h>
#include <gdk/gdkx.h>
#include <cairo-xlib.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/shape.h>
#include <X11/extensions/Xrender.h>
#include <pthread.h>
#include <signal.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <sys/stat.h>

#define MENU_MS    175.
#define TOOLTIP_MS 135.
#define SLIDE_MS   165.               /* every slide: lists, and menus and tooltips with "Scroll effect" */
#define SELECT_MS  350.
#define FADE_BEGIN (40. / 255.)         /* StartFade begins here, not at 0 */
#define KEY "paneless-effect"

enum { NONE = 0, MENU, TOOLTIP, COMBO };
enum { OFF = 0, FADE, SCROLL, SLIDE };   /* SCROLL: from the corner; SLIDE: straight down */

typedef struct {
  int kind, effect;                     /* effect: OFF once it is over */
  int x, y, w, h;                       /* place of the window when the copy was made */
  gboolean up, left;                    /* slide: opens upwards / to the left */
  cairo_surface_t *bg;                  /* what was below the window (a pixmap in the X server) */
  gint64 start;                         /* 0 until the first frame is drawn */
  double ms;
  guint tick;
} Effect;

static void (*orig_map) (GtkWidget *);
static void (*orig_unmap) (GtkWidget *);
static gboolean (*orig_draw) (GtkWidget *, cairo_t *);

static GSList *running;                 /* windows with an animation right now */
static gint64 menu_gone, tip_gone;      /* when the last one of its kind disappeared */
static struct { cairo_surface_t *bg; int x, y, w, h; guint drop; } left;     /* what was below the menu that just closed */
static GtkWidget *tip_tool;             /* the last widget asked for a tooltip */
static GtkWidget *tip_clicked;          /* clicked with its tooltip: no tooltip until the pointer has left it */
static GtkWidget *tip_win;              /* the tooltip on the screen */
static gint64 tip_until;
static guint tip_timer;
static gulong hook_leave, hook_enter;
static double tip_x, tip_y;              /* where the pointer was at that click */
static GtkWidget *chosen;               /* the item the current click or key chooses */
static gint64 chosen_at;

/* ---- setting ---------------------------------------------------------------------------------------------------- */
static int
effect_setting (void)
{
  static char *path;
  static struct timespec seen;
  static int value = FADE;
  struct stat st;
  char *s = NULL;

  if (!path)
    path = g_build_filename (g_get_user_config_dir (), "paneless", "menu-effect", NULL);
  if (stat (path, &st) != 0)
    return FADE;
  if (st.st_mtim.tv_sec == seen.tv_sec && st.st_mtim.tv_nsec == seen.tv_nsec)
    return value;
  seen = st.st_mtim;
  value = FADE;
  if (g_file_get_contents (path, &s, NULL, NULL))
    {
      g_strstrip (s);
      value = !strcmp (s, "none") ? OFF : !strcmp (s, "scroll") ? SCROLL : FADE;
      g_free (s);
    }
  return value;
}

static gboolean
in_office (void)
{
  static int is = -1;
  char exe[512];
  ssize_t n;

  if (is < 0)
    {
      n = readlink ("/proc/self/exe", exe, sizeof exe - 1);
      exe[MAX (n, 0)] = 0;
      is = g_str_has_suffix (exe, "/soffice.bin");
    }
  return is;
}

static int
office_setting (void)                   /* the menus of Word, Excel and PowerPoint; read each time: a few bytes, at a click */
{
  static char *path;
  GKeyFile *f = g_key_file_new ();
  char *s;
  int v = OFF;

  if (!path)
    path = g_build_filename (g_get_user_config_dir (), "paneless", "office.ini", NULL);
  if (g_key_file_load_from_file (f, path, G_KEY_FILE_NONE, NULL) && (s = g_key_file_get_string (f, "menus", "animation", NULL)))
    {
      v = !strcmp (s, "unfold") ? SCROLL : !strcmp (s, "slide") ? SLIDE : !strcmp (s, "random") ? (g_random_boolean () ? SCROLL : SLIDE) : OFF;
      g_free (s);
    }
  g_key_file_free (f);
  return v;
}

static int
kind_of (GtkWidget *win)
{
  GtkWidget *child;
  const char *name;

  if (gtk_window_get_window_type (GTK_WINDOW (win)) != GTK_WINDOW_POPUP)
    return NONE;
  child = gtk_bin_get_child (GTK_BIN (win));
  if (GTK_IS_MENU (child))
    return MENU;
  if (gtk_window_get_type_hint (GTK_WINDOW (win)) == GDK_WINDOW_TYPE_HINT_TOOLTIP && child)
    return TOOLTIP;
  name = gtk_widget_get_name (win);
  if (name && !strcmp (name, "gtk-combobox-popup-window"))
    return COMBO;
  return NONE;
}

/* ---- fade in and slide ------------------------------------------------------------------------------------------ */
static void
effect_free (gpointer p)
{
  Effect *e = p;

  if (e->bg)
    cairo_surface_destroy (e->bg);
  g_free (e);
}

static void
effect_end (GtkWidget *win, Effect *e)
{
  if (e->effect == OFF)
    return;
  e->effect = OFF;
  if (e->tick)
    gtk_widget_remove_tick_callback (win, e->tick);
  e->tick = 0;
  if (e->kind != MENU && e->bg)         /* a menu keeps it for the selection fade */
    {
      cairo_surface_destroy (e->bg);
      e->bg = NULL;
    }
  running = g_slist_remove (running, win);
  if (gtk_widget_get_mapped (win))
    gtk_widget_queue_draw (win);
}

/* a click or key: everything is there at once */
static gboolean
input_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  while (running)
    {
      GtkWidget *win = running->data;
      effect_end (win, g_object_get_data (G_OBJECT (win), KEY));
    }
  return TRUE;
}

static double
progress (Effect *e)
{
  if (!e->start)
    return 0;
  return (g_get_monotonic_time () - e->start) / (e->ms * 1000.);
}

static gboolean
on_tick (GtkWidget *win, GdkFrameClock *clock, gpointer data)
{
  Effect *e = data;

  if (progress (e) >= 1)
    {
      e->tick = 0;                      /* returning G_SOURCE_REMOVE drops it */
      effect_end (win, e);
      return G_SOURCE_REMOVE;
    }
  gtk_widget_queue_draw (win);
  return G_SOURCE_CONTINUE;
}

static gboolean
my_draw (GtkWidget *win, cairo_t *cr)
{
  Effect *e = g_object_get_data (G_OBJECT (win), KEY);
  gboolean r;
  double t;

  if (!e || e->effect == OFF || !e->bg)
    return orig_draw (win, cr);
  if (gtk_widget_get_allocated_width (win) != e->w || gtk_widget_get_allocated_height (win) != e->h)
    {                                   /* it changed its size: the copy no longer fits */
      e->effect = FADE;
      e->start = 1;                     /* over at the next tick */
      return orig_draw (win, cr);
    }
  if (!e->start)
    e->start = g_get_monotonic_time () - (e->effect == FADE ? (gint64) (FADE_BEGIN * e->ms * 1000) : 0);
  t = CLAMP (progress (e), 0, 1);

  if (e->effect == FADE)
    {
      r = orig_draw (win, cr);
      if (t < 1)
        {
          cairo_save (cr);
          cairo_set_source_surface (cr, e->bg, 0, 0);
          cairo_paint_with_alpha (cr, 1 - t);
          cairo_restore (cr);
        }
      return r;
    }
  /* slide: the finished picture moves in from its edge */
  {
    double hx = e->kind == MENU && e->effect != SLIDE ? (e->left ? -1 : 1) : 0, dy = e->up ? 1 : -1, v = e->h * t, u = hx ? e->w * t : e->w;
    cairo_pattern_t *p;

    cairo_push_group (cr);
    r = orig_draw (win, cr);
    p = cairo_pop_group (cr);
    cairo_save (cr);
    cairo_set_source_surface (cr, e->bg, 0, 0);
    cairo_paint (cr);
    cairo_rectangle (cr, hx < 0 ? e->w - u : 0, e->up ? e->h - v : 0, u, v);
    cairo_clip (cr);
    cairo_translate (cr, hx ? -hx * (e->w - u) : 0, dy * (e->h - v));
    cairo_set_source (cr, p);
    cairo_paint (cr);
    cairo_restore (cr);
    cairo_pattern_destroy (p);
  }
  return r;
}

static cairo_surface_t *
copy_screen (GdkWindow *like, int x, int y, int w, int h)      /* window units; stays in the X server */
{
  GdkWindow *root = gdk_screen_get_root_window (gdk_window_get_screen (like));
  int sc = gdk_window_get_scale_factor (like);
  cairo_surface_t *s = gdk_window_create_similar_surface (like, CAIRO_CONTENT_COLOR, w, h);
  Display *d = GDK_WINDOW_XDISPLAY (root);
  XGCValues v = { 0 };
  GC gc;

  if (cairo_surface_get_type (s) != CAIRO_SURFACE_TYPE_XLIB ||
      cairo_xlib_surface_get_depth (s) != gdk_visual_get_depth (gdk_window_get_visual (root)))
    {
      cairo_surface_destroy (s);
      return NULL;
    }
  v.subwindow_mode = IncludeInferiors;
  v.graphics_exposures = False;
  cairo_surface_flush (s);
  gc = XCreateGC (d, cairo_xlib_surface_get_drawable (s), GCSubwindowMode | GCGraphicsExposures, &v);
  XCopyArea (d, GDK_WINDOW_XID (root), cairo_xlib_surface_get_drawable (s), gc, x * sc, y * sc, w * sc, h * sc, 0, 0);
  XFreeGC (d, gc);
  cairo_surface_mark_dirty (s);
  return s;
}

static void
effect_begin (GtkWidget *win, int kind)
{
  GdkWindow *gw = gtk_widget_get_window (win);
  gint64 now = g_get_monotonic_time ();
  int set = kind == MENU && in_office () ? office_setting () : effect_setting (), px, py;
  GdkDisplay *disp;
  gboolean quick;
  Effect *e;

  g_object_set_data (G_OBJECT (win), KEY, NULL);
  if (!gw || !GDK_IS_X11_WINDOW (gw) || gdk_window_has_native (gw) == FALSE)
    return;
  if (set == OFF)
    return;
  if (gdk_screen_is_composited (gtk_widget_get_screen (win)))
    return;
  /* from one menu of the menu bar to the next, from one tool to the next: Windows 2000 shows the new one at once
   * (and the program below has not repainted yet) */
  quick = kind == MENU && now - menu_gone < 80000;
  if (kind == TOOLTIP && now - tip_gone < 200000)
    return;

  e = g_new0 (Effect, 1);
  e->kind = kind;
  gdk_window_get_position (gw, &e->x, &e->y);
  e->w = gdk_window_get_width (gw);
  e->h = gdk_window_get_height (gw);
  if (e->w < 8 || e->h < 8 || !(e->bg = copy_screen (gw, e->x, e->y, e->w, e->h)))
    {
      g_free (e);
      return;
    }
  if (quick && left.bg)                 /* the last menu's place still shows its remains: put back what was there */
    {
      cairo_t *cr = cairo_create (e->bg);
      cairo_set_source_surface (cr, left.bg, left.x - e->x, left.y - e->y);
      cairo_rectangle (cr, left.x - e->x, left.y - e->y, left.w, left.h);
      cairo_fill (cr);
      cairo_destroy (cr);
    }
  if (quick)
    {
      g_object_set_data_full (G_OBJECT (win), KEY, e, effect_free);     /* only kept for the selection fade */
      return;
    }
  e->effect = kind == COMBO ? SCROLL : set;
  e->ms = e->effect != FADE ? SLIDE_MS : kind == MENU ? MENU_MS : TOOLTIP_MS;
  /* direction: away from the pointer (menus, tooltips) or from the field (lists) */
  disp = gtk_widget_get_display (win);
  gdk_device_get_position (gdk_seat_get_pointer (gdk_display_get_default_seat (disp)), NULL, &px, &py);
  e->up = e->y + e->h / 2 < py && e->y + e->h <= py + 24;
  e->left = kind == MENU && e->x + e->w <= px + 4;
  g_object_set_data_full (G_OBJECT (win), KEY, e, effect_free);

  XSetWindowBackgroundPixmap (GDK_WINDOW_XDISPLAY (gw), GDK_WINDOW_XID (gw), None);     /* no flash of the menu colour */
  e->tick = gtk_widget_add_tick_callback (win, on_tick, e, NULL);
  running = g_slist_prepend (running, win);
}

/* ---- lifetime of tooltips --------------------------------------------------------------------------------------- */
static gint64
tip_life (GtkWidget *w)
{
  int ms = 500;

  g_object_get (gtk_widget_get_settings (w), "gtk-double-click-time", &ms, NULL);
  return CLAMP (ms, 100, 5000) * (gint64) 10000;                /* TTDT_AUTOPOP = 10 * GetDoubleClickTime () */
}

/* Taken off the screen but still "visible" for GTK: so GTK does not show it again before it has hidden it itself,
 * which it does when the pointer leaves the tool. */
static gboolean
tip_over (gpointer data)
{
  gint64 rest = tip_until - g_get_monotonic_time ();

  tip_timer = 0;
  if (!tip_win)
    return G_SOURCE_REMOVE;
  if (rest > 20000)                     /* the pointer moved in the meantime */
    tip_timer = g_timeout_add (rest / 1000, tip_over, NULL);
  else if (gtk_widget_get_mapped (tip_win))
    gtk_widget_unmap (tip_win);
  return G_SOURCE_REMOVE;
}

static void
set_clicked (GtkWidget *w)
{
  if (w == tip_clicked)
    return;
  if (tip_clicked)
    g_object_remove_weak_pointer (G_OBJECT (tip_clicked), (gpointer *) &tip_clicked);
  tip_clicked = w;
  if (w)
    g_object_add_weak_pointer (G_OBJECT (w), (gpointer *) &tip_clicked);
}

static gboolean
tip_query_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  if (tip_tool != g_value_get_object (&v[0]))
    {
      if (tip_tool)
        g_object_remove_weak_pointer (G_OBJECT (tip_tool), (gpointer *) &tip_tool);
      tip_tool = g_value_get_object (&v[0]);
      g_object_add_weak_pointer (G_OBJECT (tip_tool), (gpointer *) &tip_tool);
    }
  if (tip_clicked && tip_tool != tip_clicked && !gtk_widget_is_ancestor (tip_clicked, tip_tool))
    set_clicked (NULL);
  if (tip_win)
    tip_until = g_get_monotonic_time () + tip_life (tip_tool);
  return TRUE;
}

/* the pointer really leaves or enters it: not only because a menu took or released the mouse, or because a window (the
 * pressed Start button) came and went under a pointer that did not move */
static gboolean
tip_leave_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *w = g_value_get_object (&v[0]);
  GdkEvent *ev = n > 1 ? g_value_get_boxed (&v[1]) : NULL;

  if (tip_clicked && ev && ev->crossing.mode == GDK_CROSSING_NORMAL &&
      ABS (ev->crossing.x_root - tip_x) + ABS (ev->crossing.y_root - tip_y) > 6 && ev->crossing.detail != GDK_NOTIFY_INFERIOR &&
      (w == tip_clicked || gtk_widget_is_ancestor (tip_clicked, w)))
    set_clicked (NULL);
  if (!tip_clicked)
    *(gulong *) data = 0;
  return tip_clicked != NULL;
}

static void
tip_wait_for_leave (void)
{
  if (!tip_tool)
    return;
  gdk_device_get_position_double (gdk_seat_get_pointer (gdk_display_get_default_seat (gtk_widget_get_display (tip_tool))), NULL, &tip_x, &tip_y);
  set_clicked (tip_tool);
  if (!hook_leave)
    hook_leave = g_signal_add_emission_hook (g_signal_lookup ("leave-notify-event", GTK_TYPE_WIDGET), 0, tip_leave_hook, &hook_leave, NULL);
  if (!hook_enter)
    hook_enter = g_signal_add_emission_hook (g_signal_lookup ("enter-notify-event", GTK_TYPE_WIDGET), 0, tip_leave_hook, &hook_enter, NULL);
}

/* GTK takes the tooltip away: because of a click, a key or a menu that took the mouse, or because the pointer left? */
static void
tip_hidden (void)
{
  GdkEvent *ev = gtk_get_current_event ();

  if (!ev)
    return;
  switch (ev->type)
    {
    case GDK_ENTER_NOTIFY:
    case GDK_LEAVE_NOTIFY:
      if (ev->crossing.mode != GDK_CROSSING_NORMAL)
        tip_wait_for_leave ();
      break;
    case GDK_BUTTON_PRESS:
    case GDK_KEY_PRESS:
    case GDK_SCROLL:
    case GDK_GRAB_BROKEN:
      tip_wait_for_leave ();
      break;
    default:
      break;
    }
  gdk_event_free (ev);
}

static gboolean
tip_press_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *w = g_value_get_object (&v[0]);

  if (tip_tool && (w == tip_tool || gtk_widget_is_ancestor (w, tip_tool)))
    tip_wait_for_leave ();              /* tip_tool is alive: it is w or one of its parents */
  return TRUE;
}

static void
my_map (GtkWidget *win)
{
  int kind = kind_of (win);

  if (kind == TOOLTIP && tip_clicked && tip_clicked == tip_tool)
    return;                             /* "visible", but never on the screen: see tip_over */
  if (kind)
    effect_begin (win, kind);
  orig_map (win);
  if (kind == TOOLTIP)
    {
      gint64 life = tip_life (win);

      tip_win = win;
      tip_until = g_get_monotonic_time () + life;
      if (tip_timer)
        g_source_remove (tip_timer);
      tip_timer = g_timeout_add (life / 1000, tip_over, NULL);
    }
}


/* ---- selection fade --------------------------------------------------------------------------------------------- */
typedef struct {
  Display *display;             /* the thread's own connection */
  Window win;
  Pixmap item, below, work;
  Picture p_item, p_below, p_work, p_win;
  int x, y, w, h;
} Select;

static gboolean
new_input (Display *d, Window root, unsigned int *buttons, char keys[32])
{
  Window r, c;
  int a, b, i;
  unsigned int m = 0;
  char now[32];
  gboolean fresh;

  XQueryPointer (d, root, &r, &c, &a, &b, &a, &b, &m);
  m &= Button1Mask | Button2Mask | Button3Mask;
  fresh = (m & ~*buttons) != 0;
  *buttons = m;
  XQueryKeymap (d, now);
  for (i = 0; i < 32; i++)
    {
      fresh |= (now[i] & ~keys[i]) != 0;
      keys[i] = now[i];
    }
  return fresh;
}

static void *
select_thread (void *data)
{
  Select *s = data;
  Display *d = s->display;

    {
      Window root = DefaultRootWindow (d);
      gint64 start = g_get_monotonic_time () - (gint64) (FADE_BEGIN * SELECT_MS * 1000);
      unsigned int buttons = 0;
      char keys[32] = { 0 };
      gboolean stop = FALSE;

      XSelectInput (d, root, SubstructureNotifyMask);
      new_input (d, root, &buttons, keys);
      while (!stop)
        {
          double t = (g_get_monotonic_time () - start) / (SELECT_MS * 1000.);
          XRenderColor c = { 0, 0, 0, 0 };
          Picture alpha;

          if (t >= 1)
            break;
          c.alpha = (unsigned short) ((1 - t) * 65535);
          alpha = XRenderCreateSolidFill (d, &c);
          XRenderComposite (d, PictOpSrc, s->p_below, None, s->p_work, 0, 0, 0, 0, 0, 0, s->w, s->h);
          XRenderComposite (d, PictOpOver, s->p_item, alpha, s->p_work, 0, 0, 0, 0, 0, 0, s->w, s->h);
          XRenderComposite (d, PictOpSrc, s->p_work, None, s->p_win, 0, 0, 0, 0, 0, 0, s->w, s->h);
          XRenderFreePicture (d, alpha);
          stop = new_input (d, root, &buttons, keys);           /* also waits for the frame */
          while (XPending (d))                                  /* a new window at this place: out of its way */
            {
              XEvent ev;
              XNextEvent (d, &ev);
              if (ev.type == MapNotify && ev.xmap.window != s->win)
                {
                  Window r;
                  int x, y;
                  unsigned int w, h, b, dep;
                  if (XGetGeometry (d, ev.xmap.window, &r, &x, &y, &w, &h, &b, &dep) &&
                      x < s->x + s->w && s->x < x + (int) w && y < s->y + s->h && s->y < y + (int) h)
                    stop = TRUE;
                }
            }
          usleep (10000);
        }
      XRenderFreePicture (d, s->p_item);
      XRenderFreePicture (d, s->p_below);
      XRenderFreePicture (d, s->p_work);
      XRenderFreePicture (d, s->p_win);
      XDestroyWindow (d, s->win);
      XFreePixmap (d, s->item);
      XFreePixmap (d, s->below);
      XFreePixmap (d, s->work);
      XCloseDisplay (d);
    }
  g_free (s);
  return NULL;
}

static int thread_errors (Display *d, XErrorEvent *e);
static int (*old_errors) (Display *, XErrorEvent *);
static Display *main_display;

/* a program that ends (or closes the window itself) while the item fades: errors of our own connection are nothing */
static int
thread_errors (Display *d, XErrorEvent *e)
{
  if (d != main_display && !gdk_x11_lookup_xdisplay (d))
    return 0;
  return old_errors ? old_errors (d, e) : 0;
}

/* called while the menu is still on the screen */
static void
select_begin (GtkWidget *win, Effect *e, GtkWidget *item)
{
  GdkWindow *gw = gtk_widget_get_window (win);
  GtkAllocation a;
  int x, y, sc, x0, y0;
  Display *d;
  Window root;
  XRenderPictFormat *fmt;
  XSetWindowAttributes at;
  XGCValues v = { 0 };
  GC gc;
  Select *s;
  pthread_t th;
  pthread_attr_t attr;
  sigset_t all, was;
  static gboolean errors;

  gtk_widget_get_allocation (item, &a);
  if (!e->bg || !gtk_widget_translate_coordinates (item, win, 0, 0, &x, &y) || x < 0 || y < 0)
    return;
  a.width = MIN (a.width, e->w - x - 1);        /* never the frame of the menu, never outside of it */
  a.height = MIN (a.height, e->h - y - 1);
  if (a.width < 4 || a.height < 4)
    return;
  sc = gdk_window_get_scale_factor (gw);
  d = GDK_WINDOW_XDISPLAY (gw);
  root = GDK_WINDOW_XID (gdk_screen_get_root_window (gdk_window_get_screen (gw)));
  if (gdk_visual_get_depth (gdk_window_get_visual (gdk_screen_get_root_window (gdk_window_get_screen (gw)))) != DefaultDepth (d, DefaultScreen (d)))
    return;

  s = g_new0 (Select, 1);
  /* Opened here, never in the thread: Xlib keeps its lock while it connects, and GDK grabs the server when it looks for the
   * window under the pointer. If both met, each waited for the other and the program stood still for good.
   * cairo does the same: it asks the server about a new connection, and says goodbye to it, with a lock held that every
   * cairo_xlib_surface_create needs. The window manager grabs the server for its flying title bar just when "Minimize" was
   * chosen in its menu, and with the server grabbed the whole desktop stood still. So the thread stays away from cairo, and
   * XRender's own questions about the connection are asked here. */
  if (!(s->display = XOpenDisplay (DisplayString (d))))
    {
      g_free (s);
      return;
    }
  if (!XRenderQueryExtension (s->display, &x0, &y0) ||
      !(fmt = XRenderFindVisualFormat (s->display, DefaultVisual (s->display, DefaultScreen (s->display)))))
    {
      XCloseDisplay (s->display);
      g_free (s);
      return;
    }
  gdk_window_get_position (gw, &s->x, &s->y);
  s->x = (s->x + x) * sc;
  s->y = (s->y + y) * sc;
  s->w = a.width * sc;
  s->h = a.height * sc;
  s->item = XCreatePixmap (d, root, s->w, s->h, DefaultDepth (d, DefaultScreen (d)));
  s->below = XCreatePixmap (d, root, s->w, s->h, DefaultDepth (d, DefaultScreen (d)));
  s->work = XCreatePixmap (d, root, s->w, s->h, DefaultDepth (d, DefaultScreen (d)));
  v.subwindow_mode = IncludeInferiors;
  v.graphics_exposures = False;
  gc = XCreateGC (d, root, GCSubwindowMode | GCGraphicsExposures, &v);
  XCopyArea (d, root, s->item, gc, s->x, s->y, s->w, s->h, 0, 0);
  cairo_surface_flush (e->bg);
  XCopyArea (d, cairo_xlib_surface_get_drawable (e->bg), s->below, gc, x * sc, y * sc, s->w, s->h, 0, 0);
  XFreeGC (d, gc);

  at.override_redirect = True;
  at.background_pixmap = s->item;
  s->win = XCreateWindow (d, root, s->x, s->y, s->w, s->h, 0, CopyFromParent, InputOutput, CopyFromParent,
                          CWOverrideRedirect | CWBackPixmap, &at);
  XShapeCombineRectangles (d, s->win, ShapeInput, 0, 0, NULL, 0, ShapeSet, Unsorted);   /* clicks go through */
  XMapRaised (d, s->win);
  XSync (d, False);                     /* the other connection may use them now */
  s->p_item = XRenderCreatePicture (s->display, s->item, fmt, 0, NULL);
  s->p_below = XRenderCreatePicture (s->display, s->below, fmt, 0, NULL);
  s->p_work = XRenderCreatePicture (s->display, s->work, fmt, 0, NULL);
  s->p_win = XRenderCreatePicture (s->display, s->win, fmt, 0, NULL);

  if (!errors)
    {
      errors = TRUE;
      main_display = d;
      old_errors = XSetErrorHandler (thread_errors);
    }
  sigfillset (&all);
  pthread_sigmask (SIG_SETMASK, &all, &was);
  pthread_attr_init (&attr);
  pthread_attr_setdetachstate (&attr, PTHREAD_CREATE_DETACHED);
  if (pthread_create (&th, &attr, select_thread, s) != 0)
    {
      XDestroyWindow (d, s->win);
      XFreePixmap (d, s->item);
      XFreePixmap (d, s->below);
      XFreePixmap (d, s->work);
      XCloseDisplay (s->display);
      g_free (s);
    }
  pthread_attr_destroy (&attr);
  pthread_sigmask (SIG_SETMASK, &was, NULL);
}

static gboolean
can_be_chosen (GtkWidget *item)
{
  return GTK_IS_MENU_ITEM (item) && !GTK_IS_SEPARATOR_MENU_ITEM (item) && gtk_widget_is_sensitive (item) &&
         !gtk_menu_item_get_submenu (GTK_MENU_ITEM (item)) && GTK_IS_MENU (gtk_widget_get_parent (item));
}

static void
choose (GtkWidget *item)
{
  chosen = can_be_chosen (item) ? item : NULL;
  chosen_at = g_get_monotonic_time ();
}

/* these run before GTK's own handler, which closes the menu and then runs the command */
static gboolean
release_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *w = g_value_get_object (&v[0]), *item;
  GdkEvent *ev;

  if (n < 2 || !(GTK_IS_MENU_SHELL (w) || GTK_IS_MENU_ITEM (w)))
    return TRUE;
  ev = g_value_get_boxed (&v[1]);
  item = ev ? gtk_get_event_widget (ev) : NULL;
  while (item && !GTK_IS_MENU_ITEM (item))
    item = gtk_widget_get_parent (item);
  if (item && GTK_IS_MENU_SHELL (gtk_widget_get_parent (item)) &&
      gtk_menu_shell_get_selected_item (GTK_MENU_SHELL (gtk_widget_get_parent (item))) == item)
    choose (item);
  return TRUE;
}

static gboolean
activate_hook (GSignalInvocationHint *hint, guint n, const GValue *v, gpointer data)
{
  GtkWidget *shell = g_value_get_object (&v[0]);

  if (GTK_IS_MENU (shell))
    choose (gtk_menu_shell_get_selected_item (GTK_MENU_SHELL (shell)));
  return TRUE;
}

static gboolean
drop_left (gpointer data)
{
  if (left.bg)
    cairo_surface_destroy (left.bg);
  left.bg = NULL;
  left.drop = 0;
  return G_SOURCE_REMOVE;
}

static void
my_unmap (GtkWidget *win)
{
  Effect *e = g_object_get_data (G_OBJECT (win), KEY);
  int kind = kind_of (win);
  gint64 now = kind ? g_get_monotonic_time () : 0;

  if (kind == MENU)
    {
      if (e && chosen && now - chosen_at < 50000 && gtk_widget_get_toplevel (chosen) == win && effect_setting () == FADE)
        {
          select_begin (win, e, chosen);
          chosen = NULL;
        }
      if (e && e->bg)
        {
          if (left.bg)
            cairo_surface_destroy (left.bg);
          left.bg = cairo_surface_reference (e->bg);
          left.x = e->x; left.y = e->y; left.w = e->w; left.h = e->h;
          if (!left.drop)
            left.drop = g_timeout_add (100, drop_left, NULL);
        }
      menu_gone = now;
    }
  else if (kind == TOOLTIP)
    {
      tip_gone = now;
      if (tip_win && now < tip_until)
        tip_hidden ();
      tip_win = NULL;
      if (tip_timer)
        g_source_remove (tip_timer);
      tip_timer = 0;
    }
  if (e)
    {
      effect_end (win, e);
      g_object_set_data (G_OBJECT (win), KEY, NULL);
    }
  orig_unmap (win);
}

/* ---- start ------------------------------------------------------------------------------------------------------ */
G_MODULE_EXPORT void
gtk_module_init (gint *argc, gchar ***argv)
{
  const char *off = g_getenv ("PANELESS_NO_EFFECTS");
  GtkWidgetClass *c;
  gpointer k;

  if (off && *off && strcmp (off, "0") != 0)
    return;
  c = g_type_class_ref (GTK_TYPE_WINDOW);       /* kept: the class must not go away */
  if (c->map == my_map)
    return;
  orig_map = c->map;
  orig_unmap = c->unmap;
  orig_draw = c->draw;
  c->map = my_map;
  c->unmap = my_unmap;
  c->draw = my_draw;
  k = g_type_class_ref (GTK_TYPE_MENU_SHELL);
  g_signal_add_emission_hook (g_signal_lookup ("button-release-event", GTK_TYPE_WIDGET), 0, release_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("activate-current", GTK_TYPE_MENU_SHELL), 0, activate_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("query-tooltip", GTK_TYPE_WIDGET), 0, tip_query_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, tip_press_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("button-press-event", GTK_TYPE_WIDGET), 0, input_hook, NULL, NULL);
  g_signal_add_emission_hook (g_signal_lookup ("key-press-event", GTK_TYPE_WIDGET), 0, input_hook, NULL, NULL);
  (void) k;
}

G_MODULE_EXPORT const gchar *
g_module_check_init (GModule *module)
{
  g_module_make_resident (module);
  return NULL;
}
