# installer/ integration (applied by the main session)
- patches/0001 (chroot-setup.sh block before branding), 0002 (build.sh staging), 0003 (session-setup
  `setup-launcher-user` after branding-user-setup): applied.
- `paneless-installer-branding.service` (live only) bind-mounts /usr/share/paneless/desktop-provision over
  /usr/share/desktop-provision so the installer reads our whitelabel.yaml (title "Windows 2000 Setup",
  #0A246A accent, #D4D0C8 buttons, Win2K watermark, 4 slides).
- Launcher: "Windows 2000 Setup" (icon paneless-setup) runs /usr/local/bin/paneless-setup: Win2K welcome page,
  then the real installer; any failure falls straight through to the installer.
- Limits: the installer's pages still say "Install Xubuntu" (flavor enum, compiled strings); the Flutter UI
  can't be GTK-themed.
- Test hooks: PANELESS_SETUP_SCREENSHOT=out.png PANELESS_SETUP_SIZE=2400x1600 PANELESS_SETUP_SCALE=2;
  PANELESS_SETUP_NO_WELCOME=1.
- QA in QEMU: desktop icon name/icon, welcome -> installer maximized, `mount | grep desktop-provision`,
  installer colours/watermark/slides.
