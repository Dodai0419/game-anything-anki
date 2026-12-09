"""Benchmark: genanki vs game_anything_anki.write_apkg on the same notes and timestamp.

  python bench.py [folder genanki is importable from, e.g. made by: pip install --target X genanki]

Rows: min-median of 5 runs. "Cold" runs a fresh Python process (imports included) that writes the
90-card Game-Anything package; "warm" writes a 2,000-note deck in-process. An A/A check runs first;
the script exits 3 with NOISY MACHINE when two identical batches differ by more than 15%.
"""
import copy
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import game_anything_anki as gaa  # noqa: E402

RUNS, TS = 5, 1765270000.0
COLD = r'''
import json, sys, copy
sys.path[:0] = [{root!r}, {lib!r}]
import game_anything_anki as gaa
games = json.loads(open({data!r}, encoding="utf-8").read())
decks = gaa.build_decks(games)
if {use_genanki}:
    import genanki, warnings
    warnings.simplefilter("ignore")
    m = gaa.RULE_MODEL
    model = genanki.Model(m["id"], m["name"], fields=copy.deepcopy(m["fields"]), templates=copy.deepcopy(m["templates"]), css=m["css"])
    out = []
    for d in decks:
        deck = genanki.Deck(d["id"], d["name"], description=d["desc"])
        for n in d["notes"]:
            deck.add_note(genanki.Note(model=model, fields=n["fields"], tags=n["tags"], guid=n["guid"]))
        out.append(deck)
    genanki.Package(out).write_to_file({out!r}, timestamp={ts})
else:
    gaa.write_apkg({out!r}, decks, timestamp={ts})
'''


def times(fn, runs=RUNS):
    out = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        out.append(time.perf_counter() - t)
    return out


def fmt(ts):
    return f"{min(ts) * 1000:,.0f}-{statistics.median(ts) * 1000:,.0f} ms"


def big_notes(model):
    return [{"model": model, "fields": [f"question {i}", f"answer {i}"], "tags": ["bench"]} for i in range(2000)]


def main():
    lib = sys.argv[1] if len(sys.argv) > 1 else None
    tmp = Path(tempfile.mkdtemp())
    basic = {"id": 1607392319, "name": "Basic", "fields": [{"name": "Front"}, {"name": "Back"}],
             "templates": [{"name": "Card 1", "qfmt": "{{Front}}", "afmt": "{{FrontSide}}<hr id=answer>{{Back}}"}]}
    ours_warm = lambda: gaa.write_apkg(tmp / "o.apkg", [{"id": 1, "name": "Bench", "notes": big_notes(copy.deepcopy(basic))}], timestamp=TS)  # noqa: E731
    ours_warm()
    a, b = min(times(ours_warm)), min(times(ours_warm))
    spread = abs(a - b) / min(a, b)
    print(f"A/A check (write_apkg, 2,000 notes, min of {RUNS} twice): {a * 1000:.0f} vs {b * 1000:.0f} ms, spread {spread:.0%}")
    if spread > 0.15:
        print("NOISY MACHINE: re-run later")
        sys.exit(3)

    def cold(use):
        code = COLD.format(root=str(ROOT), lib=lib or "", data=str(ROOT / "data" / "games.json"), use_genanki=use,
                           out=str(tmp / ("g.apkg" if use else "o.apkg")), ts=TS)
        return lambda: subprocess.run([sys.executable, "-c", code], check=True)

    print(f"\n| (min-median of {RUNS} runs) | genanki 0.13.1 | game_anything_anki.py | |")
    print("|---|---|---|---|")
    ours = times(cold(False))
    if lib:
        import warnings
        warnings.simplefilter("ignore")
        sys.path.insert(0, lib)
        import genanki
        theirs = times(cold(True))
        print(f"| cold: new process, import, write 90-card package | {fmt(theirs)} | {fmt(ours)} | {min(theirs) / min(ours):.1f}x |")
        m = genanki.Model(basic["id"], basic["name"], fields=copy.deepcopy(basic["fields"]), templates=copy.deepcopy(basic["templates"]))

        def theirs_warm():
            d = genanki.Deck(1, "Bench")
            for n in big_notes(None):
                d.add_note(genanki.Note(model=m, fields=n["fields"], tags=n["tags"]))
            genanki.Package(d).write_to_file(str(tmp / "g.apkg"), timestamp=TS)
        theirs_warm()
        tw, ow = times(theirs_warm), times(ours_warm)
        print(f"| warm: write a 2,000-note deck in-process | {fmt(tw)} | {fmt(ow)} | {min(tw) / min(ow):.1f}x |")
        loc = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in (Path(lib) / "genanki").glob("*.py"))
        print(f"| lines (package writer; both include the same 178 lines of SQL) | {loc} (+ chevron, pyyaml) | {writer_loc()} | |")
    else:
        print(f"| cold: new process, import, write 90-card package | not measured (no genanki path) | {fmt(ours)} | |")
    print("| runtime dependencies | chevron, frozendict, cached-property, pyyaml | none (stdlib) | |")
    print(f"\npython {sys.version.split()[0]}")


def writer_loc():
    src = (ROOT / "game_anything_anki.py").read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(src) if ln.startswith("# ---- genanki port"))
    end = next(i for i, ln in enumerate(src) if ln.startswith("# ---- Game-Anything"))
    sql = sum(len((ROOT / f).read_text(encoding="utf-8").splitlines()) for f in ("anki_schema.sql", "anki_col.sql"))
    return f"{end - start} + {sql} SQL"


if __name__ == "__main__":
    main()
