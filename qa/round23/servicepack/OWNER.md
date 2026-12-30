# The key for service packs: what the owner does

1. Once, on your own computer: `ssh-keygen -t ed25519 -C "" -f ~/.ssh/windows2000-update` and give it a good passphrase.
2. That file is the only thing that lets somebody install software on every machine. Never put it in the project, on GitHub or in an image. Keep a copy on a USB stick in a drawer.
3. The public half goes into the image: `(printf 'windows-2000 namespaces="windows2000-update" '; cut -d' ' -f1,2 ~/.ssh/windows2000-update.pub) > winupdate/rootfs/usr/share/paneless/update-signers`
4. Then `chmod 644` that file, and build the image and the update. A machine needs one release with this file in it before it can install from Windows Update.
5. For a release: `repo/release.sh draft ISO UPDATE.deb NOTES.md`. It asks for the passphrase, signs the update, writes `latest.json` and uploads both.
6. `CHANGES=file.txt` before the command puts a few plain lines under "What this update changes". A text with an address or the project's name in it is not shown.
7. `repo/release.sh publish` makes it the newest release. Machines see it within a day, or at once when Windows Update is opened. Nothing is installed by itself.
8. This works only once the project is public. While it is private, machines simply see no service pack.
9. Without the key everything works as before: the update file is opened by hand.
10. Key lost: make a new one, add its line to `update-signers`, and give that release out by hand once. Key stolen: the same at once, and take the old line out.
