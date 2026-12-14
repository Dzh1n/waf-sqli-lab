FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl -fsSL https://angie.software/keys/angie-signing.gpg -o /etc/apt/trusted.gpg.d/angie-signing.gpg \
    && echo "deb https://download.angie.software/angie/debian/12 bookworm main" > /etc/apt/sources.list.d/angie.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends angie angie-module-modsecurity \
    && rm -rf /var/lib/apt/lists/*

COPY conf/angie.conf /etc/angie/angie.conf
COPY modsecurity/ /etc/angie/modsecurity/
COPY html/ /etc/angie/html/
COPY ssl/ /etc/angie/ssl/

RUN chmod 644 /etc/angie/ssl/selfsigned.crt \
    && chmod 640 /etc/angie/ssl/selfsigned.key \
    && chown root:angie /etc/angie/ssl/selfsigned.key \
    && angie -t

EXPOSE 8443

CMD ["angie", "-g", "daemon off;"]
