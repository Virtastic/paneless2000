// Starts the dialog named in window.arguments[0].dlg. A dialog that fails to build closes itself and reports back, so the
// caller (modules/50-dialogs.sys.mjs) can open Thunderbird's own dialog instead.
import { OE, start } from "chrome://paneless-oe/content/dialogs/engine.mjs";
const arg = window.arguments?.[0]?.wrappedJSObject || window.arguments?.[0] || {};
try {
  if (!/^[a-z0-9-]+$/.test(arg.dlg || "")) throw new Error("no such dialog: " + arg.dlg);
  const [file, fn] = arg.dlg.split("-");
  const mod = await import(`chrome://paneless-oe/content/dialogs/${file}.mjs`);
  await start(mod[fn || "main"], arg);
} catch (e) {
  OE.log("dialog " + arg.dlg + " failed: " + e + "\n" + e.stack);
  console.error(e);
  arg.failed = String(e);
  arg.onfail?.(e);
  window.close();
}
