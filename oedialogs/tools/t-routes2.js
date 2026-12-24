const o = {}; if (!args[0]) await closeAll(); const wait = async () => { for (let t = 0; t < 60; t++) { const d = dlgs().filter(w => w.document.documentElement.hasAttribute("ready")); if (d.length) return d.at(-1); await sleep(100); } return null; };
const rec = async n => { const d = await wait(); o[n] = d ? `${d.document.title} type=${d.arguments[0].type}` : "NOTHING: " + wins().map(w => w.document.title + " " + w.location.href.slice(-40)); await closeAll(); };
if (args[0] == "key") { await rec("Ctrl+N"); return o; } if (args[0] == "mailto") { await rec("mailto: link with no account"); return o; }
const s = [...win.document.getElementById("tabmail").currentAbout3Pane.document.querySelectorAll("browser, iframe")].map(b => b.contentDocument).find(d => d?.querySelector("[data-cmd]")); s.querySelector("[data-cmd=newsaccount]").click(); await rec("news link"); s.querySelector("[data-cmd=newaccount]").click(); await rec("mail link");
return o;
