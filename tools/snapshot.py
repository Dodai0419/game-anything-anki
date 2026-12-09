"""Refresh data/games.json from a Game-Anything checkout: python tools/snapshot.py <checkout>"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from game_anything_anki import read_checkout  # noqa: E402

KEEP = ("id", "kind", "misconception", "statement", "objective", "boundaryNote", "source", "sourceTitle", "sourceId", "section")
games = [{**{k: g[k] for k in ("id", "title", "goal")}, "rules": [{k: r[k] for k in KEEP if k in r} for r in g["rules"]]}
         for g in read_checkout(Path(sys.argv[1]))]
out = Path(__file__).resolve().parents[1] / "data" / "games.json"
out.write_text(json.dumps(games, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(games), "games,", sum(len(g["rules"]) for g in games), "rules ->", out)
