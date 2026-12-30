/*
 * w2kapp.exe - stands in the prefix under the names of the Windows 2000 programs that Wine does not have
 * (calc.exe, mspaint.exe, charmap.exe, sol.exe ...; the list is in apply-look). A Windows program that starts
 * one of them gets the desktop's own program, with the same file, and can wait for its end.
 *
 *   x86_64-w64-mingw32-gcc -municode -mwindows -Os -s -o w2kapp64.exe w2kapp.c w2kapp.res
 *   i686-w64-mingw32-gcc   -municode -mwindows -Os -s -o w2kapp32.exe w2kapp.c w2kapp.res
 */
#include <windows.h>
#include <shlwapi.h>

const char stand_in[] __attribute__((used)) = "paneless-stand-in";   /* apply-look knows its own copies by this */

typedef LONG (WINAPI *spawn_fn)(char * const argv[], int wait);
typedef char *(CDECL *unixname_fn)(const WCHAR *);

static char *text(const WCHAR *s)
{
    int n = WideCharToMultiByte(CP_UTF8, 0, s, -1, NULL, 0, NULL, NULL);
    char *r = HeapAlloc(GetProcessHeap(), 0, n);
    if (r) WideCharToMultiByte(CP_UTF8, 0, s, -1, r, n, NULL, NULL);
    return r;
}

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, WCHAR *cmdline, int show)
{
    HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    spawn_fn spawn = (spawn_fn)(void *)GetProcAddress(ntdll, "__wine_unix_spawnvp");
    unixname_fn unixname = (unixname_fn)(void *)GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "wine_get_unix_file_name");
    WCHAR self[MAX_PATH], cwd[MAX_PATH], full[32768], msg[512], **args, *name;
    char *argv[40];
    int i, count, n = 0;
    LONG ret = -1;
    MSG m;

    GetModuleFileNameW(NULL, self, MAX_PATH);
    name = PathFindFileNameW(self);
    PathRemoveExtensionW(name);
    CharLowerW(name);
    PeekMessageW(&m, 0, 0, 0, PM_NOREMOVE);         /* whoever waits for us to be ready for input goes on */
    MsgWaitForMultipleObjects(0, NULL, FALSE, 1, QS_ALLINPUT);     /* (only waiting on the queue counts) */

    if (spawn && unixname) {
        args = CommandLineToArgvW(GetCommandLineW(), &count);
        argv[n++] = (char *)"/usr/lib/paneless/wine/run-ours";
        argv[n++] = (char *)"--wait";
        argv[n] = GetCurrentDirectoryW(MAX_PATH, cwd) ? unixname(cwd) : NULL;
        if (!argv[n]) argv[n] = (char *)"/";
        n++;
        argv[n++] = text(name);
        for (i = 1; i < count && n < 39; i++) {
            char *p = NULL;
            if (args[i][0] != '/' && args[i][0] != '-' && GetFullPathNameW(args[i], 32768, full, NULL) &&
                GetFileAttributesW(full) != INVALID_FILE_ATTRIBUTES) p = unixname(full);
            argv[n++] = p ? p : text(args[i]);
        }
        argv[n] = NULL;
        ret = spawn(argv, TRUE);
    }
    if (ret >= 0 && ret != 125) return ret;
    wsprintfW(msg, L"Cannot find the file '%s' (or one of its components). Make sure the path and filename are correct "
                   L"and that all required libraries are available.", name);
    MessageBoxW(NULL, msg, self, MB_OK | MB_ICONSTOP);
    return 1;
}
