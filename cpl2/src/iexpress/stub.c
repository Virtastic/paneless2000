/* The program at the front of a package that IExpress makes (iexpress.py). Our own, no part of Microsoft's wextract.exe; it reads the same
   resources (CABINET, TITLE, UPROMPT, LICENSE, RUNPROGRAM, POSTRUNPROGRAM, FINISHMSG, SHOWWINDOW, REBOOT, EXTRACTOPT), so other tools can
   open the packages.  Runs on Windows 2000 and later (32 bit, no C library) and in Wine.   Build: build.sh */
#define _WIN32_WINNT 0x0500
#define WINVER 0x0500
#define UNICODE
#include <windows.h>
#include <setupapi.h>
#include <shlobj.h>
#include <shellapi.h>
#include "stub.h"

#define LONG 1024
static HINSTANCE inst;
static WCHAR title[256], dir[LONG], text[4096], given[LONG], license[32768];
static BOOL quiet, only, all, stopped, bad;
static DWORD opt;
static HWND box;

void *memset (void *d, int c, size_t n) { volatile char *p = d; while (n--) *p++ = (char) c; return d; }
void *memcpy (void *d, const void *s, size_t n) { volatile char *p = d; const char *q = s; while (n--) *p++ = *q++; return d; }

static const void *
res (const WCHAR *name, DWORD *len)
{
  HRSRC r = FindResourceW (NULL, name, (LPCWSTR) RT_RCDATA);
  *len = r ? SizeofResource (NULL, r) : 0;
  return r ? LockResource (LoadResource (NULL, r)) : NULL;
}

/* a text of the package; "" when it is not there or "<None>" */
static BOOL
words (const WCHAR *name, WCHAR *out, int room)
{
  DWORD n;
  const char *s = res (name, &n);
  int k = s && n ? MultiByteToWideChar (1252, 0, s, n, out, room - 1) : 0;
  out[k] = 0;
  if (!lstrcmpiW (out, L"<None>"))
    out[0] = 0;
  return out[0] != 0;
}

static DWORD
number (const WCHAR *name)
{
  DWORD n;
  const BYTE *b = res (name, &n);
  return b && n >= 4 ? b[0] | b[1] << 8 | b[2] << 16 | (DWORD) b[3] << 24 : 0;
}

static int
say (UINT id, const WCHAR *with, UINT kind)
{
  static WCHAR f[1024], t[2048];
  if (quiet)
    return (kind & 0xf) == MB_YESNO ? IDYES : IDOK;
  LoadStringW (inst, id, f, 1024);
  wsprintfW (t, f, with ? with : L"");
  return MessageBoxW (box, t, title, kind | MB_SETFOREGROUND);
}

static void
join (WCHAR *out, const WCHAR *a, const WCHAR *b)
{
  int n = lstrlenW (a);
  lstrcpynW (out, a, LONG - 1);
  if (n && n < LONG - 2 && out[n - 1] != '\\')
    out[n++] = '\\', out[n] = 0;
  if (n + lstrlenW (b) < LONG)
    lstrcatW (out, b);
}

static BOOL
is_dir (const WCHAR *p)
{
  DWORD a = GetFileAttributesW (p);
  return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY);
}

static BOOL
make_dir (const WCHAR *path)          /* with the folders above it */
{
  static WCHAR p[LONG];
  int i;
  lstrcpynW (p, path, LONG);
  for (i = 3; p[i]; i++)
    if (p[i] == '\\') {
      p[i] = 0;
      if (!is_dir (p))
        CreateDirectoryW (p, NULL);
      p[i] = '\\';
    }
  return is_dir (path) || CreateDirectoryW (path, NULL) || is_dir (path);
}

/* the folder this program made itself, with all that is in it; links are taken away, not followed */
static void
clear (const WCHAR *path)
{
  WIN32_FIND_DATAW *d = HeapAlloc (GetProcessHeap (), 0, sizeof *d + 2 * LONG * sizeof (WCHAR));
  WCHAR *p = (WCHAR *) (d + 1);
  HANDLE h;
  if (!d)
    return;
  join (p, path, L"*");
  h = FindFirstFileW (p, d);
  if (h != INVALID_HANDLE_VALUE) {
    do {
      if (!lstrcmpW (d->cFileName, L".") || !lstrcmpW (d->cFileName, L".."))
        continue;
      join (p, path, d->cFileName);
      if (d->dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
        if (d->dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)
          RemoveDirectoryW (p);
        else
          clear (p);
      } else {
        SetFileAttributesW (p, FILE_ATTRIBUTE_NORMAL);
        DeleteFileW (p);
      }
    } while (FindNextFileW (h, d));
    FindClose (h);
  }
  RemoveDirectoryW (path);
  HeapFree (GetProcessHeap (), 0, d);
}

static void
middle (HWND w)
{
  RECT r;
  GetWindowRect (w, &r);
  SetWindowPos (w, 0, (GetSystemMetrics (SM_CXSCREEN) - r.right + r.left) / 2, (GetSystemMetrics (SM_CYSCREEN) - r.bottom + r.top) / 2, 0, 0, SWP_NOSIZE | SWP_NOZORDER);
  SetWindowTextW (w, title);
  SetForegroundWindow (w);
}

static INT_PTR CALLBACK
on_license (HWND w, UINT m, WPARAM wp, LPARAM lp)
{
  if (m == WM_INITDIALOG) {
    middle (w);
    SetDlgItemTextW (w, IDC_TEXT, license);
    SetFocus (GetDlgItem (w, IDYES));
    return FALSE;
  }
  if (m == WM_COMMAND && (LOWORD (wp) == IDYES || LOWORD (wp) == IDNO || LOWORD (wp) == IDCANCEL))
    return EndDialog (w, LOWORD (wp) == IDYES), TRUE;
  return FALSE;
}

static INT_PTR CALLBACK
on_folder (HWND w, UINT m, WPARAM wp, LPARAM lp)
{
  if (m == WM_INITDIALOG) {
    middle (w);
    SendDlgItemMessageW (w, IDC_TEXT, EM_LIMITTEXT, MAX_PATH - 1, 0);
    return TRUE;
  }
  if (m != WM_COMMAND)
    return FALSE;
  if (LOWORD (wp) == IDC_BROWSE) {
    BROWSEINFOW b;
    LPITEMIDLIST l;
    WCHAR p[MAX_PATH], t[256];
    LoadStringW (inst, IDS_SELECT, t, 256);
    memset (&b, 0, sizeof b);
    b.hwndOwner = w;
    b.lpszTitle = t;
    b.ulFlags = BIF_RETURNONLYFSDIRS;
    l = SHBrowseForFolderW (&b);
    if (l && SHGetPathFromIDListW (l, p))
      SetDlgItemTextW (w, IDC_TEXT, p);
    if (l)
      CoTaskMemFree (l);
    return TRUE;
  }
  if (LOWORD (wp) == IDOK) {
    HWND before = box;
    BOOL ok = FALSE;
    box = w;
    GetDlgItemTextW (w, IDC_TEXT, dir, MAX_PATH);
    if (!dir[0] || !((dir[1] == ':' && dir[2] == '\\') || (dir[0] == '\\' && dir[1] == '\\')))
      say (IDS_FULLPATH, NULL, MB_ICONEXCLAMATION);
    else if (is_dir (dir))
      ok = TRUE;
    else if (say (IDS_CREATE, dir, MB_YESNO | MB_ICONQUESTION) == IDYES) {
      ok = make_dir (dir);
      if (!ok)
        say (IDS_NOCREATE, dir, MB_ICONEXCLAMATION);
    }
    box = before;
    if (ok)
      EndDialog (w, TRUE);
    return TRUE;
  }
  if (LOWORD (wp) == IDCANCEL)
    return EndDialog (w, FALSE), TRUE;
  return FALSE;
}

static INT_PTR CALLBACK
on_over (HWND w, UINT m, WPARAM wp, LPARAM lp)
{
  if (m == WM_INITDIALOG) {
    middle (w);
    SetDlgItemTextW (w, IDC_TEXT, (WCHAR *) lp);
    return TRUE;
  }
  if (m == WM_COMMAND)
    return EndDialog (w, LOWORD (wp)), TRUE;
  return FALSE;
}

static INT_PTR CALLBACK
on_progress (HWND w, UINT m, WPARAM wp, LPARAM lp)
{
  if (m == WM_INITDIALOG)
    return middle (w), TRUE;
  if (m == WM_COMMAND && LOWORD (wp) == IDCANCEL) {
    if (say (IDS_SURE, NULL, MB_YESNO | MB_ICONQUESTION) == IDYES)
      stopped = TRUE;
    return TRUE;
  }
  return FALSE;
}

static void
pump (void)
{
  MSG m;
  while (PeekMessageW (&m, 0, 0, 0, PM_REMOVE))
    if (!box || !IsDialogMessageW (box, &m)) {
      TranslateMessage (&m);
      DispatchMessageW (&m);
    }
}

static UINT CALLBACK
on_file (PVOID ctx, UINT what, UINT_PTR p1, UINT_PTR p2)
{
  if (what == SPFILENOTIFY_FILEINCABINET) {
    FILE_IN_CABINET_INFO_W *f = (FILE_IN_CABINET_INFO_W *) p1;
    const WCHAR *n = f->NameInCabinet;
    WCHAR *full = f->FullTargetName;
    int i, k;
    pump ();
    if (stopped)
      return FILEOP_ABORT;
    /* a name that leads out of the folder is never followed */
    for (i = 0; n[i]; i++)
      if (n[i] == ':' || n[i] == '/' || (n[i] == '.' && n[i + 1] == '.' && (!i || n[i - 1] == '\\')) || (n[i] == '\\' && !i))
        return bad = TRUE, FILEOP_ABORT;
    k = lstrlenW (dir);
    if (k + i + 2 > MAX_PATH)
      return bad = TRUE, FILEOP_ABORT;
    lstrcpyW (full, dir);
    if (full[k - 1] != '\\')
      full[k++] = '\\';
    lstrcpyW (full + k, n);
    for (i = lstrlenW (full); i > k && full[i] != '\\'; i--);
    if (i > k) {
      full[i] = 0;
      make_dir (full);
      full[i] = '\\';
    }
    if (box)
      SetDlgItemTextW (box, IDC_TEXT, n);
    if (GetFileAttributesW (full) != INVALID_FILE_ATTRIBUTES) {
      if (!all && !quiet) {
        int a = DialogBoxParamW (inst, MAKEINTRESOURCEW (DLG_OVER), box, on_over, (LPARAM) full);
        if (a == IDC_ALL)
          all = TRUE;
        else if (a != IDYES)
          return FILEOP_SKIP;
      }
      SetFileAttributesW (full, FILE_ATTRIBUTE_NORMAL);
    }
    return FILEOP_DOIT;
  }
  if (what == SPFILENOTIFY_FILEEXTRACTED)
    return ((FILEPATHS_W *) p1)->Win32Error;
  return what == SPFILENOTIFY_NEEDNEWCABINET ? ERROR_FILE_NOT_FOUND : NO_ERROR;
}

static BOOL
extract (void)
{
  static WCHAR tmp[MAX_PATH], cab[MAX_PATH];
  DWORD n, done;
  const void *b = res (L"CABINET", &n);
  HANDLE h;
  BOOL ok;
  if (!b)
    return say (IDS_DAMAGED, NULL, MB_ICONERROR), FALSE;
  GetTempPathW (MAX_PATH - 16, tmp);
  if (!GetTempFileNameW (tmp, L"ixp", 0, cab))
    return say (IDS_FAILED, NULL, MB_ICONERROR), FALSE;
  h = CreateFileW (cab, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_TEMPORARY, NULL);
  ok = h != INVALID_HANDLE_VALUE && WriteFile (h, b, n, &done, NULL) && done == n;
  if (h != INVALID_HANDLE_VALUE)
    CloseHandle (h);
  if (ok) {
    if (!quiet && !(opt & OPT_HIDE)) {
      box = CreateDialogParamW (inst, MAKEINTRESOURCEW (DLG_PROGRESS), 0, on_progress, 0);
      ShowWindow (box, SW_SHOW);
      pump ();
    }
    ok = SetupIterateCabinetW (cab, 0, on_file, NULL);
    if (box)
      DestroyWindow (box), box = 0;
  }
  DeleteFileW (cab);
  ok = ok && !stopped && !bad;
  if (!ok && !stopped)
    say (bad ? IDS_DAMAGED : IDS_FAILED, NULL, MB_ICONERROR);
  return ok;
}

static BOOL
ends (const WCHAR *s, const WCHAR *with)
{
  int a = lstrlenW (s), b = lstrlenW (with);
  return a >= b && !lstrcmpiW (s + a - b, with);
}

/* a program of the package, or a command; waits for its end */
static DWORD
run (const WCHAR *cmd)
{
  static WCHAR line[LONG * 3], first[LONG], full[LONG], sys[MAX_PATH];
  static const WORD how[4] = { SW_SHOWNORMAL, SW_HIDE, SW_SHOWMINNOACTIVE, SW_SHOWMAXIMIZED };
  const WCHAR *rest = cmd;
  STARTUPINFOW si;
  PROCESS_INFORMATION pi;
  DWORD code = 0, show = number (L"SHOWWINDOW");
  int i = 0;
  WCHAR end = ' ';
  join (full, dir, cmd);
  if (cmd[0] != '"' && GetFileAttributesW (full) != INVALID_FILE_ATTRIBUTES) {          /* a name with blanks, nothing after it */
    lstrcpynW (first, cmd, LONG);
    rest = L"";
  } else {
    if (*rest == '"')
      end = '"', rest++;
    while (*rest && *rest != end && i < LONG - 1)
      first[i++] = *rest++;
    first[i] = 0;
    if (*rest == '"')
      rest++;
    join (full, dir, first);
  }
  if (GetFileAttributesW (full) == INVALID_FILE_ATTRIBUTES)
    lstrcpynW (full, first, LONG);
  if (ends (first, L".inf")) {
    GetSystemDirectoryW (sys, MAX_PATH);
    wsprintfW (line, L"\"%s\\rundll32.exe\" setupapi.dll,InstallHinfSection DefaultInstall 132 ", sys);
    lstrcatW (line, full);
  } else {
    lstrcpyW (line, L"\"");
    lstrcatW (line, full);
    lstrcatW (line, L"\"");
    if (lstrlenW (rest) < LONG)
      lstrcatW (line, rest);
  }
  memset (&si, 0, sizeof si);
  si.cb = sizeof si;
  si.dwFlags = show && show < 4 ? STARTF_USESHOWWINDOW : 0;
  si.wShowWindow = how[show & 3];
  if (CreateProcessW (NULL, line, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi))
    CloseHandle (pi.hThread);
  else {
    SHELLEXECUTEINFOW x;                /* needs an administrator (later Windows), or is a document */
    memset (&x, 0, sizeof x);
    x.cbSize = sizeof x;
    x.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_FLAG_NO_UI;
    x.lpFile = full;
    x.lpParameters = rest;
    x.lpDirectory = dir;
    x.nShow = how[show & 3];
    if (!ShellExecuteExW (&x))
      return say (IDS_NORUN, cmd, MB_ICONERROR), GetLastError ();
    pi.hProcess = x.hProcess;
  }
  if (pi.hProcess) {
    while (MsgWaitForMultipleObjects (1, &pi.hProcess, FALSE, INFINITE, QS_ALLINPUT) == WAIT_OBJECT_0 + 1)
      pump ();
    GetExitCodeProcess (pi.hProcess, &code);
    CloseHandle (pi.hProcess);
  }
  return code;
}

static void
restart (DWORD code)
{
  DWORD r = number (L"REBOOT");
  HANDLE t;
  TOKEN_PRIVILEGES p;
  if (!(r & REBOOT_ALWAYS) && !((r & REBOOT_IFNEEDED) && code == 3010))
    return;
  if (quiet || (!(r & REBOOT_SILENT) && say (IDS_RESTART, NULL, MB_YESNO | MB_ICONQUESTION) != IDYES))
    return;
  if (OpenProcessToken (GetCurrentProcess (), TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY, &t)) {
    LookupPrivilegeValueW (NULL, L"SeShutdownPrivilege", &p.Privileges[0].Luid);
    p.PrivilegeCount = 1;
    p.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED;
    AdjustTokenPrivileges (t, FALSE, &p, 0, NULL, NULL);
    CloseHandle (t);
  }
  ExitWindowsEx (EWX_REBOOT, 0);
}

static BOOL
options (const WCHAR *c)
{
  WCHAR end = *c == '"' ? '"' : ' ';
  int i;
  for (c += end == '"'; *c && *c != end; c++);
  c += *c == '"';
  for (;;) {
    while (*c == ' ' || *c == '\t')
      c++;
    if (!*c)
      return TRUE;
    if (*c != '/' && *c != '-')
      return FALSE;
    c++;
    if (*c == 'q' || *c == 'Q') {
      quiet = TRUE;
      for (c++; *c && *c != ' '; c++);
    } else if ((*c == 'c' || *c == 'C') && (c[1] == ' ' || !c[1])) {
      only = TRUE;
      c++;
    } else if ((*c == 't' || *c == 'T') && c[1] == ':') {
      c += 2;
      end = *c == '"' ? '"' : ' ';
      c += end == '"';
      for (i = 0; *c && *c != end && i < MAX_PATH - 1; given[i++] = *c++);
      given[i] = 0;
      c += *c == '"';
    } else
      return FALSE;
  }
}

static DWORD
work (void)
{
  static WCHAR cmd[LONG], post[LONG];
  BOOL own = FALSE, program;
  DWORD code = 0;
  int i;
  if (!words (L"TITLE", title, 256))
    lstrcpyW (title, L"IExpress");
  opt = number (L"EXTRACTOPT");
  if (!options (GetCommandLineW ()))
    return say (IDS_USAGE, NULL, MB_ICONINFORMATION), 1;
  program = words (L"RUNPROGRAM", cmd, LONG) && !only;
  if (!quiet && !only) {
    if (words (L"UPROMPT", text, 4096) && MessageBoxW (0, text, title, MB_YESNO | MB_ICONQUESTION | MB_SETFOREGROUND) != IDYES)
      return ERROR_CANCELLED;
    if (words (L"LICENSE", license, 32768) && DialogBoxParamW (inst, MAKEINTRESOURCEW (DLG_LICENSE), 0, on_license, 0) != 1)
      return ERROR_CANCELLED;
  }
  if (given[0]) {
    lstrcpyW (dir, given);
    if (!make_dir (dir))
      return say (IDS_NOCREATE, dir, MB_ICONERROR), 1;
  } else if (!program) {
    if (quiet || DialogBoxParamW (inst, MAKEINTRESOURCEW (DLG_FOLDER), 0, on_folder, 0) != 1)
      return ERROR_CANCELLED;
  } else {
    WCHAR tmp[MAX_PATH];
    GetTempPathW (MAX_PATH - 16, tmp);
    for (i = 0; i < 1000 && !own; i++) {
      wsprintfW (dir, L"%sIXP%03d.TMP", tmp, i);
      own = CreateDirectoryW (dir, NULL);
    }
    if (!own)
      return say (IDS_NOCREATE, dir, MB_ICONERROR), 1;
  }
  if (!extract ())
    code = stopped ? ERROR_CANCELLED : 1;
  else if (program) {
    code = run (cmd);
    if (words (L"POSTRUNPROGRAM", post, LONG))
      run (post);
  }
  if (own) {
    SetCurrentDirectoryW (L"\\");
    clear (dir);
  }
  if (stopped || bad)
    return code;
  if (!quiet && !only && words (L"FINISHMSG", text, 4096))
    MessageBoxW (0, text, title, MB_ICONINFORMATION | MB_SETFOREGROUND);
  if (program)
    restart (code);
  return code;
}

void WINAPI
start (void)
{
  inst = GetModuleHandleW (NULL);
  CoInitialize (NULL);
  ExitProcess (work ());
}
