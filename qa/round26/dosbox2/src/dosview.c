/* dosview.c - the Windows side of the MS-DOS subsystem, loaded into the emulator (ld.so --preload, by dosrun.py only).
 *
 * The emulator runs with SDL's "dummy" screen: it has no window of its own. This file
 *   - finds the letter box of VDM.COM (vdm.asm) in the machine's memory, tells it what to start, and takes the exit code;
 *   - shows the text screen in the console window the program was started in, and gives it that window's keys and mouse;
 *   - opens a window (frame by the window manager, sharp whole-number scaling, Alt+Enter = full screen) while the program is
 *     in a graphics mode;
 *   - lets the emulator see the files of a folder in the order they were made, so that short names (NAME~1) stay the same.
 *
 * gcc -O2 -Wall -Wextra -fPIC -shared -o dosview.so dosview.c -lX11 -lXext -lpthread -ldl
 * Settings: the file named in DOSVIEW, "name=value" lines ended by a zero byte.
 */
#define _GNU_SOURCE
#include <SDL2/SDL.h>
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/Xatom.h>
#include <X11/XKBlib.h>
#include <X11/keysym.h>
#include <X11/cursorfont.h>
#include <X11/extensions/XShm.h>
#include <sys/ipc.h>
#include <sys/shm.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/uio.h>
#include <sys/wait.h>
#include <dirent.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <iconv.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#include <stdarg.h>

#pragma pack(push, 1)
struct box {                                    /* the same table as in vdm.asm */
    uint8_t magic[16];
    uint32_t linear;
    uint16_t state, rc;
    uint32_t wants;
    uint8_t inwait, graph, mode, polls;
    uint32_t ticks;
    uint16_t seq, cur, shape, cols, rows, head, tail, drive, envseg, envlen, curset;
    uint8_t mouse, key9;
    uint16_t limit, idle, pring, pscreen, sync, vlines, conv, shown, pics, xms, ems, brk;
};
#pragma pack(pop)
#define ROWS_MAX 50
#define RING 32
#define ENV_ROOM (160 * ROWS_MAX + 160 * RING - 3584)

static int on;                                  /* this is the emulator, and dosrun.py started it */
static char *conf;
static size_t conf_len;
static volatile int inwindow, resting, quiet = 1, suspended;

static const char *get(const char *name)
{
    size_t n = strlen(name);
    for (char *p = conf; p && p < conf + conf_len; p += strlen(p) + 1)
        if (!strncmp(p, name, n) && p[n] == '=')
            return p + n + 1;
    return "";
}
static int getn(const char *name) { return atoi(get(name)); }
static long long now(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

/* ------------------------------------------------------------------ folders: names that need a short one in the order of their making */
#define DIRS 64
struct list { DIR *d; struct dirent *e; int n, at; };
static struct list lists[DIRS];
static pthread_mutex_t dirlock = PTHREAD_MUTEX_INITIALIZER;
static DIR *(*r_opendir)(const char *);
static struct dirent *(*r_readdir)(DIR *);
static int (*r_closedir)(DIR *);
static char root[256];

struct one { struct dirent e; long long born; int nr; };
static int by_birth(const void *a, const void *b)
{
    const struct one *x = a, *y = b;
    if (x->born != y->born)
        return x->born < y->born ? -1 : 1;
    int c = strcmp(x->e.d_name, y->e.d_name);
    return c ? c : x->nr - y->nr;
}
static int is83(const char *n)
{
    const char *dot = strrchr(n, '.');
    size_t len = strlen(n), base = dot ? (size_t)(dot - n) : len;
    if (!base || base > 8 || (dot && len - base > 4) || (dot && !dot[1]))
        return 0;
    for (; *n; n++)
        if ((unsigned char)*n <= 32 || (unsigned char)*n >= 127 || strchr("\"+=,;:<>[]|?*\\", *n) || (*n == '.' && n != dot))
            return 0;
    return 1;
}
DIR *opendir(const char *name)
{
    if (!r_opendir) {
        r_opendir = dlsym(RTLD_NEXT, "opendir");
        r_readdir = dlsym(RTLD_NEXT, "readdir");
        r_closedir = dlsym(RTLD_NEXT, "closedir");
    }
    DIR *d = r_opendir(name);
    size_t rl = strlen(root);
    if (!d || !on || !rl || strncmp(name, root, rl))
        return d;
    struct one *v = NULL;
    int n = 0, room = 0;
    struct dirent *e;
    while ((e = r_readdir(d))) {
        if (n == room) {
            struct one *w = realloc(v, (room = room ? room * 2 : 64) * sizeof *v);
            if (!w)
                break;
            v = w;
        }
        v[n].e = *e;
        v[n].nr = n;
        v[n].born = 0;
        if (!is83(e->d_name)) {
            struct statx sx;
            if (!statx(dirfd(d), e->d_name, AT_SYMLINK_NOFOLLOW, STATX_BTIME, &sx) && sx.stx_mask & STATX_BTIME)
                v[n].born = sx.stx_btime.tv_sec * 1000000000LL + sx.stx_btime.tv_nsec;
        }
        n++;
    }
    qsort(v, n, sizeof *v, by_birth);
    struct dirent *l = malloc((n + 1) * sizeof *l);
    for (int i = 0; l && i < n; i++)
        l[i] = v[i].e;
    free(v);
    pthread_mutex_lock(&dirlock);
    int i;
    for (i = 0; i < DIRS && lists[i].d; i++)
        ;
    if (l && i < DIRS)
        lists[i] = (struct list){d, l, n, 0};
    else {
        free(l);
        rewinddir(d);
    }
    pthread_mutex_unlock(&dirlock);
    return d;
}
struct dirent *readdir(DIR *d)
{
    if (!r_readdir)
        r_readdir = dlsym(RTLD_NEXT, "readdir");
    if (on) {
        struct dirent *e = NULL;
        int i;
        pthread_mutex_lock(&dirlock);
        for (i = 0; i < DIRS && lists[i].d != d; i++)
            ;
        if (i < DIRS && lists[i].at < lists[i].n)
            e = &lists[i].e[lists[i].at++];
        pthread_mutex_unlock(&dirlock);
        if (i < DIRS)
            return e;
    }
    return r_readdir(d);
}
struct dirent64 *readdir64(DIR *d) { return (struct dirent64 *)readdir(d); }
int closedir(DIR *d)
{
    if (!r_closedir)
        r_closedir = dlsym(RTLD_NEXT, "closedir");
    pthread_mutex_lock(&dirlock);
    for (int i = 0; i < DIRS; i++)
        if (lists[i].d == d) {
            free(lists[i].e);
            lists[i] = (struct list){0};
        }
    pthread_mutex_unlock(&dirlock);
    return r_closedir(d);
}

/* ------------------------------------------------------------------ no boxes, no programs of the emulator's own */
FILE *popen(const char *c, const char *m)
{
    FILE *(*r)(const char *, const char *) = dlsym(RTLD_NEXT, "popen");
    if (!on)
        return r(c, m);
    errno = ENOSYS;
    return NULL;
}
int system(const char *c)
{
    int (*r)(const char *) = dlsym(RTLD_NEXT, "system");
    return on ? -1 : r(c);
}
static char fault[512];
int SDL_ShowSimpleMessageBox(Uint32 f, const char *t, const char *m, SDL_Window *w)
{
    (void)f; (void)t; (void)w;
    snprintf(fault, sizeof fault, "%s", m ? m : "");
    return 0;
}
int SDL_ShowMessageBox(const SDL_MessageBoxData *d, int *b)
{
    snprintf(fault, sizeof fault, "%s", d->message ? d->message : "");
    if (b)
        *b = d->numbuttons ? d->buttons[0].buttonid : 0;
    return 0;
}

/* ------------------------------------------------------------------ rest: while the program waits for a key the emulator need not wake a thousand times a second */
static pthread_mutex_t naplock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t napcond = PTHREAD_COND_INITIALIZER;
static void wake(void)
{
    pthread_mutex_lock(&naplock);
    pthread_cond_broadcast(&napcond);
    pthread_mutex_unlock(&naplock);
}
void SDL_Delay(Uint32 ms)
{
    static void (*r)(Uint32);
    static pthread_t mine;
    static int known;
    if (!r)
        r = dlsym(RTLD_NEXT, "SDL_Delay");
    if (on && !known) {
        mine = pthread_self();
        known = 1;
    }
    if (on && resting && quiet && ms <= 2 && pthread_equal(mine, pthread_self())) {
        struct timespec t;
        clock_gettime(CLOCK_REALTIME, &t);
        t.tv_nsec += 15 * 1000000;
        if (t.tv_nsec >= 1000000000) {
            t.tv_sec++;
            t.tv_nsec -= 1000000000;
        }
        pthread_mutex_lock(&naplock);
        pthread_cond_timedwait(&napcond, &naplock, &t);
        pthread_mutex_unlock(&naplock);
        return;
    }
    r(ms);
}

int SDL_PollEvent(SDL_Event *e)                 /* "Always suspend": while another window is in front the machine stands still */
{
    static int (*r)(SDL_Event *);
    if (!r)
        r = dlsym(RTLD_NEXT, "SDL_PollEvent");
    while (on && suspended)
        usleep(100000);
    return r(e);
}

/* Sound: the emulator plays all the time, silence too. The sound system gets a stream only while there is something to hear;
 * the rest of the time we take the silence away ourselves. */
#define AUDIO_ID 2
static SDL_AudioSpec want;
static SDL_AudioCallback r_audio;
static SDL_AudioDeviceID real_dev;
static uint8_t *audio_buf;
static size_t audio_len;
static pthread_mutex_t audiolock;
static volatile long long sounded;
static volatile int audio_on;
static int loud(const uint8_t *b, size_t n)
{
    const int16_t *v = (const int16_t *)(const void *)b;
    for (size_t i = 2; i + 1 < n / 2; i += 2)       /* a constant level is silence as well */
        if (abs(v[i] - v[0]) > 2 || abs(v[i + 1] - v[1]) > 2)
            return 1;
    return 0;
}
static void audio(void *u, Uint8 *b, int len)
{
    pthread_mutex_lock(&audiolock);
    if (audio_len) {                                /* the piece that woke the device */
        size_t n = audio_len < (size_t)len ? audio_len : (size_t)len;
        memcpy(b, audio_buf, n);
        memset(b + n, 0, len - n);
        audio_len = 0;
    } else
        r_audio(u, b, len);
    if (loud(b, len))
        sounded = now();
    pthread_mutex_unlock(&audiolock);
}
static SDL_AudioDeviceID take_audio(const SDL_AudioSpec *a, SDL_AudioSpec *b)
{
    pthread_mutexattr_t m;
    pthread_mutexattr_init(&m);
    pthread_mutexattr_settype(&m, PTHREAD_MUTEX_RECURSIVE);
    pthread_mutex_init(&audiolock, &m);
    want = *a;
    want.format = AUDIO_S16SYS;
    want.channels = 2;
    want.silence = 0;
    want.size = want.samples * 4;
    r_audio = a->callback;
    if (b)
        *b = want;
    want.callback = audio;
    audio_buf = calloc(1, want.size);
    return AUDIO_ID;
}
SDL_AudioDeviceID SDL_OpenAudioDevice(const char *n, int c, const SDL_AudioSpec *a, SDL_AudioSpec *b, int f)
{
    static SDL_AudioDeviceID (*r)(const char *, int, const SDL_AudioSpec *, SDL_AudioSpec *, int);
    if (!r)
        r = dlsym(RTLD_NEXT, "SDL_OpenAudioDevice");
    return !on || c || !a->callback || r_audio ? r(n, c, a, b, f) : take_audio(a, b);
}
int SDL_OpenAudio(SDL_AudioSpec *a, SDL_AudioSpec *b)
{
    int (*r)(SDL_AudioSpec *, SDL_AudioSpec *) = dlsym(RTLD_NEXT, "SDL_OpenAudio");
    if (!on || !a->callback)
        return r(a, b);
    take_audio(a, b);
    return 0;
}
#define BOTH(what, one, all) \
    void one(SDL_AudioDeviceID d) { static void (*r)(SDL_AudioDeviceID); if (!r) r = dlsym(RTLD_NEXT, #one); if (on && d <= AUDIO_ID && r_audio) what; else r(d); } \
    void all(void) { static void (*r)(void); if (!r) r = dlsym(RTLD_NEXT, #all); if (on && r_audio) what; else r(); }
BOTH(pthread_mutex_lock(&audiolock), SDL_LockAudioDevice, SDL_LockAudio)
BOTH(pthread_mutex_unlock(&audiolock), SDL_UnlockAudioDevice, SDL_UnlockAudio)
BOTH(audio_on = 0, SDL_CloseAudioDevice, SDL_CloseAudio)
void SDL_PauseAudioDevice(SDL_AudioDeviceID d, int p)
{
    void (*r)(SDL_AudioDeviceID, int) = dlsym(RTLD_NEXT, "SDL_PauseAudioDevice");
    if (on && r_audio)
        audio_on = !p;
    else
        r(d, p);
}
void SDL_PauseAudio(int p)
{
    void (*r)(int) = dlsym(RTLD_NEXT, "SDL_PauseAudio");
    if (on && r_audio)
        audio_on = !p;
    else
        r(p);
}
static void audio_watch(void)                   /* from our own thread */
{
    static SDL_AudioDeviceID (*r_open)(const char *, int, const SDL_AudioSpec *, SDL_AudioSpec *, int);
    static void (*r_pause)(SDL_AudioDeviceID, int), (*r_close)(SDL_AudioDeviceID);
    static long long at, failed;
    long long t = now();
    if (!audio_on || !audio_buf)
        return;
    if (!r_open) {
        r_open = dlsym(RTLD_NEXT, "SDL_OpenAudioDevice");
        r_pause = dlsym(RTLD_NEXT, "SDL_PauseAudioDevice");
        r_close = dlsym(RTLD_NEXT, "SDL_CloseAudioDevice");
    }
    if (real_dev) {
        if (t - sounded > 3000) {
            r_close(real_dev);
            real_dev = 0;
            quiet = 1;
            at = t;
        }
        return;
    }
    long long step = want.samples * 1000LL / want.freq;
    if (t - at > 500)
        at = t - step;
    for (; at + step <= t; at += step) {
        pthread_mutex_lock(&audiolock);
        r_audio(want.userdata, audio_buf, want.size);
        int l = loud(audio_buf, want.size);
        audio_len = l ? want.size : 0;
        pthread_mutex_unlock(&audiolock);
        if (l && t - failed > 5000) {
            SDL_AudioSpec got;
            quiet = 0;
            sounded = t;
            real_dev = r_open(NULL, 0, &want, &got, 0);
            if (real_dev)
                r_pause(real_dev, 0);
            else {
                failed = t;                     /* no sound card, or nobody there who takes it */
                quiet = 1;
            }
            return;
        }
    }
}

/* ------------------------------------------------------------------ the picture of the emulator */
static pthread_mutex_t framelock = PTHREAD_MUTEX_INITIALIZER;
static uint32_t *frame;
static int frame_w, frame_h, frame_room;
static volatile unsigned frame_nr;
static volatile int pointer_shown = 1, captured;

static void take_frame(SDL_Window *w)
{
    static SDL_Surface *(*surf)(SDL_Window *);
    if (!inwindow)
        return;
    if (!surf)
        surf = dlsym(RTLD_NEXT, "SDL_GetWindowSurface");
    SDL_Surface *s = surf(w);
    if (!s || !s->pixels || s->format->BytesPerPixel != 4)
        return;
    pthread_mutex_lock(&framelock);
    if (s->w * s->h > frame_room) {
        free(frame);
        frame = malloc((frame_room = s->w * s->h) * 4);
        if (!frame)
            frame_room = 0;
    }
    if (frame) {
        frame_w = s->w;
        frame_h = s->h;
        for (int y = 0; y < s->h; y++) {
            const uint32_t *p = (const uint32_t *)((const uint8_t *)s->pixels + y * s->pitch);
            uint32_t *q = frame + y * s->w;
            if (s->format->Rmask == 0xff0000)
                memcpy(q, p, s->w * 4);
            else
                for (int x = 0; x < s->w; x++)
                    q[x] = (p[x] >> s->format->Rshift & 255) << 16 | (p[x] >> s->format->Gshift & 255) << 8 | (p[x] >> s->format->Bshift & 255);
        }
        frame_nr++;
    }
    pthread_mutex_unlock(&framelock);
}
int SDL_UpdateWindowSurface(SDL_Window *w)
{
    static int (*r)(SDL_Window *);
    if (!r)
        r = dlsym(RTLD_NEXT, "SDL_UpdateWindowSurface");
    if (!on)
        return r(w);
    take_frame(w);
    return 0;
}
int SDL_UpdateWindowSurfaceRects(SDL_Window *w, const SDL_Rect *v, int n)
{
    static int (*r)(SDL_Window *, const SDL_Rect *, int);
    if (!r)
        r = dlsym(RTLD_NEXT, "SDL_UpdateWindowSurfaceRects");
    if (!on)
        return r(w, v, n);
    take_frame(w);
    return 0;
}
int SDL_ShowCursor(int t)
{
    int (*r)(int) = dlsym(RTLD_NEXT, "SDL_ShowCursor");
    if (!on)
        return r(t);
    int old = pointer_shown;
    if (t >= 0)
        pointer_shown = t;
    return old;
}
int SDL_SetRelativeMouseMode(SDL_bool b)
{
    int (*r)(SDL_bool) = dlsym(RTLD_NEXT, "SDL_SetRelativeMouseMode");
    if (!on)
        return r(b);
    captured = b;
    return 0;
}

/* ------------------------------------------------------------------ the machine's memory */
static volatile uint8_t *mem;                   /* its address 0 */
static volatile struct box *box;
static const uint8_t sign[16] = {'M', '2', 'K', 'v', 'd', 'm', 0xf0, 0x0f, 'b', 'o', 'x', '1', 0x81, 0x17, 0x99, 0x3c};

/* the machine's memory is one large block: remember where such blocks are */
extern void *__libc_malloc(size_t);
static struct { unsigned long at, size; } large[32];
static volatile unsigned nlarge;
void *malloc(size_t n)
{
    void *p = __libc_malloc(n);
    if (n >= 1 << 20 && p) {
        unsigned i = __sync_fetch_and_add(&nlarge, 1) % 32;
        large[i].at = 0;
        large[i].size = n;
        __sync_synchronize();
        large[i].at = (unsigned long)p;
    }
    return p;
}

static int find_box(void)
{
    static uint8_t part[0xa0000];
    for (int i = 0; i < 32; i++) {
        if (!large[i].at)
            continue;
        struct iovec l = {part, sizeof part}, m = {(void *)large[i].at, sizeof part};
        ssize_t n = process_vm_readv(getpid(), &l, 1, &m, 1, 0);
        for (uint8_t *q = part, *h; n > 64 && (h = memmem(q, part + n - q, sign, 16)); q = h + 1) {
            struct box *x = (struct box *)h;
            if (h + sizeof *x > part + n || x->linear != (unsigned long)(h - part) || !x->state)
                continue;
            mem = (volatile uint8_t *)large[i].at;
            box = (volatile struct box *)(mem + x->linear);
            return 1;
        }
    }
    return 0;
}

static void put(uint32_t linear, const char *s, size_t n, size_t room)
{
    if (n > room - 1)
        n = room - 1;
    for (size_t i = 0; i < n; i++)
        mem[linear + i] = s[i];
    mem[linear + n] = 0;
}

/* ------------------------------------------------------------------ keys */
static SDL_Window *win_of(void)
{
    static SDL_Window *w;
    for (Uint32 i = 1; !w && i < 8; i++)
        w = SDL_GetWindowFromID(i);
    return w;
}
static Uint32 win_id(void) { return win_of() ? SDL_GetWindowID(win_of()) : 1; }

static void push_key(int scan, int down)
{
    SDL_Event e;
    memset(&e, 0, sizeof e);
    e.type = down ? SDL_KEYDOWN : SDL_KEYUP;
    e.key.timestamp = SDL_GetTicks();
    e.key.windowID = win_id();
    e.key.state = down ? SDL_PRESSED : SDL_RELEASED;
    e.key.keysym.scancode = scan;
    e.key.keysym.sym = SDL_GetKeyFromScancode(scan);
    SDL_PushEvent(&e);
    wake();
}
enum { SHIFT = 1, ALT = 2, CTRL = 4, DOWN = 8, UP = 16 };        /* DOWN, UP: only this half, for Alt */
struct key { int scan, mods; uint32_t ch; char raw; };    /* scan 0: only the character ch */
#define KEYS 4096
static struct key keys[KEYS];
static unsigned key_in, key_out;
static void add_key(int scan, int mods, uint32_t ch)
{
    if (key_in - key_out < KEYS)
        keys[key_in++ % KEYS] = (struct key){scan, mods, ch, 0};
}
static int us_scan(uint32_t c, int *mods)       /* the key of a US keyboard that makes this character */
{
    static const char plain[] = "1234567890", shifted[] = "!@#$%^&*()";
    static const char p2[] = "-=[]\\;'`,./", s2[] = "_+{}|:\"~<>?";
    static const int k2[] = {SDL_SCANCODE_MINUS, SDL_SCANCODE_EQUALS, SDL_SCANCODE_LEFTBRACKET, SDL_SCANCODE_RIGHTBRACKET, SDL_SCANCODE_BACKSLASH,
                             SDL_SCANCODE_SEMICOLON, SDL_SCANCODE_APOSTROPHE, SDL_SCANCODE_GRAVE, SDL_SCANCODE_COMMA, SDL_SCANCODE_PERIOD, SDL_SCANCODE_SLASH};
    const char *q;
    if (c >= 'a' && c <= 'z')
        return SDL_SCANCODE_A + c - 'a';
    if (c >= 'A' && c <= 'Z')
        return *mods |= SHIFT, SDL_SCANCODE_A + c - 'A';
    if (c == ' ')
        return SDL_SCANCODE_SPACE;
    if (!c || c > 126)
        return 0;
    if ((q = strchr(plain, c)))
        return SDL_SCANCODE_1 + (q - plain);
    if ((q = strchr(shifted, c)))
        return *mods |= SHIFT, SDL_SCANCODE_1 + (q - shifted);
    if ((q = strchr(p2, c)))
        return k2[q - p2];
    if ((q = strchr(s2, c)))
        return *mods |= SHIFT, k2[q - s2];
    return 0;
}
static uint32_t glyph[256];                     /* what the characters of the program's code page look like */
static int guest_char(uint32_t c)
{
    for (int i = 32; i < 256; i++)
        if (glyph[i] == c)
            return i;
    return 0;
}
static int bios_keys(void)                      /* keys that wait for the program */
{
    uint16_t h = *(volatile uint16_t *)(mem + 0x41a), t = *(volatile uint16_t *)(mem + 0x41c);
    return ((t - h + 32) & 31) / 2;
}
static int pace(void) { return getn("fast") ? 4 : 30; }     /* "Fast pasting" */
static void to_buffer(int code)                 /* a key code straight into the keyboard buffer of the BIOS */
{
    uint16_t tail = *(volatile uint16_t *)(mem + 0x41c), next = tail + 2;
    if (next >= 0x3e)
        next = 0x1e;
    if (next != *(volatile uint16_t *)(mem + 0x41a)) {
        *(volatile uint16_t *)(mem + 0x400 + tail) = code;
        __sync_synchronize();
        *(volatile uint16_t *)(mem + 0x41c) = next;
    }
}
static void send_keys(void)                     /* one after the other, never more than the machine can keep */
{
    static long long last;
    static unsigned held;                       /* scan code to let go, with its modifiers */
    static int hmods, alt_on;
    long long t = now();
    if (held) {
        if (t - last < pace())
            return;
        push_key(held, 0);
        if (hmods & CTRL) push_key(SDL_SCANCODE_LCTRL, 0);
        if (hmods & ALT && !alt_on) push_key(SDL_SCANCODE_LALT, 0);
        if (hmods & SHIFT) push_key(SDL_SCANCODE_LSHIFT, 0);
        held = 0;
        last = t;
        return;
    }
    if (key_in == key_out || bios_keys() > 10 || t - last < pace())
        return;
    struct key k = keys[key_out++ % KEYS];
    last = t;
    if (k.mods & (DOWN | UP)) {
        alt_on = !!(k.mods & DOWN);
        push_key(k.scan, alt_on);
        return;
    }
    if (!k.scan) {
        int g = guest_char(k.ch);
        if (g)
            to_buffer(g);
        wake();
        return;
    }
    if (k.mods & SHIFT) push_key(SDL_SCANCODE_LSHIFT, 1);
    if (k.mods & ALT && !alt_on) push_key(SDL_SCANCODE_LALT, 1);
    if (k.mods & CTRL) push_key(SDL_SCANCODE_LCTRL, 1);
    push_key(k.scan, 1);
    if (k.scan == SDL_SCANCODE_RETURN && k.mods & ALT && !(k.mods & CTRL))
        to_buffer(0x1c00);                      /* the BIOS of the emulator has no code for it */
    held = k.scan;
    hmods = k.mods;
}

static void push_mouse(int type, int x, int y, int dx, int dy, int button)
{
    SDL_Event e;
    memset(&e, 0, sizeof e);
    e.type = type;
    if (type == SDL_MOUSEMOTION) {
        e.motion.windowID = win_id();
        e.motion.x = x, e.motion.y = y, e.motion.xrel = dx, e.motion.yrel = dy;
    } else {
        e.button.windowID = win_id();
        e.button.x = x, e.button.y = y, e.button.button = button, e.button.clicks = 1;
        e.button.state = type == SDL_MOUSEBUTTONDOWN ? SDL_PRESSED : SDL_RELEASED;
    }
    SDL_PushEvent(&e);
    wake();
}

/* ------------------------------------------------------------------ the console */
static int tty = -1;
static struct termios tty_old, tty_raw;
static int T, R = 25, C = 80;                   /* row of the terminal that is the first of ours; its size */
static uint16_t M[ROWS_MAX][80], saved[ROWS_MAX][80];
#define UNKNOWN 0xffff
static int alt, flat, saved_T, reading, mouse_on, cursor_on = 1;
static char obuf[1 << 16];
static size_t on_;
static int attr_now = 7, at_row = -1, at_col;

static void flush_out(void)
{
    for (size_t i = 0; i < on_;) {
        ssize_t n = write(tty, obuf + i, on_ - i);
        if (n < 0 && (errno == EINTR || errno == EAGAIN)) {
            struct pollfd p = {tty, POLLOUT, 0};
            poll(&p, 1, 1000);
            continue;
        }
        if (n <= 0)
            break;
        i += n;
    }
    on_ = 0;
}
static void o(const char *f, ...)
{
    va_list v;
    if (on_ > sizeof obuf - 512)
        flush_out();
    va_start(v, f);
    int n = vsnprintf(obuf + on_, 256, f, v);
    va_end(v);
    if (n > 0)
        on_ += n < 256 ? n : 255;
}
static void utf(uint32_t c)
{
    if (c < 0x80)
        o("%c", (int)c);
    else if (c < 0x800)
        o("%c%c", 0xc0 | c >> 6, 0x80 | (c & 63));
    else
        o("%c%c%c", 0xe0 | c >> 12, 0x80 | (c >> 6 & 63), 0x80 | (c & 63));
}
static void set_attr(int a)
{
    static const int ansi[] = {0, 4, 2, 6, 1, 5, 3, 7};
    if (a == attr_now)
        return;
    attr_now = a;
    if (a == 7) {
        o("\033[0m");
        return;
    }
    int f = a & 15, b = a >> 4 & 15;
    o("\033[0;%d;%dm", (f & 8 ? 90 : 30) + ansi[f & 7], (b & 8 ? 100 : 40) + ansi[b & 7]);
}
static void go(int r, int c)
{
    if (r == at_row && c == at_col)
        return;
    o("\033[%d;%dH", r + 1, c + 1);
    at_row = r;
    at_col = c;
}
static uint16_t plain(uint16_t c)               /* cells that look the same are the same */
{
    int ch = c & 255;
    if (ch == 0 || ch == 255)
        ch = 32;
    if (ch == 32)
        return 32 | (c & 0xf000) | 0x0700;
    return ch | (c & 0xff00);
}
static void cell(int r, int c, uint16_t v)
{
    go(T + r, c);
    set_attr(v >> 8);
    utf(glyph[v & 255]);
    at_col = c + 1 < C ? c + 1 : -9;
}
static void paint_row(int r, const uint16_t *n, int cols)
{
    if (T + r >= R || T + r < 0)
        return;
    for (int c = 0; c < cols && c < 80 && c < C; c++) {
        if (n[c] == 0x0700 && M[r][c] == UNKNOWN && !alt)
            continue;
        uint16_t v = plain(n[c]);
        if (M[r][c] != v) {
            cell(r, c, v);
            M[r][c] = v;
        }
    }
}
static void leave_alt(void)
{
    if (!alt)
        return;
    set_attr(7);
    o("\033[?1049l");
    memcpy(M, saved, sizeof M);
    T = saved_T;
    at_row = -1;
    alt = 0;
}
static void scroll_up(int rows)                 /* the first line leaves */
{
    set_attr(7);
    if (T + rows < R)
        T++;                                    /* the window has room below */
    else {
        go(R - 1, 0);
        o("\n");
        if (T + rows > R)
            T--;
    }
    at_row = -1;
    memmove(M[0], M[1], sizeof M[0] * (ROWS_MAX - 1));
    for (int c = 0; c < 80; c++)
        M[rows - 1][c] = 0x0720;
}

static struct { uint16_t seq, head, cur, shape; int rows, cols; uint16_t s[ROWS_MAX * 80]; } N;
static uint16_t lines[RING][80];
static int snap(int *k)                         /* a whole picture and the lines that left before it: 1 = there is one */
{
    if (!box->pics)
        return 0;
    for (int i = 0; i < 20; i++) {
        uint16_t a = box->seq;
        __sync_synchronize();
        if (a & 1) {
            usleep(200);
            continue;
        }
        N.head = box->shown;
        N.rows = box->rows, N.cols = box->cols, N.cur = box->cur, N.shape = box->shape;
        if (N.rows < 1 || N.rows > ROWS_MAX || N.cols < 1 || N.cols > 132)
            return 0;
        memcpy(N.s, (void *)(mem + box->linear - 0x110 + 0 + box->pscreen), N.rows * N.cols * 2 > (int)sizeof N.s ? sizeof N.s : (size_t)(N.rows * N.cols * 2));
        int n = (uint16_t)(N.head - box->tail);
        if (n > RING)
            n = RING;
        for (int j = 0; j < n; j++)
            memcpy(lines[j], (void *)(mem + box->linear - 0x110 + box->pring + 160 * ((uint16_t)(box->tail + j) % RING)), 160);
        __sync_synchronize();
        if (box->seq != a)
            continue;
        N.seq = a;
        *k = n;
        box->tail = N.head;
        return 1;
    }
    return 0;
}
static int have_first, main_r, main_c;          /* the cursor on the first page: there it goes on if the program is ended from outside */
static void show(int last)
{
    int k = 0;
    static uint16_t old_seq = 1;
    if (tty < 0 || box->graph || !snap(&k))
        return;
    if (N.seq == old_seq && !k && !last)
        return;
    old_seq = N.seq;
    if (N.cols != 80)
        return;
    if (N.rows > R && N.rows > 25) {            /* 43 or 50 lines: the window grows, as Windows 2000's */
        leave_alt();
        o("\033[8;%d;80t", N.rows);
        flush_out();
        for (int i = 0; i < 20; i++) {
            struct winsize w;
            usleep(20000);
            if (!ioctl(tty, TIOCGWINSZ, &w) && w.ws_row >= N.rows) {
                R = w.ws_row;
                break;
            }
        }
        T = R > N.rows ? R - N.rows : 0;
        memset(M, 0xff, sizeof M);
        flat = 1;
        for (int r = 0; r < N.rows; r++)
            for (int c = 0; c < 80; c++)
                if (N.s[r * 80 + c] == 0x0700)
                    N.s[r * 80 + c] = 0x0720;
    }
    if (last || k)
        leave_alt();
    for (int j = 0; j < k; j++) {
        paint_row(0, lines[j], 80);
        scroll_up(N.rows);
    }
    if (!alt && !flat && !last) {               /* it writes over what stood in the window: on a second page, so that it can come back */
        for (int i = 0; i < N.rows * 80 && !alt; i++)
            if (M[i / 80][i % 80] == UNKNOWN && N.s[i] != 0x0700) {
                memcpy(saved, M, sizeof M);
                saved_T = T;
                set_attr(7);
                at_row = -1;
                go(main_r, main_c);
                o("\033[?1049h\033[2J");
                at_row = -1;
                alt = 1;
                T = R > N.rows ? 0 : R - N.rows;
                for (int r = 0; r < ROWS_MAX; r++)
                    for (int c = 0; c < 80; c++)
                        M[r][c] = 0x0720;
            }
    } else if (alt) {
        int back = 1;
        for (int i = 0; i < N.rows * 80 && back; i++)
            if (saved[i / 80][i % 80] == UNKNOWN && N.s[i] != 0x0700)
                back = 0;
        if (back)
            leave_alt();
    }
    for (int r = 0; r < N.rows; r++)
        paint_row(r, N.s + r * 80, 80);
    int show_cur = !(N.shape & 0x2000) && (N.shape >> 8 & 31) <= (N.shape & 31) && (N.cur >> 8) < N.rows;
    if (last)
        show_cur = 1;
    if (show_cur) {
        set_attr(7);
        go(T + (N.cur >> 8), N.cur & 255);
        if (!alt)
            main_r = T + (N.cur >> 8), main_c = N.cur & 255;
    }
    if (show_cur != cursor_on)
        o(show_cur ? "\033[?25h" : "\033[?25l");
    cursor_on = show_cur;
    flush_out();
    have_first = 1;
}

/* what the console window sends */
static uint8_t in[8192];
static size_t in_n;
static int buttons;
static int mods_of(int p) { p--; return (p & 1 ? SHIFT : 0) | (p & 2 ? ALT : 0) | (p & 4 ? CTRL : 0); }
static void term_mouse(int b, int x, int y, int down)
{
    SDL_Window *w = win_of();
    int ww = 640, wh = 400;
    if (w)
        SDL_GetWindowSize(w, &ww, &wh);
    x -= 1, y -= 1 + T;
    if (y < 0 || y >= N.rows || !N.rows)
        return;
    int px = x * ww / 80 + ww / 160, py = y * wh / N.rows + wh / N.rows / 2;
    push_mouse(SDL_MOUSEMOTION, px, py, 0, 0, 0);
    if (b & 32)
        return;
    int n = (b & 3) == 0 ? SDL_BUTTON_LEFT : (b & 3) == 2 ? SDL_BUTTON_RIGHT : SDL_BUTTON_MIDDLE;
    if (b >= 64)
        return;
    buttons = down ? buttons | 1 << n : buttons & ~(1 << n);
    push_mouse(down ? SDL_MOUSEBUTTONDOWN : SDL_MOUSEBUTTONUP, px, py, 0, 0, n);
}
static int csi(const uint8_t *s, size_t n)      /* the letters after ESC [ ; how many were used, 0 = more must come */
{
    int p[4] = {0}, np = 0, sub = 0, sm = 0;
    size_t i = 0;
    int less = n && s[0] == '<';
    if (less)
        i++;
    for (; i < n && s[i] >= 0x20 && s[i] < 0x40; i++) {
        if (s[i] >= '0' && s[i] <= '9') {
            if (sub)
                sm = sm * 10 + s[i] - '0';
            else if (np < 4)
                p[np] = (p[np] * 10 + s[i] - '0') % 100000;
        } else if (s[i] == ';')
            np++, sub = 0;
        else if (s[i] == ':')
            sub = 1, sm = 0;
    }
    if (i >= n)
        return n > 40 ? (int)n : 0;
    int m = np ? mods_of(p[1] ? p[1] : 1) : 0, sc = 0;
    switch (s[i]) {
    case 'A': sc = SDL_SCANCODE_UP; break;
    case 'B': sc = SDL_SCANCODE_DOWN; break;
    case 'C': sc = SDL_SCANCODE_RIGHT; break;
    case 'D': sc = SDL_SCANCODE_LEFT; break;
    case 'E': sc = SDL_SCANCODE_KP_5; break;
    case 'H': sc = SDL_SCANCODE_HOME; break;
    case 'F': sc = SDL_SCANCODE_END; break;
    case 'P': case 'Q': case 'R': case 'S': sc = SDL_SCANCODE_F1 + s[i] - 'P'; break;
    case 'Z': sc = SDL_SCANCODE_TAB; m = SHIFT; break;
    case 'M': case 'm':
        if (less)
            term_mouse(p[0], p[1], p[2], s[i] == 'M');
        break;
    case 'u':
        if (p[0] == 27)
            sc = SDL_SCANCODE_ESCAPE;
        else if (p[0] == 57443) {               /* Alt alone: 1 down, 3 up, 2 it was for the window */
            static int used;
            if (sm == 1 || (!sm && np))
                add_key(SDL_SCANCODE_LALT, DOWN, 0), used = 1;      /* in the row with the other keys */
            else if (used) {
                if (sm == 2)                    /* a key between: the program opens no menu */
                    add_key(SDL_SCANCODE_LCTRL, 0, 0);
                add_key(SDL_SCANCODE_LALT, UP, 0), used = 0;
            }
        }
        break;
    case '~': {
        static const struct { int n, sc; } v[] = {{1, SDL_SCANCODE_HOME}, {2, SDL_SCANCODE_INSERT}, {3, SDL_SCANCODE_DELETE}, {4, SDL_SCANCODE_END},
            {5, SDL_SCANCODE_PAGEUP}, {6, SDL_SCANCODE_PAGEDOWN}, {11, SDL_SCANCODE_F1}, {12, SDL_SCANCODE_F2}, {13, SDL_SCANCODE_F3}, {14, SDL_SCANCODE_F4},
            {15, SDL_SCANCODE_F5}, {17, SDL_SCANCODE_F6}, {18, SDL_SCANCODE_F7}, {19, SDL_SCANCODE_F8}, {20, SDL_SCANCODE_F9}, {21, SDL_SCANCODE_F10},
            {23, SDL_SCANCODE_F11}, {24, SDL_SCANCODE_F12}};
        for (size_t j = 0; j < sizeof v / sizeof *v; j++)
            if (v[j].n == p[0])
                sc = v[j].sc;
        break; }
    }
    if (sc)
        add_key(sc, m, 0);
    return i + 1;
}
static void input(int more)                     /* more: the rest of a sequence may still come */
{
    size_t i = 0;
    while (i < in_n) {
        uint8_t c = in[i];
        int m = 0, sc = 0;
        size_t left = in_n - i;
        if (c == 27) {
            if (left == 1) {
                if (more)
                    break;
                sc = SDL_SCANCODE_ESCAPE;
            } else if (in[i + 1] == '[') {
                int n = csi(in + i + 2, left - 2);
                if (!n && more)
                    break;
                i += n ? 2 + n : (int)left;
                continue;
            } else if (in[i + 1] == 'O') {
                if (left < 3) {
                    if (more)
                        break;
                } else {
                    csi(in + i + 2, 1);
                    i += 3;
                    continue;
                }
            } else {                            /* Alt and a key */
                m = ALT;
                c = in[++i];
            }
        }
        uint32_t ch = 0;
        if (sc)
            ;
        else if (c == 13 || c == 10)
            sc = SDL_SCANCODE_RETURN, m |= c == 10 ? CTRL : 0;
        else if (c == 9)
            sc = SDL_SCANCODE_TAB;
        else if (c == 127)
            sc = SDL_SCANCODE_BACKSPACE;
        else if (c == 8)
            sc = SDL_SCANCODE_BACKSPACE, m |= CTRL;
        else if (c == 27)
            sc = SDL_SCANCODE_ESCAPE;
        else if (c == 0)
            sc = SDL_SCANCODE_2, m |= CTRL;
        else if (c <= 26)
            sc = SDL_SCANCODE_A + c - 1, m |= CTRL;
        else if (c < 32)
            sc = (int[]){SDL_SCANCODE_BACKSLASH, SDL_SCANCODE_RIGHTBRACKET, SDL_SCANCODE_6, SDL_SCANCODE_MINUS}[c - 28], m |= CTRL;
        else {
            int n = c < 0x80 ? 1 : c < 0xe0 ? 2 : c < 0xf0 ? 3 : 4;
            if ((size_t)n > in_n - i) {
                if (more) {
                    i -= m ? 1 : 0;
                    break;
                }
                i = in_n;
                break;
            }
            ch = n == 1 ? c : c & (0xff >> (n + 1));
            for (int j = 1; j < n; j++)
                ch = ch << 6 | (in[i + j] & 63);
            i += n - 1;
            sc = us_scan(ch, &m);
        }
        i++;
        add_key(sc, m, ch);
        if (!ch && c < 128)
            keys[(key_in - 1) % KEYS].raw = c;
    }
    memmove(in, in + i, in_n - i);
    in_n -= i;
}
static void raw(int want)                       /* the program reads keys, or Ctrl+C belongs to the console */
{
    if (tty < 0 || want == reading)
        return;
    reading = want;
    struct termios t = tty_raw;
    if (!want)
        t.c_lflag |= ISIG;
    tcsetattr(tty, TCSANOW, &t);
}
static volatile sig_atomic_t breaks;
static void on_int(int s) { (void)s; breaks++; }

static void start_tty(void)
{
    struct winsize w;
    tty = getn("tty");
    if (!*get("tty") || !isatty(tty) || tcgetattr(tty, &tty_old)) {
        tty = -1;
        return;
    }
    tty_raw = tty_old;
    tty_raw.c_iflag &= ~(ICRNL | INLCR | IGNCR | IXON | ISTRIP | BRKINT);
    tty_raw.c_lflag &= ~(ICANON | ECHO | IEXTEN | ISIG);
    tty_raw.c_cc[VMIN] = 1;
    tty_raw.c_cc[VTIME] = 0;
    tty_raw.c_cc[VSUSP] = tty_raw.c_cc[VQUIT] = _POSIX_VDISABLE;
    struct termios t = tty_raw;
    t.c_lflag |= ISIG;
    tcsetattr(tty, TCSANOW, &t);
    if (!ioctl(tty, TIOCGWINSZ, &w) && w.ws_row && w.ws_col)
        R = w.ws_row, C = w.ws_col;
    if (R < 25 || C < 80) {
        o("\033[8;%d;%dt", R < 25 ? 25 : R, C < 80 ? 80 : C);
        flush_out();
        for (int i = 0; i < 20 && (R < 25 || C < 80); i++) {
            usleep(10000);
            if (!ioctl(tty, TIOCGWINSZ, &w) && w.ws_row)
                R = w.ws_row, C = w.ws_col;
        }
    }
    int row = R - 1, col = 0, busy = getn("behind");
    if (!busy) {                                /* where the cursor is; keys that come between are kept */
        o("\033[?6n");               /* with the sign ?: Shift+F3 sends the same as the plain answer */
        flush_out();
        long long end = now() + 500;
        while (now() < end) {
            struct pollfd p = {tty, POLLIN, 0};
            if (poll(&p, 1, 50) <= 0)
                continue;
            ssize_t n = read(tty, in + in_n, sizeof in - in_n);
            if (n <= 0)
                break;
            for (ssize_t i = 0; i < n; i++)     /* typed before the console was ours: Enter came as a line feed */
                if (in[in_n + i] == 10)
                    in[in_n + i] = 13;
            in_n += n;
            uint8_t *e = NULL;
            for (size_t i = 0; i + 1 < in_n; i++)
                if (in[i] == 27 && in[i + 1] == '[' && i + 2 < in_n && in[i + 2] == '?') {
                    int a, b, used = 0;
                    char tmp[24] = "";
                    memcpy(tmp, in + i, in_n - i < 23 ? in_n - i : 23);
                    int q = sscanf(tmp, "\033[?%d;%d%n", &a, &b, &used);
                    char *z = q == 2 && used ? strchr(tmp + used, 'R') : NULL;     /* some add the page */
                    if (z && strspn(tmp + used, ";0123456789") == (size_t)(z - tmp - used)) {
                        used = z + 1 - tmp;
                        row = a - 1, col = b - 1;
                        e = in + i;
                        memmove(e, e + used, in + in_n - (e + used));
                        in_n -= used;
                        break;
                    }
                }
            if (e)
                break;
        }
    }
    if (row < 25)
        T = 0;
    else
        T = row - 24;
    for (int r = 0; r < ROWS_MAX; r++)
        for (int c = 0; c < 80; c++)
            M[r][c] = T + r < row || (T + r == row && c < col) ? UNKNOWN : 0x0720;
    main_r = row, main_c = col < C ? col : 0;
    box->curset = (row - T) << 8 | (col < 80 ? col : 0);
}

/* ------------------------------------------------------------------ the window for graphics */
static Display *X;
static Window W;
static GC gc;
static Visual *vis;
static int depth, full, scale = 1, view_x, view_y, view_k = 1, win_w, win_h, focus, last_x = -1, last_y, hidden = -1, using_shm, grabbed;
static int src_w, src_h, at_x, at_y;
static Window console;                          /* the window of the console, found by its program */
static XImage *img;
static XShmSegmentInfo shm;
static Cursor blank;
static Atom a_del, a_proto, a_state, a_full, a_ping;
static unsigned drawn;
static int fails(Display *d, XErrorEvent *e) { (void)d; (void)e; return 0; }
static int shm_bad;
static int shm_fails(Display *d, XErrorEvent *e) { (void)d; (void)e; shm_bad = 1; return 0; }

static void free_image(void)
{
    if (!img)
        return;
    if (using_shm) {
        XShmDetach(X, &shm);
        XSync(X, False);
        shmdt(shm.shmaddr);
        img->data = NULL;
    }
    XDestroyImage(img);
    img = NULL;
}
static void make_image(int w, int h)
{
    free_image();
    using_shm = 0;
    if (XShmQueryExtension(X)) {
        img = XShmCreateImage(X, vis, depth, ZPixmap, NULL, &shm, w, h);
        if (img) {
            shm.shmid = shmget(IPC_PRIVATE, img->bytes_per_line * img->height, IPC_CREAT | 0600);
            shm.shmaddr = img->data = shm.shmid < 0 ? (char *)-1 : shmat(shm.shmid, 0, 0);
            shm.readOnly = False;
            shm_bad = shm.shmaddr == (char *)-1;
            if (!shm_bad) {
                int (*old)(Display *, XErrorEvent *) = XSetErrorHandler(shm_fails);
                XShmAttach(X, &shm);
                XSync(X, False);
                XSetErrorHandler(old);
            }
            if (shm.shmid >= 0)
                shmctl(shm.shmid, IPC_RMID, 0);
            if (!shm_bad) {
                using_shm = 1;
                return;
            }
            img->data = NULL;
            XDestroyImage(img);
        }
    }
    img = XCreateImage(X, vis, depth, ZPixmap, 0, malloc((size_t)w * h * 4), w, h, 32, 0);
}
static int factor(int w, int h)                 /* how often every point is drawn in the window */
{
    int k = scale;
    if (w <= 400 && h <= 300)
        k *= 2;
    return k;
}
static void place(void)
{
    if (full) {
        view_k = win_w / src_w < win_h / src_h ? win_w / src_w : win_h / src_h;
        if (view_k < 1)
            view_k = 1;
    } else
        view_k = factor(src_w, src_h);
    view_x = (win_w - src_w * view_k) / 2;
    view_y = (win_h - src_h * view_k) / 2;
    if (view_x < 0) view_x = 0;
    if (view_y < 0) view_y = 0;
}
static void fix_size(int w, int h)
{
    XSizeHints s = {.flags = PMinSize | PMaxSize | PPosition, .min_width = w, .max_width = w, .min_height = h, .max_height = h};
    s.x = at_x, s.y = at_y;
    if (full)
        s.flags = 0;
    if (!console)
        s.flags &= ~PPosition;
    XSetWMNormalHints(X, W, &s);
}
static void full_screen(int want)
{
    XEvent e = {.xclient = {.type = ClientMessage, .window = W, .message_type = a_state, .format = 32,
                            .data.l = {want ? 1 : 0, (long)a_full, 0, 1, 0}}};
    full = want;
    fix_size(src_w * factor(src_w, src_h), src_h * factor(src_w, src_h));
    XSendEvent(X, DefaultRootWindow(X), False, SubstructureRedirectMask | SubstructureNotifyMask, &e);
    XFlush(X);
}
static void find_console(void)
{
    Atom t, list = XInternAtom(X, "_NET_CLIENT_LIST", False), pid = XInternAtom(X, "_NET_WM_PID", False);
    int f;
    unsigned long n, more, m;
    unsigned char *d = NULL, *v;
    if (console || !getn("consolepid") || XGetWindowProperty(X, DefaultRootWindow(X), list, 0, 4096, False, XA_WINDOW, &t, &f, &n, &more, &d) != Success || !d)
        return;
    for (unsigned long i = 0; i < n && !console; i++) {
        Window w = ((Window *)(void *)d)[i];
        v = NULL;
        if (XGetWindowProperty(X, w, pid, 0, 1, False, XA_CARDINAL, &t, &f, &m, &more, &v) == Success && v) {
            if (m && *(long *)(void *)v == getn("consolepid"))
                console = w;
            XFree(v);
        }
    }
    XFree(d);
}
static int open_x(void)
{
    if (X)
        return 1;
    X = XOpenDisplay(NULL);
    if (!X)
        return 0;
    XSetErrorHandler(fails);
    fcntl(ConnectionNumber(X), F_SETFD, FD_CLOEXEC);
    vis = DefaultVisual(X, DefaultScreen(X));
    depth = DefaultDepth(X, DefaultScreen(X));
    a_del = XInternAtom(X, "WM_DELETE_WINDOW", False), a_proto = XInternAtom(X, "WM_PROTOCOLS", False);
    a_state = XInternAtom(X, "_NET_WM_STATE", False), a_full = XInternAtom(X, "_NET_WM_STATE_FULLSCREEN", False);
    a_ping = XInternAtom(X, "_NET_WM_PING", False);
    XkbSetDetectableAutoRepeat(X, True, NULL);
    char z[1] = {0};
    Pixmap p = XCreateBitmapFromData(X, DefaultRootWindow(X), z, 1, 1);
    XColor c = {0};
    blank = XCreatePixmapCursor(X, p, p, &c, &c, 0, 0);
    XFreePixmap(X, p);
    return 1;
}
static void in_front(void)                      /* "Always suspend", text in the console: is another window in front? */
{
    Atom t;
    int f;
    unsigned long n, more;
    unsigned char *d = NULL;
    if (!*get("display") || !open_x())
        return;
    if (!console)
        find_console();
    if (!console)
        return;
    if (!XGetWindowProperty(X, DefaultRootWindow(X), XInternAtom(X, "_NET_ACTIVE_WINDOW", False), 0, 1, False, XA_WINDOW, &t, &f, &n, &more, &d) && d && n == 1)
        suspended = *(Window *)d && *(Window *)d != console;
    if (d)
        XFree(d);
}
static void open_window(void)
{
    pthread_mutex_lock(&framelock);
    src_w = frame_w, src_h = frame_h;
    pthread_mutex_unlock(&framelock);
    if (!src_w || !src_h)
        return;
    if (!open_x())
        return;
    int iconic = 0;
    win_w = src_w * factor(src_w, src_h), win_h = src_h * factor(src_w, src_h);
    find_console();
    if (console) {
        XWindowAttributes wa;
        Window child;
        if (XGetWindowAttributes(X, console, &wa) && wa.map_state == IsViewable) {
            XTranslateCoordinates(X, console, DefaultRootWindow(X), 0, 0, &at_x, &at_y, &child);
            if (!getn("ownconsole"))
                at_x += 22 * scale, at_y += 22 * scale;
            int sw = DisplayWidth(X, DefaultScreen(X)), sh = DisplayHeight(X, DefaultScreen(X));
            if (at_x + win_w > sw) at_x = sw - win_w;
            if (at_y + win_h > sh - 60 * scale) at_y = sh - 60 * scale - win_h;
            if (at_x < 0) at_x = 0;
            if (at_y < 24 * scale) at_y = 24 * scale;
        } else {                                /* started or made minimized: so is the picture */
            iconic = 1;
            at_x = (DisplayWidth(X, DefaultScreen(X)) - win_w) / 2;
            at_y = (DisplayHeight(X, DefaultScreen(X)) - 60 * scale - win_h) / 2;
        }
    }
    XSetWindowAttributes a = {.background_pixel = BlackPixel(X, DefaultScreen(X)), .bit_gravity = NorthWestGravity,
        .event_mask = KeyPressMask | KeyReleaseMask | ButtonPressMask | ButtonReleaseMask | PointerMotionMask | LeaveWindowMask | ExposureMask |
                      StructureNotifyMask | FocusChangeMask};
    W = XCreateWindow(X, DefaultRootWindow(X), at_x, at_y, win_w, win_h, 0, depth, InputOutput, vis, CWBackPixel | CWBitGravity | CWEventMask, &a);
    gc = XCreateGC(X, W, 0, NULL);
    const char *t = get("title");
    XChangeProperty(X, W, XInternAtom(X, "_NET_WM_NAME", False), XInternAtom(X, "UTF8_STRING", False), 8, PropModeReplace, (const unsigned char *)t, strlen(t));
    Xutf8SetWMProperties(X, W, t, t, NULL, 0, NULL, NULL, NULL);
    XClassHint ch = {(char *)"ntvdm.exe", (char *)"ntvdm.exe"};
    XSetClassHint(X, W, &ch);
    XWMHints hi = {.flags = InputHint | StateHint, .input = True, .initial_state = iconic ? IconicState : NormalState};
    XSetWMHints(X, W, &hi);
    long pid = getpid();
    XChangeProperty(X, W, XInternAtom(X, "_NET_WM_PID", False), XA_CARDINAL, 32, PropModeReplace, (unsigned char *)&pid, 1);
    Atom ps[] = {a_del, a_ping};
    XSetWMProtocols(X, W, ps, 2);
    if (*get("icon")) {                         /* width, height, points: long numbers, made by dosrun.py */
        FILE *f = fopen(get("icon"), "rbe");
        static long ic[8192];
        size_t n = f ? fread(ic, sizeof *ic, 8192, f) : 0;
        if (f)
            fclose(f);
        if (n > 2)
            XChangeProperty(X, W, XInternAtom(X, "_NET_WM_ICON", False), XA_CARDINAL, 32, PropModeReplace, (unsigned char *)ic, n);
    }
    full = getn("full");
    if (full)
        XChangeProperty(X, W, a_state, XA_ATOM, 32, PropModeReplace, (unsigned char *)&a_full, 1);
    fix_size(win_w, win_h);
    hidden = -1;
    if (iconic)
        XMapWindow(X, W);
    else
        XMapRaised(X, W);
    place();
    drawn = 0;
    if (console && getn("ownconsole"))          /* the console window was opened for this program only: the picture takes its place */
        XWithdrawWindow(X, console, DefaultScreen(X));
    XFlush(X);
}
static void ungrab(void)
{
    if (grabbed)
        XUngrabPointer(X, CurrentTime);
    grabbed = 0;
}
static void close_window(void)
{
    if (!W)
        return;
    ungrab();
    free_image();
    XFreeGC(X, gc);
    XDestroyWindow(X, W);
    if (console && getn("ownconsole"))
        XMapRaised(X, console);
    XSync(X, False);
    W = 0;
    focus = 0;
}
static void draw(int all)
{
    if (!W || (drawn == frame_nr && !all))
        return;
    pthread_mutex_lock(&framelock);
    drawn = frame_nr;
    if (!frame) {
        pthread_mutex_unlock(&framelock);
        return;
    }
    if (frame_w != src_w || frame_h != src_h) {
        src_w = frame_w, src_h = frame_h;
        if (!full) {
            win_w = src_w * factor(src_w, src_h), win_h = src_h * factor(src_w, src_h);
            fix_size(win_w, win_h);
            XResizeWindow(X, W, win_w, win_h);
        }
        place();
        XClearWindow(X, W);
    }
    int k = view_k, iw = src_w * k, ih = src_h * k;
    if (!img || img->width != iw || img->height != ih)
        make_image(iw, ih);
    if (img && img->data && img->bits_per_pixel == 32) {
        for (int y = 0; y < src_h; y++) {
            const uint32_t *s = frame + y * src_w;
            uint32_t *q = (uint32_t *)(img->data + (size_t)y * k * img->bytes_per_line);
            if (k == 1)
                memcpy(q, s, src_w * 4);
            else
                for (int x = 0, i = 0; x < src_w; x++)
                    for (int j = 0; j < k; j++)
                        q[i++] = s[x];
            for (int j = 1; j < k; j++)
                memcpy((char *)q + (size_t)j * img->bytes_per_line, q, iw * 4);
        }
    }
    pthread_mutex_unlock(&framelock);
    if (!img || !img->data)
        return;
    if (using_shm)
        XShmPutImage(X, W, gc, img, 0, 0, view_x, view_y, iw, ih, False);
    else
        XPutImage(X, W, gc, img, 0, 0, view_x, view_y, iw, ih);
    XSync(X, False);
}
static int hid(KeyCode kc)                      /* where the key is -> SDL's number (USB) */
{
    static const uint8_t v[] = {0, 41, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 45, 46, 42, 43, 20, 26, 8, 21, 23, 28, 24, 12, 18, 19, 47, 48, 40, 224, 4, 22,
        7, 9, 10, 11, 13, 14, 15, 51, 52, 53, 225, 49, 29, 27, 6, 25, 5, 17, 16, 54, 55, 56, 229, 85, 226, 44, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 83,
        71, 95, 96, 97, 86, 92, 93, 94, 87, 89, 90, 91, 98, 99, 0, 0, 100, 68, 69, 135, 0, 0, 138, 0, 139, 0, 88, 228, 84, 70, 230, 0, 74, 82, 75, 80, 79, 77,
        81, 78, 73, 76};
    int e = kc - 8;
    return e >= 0 && e < (int)sizeof v ? v[e] : 0;
}
static int key_of(XKeyEvent *e)                 /* letters by what stands on the key, so that every layout works */
{
    KeySym s = XkbKeycodeToKeysym(X, e->keycode, XkbGroupForCoreState(e->state), 0);
    int m = 0, sc = s < 127 ? us_scan((uint32_t)s, &m) : 0;
    if (sc && !m)
        return sc;
    return hid(e->keycode);
}
static int ending;                              /* the question "End Now" is on the screen */
static void ask_end(void)
{
    if (ending)
        return;
    if (!getn("warn") || !*get("asker"))
        _exit(1);
    pid_t p = fork();
    if (!p) {
        char w[32];
        snprintf(w, sizeof w, "%lu", (unsigned long)W);
        int n = open("/dev/null", O_RDWR);
        dup2(n, 0), dup2(n, 1), dup2(n, 2);
        unsetenv("SDL_VIDEODRIVER");
        unsetenv("XDG_CONFIG_HOME");
        unsetenv("XDG_DATA_HOME");
        setenv("HOME", get("home"), 1);
        execl(get("asker"), get("asker"), "ending", get("title"), w, (char *)NULL);
        _exit(3);
    }
    ending = p;
}
static void window_events(void)
{
    static uint8_t down[256];
    XEvent e;
    while (X && XPending(X)) {
        XNextEvent(X, &e);
        if (e.xany.window != W)
            continue;
        switch (e.type) {
        case Expose:
            if (!e.xexpose.count)
                draw(1);
            break;
        case ConfigureNotify:
            if (win_w != e.xconfigure.width || win_h != e.xconfigure.height) {
                win_w = e.xconfigure.width, win_h = e.xconfigure.height;
                place();
                XClearWindow(X, W);
                draw(1);
            }
            break;
        case ClientMessage:
            if (e.xclient.message_type != a_proto)
                break;
            if ((Atom)e.xclient.data.l[0] == a_del)
                ask_end();
            else if ((Atom)e.xclient.data.l[0] == a_ping) {
                e.xclient.window = DefaultRootWindow(X);
                XSendEvent(X, DefaultRootWindow(X), False, SubstructureRedirectMask | SubstructureNotifyMask, &e);
            }
            break;
        case FocusIn:
            focus = 1;
            suspended = 0;
            break;
        case FocusOut:
            focus = 0;
            suspended = getn("suspend");
            ungrab();
            for (int i = 0; i < 256; i++)
                if (down[i])
                    push_key(i, 0), down[i] = 0;
            break;
        case KeyPress: {
            char b[16] = "";
            KeySym s;
            int n = XLookupString(&e.xkey, b, sizeof b, &s, NULL), sc = key_of(&e.xkey), m = 0;
            if ((s == XK_Return || s == XK_KP_Enter) && e.xkey.state & Mod1Mask && getn("altenter")) {
                if (!down[sc])
                    full_screen(!full);
                down[sc] = 0;
                break;
            }
            if (n == 1 && b[0] > 32 && b[0] < 127 && !(e.xkey.state & (ControlMask | Mod1Mask))) {
                int want = us_scan(b[0], &m), shift = !!(e.xkey.state & ShiftMask);
                if (want && (want != sc || (!!m != shift && !(e.xkey.state & LockMask))) && (sc < SDL_SCANCODE_KP_DIVIDE || sc > SDL_SCANCODE_KP_PERIOD)) {
                    if (shift) push_key(SDL_SCANCODE_LSHIFT, 0);
                    if (m) push_key(SDL_SCANCODE_LSHIFT, 1);
                    push_key(want, 1), push_key(want, 0);
                    if (m) push_key(SDL_SCANCODE_LSHIFT, 0);
                    if (shift) push_key(SDL_SCANCODE_LSHIFT, 1);
                    break;
                }
            }
            if (sc)
                down[sc] = 1, push_key(sc, 1);
            break; }
        case KeyRelease: {
            int sc = key_of(&e.xkey);
            if (sc && down[sc])
                down[sc] = 0, push_key(sc, 0);
            break; }
        case MotionNotify: {
            while (XCheckTypedWindowEvent(X, W, MotionNotify, &e))
                ;
            int x = (e.xmotion.x - view_x) / view_k, y = (e.xmotion.y - view_y) / view_k;
            x = x < 0 ? 0 : x >= src_w ? src_w - 1 : x, y = y < 0 ? 0 : y >= src_h ? src_h - 1 : y;
            if (captured && grabbed) {
                int cx = win_w / 2, cy = win_h / 2, dx = e.xmotion.x - cx, dy = e.xmotion.y - cy;
                if (dx || dy) {
                    push_mouse(SDL_MOUSEMOTION, x, y, dx, dy, 0);
                    XWarpPointer(X, None, W, 0, 0, 0, 0, cx, cy);
                }
                break;
            }
            if (last_x < 0)
                last_x = x, last_y = y;
            push_mouse(SDL_MOUSEMOTION, x, y, x - last_x, y - last_y, 0);
            last_x = x, last_y = y;
            break; }
        case ButtonPress:
        case ButtonRelease: {
            int b = e.xbutton.button, x = (e.xbutton.x - view_x) / view_k, y = (e.xbutton.y - view_y) / view_k;
            if (b > 3)
                break;
            push_mouse(e.type == ButtonPress ? SDL_MOUSEBUTTONDOWN : SDL_MOUSEBUTTONUP, x, y, 0, 0, b);
            break; }
        }
    }
    if (!W)
        return;
    if (captured && focus && !grabbed) {
        if (XGrabPointer(X, W, False, ButtonPressMask | ButtonReleaseMask | PointerMotionMask, GrabModeAsync, GrabModeAsync, W, blank, CurrentTime) == GrabSuccess) {
            grabbed = 1;
            XWarpPointer(X, None, W, 0, 0, 0, 0, win_w / 2, win_h / 2);
        }
    } else if (!captured && grabbed)
        ungrab();
    int hide = !pointer_shown || full || captured;
    if (hide != hidden) {
        hidden = hide;
        if (hide)
            XDefineCursor(X, W, blank);
        else
            XUndefineCursor(X, W);
        XFlush(X);
    }
}

/* ------------------------------------------------------------------ the thread */
static void leave_typed(void)                   /* what the program has not read is for the Command Prompt */
{
    char b[8192];
    size_t n = 0;
    if (tty < 0 || !*get("typed"))
        return;
    uint16_t h = *(volatile uint16_t *)(mem + 0x41a), t = *(volatile uint16_t *)(mem + 0x41c);
    for (; h != t && h >= 0x1e && h < 0x3e && n < 64; h = h + 2 >= 0x3e ? 0x1e : h + 2) {
        uint8_t c = mem[0x400 + h];
        if (c >= 32 && c < 127)
            b[n++] = c;
        else if (c == 13 || c == 9)
            b[n++] = c;
        else if (c == 8)
            b[n++] = 127;
    }
    for (; key_out != key_in && n < sizeof b - 4; key_out++) {
        struct key k = keys[key_out % KEYS];
        if (k.ch && k.ch < 0x80)
            b[n++] = k.ch;
        else if (k.ch && k.ch < 0x800)
            b[n++] = 0xc0 | k.ch >> 6, b[n++] = 0x80 | (k.ch & 63);
        else if (k.raw == 13 || k.raw == 9 || k.raw == 127)
            b[n++] = k.raw;
    }
    for (size_t i = 0; i < in_n && n < sizeof b; i++)
        if (in[i] != 27 && (in[i] >= 32 || in[i] == 13 || in[i] == 9))
            b[n++] = in[i] == 10 ? 13 : in[i];
    if (!n)
        return;
    int f = open(get("typed"), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (f >= 0) {
        if (write(f, b, n) < 0)
            unlink(get("typed"));
        close(f);
    }
}
static void done(int state, int rc)
{
    int f = open(get("result"), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (f >= 0) {
        dprintf(f, "%d %d\n%s\n", state, rc, fault);
        close(f);
    }
}
static uint32_t at(uint16_t off) { return box->linear - 0x110 + off; }

static void begin(void)                         /* tell VDM.COM what to start */
{
    uint32_t p = at(box->pscreen);
    const char *d = get("dir"), *t = get("tail"), *e = get("env");
    put(p, d, strlen(d), 500);
    put(p + 512, get("prog"), strlen(get("prog")), 500);
    put(p + 1024, get("stdin"), strlen(get("stdin")), 500);
    put(p + 1536, get("stdout"), strlen(get("stdout")), 500);
    put(p + 2048, get("stderr"), strlen(get("stderr")), 500);
    size_t n = strlen(t);
    mem[p + 2560] = n > 126 ? 126 : n;
    put(p + 2561, t, n, 127);
    n = strlen(e);                              /* lines, each a variable */
    if (n && n < ENV_ROOM - 4) {
        size_t q = 0;
        for (size_t i = 0; i < n; i++)
            mem[p + 3584 + q++] = e[i] == '\n' ? 0 : e[i];
        if (mem[p + 3584 + q - 1])
            mem[p + 3584 + q++] = 0;
        mem[p + 3584 + q++] = 0;
        mem[p + 3584 + q++] = 0;
        mem[p + 3584 + q++] = 0;
        box->envlen = q;
    }
    box->drive = get("drive")[0] - 'A';
    box->polls = getn("idle") == 0;
    if (getn("idle"))
        box->limit = 100 + (100 - getn("idle")) * 60;
    box->vlines = getn("lines");
    box->conv = getn("conv");
    box->xms = getn("xms");
    box->ems = getn("ems") / 16;
    __sync_synchronize();
    box->state = 2;
}

static void *watch(void *u)
{
    (void)u;
    long long t0 = now(), text_since = 0, last_want = 0, last_draw = 0, last_audio = 0, last_front = 0;
    uint32_t wants = 0;
    int marked = 0, breaks_done = 0;
    prctl(PR_SET_NAME, "screen");
    usleep(60000);
    while (!find_box()) {
        if (now() - t0 > 30000) {
            done(9, 0);
            _exit(9);
        }
        usleep(3000);
    }
    struct sigaction sa = {.sa_handler = on_int};
    sigaction(SIGINT, &sa, NULL);
    signal(SIGTSTP, SIG_IGN);
    signal(SIGQUIT, SIG_IGN);
    start_tty();
    begin();
    box->sync = tty >= 0;
    for (;;) {
        int st = box->state;
        long long t = now();
        if (st >= 4) {
            if (W)
                close_window();
            if (st == 4)
                show(1);
            else
                leave_alt();
            if (tty >= 0) {
                set_attr(7);
                o("%s%s", cursor_on ? "" : "\033[?25h", mouse_on ? "\033[?1006l\033[?1002l" : "");
                flush_out();
                tcsetattr(tty, TCSANOW, &tty_old);
            }
            leave_typed();
            done(st, box->rc);
            fflush(NULL);
            _exit(0);
        }
        if (box->graph && *get("display")) {
            text_since = 0;
            if (!inwindow) {
                inwindow = 1;
                suspended = 0;
                SDL_Event e = {.window = {.type = SDL_WINDOWEVENT, .windowID = win_id(), .event = SDL_WINDOWEVENT_EXPOSED}};
                SDL_PushEvent(&e);
                leave_alt();
                if (tty >= 0)
                    flush_out();
            }
            if (!W && frame)
                open_window();
        } else if (inwindow) {
            if (!text_since)
                text_since = t;
            if (t - text_since > 500 && tty >= 0) {    /* text again, and it stays so */
                close_window();
                inwindow = 0;
                memset(M, 0xff, sizeof M);
                flat = 1;
                for (int r = 0; r < ROWS_MAX; r++)     /* everything is painted anew */
                    for (int c = 0; c < 80; c++)
                        M[r][c] = 0xfffe;
            }
        }
        if (W) {
            window_events();
            if (t - last_draw >= 14) {
                draw(0);
                last_draw = t;
            }
        }
        if (!inwindow) {
            show(0);
            if (t - last_front > 300 && have_first && getn("suspend")) {
                in_front();
                last_front = t;
            }
        }
        if (box->wants != wants || box->inwait) {
            wants = box->wants;
            last_want = t;
        }
        resting = box->inwait || box->idle;
        if (tty >= 0 && !inwindow && !getn("nokeys")) {
            raw(t - last_want < 250 || box->key9);
            if (reading) {
                struct pollfd p = {tty, POLLIN, 0};
                if (poll(&p, 1, 0) > 0) {
                    if (p.revents & POLLIN && in_n < sizeof in - 256) {
                        ssize_t n = read(tty, in + in_n, sizeof in - in_n);
                        if (n > 0) {
                            in_n += n;
                            input(1);
                        }
                    } else if (p.revents & (POLLHUP | POLLERR))
                        _exit(1);
                } else if (in_n)
                    input(0);
            }
            if (box->mouse != mouse_on) {
                mouse_on = box->mouse;
                o(mouse_on ? "\033[?1002h\033[?1006h" : "\033[?1006l\033[?1002l");
                flush_out();
            }
            if (!marked && *get("mark")) {              /* for paneless-console: Alt, Esc and the mouse are the program's; X asks first */
                int f = open(get("mark"), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0600);
                if (f >= 0) {
                    dprintf(f, "%d %d %d\n", getpid(), getn("warn") ? 1 : 0, getn("altenter") ? 1 : 0);
                    close(f);
                }
                marked = 1;
            }
        }
        if (breaks != breaks_done) {                    /* Ctrl+C while it reads no keys */
            breaks_done = breaks;
            box->brk = 1;
        }
        send_keys();
        if (t - last_audio > (real_dev ? 200 : 20)) {
            audio_watch();
            last_audio = t;
        }
        if (ending) {
            int s;
            if (waitpid(ending, &s, WNOHANG) == ending) {
                ending = 0;
                if (!WIFEXITED(s) || WEXITSTATUS(s))
                    _exit(1);
            }
        }
        int nap = W ? 5 : key_in != key_out ? 4 : resting && t - last_want >= 0 ? 15 : 8;
        struct pollfd p[2] = {{reading ? tty : -1, POLLIN, 0}, {W ? ConnectionNumber(X) : -1, POLLIN, 0}};
        poll(p, 2, nap);
    }
    return NULL;
}

/* ------------------------------------------------------------------ start */
static void glyphs(void)
{
    static const uint16_t low[32] = {0x20, 0x263a, 0x263b, 0x2665, 0x2666, 0x2663, 0x2660, 0x2022, 0x25d8, 0x25cb, 0x25d9, 0x2642, 0x2640, 0x266a, 0x266b, 0x263c,
        0x25ba, 0x25c4, 0x2195, 0x203c, 0xb6, 0xa7, 0x25ac, 0x21a8, 0x2191, 0x2193, 0x2192, 0x2190, 0x221f, 0x2194, 0x25b2, 0x25bc};
    iconv_t i = iconv_open("UTF-32LE", *get("codepage") ? get("codepage") : "CP437");
    for (int c = 0; c < 256; c++) {
        glyph[c] = c < 32 ? low[c] : c == 127 ? 0x2302 : c;
        if (c > 127 && i != (iconv_t)-1) {
            char b = c, *p = &b;
            size_t n = 1, m = 4;
            uint32_t g = '?';
            char *q = (char *)&g;
            iconv(i, &p, &n, &q, &m);
            glyph[c] = g;
        }
    }
    if (i != (iconv_t)-1)
        iconv_close(i);
}
__attribute__((constructor)) static void start(void)
{
    const char *f = getenv("DOSVIEW");
    if (!f)
        return;
    int d = open(f, O_RDONLY | O_CLOEXEC);
    struct stat s;
    if (d < 0 || fstat(d, &s) || s.st_size > 1 << 20)
        return;
    conf = calloc(1, s.st_size + 1);
    conf_len = conf ? read(d, conf, s.st_size) : 0;
    close(d);
    unsetenv("DOSVIEW");
    prctl(PR_SET_PDEATHSIG, SIGKILL);           /* never without the program that restores the console */
    snprintf(root, sizeof root, "%s", get("root"));
    scale = getn("scale") == 2 ? 2 : 1;
    glyphs();
    on = 1;
    pthread_t t;
    pthread_attr_t a;
    pthread_attr_init(&a);
    pthread_attr_setstacksize(&a, 1 << 20);
    sigset_t all, old;
    sigfillset(&all);
    pthread_sigmask(SIG_SETMASK, &all, &old);
    pthread_create(&t, &a, watch, NULL);
    pthread_detach(t);
    pthread_sigmask(SIG_SETMASK, &old, NULL);
}
