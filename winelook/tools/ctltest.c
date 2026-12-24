#include <windows.h>
#include <commctrl.h>
#include <commdlg.h>
static INT_PTR CALLBACK dlgproc(HWND h, UINT m, WPARAM w, LPARAM l)
{
  if (m == WM_INITDIALOG) {
    TCITEMA ti = { TCIF_TEXT }; LVCOLUMNA c = { LVCF_TEXT|LVCF_WIDTH }; LVITEMA it = { LVIF_TEXT };
    TVINSERTSTRUCTA tv = {0}; HTREEITEM r; int i;
    const char *tabs[] = {"General", "Hardware", "Advanced"};
    for (i = 0; i < 3; i++) { ti.pszText = (char*)tabs[i]; SendDlgItemMessageA(h,100,TCM_INSERTITEMA,i,(LPARAM)&ti); }
    SendDlgItemMessageA(h,106,CB_ADDSTRING,0,(LPARAM)"Standard");
    SendDlgItemMessageA(h,106,CB_ADDSTRING,0,(LPARAM)"Custom");
    SendDlgItemMessageA(h,106,CB_SETCURSEL,0,0);
    for (i = 0; i < 6; i++) { char b[32]; wsprintfA(b,"List item %d",i+1); SendDlgItemMessageA(h,107,LB_ADDSTRING,0,(LPARAM)b); }
    SendDlgItemMessageA(h,107,LB_SETCURSEL,1,0);
    c.cx = 70; c.pszText = "Name"; SendDlgItemMessageA(h,108,LVM_INSERTCOLUMNA,0,(LPARAM)&c);
    c.cx = 60; c.pszText = "Size"; SendDlgItemMessageA(h,108,LVM_INSERTCOLUMNA,1,(LPARAM)&c);
    it.pszText = "readme.txt"; SendDlgItemMessageA(h,108,LVM_INSERTITEMA,0,(LPARAM)&it);
    it.iItem = 1; it.pszText = "setup.exe"; SendDlgItemMessageA(h,108,LVM_INSERTITEMA,0,(LPARAM)&it);
    tv.hInsertAfter = TVI_LAST; tv.item.mask = TVIF_TEXT; tv.item.pszText = "My Computer";
    r = (HTREEITEM)SendDlgItemMessageA(h,109,TVM_INSERTITEMA,0,(LPARAM)&tv);
    tv.hParent = r; tv.item.pszText = "Local Disk (C:)"; SendDlgItemMessageA(h,109,TVM_INSERTITEMA,0,(LPARAM)&tv);
    tv.item.pszText = "Control Panel"; SendDlgItemMessageA(h,109,TVM_INSERTITEMA,0,(LPARAM)&tv);
    SendDlgItemMessageA(h,109,TVM_EXPAND,TVE_EXPAND,(LPARAM)r);
    SendDlgItemMessageA(h,110,PBM_SETPOS,60,0);
    CheckDlgButton(h,101,BST_CHECKED); CheckDlgButton(h,102,BST_CHECKED);
    SetDlgItemTextA(h,105,"Administrator");
    return TRUE;
  }
  if (m == WM_COMMAND) switch (LOWORD(w)) {
    case IDOK: case IDCANCEL: EndDialog(h,0); return TRUE;
    case 120: MessageBoxA(h,"The file has been changed.\n\nDo you want to save the changes?","Control Test",MB_YESNOCANCEL|MB_ICONEXCLAMATION); return TRUE;
    case 121: { char f[260] = ""; OPENFILENAMEA o = { sizeof(o) }; o.hwndOwner = h; o.lpstrFile = f; o.nMaxFile = 260;
      o.lpstrFilter = "Text Documents (*.txt)\0*.txt\0All Files\0*.*\0"; o.Flags = OFN_EXPLORER|OFN_HIDEREADONLY; GetOpenFileNameA(&o); return TRUE; }
    case 122: *(volatile int*)0 = 1; return TRUE;
  }
  return FALSE;
}
int WINAPI WinMain(HINSTANCE hi, HINSTANCE p, LPSTR cmd, int show)
{
  INITCOMMONCONTROLSEX icc = { sizeof(icc), ICC_WIN95_CLASSES };
  InitCommonControlsEx(&icc);
  if (cmd && cmd[0] == 'm') { MessageBoxA(NULL,"The file has been changed.\n\nDo you want to save the changes?","Control Test",MB_YESNOCANCEL|MB_ICONEXCLAMATION); return 0; }
  if (cmd && cmd[0] == 'o') { char f[260] = ""; OPENFILENAMEA o = { sizeof(o) }; o.lpstrFile = f; o.nMaxFile = 260;
      o.lpstrFilter = "Text Documents (*.txt)\0*.txt\0All Files\0*.*\0"; o.Flags = OFN_EXPLORER|OFN_HIDEREADONLY; GetOpenFileNameA(&o); return 0; }
  if (cmd && cmd[0] == 'c') { *(volatile int*)0 = 1; }
  DialogBoxParamA(hi, MAKEINTRESOURCEA(1), NULL, dlgproc, 0);
  return 0;
}
