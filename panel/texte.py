"""Findet die bearbeitbaren Texte einer HTML-Seite und setzt geänderte Texte ein.

Die Seite selbst bleibt unangetastet: Es werden nur Textstücke ausgetauscht, nie
Tags, Skripte oder Styles. Ein Text wird über seinen Originalwortlaut im Absatz
wiedererkannt (nicht über die Zeilennummer). Deshalb überstehen Änderungen auch
einen Umbau des Layouts, solange der Originalabsatz gleich bleibt.
"""
import hashlib
import html
import re

TOKEN = re.compile(
    r"<!--.*?-->"
    r"|<(?P<raw>script|style|svg|textarea)\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>.*?</(?P=raw)\s*>"
    r"|</?[a-zA-Z](?:[^>\"']|\"[^\"]*\"|'[^']*')*>"
    r"|<![^>]*>",
    re.S | re.I,
)
ATTR = re.compile(r"([\w:-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
VOID = set("area base br col embed hr img input link meta source track wbr".split())
BLOCK = set("p li h1 h2 h3 h4 h5 h6 tr summary blockquote a button div title figcaption".split())
SKIP_TAGS = {"nav", "select", "option", "head", "noscript"}
SKIP_IDS = {"w-patient"}  # Demo des Patientenbereichs, erfundene Beispieldaten
SPACES = re.compile(r"[ \t\r\n]+")
HAS_TEXT = re.compile(r"[^\W_]")
META = re.compile(r'(<meta\s+name="description"\s+content=")([^"]*)(")', re.I)


class El:
    __slots__ = ("tag", "attrs", "parts")

    def __init__(self, tag, attrs):
        self.tag, self.attrs, self.parts = tag, attrs, []

    def cls(self):
        return self.attrs.get("class", "").split()


def _attrs(tag):
    return {m[1].lower(): html.unescape(m[2] if m[2] is not None else m[3] or "") for m in ATTR.finditer(tag)}


def _skipped(stack):
    for e in stack:
        if e.tag in SKIP_TAGS and not (e.tag == "nav" and "themes" in e.cls()):
            return True
        if e.attrs.get("id") in SKIP_IDS or "skip" in e.cls() or "arr" in e.cls() or "dclose" in e.cls():
            return True
        # Telefon und E-Mail hängen am Link dahinter und werden hier nicht geändert.
        if e.tag == "a" and re.match(r"(tel|mailto):", e.attrs.get("href", "")):
            return True
    return False


def _section(stack):
    for e in stack:
        if e.tag == "dialog":
            return e.attrs.get("id", "fenster")
        if "tab-panel" in e.cls():
            return e.attrs.get("id", "start")
    for e in stack:
        if e.tag in ("header", "footer"):
            return e.tag
    return "sonstiges"


def _kind(stack, block):
    tags = [e.tag for e in stack]
    if block.tag == "title":
        return "titel"
    if block.tag == "summary":
        return "frage"
    if "details" in tags:
        return "antwort"
    if block.tag == "tr":
        return "zeit"
    if "prices" in {c for e in stack for c in e.cls()}:
        return "preis"
    if block.tag in ("h1", "h2", "h3", "h4"):
        return "ueberschrift"
    if block.tag == "button" or "btn" in block.cls():
        return "knopf"
    if block.tag == "a":
        return "link"
    if block.tag == "li":
        return "punkt"
    return "text"


def parse(src):
    """Zerlegt die Seite in Stücke. Ein Stück ist ein str oder ein Text-dict."""
    pieces, stack, pos = [], [], 0

    def text(raw):
        core = raw.strip()  # entfernt auch \xa0, aber nicht &#160;
        in_title = bool(stack) and stack[-1].tag == "title"
        if not core or not HAS_TEXT.search(html.unescape(core)) or re.fullmatch(r"\d\d?", core) or (not in_title and _skipped(stack)):
            pieces.append(raw)
            return
        block = next((e for e in reversed(stack) if e.tag in BLOCK), None)
        if block is None:
            pieces.append(raw)
            return
        i = raw.index(core)
        node = {
            "text": SPACES.sub(" ", html.unescape(core)),
            "raw": core,
            "section": "google" if in_title else _section(stack),
            "kind": _kind(stack, block),
            "block": block,
            "n": len(block.parts),
        }
        block.parts.append(node["text"])
        pieces.extend([raw[:i], node, raw[i + len(core):]])

    for m in TOKEN.finditer(src):
        text(src[pos:m.start()])
        pos, tok = m.end(), m[0]
        desc = META.fullmatch(tok) or META.match(tok)
        if desc:
            el = El("meta", {})
            node = {"text": html.unescape(desc[2]), "raw": desc[2], "section": "google", "kind": "beschreibung", "block": el, "n": 0}
            el.parts.append(node["text"])
            pieces.extend([desc[1], node, tok[desc.end(2):]])
            continue
        pieces.append(tok)
        if m["raw"] or tok.startswith("<!"):
            continue
        name = re.match(r"</?([a-zA-Z][\w-]*)", tok)[1].lower()
        if tok.startswith("</"):
            if any(e.tag == name for e in stack):
                while stack.pop().tag != name:
                    pass
        elif name not in VOID and not tok.endswith("/>"):
            stack.append(El(name, _attrs(tok)))
    text(src[pos:])

    for p in pieces:
        if isinstance(p, dict):
            b = p.pop("block")
            key = "\x1f".join(b.parts) + "\x1e" + str(p.pop("n"))
            p["id"] = hashlib.sha256(key.encode()).hexdigest()[:16]
            p["group"] = hashlib.sha256("\x1f".join(b.parts).encode()).hexdigest()[:16]
    return pieces


def fields(pieces):
    """Bearbeitbare Texte, gleiche Absätze nur einmal (mit Anzahl)."""
    out = {}
    for p in pieces:
        if isinstance(p, dict):
            if p["id"] in out:
                out[p["id"]]["count"] += 1
            else:
                out[p["id"]] = {k: p[k] for k in ("id", "group", "section", "kind", "text")} | {"count": 1}
    return list(out.values())


def render(pieces, changes):
    """Setzt geänderte Texte ein. Neuer Text ist immer reiner Text, nie HTML."""
    return "".join(
        p if isinstance(p, str) else html.escape(changes[p["id"]]) if p["id"] in changes else p["raw"] for p in pieces
    )
