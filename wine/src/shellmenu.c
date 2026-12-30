/* shellmenu.exe - right-click entries that installed Windows programs add to files and folders (shell extensions, IContextMenu).
 *
 * Started and spoken to by /usr/lib/paneless/wine/wine-shellmenu.py only; it shows no window of its own.  UTF-8 lines, fields split by tabs.
 *   in:   H<tab>{clsid}<tab>key of the type (HKCR)       one line per handler, in the order of the menu
 *         V<tab>{clsid}<tab>verb                      the newer way (IExplorerCommand), in the same order
 *         D<tab>folder        P<tab>file                 the folder and what is selected in it (no P: its background)
 *         M<tab>picture folder<tab>1 if Shift is held    -> the menu
 *         R<tab>number                                   run an entry of the last menu
 *   out:  depth<tab>I|M|S<tab>number<tab>flags<tab>picture<tab>text     entry, submenu, separator; flags d(isabled) c(hecked) b(old)
 *         B                                              busy: a dialog of the last entry is open, start another shellmenu.exe
 *         .                                              end of an answer
 * It ends when its input ends and no window of an extension is left.
 */
#define COBJMACROS
#define UNICODE
#define _UNICODE
#define _WIN32_WINNT 0x0600
#include <windows.h>
#include <shlobj.h>
#include <shobjidl.h>
#include <stdio.h>
#include <wchar.h>

#define MAXH 64
#define MAXC 64                        /* commands below one entry */
#define SPAN 0x400                     /* numbers each handler may use */
#define WM_LINE (WM_APP + 1)
#define WM_EOF  (WM_APP + 2)

typedef struct { WCHAR clsid[64], key[256]; IContextMenu *cm; IContextMenu2 *cm2; IContextMenu3 *cm3; IShellExtInit *init;
                 BOOL verb; IExplorerCommand *ec[MAXC]; int nc; } Handler;

static Handler h[MAXH];
static int nh, loaded, running;
static WCHAR folder[MAX_PATH * 2], *paths[1024];
static int np;
static HMENU menu;
static IShellItemArray *items;
static HWND win;
static BOOL ending;

static void out (const WCHAR *s)
{
  char b[8192];
  int n = WideCharToMultiByte (CP_UTF8, 0, s, -1, b, sizeof b, NULL, NULL);
  if (n > 1) fwrite (b, 1, n - 1, stdout);
}

static void drop (void)
{
  int i;
  if (menu) DestroyMenu (menu);
  menu = NULL;
  for (i = 0; i < loaded; i++) {
    if (h[i].cm3) IContextMenu3_Release (h[i].cm3);
    if (h[i].cm2) IContextMenu2_Release (h[i].cm2);
    if (h[i].cm) IContextMenu_Release (h[i].cm);
    if (h[i].init) IShellExtInit_Release (h[i].init);
    for (; h[i].nc; h[i].nc--) IExplorerCommand_Release (h[i].ec[h[i].nc - 1]);
    h[i].cm = NULL; h[i].cm2 = NULL; h[i].cm3 = NULL; h[i].init = NULL;
  }
  if (items) IShellItemArray_Release (items);
  items = NULL;
  loaded = 0;
}

static void forget (void)
{
  drop ();
  while (np) free (paths[--np]);
  nh = 0;
  folder[0] = 0;
}

/* the files as an extension wants them */
static IDataObject *data_object (void)
{
  LPITEMIDLIST full, *kids = calloc (np + 1, sizeof *kids);
  LPCITEMIDLIST last;
  IShellFolder *sf = NULL;
  IDataObject *d = NULL;
  int i, n = 0;
  for (i = 0; i < np; i++) {
    IShellFolder *f = NULL;
    if (FAILED (SHParseDisplayName (paths[i], NULL, &full, 0, NULL))) continue;
    if (SUCCEEDED (SHBindToParent (full, &IID_IShellFolder, (void **) &f, &last))) {
      kids[n++] = ILClone (last);
      if (sf) IShellFolder_Release (f); else sf = f;
    }
    ILFree (full);
  }
  if (sf && n) IShellFolder_GetUIObjectOf (sf, NULL, n, (LPCITEMIDLIST *) kids, &IID_IDataObject, NULL, (void **) &d);
  if (sf) IShellFolder_Release (sf);
  while (n) ILFree (kids[--n]);
  free (kids);
  return d;
}

static BOOL menu_message (UINT m, WPARAM w, LPARAM l, int only)
{
  int i;
  LRESULT r;
  for (i = 0; i < loaded; i++) {
    if (only >= 0 && i != only) continue;
    if (h[i].cm3 && SUCCEEDED (IContextMenu3_HandleMenuMsg2 (h[i].cm3, m, w, l, &r))) { if (only >= 0) return TRUE; }
    else if (h[i].cm2 && SUCCEEDED (IContextMenu2_HandleMenuMsg (h[i].cm2, m, w, l))) { if (only >= 0) return TRUE; }
  }
  return FALSE;
}

/* a small picture of an entry -> FILE: "MNUB", width, height, then 32-bit pixels from the top */
static BOOL picture (HBITMAP bmp, const WCHAR *file)
{
  BITMAP b;
  BITMAPINFO bi = {{ sizeof (BITMAPINFOHEADER) }};
  DWORD *px, head[3];
  HDC dc;
  FILE *f;
  BOOL ok = FALSE, alpha = FALSE;
  int i, n;
  if ((INT_PTR) bmp <= 16 || !GetObjectW (bmp, sizeof b, &b) || b.bmWidth < 1 || b.bmWidth > 64 || b.bmHeight < 1 || b.bmHeight > 64) return FALSE;
  n = b.bmWidth * b.bmHeight;
  px = calloc (n, 4);
  bi.bmiHeader.biWidth = b.bmWidth; bi.bmiHeader.biHeight = -b.bmHeight; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
  dc = GetDC (NULL);
  if (GetDIBits (dc, bmp, 0, b.bmHeight, px, &bi, DIB_RGB_COLORS)) {
    for (i = 0; i < n; i++) if (px[i] >> 24) alpha = TRUE;
    if (!alpha || b.bmBitsPixel < 32) for (i = 0; i < n; i++) px[i] |= 0xff000000;
    head[0] = 0x42554e4d; head[1] = b.bmWidth; head[2] = b.bmHeight;
    if ((f = _wfopen (file, L"wb"))) { ok = fwrite (head, 4, 3, f) == 3 && fwrite (px, 4, n, f) == (size_t) n; fclose (f); }
  }
  ReleaseDC (NULL, dc);
  free (px);
  return ok;
}

static void dump (HMENU m, int depth, const WCHAR *pics, int *npics)
{
  int i, n = GetMenuItemCount (m);
  if (depth > 6) return;
  for (i = 0; i < n; i++) {
    WCHAR text[1024] = L"", line[2600], file[MAX_PATH + 32] = L"", flags[8] = L"", *p;
    MENUITEMINFOW mi = { sizeof mi };
    int who;
    mi.fMask = MIIM_FTYPE | MIIM_STATE | MIIM_ID | MIIM_SUBMENU | MIIM_STRING | MIIM_BITMAP | MIIM_CHECKMARKS;
    mi.dwTypeData = text; mi.cch = ARRAYSIZE (text) - 1;
    if (!GetMenuItemInfoW (m, i, TRUE, &mi)) continue;
    if (mi.fType & MFT_SEPARATOR) { swprintf (line, ARRAYSIZE (line), L"%d\tS\t0\t\t\t\n", depth); out (line); continue; }
    who = mi.wID >= 1 && mi.wID < (UINT) loaded * SPAN + 1 ? (mi.wID - 1) / SPAN : -1;
    if (!text[0] && who >= 0 && h[who].cm && !mi.hSubMenu)        /* drawn by the program itself: its description is all there is */
      IContextMenu_GetCommandString (h[who].cm, (mi.wID - 1) % SPAN, GCS_HELPTEXTW, NULL, (char *) text, ARRAYSIZE (text) - 1);
    if (!text[0]) continue;
    for (p = text; *p; p++) if (*p == '\n' || *p == '\r') *p = ' ';
    if ((p = wcschr (text, '\t'))) *p = 0;                        /* a shortcut key is of no use in this menu */
    if (mi.fState & (MFS_DISABLED | MFS_GRAYED)) wcscat (flags, L"d");
    if (mi.fState & MFS_CHECKED) wcscat (flags, L"c");
    if (mi.fState & MFS_DEFAULT) wcscat (flags, L"b");
    if (pics && pics[0]) {
      swprintf (file, ARRAYSIZE (file), L"%ls\\%d", pics, *npics);
      if (picture (mi.hbmpItem, file) || picture (mi.hbmpUnchecked, file)) swprintf (file, ARRAYSIZE (file), L"%d", (*npics)++);
      else file[0] = 0;
    }
    swprintf (line, ARRAYSIZE (line), L"%d\t%ls\t%u\t%ls\t%ls\t%ls\n", depth, mi.hSubMenu ? L"M" : L"I", mi.wID, flags, file, text);
    out (line);
    if (mi.hSubMenu) {
      menu_message (WM_INITMENUPOPUP, (WPARAM) mi.hSubMenu, i, -1);
      dump (mi.hSubMenu, depth + 1, pics, npics);
    }
  }
}

/* an IExplorerCommand and what is below it; the number of an entry says which of h[who].ec it is */
static void add_command (HMENU m, int who, IExplorerCommand *c, int depth)
{
  Handler *p = &h[who];
  EXPCMDFLAGS fl = 0;
  EXPCMDSTATE st = ECS_ENABLED;
  WCHAR *title = NULL;
  int n = p->nc;
  if (n >= MAXC) { IExplorerCommand_Release (c); return; }
  p->ec[p->nc++] = c;
  IExplorerCommand_GetFlags (c, &fl);
  if (fl & ECF_ISSEPARATOR) { AppendMenuW (m, MF_SEPARATOR, 0, NULL); return; }
  if (IExplorerCommand_GetState (c, items, TRUE, &st) != S_OK) st = ECS_ENABLED;
  if (st & ECS_HIDDEN) return;
  if (FAILED (IExplorerCommand_GetTitle (c, items, &title)) || !title) return;
  if (fl & ECF_HASSUBCOMMANDS && depth < 4) {
    IEnumExplorerCommand *e = NULL;
    IExplorerCommand *k;
    HMENU sub = CreatePopupMenu ();
    if (IExplorerCommand_EnumSubCommands (c, &e) == S_OK && e) {
      while (IEnumExplorerCommand_Next (e, 1, &k, NULL) == S_OK && k) add_command (sub, who, k, depth + 1);
      IEnumExplorerCommand_Release (e);
    }
    AppendMenuW (m, MF_POPUP | (st & ECS_DISABLED ? MF_GRAYED : 0), (UINT_PTR) sub, title);
  } else
    AppendMenuW (m, MF_STRING | (st & ECS_DISABLED ? MF_GRAYED : 0) | (st & (ECS_CHECKED | ECS_RADIOCHECK) ? MF_CHECKED : 0),
                 1 + who * SPAN + n, title);
  CoTaskMemFree (title);
}

static void make_menu (const WCHAR *pics, BOOL shift)
{
  IDataObject *d = np ? data_object () : NULL;
  LPITEMIDLIST where = NULL;
  int i, npics = 0;
  menu = CreatePopupMenu ();
  if (folder[0]) SHParseDisplayName (folder, NULL, &where, 0, NULL);
  for (i = 0; i < nh; i++) {
    CLSID id;
    HKEY key = NULL;
    IUnknown *u = NULL;
    loaded = i + 1;
    if (np && !d) break;
    if (FAILED (CLSIDFromString (h[i].clsid, &id))) continue;
    if (h[i].verb) {
      IExplorerCommand *c = NULL;
      IInitializeCommand *ini;
      if (!items && d) SHCreateShellItemArrayFromDataObject (d, &IID_IShellItemArray, (void **) &items);
      if (!items || FAILED (CoCreateInstance (&id, NULL, CLSCTX_INPROC_SERVER, &IID_IExplorerCommand, (void **) &c))) continue;
      if (SUCCEEDED (IExplorerCommand_QueryInterface (c, &IID_IInitializeCommand, (void **) &ini))) {
        IInitializeCommand_Initialize (ini, h[i].key, NULL);
        IInitializeCommand_Release (ini);
      }
      add_command (menu, i, c, 0);
      continue;
    }
    if (FAILED (CoCreateInstance (&id, NULL, CLSCTX_INPROC_SERVER, &IID_IUnknown, (void **) &u))) continue;
    RegOpenKeyExW (HKEY_CLASSES_ROOT, h[i].key, 0, KEY_READ, &key);
    if (SUCCEEDED (IUnknown_QueryInterface (u, &IID_IShellExtInit, (void **) &h[i].init))
        && FAILED (IShellExtInit_Initialize (h[i].init, np ? NULL : where, d, key))) { IUnknown_Release (u); if (key) RegCloseKey (key); continue; }
    if (key) RegCloseKey (key);
    if (SUCCEEDED (IUnknown_QueryInterface (u, &IID_IContextMenu, (void **) &h[i].cm))) {
      IUnknown_QueryInterface (u, &IID_IContextMenu2, (void **) &h[i].cm2);
      IUnknown_QueryInterface (u, &IID_IContextMenu3, (void **) &h[i].cm3);
      IContextMenu_QueryContextMenu (h[i].cm, menu, GetMenuItemCount (menu), 1 + i * SPAN, 1 + i * SPAN + SPAN - 2,
                                     CMF_NORMAL | CMF_EXPLORE | (shift ? CMF_EXTENDEDVERBS : 0));
    }
    IUnknown_Release (u);
  }
  if (where) ILFree (where);
  if (d) IDataObject_Release (d);
  dump (menu, 0, pics, &npics);
}

static void run (UINT id)
{
  int who = (id - 1) / SPAN;
  CMINVOKECOMMANDINFOEX ci = { sizeof ci };
  char dir[MAX_PATH * 2];
  if (id < 1 || who >= loaded) return;
  if (h[who].verb) {
    int n = (id - 1) % SPAN;
    AllowSetForegroundWindow (ASFW_ANY);
    running++;
    if (n < h[who].nc) IExplorerCommand_Invoke (h[who].ec[n], items, NULL);
    running--;
    return;
  }
  if (!h[who].cm) return;
  WideCharToMultiByte (CP_ACP, 0, folder, -1, dir, sizeof dir, NULL, NULL);
  ci.fMask = CMIC_MASK_UNICODE | CMIC_MASK_PTINVOKE;
  ci.hwnd = NULL;                               /* an owner that is never shown would keep a dialog off the taskbar */
  ci.lpVerb = MAKEINTRESOURCEA ((id - 1) % SPAN);
  ci.lpVerbW = MAKEINTRESOURCEW ((id - 1) % SPAN);
  ci.lpDirectory = folder[0] ? dir : NULL;
  ci.lpDirectoryW = folder[0] ? folder : NULL;
  ci.nShow = SW_SHOWNORMAL;
  GetCursorPos (&ci.ptInvoke);
  AllowSetForegroundWindow (ASFW_ANY);
  running++;
  IContextMenu_InvokeCommand (h[who].cm, (CMINVOKECOMMANDINFO *) &ci);
  running--;
}

static void line (WCHAR *s)
{
  static BOOL fresh = TRUE;
  WCHAR *a = wcschr (s, '\t'), *b = NULL;
  if (a) { *a++ = 0; if ((b = wcschr (a, '\t'))) *b++ = 0; }
  if (!a) return;
  if (s[0] == 'R') { out (L".\n"); fflush (stdout); run (_wtoi (a)); return; }     /* answered first: the program may stay in it */
  if (running) {                                /* its dialog is still open: the next menu needs a process of its own */
    if (s[0] == 'M') { out (L"B\n.\n"); fflush (stdout); }
    return;
  }
  if (fresh) { forget (); fresh = FALSE; }
  switch (s[0]) {
  case 'H': case 'V': if (nh < MAXH) { h[nh].verb = s[0] == 'V'; lstrcpynW (h[nh].clsid, a, 64); lstrcpynW (h[nh].key, b ? b : L"*", 256); nh++; } break;
  case 'D': lstrcpynW (folder, a, ARRAYSIZE (folder)); break;
  case 'P': if (np < (int) ARRAYSIZE (paths)) paths[np++] = _wcsdup (a); break;
  case 'M': make_menu (a, b && *b == '1'); out (L".\n"); fflush (stdout); fresh = TRUE; break;
  }
}

static DWORD WINAPI reader (void *unused)
{
  static char b[65536];
  while (fgets (b, sizeof b, stdin)) {
    int n = strlen (b), w;
    WCHAR *s;
    while (n && (b[n - 1] == '\n' || b[n - 1] == '\r')) b[--n] = 0;
    w = MultiByteToWideChar (CP_UTF8, 0, b, -1, NULL, 0);
    s = malloc (w * sizeof *s);
    MultiByteToWideChar (CP_UTF8, 0, b, -1, s, w);
    PostMessageW (win, WM_LINE, 0, (LPARAM) s);
  }
  PostMessageW (win, WM_EOF, 0, 0);
  return 0;
}

static BOOL CALLBACK seen (HWND w, LPARAM found)
{
  DWORD pid;
  GetWindowThreadProcessId (w, &pid);
  if (pid == GetCurrentProcessId () && IsWindowVisible (w)) { *(BOOL *) found = TRUE; return FALSE; }
  return TRUE;
}

static LRESULT CALLBACK proc (HWND w, UINT m, WPARAM wp, LPARAM lp)
{
  switch (m) {
  case WM_LINE: line ((WCHAR *) lp); free ((void *) lp); return 0;
  case WM_EOF: ending = TRUE; SetTimer (w, 1, 1000, NULL);                 /* at once if nothing is open */
    /* fall through */
  case WM_TIMER: {
    BOOL found = FALSE;
    EnumWindows (seen, (LPARAM) &found);
    if (ending && !found && !running) { forget (); PostQuitMessage (0); }
    return 0;
  }
  }
  return DefWindowProcW (w, m, wp, lp);
}

int WINAPI WinMain (HINSTANCE inst, HINSTANCE prev, char *cmd, int show)
{
  WNDCLASSW wc = { 0 };
  MSG msg;
  SetErrorMode (SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);     /* a faulty extension must not show a box about this program */
  setvbuf (stdout, NULL, _IOFBF, 65536);
  OleInitialize (NULL);
  wc.lpfnWndProc = proc; wc.hInstance = inst; wc.lpszClassName = L"ShellMenuHost";
  RegisterClassW (&wc);
  win = CreateWindowW (wc.lpszClassName, L"", 0, 0, 0, 0, 0, HWND_MESSAGE, NULL, inst, NULL);
  CloseHandle (CreateThread (NULL, 0, reader, NULL, 0, NULL));
  while (GetMessageW (&msg, NULL, 0, 0) > 0) { TranslateMessage (&msg); DispatchMessageW (&msg); }
  OleUninitialize ();
  return 0;
}
