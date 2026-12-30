H=/usr/local/libexec/paneless-quota-helper
while true; do
echo '{"do":"settings","mount":"/","on":true,"deny":true,"limit":104857600,"warn":83886080,"log_limit":true,"log_warn":true}' | $H
su anna -c 'for i in 1 2 3; do head -c 3000000 /dev/zero > ~/loop$i; done; rm ~/loop*' >/dev/null
[ $((RANDOM%3)) = 0 ] && echo '{"do":"settings","mount":"/","on":false,"deny":false,"limit":0,"warn":0,"log_limit":false,"log_warn":false}' | $H
done
