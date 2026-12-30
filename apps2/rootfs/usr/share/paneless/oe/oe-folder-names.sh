#!/bin/bash
# oe-folder-names.sh <thunderbird omni.ja> <out dir>/messenger.properties
# Writes Thunderbird's own messenger, localMsgs and imapMsgs.properties with the Outlook Express folder names
# (Sent Items, Deleted Items, Outbox) and the wording of its delete questions; paneless.cfg registers them as chrome overrides.
# Regenerate after every Thunderbird update (setup-outlook-express.sh does). A string that no longer exists is simply left alone.
set -euo pipefail
omni=$1 dir=$(dirname "$2")
mkdir -p "$dir"
from() { unzip -p "$omni" "chrome/en-US/locale/en-US/messenger/$1.properties"; }
from messenger | sed -e 's/^trashFolderName=.*/trashFolderName=Deleted Items/' \
  -e 's/^sentFolderName=.*/sentFolderName=Sent Items/' \
  -e 's/^outboxFolderName=.*/outboxFolderName=Outbox/' \
  -e 's/^unsentFolderName=.*/unsentFolderName=Outbox/' >"$dir/messenger.properties"
grep -q '^trashFolderName=Deleted Items' "$dir/messenger.properties"
gone="Are you sure you want to permanently delete the '%S' folder?\\\\n\\\\nThis action cannot be undone."
move="Are you sure you want to delete the '%S' folder and move it to the 'Deleted Items' folder?"
from localMsgs | sed -e "s/^pop3MoveFolderToTrash=.*/pop3MoveFolderToTrash=$move/" \
  -e 's/^pop3DeleteFolderDialogTitle=.*/pop3DeleteFolderDialogTitle=Outlook Express/' \
  -e 's/^pop3DeleteFolderButtonLabel=.*/pop3DeleteFolderButtonLabel=\&Yes/' >"$dir/localMsgs.properties"
from imapMsgs | sed -e "s/^imapMoveFolderToTrash=.*/imapMoveFolderToTrash=$move/" -e "s/^imapDeleteNoTrash=.*/imapDeleteNoTrash=$gone/" \
  -e 's/^imapDeleteFolderDialogTitle=.*/imapDeleteFolderDialogTitle=Outlook Express/' \
  -e 's/^imapDeleteFolderButtonLabel=.*/imapDeleteFolderButtonLabel=\&Yes/' >"$dir/imapMsgs.properties"
unzip -p "$omni" chrome/en-US/locale/en-US/messenger/messengercompose/composeMsgs.properties | sed \
  -e 's/^saveDlogTitle=.*/saveDlogTitle=Outlook Express/' -e 's/^saveDlogMessages3=.*/saveDlogMessages3=Do you want to save changes to this message?/' \
  -e 's/^discardButtonLabel=.*/discardButtonLabel=\&No/' -e 's/^defaultSubject=.*/defaultSubject=New Message/' -e 's/^windowTitleWrite=.*/windowTitleWrite=%1$S/' \
  -e 's/^subjectEmptyTitle=.*/subjectEmptyTitle=Outlook Express/' -e 's/^subjectEmptyMessage=.*/subjectEmptyMessage=This message has no subject. Select OK to send anyway./' \
  -e 's/^sendWithEmptySubjectButton=.*/sendWithEmptySubjectButton=OK/' -e 's/^cancelSendingButton=.*/cancelSendingButton=Cancel/' \
  -e 's/^\(sendMessageErrorTitle\|sendLaterErrorTitle\|saveDraftErrorTitle\|addressInvalidTitle\|quitComposeWindowTitle\|quitComposeWindowSaveTitle\)=.*/\1=Outlook Express/' \
  -e 's/^\(mailnews.reply_header_originalmessage\|mailnews.forward_header_originalmessage\)=.*/\1=----- Original Message -----/' >"$dir/composeMsgs.properties"
