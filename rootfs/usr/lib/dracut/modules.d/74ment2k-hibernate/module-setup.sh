#!/bin/bash
# Hibernation (Power Options): the start looks whether C:\hiberfil.sys holds a picture of the memory that still fits drive C.
# Only in the start files while the check box is ticked. The place of the file is written into them here; ment2k-hibernate compares
# it before every hibernation, so an old set of start files can never look at a wrong place.

check() {
    [[ $hostonly ]] || return 255
    [[ -e /hiberfil.sys && -x /usr/local/libexec/ment2k-hibernate ]] || return 255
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
    conf=$(/usr/local/libexec/ment2k-hibernate conf 2>/dev/null) || return 0
    [[ $conf ]] || return 0
    dev=${conf%% *}
    mkdir -p "$initdir/etc"
    printf '%s\n' "$conf" > "$initdir/etc/ment2k-hibernate.conf"
    inst_multiple dd od tr cat sync readlink sleep mkdir uname
    inst_script "$moddir/ment2k-hibernate-resume" /usr/bin/ment2k-hibernate-resume
    inst_simple "$moddir/ment2k-hibernate-resume.service" "$systemdsystemunitdir/ment2k-hibernate-resume.service"
    inst_simple "$moddir/ment2k-hibernate-screen.service" "$systemdsystemunitdir/ment2k-hibernate-screen.service"
    mkdir -p "$initdir$systemdsystemunitdir/ment2k-hibernate-resume.service.d"
    dev=$(systemd-escape -p --suffix=device "$dev")
    printf '[Unit]\nWants=%s\nAfter=%s\n' "$dev" "$dev" > "$initdir$systemdsystemunitdir/ment2k-hibernate-resume.service.d/device.conf"
    $SYSTEMCTL -q --root "$initdir" add-wants initrd.target ment2k-hibernate-resume.service
    $SYSTEMCTL -q --root "$initdir" add-wants initrd.target ment2k-hibernate-screen.service
}
