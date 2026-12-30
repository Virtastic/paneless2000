// File > Import > Messages and File > Export > Messages (oedialogs/, dialogs/port.mjs). Without this file: Thunderbird's Import and Export tabs.
import { use, main, modal } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
export function init(OE) {
  use(OE); const later = (win, f) => win.setTimeout(f, 0);
  OE.registerCommand("file.import.messages", win => { const own = () => main(win).toImport?.(), r = modal(win, "port", {}, own); if (r?.result == "other") later(win, own); });
  OE.registerCommand("file.export.messages", win => {
    if (OE.messageBox(win, { title: "Export", icon: "info", buttons: ["OK", "Cancel"], def: 0, text: "This will export messages from Outlook Express to mail folder files (mbox), which most e-mail programs can import." }) === 0) modal(win, "port-out", {}, () => main(win).toExport?.());
  });
}
