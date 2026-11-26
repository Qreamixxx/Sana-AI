#!/bin/sh
# Optional HTTPS for the local network (self-signed). Phones will show a one-time warning.
# Usage: tools/make-cert.sh 192.168.1.23     then:  python server.py --https-cert certs/sana.crt --https-key certs/sana.key
IP="${1:?usage: make-cert.sh <this PC's LAN IP>}"
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -days 825 -keyout certs/sana.key -out certs/sana.crt \
  -subj "/CN=sana.local" -addext "subjectAltName=IP:$IP,DNS:localhost,DNS:sana.local"
echo "Created certs/sana.crt and certs/sana.key"
