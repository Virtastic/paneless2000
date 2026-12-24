/* slowx.c: test library (LD_PRELOAD) that makes the race between a fade thread and a server grab wide: every question
 * that a thread other than the main one asks through cairo waits 300 ms first. gcc -shared -fPIC -o slowx.so slowx.c -ldl */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <X11/Xlib.h>
static void slow (void) { if (syscall (SYS_gettid) != getpid ()) usleep (300000); }
int XRenderQueryVersion (Display *d, int *a, int *b)
{ int (*f) (Display *, int *, int *) = dlsym (RTLD_NEXT, "XRenderQueryVersion"); slow (); return f (d, a, b); }
int XSync (Display *d, int x)
{ int (*f) (Display *, int) = dlsym (RTLD_NEXT, "XSync"); slow (); return f (d, x); }
