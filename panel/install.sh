#!/bin/sh
# Installiert das Bearbeitungs-Panel auf dem Webserver (als root ausführen).
# Aufruf: sh install.sh <Commit>   Erneut ausführen = Update, Texte und Passwort bleiben.
set -eu
REF="${1:?Commit angeben}"
SRC="${PANEL_SRC:-https://raw.githubusercontent.com/beunti125/beunti125.github.io/$REF/panel}"
APP=/opt/proudaging-panel
DATA=/var/lib/proudaging-panel
CADDY=/etc/caddy/Caddyfile
[ "$(id -u)" = 0 ] || { echo "Bitte als root ausführen."; exit 1; }
grep -q '^proudaging.de {' "$CADDY" || { echo "Caddyfile sieht anders aus als erwartet. Nichts geändert."; exit 1; }

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
for f in server.py texte.py panel.html panel.js panel.css panel.caddy proudaging-panel.service; do
  curl -fsSL "$SRC/$f" -o "$TMP/$f"
done
python3 -m py_compile "$TMP/server.py" "$TMP/texte.py"

id proudpanel >/dev/null 2>&1 || useradd --system --home-dir "$DATA" --shell /usr/sbin/nologin proudpanel
install -d -m 755 "$APP"
install -d -m 755 -o proudpanel -g proudpanel "$DATA"
for f in server.py texte.py panel.html panel.js panel.css; do install -m 644 "$TMP/$f" "$APP/$f"; done
install -m 644 "$TMP/proudaging-panel.service" /etc/systemd/system/proudaging-panel.service
systemctl daemon-reload
systemctl enable -q proudaging-panel
systemctl restart proudaging-panel

# Caddy: eine Zeile in den Block proudaging.de einfügen, prüfen, sonst alten Stand behalten.
cp "$CADDY" "$TMP/Caddyfile.alt"
[ ! -f /etc/caddy/panel.caddy ] || cp /etc/caddy/panel.caddy "$TMP/panel.alt"
install -m 644 "$TMP/panel.caddy" /etc/caddy/panel.caddy
grep -q 'import /etc/caddy/panel.caddy' "$CADDY" || sed -i 's|^proudaging\.de {$|&\n  import /etc/caddy/panel.caddy|' "$CADDY"
if ! caddy validate --config "$CADDY" --adapter caddyfile >"$TMP/log" 2>&1 || ! systemctl reload caddy; then
  cp "$TMP/Caddyfile.alt" "$CADDY"
  if [ -f "$TMP/panel.alt" ]; then cp "$TMP/panel.alt" /etc/caddy/panel.caddy; else rm -f /etc/caddy/panel.caddy; fi
  systemctl reload caddy || true
  tail -5 "$TMP/log"
  echo "Caddy hat die Einstellung abgelehnt. Die Webseite läuft unverändert weiter."
  exit 1
fi

echo
echo "Fertig: https://proudaging.de/bearbeiten/"
if [ ! -f "$DATA/passwort.json" ] || [ "${2:-}" = neues-passwort ]; then
  echo "Einmal-Code (1 Stunde gültig): $(runuser -u proudpanel -- python3 "$APP/server.py" code)"
fi
