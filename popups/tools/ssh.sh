#!/bin/bash
# a real SSH key prompt: key with a passphrase, gcr-ssh-agent, ssh-add -T (signs with the key, so the agent has to unlock it)
mkdir -p ~/.ssh /tmp/rt/gcr; chmod 700 ~/.ssh; ssh-keygen -q -t ed25519 -N secret -C user@computer -f ~/.ssh/id_ed25519
/usr/libexec/gcr-ssh-agent --base-dir /tmp/rt/gcr & sleep 1; ls /tmp/rt/gcr
SSH_AUTH_SOCK=$(ls -d /tmp/rt/gcr/*ssh* | head -1) ssh-add -T ~/.ssh/id_ed25519.pub; echo "rc $?"
