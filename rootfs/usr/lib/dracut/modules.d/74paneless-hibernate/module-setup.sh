#!/bin/bash
# Hibernation (Power Options): the start looks whether C:\hiberfil.sys holds a picture of the memory that still fits drive C.
# Only in the start files while the check box is ticked. The place of the file is written into them here; paneless-hibernate compares
# it before every hibernation, so an old set of start files can never look at a wrong place.

check() {
    [[ $hostonly ]] || return 255
    [[ -e /hiberfil.sys && -x /usr/local/libexec/paneless-hibernate ]] || return 255
    return 0
}

depends() {
    echo systemd
}

installkernel() {
    return 0
}

install() {
    local conf dev
    conf=$(/usr/local/libexec/paneless-hibernate conf 2>/dev/null) || return 0
    [[ $conf ]] || return 0
    dev=${conf%% *}
    mkdir -p "$initdir/etc"
    printf '%s\n' "$conf" > "$initdir/etc/paneless-hibernate.conf"
    inst_multiple dd od tr cat sync readlink sleep mkdir uname
    inst_script "$moddir/paneless-hibernate-resume" /usr/bin/paneless-hibernate-resume
    inst_simple "$moddir/paneless-hibernate-resume.service" "$systemdsystemunitdir/paneless-hibernate-resume.service"
    inst_simple "$moddir/paneless-hibernate-screen.service" "$systemdsystemunitdir/paneless-hibernate-screen.service"
    mkdir -p "$initdir$systemdsystemunitdir/paneless-hibernate-resume.service.d"
    dev=$(systemd-escape -p --suffix=device "$dev")
    printf '[Unit]\nWants=%s\nAfter=%s\n' "$dev" "$dev" > "$initdir$systemdsystemunitdir/paneless-hibernate-resume.service.d/device.conf"
    $SYSTEMCTL -q --root "$initdir" add-wants initrd.target paneless-hibernate-resume.service
    $SYSTEMCTL -q --root "$initdir" add-wants initrd.target paneless-hibernate-screen.service
}
