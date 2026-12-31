// File > Import > Messages and File > Export > Messages (oedialogs/, dialogs/port.mjs). Without this file: Thunderbird's Import and Export tabs.
// File > Import > Mail / News Account Settings: the same wizard, at the page for other programs and backups.
import { use, main, modal } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
export function init(OE) {
  use(OE);
  // imported accounts are in the settings file now: the program starts again before it writes its own over them
  const wizard = (win, a) => { const w = main(win), r = modal(win, "port", a, () => w.toImport?.()); if (r?.result?.restart) w.setTimeout(() => OE.S.MailUtils.restartApplication(), 0); };
  // Internet Accounts > Export: accounts, messages, address books and settings in one file, which Import reads again
  OE.registerCommand("backup.export", win => {
    const w = main(win), f = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker); f.init(w.browsingContext, "Export", Ci.nsIFilePicker.modeSave); f.defaultString = "Outlook Express Backup.zip"; f.defaultExtension = "zip"; f.appendFilter("Backup Files (*.zip)", "*.zip");
    f.open(rv => {
      if (rv == Ci.nsIFilePicker.returnCancel) return;
      const r = modal(w, "port-run", { title: "Export", verb: "Exporting", fixed: true, job: async o => { const { ProfileExporter } = ChromeUtils.importESModule("resource:///modules/ProfileExporter.sys.mjs"), x = new ProfileExporter(); x.onProgress = (n, of) => o.part(n / of); await x.startExport(f.file); return { count: 1 }; } }, () => w.toExport?.());
      if (r) OE.messageBox(w, r.result ? { title: "Export", icon: "info", text: "The accounts, messages, address books and settings of Outlook Express were exported.\n\nThe file also contains the saved passwords. Keep it in a safe place." } : { title: "Export", icon: "error", text: "The export could not be completed. Check that the disk is not full or write-protected, and try again." });
    });
  });
  OE.registerCommand("file.import.messages", win => wizard(win, {}));
  for (const id of ["mailaccount", "newsaccount"]) OE.registerCommand("file.import." + id, win => wizard(win, { start: "other", accounts: true }));
  OE.registerCommand("file.export.messages", win => {
    if (OE.messageBox(win, { title: "Export", icon: "info", buttons: ["OK", "Cancel"], def: 0, text: "This will export messages from Outlook Express to mail folder files (mbox), which most e-mail programs can import." }) === 0) modal(win, "port-out", {}, () => main(win).toExport?.());
  });
}
