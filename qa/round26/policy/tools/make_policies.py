"""make_policies.py FOLDER OUT.json: the policies of Windows 2000 that something in this system obeys, with the CD's own names, places, limits and
explanations (FOLDER holds system.adm and wuau.adm, unpacked).  A new one needs a program that asks paneless_policy for it: never list one that nothing reads.
Fields of a policy: cls USER|MACHINE, path, title, explain, name (id of its main value; None: only its parts), key, reg, on, off (registry) and
parts [{kind TEXT|DROPDOWNLIST|NUMERIC|EDITTEXT|LISTBOX|CHECKBOX, label, name (id), key, reg, items, default, min, max, spin}].
The id is the value's name in the registry; "M:" stands before those of Computer Configuration, ".list" behind a list."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adm  # noqa: E402

USER = """NoWindowsUpdate NoRecentDocsMenu NoSetFolders NoNetworkConnections NoFavoritesMenu NoFind NoSMHelp NoRun ForceStartMenuLogOff StartMenuLogOff
NoClose NoChangeStartMenu NoSetTaskbar NoTrayContextMenu NoRecentDocsHistory ClearRecentDocsOnExit Intellimenus NoInstrumentation NoSMMyDocs
NoDesktop {450D8FBA-AD25-11D0-98A8-0800361B1103} NoPropertiesMyDocuments NoPropertiesMyComputer NoNetHood NoInternetIcon Wallpaper
NoControlPanel DisallowCpl RestrictCpl NoAddRemovePrograms NoRemovePage NoAddPage NoWindowsSetupPage NoAddFromCDorFloppy NoAddFromInternet
NoDispCPL NoDispBackgroundPage NoChangingWallPaper NoDispAppearancePage NoDispSettingsPage NoDispScrSavPage ScreenSaveActive SCRNSAVE.EXE
ScreenSaverIsSecure ScreenSaveTimeOut NoDeletePrinter NoAddPrinter
NoConfigCache SyncAtLogoff GoOfflineAction NoMakeAvailableOffline NoCacheViewer NoReminders
DisableCMD DisableRegistryTools RestrictRun DisallowRun NoDriveTypeAutoRun DisableTaskMgr DisableLockWorkstation DisableChangePassword NoLogoff Run.list
NoFolderOptions NoFileMenu NoNetConnectDisconnect NoShellSearchButton NoViewContextMenu NoManageMyComputerVerb NoDrives NoViewOnDrive NoHardwareTab
NoComputersNearMe NoEntireNetwork MaxRecentDocs RestrictAuthorMode TaskPropertyPages TaskExecution TaskCreation TaskDeletion
TaskBrowse DisableWindowsUpdateAccess""".split()
MACHINE = """NoDriveTypeAutoRun Run.list MaxGPOScriptWait NoConfigCache SyncAtLogoff GoOfflineAction NoMakeAvailableOffline NoCacheViewer NoReminders
TaskPropertyPages TaskExecution TaskCreation TaskDeletion TaskBrowse NoAutoUpdate""".split()
TASKS = {'Property Pages': 'TaskPropertyPages', 'Execution': 'TaskExecution', 'Task Creation': 'TaskCreation',
         'Task Deletion': 'TaskDeletion', 'Allow Browse': 'TaskBrowse'}


def ident(cls, kind, key, name):
    n = key.rsplit('\\', 1)[1] + '.list' if kind == 'LISTBOX' else TASKS.get(name, name)
    return n and ('M:' if cls == 'MACHINE' else '') + n


def main(folder, out):
    done, found = [], set()
    for f in ('system.adm', 'wuau.adm'):
        for p in adm.policies(os.path.join(folder, f)):
            q = {k: p[k] for k in ('cls', 'path', 'title', 'explain', 'key', 'on', 'off')}
            q['name'], q['reg'], q['parts'] = ident(p['cls'], '', p['key'], p['name']) if p['name'] else None, p['name'], []
            for a in p['parts']:
                b = {k: v for k, v in a.items() if k not in ('name', 'valueprefix', 'nosort', 'required')}
                b['name'], b['reg'] = None if a['kind'] == 'TEXT' else ident(p['cls'], a['kind'], a['key'], a['name']), a['name']
                if a['kind'] == 'TEXT':
                    b = {'kind': 'TEXT', 'label': a['label']}
                q['parts'].append(b)
            first = q['name'] or next((b['name'] for b in q['parts'] if b.get('name')), '')
            if first.removeprefix('M:') in (MACHINE if p['cls'] == 'MACHINE' else USER) and first not in found:
                found.add(first)
                done.append(q)
    left = [n for n in USER if n not in found] + ['M:' + n for n in MACHINE if 'M:' + n not in found]
    ids = [n for q in done for n in [q['name']] + [b.get('name') for b in q['parts']] if n]
    assert len(ids) == len(set(ids)), sorted(i for i in ids if ids.count(i) > 1)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(done, f, indent=1)
        f.write('\n')
    print(len(done), 'policies;', 'not found:', left)


main(*sys.argv[1:])
