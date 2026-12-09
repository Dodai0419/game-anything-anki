"""Record genanki's .apkg output for tests/cases.py.

  python tools/record_genanki.py <folder where genanki is importable from, e.g. pip install --target X genanki>
Writes tests/upstream_cases.jsonl: every table of collection.anki2, the media map and the zip names.
"""
import copy
import json
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from cases import CASES, MODELS  # noqa: E402

TS = 1765270000.25


def dump(apkg: Path) -> dict:
    with zipfile.ZipFile(apkg) as z, tempfile.TemporaryDirectory() as t:
        names = z.namelist()
        media = json.loads(z.read("media"))
        files = {n: z.read(n).decode("latin-1") for n in names if n not in ("media", "collection.anki2")}
        db = Path(t) / "c.anki2"
        db.write_bytes(z.read("collection.anki2"))
        conn = sqlite3.connect(db)
        tables = {tb: [list(r) for r in conn.execute(f"SELECT * FROM {tb} ORDER BY rowid")]
                  for tb in ("col", "notes", "cards", "revlog", "graves")}
        schema = [r[0] for r in conn.execute("SELECT sql FROM sqlite_master ORDER BY name")]
        conn.close()
    return {"zip": names, "media": media, "files": files, "tables": tables, "schema": schema}


def media_files(case, tmp: Path):
    out = []
    for name, content in case.get("media", []):
        p = tmp / name
        p.write_text(content, encoding="utf-8")
        out.append(str(p))
    return out


def build_genanki(genanki, case, out: Path, tmp: Path):
    models = {k: genanki.Model(m["id"], m["name"], fields=copy.deepcopy(m["fields"]), templates=copy.deepcopy(m["templates"]),
                               css=m.get("css", ""), model_type=m.get("type", 0), sort_field_index=m.get("sortf", 0))
              for k, m in MODELS.items()}
    decks = []
    for d in case["decks"]:
        deck = genanki.Deck(d["id"], d["name"], description=d.get("desc", ""))
        for n in d["notes"]:
            deck.add_note(genanki.Note(model=models[n["model"]], fields=n["fields"], tags=n.get("tags"),
                                       guid=n.get("guid"), due=n.get("due", 0), sort_field=n.get("sort_field")))
        decks.append(deck)
    genanki.Package(decks, media_files=media_files(case, tmp)).write_to_file(str(out), timestamp=case.get("timestamp", TS))


if __name__ == "__main__":
    import warnings
    warnings.simplefilter("ignore")
    sys.path.insert(0, sys.argv[1])
    import genanki
    with open(ROOT / "tests" / "upstream_cases.jsonl", "w", encoding="utf-8") as f, tempfile.TemporaryDirectory() as t:
        for case in CASES:
            out = Path(t) / "out.apkg"
            try:
                build_genanki(genanki, case, out, Path(t))
                rec = {"input": case, "output": dump(out), "exit": 0}
            except Exception as e:  # noqa: BLE001 - record what upstream raises
                rec = {"input": case, "output": {"error": f"{type(e).__name__}: {e}"}, "exit": 1}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(ascii(case["decks"][0]["name"]), rec["exit"], rec["output"].get("error", ""))
