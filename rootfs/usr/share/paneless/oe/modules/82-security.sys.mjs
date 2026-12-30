/* Paneless 2000 Outlook Express: signed and encrypted messages. Our message header takes the place of Thunderbird's, and with it went Thunderbird's sign for
 * "signed" and "encrypted". Outlook Express shows a ribbon and a padlock there (with a red mark if something is wrong) and a "Security:" line in the message
 * window. What is said, and when, is Thunderbird's decision: this only reads its two icons. A click opens Thunderbird's own details. */
const AM = "about:message";
const SIGNED = { ok: "Digitally signed and verified", verified: "Digitally signed and verified", unverified: "Digitally signed - The sender's key has not been checked", unknown: "Digitally signed - The signature could not be checked", mismatch: "Digitally signed - The signature does not belong to the sender" };

export function init(OE) {
  OE.onLoad(AM, (am, doc) => {
    const box = doc.getElementById("cryptoBox"), host = doc.getElementById("oe-header"), sIcon = doc.getElementById("signedHdrIcon"), eIcon = doc.getElementById("encryptedHdrIcon");
    if (!box || !host || !sIcon || !eIcon) { if (!OE.plain) OE.err("security", new Error("header parts missing")); return; }
    const own = () => doc.documentElement.getAttribute("paneless-oe") == "window";
    const state = icon => (icon.hidden ? "" : (/-(\w+)\.svg/.exec(icon.getAttribute("src") || "") || [])[1] || "unknown");
    let busy = false, anchor = null;
    const draw = () => {
      if (OE.plain) return; busy = true;
      try {
        for (const e of host.querySelectorAll(".oe-sec")) e.remove(); host.style.removeProperty("padding-right");
        const on = !box.hidden, e = on ? state(eIcon) : "";
        // Thunderbird keeps quiet about a bad signature of a message that is not encrypted: only its button is there. Outlook Express says so.
        const s = on ? state(sIcon) || (e ? "" : "bad") : "";
        if (!on) return;
        const parts = [], text = [];
        if (s) { const good = /^(ok|verified)$/.test(s); parts.push([good ? 1 : 3, SIGNED[s] || "Digitally signed - The signature is not valid or cannot be checked"]); text.push(parts.at(-1)[1]); }
        if (e) { parts.push([e == "ok" ? 0 : 2, e == "ok" ? "Encrypted" : "Encrypted - The message cannot be decrypted"]); text.push(parts.at(-1)[1]); }
        let right = 4 + (host.querySelector("#oe-clip") ? 32 : 0);
        for (const [n, tip] of parts) {
          const b = OE.el(doc, "button", { class: "oe-sec oe-secbtn", tabindex: "-1", title: tip, style: `right: ${right}px; --n: ${n}` }); right += 32;
          b.addEventListener("click", () => { anchor = b; am.showMessageReadSecurityInfo(); });
          host.append(b); anchor = b;
        }
        if (own()) { const at = [...host.children].findLast(r => r.classList.contains("row") && /^Subject/.test(r.textContent)); const row = OE.el(doc, "div", { class: "row oe-sec" }, OE.el(doc, "label", {}, "Security:"), OE.el(doc, "div", { class: "v" }, text.join("; "))); at ? at.after(row) : host.append(row); }
        host.style.setProperty("padding-right", right + 2 + "px", "important");
      } catch (x) { OE.err("security header", x); doc.documentElement.removeAttribute("oe-header-ok"); }                       // then Thunderbird's own header comes back
      finally { am.queueMicrotask(() => { busy = false; }); }
    };
    const again = new am.MutationObserver(() => { if (!busy) draw(); });
    again.observe(box, { attributes: true, subtree: true, attributeFilter: ["hidden", "src", "tech"] }); again.observe(host, { childList: true });
    // the details open at our ribbon, not at the hidden button
    am.showMessageSecurityPanel = () => { const p = doc.getElementById("messageSecurityPanel"), a = !OE.plain && anchor?.isConnected ? anchor : doc.getElementById("encryptionTechBtn"); p.openPopup(a, "bottomright topright", 0, 0, false); };
    draw();
  });
}
