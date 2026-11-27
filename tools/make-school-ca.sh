#!/bin/sh
# One school CA + a server certificate signed by it. Install certs/school-ca.crt ONCE on every phone/PC
# (Settings > Security > Install certificate) and HTTPS works without warnings, so the app can be installed
# as a PWA on phones. Usage: tools/make-school-ca.sh 192.168.1.23 [school.local]
IP="${1:?usage: make-school-ca.sh <server LAN IP> [dns-name]}"; NAME="${2:-sana.local}"
mkdir -p certs && cd certs || exit 1
[ -f school-ca.key ] || openssl req -x509 -newkey rsa:3072 -nodes -days 3650 -keyout school-ca.key -out school-ca.crt -subj "/CN=Sana school CA"
openssl req -newkey rsa:2048 -nodes -keyout sana.key -out sana.csr -subj "/CN=$NAME"
printf "subjectAltName=IP:$IP,DNS:localhost,DNS:$NAME\nextendedKeyUsage=serverAuth\n" > san.ext
openssl x509 -req -in sana.csr -CA school-ca.crt -CAkey school-ca.key -CAcreateserial -days 825 -out sana.crt -extfile san.ext
rm -f sana.csr san.ext
echo "Done. Give certs/school-ca.crt to devices (NOT school-ca.key). Start: python server.py --https-cert certs/sana.crt --https-key certs/sana.key"
