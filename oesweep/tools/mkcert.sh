#!/bin/bash
# throwaway test CA + server certificate for the mock servers (test harness only)
D=$1; mkdir -p "$D"; cd "$D" || exit 1
openssl req -x509 -newkey rsa:2048 -nodes -days 3 -subj "/CN=PANELESS test CA" -addext "basicConstraints=critical,CA:TRUE" -keyout ca.key -out ca.pem 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=mock" -keyout s.key -out s.csr 2>/dev/null
openssl x509 -req -in s.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 3 -out s.crt -extfile <(echo "subjectAltName=DNS:*.example.com,DNS:example.com,DNS:*.test.test,DNS:test.test,DNS:external.test,DNS:*.external.test") 2>/dev/null
cat s.crt s.key > server.pem; ls -l
