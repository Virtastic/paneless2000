/* Between the taskbar module and the toolbar plugin: the plugin's data "mt-do" is a function that carries out a command of the
 * toolbar's menu ("large", "small", "text", "title", "refresh", "open") or, for "state", returns these flags. */
#ifndef PANELESS_TOOLBAR_H
#define PANELESS_TOOLBAR_H
#include <gtk/gtk.h>
enum { TOOL_SMALL = 1, TOOL_TEXT = 2, TOOL_TITLE = 4, TOOL_NOVIEW = 8 };
typedef guint (*ToolbarDo) (GtkWidget *plugin, const gchar *command);
#define QUICK_HANDLE 11         /* width of the part of Show Desktop's button that is Quick Launch's handle */
#endif
