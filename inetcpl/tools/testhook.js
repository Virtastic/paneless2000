// TEST ONLY, appended to the harness's private paneless.cfg by ffrestart.sh, never shipped:
// adds a saved login and two old visits (30 and 3 days), and reports the login count, on request through the environment
if (Services.env.get("PANELESS_TEST_SEED")) {
  const o = { observe() {
    Services.obs.removeObserver(o, "browser-delayed-startup-finished");
    (async () => {
      const { PlacesUtils } = ChromeUtils.importESModule("resource://gre/modules/PlacesUtils.sys.mjs");
      const day = n => new Date(Date.now() - n * 86400000);
      await PlacesUtils.history.insertMany([30, 3].map(n => ({ url: "http://127.0.0.1:8000/old" + n, visits: [{ date: day(n) }] })));
      const L = Components.classes["@mozilla.org/login-manager/loginInfo;1"].createInstance(Components.interfaces.nsILoginInfo);
      L.init("http://127.0.0.1:8000", "http://127.0.0.1:8000", null, "harness", "not-a-real-one", "", "");
      await Services.logins.initializationPromise;
      await Services.logins.addLoginAsync(L);
      dump("CFGERR seeded, logins: " + (await Services.logins.getAllLogins()).length + "\n");
    })().catch(e => dump("CFGERR seed " + e + "\n"));
  } };
  Services.obs.addObserver(o, "browser-delayed-startup-finished");
}
