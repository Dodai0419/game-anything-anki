#!/usr/bin/env python3
"""Turn the rules every Game-Anything game teaches into Anki flashcards, with no dependencies.

  python game_anything_anki.py --demo -o decks          # bundled snapshot of the 16 games
  python game_anything_anki.py --from ~/Game-Anything   # read a Game-Anything checkout

Each rule in games/<id>/design/knowledge.json becomes a "myth or fact?" card: the front shows the
misconception the game was built to break, the back the rule, its limits in the game and its source.

The .apkg writer is a stdlib port of genanki (kerrickstaley/genanki, MIT): same collection
database for the same notes and timestamp, without chevron, pyyaml, frozendict or cached-property.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import itertools
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# ---- genanki port: schema and default collection row, verbatim ----
APKG_SCHEMA = (ROOT / "anki_schema.sql").read_text(encoding="utf-8")
APKG_COL = (ROOT / "anki_col.sql").read_text(encoding="utf-8")
FRONT_BACK, CLOZE = 0, 1
LATEX_PRE = ('\\documentclass[12pt]{article}\n\\special{papersize=3in,5in}\n\\usepackage[utf8]{inputenc}\n'
             '\\usepackage{amssymb,amsmath}\n\\pagestyle{empty}\n\\setlength{\\parindent}{0in}\n\\begin{document}\n')
LATEX_POST = '\\end{document}'
BASE91 = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&()*+,-./:;<=>?@[]^_`{|}~"


def guid_for(*values) -> str:
    """Anki-style base91 guid from the first 8 bytes of sha256, like genanki.guid_for."""
    n = int.from_bytes(hashlib.sha256("__".join(str(v) for v in values).encode("utf-8")).digest()[:8], "big")
    out = ""
    while n > 0:
        n, r = divmod(n, 91)
        out = BASE91[r] + out
    return out


_TAG = re.compile(r"{{(\{|&|#|\^|/|!|>)?\s*(.*?)\s*\}?}}", re.S)


def render(tmpl: str, values: dict) -> str:
    """Enough mustache for Anki templates: variables, {{{x}}}, {{&x}}, sections, inverted sections, comments.
    Unknown names (FrontSide, type:Back, cloze:Text) render empty, as in chevron."""
    out, stack, pos = [], [], 0          # stack: (name, inverted, emitting-before)
    emit = True
    for m in _TAG.finditer(tmpl):
        if emit:
            out.append(tmpl[pos:m.start()])
        pos = m.end()
        kind, name = m.group(1), m.group(2)
        if kind in ("#", "^"):
            stack.append((name, emit))
            truthy = bool(values.get(name))
            emit = emit and (truthy if kind == "#" else not truthy)
        elif kind == "/":
            if not stack or stack[-1][0] != name:
                raise ValueError(f"template has an unclosed or mismatched section: {name}")
            emit = stack.pop()[1]
        elif kind in ("!", ">"):
            continue
        elif emit:
            out.append(html.escape(str(values.get(name, ""))) if kind is None else str(values.get(name, "")))
    if stack:
        raise ValueError(f"template has an unclosed section: {stack[-1][0]}")
    if emit:
        out.append(tmpl[pos:])
    return "".join(out)


def model_req(model: dict) -> list:
    """Which fields a card template needs (genanki Model._req): blank one field at a time, then try one at a time."""
    names = [f["name"] for f in model["fields"]]
    req, s = [], "SeNtInEl"
    for ord_, t in enumerate(model["templates"]):
        need = [i for i, f in enumerate(names) if s not in render(t["qfmt"], {**{n: s for n in names}, f: ""})]
        if need:
            req.append([ord_, "all", need])
            continue
        need = [i for i, f in enumerate(names) if s in render(t["qfmt"], {**{n: "" for n in names}, f: s})]
        if not need:
            raise ValueError(f'could not compute required fields for template {t.get("name")!r}; check its "qfmt"')
        req.append([ord_, "any", need])
    return req


def model_json(model: dict, timestamp: float, deck_id: int) -> dict:
    for ord_, t in enumerate(model["templates"]):
        t["ord"] = ord_
        for k, v in (("bafmt", ""), ("bqfmt", ""), ("bfont", ""), ("bsize", 0), ("did", None)):
            t.setdefault(k, v)
    for ord_, f in enumerate(model["fields"]):
        f["ord"] = ord_
        for k, v in (("font", "Liberation Sans"), ("media", []), ("rtl", False), ("size", 20), ("sticky", False)):
            f.setdefault(k, v)
    if "_req" not in model:
        model["_req"] = model_req(model)
    return {"css": model.get("css", ""), "did": deck_id, "flds": model["fields"], "id": str(model["id"]),
            "latexPost": model.get("latex_post", LATEX_POST), "latexPre": model.get("latex_pre", LATEX_PRE),
            "latexsvg": False, "mod": int(timestamp), "name": model["name"], "req": model["_req"],
            "sortf": model.get("sortf", 0), "tags": [], "tmpls": model["templates"], "type": model.get("type", FRONT_BACK),
            "usn": -1, "vers": []}


def deck_json(deck: dict) -> dict:
    return {"collapsed": False, "conf": 1, "desc": deck.get("desc", ""), "dyn": 0, "extendNew": 0, "extendRev": 50,
            "id": deck["id"], "lrnToday": [163, 2], "mod": 1425278051, "name": deck["name"], "newToday": [163, 2],
            "revToday": [163, 0], "timeToday": [163, 23598], "usn": -1}


def note_cards(model: dict, fields: list) -> list[int]:
    if model.get("type", FRONT_BACK) == CLOZE:
        q = model["templates"][0]["qfmt"]
        names = set(re.findall(r"{{[^}]*?cloze:(?:[^}]?:)*(.+?)}}", q) + re.findall("<%cloze:(.+?)%>", q))
        ords = set()
        for name in names:
            i = next((i for i, f in enumerate(model["fields"]) if f["name"] == name), -1)
            value = fields[i] if i >= 0 else ""
            ords.update(int(m) - 1 for m in re.findall(r"{{c(\d+)::.+?}}", value, re.S) if int(m) > 0)
        return list(ords)  # genanki compares the set with {} (a dict), so a note with no cloze gets no card
    if "_req" not in model:
        model["_req"] = model_req(model)
    return [o for o, op, need in model["_req"] if (any if op == "any" else all)(fields[i] for i in need)]


def write_apkg(path, decks: list[dict], media: list = (), timestamp: float | None = None) -> int:
    """decks: [{"id", "name", "desc", "notes": [{"model", "fields", "tags", "guid", "due", "sort_field"}]}]."""
    timestamp = time.time() if timestamp is None else timestamp
    ids = itertools.count(int(timestamp * 1000))
    ncards = 0
    fd, db = tempfile.mkstemp()
    os.close(fd)
    conn = sqlite3.connect(db)
    try:
        cur = conn.cursor()
        cur.executescript(APKG_SCHEMA)
        cur.executescript(APKG_COL)
        for deck in decks:
            if not isinstance(deck.get("id"), int):
                raise TypeError(f"Deck .deck_id must be an integer, not {deck.get('id')}.")
            if not isinstance(deck.get("name"), str):
                raise TypeError(f"Deck .name must be a string, not {deck.get('name')}.")
            all_decks = json.loads(cur.execute("SELECT decks FROM col").fetchone()[0])
            all_decks.update({str(deck["id"]): deck_json(deck)})
            cur.execute("UPDATE col SET decks = ?", (json.dumps(all_decks),))
            models = json.loads(cur.execute("SELECT models from col").fetchone()[0])
            mine = deck.setdefault("_models", {})
            for n in deck["notes"]:
                mine[n["model"]["id"]] = n["model"]
            models.update({m["id"]: model_json(m, timestamp, deck["id"]) for m in mine.values()})
            cur.execute("UPDATE col SET models = ?", (json.dumps(models),))
            for n in deck["notes"]:
                m, fields, tags = n["model"], n["fields"], list(n.get("tags", []))
                if len(m["fields"]) != len(fields):
                    raise ValueError(f"Number of fields in Model does not match number of fields in Note: "
                                     f"model has {len(m['fields'])} fields, but note has {len(fields)} fields.")
                for t in tags:
                    if " " in t:
                        raise ValueError(f'Tag "{t}" contains a space; this is not allowed!')
                cur.execute("INSERT INTO notes VALUES(?,?,?,?,?,?,?,?,?,?,?);", (
                    next(ids), n.get("guid") or guid_for(*fields), m["id"], int(timestamp), -1,
                    " " + " ".join(tags) + " ", "\x1f".join(fields),
                    n.get("sort_field") or fields[m.get("sortf", 0)], 0, 0, ""))
                nid = cur.lastrowid
                for o in note_cards(m, fields):
                    ncards += 1
                    cur.execute("INSERT INTO cards VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?);",
                                (next(ids), nid, deck["id"], o, int(timestamp), -1, 0, 0, n.get("due", 0),
                                 0, 0, 0, 0, 0, 0, 0, 0, ""))
        conn.commit()
        conn.close()
        conn = None
        with zipfile.ZipFile(path, "w") as z:
            z.write(db, "collection.anki2")
            z.writestr("media", json.dumps({i: os.path.basename(p) for i, p in enumerate(media)}))
            for i, p in enumerate(media):
                z.write(p, str(i))
    finally:
        if conn is not None:
            conn.close()
        os.unlink(db)
    return ncards


# ---- Game-Anything: knowledge.json -> notes ----

_BACK = ('<div class="fact">{{Fact}}</div>{{#Limits}}<div class="limits"><b>In the game:</b> {{Limits}}</div>{{/Limits}}'
         '{{#Source}}<div class="source"><b>Source:</b> {{Source}}</div>{{/Source}}'
         '{{#Goal}}<div class="goal"><b>Play it to:</b> {{Goal}}</div>{{/Goal}}')
RULE_MODEL = {
    "id": 1765270000,
    "name": "Game-Anything rule (myth or fact)",
    "fields": [{"name": n} for n in ("Myth", "Fact", "Limits", "Source", "Game", "Rule", "Goal", "Ask")],
    "templates": [{  # made only when the rule names the misconception it breaks
        "name": "Myth or fact?",
        "qfmt": '{{#Myth}}<div class="game">{{Game}} &middot; {{Rule}}</div><div class="ask">Myth or fact?</div>'
                '<div class="myth">{{Myth}}</div>{{/Myth}}',
        "afmt": '{{FrontSide}}<hr id="answer"><div class="verdict">Myth. What the game teaches:</div>' + _BACK,
    }, {  # rules with no misconception get a recall card instead
        "name": "Recall",
        "qfmt": '{{#Ask}}<div class="game">{{Game}} &middot; {{Rule}}</div><div class="ask">{{Ask}}</div>{{/Ask}}',
        "afmt": '{{FrontSide}}<hr id="answer">' + _BACK,
    }],
    "css": ".card{font-family:Georgia,serif;font-size:19px;max-width:40em;margin:auto;text-align:left;color:#222;"
           "background:#fbf8f1}.game{font:13px sans-serif;color:#8a6d3b;text-transform:uppercase;letter-spacing:.05em}"
           ".ask{font:bold 15px sans-serif;margin:.6em 0}.myth{font-size:22px}.verdict{font:bold 15px sans-serif;"
           "color:#a33}.fact{margin:.4em 0 .8em}.limits,.source,.goal{font-size:15px;color:#555;margin:.4em 0}",
}


def stable_id(*parts) -> int:
    return int.from_bytes(hashlib.sha256("/".join(parts).encode()).digest()[:4], "big") + (1 << 30)


def read_checkout(root: Path) -> list[dict]:
    """[{id, title, goal, rules}] from a Game-Anything checkout (games/<id>/design/knowledge.json)."""
    games = []
    files = sorted((root / "games").glob("*/design/knowledge.json"))
    if not files:
        raise ValueError(f"no games/*/design/knowledge.json under {root}")
    for k in files:
        g = k.parent.parent
        ga = json.loads((g / "ga.json").read_text(encoding="utf-8"))
        en = g / "game" / "i18n" / "en.json"
        title = json.loads(en.read_text(encoding="utf-8")).get("title") if en.exists() else None
        know = json.loads(k.read_text(encoding="utf-8"))
        games.append({"id": ga["id"], "title": title or ga["title"], "goal": know.get("goal", ""),
                      "rules": know["rules"]})
    return games


def rule_fields(game: dict, r: dict) -> list[str]:
    src = r.get("sourceTitle") or r.get("source") or r.get("sourceId", "")
    if r.get("section"):
        src = f"{src} {r['section']}".strip()
    myth = r.get("misconception", "")
    ask = "" if myth else f"What rule does {game['title']} make you use here?"
    return [html.escape(x) for x in (myth, r.get("statement") or r.get("objective", ""), r.get("boundaryNote", ""),
                                     src, game["title"], r["id"], game.get("goal", ""), ask)]


def build_decks(games: list[dict]) -> list[dict]:
    decks = []
    for g in games:
        notes = [{"model": RULE_MODEL, "fields": rule_fields(g, r), "guid": guid_for("game-anything", g["id"], r["id"]),
                  "tags": ["game-anything", g["id"], r.get("kind", "rule").replace(" ", "_")]} for r in g["rules"]]
        decks.append({"id": stable_id("game-anything", g["id"]), "name": f"Game-Anything::{g['title']}",
                      "desc": html.escape(g.get("goal", "")), "notes": notes})
    return decks


def preview_html(decks: list[dict], path: Path, limit: int = 0) -> int:
    """Render cards as Anki would (front, then back with {{FrontSide}}) into one HTML page."""
    parts = []
    for d in decks:
        for n in d["notes"][:limit or None]:
            m = n["model"]
            values = {f["name"]: v for f, v in zip(m["fields"], n["fields"])}
            for o in note_cards(m, n["fields"]):
                t = m["templates"][o]
                # field values are HTML already (Anki stores HTML), so every variable is inserted unescaped
                raw = lambda tmpl: re.sub(r"{{(?![#/^!&{>])", "{{&", tmpl)  # noqa: E731
                front = render(raw(t["qfmt"]), values)
                back = render(raw(t["afmt"]), {**values, "FrontSide": front})
                parts.append(f'<section><h2>{html.escape(d["name"])} &middot; {html.escape(t["name"])}</h2>'
                             f'<div class="card front">{front}</div><div class="card">{back}</div></section>')
    css = RULE_MODEL["css"].replace(".card{", ".card{border:1px solid #ddd;border-radius:8px;padding:1em;margin:.5em 0;")
    path.write_text(f"<!doctype html><meta charset=utf-8><title>Card preview</title><style>body{{background:#eee;"
                    f"font-family:sans-serif;max-width:46em;margin:2em auto}}h2{{font-size:14px;color:#666}}{css}</style>"
                    + "".join(parts), encoding="utf-8")
    return len(parts)


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description="Turn the rules each Game-Anything game teaches into Anki flashcards.")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--demo", action="store_true", help="Use the bundled snapshot (data/games.json)")
    src.add_argument("--from", dest="checkout", type=Path, help="Path to a Game-Anything checkout")
    p.add_argument("-o", "--out", type=Path, default=Path("decks"), help="Output folder (default: decks)")
    p.add_argument("--game", action="append", help="Only these game ids (repeatable)")
    p.add_argument("--split", action="store_true", help="One .apkg per game instead of one package")
    p.add_argument("--timestamp", type=float, default=None, help="Fixed build time (seconds) for reproducible files")
    p.add_argument("--preview", type=Path, default=None, help="Also write an HTML page showing every card, front and back")
    a = p.parse_args(argv)
    games = read_checkout(a.checkout) if a.checkout else json.loads((ROOT / "data" / "games.json").read_text(encoding="utf-8"))
    if a.game:
        unknown = set(a.game) - {g["id"] for g in games}
        if unknown:
            raise ValueError(f"unknown game id(s): {', '.join(sorted(unknown))}; known: {', '.join(g['id'] for g in games)}")
        games = [g for g in games if g["id"] in a.game]
    a.out.mkdir(parents=True, exist_ok=True)
    groups = [[g] for g in games] if a.split else [games]
    for group in groups:
        decks = build_decks(group)
        path = a.out / (f"{group[0]['id']}.apkg" if a.split else "game-anything.apkg")
        cards = write_apkg(path, decks, timestamp=a.timestamp)
        print(f"{cards} cards from {sum(len(d['notes']) for d in decks)} rules in {len(decks)} decks -> {path}")
    for g in games if not a.split else []:
        print(f"  {g['title']}: {len(g['rules'])}")
    if a.preview:
        a.preview.parent.mkdir(parents=True, exist_ok=True)
        print(f"{preview_html(build_decks(games), a.preview)} cards -> {a.preview}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, OSError, KeyError, json.JSONDecodeError) as e:  # bad input: one line, exit 2
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)
