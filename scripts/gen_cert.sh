#!/bin/bash

cd "$(dirname "$0")/.." || exit 1
mkdir -p angie/ssl

if [ -f angie/ssl/selfsigned.crt ] && [ -f angie/ssl/selfsigned.key ]; then
    exit 0
fi

openssl req -x509 -newkey rsa:2048 -sha256 -days 825 -nodes \
    -subj "/CN=localhost/O=WAF lab" \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
    -keyout angie/ssl/selfsigned.key -out angie/ssl/selfsigned.crt 2>/dev/null

echo "Создан самоподписанный сертификат angie/ssl/selfsigned.crt (825 дней)."
