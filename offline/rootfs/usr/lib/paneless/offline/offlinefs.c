/* offlinefs - the network folders of a user, each under one path that stays the same whether its server is there or not.
 *
 *   offlinefs MOUNTPOINT          (libfuse3, started by offlined.py; commands on standard input, events on standard output, one line each)
 *
 * MOUNTPOINT/SERVER/share/...: while the share is online everything goes to the real folder (GVfs' path of the smb:// mount). While it is offline
 * everything goes to the user's own cache, a plain tree of files. When the server goes away in the middle of an operation, the operation waits until
 * offlined.py has looked, and is then done in the cache. What is changed offline is marked (extended attribute "user.offline.dirty") before the
 * change; what is deleted or renamed offline is written to a journal before it is done. offlined.py brings both to the server later.
 *
 * Files that are written while online are written into a second copy as well (shadow), when they belong to the offline files: a cable pulled in the
 * middle of a save carries on there and nothing of it is lost.
 *
 * Commands:  share ID SERVER SHARE LIVE CACHE TMP JOURNAL AUTO   live ID PATH   auto ID 0|1   off ID   on ID COUNT   still ID   drop ID   trim ID BYTES
 * Events:    ready | opened ID PATH (AUTO) | trouble ID | slow ID | changed ID COUNT PATH | look ID PATH | on ID | busy ID COUNT HANDLES | off ID | trimmed ID
 * Words are separated by blanks; blank, %, and control characters in them are written %XX.
 *
 * Build: gcc -O2 -Wall -o offlinefs offlinefs.c $(pkg-config --cflags --libs fuse3) -lpthread
 */
#define FUSE_USE_VERSION 31
#define _GNU_SOURCE
#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <fuse3/fuse.h>
#include <ftw.h>
#include <limits.h>
#include <linux/fs.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/xattr.h>
#include <time.h>
#include <unistd.h>

#define DIRTY "user.offline.dirty"        /* "1": changed here, not yet on the server; "2": saved on the server and here, not yet compared */
#define BASE "user.offline.base"          /* "size seconds": the server's version this copy came from */
#define RO "user.offline.ro"              /* the server did not let us write */
#define CUT "user.offline.cut"            /* the server went away while this was being saved: a part of it may lie there */
#define PIN "user.offline.pin"            /* folder whose new files belong to the offline files */
#define MAXSH 64
#define SLOW 3                            /* seconds after which offlined.py looks whether the server still answers */
#define BIG (512LL << 20)                 /* no second copy of larger files */

struct share {
  int used, online, asked, told_slow, automatic;
  unsigned answer, handles;               /* handles open on the cache */
  unsigned long count;                    /* changes made offline */
  char *id, *server, *name, *live, *cache, *tmp, *journal;
};

struct h {
  pthread_mutex_t m;
  struct share *s;
  char *rel, *tmp;
  int fd, live, shadow, noshadow, write, wrote, fresh, append;
  struct stat st;
};

static struct share sh[MAXSH];
static pthread_rwlock_t shl = PTHREAD_RWLOCK_INITIALIZER;        /* the table: names and paths never change while used */
static pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER, out = PTHREAD_MUTEX_INITIALIZER, jm = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t c = PTHREAD_COND_INITIALIZER;
static struct { struct share *s; time_t at; } ops[256];
static time_t born;
static char *mountpoint;

static time_t now (void) { struct timespec t; clock_gettime (CLOCK_MONOTONIC, &t); return t.tv_sec; }

/* ---------------------------------------------------------------- talking to offlined.py */
static char *
esc (const char *s)
{
  char *r = malloc (strlen (s) * 3 + 1), *q = r;
  for (; *s; s++)
    if ((unsigned char) *s <= ' ' || *s == '%' || *s == 127)
      q += sprintf (q, "%%%02X", (unsigned char) *s);
    else
      *q++ = *s;
  *q = 0;
  return r;
}

static char *
unesc (const char *s)
{
  char *r = malloc (strlen (s) + 1), *q = r;
  unsigned v;
  while (*s)
    if (*s == '%' && isxdigit ((unsigned char) s[1]) && isxdigit ((unsigned char) s[2]) && sscanf (s + 1, "%2x", &v) == 1) {
      *q++ = v;
      s += 3;
    } else
      *q++ = *s++;
  *q = 0;
  return r;
}

static void
say (const char *f, ...)
{
  va_list a;
  pthread_mutex_lock (&out);
  va_start (a, f);
  vprintf (f, a);
  va_end (a);
  putchar ('\n');
  fflush (stdout);
  pthread_mutex_unlock (&out);
}

static void
changed (struct share *s, const char *rel)
{
  char *e = esc (rel);
  pthread_mutex_lock (&m);
  unsigned long n = ++s->count;
  pthread_mutex_unlock (&m);
  say ("changed %s %lu %s", s->id, n, e);
  free (e);
}

static void
look (struct share *s, const char *rel)
{
  char *e = esc (rel);
  say ("look %s %s", s->id, e);
  free (e);
}

/* ---------------------------------------------------------------- finding things */
/* the share of a path; *rel is what follows ("" for the share itself), no leading slash */
static struct share *
find (const char *path, const char **rel)
{
  const char *a = path + 1, *b = strchr (a, '/'), *e;
  struct share *r = NULL;
  if (!b)
    return NULL;
  e = strchrnul (b + 1, '/');
  pthread_rwlock_rdlock (&shl);
  for (int i = 0; i < MAXSH && !r; i++)
    if (sh[i].used && strlen (sh[i].server) == (size_t) (b - a) && !strncasecmp (sh[i].server, a, b - a)
        && strlen (sh[i].name) == (size_t) (e - b - 1) && !strncasecmp (sh[i].name, b + 1, e - b - 1))
      r = &sh[i];
  pthread_rwlock_unlock (&shl);
  if (r && rel)
    *rel = *e ? e + 1 : "";
  return r;
}

static int
join (char *buf, const char *top, const char *rel)
{
  return snprintf (buf, PATH_MAX, *rel ? "%s/%s" : "%s%s", top, rel) >= PATH_MAX ? -ENAMETOOLONG : 0;
}

/* In the cache upper and lower case are the same, as on the server */
static int
cache_path (char *buf, struct share *s, const char *rel)
{
  struct stat st;
  int r = join (buf, s->cache, rel);
  if (r || !*rel || lstat (buf, &st) == 0)
    return r;
  char done[PATH_MAX], *copy = strdup (rel), *save = NULL;
  strcpy (done, s->cache);
  for (char *w = strtok_r (copy, "/", &save); w; w = strtok_r (NULL, "/", &save)) {
    size_t n = strlen (done);
    char pick[NAME_MAX + 1];
    if (n + strlen (w) + 2 > PATH_MAX || strlen (w) > NAME_MAX) {
      free (copy);
      return -ENAMETOOLONG;
    }
    strcpy (pick, w);
    sprintf (done + n, "/%s", w);
    if (lstat (done, &st) != 0) {
      done[n] = 0;
      DIR *d = opendir (done);
      struct dirent *e;
      while (d && (e = readdir (d)))
        if (!strcasecmp (e->d_name, w)) {
          strcpy (pick, e->d_name);
          break;
        }
      if (d)
        closedir (d);
      sprintf (done + n, "/%s", pick);
    }
  }
  free (copy);
  strcpy (buf, done);
  return 0;
}

/* ---------------------------------------------------------------- is the server still there? */
static int
gone (int e)
{
  switch (-e) {
  case EIO: case ENOTCONN: case ETIMEDOUT: case EHOSTDOWN: case EHOSTUNREACH: case ENETUNREACH: case ENETDOWN: case ECONNRESET: case ECONNABORTED:
  case ECONNREFUSED: case ENODEV: case ESTALE: case EPIPE: case ENXIO:
    return 1;
  }
  return 0;
}

/* "no such file" may mean that GVfs has no such mount any more */
static int
failed (struct share *s, int e)
{
  struct stat st;
  return gone (e) || ((e == -ENOENT || e == -EACCES || e == -ENOTDIR) && stat (s->live, &st) != 0 && errno != EACCES);
}

/* ask offlined.py and wait for its word; 1: the share is offline now, do it in the cache */
static int
trouble (struct share *s)
{
  struct timespec t;
  int r;
  clock_gettime (CLOCK_REALTIME, &t);
  t.tv_sec += 30;
  pthread_mutex_lock (&m);
  if (s->online) {
    unsigned a = s->answer;
    if (!s->asked) {
      s->asked = 1;
      say ("trouble %s", s->id);
    }
    while (s->online && s->answer == a && pthread_cond_timedwait (&c, &m, &t) == 0);
    if (s->answer == a)
      s->asked = 0;
  }
  r = !s->online;
  pthread_mutex_unlock (&m);
  return r;
}

static int
is_online (struct share *s)
{
  pthread_mutex_lock (&m);
  int r = s->online;
  pthread_mutex_unlock (&m);
  return r;
}

static int
begin (struct share *s)
{
  int i;
  pthread_mutex_lock (&m);
  for (i = 0; i < 256 && ops[i].s; i++);
  if (i < 256) {
    ops[i].s = s;
    ops[i].at = now ();
  }
  pthread_mutex_unlock (&m);
  return i;
}

static void
done (int i)
{
  int e = errno;
  pthread_mutex_lock (&m);
  if (i < 256)
    ops[i].s = NULL;
  pthread_mutex_unlock (&m);
  errno = e;
}

static void *
watch (void *_)
{
  for (;;) {
    usleep (500000);
    pthread_mutex_lock (&m);
    for (int i = 0; i < 256; i++) {
      struct share *s = ops[i].s;
      if (s && s->online && now () - ops[i].at >= SLOW && now () - s->told_slow >= SLOW) {
        s->told_slow = now ();
        say ("slow %s", s->id);
      }
    }
    pthread_mutex_unlock (&m);
  }
  return NULL;
}

/* ---------------------------------------------------------------- one operation, on the server or in the cache */
typedef int (*act) (struct share *s, const char *rel, const char *real, int live, void *arg);

static int
run (const char *path, act f, void *arg)
{
  char real[PATH_MAX];
  const char *rel;
  struct share *s = find (path, &rel);
  int r;
  if (!s)
    return -ENOENT;
  for (int turn = 0; turn < 3 && is_online (s); turn++) {
    if ((r = join (real, s->live, rel)))
      return r;
    int o = begin (s);
    r = f (s, rel, real, 1, arg);
    if (r < 0 && failed (s, r)) {
      done (o);
      if (!trouble (s)) {
        if (turn)
          return gone (r) ? r : -EIO;
        continue;                                          /* the server is there: once more, the connection may be a new one */
      }
      break;
    }
    done (o);
    return r;
  }
  if (is_online (s))
    return -EIO;
  if ((r = cache_path (real, s, rel)))
    return r;
  return f (s, rel, real, 0, arg);
}

#define R(x) ((x) < 0 ? -errno : 0)

static int
has (const char *real, const char *attr)
{
  return getxattr (real, attr, NULL, 0) >= 0;
}

/* changed while offline: the only copy of that change */
static int
changed_here (const char *real)
{
  char v[8];
  return getxattr (real, DIRTY, v, sizeof v) > 0 && v[0] == '1';
}

static int
parent_ro (const char *real)
{
  char *p = strdup (real), *q = strrchr (p, '/');
  int r = 0;
  if (q) {
    *q = 0;
    r = has (p, RO);
  }
  free (p);
  return r;
}

static int
bad_name (const char *rel)
{
  return strpbrk (strrchr (rel, '/') ? strrchr (rel, '/') : rel, "\\:*?\"<>|") != NULL;
}

/* written down before it is done; two names for a renamed file */
static int
journal (struct share *s, const char *rel)
{
  char *e = esc (rel), line[PATH_MAX * 3 + 8];
  int r = 0, n = snprintf (line, sizeof line, "D %s\n", e);
  free (e);
  pthread_mutex_lock (&jm);
  int fd = open (s->journal, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC, 0600);
  if (fd < 0 || write (fd, line, n) != n || fdatasync (fd) != 0)
    r = errno ? -errno : -EIO;
  if (fd >= 0)
    close (fd);
  pthread_mutex_unlock (&jm);
  return r;
}

static int
mark (const char *real)
{
  return setxattr (real, DIRTY, "1", 1, 0) < 0 ? -errno : 0;
}

/* a new file or folder in one that is always available offline: so is it (the double arrow on its icon) */
static void
inherit (const char *real)
{
  char *p = strdup (real);
  *strrchr (p, '/') = 0;
  if (has (p, PIN))
    setxattr (real, PIN, "1", 1, 0);
  else
    removexattr (real, PIN);
  free (p);
}

/* ---------------------------------------------------------------- the file system */
static void
own (struct stat *st)
{
  st->st_uid = getuid ();
  st->st_gid = getgid ();
}

static int
a_getattr (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  struct stat *st = arg;
  if (lstat (real, st) < 0)
    return -errno;
  own (st);
  st->st_mode |= S_IRUSR | (S_ISDIR (st->st_mode) ? S_IXUSR : 0);
  if (!live && has (real, RO))
    st->st_mode &= ~0222;
  return 0;
}

static struct h *H (struct fuse_file_info *fi) { return (struct h *) (uintptr_t) fi->fh; }

static int
fs_getattr (const char *path, struct stat *st, struct fuse_file_info *fi)
{
  const char *b = strchr (path + 1, '/');
  memset (st, 0, sizeof *st);
  if (!b) {
    int ok = !path[1];
    pthread_rwlock_rdlock (&shl);
    for (int i = 0; i < MAXSH && !ok; i++)
      ok = sh[i].used && !strcasecmp (sh[i].server, path + 1);
    pthread_rwlock_unlock (&shl);
    if (!ok)
      return -ENOENT;
    st->st_mode = S_IFDIR | 0500;
    st->st_nlink = 2;
    st->st_mtime = st->st_ctime = st->st_atime = born;
    own (st);
    return 0;
  }
  if (fi && H (fi) && !H (fi)->live) {                  /* a file that was opened offline, or carries on there */
    if (fstat (H (fi)->fd, st) < 0)
      return -errno;
    own (st);
    return 0;
  }
  return run (path, a_getattr, st);
}

static int
a_access (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  int mode = *(int *) arg;
  if (!live && (mode & W_OK) && has (real, RO))
    return -EACCES;
  return R (access (real, mode));
}

static int
fs_access (const char *path, int mode)
{
  struct stat st;
  if (!strchr (path + 1, '/'))
    return fs_getattr (path, &st, NULL) ? -ENOENT : (mode & W_OK) ? -EACCES : 0;
  return run (path, a_access, &mode);
}

struct rd { void *buf; fuse_fill_dir_t fill; };

static int
a_readdir (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  struct rd *a = arg;
  struct dirent *e;
  char **names = NULL;
  int n = 0, r = 0;
  DIR *d = opendir (real);
  if (!d)
    return -errno;
  for (errno = 0; (e = readdir (d)); errno = 0) {        /* all of them first: half a list must not be mixed with the one of the cache */
    if (!(n % 256))
      names = realloc (names, (n + 256) * sizeof *names);
    names[n++] = strdup (e->d_name);
  }
  if (errno)
    r = -errno;
  closedir (d);
  for (int i = 0; i < n; i++) {
    if (!r)
      a->fill (a->buf, names[i], NULL, 0, 0);
    free (names[i]);
  }
  free (names);
  return r;
}

static int
fs_readdir (const char *path, void *buf, fuse_fill_dir_t fill, off_t off, struct fuse_file_info *fi, enum fuse_readdir_flags fl)
{
  struct rd a = { buf, fill };
  if (strchr (path + 1, '/'))
    return run (path, a_readdir, &a);
  fill (buf, ".", NULL, 0, 0);
  fill (buf, "..", NULL, 0, 0);
  pthread_rwlock_rdlock (&shl);
  for (int i = 0; i < MAXSH; i++) {
    int twice = 0;
    if (!sh[i].used || (path[1] && strcasecmp (path + 1, sh[i].server)))
      continue;
    for (int j = 0; j < i && !path[1]; j++)
      twice |= sh[j].used && !strcasecmp (sh[i].server, sh[j].server);
    if (!twice)
      fill (buf, path[1] ? sh[i].name : sh[i].server, NULL, 0, 0);
  }
  pthread_rwlock_unlock (&shl);
  return 0;
}

static int
a_statfs (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  return R (statvfs (real, arg));
}

static int
fs_statfs (const char *path, struct statvfs *st)
{
  if (!strchr (path + 1, '/')) {
    memset (st, 0, sizeof *st);
    st->f_bsize = st->f_frsize = 4096;
    st->f_namemax = 255;
    return 0;
  }
  return run (path, a_statfs, st);
}

static int
a_mkdir (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  if (!live && bad_name (rel))
    return -EINVAL;
  if (!live && parent_ro (real))
    return -EACCES;
  if (mkdir (real, 0700) < 0)
    return -errno;
  if (live)
    look (s, rel);
  else {
    mark (real);
    setxattr (real, PIN, "1", 1, 0);
    changed (s, rel);
  }
  return 0;
}

static int
fs_mkdir (const char *path, mode_t mode)
{
  const char *b = strchr (path + 1, '/');
  return b && strchr (b + 1, '/') ? run (path, a_mkdir, NULL) : -EACCES;
}

static int
a_remove (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  int r, dir = *(int *) arg;
  if (!live) {
    struct stat st;
    if (lstat (real, &st) < 0)
      return -errno;
    if (has (real, RO) || parent_ro (real))
      return -EACCES;
    if (dir) {
      DIR *d = opendir (real);
      struct dirent *e;
      int full = 0;
      while (d && (e = readdir (d)))
        full |= strcmp (e->d_name, ".") && strcmp (e->d_name, "..");
      if (d)
        closedir (d);
      if (full)
        return -ENOTEMPTY;
    }
    if ((r = journal (s, real + strlen (s->cache) + 1)))
      return r;
  }
  r = R (dir ? rmdir (real) : unlink (real));
  if (!r) {
    if (live)
      look (s, rel);
    else
      changed (s, rel);
  }
  return r;
}

static int fs_unlink (const char *path) { int d = 0; return run (path, a_remove, &d); }

static int
fs_rmdir (const char *path)
{
  int d = 1;
  const char *b = strchr (path + 1, '/');
  return b && strchr (b + 1, '/') ? run (path, a_remove, &d) : -EACCES;
}

struct rn { const char *to; unsigned flags; };

static int
mark_all (const char *p, const struct stat *st, int t, struct FTW *f)
{
  mark (p);
  return 0;
}

static int
a_rename (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  struct rn *a = arg;
  char to[PATH_MAX];
  const char *rel2;
  struct stat st, st2;
  int r;
  if (find (a->to, &rel2) != s)
    return -EXDEV;
  if (live) {
    if ((r = join (to, s->live, rel2)))
      return r;
    if ((a->flags & RENAME_NOREPLACE) && lstat (to, &st) == 0)
      return -EEXIST;
    if (rename (real, to) < 0)
      return -errno;
    look (s, rel);
    look (s, rel2);
    return 0;
  }
  if (bad_name (rel2))
    return -EINVAL;
  if ((r = cache_path (to, s, rel2)))
    return r;
  if (lstat (real, &st) < 0)
    return -errno;
  if (has (real, RO) || parent_ro (real) || parent_ro (to))
    return -EACCES;
  int there = lstat (to, &st2) == 0 && st2.st_ino != st.st_ino;
  if (there && ((a->flags & RENAME_NOREPLACE) || has (to, RO)))
    return a->flags & RENAME_NOREPLACE ? -EEXIST : -EACCES;
  if (S_ISDIR (st.st_mode)) {
    if (!has (real, DIRTY) || has (real, BASE))          /* a folder of the server: as in Windows 2000 not while offline */
      return -EACCES;
    nftw (real, mark_all, 16, FTW_PHYS);
  } else if ((r = mark (real)))
    return r;
  if (!there && strlen (to) + NAME_MAX < sizeof to)      /* the new name as it was written, also when only upper and lower case change */
    strcpy (strrchr (to, '/') + 1, strrchr (a->to, '/') + 1);
  if ((r = journal (s, real + strlen (s->cache) + 1)))
    return r;
  char base[64];
  ssize_t nb = there ? getxattr (to, BASE, base, sizeof base) : -1;
  int pin = there && has (to, PIN);
  if (rename (real, to) < 0)
    return -errno;
  if (nb > 0)                                              /* a program saved by writing a new file over the old one: still the file of the server, changed */
    setxattr (to, BASE, base, nb, 0);
  else
    removexattr (to, BASE);
  if (pin)
    setxattr (to, PIN, "1", 1, 0);
  else
    inherit (to);
  changed (s, rel);
  changed (s, rel2);
  return 0;
}

static int
fs_rename (const char *path, const char *to, unsigned flags)
{
  struct rn a = { to, flags };
  if (flags & ~RENAME_NOREPLACE)
    return -EINVAL;
  return run (path, a_rename, &a);
}

static int
a_utimens (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  int r = R (utimensat (AT_FDCWD, real, arg, 0));
  return r == -ENOTSUP || r == -ENOSYS || r == -EPERM ? 0 : r;
}

static int
fs_utimens (const char *path, const struct timespec t[2], struct fuse_file_info *fi)
{
  if (fi && H (fi) && !H (fi)->live)
    return R (futimens (H (fi)->fd, t));
  return run (path, a_utimens, (void *) t);
}

static int a_nothing (struct share *s, const char *rel, const char *real, int live, void *arg) { struct stat st; return R (lstat (real, &st)); }
static int fs_chmod (const char *path, mode_t mode, struct fuse_file_info *fi) { return run (path, a_nothing, NULL); }
static int fs_chown (const char *path, uid_t u, gid_t g, struct fuse_file_info *fi) { return run (path, a_nothing, NULL); }

/* ---------------------------------------------------------------- open files */
static int
copy_fd (int from, int to, off_t size)
{
  char *b;
  off_t at = 0;
  ssize_t n;
  if (ioctl (to, FICLONE, from) == 0)
    return 0;
  b = malloc (1 << 20);
  while (at < size && (n = pread (from, b, 1 << 20, at)) > 0) {
    if (pwrite (to, b, n, at) != n)
      break;
    at += n;
  }
  free (b);
  return at == size ? 0 : -1;
}

/* is the copy in the cache the version of the server that st describes? */
static int
same (const char *real, const struct stat *st)
{
  char b[64], want[64];
  ssize_t n = getxattr (real, BASE, b, sizeof b - 1);
  if (n <= 0 || has (real, DIRTY))
    return 0;
  b[n] = 0;
  snprintf (want, sizeof want, "%lld %lld", (long long) st->st_size, (long long) st->st_mtime);
  return !strcmp (b, want);
}

/* before the first change to a file of the server: a second copy that gets the same changes.  whole: the old contents do not matter */
static void
make_shadow (struct h *h, int whole)
{
  char real[PATH_MAX];
  static unsigned long n;
  int from = -1;
  if (h->shadow >= 0 || h->noshadow)
    return;
  h->noshadow = 1;
  if (cache_path (real, h->s, h->rel) || changed_here (real))
    return;
  if (!has (real, BASE) && !has (real, DIRTY)) {          /* not in the cache: does its folder belong to the offline files? */
    char *p = strdup (real);
    *strrchr (p, '/') = 0;
    int in = has (p, PIN);
    free (p);
    if (!in)
      return;
  }
  if (!whole && h->st.st_size > 0) {
    if (h->st.st_size > BIG || !same (real, &h->st) || (from = open (real, O_RDONLY | O_CLOEXEC)) < 0)
      return;
  }
  if (asprintf (&h->tmp, "%s/w%d.%lu", h->s->tmp, getpid (), __sync_add_and_fetch (&n, 1)) < 0) {
    h->tmp = NULL;
    goto out;
  }
  h->shadow = open (h->tmp, O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
  if (h->shadow >= 0 && from >= 0 && copy_fd (from, h->shadow, h->st.st_size) != 0) {
    close (h->shadow);
    h->shadow = -1;
  }
  if (h->shadow < 0) {
    unlink (h->tmp);
    free (h->tmp);
    h->tmp = NULL;
  } else
    h->noshadow = 0;
out:
  if (from >= 0)
    close (from);
}

static void
drop_shadow (struct h *h)
{
  if (h->shadow >= 0) {
    close (h->shadow);
    unlink (h->tmp);
    free (h->tmp);
    h->tmp = NULL;
    h->shadow = -1;
  }
  h->noshadow = 1;
}

/* the second copy becomes the copy in the cache, marked as changed: offlined.py compares it with the server's file */
static int
publish (struct h *h, const char *mark)
{
  char real[PATH_MAX];
  int r = cache_path (real, h->s, h->rel);
  if (r || h->shadow < 0 || changed_here (real))
    return -EIO;
  if (fsetxattr (h->shadow, DIRTY, mark, 1, 0) < 0 || fdatasync (h->shadow) < 0)
    return -errno;
  char *p = strdup (real);                                /* its folder may be new, too */
  for (char *q = p + strlen (h->s->cache) + 1; (q = strchr (q, '/')); q++) {
    *q = 0;
    mkdir (p, 0700);
    *q = '/';
  }
  free (p);
  if (rename (h->tmp, real) < 0)
    return -errno;
  free (h->tmp);
  h->tmp = NULL;
  changed (h->s, h->rel);
  return 0;
}

static void *
late_close (void *a)
{
  close ((int) (intptr_t) a);                              /* may hang until GVfs gives up */
  return NULL;
}

static void
close_later (int fd)
{
  pthread_t t;
  if (pthread_create (&t, NULL, late_close, (void *) (intptr_t) fd) == 0)
    pthread_detach (t);
}

static void
count_handle (struct share *s, int d)
{
  pthread_mutex_lock (&m);
  s->handles += d;
  pthread_mutex_unlock (&m);
}

/* the server went away under an open file: carry on in the cache */
static int
carry_on (struct h *h)
{
  char real[PATH_MAX];
  int fd = -1, r;
  if (!h->live)
    return 0;
  if (h->shadow >= 0) {
    fsetxattr (h->shadow, CUT, "1", 1, 0);
    if ((r = publish (h, "1")))
      return r;
    fd = h->shadow;
    h->shadow = -1;
  } else {
    if (h->wrote || cache_path (real, h->s, h->rel) || !same (real, &h->st))
      return -EIO;                                         /* what was written is not here as a whole */
    if (h->write && has (real, RO))
      return -EACCES;
    fd = open (real, (h->write ? O_RDWR : O_RDONLY) | O_CLOEXEC);
    if (fd < 0)
      return -errno;
  }
  close_later (h->fd);
  h->fd = fd;
  h->live = 0;
  count_handle (h->s, 1);
  return 0;
}

/* the first change of a file that was opened offline */
static int
first_change (struct h *h)
{
  if (h->live || h->wrote)
    return 0;
  if (fsetxattr (h->fd, DIRTY, "1", 1, 0) < 0)
    return -errno;
  h->wrote = 1;
  changed (h->s, h->rel);
  return 0;
}

struct op { struct fuse_file_info *fi; int create; };

static int
a_open (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  struct op *o = arg;
  struct stat st;
  int fl = o->fi->flags & ~(O_NOFOLLOW | O_CREAT | O_EXCL | O_APPEND), w = (fl & O_ACCMODE) != O_RDONLY, fresh = 0, fd;
  if (o->create)
    fl |= O_CREAT | (o->fi->flags & O_EXCL);
  if (!live) {
    int there = lstat (real, &st) == 0;
    if (there && !S_ISREG (st.st_mode) && !S_ISDIR (st.st_mode))
      return -EACCES;
    if (w && there && has (real, RO))
      return -EACCES;
    if (!there && !o->create)
      return -ENOENT;
    if (!there && parent_ro (real))
      return -EACCES;
    if (!there && bad_name (rel))
      return -EINVAL;
    if (there && w && (fl & O_TRUNC)) {
      int r = mark (real);
      if (r)
        return r;
    }
    if ((fl & O_ACCMODE) == O_WRONLY)
      fl = (fl & ~O_ACCMODE) | O_RDWR;
    fresh = !there;
  } else
    fresh = o->create && lstat (real, &st) < 0;
  fd = open (real, fl | O_CLOEXEC, 0600);
  if (fd < 0)
    return -errno;
  struct h *h = calloc (1, sizeof *h);
  pthread_mutex_init (&h->m, NULL);
  h->s = s;
  h->rel = strdup (rel);
  h->fd = fd;
  h->live = live;
  h->write = w;
  h->shadow = -1;
  if (fstat (fd, &h->st) < 0)
    memset (&h->st, 0, sizeof h->st);
  if (live) {
    if (w && (fresh || (fl & O_TRUNC)))
      make_shadow (h, 1);
    if (w && (fresh || (fl & O_TRUNC)))
      h->fresh = 1;
    if (!w) {                                              /* the copy here is old, or there is none and the share wants opened files kept */
      char cached[PATH_MAX];
      int there = !cache_path (cached, s, rel) && lstat (cached, &st) == 0;
      if (there && S_ISREG (st.st_mode) && !has (cached, DIRTY) && !same (cached, &h->st))
        look (s, rel);
      else if (s->automatic) {
        char *e = esc (rel);
        say ("opened %s %s", s->id, e);
        free (e);
      }
    }
  } else {
    count_handle (s, 1);
    if (fresh)
      inherit (real);
    if (w && (fresh || (fl & O_TRUNC)))
      first_change (h);
  }
  o->fi->fh = (uintptr_t) h;
  return 0;
}

static int
fs_open (const char *path, struct fuse_file_info *fi)
{
  struct op o = { fi, 0 };
  return run (path, a_open, &o);
}

static int
fs_create (const char *path, mode_t mode, struct fuse_file_info *fi)
{
  struct op o = { fi, 1 };
  const char *b = strchr (path + 1, '/');
  return b && strchr (b + 1, '/') ? run (path, a_open, &o) : -EACCES;
}

enum { READ, WRITE, TRUNC, FLUSH, SYNC };

/* one operation on an open file; the lock of the file is held */
static long
on_file (struct h *h, int what, char *buf, size_t n, off_t at)
{
  long r = 0;
  if (what == WRITE || what == TRUNC) {
    if (h->live)
      make_shadow (h, what == TRUNC && at == 0);
    else if ((r = first_change (h)))
      return r;
  }
  for (int turn = 0; turn < 2; turn++) {
    int o = h->live ? begin (h->s) : 256;
    errno = 0;
    switch (what) {
    case READ: r = pread (h->fd, buf, n, at); break;
    case WRITE: r = pwrite (h->fd, buf, n, at); break;
    case TRUNC: r = ftruncate (h->fd, at); break;
    case FLUSH: r = close (dup (h->fd)); break;
    case SYNC: r = fsync (h->fd); break;
    }
    if (r < 0)
      r = errno ? -errno : -EIO;
    int bad = h->live && r < 0 && gone (r);
    done (o);
    if (!bad)
      break;
    if (!trouble (h->s))
      return r;
    long e = carry_on (h);
    if (e)
      return e;
    if (what != READ && (e = first_change (h)))
      return e;
    if (what == FLUSH)
      return R (fdatasync (h->fd));
  }
  if (h->live && r >= 0 && (what == WRITE || what == TRUNC)) {
    h->wrote = 1;
    if (h->shadow >= 0 && (what == WRITE ? pwrite (h->shadow, buf, r, at) != r : ftruncate (h->shadow, at) < 0))
      drop_shadow (h);                                     /* this disk is full: the file on the server is the only one */
  }
  return r;
}

static long
file_op (struct fuse_file_info *fi, int what, char *buf, size_t n, off_t at)
{
  struct h *h = H (fi);
  pthread_mutex_lock (&h->m);
  long r = on_file (h, what, buf, n, at);
  pthread_mutex_unlock (&h->m);
  return r;
}

static int fs_read (const char *p, char *b, size_t n, off_t at, struct fuse_file_info *fi) { return file_op (fi, READ, b, n, at); }
static int fs_write (const char *p, const char *b, size_t n, off_t at, struct fuse_file_info *fi) { return file_op (fi, WRITE, (char *) b, n, at); }
static int fs_flush (const char *p, struct fuse_file_info *fi) { return H (fi)->write ? file_op (fi, FLUSH, NULL, 0, 0) : 0; }
static int fs_fsync (const char *p, int d, struct fuse_file_info *fi) { return file_op (fi, SYNC, NULL, 0, 0); }

static int
a_truncate (struct share *s, const char *rel, const char *real, int live, void *arg)
{
  if (!live) {
    if (has (real, RO))
      return -EACCES;
    int r = mark (real);
    if (r)
      return r;
  }
  if (truncate (real, *(off_t *) arg) < 0)
    return -errno;
  if (live)
    look (s, rel);
  else
    changed (s, rel);
  return 0;
}

static int
fs_truncate (const char *path, off_t size, struct fuse_file_info *fi)
{
  return fi && H (fi) ? (int) file_op (fi, TRUNC, NULL, 0, size) : run (path, a_truncate, &size);
}

static int
fs_release (const char *path, struct fuse_file_info *fi)
{
  struct h *h = H (fi);
  if (h->live) {
    int o = begin (h->s);
    close (h->fd);
    done (o);
    if (h->shadow >= 0) {                                  /* offlined.py compares it with what has arrived on the server */
      if ((h->wrote || h->fresh) && publish (h, "2") == 0) {
        close (h->shadow);
        h->shadow = -1;
      } else
        drop_shadow (h);
    } else if (h->wrote || h->fresh)
      look (h->s, h->rel);
  } else {
    if (h->wrote) {
      fsetxattr (h->fd, DIRTY, "1", 1, 0);                 /* it may have been brought to the server while it was open */
      fdatasync (h->fd);
    }
    close (h->fd);
    if (h->wrote)
      changed (h->s, h->rel);
    count_handle (h->s, -1);
  }
  pthread_mutex_destroy (&h->m);
  free (h->tmp);
  free (h->rel);
  free (h);
  return 0;
}

static void *
fs_init (struct fuse_conn_info *ci, struct fuse_config *cf)
{
  pthread_t t;
  cf->attr_timeout = cf->entry_timeout = 1;
  cf->negative_timeout = 0;
  cf->hard_remove = 1;
  cf->use_ino = 0;
  pthread_create (&t, NULL, watch, NULL);
  pthread_detach (t);
  say ("ready");
  return NULL;
}

static const struct fuse_operations fs = {
  .init = fs_init, .getattr = fs_getattr, .access = fs_access, .readdir = fs_readdir, .statfs = fs_statfs, .mkdir = fs_mkdir, .unlink = fs_unlink,
  .rmdir = fs_rmdir, .rename = fs_rename, .utimens = fs_utimens, .chmod = fs_chmod, .chown = fs_chown, .open = fs_open, .create = fs_create,
  .read = fs_read, .write = fs_write, .flush = fs_flush, .fsync = fs_fsync, .truncate = fs_truncate, .release = fs_release,
};

/* ---------------------------------------------------------------- commands */
static struct share *
by_id (const char *id)
{
  for (int i = 0; id && i < MAXSH; i++)
    if (sh[i].used && !strcmp (sh[i].id, id))
      return &sh[i];
  return NULL;
}

static void
trim (struct share *s, long bytes)
{
  char *b = NULL, tmp[PATH_MAX];
  size_t n = 0;
  pthread_mutex_lock (&jm);
  FILE *f = fopen (s->journal, "re");
  if (f) {
    fseek (f, 0, SEEK_END);
    long all = ftell (f);
    n = all > bytes ? all - bytes : 0;
    b = malloc (n + 1);
    fseek (f, bytes, SEEK_SET);
    n = fread (b, 1, n, f);
    fclose (f);
    snprintf (tmp, sizeof tmp, "%s.new", s->journal);
    int fd = open (tmp, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (fd >= 0) {
      int ok = write (fd, b, n) == (ssize_t) n && fsync (fd) == 0;
      close (fd);
      if (ok)
        rename (tmp, s->journal);
    }
    free (b);
  }
  pthread_mutex_unlock (&jm);
  say ("trimmed %s", s->id);
}

static void *
listen_in (void *_)
{
  char *line = NULL;
  size_t cap = 0;
  ssize_t n;
  while ((n = getline (&line, &cap, stdin)) > 0) {
    char *w[10] = { 0 }, *save = NULL;
    int k = 0;
    line[strcspn (line, "\n")] = 0;
    for (char *p = strtok_r (line, " ", &save); p && k < 10; p = strtok_r (NULL, " ", &save))
      w[k++] = p;
    if (!k)
      continue;
    struct share *s = by_id (w[1]);
    if (!strcmp (w[0], "share") && k == 9 && !s) {
      pthread_rwlock_wrlock (&shl);
      int i;
      for (i = 0; i < MAXSH && sh[i].used; i++);
      if (i < MAXSH) {
        memset (&sh[i], 0, sizeof sh[i]);
        sh[i].id = unesc (w[1]);
        sh[i].server = unesc (w[2]);
        sh[i].name = unesc (w[3]);
        sh[i].live = unesc (w[4]);
        sh[i].cache = unesc (w[5]);
        sh[i].tmp = unesc (w[6]);
        sh[i].journal = unesc (w[7]);
        sh[i].automatic = w[8][0] == '1';
        sh[i].used = 1;
      }
      pthread_rwlock_unlock (&shl);
      say (i < MAXSH ? "off %s" : "full %s", w[1]);
    } else if (!s)
      say ("unknown %s", w[1] ? w[1] : w[0]);
    else if (!strcmp (w[0], "live") && k == 3) {           /* the old name is not freed: an operation may be using it */
      s->live = unesc (w[2]);
      say ("live %s", s->id);
    } else if (!strcmp (w[0], "auto") && k == 3)
      s->automatic = w[2][0] == '1';
    else if (!strcmp (w[0], "off") || !strcmp (w[0], "still")) {
      pthread_mutex_lock (&m);
      if (w[0][0] == 'o')
        s->online = 0;
      s->answer++;
      s->asked = 0;
      pthread_cond_broadcast (&c);
      pthread_mutex_unlock (&m);
      if (w[0][0] == 'o')
        say ("off %s", s->id);
    } else if (!strcmp (w[0], "on") && k == 3) {
      pthread_mutex_lock (&m);
      int ok = !s->handles && s->count == strtoul (w[2], NULL, 10);
      if (ok)
        s->online = 1;
      unsigned long cn = s->count;
      unsigned hn = s->handles;
      pthread_mutex_unlock (&m);
      if (ok)
        say ("on %s", s->id);
      else
        say ("busy %s %lu %u", s->id, cn, hn);
    } else if (!strcmp (w[0], "trim") && k == 3)
      trim (s, atol (w[2]));
    else if (!strcmp (w[0], "drop")) {                     /* nothing of the share is an offline file any more; the names are kept, somebody may still use them */
      pthread_rwlock_wrlock (&shl);
      if (!s->handles)
        s->used = 0;
      pthread_rwlock_unlock (&shl);
      say ("dropped %s", w[1]);
    }
  }
  /* offlined.py has ended */
  char *cmd[] = { "fusermount3", "-u", "-z", mountpoint, NULL };
  if (fork () == 0) {
    execvp (cmd[0], cmd);
    _exit (127);
  }
  sleep (2);
  _exit (0);
}

int
main (int argc, char **argv)
{
  pthread_t t;
  if (argc != 2)
    return 2;
  mountpoint = realpath (argv[1], NULL);
  if (!mountpoint)
    return 2;
  born = time (NULL);
  umask (077);
  setvbuf (stdout, NULL, _IOLBF, 0);
  char *a[] = { argv[0], mountpoint, "-f", "-o", "fsname=offline,subtype=offlinefs,nosuid,nodev", NULL };
  /* fork() of the lines above must not happen before the loop runs: the thread waits for commands, that is enough */
  pthread_create (&t, NULL, listen_in, NULL);
  pthread_detach (t);
  return fuse_main (5, a, &fs, NULL);
}
