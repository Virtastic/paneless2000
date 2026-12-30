const $ = id => document.getElementById(id);
window.addEventListener("load", () => {
  $("v").textContent = "Mozilla Firefox " + Services.appinfo.version;
  $("t").value = "This window looks like Internet Explorer 5 of Windows 2000. The program behind it is Mozilla Firefox, made by Mozilla and its contributors. Firefox is a trademark of the Mozilla Foundation.\nIt is free software under the Mozilla Public License. Updates come through Windows Update.";
  $("ok").addEventListener("click", () => window.close()); $("ok").focus();
  $("l").addEventListener("click", e => { e.preventDefault(); const w = window.arguments[0]; w.openTrustedLinkIn("about:license", "window"); window.close(); });
  window.addEventListener("keydown", e => { if (e.key == "Escape") window.close(); });
});
