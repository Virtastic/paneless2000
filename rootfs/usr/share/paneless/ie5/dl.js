/* The progress window of a download, dialog 4352 of shdoclc.dll. It only shows what Firefox's own Download object says and presses Firefox's own switches.
 * A file Firefox blocks or doubts is never offered here: Firefox's download list opens, with its own warning and choices. */
const { DownloadsCommon } = ChromeUtils.importESModule("moz-src:///browser/components/downloads/DownloadsCommon.sys.mjs");
const $ = id => document.getElementById(id), d = window.arguments[0].wrappedJSObject.download, tool = window.arguments[0].wrappedJSObject, P = "paneless.ie5.download.close", t0 = Date.now();
const size = n => { if (n < 1024) return n + " bytes"; for (const u of ["KB", "MB", "GB", "TB"]) { n /= 1024; if (n < 1000) return (n < 10 ? n.toFixed(2) : n < 100 ? n.toFixed(1) : String(Math.round(n))) + " " + u; } return "very large"; };
const time = s => { s = Math.max(1, Math.round(s)); const h = s / 3600 | 0, m = s / 60 % 60 | 0; return h ? `${h} hr ${m} min` : m ? `${m} min ${s % 60} sec` : `${s % 60} sec`; };
let over = false, file = "", host = "";
const shown = p => (q => Services.wm.getMostRecentWindow("navigator:browser")?.panelessWinPath?.(q) || "C:" + q.replace(/\//g, "\\"))(p.replace(/^\/home\/[^/]+\/\.wine\/drive_c(?=\/)/, ""));      // as Explorer writes it
function show() {
  if (window.closed || over) return;
  if (d.error) { over = true; if (d.error.becauseBlocked || d.error.becauseBlockedByReputationCheck || d.error.becauseBlockedByParentalControls || d.hasBlockedData) tool.list(); else Services.prompt.alert(window, "Microsoft Internet Explorer", `Internet Explorer cannot download ${file} from ${host}.\n\n${d.error.message || ""}`); return window.close(); }
  if (d.canceled) { over = true; return window.close(); }
  if (d.succeeded) {
    over = true; if (d.launchWhenSucceeded || $("auto").checked) return window.close();
    document.title = "Download complete"; $("anim").hidden = true; $("done").hidden = $("donet").hidden = false; $("what").textContent = "Saved:"; $("fill").style.width = "100%"; $("bar").hidden = true;
    const s = (Date.now() - t0) / 1000, n = d.totalBytes || d.currentBytes; $("tl").textContent = "Downloaded:"; $("t").textContent = `${size(n)} in ${time(s)}`; $("r").textContent = size(Math.round(n / Math.max(s, 0.5))) + "/Sec";
    $("open").disabled = $("folder").disabled = false; $("no").textContent = "Close"; $("auto").disabled = true; return;
  }
  if (!d.currentBytes) return;
  $("what").textContent = d.launchWhenSucceeded ? "Opening:" : "Saving:";
  if (d.hasProgress && d.totalBytes) { document.title = `${d.progress}% of ${file} Completed`; $("fill").style.width = d.progress + "%"; $("t").textContent = d.speed ? `${time((d.totalBytes - d.currentBytes) / d.speed)} (${size(d.currentBytes)} of ${size(d.totalBytes)} copied)` : ""; }
  else $("t").textContent = `Not known (Opened so far ${size(d.currentBytes)})`;
  if (d.speed) $("r").textContent = size(Math.round(d.speed)) + "/Sec";
}
addEventListener("load", () => {
  file = d.target.path.split("/").pop(); try { host = Services.io.newURI(d.source.url).displayHostPort; } catch (e) {} host ||= "this computer";
  $("name").textContent = `${file} from ${host}`; $("name").title = $("name").textContent; $("to").textContent = d.launchWhenSucceeded ? "Temporary Folder" : shown(d.target.path); $("to").title = $("to").textContent;
  $("auto").checked = Services.prefs.getBoolPref(P, false); $("auto").addEventListener("change", () => Services.prefs.setBoolPref(P, $("auto").checked));
  $("open").addEventListener("click", () => { DownloadsCommon.openDownload(d, { openWhere: "window" }); window.close(); }); $("folder").addEventListener("click", () => { d.showContainingDirectory(); window.close(); }); $("no").addEventListener("click", () => window.close());
  addEventListener("keydown", e => { if (e.key == "Escape") window.close(); });
  tool.show = show; show(); $("no").focus();
});
addEventListener("unload", () => { tool.show = null; if (!over && !d.stopped) { over = true; tool.cancel(); } });   // Cancel and X stop the download, as in IE 5
