/* "Error saving the document Untitled 1: ... insufficient user rights" is what LibreOffice says when the disk is full.  Office 2000 says that the disk is full and
   names the document.  Only the words of the message change: the document stays open, with its changes.  Office's words are written from memory. */
#include <mntent.h>
#include <sys/statvfs.h>

static gboolean
disk_full (void)
{
  FILE *f = setmntent ("/proc/self/mounts", "r");
  struct mntent *m;
  gboolean full = FALSE;
  while (f && !full && (m = getmntent (f))) {
    struct statvfs s;
    /* disks only: a network folder (cifs, nfs, gvfs, sshfs) whose server has gone would stop Office here for minutes */
    if (!(m->mnt_fsname[0] == '/' && m->mnt_fsname[1] != '/') && !g_str_equal (m->mnt_type, "tmpfs") && !g_str_equal (m->mnt_type, "overlay"))
      continue;
    if (g_str_equal (m->mnt_type, "cifs") || g_str_equal (m->mnt_type, "smb3") || g_str_has_prefix (m->mnt_type, "nfs") || g_str_has_prefix (m->mnt_type, "fuse."))
      continue;
    if (statvfs (m->mnt_dir, &s) || (s.f_flag & ST_RDONLY) || (guint64) s.f_blocks * s.f_frsize < 16u << 20)
      continue;
    full = (guint64) s.f_bavail * s.f_frsize < 1u << 20;
  }
  if (f)
    endmntent (f);
  return full;
}

static GtkWidget *active_frame;                 /* the document window that had the keyboard last: LibreOffice gives this message no parent */

static void
frame_active (GtkWidget *win, GParamSpec *p, gpointer d)
{
  if (gtk_window_is_active (GTK_WINDOW (win)))
    g_set_weak_pointer (&active_frame, win);
}

/* the name of the document, from the title of its window */
static gchar *
document_name (GtkWindow *dialog)
{
  GtkWindow *p = dialog;
  int i;
  if (!gtk_window_get_transient_for (p) && active_frame)
    p = GTK_WINDOW (active_frame);
  else
    p = gtk_window_get_transient_for (p);
  for (i = 0; i < 8 && p; i++, p = gtk_window_get_transient_for (p)) {
    const gchar *t = gtk_window_get_title (p);
    gchar *s = NULL, *c;
    if (t && g_str_has_suffix (t, " - Microsoft Word"))
      s = g_strndup (t, strlen (t) - strlen (" - Microsoft Word"));
    else if (t && g_str_has_prefix (t, "Microsoft Excel - "))
      s = g_strdup (t + strlen ("Microsoft Excel - "));
    else if (t && g_str_has_prefix (t, "Microsoft PowerPoint - [")) {
      s = g_strdup (t + strlen ("Microsoft PowerPoint - ["));
      if (g_str_has_suffix (s, "]"))
        s[strlen (s) - 1] = 0;
    }
    if (s) {
      if ((c = strstr (s, " (Read-Only)")) || (c = strstr (s, " [Read-Only]")))
        *c = 0;
      return g_strchomp (s);
    }
  }
  return NULL;
}

static gboolean
save_failed (GObject *label, GtkWindow *w, const gchar *app, const gchar *text)
{
  static const gchar head[] = "Error saving the document ";
  const gchar *rest;
  gchar *name, *ours;
  int i;
  if (!text || !g_str_has_prefix (text, head) || g_object_get_data (G_OBJECT (w), "paneless-failed") || !(rest = strstr (text, ":\n")) || !(name = document_name (w)))
    return FALSE;
  g_object_set_data (G_OBJECT (w), "paneless-failed", w);
  if (!app && active_frame && gtk_window_get_title (GTK_WINDOW (active_frame)))
    for (i = 1; i < 3; i++)
      if (g_str_has_prefix (gtk_window_get_title (GTK_WINDOW (active_frame)), app_names[i]))
        app = app_names[i];
  if (!disk_full ())
    ours = g_strconcat (head, name, rest, NULL);
  else if (g_strcmp0 (app, "Microsoft Excel") == 0)
    ours = g_strdup_printf ("Disk is full. '%s' was not saved.", name);
  else if (g_strcmp0 (app, "Microsoft PowerPoint") == 0)
    ours = g_strdup_printf ("PowerPoint can't save '%s'. The disk is full.", name);
  else
    ours = g_strdup_printf ("The disk is full. Free some space on this drive, or save the document on another disk.\nTry one or more of the following:\n"
                            "* Close any unneeded documents, programs, and windows.\n* Save the document to another disk.\n(%s)", name);
  gtk_label_set_text (GTK_LABEL (label), ours);
  g_free (ours);
  g_free (name);
  return TRUE;
}
