# Taking part

Faults, ideas and code are welcome. Questions are answered fastest on [Discord](https://discord.gg/PzFfDkbSue).

## Report a fault

Open an [issue](https://github.com/Virtastic/paneless2000/issues) with the release, what you did, what you saw and what you expected. A screenshot helps.
Security holes go the way described in [SECURITY.md](SECURITY.md), never into an issue.

## Change something

1. Read [Developing Paneless 2000](../docs/developing.md), above all the rules, and the `INTEGRATION.md` of the part you change.
2. Keep a change to one subject. Say what it does and why.
3. Test it in a virtual machine and say how. For a window: put a picture of it beside one of the original.
4. Send a pull request against the branch `windows-2000`.

The maintainers take changes over into their working folder, so a pull request may be closed and still be in the next commit.

## What cannot be taken

- Files you have no right to pass on: parts of other people's programs, games, fonts, pictures or sounds.
- Passwords, keys, personal data, or paths of your own computer. `repo/check.py FOLDER` finds most of them.
- Anything that gives a program administrator rights without asking, sends data without a click, or raises the Pixelbook's speaker limits.

With your change you agree that it is under the project's [license](../LICENSE), AGPL-3.0-only.
