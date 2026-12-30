// File > Identities and Switch Identity (oedialogs/, dialogs/ident.mjs). An identity is a Thunderbird profile.
// Leave this module out and the three commands stay greyed, as before.
import { use, modal } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
import * as I from "chrome://paneless-oe/content/dialogs/ident.sys.mjs";
export function init(OE) {
  use(OE); const on = () => !!I.current();     // null when Thunderbird was started with a folder of its own (--profile)
  OE.identityName = () => I.name(I.current());
  OE.registerCommand("identity.manage", win => modal(win, "ident", {}), on);
  OE.registerCommand("identity.new", win => modal(win, "ident-edit", { offer: true }), on);
  OE.registerCommand("identity.switch", win => modal(win, "ident-choose", {}), on);
}
