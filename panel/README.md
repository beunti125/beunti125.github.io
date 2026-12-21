# Bearbeitungs-Panel für proudaging.de

Texte der Webseite in DE, EN und TR ändern unter https://proudaging.de/bearbeiten/.

- Geänderte Texte liegen nur auf dem Server in `/var/lib/proudaging-panel/texte.json` und haben Vorrang vor dem Text im Branch `proudaging-live`.
- Ein Text wird über den Originalwortlaut seines Absatzes erkannt. Wird dieser Absatz im Branch geändert, greift die Panel-Änderung dort nicht mehr, und das Panel zeigt sie als nicht zugeordnet an.
- Installieren oder aktualisieren (root): `sh install.sh <Commit>`. Passwort vergessen: `sh install.sh <Commit> neues-passwort`.
- Entfernen: Zeile `import /etc/caddy/panel.caddy` aus dem Caddyfile löschen, `systemctl reload caddy`, `systemctl disable --now proudaging-panel`.
