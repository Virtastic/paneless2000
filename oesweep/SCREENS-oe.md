# Outlook Express: every surface, before and after (Thunderbird 153.9.0esr)

Judgement: **Win2K** = the real Outlook Express 5 window or our rebuilt one; **dressed** = Thunderbird's own window with its own contents, in Win2K dialog dress (grey, Tahoma, 3D edges, our icon, a real title bar); **not reachable** = nothing in the program leads there any more; **modern** = still not Win2K.
Pictures: `shots/before/` (before), `shots/final/` (after, 1x), `shots/h/` (2x), sheets `sheet-oe-*.png`, comparisons `compare-oe-*.png`.

## Accounts and first start (report b)
| Surface | How reached | Before | What I did | After |
|---|---|---|---|---|
| First start without an account | start the program | our wizard, blue Account Hub possible | checked: main window + Internet Connection Wizard only | Win2K |
| Wizard cancelled, second start | Cancel, start again | - | checked: only the main window, no hub | Win2K |
| Account Hub (window, dialogs, `about:accounthub`) | hub calls of any kind (mail, calendar, address book), old tab kinds | modern, blue | every way in goes to the Internet Connection Wizard; address book goes to Directory Service | not reachable |
| `about:accountsetup`, `about:accountprovisioner` | typed or called | modern tab | our wizard | not reachable |
| Newsgroup account | File > New, Tools > Accounts | - | our wizard | Win2K |
| Feed account wizard | Account Settings > Add Account | modern | dress | dressed |

## Pages that used to be tabs
All of these are now windows with a Close button; no second tab appears anywhere.
| Surface | How reached | Before | What I did | After |
|---|---|---|---|---|
| Settings (5 pages) | Tools > Options > "Advanced" buttons, `about:preferences` | modern tab | window "Advanced Settings"; list box on the left, group boxes | dressed |
| Accent color, title bar, tab bar, card list, thread pictures | Settings > Appearance | modern pictures | hidden: they belong to parts Outlook Express does not have; threading and sorting stay and work | dressed |
| Account settings (all pages, identities, encryption, receipts) | Tools > Accounts > Properties > More | modern tab | window "Advanced Account Settings" | dressed |
| Add-ons | Settings > Add-ons | modern tab | window | dressed |
| Import, Export | File > Import / Export, Internet Accounts > Import / Export | modern tab | our wizards over the same import functions; CSV with the pages of wab32res.dll. The modern page is only left as a fallback if a wizard fails | Win2K (round 28) |
| Reminder of an appointment | by itself | bell, flat buttons | our window with standard controls (no picture of Outlook 2000's was found) | dressed (round 28) |
| Export for Mobile (QR code) | Settings | modern | dress; the page names the real phone program, Thunderbird for Android; the code keeps its white margin | dressed |
| Troubleshooting Information, `about:config`, license | Help, links | modern tab | window; the license keeps the makers' names | dressed |
| Address Book tab | any call | modern tab | our Address Book | Win2K |
| Global search tab | Ctrl+K and calls | modern tab | our Find Message | Win2K |
| Message in a tab | open message | modern tab | message window | Win2K |
| Calendar, tasks, chat tabs | shortcuts and calls | modern tab | Outlook Express has none | not reachable |
| Release notes, donation, "what's new", in-app notices, data notice | by themselves | modern | off by setting (checked); web links open in Internet Explorer | not reachable |

## Message window and notices
| Surface | How reached | Before | What I did | After |
|---|---|---|---|---|
| Signature and encryption state | signed or encrypted mail | **missing**: our header had hidden Thunderbird's indicator | ribbon and padlock from Outlook Express's own pictures, "Security:" line, warning form when the signature is not valid or the mail cannot be decrypted; click shows Thunderbird's exact text | Win2K |
| Security details | click on the ribbon | modern panel | dress, same words and buttons | dressed |
| View Signature Certificate, address book certificate | details, Address Book > Digital IDs | modern tab; address book: broken | "Certificate" window | dressed |
| Remote pictures blocked, scam, junk | such mails | Outlook Express line | checked, unchanged | Win2K |
| Any other notice, for example "The secret key ... is not available" | such mails | showed an internal word ("decryptionFailed"); a click pressed the first button | its own words; a click opens a menu of its buttons and chooses nothing | Win2K |
| Read receipt question | mail that asks for one | message box (existing) | not shown for my test mail in a local folder, so not photographed | not verified |
| Calendar invitation | such mail | Thunderbird's bar hidden (existing) | nothing; the details are in the text, Accept and Decline are not offered | open, see below |

## Dialogs
| Surface | Before | What I did | After |
|---|---|---|---|
| Settings: Fonts, Connection, Languages, Return Receipts, Offline, Alerts, Attachment keywords, Tag, Cookies, Exceptions, Saved Passwords, Primary Password (set, remove), Update History | modern box drawn inside the page | real windows, right size, nothing cut off, page behind waits; saving, Cancel and call-backs tested (`tools/tb-callbacks.js`) | dressed |
| Certificates: Manager, Security Devices, delete, download a CA, add an exception | partly cut off | sizes, dress; all texts and buttons unchanged | dressed |
| OpenPGP: Key Manager, key wizard | title missing, script error | title, dress, error fixed (`tools/tb-keywizard.js`) | dressed |
| Accounts: outgoing server, advanced server settings, identities, remove account | modern | dress | dressed |
| Folders: filters, filter rule, search, subscribe, search folder, offline items, download/sync, feed subscriptions | sizes and folder pictures modern | Outlook Express folder pictures, sizes | dressed |
| Activity, spam log, filter log, clear history, troubleshoot mode question | modern | dress | dressed |
| Compose: link, table, list, colors, find/replace, spelling, HTML, characters, attachment reminder | mostly dressed | checked | dressed |
| About | our box | `about` calls lead there | Win2K |

## Keyboard
Ctrl+T, Ctrl+Shift+T, Ctrl+Shift+A, Ctrl+Shift+K, Ctrl+K, Ctrl+1..9, Ctrl+J, Ctrl+Shift+B, F8 to F12, Alt, F10: nothing modern opens. The error console and developer tools keys (Ctrl+Shift+J, Ctrl+Shift+I) do nothing.

## Still modern, and why
1. **Profile chooser** (`-P` or a damaged profile), "profile cannot be loaded", "already running", profile made by a newer version, crash reporter: they appear before any of our code is loaded. Changing them means changing Thunderbird's own files, which is not allowed here.
2. **Google's sign-in page** stays Google's own (by rule).
3. **Not testable here** (no print service and no notification service in the test sandbox): the print dialog and the new-mail desktop alert. Desktop alerts are off by default. View source and the read receipt question were not opened either.
4. **Calendar invitation**: Accept and Decline are not offered. That was so before; it is a missing function, not a modern screen.
5. "Dressed" windows are Thunderbird's own functions without a counterpart in Outlook Express 5: they have the Win2K look, but no real window exists to copy. Some stay plainer than Microsoft's own (small gray line pictures in Export for Mobile, column pictures in Search Messages).

## Windows in Thunderbird's own files
191 pages in `omni.ja` (without tests and developer tools). Seen = opened and photographed; Same sheet = gets the same dress, not opened by me.
- **Seen (85):** AccountManager, CustomHeaders, EdColorProps, EdInsSrc, EdInsertChars, EdInsertTable, EdLinkProps, EdListProps, EdReplace, EdSpellCheck, FilterEditor, FilterListDialog, SearchDialog, SmtpServerEdit, abCardDAVDialog, about3Pane, aboutImport, aboutMessage, aboutSupport, activity, am-addressing, am-copies, am-e2e, am-identities-list, am-junk, am-main, am-mdn, am-offline, am-server, am-server-advanced, am-smtp, appChooser, appPicker, attachmentReminder, backupKeyPassword, certManager, certpicker, changeExpiryDlg, changemp, changepassword, clientauthask, commonDialog, compactFoldersDialog, connection, converterDialog, cookies, device_manager, downloadcert, downloadheaders, enigmailKeyManager, exceptionDialog, feed-subscriptions, feedAccountWizard, fonts, history, junkLog, keyWizard, mailViewList, mailViewSetup, messageWindow, messenger, messengerLanguages, messengercompose, msgSelectOfflineFolders, newFolderDialog, newTagDialog, notifications, offline, passwordManager, permissions, preferences, receipts, removeAccount, renameFolderDialog, resetpassword, sanitize, selectDialog, sendProgress, setp12password, subscribe, systemIntegrationDialog, troubleshootMode, unknownContentType, viewLog, virtualFolderProperties
- **Not reachable (replaced by our window, or calendar and chat, which Outlook Express does not have) (37):** calendar-alarm-dialog, calendar-conflicts-dialog, calendar-creation, calendar-error-prompt, calendar-event-dialog-attendees, calendar-event-dialog-recurrence, calendar-event-dialog-reminder, calendar-event-dialog-timezone, calendar-event-dialog, calendar-invitations-dialog, calendar-item-iframe, calendar-itip-identity-dialog, calendar-migration-dialog, calendar-occurrence-prompt, calendar-properties-dialog, calendar-providerUninstall-dialog, calendar-summary-dialog, calendar-uri-redirect-dialog, chooseCalendarDialog, editCategory, publishDialog, otr-add-fingerprint, otr-auth, otr-finger, aboutDialog, AccountWizard, abContactsPanel, aboutAddressBook, am-im, addbuddy, imAccounts, imAccountWizard, joinchat, verify, aboutDownloads, glodaFacetViewWrapper, glodaFacetView
- **Before or after our code runs, so Thunderbird's own look (9):** migrationProgress, profileDowngrade, shutdownWindow, resetProfileProgress, resetProfile, createProfileWizard, profileDowngrade, profileSelection, updateElevation
- **Same sheet, not opened by me (57):** EdAdvancedEdit, EdColorPicker, EdConvertToTable, EdDictionary, EdHLineProps, EdImageProps, EdInsertMath, EdInsertTOC, EdNamedAnchorProps, EdTableProps, abAddressBookNameDialog, abCardDAVProperties, abMailListDialog, abSearchDialog, aboutMemory, aboutPolicies, aboutProfiles, aboutServiceWorkers, aboutTelemetry, aboutUrlClassifier, alert, am-archiveoptions, am-identity-edit, am-newsblog, am-offline-retention, am-serverwithnoidentities, applicationManager, backgroundPageThumbs, browserRequest, certFetchingStatus, confirmPubkeyImport, customizeToolbar, datetimepicker, deletecert, dummy, editcacert, enigmailKeyImportInfo, extensionPopup, folderProps, keyDetailsDlg, load_device, markByDate, msgAccountCentral, msgCompSecurityInfo, msgSynchronize, multimessageview, newmailalert, newsError, permissionDialog, player, pref-directory-add, pref-editdirectories, protectedAuth, removemp, viewSource, virtualFolderListEdit, win
