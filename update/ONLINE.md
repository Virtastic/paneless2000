# Updates over the Internet: a plan, nothing of this is built
Files opened by hand always work and need none of this. Two questions are the owner's to decide: where the files lie, and who signs them.

## Where the machine would look
The project's repository on GitHub is private. A program on the machine cannot read a private repository without a sign-in.

| Way | What it needs | For | Against |
|---|---|---|---|
| A. By hand (today) | nothing | no secrets, no server | the owner must notice and copy the file |
| B. Public place for the update files only (a second, public repository's Releases, or any web space) | the owner decides to make the *update files* public | no sign-in; simple; the source stays private | the files hold the look of Windows 2000 (pictures, sounds, fonts). Publishing them is a legal question for the owner, not a technical one |
| C. Private repository, the owner signs in on the machine (GitHub's device sign-in: a code typed on github.com) | a GitHub "app" registered by the owner that may only read this one repository | nothing secret in the image; can be withdrawn on github.com | a sign-in token lies in the account's keyring; it expires and must be renewed; one more window to build |
| D. A read-only token put into the image or the update | | | **not acceptable**: everybody with the file has the token, and it cannot be taken back |
| E. A shared folder at home (My Network Places) or OneDrive/Google folder | a folder the owner names once | private, no GitHub on the machine | only as fresh as the folder |

Proposal: A now. If more is wanted, C for one or two machines of the owner, B only if he decides to publish.

## In the Windows Update window
`winupdate/` has a list of kinds (critical updates, drivers...). A new source `rollup` would: read `latest.json` (`{"release": 7, "file": "...", "size": ..., "sha256": "..."}`), compare with
`/usr/share/paneless/release`, and list "Windows 2000 Update Rollup 6" under Critical Updates. Download to `/var/cache`, check SHA-256 and signature, then run the same helper as a double click: same password, same wizard.
It asks only when the window is opened or once a day by the existing update notifier; it sends nothing but the request itself.

## How a file is proven genuine
Today: the wizard checks every file inside against the index and the index against the package, so a **damaged** file is refused. That does not tell who made it. `make-update` prints the SHA-256 of the
whole file; compare it by hand if the file travelled over somebody else's computer.

Proposal for later (no key was made, on purpose):
1. The owner makes a signing key on the PC that builds the images: `ssh-keygen -t ed25519 -f ~/.ssh/windows2000-update` (with a passphrase, or on a security key: `-t ed25519-sk`). Only he has it; it goes into no repository and no image.
2. The **public** half goes into the image as `/usr/share/paneless/update-signers`. It is not secret.
3. After `make-update`: `ssh-keygen -Y sign -n windows2000-update -f KEY Windows2000-Update-7.deb` gives `Windows2000-Update-7.deb.sig`. The download carries both.
4. The machine checks with `ssh-keygen -Y verify` (is in the image) before anything of the file is run, in the package helper, which already works on a copy only root can write.
5. Opened by hand without a `.sig`: say so ("The publisher of this file could not be verified. Do you want to continue?"), do not forbid it. Over the Internet: refuse without a valid signature.
If the key is lost: a new public half comes with the next update opened by hand. If it is stolen: the same, and until then use no Internet updates.

Decisions for the owner: B, C, E or none; whether to make a key, and where it is kept.
