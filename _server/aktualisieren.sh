#!/bin/sh
# Holt den neuesten Stand der Website von GitHub und lädt Caddy neu, falls sich die Konfiguration geändert hat.
set -e
cd /srv/site
alt=$(sha256sum _server/Caddyfile | cut -d' ' -f1)
git fetch --quiet --depth 1 origin proudaging-site
git reset --quiet --hard origin/proudaging-site
neu=$(sha256sum _server/Caddyfile | cut -d' ' -f1)
if [ "$alt" != "$neu" ]; then
  cp _server/Caddyfile /etc/caddy/Caddyfile
  caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy
fi
