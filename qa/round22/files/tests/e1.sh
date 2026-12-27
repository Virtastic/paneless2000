set -x
D=$(findmnt -no SOURCE /)
tune2fs -O encrypt $D; echo rc=$?; tune2fs -l $D | grep features
echo | fscrypt setup --quiet; echo rc=$?; fscrypt setup / --quiet; ls -la /.fscrypt /etc/fscrypt.conf; cat /etc/fscrypt.conf
fscrypt --help | head -n 60
fscrypt encrypt --help; fscrypt metadata --help; fscrypt metadata create protector --help; fscrypt metadata add-protector-to-policy --help; fscrypt unlock --help; fscrypt metadata change-passphrase --help;  fscrypt metadata create policy --help
