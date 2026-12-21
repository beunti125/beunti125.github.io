#!/usr/bin/env python3
"""Bearbeitungs-Panel für proudaging.de. Nur Python-Standardbibliothek.

Quelle ist der Git-Stand der Webseite (wird nie verändert). Geänderte Texte
liegen in texte.json. Daraus entstehen fertige Seiten im Ordner live/, die Caddy
direkt ausliefert. Fällt das Panel aus, bleibt die Webseite normal erreichbar.
"""
import argparse
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import tempfile
import threading
import time
import traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import texte

HERE = Path(__file__).resolve().parent
BASE = "/bearbeiten"
LANGS = {"de": "index.html", "en": "en.html", "tr": "tr.html"}
PAGES = {**{f: lang for lang, f in LANGS.items()}, **{"vorschau/" + f: lang for lang, f in LANGS.items()}}
SESSION_SECONDS = 12 * 3600
CODE_SECONDS = 3600
MAX_BODY = 512 * 1024
MAX_TEXT = 3000
KEEP_VERSIONS = 200


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def write_atomic(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".neu-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def scrypt(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024)


class Site:
    """Texte lesen, speichern und fertige Seiten schreiben."""

    def __init__(self, source, data):
        self.source, self.data, self.live = Path(source), Path(data), Path(data) / "live"
        self.lock = threading.RLock()
        self.cache = {}

    def load(self):
        try:
            return json.loads((self.data / "texte.json").read_text("utf-8"))
        except FileNotFoundError:
            return {"rev": 0, "changes": {lang: {} for lang in LANGS}}

    def pieces(self, page):
        path = self.source / page
        st = path.stat()
        key = (st.st_mtime_ns, st.st_size)
        hit = self.cache.get(page)
        if not hit or hit[0] != key:
            with open(path, encoding="utf-8", newline="") as f:
                hit = (key, texte.parse(f.read()))
            self.cache[page] = hit
        return hit[1]

    def html(self, page, changes):
        return texte.render(self.pieces(page), {k: v["text"] for k, v in changes.items()})

    def build(self):
        with self.lock:
            changes = self.load()["changes"]
            for page, lang in PAGES.items():
                out = self.live / page
                if not (self.source / page).is_file() or not changes[lang]:
                    out.unlink(missing_ok=True)
                    continue
                data = self.html(page, changes[lang]).encode()
                if not out.is_file() or out.read_bytes() != data:
                    write_atomic(out, data, 0o644)

    def state(self):
        with self.lock:
            doc = self.load()
            langs, lost = {}, []
            for lang, page in LANGS.items():
                items = texte.fields(self.pieces(page))
                known = {f["id"] for f in items}
                for f in items:
                    f["value"] = doc["changes"][lang].get(f["id"], {}).get("text", f["text"])
                langs[lang] = items
                lost += [{"lang": lang, "text": c["text"]} for i, c in doc["changes"][lang].items() if i not in known]
            link_languages(langs)
            return {"rev": doc["rev"], "langs": langs, "lost": lost, "undo": self.previous(doc["rev"]) is not None}

    def clean(self, incoming):
        """Prüft Eingaben. Ergibt je Sprache {id: {"original", "text"}}."""
        if not isinstance(incoming, dict) or not set(incoming) <= set(LANGS):
            raise Problem(400, "Ungültige Anfrage.")
        out = {}
        for lang, edits in incoming.items():
            if not isinstance(edits, dict):
                raise Problem(400, "Ungültige Anfrage.")
            known = {f["id"]: f["text"] for f in texte.fields(self.pieces(LANGS[lang]))}
            out[lang] = {}
            for i, value in edits.items():
                if i not in known:
                    raise Problem(409, "Die Webseite wurde inzwischen umgebaut. Bitte das Panel neu laden.")
                if not isinstance(value, str) or len(value) > MAX_TEXT:
                    raise Problem(400, f"Ein Text ist zu lang (höchstens {MAX_TEXT} Zeichen).")
                value = re.sub(r"[\x00-\x1f\x7f ]+", " ", value).strip(" ")
                if not value.strip():
                    raise Problem(400, "Ein Textfeld ist leer. Bitte Text eintragen oder das Original zurückholen.")
                out[lang][i] = {"original": known[i], "text": value}
        return out

    def merged(self, doc, incoming):
        result = {lang: dict(doc["changes"][lang]) for lang in LANGS}
        for lang, edits in self.clean(incoming).items():
            for i, c in edits.items():
                if c["text"] == c["original"]:
                    result[lang].pop(i, None)
                else:
                    result[lang][i] = c
        return result

    def save(self, rev, incoming):
        with self.lock:
            doc = self.load()
            if rev != doc["rev"]:
                raise Problem(409, "Jemand hat inzwischen gespeichert. Bitte das Panel neu laden.")
            self.store(doc, self.merged(doc, incoming))

    def store(self, old, changes):
        folder = self.data / "versionen"
        write_atomic(folder / f"{old['rev']:06d}.json", json.dumps(old, ensure_ascii=False).encode(), 0o600)
        new = {"rev": old["rev"] + 1, "saved": int(time.time()), "changes": changes}
        write_atomic(self.data / "texte.json", json.dumps(new, ensure_ascii=False, indent=1).encode(), 0o600)
        for p in sorted(folder.glob("*.json"))[:-KEEP_VERSIONS]:
            p.unlink()
        self.build()

    def previous(self, rev):
        p = self.data / "versionen" / f"{rev - 1:06d}.json"
        return p if p.is_file() else None

    def undo(self, rev):
        with self.lock:
            doc = self.load()
            prev = self.previous(doc["rev"])
            if rev != doc["rev"] or not prev:
                raise Problem(409, "Es gibt nichts rückgängig zu machen. Bitte das Panel neu laden.")
            self.store(doc, json.loads(prev.read_text("utf-8"))["changes"])

    def watch(self):
        """Baut neu, sobald der Git-Abgleich andere Seiten gebracht hat."""
        last = built = None
        while True:
            try:
                now = [(p, *(lambda s: (s.st_mtime_ns, s.st_size))((self.source / p).stat())) for p in PAGES if (self.source / p).is_file()]
                if now == last and now != built:  # zweimal gleich: Datei ist fertig geschrieben
                    self.build()
                    built = now
                last = now
            except Exception:
                traceback.print_exc()
            time.sleep(1)


def link_languages(langs):
    """Verbindet denselben Text in DE/EN/TR, wo der Aufbau gleich ist."""
    by = {l: {} for l in langs}
    for l, items in langs.items():
        for f in items:
            by[l].setdefault(f["section"], []).append(f)
    for section, items in by["de"].items():
        rows = [by[l].get(section, []) for l in langs]
        if len({tuple(f["kind"] for f in r) for r in rows}) == 1:
            for r in rows:
                for n, f in enumerate(r):
                    f["peer"] = f"{section}:{n}"


class Auth:
    """Ein Passwort, dazu ein Einmal-Code zum Festlegen (legt der Installer an)."""

    def __init__(self, data):
        self.file, self.code_file = Path(data) / "passwort.json", Path(data) / "code.json"
        self.lock = threading.Lock()
        self.sessions, self.fails = {}, {}

    def ready(self):
        return self.file.is_file()

    def throttle(self, ip):
        now = time.time()
        self.fails = {k: r for k, v in self.fails.items() if (r := [t for t in v if now - t < 900])}
        if len(self.fails.get(ip, [])) >= 6 or sum(map(len, self.fails.values())) >= 200:
            raise Problem(429, "Zu viele Versuche. Bitte in 15 Minuten noch einmal probieren.")

    def login(self, ip, password):
        with self.lock:
            self.throttle(ip)
            if not self.ready():
                raise Problem(403, "Es ist noch kein Passwort festgelegt.")
            d = json.loads(self.file.read_text())
            if not hmac.compare_digest(scrypt(password, bytes.fromhex(d["salt"])), bytes.fromhex(d["hash"])):
                self.fails.setdefault(ip, []).append(time.time())
                raise Problem(403, "Das Passwort stimmt nicht.")
            self.fails.pop(ip, None)
            return self.open_session()

    def setup(self, ip, code, password):
        with self.lock:
            self.throttle(ip)
            try:
                d = json.loads(self.code_file.read_text())
            except FileNotFoundError:
                raise Problem(403, "Der Code ist abgelaufen oder schon benutzt.") from None
            if time.time() - d["time"] > CODE_SECONDS or d["fails"] >= 10:
                self.code_file.unlink()
                raise Problem(403, "Der Code ist abgelaufen oder schon benutzt.")
            given = hashlib.sha256(re.sub(r"\D", "", code).encode()).hexdigest()
            if not hmac.compare_digest(given, d["sha256"]):
                self.fails.setdefault(ip, []).append(time.time())
                d["fails"] += 1
                write_atomic(self.code_file, json.dumps(d).encode(), 0o600)
                raise Problem(403, "Der Code stimmt nicht.")
            if len(password) < 10:
                raise Problem(400, "Das Passwort braucht mindestens 10 Zeichen.")
            salt = secrets.token_bytes(16)
            write_atomic(self.file, json.dumps({"salt": salt.hex(), "hash": scrypt(password, salt).hex()}).encode(), 0o600)
            self.code_file.unlink()
            self.sessions.clear()
            return self.open_session()

    def open_session(self):
        now = time.time()
        self.sessions = {k: t for k, t in self.sessions.items() if t > now}
        token = secrets.token_urlsafe(32)
        self.sessions[token] = now + SESSION_SECONDS
        return token

    def valid(self, token):
        return self.sessions.get(token, 0) > time.time()


def new_code(data):
    code = f"{secrets.randbelow(10**8):08d}"
    d = {"sha256": hashlib.sha256(code.encode()).hexdigest(), "time": time.time(), "fails": 0}
    write_atomic(Path(data) / "code.json", json.dumps(d).encode(), 0o600)
    return code


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "Panel", ""
    timeout = 30
    site = auth = None
    drafts = {}  # Sitzung -> ungespeicherter Stand für die Vorschau

    def log_message(self, *a):
        pass

    def token(self):
        try:
            c = SimpleCookie(self.headers.get("Cookie", "")).get("__Secure-panel")
        except Exception:
            return ""
        return c.value if c else ""

    def ip(self):  # Caddy hängt die echte Adresse als letzten Eintrag an
        return self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[-1].strip()

    def send(self, status, body, ctype, extra=()):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Robots-Tag", "noindex")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, status, obj, extra=()):
        self.send(status, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8", extra)

    def run(self, fn):
        try:
            fn(urlsplit(self.path).path)
        except Problem as e:
            self.json(e.status, {"error": e.message})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception:
            traceback.print_exc()
            self.json(500, {"error": "Das hat nicht geklappt. Bitte neu laden und prüfen, ob die Änderung gespeichert ist."})

    def do_GET(self):
        self.run(self.get)

    def do_POST(self):
        self.run(self.post)

    def need_login(self):
        if not self.auth.valid(self.token()):
            raise Problem(401, "Bitte neu anmelden.")

    def get(self, path):
        files = {BASE + "/": "panel.html", BASE + "/panel.js": "panel.js", BASE + "/panel.css": "panel.css"}
        if path == BASE:
            return self.send(308, b"", "text/plain", [("Location", BASE + "/")])
        if path in files:
            f = HERE / files[path]
            csp = "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; frame-src 'self'; img-src 'self' data:; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
            return self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] + "; charset=utf-8", [("Content-Security-Policy", csp)])
        if path == BASE + "/api/status":
            return self.json(200, {"login": self.auth.valid(self.token()), "ready": self.auth.ready()})
        self.need_login()
        if path == BASE + "/api/texte":
            return self.json(200, self.site.state())
        if path.startswith(BASE + "/ansicht/"):
            return self.view(unquote(path[len(BASE + "/ansicht/"):]) or "index.html")
        raise Problem(404, "Nicht gefunden.")

    def view(self, name):
        """Vorschau mit ungespeicherten Texten, Bilder und Schriften aus der Quelle."""
        frame = [("Content-Security-Policy", "frame-ancestors 'self'")]
        if name in LANGS.values():
            lang = PAGES[name]
            with self.site.lock:
                changes = self.drafts.get(self.token()) or self.site.load()["changes"]
                body = self.site.html(name, changes[lang]).encode()
            return self.send(200, body, "text/html; charset=utf-8", frame)
        root = self.site.source.resolve()
        f = (root / name).resolve()
        if not f.is_relative_to(root) or any(p.startswith(".") for p in f.relative_to(root).parts) or not f.is_file():
            raise Problem(404, "Nicht gefunden.")
        self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream", frame)

    def post(self, path):
        # Eigener Header plus SameSite-Cookie: fremde Seiten können nichts auslösen.
        n = int(self.headers.get("Content-Length") or 0)
        if self.headers.get("X-Panel") != "1" or not 0 <= n <= MAX_BODY:
            self.close_connection = True
            raise Problem(400, "Ungültige Anfrage.")
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise Problem(400, "Ungültige Anfrage.")
        if path in (BASE + "/api/anmelden", BASE + "/api/einrichten"):
            pw = str(data.get("password", ""))[:200]
            t = self.auth.login(self.ip(), pw) if path.endswith("anmelden") else self.auth.setup(self.ip(), str(data.get("code", "")), pw)
            return self.json(200, {"ok": True}, [("Set-Cookie", self.cookie(t, SESSION_SECONDS))])
        self.need_login()
        if path == BASE + "/api/abmelden":
            self.auth.sessions.pop(self.token(), None)
            self.drafts.pop(self.token(), None)
            return self.json(200, {"ok": True}, [("Set-Cookie", self.cookie("", 0))])
        if path == BASE + "/api/vorschau":
            with self.site.lock:
                self.drafts[self.token()] = self.site.merged(self.site.load(), data.get("changes"))
            for t in [t for t in self.drafts if not self.auth.valid(t)]:
                self.drafts.pop(t, None)
            return self.json(200, {"ok": True})
        if path == BASE + "/api/speichern":
            self.site.save(data.get("rev"), data.get("changes"))
        elif path == BASE + "/api/zurueck":
            self.site.undo(data.get("rev"))
        else:
            raise Problem(404, "Nicht gefunden.")
        self.drafts.pop(self.token(), None)
        self.json(200, self.site.state())

    @staticmethod
    def cookie(value, age):
        return f"__Secure-panel={value}; Path={BASE}; Max-Age={age}; HttpOnly; Secure; SameSite=Strict"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("befehl", choices=["start", "code"])
    ap.add_argument("--quelle", default="/srv/proudaging")
    ap.add_argument("--daten", default="/var/lib/proudaging-panel")
    ap.add_argument("--port", type=int, default=8787)
    a = ap.parse_args()
    if a.befehl == "code":
        print(new_code(a.daten))
        return
    Handler.site, Handler.auth = Site(a.quelle, a.daten), Auth(a.daten)
    Handler.site.build()
    threading.Thread(target=Handler.site.watch, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
