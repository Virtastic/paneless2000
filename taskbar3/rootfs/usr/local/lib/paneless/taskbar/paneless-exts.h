/* Which file endings Windows 2000 knows and which of them it always shows: Explorer's rule (explorer/ exts.py), for the desktop and the
 * Desktop toolbar.  The same file lies in deskmenu/ and taskbar3/; qa/round16/tests/exts.py compares the lists with exts.py. */
#pragma once
#include <gio/gio.h>
#include <string.h>

#define EXTS_WINDOWS " msc ini inf log txt bat cmd exe dll sys lnk url reg hlp chm cab wri doc bmp desktop css avi csv shs cpl scr ocx drv pnf chk vbs js wsf vcf mht mhtml 323 aaf acf acs ani bfc bkf cat cda cer clp cnf com cov crl crt cur dcx der evt fnd fon ht hta icc icm iii ins isp job jse lwv mmm msg msi msp nfo nmw otf p10 p12 p7b p7c p7m p7s pbk pcx pfm pfx pif pko pma pmc pml pmr pmw que rnk scf scp shb spc sst stl theme tif tiff ttc uls vbe wab webpnp wht wif wsh wtx xif xml xsl zap "
#define EXTS_ALWAYS " dll sys drv pnf "
#define EXTS_LIBRARY " dll sys drv pnf ocx chk "
#define EXTS_NOOPEN " dll sys ocx drv vxd bin dos dat nls chk "

static GHashTable *exts_known;

static void
exts_forget (void)
{
  g_hash_table_remove_all (exts_known);
}

static gboolean
exts_in (const gchar *list, const gchar *ext)
{
  gchar *w = g_strconcat (" ", ext, " ", NULL);
  gboolean r = *ext && !strchr (ext, ' ') && strstr (list, w) != NULL;
  g_free (w);
  return r;
}

/* "txt" of a file name in small letters, "" without one */
static gchar *
exts_ending (const gchar *name)
{
  const gchar *dot = name ? strrchr (name, '.') : NULL, *a = name;
  while (a && *a == '.')
    a++;
  return dot && a < dot ? g_utf8_strdown (dot + 1, -1) : g_strdup ("");
}

/* Windows' own list, or a program for the type is installed; else it is an "XYZ File" */
static gboolean
exts_registered (const gchar *ct, const gchar *ext)
{
  if (exts_in (EXTS_WINDOWS, ext))
    return TRUE;
  if (!*ext || !ct || g_content_type_is_unknown (ct))
    return FALSE;
  if (!exts_known) {
    exts_known = g_hash_table_new_full (g_str_hash, g_str_equal, g_free, NULL);
    g_signal_connect (g_app_info_monitor_get (), "changed", G_CALLBACK (exts_forget), NULL);
  }
  gpointer v = g_hash_table_lookup (exts_known, ct);
  if (!v) {
    GAppInfo *app = g_app_info_get_default_for_type (ct, FALSE);
    /* paneless-no-program: its type was deleted in Folder Options */
    v = GINT_TO_POINTER (app && g_strcmp0 (g_app_info_get_id (app), "paneless-no-program.desktop") ? 1 : 2);
    g_clear_object (&app);
    g_hash_table_insert (exts_known, g_strdup (ct), v);
  }
  return GPOINTER_TO_INT (v) == 1;
}

/* is the ending shown whatever Folder Options say? */
static G_GNUC_UNUSED gboolean
exts_shown (const gchar *ct, const gchar *name)
{
  gchar *ext = exts_ending (name);
  gboolean r = exts_in (EXTS_ALWAYS, ext) || !exts_registered (ct, ext);
  g_free (ext);
  return r;
}

/* the icon that differs from the one of the content type, or NULL */
static G_GNUC_UNUSED GIcon *
exts_icon (const gchar *ct, const gchar *name)
{
  gchar *ext = exts_ending (name);
  GIcon *r = exts_in (EXTS_LIBRARY, ext) ? g_themed_icon_new ("application-x-sharedlib")
             : *ext && ct && !exts_registered (ct, ext) ? g_content_type_get_icon ("application/octet-stream") : NULL;
  g_free (ext);
  return r;
}

/* the type Windows would see, by the ending alone: text in a file whose ending nobody knows (or a system file) does not make it a
 * Text Document (Explorer's shellns.file_type) */
static G_GNUC_UNUSED gboolean
exts_nameless (const gchar *ct, const gchar *name)
{
  gchar *ext = exts_ending (name);
  gboolean r = FALSE;
  if (*ext && !g_strcmp0 (ct, "text/plain")) {
    gchar *a = g_strconcat ("a.", ext, NULL), *t = g_content_type_guess (a, NULL, 0, NULL);
    r = exts_in (EXTS_NOOPEN, ext) || (!exts_in (EXTS_WINDOWS, ext) && (!t || g_content_type_is_unknown (t)));
    g_free (a);
    g_free (t);
  }
  g_free (ext);
  return r;
}
