/* ment2k-policy.h: is a policy of Group Policy on?  The C side of ment2k_policy.py (same files, same order: this computer, everybody, this
 * user); only for the values 1 and 0.  A missing or damaged file means "not configured". */
#ifndef MENT2K_POLICY_H
#define MENT2K_POLICY_H
#include <glib.h>
#include <string.h>
#include <unistd.h>

/* 1, 0 or -1 (nothing there) */
static int
ment2k_policy_in (const gchar *file, const gchar *id)
{
  gchar *text = NULL, *key = g_strdup_printf ("\"%s\":", id), *p;
  gsize len = 0;
  int r = -1;
  if (g_file_get_contents (file, &text, &len, NULL) && len < 1 << 20 && (p = strstr (text, key))) {
    for (p += strlen (key); *p == ' '; p++);
    r = *p == '0' || *p == 'f' ? 0 : *p >= '1' && *p <= '9' ? 1 : -1;
  }
  g_free (text);
  g_free (key);
  return r;
}

static gboolean
ment2k_policy_on (const gchar *name)
{
  gchar *machine = g_strconcat ("M:", name, NULL), *own = g_strdup_printf ("/etc/ment2k/policies.d/%u", (guint) getuid ());
  int r = ment2k_policy_in ("/etc/ment2k/policies.json", machine);
  if (r < 0)
    r = ment2k_policy_in ("/etc/ment2k/policies.json", name);
  if (r < 0)
    r = ment2k_policy_in (own, name);
  g_free (machine);
  g_free (own);
  return r > 0;
}
#endif
