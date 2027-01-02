# Übergabe: Veganplan (vegane Version von „Mein Essensplan“)

Stand 02.01.2027, abgeleitet von Repo-Commit `7be5a1f` (essensplan-v30). Liegt im Unterordner `vegan/`, Adresse nach dem Hochladen: https://beunti125.github.io/vegan/

## Was anders ist als im Original
- Speicher-Präfix `epv:` statt `ep:` – beide Apps teilen sich dieselbe Adresse, die Daten bleiben trotzdem getrennt.
- Service-Worker-Cache `veganplan-v5`. Der Name darf **nicht** mit `essensplan-` anfangen, sonst löscht ihn die Haupt-App. Bei jeder Änderung hochzählen.
- Kein Modus „yunus“: jeder startet mit dem Fragebogen, der 6-Wochen-Plan wird immer erzeugt (`genPlan`).
- `PROF.diet`: `vegan` · `flexi` (Plan vegan, Vegetarisches von Hand wählbar) · `veggie` (gemischt). Umschalten: `setDiet()`, erlaubt ist `recOk()`, eingeplant wird `planOk()`.
- Alle Gerichte in `R`; Tag `vegan` oder `vegetarisch` in `REC_TAGS`; Slots in `SLOTS`.
- `KOCH` und `BELIEBT`: Auswahl der drei KI-Köche mit Beleg und Link (`h:1` = belastbare eigene Zahl, gibt im Generator +2 statt +1).
- `shopItems()` speichert nach „Einkauf erledigt“ die Liste mit (`shopdone:<Woche>.items`). Im Original fehlt das: Bei selbst geplanten Wochen schrumpft dort die Liste nach dem Abhaken und „Fehlt noch“ zeigt falsche Artikel.
- Neue Technik-Animation „Tofu knusprig braten“, Panieren ohne Ei.

- Portionen: `portF()` passt die Mengen an das Kalorienziel an (`DAY_BASE` = Mahlzeiten ohne Snack bei Faktor 1). Ab ca. 2850 kcal kommt ein großer Snack dazu (`bigSnack`). Dosen und Stückzahlen werden nie skaliert.
- Installationsseite `instShow()`: erscheint beim ersten Öffnen im Browser, je nach Gerät mit passender Anleitung.
- Erster Besuch = Weihnachtsgeschenk zum Auspacken: `giftScene()` (Canvas, eigene 3D-Kiste, Ton per WebAudio). Stufen: Schleife → Papier aufreißen → goldene Kiste → Finale. Standard-Empfängerin „Mutti“ (`GIFT_TO`), anderer Name im Link: `/vegan/#fuer-Name`. Link-Vorschau: `geschenk.png` + og-Tags. Bei „weniger Bewegung“ nur ein Knopf.
- Rezept-Scanner: `openScan()`. Texterkennung Tesseract.js 7 (Apache-2.0) liegt in `ocr/` und läuft nur auf dem Gerät; eigener Cache `veganplan-ocr-1`. `ocrLines()` erkennt Spalten, `scParse()` zerlegt den Text, `scCalc()` rechnet Nährwerte und Preis über die Tabelle `FOOD`, `scVegan()` tauscht tierische Zutaten. Eigene Rezepte: Speicher `epv:own`, Seitenfotos in IndexedDB `veganplan`.
- `SO_ALT`: Abwechslung zu den Bratkartoffeln am Sonntagabend.

## Neues Gericht einbauen
`R`, `NUT`, `REC_SHOP` (nur Keys aus `SHOPDB`), `REC_TAGS` (mit `vegan`/`vegetarisch`), `R_ICON`, `SLOTS`, optional `BELIEBT` und `R_TECH`. Ersatzprodukte immer „vegane Butter“, „veganer Reibekäse“, „Hafercuisine“, „Pflanzendrink“, „Pflanzenjoghurt“ nennen – daran hängt die Allergie-Erkennung (`txtAlg`).

## Grenzen
Nährwerte und Preise sind Schätzwerte, kein Rezept ist probegekocht. Bei Gluten- oder Soja-Allergie bleiben nur wenige Gerichte übrig (10 bzw. 16 vegane), der Plan wiederholt sich dann.
