# Round 26, browser2: a meeting answer is not lost

## Files
Whole files under `rootfs/`, patches under `patches/` (`patch -p1`; clean against the tree of 29 December, after the merge of `browser`). No new package.
- `rootfs/usr/share/paneless/oe/modules/`: new `27-answers`; changed `25-message`, `45-sendrecv` (.sys.mjs)
- identical copies in `oexpress/rootfs/...`. `27-answers` belongs to `oexpress`; build.sh stops if a copy differs.
All three go in together: 25 needs 27, 27 uses the Outbox run in 45.

## What changed
- An answer is saved in the Outbox first and sent from there, as every other message. Thunderbird still writes it and still decides if one may be sent.
- The line in the invitation: is being sent / was sent / is waiting in the Outbox / has not been sent (then the three buttons are back).
- Which invitation has which answer: setting `paneless.oe.answers` in the profile (message numbers and address-free ids, at most 300).
- 45: Thunderbird 153 waits for ever if the server closes the connection in the middle of a message. That now ends as an error for every message, not only for answers. A message already reported as not sent is not sent by a late Retry in the password question; it waits in the Outbox.
- No certificate, TLS, password or encryption setting is touched.

## Tests after merging
1. Accept an invitation: one mail at the server, line "was sent".
2. Mail server off, Decline: line "waiting in the Outbox"; restart Outlook Express: same line; server on, Send/Recv: one mail, line "was sent".
3. Server that drops the connection in DATA: error in the Errors tab within ten seconds, message still in the Outbox.
4. Delete a waiting answer from the Outbox: "has not been sent", three buttons.
5. Send an ordinary message.

## Known limits
- If the connection breaks after the server has taken the message but before it says so, no mail program can know it; the next Send/Recv sends it again with the same message number.
- After a crash in the instant of the click, or after a waiting answer is deleted by hand, the calendar shows the chosen answer until the invitation is answered again.

## Guide text
If an answer to a meeting request cannot be sent, it waits in the Outbox and goes out with Send/Recv. The line above the message tells you whether the answer was sent, is waiting, or has not been sent. If it has not been sent, click Accept, Tentative or Decline again.

## Updated machines
Nothing to convert. Invitations answered before the update have no record and are shown as Thunderbird knows them.
