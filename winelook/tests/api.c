/* api.exe MODE: what programs expect of Windows' own programs; answers go to C:\api.txt */
#define COBJMACROS
#include <windows.h>
#include <shlobj.h>
#include <shellapi.h>
#include <shobjidl.h>
#include <stdio.h>
static FILE *o;
static void run(WCHAR *cmd, BOOL hidden)
{
    STARTUPINFOW si = {sizeof(si)}; PROCESS_INFORMATION pi; DWORD t = GetTickCount(), idle, w, code = 999;
    WCHAR b[300]; lstrcpyW(b, cmd);
    if (hidden) { si.dwFlags = STARTF_USESHOWWINDOW; si.wShowWindow = SW_HIDE; }
    if (!CreateProcessW(0, b, 0, 0, 0, 0, 0, 0, &si, &pi)) { fprintf(o, "%ls: error %lu\n", cmd, GetLastError()); return; }
    idle = WaitForInputIdle(pi.hProcess, 15000); fprintf(o, "%ls: idle=%lu after %lu ms, ", cmd, idle, GetTickCount() - t);
    w = WaitForSingleObject(pi.hProcess, 6000); GetExitCodeProcess(pi.hProcess, &code);
    fprintf(o, "wait=%lu code=%lu after %lu ms\n", w, code, GetTickCount() - t); fflush(o);
}
int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, WCHAR *c, int s)
{
    o = fopen("C:\\api.txt", "a"); CoInitialize(0); fprintf(o, "-- %d bit, %ls\n", (int)sizeof(void *) * 8, c);
    if (!wcscmp(c, L"wait")) { run(L"notepad.exe C:\\windows\\win.ini", 0); run(L"cmd /c exit 7", 1); run(L"notepad.exe", 1); run(L"regedit /s C:\\nothing.reg", 0); run(L"calc.exe", 0); run(L"dxdiag /t C:\\dx.txt", 0); }
    if (!wcscmp(c, L"calc")) run(L"calc.exe", 0);
    if (!wcscmp(c, L"dx")) { run(L"notepad.exe C:\\windows\\win.ini", 0); run(L"dxdiag /t C:\\dx.txt", 0); }
    if (!wcscmp(c, L"select")) { ITEMIDLIST *d = ILCreateFromPathW(L"C:\\windows\\win.ini"); fprintf(o, "select %08lx\n", SHOpenFolderAndSelectItems(d, 0, 0, 0)); }
    if (!wcscmp(c, L"flush")) { HKEY k; RegCreateKeyW(HKEY_CURRENT_USER, L"Software\\FlushTest", &k); RegSetValueExW(k, L"v", 0, REG_SZ, (BYTE *)L"now", 8); fprintf(o, "flush %ld\n", RegFlushKey(k)); fclose(o); Sleep(8000); return 0; }
    if (!wcscmp(c, L"multi")) { IFileOpenDialog *d; IShellItemArray *a; DWORD n = 0; HRESULT r = CoCreateInstance(&CLSID_FileOpenDialog, 0, CLSCTX_ALL, &IID_IFileOpenDialog, (void **)&d);
        IFileOpenDialog_SetOptions(d, FOS_ALLOWMULTISELECT); r = IFileOpenDialog_Show(d, 0); if (!r) { IFileOpenDialog_GetResults(d, &a); IShellItemArray_GetCount(a, &n);
        for (DWORD i = 0; i < n; i++) { IShellItem *it; WCHAR *t; IShellItemArray_GetItemAt(a, i, &it); IShellItem_GetDisplayName(it, SIGDN_FILESYSPATH, &t); fprintf(o, "  %ls\n", t); } } fprintf(o, "multi %08lx n=%lu\n", r, n); }
    if (!wcscmp(c, L"paths")) { WCHAR b[MAX_PATH]; GetCurrentDirectoryW(MAX_PATH, b); fprintf(o, "cwd %ls\n", b); GetModuleFileNameW(0, b, MAX_PATH); fprintf(o, "exe %ls\n", b); SHGetFolderPathW(0, CSIDL_PERSONAL, 0, 0, b); fprintf(o, "docs %ls\n", b);
        SHGetFolderPathW(0, CSIDL_DESKTOP, 0, 0, b); fprintf(o, "desk %ls\n", b); GetLogicalDriveStringsW(MAX_PATH, b); for (WCHAR *q = b; *q; q += wcslen(q) + 1) fprintf(o, "drive %ls %u\n", q, GetDriveTypeW(q));
        WIN32_FIND_DATAW f; HANDLE x = FindFirstFileW(L"C:\\Documents and Settings\\test\\*", &f); fprintf(o, "list %d\n", x != INVALID_HANDLE_VALUE); 
        GetTempPathW(MAX_PATH, b); fprintf(o, "temp %ls\n", b); HANDLE w = CreateFileW(L"C:\\Documents and Settings\\test\\w.txt", GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); fprintf(o, "write %d\n", w != INVALID_HANDLE_VALUE); if (GetFinalPathNameByHandleW(w, b, MAX_PATH, 0)) fprintf(o, "final %ls\n", b); }
    fclose(o); return 0;
}
