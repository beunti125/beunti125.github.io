'use strict';
const $ = id => document.getElementById(id);
const LANGS = {de: 'Deutsch', en: 'Englisch', tr: 'Türkisch'};
const FILES = {de: 'index.html', en: 'en.html', tr: 'tr.html'};
const SECTIONS = [
  ['start', 'Startseite'], ['schwerpunkte', 'Die 4 Säulen'], ['ablauf', 'Ablauf und Preise'], ['ueber-mich', 'Über mich'],
  ['faq', 'Häufige Fragen'], ['termin', 'Sprechzeiten, Kontakt'], ['w-hormone', 'Fenster „Hormone“'], ['w-schlaf', 'Fenster „Schlaf“'],
  ['w-gewicht', 'Fenster „Gewicht“'], ['w-haut', 'Fenster „Haut“'], ['header', 'Kopfzeile'], ['footer', 'Fußzeile'],
  ['google', 'Google-Eintrag'], ['sonstiges', 'Sonstiges']];
const KINDS = {titel: 'Titel bei Google', beschreibung: 'Beschreibung bei Google', frage: 'Frage', antwort: 'Antwort', zeit: 'Sprechzeit',
  preis: 'Preis', ueberschrift: 'Überschrift', knopf: 'Knopf', link: 'Link', punkt: 'Punkt', text: 'Text'};
const HINTS = {
  ablauf: 'Preise stehen auch unter „Häufige Fragen“. Mit der Suche nach dem Betrag finden Sie alle Stellen.',
  termin: 'Die Sprechzeiten stehen auch in der Fußzeile. Telefonnummer und E-Mail lassen sich hier noch nicht ändern.',
  footer: 'Die Sprechzeiten stehen auch unter „Sprechzeiten, Kontakt“.'};

let state = null, lang = 'de', edits = {de: {}, en: {}, tr: {}}, setup = false, previewTimer = 0, busy = false;

async function api(name, body) {
  const r = await fetch('api/' + name, body === undefined ? {} : {method: 'POST', headers: {'X-Panel': '1', 'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const d = await r.json().catch(() => ({error: 'Der Server antwortet gerade nicht. Bitte gleich noch einmal versuchen.'}));
  if (!r.ok) { const e = new Error(d.error); e.status = r.status; throw e; }
  return d;
}
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const count = () => Object.values(edits).reduce((n, o) => n + Object.keys(o).length, 0);
const value = (l, f) => edits[l][f.id] ?? f.value;
const grow = t => { t.style.height = 'auto'; t.style.height = t.scrollHeight + 2 + 'px'; };

function status(text, bad) { $('status').textContent = text; $('status').className = bad ? 'error' : ''; }
function refresh() {
  const n = count();
  $('save').disabled = busy || !n;
  $('save').textContent = n ? `Speichern (${n})` : 'Speichern';
  $('undo').hidden = !state.undo || n > 0;
}

/* Anmeldung */
function showLogin(ready) {
  $('app').hidden = true; $('login').hidden = false;
  setMode(!ready);
}
function setMode(on) {
  setup = on;
  $('codeRow').hidden = !on; $('code').required = on;
  $('password').autocomplete = on ? 'new-password' : 'current-password';
  $('loginHint').textContent = on ? 'Geben Sie den Einmal-Code vom Server ein und wählen Sie ein Passwort mit mindestens 10 Zeichen.' : 'Melden Sie sich mit dem Panel-Passwort an.';
  $('loginGo').textContent = on ? 'Passwort festlegen' : 'Anmelden';
  $('toggleSetup').textContent = on ? 'Ich habe schon ein Passwort' : 'Neues Passwort mit Code festlegen';
  $('loginError').textContent = '';
}
$('toggleSetup').addEventListener('click', () => setMode(!setup));
$('loginForm').addEventListener('submit', async e => {
  e.preventDefault();
  $('loginGo').disabled = true; $('loginError').textContent = '';
  try {
    await api(setup ? 'einrichten' : 'anmelden', {password: $('password').value, code: $('code').value});
    $('password').value = $('code').value = '';
    await open();
  } catch (err) { $('loginError').textContent = err.message; }
  $('loginGo').disabled = false;
});
$('logout').addEventListener('click', async () => {
  if (count() && $('logout').dataset.sure !== '1') {
    $('logout').dataset.sure = '1';
    status('Sie haben ungespeicherte Texte. Zum Verwerfen noch einmal auf „Abmelden“ tippen.', true);
    return;
  }
  await api('abmelden', {}).catch(() => {});
  edits = {de: {}, en: {}, tr: {}};
  location.reload();
});

/* Textliste */
function drawNav() {
  $('langs').replaceChildren(...Object.keys(LANGS).map(l => {
    const b = el('button', {type: 'button', textContent: l.toUpperCase(), title: LANGS[l]});
    b.setAttribute('aria-pressed', l === lang);
    b.addEventListener('click', () => { setLang(l); draw(); });
    return b;
  }));
  const have = new Set(state.langs[lang].map(f => f.section)), cur = $('section').value;
  $('section').replaceChildren(...SECTIONS.filter(s => have.has(s[0])).map(([v, t]) => new Option(t, v)));
  if (have.has(cur)) $('section').value = cur;
}
function setLang(l) { lang = l; shownText = ''; drawNav(); preview(0); }

function draw() {
  const q = $('search').value.trim().toLocaleLowerCase('de').replace(/\s+/g, ' ');
  const flat = s => s.toLocaleLowerCase('de').replace(/\s+/g, ' ');
  const sec = $('section').value, all = state.langs[lang];
  const hits = new Set(all.filter(f => q ? flat(value(lang, f)).includes(q) : f.section === sec).map(f => f.section + f.group));
  const list = $('list');
  list.replaceChildren();
  $('hint').textContent = q ? (hits.size ? `Treffer auf ${LANGS[lang]} für „${$('search').value.trim()}“` : 'Kein Text gefunden.') : HINTS[sec] || '';
  for (const [id, title] of SECTIONS) {
    const items = all.filter(f => f.section === id && hits.has(id + f.group));
    if (!items.length) continue;
    list.append(el('h2', {textContent: title}));
    let box = null, group = '';
    for (const f of items) {
      if (f.group !== group) {
        group = f.group;
        box = el('fieldset', {className: 'block'}, el('legend', {textContent: KINDS[f.kind] + (f.count > 1 ? `, erscheint ${f.count}-mal auf der Seite` : '')}));
        list.append(box);
      }
      box.append(row(f));
    }
  }
  list.querySelectorAll('textarea').forEach(grow);
}
function row(f) {
  const t = el('textarea', {rows: 1, value: value(lang, f), spellcheck: true, lang, id: 't-' + f.id, maxLength: 3000});
  t.setAttribute('aria-label', KINDS[f.kind] + ': ' + f.text.slice(0, 60));
  const more = el('div', {className: 'more'}), box = el('div', {className: 'row'}, t, more);
  const mark = () => {
    const v = value(lang, f);
    box.classList.toggle('changed', f.id in edits[lang]);
    more.replaceChildren();
    if (v !== f.text) {
      const b = el('button', {type: 'button', className: 'quiet', textContent: 'Original zurückholen'});
      b.addEventListener('click', () => { t.value = f.text; grow(t); change(); });
      more.append(b);
    }
    if (v !== f.text && f.peer) for (const l of Object.keys(LANGS)) if (l !== lang) {
      const b = el('button', {type: 'button', className: 'quiet', textContent: `Auf ${LANGS[l]} ändern`});
      b.addEventListener('click', () => jump(l, f.peer));
      more.append(b);
    }
  };
  const change = () => {
    if (t.value === f.value) delete edits[lang][f.id]; else edits[lang][f.id] = t.value;
    shown = f.section; shownText = t.value;
    mark(); refresh(); status(''); preview(500);
    delete $('logout').dataset.sure;
  };
  t.addEventListener('input', () => { grow(t); change(); });
  t.addEventListener('keydown', e => { if (e.key === 'Enter') e.preventDefault(); });
  t.addEventListener('focus', () => scrollView(f.section, value(lang, f)));
  mark();
  return box;
}
function jump(l, peer) {
  const f = state.langs[l].find(x => x.peer === peer);
  $('search').value = '';
  setLang(l);
  $('section').value = f.section;
  draw();
  const t = $('t-' + f.id);
  t.scrollIntoView({block: 'center'}); t.focus({preventScroll: true});
}
$('search').addEventListener('input', draw);
$('section').addEventListener('change', () => { $('search').value = ''; draw(); $('edit').scrollTop = 0; scrollView($('section').value); });
addEventListener('resize', () => document.querySelectorAll('#list textarea').forEach(grow));

/* Vorschau */
let shown = '', shownText = '';
function anchor(sec) { return sec.startsWith('w-') ? 'schwerpunkte' : sec === 'google' || sec === 'header' || sec === 'sonstiges' ? 'start' : sec; }
function showIn(w, sec, a, text) { // zeigt in der Vorschau die Stelle, die gerade bearbeitet wird
  const d = w.document;
  d.querySelectorAll('dialog[open]').forEach(x => x.close());
  if (w.location.hash !== '#' + a) w.location.replace(w.location.href.split('#')[0] + '#' + a);
  const dlg = sec.startsWith('w-') && d.getElementById(sec);
  if (dlg && dlg.showModal) dlg.showModal();
  if (sec === 'footer') d.querySelector('footer')?.scrollIntoView();
  if (!text) return;
  setTimeout(() => {
    const root = dlg || d.querySelector(sec === 'footer' || sec === 'header' ? sec : '#' + a) || d.body;
    const flat = t => t.replace(/\s+/g, ' ').trim(), walk = d.createTreeWalker(root, 4), want = flat(text);
    while (walk.nextNode()) {
      const p = walk.currentNode.parentElement;
      if (flat(walk.currentNode.data) !== want || !(p.offsetParent || p.closest('summary, details'))) continue;
      const box = p.closest('details'); if (box) box.open = true;
      p.scrollIntoView({block: 'center'});
      p.animate?.([{backgroundColor: '#FFE08A'}, {backgroundColor: 'transparent'}], {duration: 1600});
      return;
    }
  }, 60);
}
function scrollView(sec, text) {
  shown = sec; shownText = text || '';
  const w = $('frame').contentWindow, d = $('frame').contentDocument;
  if (d && d.body && w.location.pathname.includes('/ansicht/')) showIn(w, sec, anchor(sec), shownText);
}
function preview(wait) {
  clearTimeout(previewTimer);
  previewTimer = setTimeout(async () => {
    try { await api('vorschau', {changes: edits}); } catch (err) { if (count()) fail(err); return; }
    const f = $('frame');
    f.onload = () => {
      const focus = document.activeElement;
      scrollView(shown || 'start', shownText);
      if (focus && focus !== document.activeElement) focus.focus({preventScroll: true});
    };
    f.contentWindow.location.replace('ansicht/' + FILES[lang] + '?' + Date.now() + '#' + anchor(shown || 'start'));
  }, wait);
}
$('toggleView').addEventListener('click', () => {
  const on = $('app').classList.toggle('viewing');
  $('toggleView').textContent = on ? 'Zurück zu den Texten' : 'Vorschau';
  if (on) scrollView(shown || $('section').value, shownText);
});

/* Speichern */
function fail(err) {
  if (err.status === 401) { showLogin(true); $('loginError').textContent = 'Die Anmeldung ist abgelaufen. Ihre Eingaben sind noch da, bitte neu anmelden.'; return; }
  status(err.message || 'Keine Verbindung. Ihre Eingaben sind noch da, bitte erneut speichern.', true);
}
async function send(name, body, done) {
  if (busy) return;
  busy = true; refresh(); status('Wird gespeichert …');
  try {
    state = await api(name, body);
    edits = {de: {}, en: {}, tr: {}};
    drawNav(); draw(); preview(0); status(done);
  } catch (err) { status(''); fail(err instanceof TypeError ? {} : err); }
  busy = false; refresh();
}
$('save').addEventListener('click', () => {
  const missing = Object.keys(LANGS).filter(l => !Object.keys(edits[l]).length).map(l => LANGS[l]);
  send('speichern', {rev: state.rev, changes: edits}, 'Gespeichert. Die Änderung ist jetzt auf der Webseite sichtbar.' + (missing.length ? ` Nicht geändert: ${missing.join(' und ')}.` : ''));
});
$('undo').addEventListener('click', () => send('zurueck', {rev: state.rev}, 'Zurückgenommen. Die Webseite zeigt wieder den Stand davor.'));
addEventListener('beforeunload', e => { if (count()) e.preventDefault(); });

async function open() {
  state = await api('texte');
  $('login').hidden = true; $('app').hidden = false;
  $('lost').hidden = !state.lost.length;
  $('lost').textContent = state.lost.length ? 'Diese geänderten Texte passen nach einem Umbau der Webseite zu keiner Stelle mehr und werden nicht angezeigt: ' + state.lost.map(x => `„${x.text}“ (${LANGS[x.lang]})`).join(', ') : '';
  drawNav(); draw(); refresh(); preview(0);
}
(async () => {
  try {
    const s = await api('status');
    if (s.login) await open(); else showLogin(s.ready);
  } catch (err) { showLogin(true); $('loginError').textContent = err.message; }
})();
