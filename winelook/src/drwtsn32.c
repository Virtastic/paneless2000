/*
 * drwtsn32.exe - PANELESS replacement for Wine's "Program Error" crash dialog.
 *
 * Registered as the AeDebug debugger of every PANELESS Wine prefix:
 *   HKLM\Software\Microsoft\Windows NT\CurrentVersion\AeDebug
 *     Debugger = "C:\WINDOWS\system32\drwtsn32.exe -p %ld -e %ld -g"   Auto = "1"
 * which is exactly the Windows 2000 default (Dr. Watson, Auto=1).
 *
 * When a program crashes, Windows 2000 shows a stop-icon box titled "Program Error"
 * (NotifyDialog in drwtsn32.exe on the CD):
 *   "<name> has generated errors and will be closed by Windows. You will need
 *    to restart the program.
 *
 *    An error log is being created."                                    [OK]
 * We show the same box, then let winedbg write the backtrace to the Dr. Watson
 * log path (so the "error log" really exists, for debugging) and make sure the
 * process is gone.
 *
 * Build (any machine with Wine's tools, output is a portable PE):
 *   winegcc -b x86_64-windows -mwindows -municode -o drwtsn32.exe drwtsn32.c -lshlwapi
 * or with mingw-w64:
 *   x86_64-w64-mingw32-gcc -municode -mwindows -O2 -o drwtsn32.exe drwtsn32.c -lshlwapi
 */
#include <windows.h>
#include <shlwapi.h>

static DWORD parse_num(const WCHAR *s)
{
    DWORD v = 0;
    while (*s == ' ') s++;
    if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) {
        for (s += 2; *s; s++) {
            if (*s >= '0' && *s <= '9') v = v * 16 + (*s - '0');
            else if (*s >= 'a' && *s <= 'f') v = v * 16 + (*s - 'a' + 10);
            else if (*s >= 'A' && *s <= 'F') v = v * 16 + (*s - 'A' + 10);
            else break;
        }
    } else {
        for (; *s >= '0' && *s <= '9'; s++) v = v * 10 + (*s - '0');
    }
    return v;
}

int WINAPI wWinMain(HINSTANCE hi, HINSTANCE prev, LPWSTR cmdline, int show)
{
    int argc, i;
    WCHAR **argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    DWORD pid = 0;
    HANDLE event = NULL, proc;
    WCHAR path[MAX_PATH] = L"", name[MAX_PATH] = L"This program", text[1024];
    DWORD len = MAX_PATH;

    for (i = 1; argv && i < argc; i++) {
        if (!lstrcmpiW(argv[i], L"-p") && i + 1 < argc) pid = parse_num(argv[++i]);
        else if (!lstrcmpiW(argv[i], L"-e") && i + 1 < argc) event = (HANDLE)(ULONG_PTR)parse_num(argv[++i]);
    }
    if (!pid) return 1;   /* started by hand: Win2K's drwtsn32 would show its settings; do nothing */

    proc = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_TERMINATE | SYNCHRONIZE, FALSE, pid);
    if (proc && QueryFullProcessImageNameW(proc, 0, path, &len)) lstrcpynW(name, PathFindFileNameW(path), MAX_PATH);
    /* a program for Windows 3.x runs in ntvdm.exe, here Wine's file of that kind */
    if (!lstrcmpiW(name, L"winevdm.exe")) lstrcpyW(name, L"ntvdm.exe");

    wsprintfW(text, L"%s has generated errors and will be closed by Windows. "
                    L"You will need to restart the program.\n\nAn error log is being created.", name);
    MessageBoxW(NULL, text, L"Program Error", MB_OK | MB_ICONSTOP | MB_SETFOREGROUND | MB_SYSTEMMODAL);

    /* Write the log the box promised: winedbg --auto attaches with our event,
     * dumps a backtrace and kills the process.  Win2K's log lives in
     * %ALLUSERSPROFILE%\Documents\DrWatson\drwtsn32.log. */
    {
        WCHAR dir[MAX_PATH], log[MAX_PATH], cmd[512];
        STARTUPINFOW si = { sizeof(si) };
        PROCESS_INFORMATION pi;
        SECURITY_ATTRIBUTES sa = { sizeof(sa), NULL, TRUE };
        HANDLE out;

        if (!GetEnvironmentVariableW(L"ALLUSERSPROFILE", dir, MAX_PATH)) GetWindowsDirectoryW(dir, MAX_PATH);
        lstrcatW(dir, L"\\Documents"); CreateDirectoryW(dir, NULL);
        lstrcatW(dir, L"\\DrWatson"); CreateDirectoryW(dir, NULL);
        wsprintfW(log, L"%s\\drwtsn32.log", dir);
        out = CreateFileW(log, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, OPEN_ALWAYS, 0, NULL);
        wsprintfW(cmd, L"winedbg.exe --auto %lu %lu", pid, (DWORD)(ULONG_PTR)event);
        si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
        si.wShowWindow = SW_HIDE;
        si.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
        si.hStdOutput = si.hStdError = (out != INVALID_HANDLE_VALUE) ? out : NULL;
        if (event && CreateProcessW(NULL, cmd, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, NULL, &si, &pi)) {
            WaitForSingleObject(pi.hProcess, 20000);
            CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
        }
        if (out != INVALID_HANDLE_VALUE) CloseHandle(out);
    }
    if (proc) {
        if (WaitForSingleObject(proc, 0) == WAIT_TIMEOUT) TerminateProcess(proc, 0xC0000005);
        CloseHandle(proc);
    }
    if (event) { SetEvent(event); CloseHandle(event); }
    return 0;
}
