/* paneless-winkey: the window-management half of the Windows 2000 logo-key shortcuts (Explorer's hotkey table).
 *   minimize   Win+M         minimise every window that has a Minimize button; remembers them for undo
 *   undo       Shift+Win+M   bring those back (same stacking order), or leave Show Desktop
 *   desktop    Win+D         Show Desktop on/off (dialogs too), same state as the Quick Launch button
 *   next|prev  Win+Tab, Shift+Win+Tab   next / previous window in taskbar order (restores it if minimised)
 *   close      Alt+F4        close the active window; on the desktop: Shut Down Windows
 * Started by xfsettingsd (xfce4-keyboard-shortcuts). marco cannot own Super chords while xfsettingsd grabs the bare
 * Super key for the Start menu, and it ignores Alt+F4 on the desktop. Plain Xlib + EWMH, so it starts in a few ms.
 * Build: gcc -O2 -Wall -o paneless-winkey paneless-winkey.c -lX11 */
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

static Display *d;
static Window root;

static Atom A (const char *n) { return XInternAtom (d, n, False); }
static int quiet (Display *dpy, XErrorEvent *e) { (void) dpy; (void) e; return 0; }

static unsigned long *
prop (Window w, const char *name, unsigned long *n)
{
  Atom t; int f; unsigned long left; unsigned char *data = NULL;
  *n = 0;
  if (XGetWindowProperty (d, w, A (name), 0, 65536, False, AnyPropertyType, &t, &f, n, &left, &data) != Success || f != 32) {
    if (data) XFree (data);
    *n = 0;
    return NULL;
  }
  return (unsigned long *) data;
}

static int
has_atom (Window w, const char *name, const char *atom)
{
  unsigned long n, i, *v = prop (w, name, &n);
  int r = 0;
  for (i = 0; v && i < n; i++)
    if (v[i] == A (atom)) r = 1;
  if (v) XFree (v);
  return r;
}

static void
send_root (Window w, const char *type, long a, long b, long c)
{
  XEvent e;
  memset (&e, 0, sizeof e);
  e.xclient.type = ClientMessage;
  e.xclient.window = w;
  e.xclient.message_type = A (type);
  e.xclient.format = 32;
  e.xclient.data.l[0] = a; e.xclient.data.l[1] = b; e.xclient.data.l[2] = c;
  XSendEvent (d, root, False, SubstructureRedirectMask | SubstructureNotifyMask, &e);
}

/* The X server's clock.  marco asks a window it closes "are you alive?" only when the request carries a real time: with
 * CurrentTime a program that hangs stays there without the End Program box. */
static Time
server_time (void)
{
  XEvent e;
  int i;
  Window w = XCreateSimpleWindow (d, root, -10, -10, 1, 1, 0, 0, 0);
  XSelectInput (d, w, PropertyChangeMask);
  XChangeProperty (d, w, A ("PANELESS_TIME"), XA_STRING, 8, PropModeReplace, (unsigned char *) "", 0);
  XSync (d, False);                             /* the answer is in the queue after this */
  for (i = 0; i < 20; i++) {
    if (XCheckTypedWindowEvent (d, w, PropertyNotify, &e))
      return e.xproperty.time;
    usleep (5000);
  }
  return CurrentTime;                           /* closes the window as before, only without that question */
}

static long
card (Window w, const char *name)
{
  unsigned long n, *v = prop (w, name, &n);
  long r = v && n ? (long) v[0] : 0;
  if (v) XFree (v);
  return r;
}

static int
on_taskbar (Window w)
{
  return !has_atom (w, "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_DOCK") &&
         !has_atom (w, "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_DESKTOP") &&
         !has_atom (w, "_NET_WM_STATE", "_NET_WM_STATE_SKIP_TASKBAR");
}

int
main (int argc, char **argv)
{
  const char *cmd = argc > 1 ? argv[1] : "";
  unsigned long n = 0, i, *v;
  if (!(d = XOpenDisplay (NULL))) return 1;
  XSetErrorHandler (quiet);
  root = DefaultRootWindow (d);

  if (!strcmp (cmd, "desktop")) {
    send_root (root, "_NET_SHOWING_DESKTOP", !card (root, "_NET_SHOWING_DESKTOP"), 0, 0);
  } else if (!strcmp (cmd, "minimize")) {
    unsigned long done[1024]; int k = 0;
    v = prop (root, "_NET_CLIENT_LIST_STACKING", &n);          /* bottom to top */
    for (i = 0; v && i < n && k < 1024; i++)
      if (on_taskbar (v[i]) && !has_atom (v[i], "_NET_WM_STATE", "_NET_WM_STATE_HIDDEN") &&
          has_atom (v[i], "_NET_WM_ALLOWED_ACTIONS", "_NET_WM_ACTION_MINIMIZE")) {
        XIconifyWindow (d, v[i], DefaultScreen (d));
        done[k++] = v[i];
      }
    if (k)      /* a second Win+M with nothing left to minimise keeps the undo list */
      XChangeProperty (d, root, A ("_PANELESS_MINIMIZED"), XA_WINDOW, 32, PropModeReplace, (unsigned char *) done, k);
  } else if (!strcmp (cmd, "undo")) {
    if (card (root, "_NET_SHOWING_DESKTOP"))
      send_root (root, "_NET_SHOWING_DESKTOP", 0, 0, 0);
    v = prop (root, "_PANELESS_MINIMIZED", &n);
    for (i = 0; v && i < n; i++)
      if (has_atom (v[i], "_NET_WM_STATE", "_NET_WM_STATE_HIDDEN")) {
        send_root (v[i], "_NET_ACTIVE_WINDOW", 2, CurrentTime, 0);
        XSync (d, False);
        usleep (15000);                                        /* keep the stacking order */
      }
    XDeleteProperty (d, root, A ("_PANELESS_MINIMIZED"));
  } else if (!strcmp (cmd, "next") || !strcmp (cmd, "prev")) {
    Window list[1024]; int k = 0, cur = -1;
    Window act = (Window) card (root, "_NET_ACTIVE_WINDOW");
    v = prop (root, "_NET_CLIENT_LIST", &n);                    /* mapping order = button order */
    for (i = 0; v && i < n && k < 1024; i++)
      if (on_taskbar (v[i])) { if (v[i] == act) cur = k; list[k++] = v[i]; }
    if (k) {
      int j = cmd[0] == 'n' ? (cur + 1) % k : (cur <= 0 ? k - 1 : cur - 1);
      send_root (list[j], "_NET_ACTIVE_WINDOW", 2, CurrentTime, 0);
    }
  } else if (!strcmp (cmd, "close")) {
    Window act = (Window) card (root, "_NET_ACTIVE_WINDOW");
    if (!act || act == root || has_atom (act, "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_DESKTOP") ||
        has_atom (act, "_NET_WM_WINDOW_TYPE", "_NET_WM_WINDOW_TYPE_DOCK") || card (root, "_NET_SHOWING_DESKTOP")) {
      XCloseDisplay (d);
      execlp ("paneless-shutdown", "paneless-shutdown", (char *) NULL);
      return 1;
    }
    send_root (act, "_NET_CLOSE_WINDOW", (long) server_time (), 2, 0);
  } else {
    fprintf (stderr, "usage: paneless-winkey minimize|undo|desktop|next|prev|close\n");
    XCloseDisplay (d);
    return 2;
  }
  XSync (d, False);
  XCloseDisplay (d);
  return 0;
}
