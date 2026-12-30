/* The security zones of Internet Explorer 5 (Internet Options > Security). What is chosen there comes as one preference, paneless.ie.zones, checked in
 * section 4 of paneless.cfg. A zone can only take something away from a Web site: there is no way here to allow anything that Firefox does not allow.
 *   script    a Content-Security-Policy is added to the page's answer (sandbox without scripts, script-src 'none'): pages, frames, plug-in content
 *   plugins   object-src 'none'                      font   font-src 'none'                      submit   form-action https:
 *   cookies   no Cookie and no Set-Cookie header, and Firefox's own permission "cookie" = deny for this session; stored: "only for this session"
 *   download  the answer is stopped, the File Download box does not open, and the download list refuses it */
const PREF = "paneless.ie.zones", P = Ci.nsIContentPolicy, OK = 0, NO = 3;
const KEYS = ["plugins", "cookies", "session", "download", "font", "submit", "script"];
const HIGH = { plugins: NO, cookies: NO, session: NO, download: NO, font: NO, submit: OK, script: NO }, FREE = Object.fromEntries(KEYS.map(k => [k, OK]));
const DEFAULT = { internet: 2, intranet: 3, trusted: 4, restricted: 1 };
const err = (t, e) => Services.console.logStringMessage("paneless-ie5: zones: " + t + ": " + e + "\n" + (e?.stack || ""));
let rules = {}, lists = {}, flags = { local: true, bypass: true }, plain = true, seen = new Set(), told = 0;

const bare = h => h.toLowerCase().replace(/^\[|\]$/g, "").replace(/\.+$/, "");
/** "*://*.site.com", "http://157.54.100-200.*" -> something to compare with. null: not a pattern */
export function pattern(text) {
  const m = /^(?:([a-z*]+):\/\/)?([^\/\s]+)/i.exec(text); if (!m) return null;
  let scheme = (m[1] || "*").toLowerCase(), host = m[2].replace(/:\d+$/, ""), star = false;
  const part = "(?:\\*|\\d{1,3}(?:-\\d{1,3})?)";
  if (new RegExp(`^${part}(?:\\.${part}){3}$`).test(host)) return { scheme, range: host.split(".").map(p => p == "*" ? [0, 255] : p.split("-").map(Number)).map(([a, b]) => [a, b ?? a]) };
  if (host.startsWith("*.")) { star = true; host = host.slice(2); }
  if (!host || host.includes("*")) return null;
  try { host = Services.io.newURI("http://" + host + "/").asciiHost; } catch (e) { return null; }
  return { scheme, host: bare(host), star };
}
/** wide: a restricted site stands for its subdomains and for http and https alike */
function hit(p, uri, host, wide) {
  if (p.scheme != "*" && p.scheme != uri.scheme && !(wide && /^https?$/.test(p.scheme) && /^https?$/.test(uri.scheme))) return false;
  if (p.range) { const n = /^\d+\.\d+\.\d+\.\d+$/.test(host) && host.split(".").map(Number); return !!n && n.every((v, i) => v >= p.range[i][0] && v <= p.range[i][1]); }
  return host == p.host || (wide || p.star) && host.endsWith("." + p.host);
}
function bypasses(host) {                              // Internet Options > Connections > LAN Settings > Exceptions
  if (!flags.bypass || Services.prefs.getIntPref("network.proxy.type", 5) != 1) return false;
  return Services.prefs.getStringPref("network.proxy.no_proxies_on", "").split(/[\s,]+/).filter(Boolean).some(x => { x = bare(x.replace(/^\*?\./, ".")); return x.startsWith(".") ? host.endsWith(x) : host == x || host.endsWith("." + x); });
}
/** "restricted", "trusted", "intranet", "internet", "computer" (a file here) or "" (the browser's own pages) */
export function zone(uri) {
  if (!uri) return "";
  if (uri.scheme == "view-source") try { uri = Services.io.newURI(uri.pathQueryRef); } catch (e) { return ""; }
  if (uri.scheme == "file") return "computer";
  if (!/^(https?|ftp)$/.test(uri.scheme)) return "";
  let host; try { host = bare(uri.asciiHost); } catch (e) { return "internet"; }
  for (const z of ["restricted", "trusted", "intranet"]) if ((lists[z] || []).some(p => hit(p, uri, host, z == "restricted"))) return z;
  if (flags.local && host && !/[.:]/.test(host) || bypasses(host)) return "intranet";
  return "internet";
}
export const rule = uri => rules[zone(uri)] || FREE;

function read() {
  let o = {}; try { o = JSON.parse(Services.prefs.getStringPref(PREF, "") || "{}"); } catch (e) { err("setting", e); return; }     // unreadable: what held before still holds
  rules = {}; lists = {}; flags = { local: o.intranet?.local !== false, bypass: o.intranet?.bypass !== false };
  for (const z in DEFAULT) {
    const s = o[z] || {}, lv = [1, 2, 3, 4].includes(s.level) ? s.level : DEFAULT[z], base = lv == 1 ? HIGH : FREE;
    rules[z] = Object.freeze(s.custom && typeof s.custom == "object" ? Object.fromEntries(KEYS.map(k => [k, s.custom[k] === NO ? NO : OK])) : base);
    lists[z] = (Array.isArray(s.sites) ? s.sites : []).map(t => pattern(String(t))).filter(Boolean);
  }
  plain = Object.values(rules).every(r => KEYS.every(k => r[k] == OK) || r === rules.restricted && !lists.restricted.length);
}

/* ---- cookies: Firefox's own permission, for this session only, never over a decision of the user */
function cookiePermission(uri, r) {
  const want = r.cookies == NO && r.session == NO ? Ci.nsICookiePermission.ACCESS_DENY : r.cookies == NO ? Ci.nsICookiePermission.ACCESS_SESSION : 0;
  if (!want || !/^https?$/.test(uri.scheme)) return;
  const pr = Services.scriptSecurityManager.createContentPrincipal(uri, {}), have = Services.perms.testExactPermissionFromPrincipal(pr, "cookie");
  if (have != Ci.nsIPermissionManager.UNKNOWN_ACTION) return;
  Services.perms.addFromPrincipal(pr, "cookie", want, Ci.nsIPermissionManager.EXPIRE_SESSION); seen.add(pr.origin);
}
function forget() {
  for (const o of seen) try { const pr = Services.scriptSecurityManager.createContentPrincipalFromOrigin(o); if (Services.perms.getPermissionObject(pr, "cookie", true)?.expireType == Ci.nsIPermissionManager.EXPIRE_SESSION) Services.perms.removeFromPrincipal(pr, "cookie"); } catch (e) { err("cookies", e); }
  seen.clear();
}
/** what still came in: a cookie whose kind is switched off for its zone goes away at once */
function cookieCame(s) {
  const n = s.QueryInterface(Ci.nsICookieNotification); if (n.action != Ci.nsICookieNotification.COOKIE_ADDED && n.action != Ci.nsICookieNotification.COOKIE_CHANGED) return;
  const c = n.cookie; let r = FREE; for (const x of ["http://", "https://"]) { let u; try { u = Services.io.newURI(x + (c.host.includes(":") ? `[${c.host}]` : c.host.replace(/^\./, "")) + "/"); } catch (e) { continue; } r = rule(u); if (r != FREE && (r.cookies == NO || r.session == NO)) break; }
  if (c.isSession ? r.session == NO : r.cookies == NO) Services.cookies.remove(c.host, c.name, c.path, c.originAttributes);
}
/** a worker that a site left here earlier could answer in the site's place, without a header of ours */
function workers() {
  try {
    const m = Cc["@mozilla.org/serviceworkers/manager;1"].getService(Ci.nsIServiceWorkerManager), all = m.getAllRegistrations();
    for (let i = 0; i < all.length; i++) { const g = all.queryElementAt(i, Ci.nsIServiceWorkerRegistrationInfo); if (rule(g.principal.URI).script == NO) m.unregister(g.principal, { unregisterSucceeded() {}, unregisterFailed() {}, QueryInterface: ChromeUtils.generateQI(["nsIServiceWorkerUnregisterCallback"]) }, g.scope); }
  } catch (e) { err("workers", e); }
}

/* ---- downloads */
const NODL = "Your current security settings do not allow this file to be downloaded.";
export function tell() {
  if (Date.now() - told < 1500) return; told = Date.now();
  Services.tm.dispatchToMainThread(() => { try { Services.prompt.alert(null, "Security Alert", NODL); } catch (e) { err("message", e); } told = Date.now(); });
}
const uriOf = s => { try { return s ? Services.io.newURI(s) : null; } catch (e) { return null; } };
/** a download out of a zone where File download is off: by its own address or by the page it was asked from */
export function forbidden(d) {
  if (plain) return false;
  const s = d?.source || {}; const from = [uriOf(s.url), s.referrerInfo?.originalReferrer, s.referrerInfo?.computedReferrer, s.loadingPrincipal?.URI];
  return from.some(u => u && rule(u).download == NO);
}
function hooks() {
  const { Integration } = ChromeUtils.importESModule("resource://gre/modules/Integration.sys.mjs");
  Integration.downloads.register(base => ({ __proto__: base, shouldBlockForParentalControls(d) { return forbidden(d) ? Promise.resolve(true) : super.shouldBlockForParentalControls(d); } }));
  const { nsUnknownContentTypeDialog: D } = ChromeUtils.importESModule("resource://gre/modules/HelperAppDlg.sys.mjs"), show = D.prototype.show;
  D.prototype.show = function (launcher, context, reason) {
    let no = false; try { no = [launcher.source, launcher.launcherPrincipal?.URI, context?.getInterface?.(Ci.nsIDocShell)?.browsingContext?.currentWindowGlobal?.documentURI].some(u => u && rule(u).download == NO); } catch (e) { err("download", e); }
    if (no) { launcher.cancel(Cr.NS_BINDING_ABORTED); tell(); return undefined; }
    return show.call(this, launcher, context, reason);
  };
}

/* ---- the answers of Web sites */
const DOCS = new Set([P.TYPE_DOCUMENT, P.TYPE_SUBDOCUMENT, P.TYPE_OBJECT, P.TYPE_EMBED, P.TYPE_INTERNAL_IFRAME, P.TYPE_INTERNAL_FRAME].filter(x => x !== undefined));
const header = (ch, n) => { try { return ch.getResponseHeader(n); } catch (e) { return ""; } };
function answer(ch) {
  const r = rule(ch.URI); if (r === FREE) return; const type = ch.loadInfo?.externalContentPolicyType;
  if (r.cookies == NO && r.session == NO) ch.setResponseHeader("Set-Cookie", "", false);
  if (!DOCS.has(type)) return;
  const mime = header(ch, "Content-Type").split(";")[0].trim().toLowerCase();
  if (r.download == NO && (/^\s*attachment\b/i.test(header(ch, "Content-Disposition")) || mime == "application/x-xpinstall")) { ch.cancel(Cr.NS_BINDING_ABORTED); tell(); return; }
  if (mime == "application/pdf") return;                 // Firefox's own viewer: scripts of the file run in its closed box or, with "plugins" off, not embedded at all
  const csp = [];
  if (r.script == NO) csp.push("sandbox allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox allow-top-navigation allow-modals" + (r.download == NO ? "" : " allow-downloads"), "script-src 'none'");
  if (r.plugins == NO) csp.push("object-src 'none'");
  if (r.font == NO) csp.push("font-src 'none'");
  if (r.submit == NO) csp.push("form-action https:");
  if (csp.length) ch.setResponseHeader("Content-Security-Policy", csp.join("; "), true);      // true: beside the site's own policy, the stricter one counts
}
function ask(ch) {
  const r = rule(ch.URI); if (r.cookies != NO) return;
  if (DOCS.has(ch.loadInfo?.externalContentPolicyType)) cookiePermission(ch.URI, r);
  if (r.cookies == NO && r.session == NO) ch.setRequestHeader("Cookie", "", false);
}
const watch = {
  observe(s, topic) {
    if (topic == "nsPref:changed") { try { read(); forget(); workers(); fresh(); } catch (e) { err("change", e); } return; }
    if (plain) return;
    if (topic == "cookie-changed") { try { if (s) cookieCame(s); } catch (e) { err("cookie", e); } return; }
    try { const ch = s.QueryInterface(Ci.nsIHttpChannel); /request$/.test(topic) ? ask(ch) : answer(ch); }
    catch (e) { err(topic, e); try { if (rule(s.QueryInterface(Ci.nsIHttpChannel).URI).script == NO) s.cancel(Cr.NS_ERROR_BLOCKED_BY_POLICY); } catch (x) {} }     // never let a restricted page through half done
  },
  QueryInterface: ChromeUtils.generateQI(["nsIObserver"]),
};
/** pages kept for the Back button were loaded under the old settings */
function fresh() { for (const w of Services.wm.getEnumerator("navigator:browser")) { show(w); for (const b of w.gBrowser?.browsers || []) try { b.browsingContext.sessionHistory?.evictAllDocumentViewers(); } catch (e) {} } }

/* ---- the zone in the status bar */
export function show(win) { try { win.document.documentElement.setAttribute("paneless-zone", zone(win.gBrowser.selectedBrowser.currentURI) || "internet"); } catch (e) { err("status bar", e); } }
export function follow(win) { if (win.panelessZone) return; win.panelessZone = { onLocationChange: () => show(win), QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener", "nsISupportsWeakReference"]) }; win.gBrowser.addProgressListener(win.panelessZone); show(win); }

let on = false;
export function begin() {
  if (on) return; on = true; read(); workers();
  Services.prefs.addObserver(PREF, watch);
  for (const t of ["cookie-changed", "document-on-opening-request", "http-on-opening-request", "http-on-modify-request", "http-on-examine-response", "http-on-examine-cached-response", "http-on-examine-merged-response"]) Services.obs.addObserver(watch, t);
  hooks();
}
