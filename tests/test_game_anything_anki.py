"""Tests: genanki parity replay, Game-Anything decks, CLI, README commands, NOTICE, packaging.

Normalized in the replay (upstream-parity rule): only error messages. genanki's field-count error
embeds the repr of its Model and Note objects, which do not exist here; the test compares the
exception type and the message up to the first ":" (see KNOWN-DIFFS.md). Every successful
package is compared table by table, row by row, with no field normalized.
"""
import copy
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools")]
import game_anything_anki as gaa  # noqa: E402
from cases import MODELS  # noqa: E402
from record_genanki import TS, dump, media_files  # noqa: E402

PY = [sys.executable, str(ROOT / "game_anything_anki.py")]
CASES = [json.loads(x) for x in (ROOT / "tests" / "upstream_cases.jsonl").read_text(encoding="utf-8").splitlines()]


def build_ours(case, out: Path, tmp: Path):
    models = {k: copy.deepcopy(m) for k, m in MODELS.items()}
    decks = [{"id": d["id"], "name": d["name"], "desc": d.get("desc", ""),
              "notes": [{**n, "model": models[n["model"]]} for n in d["notes"]]} for d in case["decks"]]
    gaa.write_apkg(out, decks, media=media_files(case, tmp), timestamp=case.get("timestamp", TS))


def head(msg):
    return msg.split(":")[0] if msg.startswith("ValueError: Number of fields") else msg


class UpstreamParity(unittest.TestCase):
    def test_same_package_as_genanki(self):
        self.assertGreaterEqual(len(CASES), 20)
        matched = 0
        for c in CASES:
            with self.subTest(case=c["input"]["decks"][0]["name"]), tempfile.TemporaryDirectory() as t:
                out = Path(t) / "out.apkg"
                try:
                    build_ours(c["input"], out, Path(t))
                    got, code = dump(out), 0
                except (ValueError, TypeError) as e:
                    got, code = {"error": f"{type(e).__name__}: {e}"}, 1
                self.assertEqual(code, c["exit"])
                if code:
                    self.assertEqual(head(got["error"]), head(c["output"]["error"]))
                else:
                    self.assertEqual(got, c["output"])
                matched += 1
        print(f"\nsame package as upstream genanki: {matched}/{len(CASES)} recorded cases")


class Render(unittest.TestCase):
    def test_mustache_subset(self):
        v = {"A": "x", "B": "", "C": "<b>"}
        self.assertEqual(gaa.render("{{A}}{{#B}}no{{/B}}{{^B}}yes{{/B}}{{! c }}{{C}}{{{C}}}{{Missing}}", v), "xyes&lt;b&gt;<b>")

    def test_unclosed_section_is_an_error(self):
        with self.assertRaises(ValueError):
            gaa.render("{{#A}}open", {"A": "x"})


class GameDecks(unittest.TestCase):
    def test_bundled_games_make_one_card_per_rule(self):
        games = json.loads((ROOT / "data" / "games.json").read_text(encoding="utf-8"))
        self.assertEqual(len(games), 16)
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "g.apkg"
            cards = gaa.write_apkg(out, gaa.build_decks(games), timestamp=TS)
            self.assertEqual(cards, sum(len(g["rules"]) for g in games))
            with zipfile.ZipFile(out) as z:
                (Path(t) / "c").write_bytes(z.read("collection.anki2"))
            conn = sqlite3.connect(Path(t) / "c")
            decks = json.loads(conn.execute("SELECT decks FROM col").fetchone()[0])
            self.assertIn("Game-Anything::Big-O Warehouse", {d["name"] for d in decks.values()})
            ords = dict(conn.execute("SELECT ord, count(*) FROM cards GROUP BY ord").fetchall())
            conn.close()
        myths = sum(1 for g in games for r in g["rules"] if r.get("misconception"))
        self.assertEqual(ords, {0: myths, 1: cards - myths})   # recall cards only where no misconception

    def test_guids_are_stable_per_rule(self):
        g = {"id": "sorter", "title": "Big-O Warehouse", "goal": "", "rules": [{"id": "K1", "statement": "s", "misconception": "m"}]}
        a = gaa.build_decks([g])[0]
        g["rules"][0]["statement"] = "edited"
        b = gaa.build_decks([g])[0]
        self.assertEqual(a["notes"][0]["guid"], b["notes"][0]["guid"])   # re-import updates instead of duplicating
        self.assertEqual(a["id"], b["id"])

    def test_read_checkout_layout(self):
        with tempfile.TemporaryDirectory() as t:
            g = Path(t) / "games" / "demo"
            (g / "design").mkdir(parents=True)
            (g / "game" / "i18n").mkdir(parents=True)
            (g / "ga.json").write_text(json.dumps({"id": "demo", "title": "演示"}), encoding="utf-8")
            (g / "game" / "i18n" / "en.json").write_text(json.dumps({"title": "Demo"}), encoding="utf-8")
            (g / "design" / "knowledge.json").write_text(json.dumps({"goal": "G", "rules": [{"id": "K1", "statement": "S"}]}), encoding="utf-8")
            games = gaa.read_checkout(Path(t))
        self.assertEqual(games[0]["title"], "Demo")   # English title wins over a Chinese default


class Cli(unittest.TestCase):
    def test_demo(self):
        with tempfile.TemporaryDirectory() as t:
            p = subprocess.run([*PY, "--demo", "-o", t], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("90 cards from 90 rules in 16 decks", p.stdout)
            p = subprocess.run([*PY, "--demo", "--split", "-o", t], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(len(list(Path(t).glob("*.apkg"))), 17)

    def test_bad_input_exits_2_with_one_line(self):
        for args in (["--demo", "--game", "nope"], ["--from", str(ROOT / "docs")], ["--from", "missing-folder"]):
            with self.subTest(args=args):
                p = subprocess.run([*PY, *args, "-o", tempfile.gettempdir()], capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(p.returncode, 2)
                self.assertEqual(len(p.stderr.strip().splitlines()), 1, p.stderr)
                self.assertTrue(p.stderr.startswith("error: "))


class Repo(unittest.TestCase):
    def test_readme_commands_run(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        cmds = [ln.strip() for block in re.findall(r"```bash\n(.*?)```", readme, re.S)
                for ln in block.splitlines() if ln.strip().startswith("python ") and "bench.py" not in ln
                and "--from" not in ln]  # --from needs a Game-Anything checkout
        self.assertGreaterEqual(len(cmds), 3)
        with tempfile.TemporaryDirectory() as t:
            work = Path(t) / "repo"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "decks", "__pycache__"))
            for cmd in cmds:
                with self.subTest(cmd=cmd):
                    p = subprocess.run([sys.executable, *cmd.split()[1:]], cwd=work, capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0, p.stderr)

    def test_notice_names_every_permissive_source(self):
        notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
        sources = ["HKUDS/Game-Anything", "kerrickstaley/genanki"]
        meta = ROOT / "META.json"  # present in the factory draft, not in the published repo
        if meta.exists():
            sources += [s["repo"] for s in json.loads(meta.read_text(encoding="utf-8"))["sources"]
                        if s["license"] in ("MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC")]
        for repo in sources:
            self.assertIn(repo, notice)

    def test_packaging_json_parses(self):
        for f in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", ".codex-plugin/plugin.json",
                  ".agents/plugins/marketplace.json"):
            json.loads((ROOT / f).read_text(encoding="utf-8"))
        self.assertTrue((ROOT / ".github/workflows/ci.yml").exists())


if __name__ == "__main__":
    unittest.main()
