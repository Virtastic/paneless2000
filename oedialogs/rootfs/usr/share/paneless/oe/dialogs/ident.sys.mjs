// Outlook Express identities = Thunderbird profiles: each has its own accounts, messages, contacts and settings.
// Everything goes through Thunderbird's own profile service. No file of a profile is ever deleted here.
const { OE } = ChromeUtils.importESModule("chrome://paneless-oe/content/oe.sys.mjs");
const PS = Cc["@mozilla.org/toolkit/profile-service;1"].getService(Ci.nsIToolkitProfileService);
const FIRST = /^default(-(default|release|esr|beta|nightly))?$/, MAIN = "Main Identity", BAD = /[\\/:*?"<>|\x00-\x1f]/;
export const current = () => PS.currentProfile;
export const start = () => PS.defaultProfile;
export const name = p => (p ? (FIRST.test(p.name) ? MAIN : p.name) : MAIN);
const empty = p => { try { return ![...p.rootDir.directoryEntries].some(f => f.leafName == "prefs.js"); } catch (e) { return true; } };
/** the profiles as identities; the unused "default" that Thunderbird creates beside its real first profile is left out */
export const list = () => [...PS.profiles].filter(p => p == current() || p == start() || !FIRST.test(p.name) || !empty(p)).sort((a, b) => name(a).localeCompare(name(b)));
/** what is wrong with a new name, as [text, title], or null */
export function problem(n, own) {
  if (!n) return ["You must enter an identity name", "Name Missing"];
  if (/\(default\)/i.test(n)) return ["The identity name cannot include (Default).", "Name Problem"];
  if (BAD.test(n)) return ['An identity name cannot contain any of the following characters:\n\\ / : * ? " < > |', "Name Problem"];
  if ([...PS.profiles].some(p => p != own && [p.name.toLowerCase(), name(p).toLowerCase()].includes(n.toLowerCase())) || (FIRST.test(n) && n != own?.name)) return ["Identity name is already in use. Choose another.", "Identity Name In Use"];
  return null;
}
const save = () => PS.asyncFlush();          // rejects when another program changed the list meanwhile
export async function create(n) { const p = PS.createProfile(null, n, "aboutprofiles"), s = start(); if (!s && current()) PS.defaultProfile = current(); await save(); return p; }
export async function rename(p, n) { if (name(p) == n) return; p.name = n; await save(); }
export async function setStart(p) { PS.defaultProfile = p; await save(); }
/** open in another window? */
export function busy(p) { try { p.lock({}).unlock(); return false; } catch (e) { return true; } }
/** takes the identity off the list; its folder stays where it is */
export async function remove(p) { if (p == current()) throw new Error("current identity"); if (p == start() || !start()) PS.defaultProfile = current(); p.remove(false); await save(); }
// "Do you want to save changes to this message?" belongs to the message window: bring that to the front, or the question stays behind
const raise = () => { for (const c of Services.wm.getEnumerator("msgcompose")) c.focus(); };
/** File > Exit, asked for from a dialog that has closed */
export function leave(w) { raise(); w.setTimeout(() => OE.run("app.exit", w), 200); }
/** starts Outlook Express with the other identity and closes this one, unless an open window says no (an unsaved message) */
export function switchFrom(w, p) {
  raise(); w.setTimeout(() => {
    try {
      const no = Cc["@mozilla.org/supports-PRBool;1"].createInstance(Ci.nsISupportsPRBool); Services.obs.notifyObservers(no, "quit-application-requested");
      if (!no.data) { Services.startup.createInstanceWithProfile(p); Services.startup.quit(Ci.nsIAppStartup.eAttemptQuit); return; }
    } catch (e) { OE.log("switch identity: " + e); }
    OE.messageBox(w, { text: "The current identity could not be changed because one of the applications was unable to switch.\nClose any open dialog boxes in other applications before trying again.", title: "Identity Switch Cancelled", icon: "warning", buttons: ["OK"], def: 0 });
  }, 200);
}
