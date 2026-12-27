<!-- written by qa/map/recount.py: change qa/map/later.tsv or qa/map/features-top.md instead -->

# Features

Which Windows 2000 functions are there, and which part of the Linux system does the work. The list was made from the original's own program files and
help books. The functions were then tried in virtual machines, not on a real Pixelbook.

- **Yes:** it was tried and works.
- **Partly:** the main use works, something about it is missing.
- **Not tested:** it is there, but nobody could try it, mostly for want of the hardware.
- **Greyed out:** you see the control, but there is nothing real behind it.
- **Not possible:** the thing does not exist any more, for example IPX networks or 16-bit MS-DOS commands inside the Command Prompt.

Where a row names no part, the program does the work itself. Parts that only exist on Windows 2000 Server are not listed.

## What is not there

| | Why |
|---|---|
| NetMeeting's calls to programs of its own time (H.323) | nothing in Ubuntu speaks it any more; NetMeeting here calls other computers with this system and today's SIP programs |
| Joining a company domain | not built |
| Compressed files | the disk's file system cannot compress |
| Programs with their own drivers or copy protection | Wine cannot load Windows drivers |
