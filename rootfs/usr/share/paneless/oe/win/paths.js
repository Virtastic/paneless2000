"use strict";
/* the Windows 2000 names of the folders (as in Explorer), and back */
var { toWin, toUnix } = (() => {
  const home = Services.dirsvc.get("Home", Ci.nsIFile).path;
  const base = "C:\\home\\" + home.split("/").pop();
  const toWin = p => (p == home || p.startsWith(home + "/") ? base + p.slice(home.length).replace(/^\/Documents(?=\/|$)/, "/My Documents") : "C:" + p).replace(/\//g, "\\");
  const toUnix = v => {
    v = v.trim().replace(/^c:\\documents and settings(?=\\|$)/i, "C:\\home"); if (v.startsWith("/")) return v;
    if (v.toLowerCase() == base.toLowerCase() || v.toLowerCase().startsWith(base.toLowerCase() + "\\")) return home + v.slice(base.length).replace(/\\/g, "/").replace(/^\/My Documents(?=\/|$)/i, "/Documents");
    return /^c:\\/i.test(v) ? v.slice(2).replace(/\\/g, "/") : v;
  };
  return { toWin, toUnix };
})();
