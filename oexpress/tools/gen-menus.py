#!/usr/bin/env python3
"""res/msoeres-{menus,accel}.json + strings -> rootfs/.../oe-menus.sys.mjs (menu trees with command ids, keys, status-bar prompts)."""
import json, os, re
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
M = json.load(open(here + "/res/msoeres-menus.json")); A = json.load(open(here + "/res/msoeres-accel.json"))
S = {int(a[1]): eval(a[2]) for a in (re.match(r"\s*(\d+) (.*)", l) for l in open(here + "/res/msoeres-strings.txt")) if a}
C = """100 message.open|101 message.saveas|102 message.saveattachments|103 message.savestationery|108 folder.compact|109 folder.compactall
110 file.import.otheraddressbook|111 file.import.messages|112 file.import.mailaccount|113 file.import.newsaccount|114 file.export.addressbook
115 file.export.messages|116 message.print|117 identity.switch|120 identity.new|121 app.offline|122 properties|123 app.exit|124 edit.copy
125 edit.selectall|126 message.copyto|127 message.moveto|128 message.delete|129 message.undelete|130 folder.emptytrash|131 folder.purge
132 find.message|133 find.next|134 find.people|135 find.text|141 sort.color|142 sort.ascending|143 sort.descending|144 view.columns
145 go.previous|146 go.next|147 go.nextunread|148 go.nextunreadthread|149 go.nextunreadfolder|150 view.expand|151 view.collapse
152 textsize.0|153 textsize.1|154 textsize.2|155 textsize.3|156 textsize.4|157 view.stop|158 view.refresh|160 go.folder|169 find.message
170 message.new|176 message.reply|177 message.replyall|178 message.replygroup|179 compose.sourceedit|180 message.forward|181 offline.not
182 message.flag|183 offline.message|184 offline.conversation|185 offline.all|186 mark.read|187 mark.unread|188 mark.conversation|189 mark.all
190 mark.catchup|191 message.rot13|192 message.combine|193 sendrecv.all|194 sendrecv.receive|195 sendrecv.send|196 sync.folder|197 sync.all
198 news.headers|199 tools.addressbook|200 tools.addsender|201 tools.addeveryone|203 tools.accounts|204 tools.options|206 help.contents
207 help.readme|209 help.windowsupdate|210 help.news|211 help.faq|212 help.support|213 help.feedback|214 help.best|215 help.search|216 help.msn
221 help.hotmail|225 compose.sendlater|226 help.about|227 compose.save|228 window.close|229 edit.undo|230 edit.cut|231 edit.paste
232 view.allheaders|233 view.statusbar|234 view.formatbar|235 format.font|237 insert.attachment|238 insert.textfile|239 insert.picture
240 insert.card|241 insert.line|242 insert.signature|244 priority.high|245 priority.normal|246 priority.low|253 format.indent|254 format.outdent
255 compose.background|256 compose.sound|258 format.html|259 format.plain|260 security.encrypt|262 compose.sendpictures|263 compose.spelling
264 compose.checknames|265 compose.recipients|268 im.new|270 contact.new|274 view.customizetoolbar|283 folder.move|287 folder.rename|288 folder.new
292 news.cancel|294 message.blocksender|299 security.sign|313 news.groups|316 folder.imap|318 rules.frommessage|322 attachment.add|323 attachment.remove
332 sync.set.all|333 sync.set.headers|334 sync.set.new|335 sync.set.none|329 message.new|347 stationery.select|349 mark.watch|350 mark.ignore
362 identity.manage|364 file.import.addressbook|365 folder.emptyjunk|366 folder.new|367 compose.newsgroups|368 compose.readreceipt
369 security.label|370 security.labelsettings|371 security.receipt|409 message.openfolder|411 compose.send|415 compose.link|416 compose.unlink
427 stationery.more|428 stationery.none|433 folder.delete|436 folder.open|442 rules.mail|443 rules.news|444 rules.junk|445 rules.blocked
454 format.paragraph|455 view.layout|464 stationery.webpage|465 message.new|466 news.new|468 view.toolbar|475 textsize.fixed|477 message.saveas
478 message.saveattachments|479 message.savestationery|480 message.moveto|481 message.copyto|482 message.delete|483 message.properties|484 edit.copy
489 find.infolder|490 message.forwardattach|491 identity.logoff|285 account.remove|286 account.default|105 folder.resetlist|106 news.subscribe
107 news.unsubscribe|104 attachment.saveas|272 attachment.quickview|279 security.properties|280 security.id|281 security.trust|282 security.help
435 contact.delete|171 contact.mail|2585 view.customize|2586 view.define|2589 view.group|2000 address.properties|2001 address.add
2002 address.find|2003 address.block"""
CMD = {40000 + int(x.split()[0]): x.split()[1] for x in re.split(r"[|\n]", C)}
SUBS = {40016: "stationery", 40010: "currentview", 40011: "sortby", 40032: "encoding", 40022: "help", 40020: "accounts", 40027: "style", 40034: "stationeryapply",
        40035: "bgcolor", 40043: "signup", 40361: "identities", 40242: "signature"}
DROP = {40268, 40456, 42644, 42645, 40452, 40221, 40216}     # MSN Messenger, Outlook Bar, Hotmail/MSN: not in a plain Windows 2000 OE 5 or gone
def conv(items, special=None):
    out = []
    for x in items:
        i = x.get("id") or 0
        if x.get("sep"): out.append(0); continue
        if i in DROP or not x["text"]: continue
        t, _, k = x["text"].partition("\t"); e = {"l": t}
        if k: e["k"] = k.replace("Ctrl+Shft+", "Ctrl+Shift+")
        p = S.get(i - 40000)
        if p: e["p"] = p
        if x.get("radio"): e["r"] = 1
        if "items" in x or i in SUBS:
            e["sub"] = conv(x.get("items", [])); e["id"] = i - 40000
            if i in SUBS: e["dyn"] = SUBS[i]
        else: e["c"] = CMD.get(i) or "none.%d" % i
        out.append(e)
    while out and out[-1] == 0: out.pop()
    r = []
    for e in out:
        if e == 0 and (not r or r[-1] == 0): continue
        r.append(e)
    return r
names = {"main": 101, "compose": 102, "message": 121, "find": 120, "help": 118, "currentview": 130, "folderContext": 112, "serverContext": 111,
         "messageContext": 132, "messageContextImap": 133, "newsContext": 135, "attachContext": 106, "headerContext": 107, "addressContext": 105,
         "contactsContext": 126, "contactContext": 104, "sendrecvDrop": 128, "findDrop": 131, "newDrop": 122, "priorityDrop": 114, "toolbarContext": 108}
T = {k: conv(M[str(v)][0]["items"] if len(M[str(v)]) == 1 and "items" in M[str(v)][0] else M[str(v)]) for k, v in names.items()}
VK = {46: "VK_DELETE", 13: "VK_RETURN", 190: ".", 188: ",", 27: "VK_ESCAPE", 112: "VK_F1", 113: "VK_F2", 114: "VK_F3", 116: "VK_F5", 118: "VK_F7", 39: "VK_RIGHT", 37: "VK_LEFT", 8: "VK_BACK"}
EXTRA = {40162: "go.inbox", 40204: "tools.options", 40270: "contact.new", 40434: "delete.any", 40474: "delete.permanent", 40187: "mark.unread", 40287: "folder.rename",
         40429: "view.source", 40432: "view.source", 40159: "", 40317: "", 40487: "", 40288: "folder.new"}
keys = {}
for n, t in (("main", "200"), ("message", "201"), ("compose", "202")):
    keys[n] = []
    for a in A[t]:
        c = EXTRA.get(a["id"], CMD.get(a["id"])); k = a["key"]; k = VK.get(k, k)
        if c and c not in ("edit.copy", "edit.paste", "edit.selectall", "edit.cut"): keys[n].append([k, a["mods"], c])
hdr = "// Generated by tools/gen-menus.py: the Outlook Express 5 menus of Windows 2000 (labels, order, underlined letters, shortcuts, prompts).\n" \
      "// l label, k shortcut text, c command id, p status-bar prompt, r radio group, sub submenu, dyn filled at run time, 0 separator\n"
f = here + "/rootfs/usr/share/paneless/oe/oe-menus.sys.mjs"
open(f, "w").write(hdr + "export const MENUS = " + json.dumps(T, ensure_ascii=False, separators=(",", ":")).replace('},{"l"', '},\n{"l"') + ";\nexport const KEYS = " + json.dumps(keys, separators=(",", ":")) + ";\n")
print(os.path.getsize(f)); un = set(re.findall(r"none\.\d+", open(f).read())); print("unmapped", un)
