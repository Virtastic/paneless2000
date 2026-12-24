/* film: grab a part of the screen every 4 ms and keep each picture that differs from the one before (OUT/MS.ppm, MS = CLOCK_MONOTONIC since start)
 * gcc -O2 -o film film.c -lX11 -lXext;  DISPLAY=:n film OUT MS X Y W H */
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/XShm.h>
#include <sys/ipc.h>
#include <sys/shm.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
int main(int c, char **v)
{
    Display *d = XOpenDisplay(NULL); int s = DefaultScreen(d), ms = atoi(v[2]), x = atoi(v[3]), y = atoi(v[4]), w = atoi(v[5]), h = atoi(v[6]), n = 0, k;
    XShmSegmentInfo i; XImage *m = XShmCreateImage(d, DefaultVisual(d, s), DefaultDepth(d, s), ZPixmap, NULL, &i, w, h);
    size_t z = m->bytes_per_line * h; char *last = calloc(1, z); char f[4096]; char **keep = malloc(sizeof(char *) * 100000); double *at = malloc(8 * 100000);
    i.shmid = shmget(IPC_PRIVATE, z, IPC_CREAT | 0600); i.shmaddr = m->data = shmat(i.shmid, 0, 0); i.readOnly = 0; XShmAttach(d, &i); XSync(d, 0); shmctl(i.shmid, IPC_RMID, 0);
    double t0 = now(); fprintf(stderr, "go\n");
    while (now() - t0 < ms) {
        double t = now(); XShmGetImage(d, DefaultRootWindow(d), m, x, y, AllPlanes);
        if (memcmp(last, m->data, z)) { memcpy(last, m->data, z); keep[n] = malloc(z); memcpy(keep[n], last, z); at[n++] = t - t0; }
        struct timespec q = {0, 4000000}; nanosleep(&q, NULL);
    }
    for (k = 0; k < n; k++) {
        sprintf(f, "%s/%05d.ppm", v[1], (int)at[k]); FILE *o = fopen(f, "wb"); fprintf(o, "P6\n%d %d\n255\n", w, h);
        for (size_t p = 0; p < z; p += 4) { char b[3] = {keep[k][p + 2], keep[k][p + 1], keep[k][p]}; fwrite(b, 1, 3, o); }
        fclose(o); printf("%d ", (int)at[k]);
    }
    puts(""); return 0;
}
