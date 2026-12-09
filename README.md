<div align="center">

# game-anything-anki

**Turn the 90 rules taught by the 16 Game-Anything games into Anki flashcards: one command, zero dependencies.**

[Game-Anything](https://github.com/HKUDS/Game-Anything) (3,568★) builds a learning game around a list of real rules, each with its source and the misconception it breaks. [genanki](https://github.com/kerrickstaley/genanki) (2,838★) writes Anki decks. This repo turns the first into the second, so what you learned by playing sticks, with an .apkg writer that needs nothing but Python.

Works with **Claude Code** and **Codex**.

[![CI](https://github.com/Dodai0419/game-anything-anki/actions/workflows/ci.yml/badge.svg)](https://github.com/Dodai0419/game-anything-anki/actions/workflows/ci.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg) ![Status: prototype](https://img.shields.io/badge/status-prototype-orange.svg) ![Python 3, stdlib only](https://img.shields.io/badge/python-3%2C%20stdlib%20only-111.svg)

![A rule from Big-O Warehouse's knowledge.json next to the Anki card made from it](docs/before-after.png)

</div>

## Quick start
```bash
python game_anything_anki.py --demo -o decks --preview decks/preview.html
```
```text
90 cards from 90 rules in 16 decks -> decks/game-anything.apkg
  Truss Me!: 6
  Light the Town: 4
  ...
  Tomorrow's Sky: 7
90 cards -> decks/preview.html
```
Import `decks/game-anything.apkg` in Anki (File > Import). Open `decks/preview.html` to read every card without Anki. No `pip install`: Python 3 standard library only.

## The problem
- A Game-Anything game teaches by play, but nothing brings the rules back a week later. Spaced repetition does, and the games already hold the exact rules, misconceptions and sources a good card needs.
- Those rules sit in `games/*/design/knowledge.json`, one JSON file per game, in a schema only the game pipeline reads.
- genanki, the usual way to write Anki decks from code, pulls in four packages (chevron, pyyaml, frozendict, cached-property); a fresh process that imports it and writes the 90-card deck took 0.8-1.0 s here, against 0.4-0.6 s without it.

## The solution
| Idea | Fixes |
|------|-------|
| **One card per rule, "myth or fact?"** | The front is the misconception the game was built to break; the back is the rule, how the game simplifies it and its source. Rules without a misconception get a recall card |
| **Stable ids** | Note guids come from game id + rule id and deck ids from the game id, so importing a newer build updates your cards and keeps your review history |
| **genanki ported to the standard library** | `write_apkg()` writes the same collection database as genanki for the same notes and timestamp: 22/22 recorded cases. No dependencies, 1.6-1.9x faster cold start |
| **HTML preview** | `--preview` renders every card, front and back, so you can proofread a deck without Anki |

![The Big-O Warehouse K1 card, front and back](docs/card.png)
<sub>Card text drawn from the deck by `tools/card_image.py`; in Anki the same HTML is styled by the deck's CSS.</sub>

## What is in the deck
| Game | Topic | Cards |
|---|---|---|
| Big-O Warehouse | sorting and searching algorithms | 7 |
| Objection! | U.S. evidence rules (federal courts) | 10 |
| Space Courier | orbital mechanics | 7 |
| Street Band | functional harmony and cadences | 7 |
| Tomorrow's Sky | weather signs: fronts, pressure, clouds | 7 |
| Truss Me! | static equilibrium of trusses | 6 |
| What Will Bloom | Mendelian inheritance | 6 |
| 9 more games | circuits, population ecology, gliding, Chinese character structure, monetary policy, pharmacokinetics, stoichiometry, traffic signal timing, emergency triage | 40 |
| **Total** | **16 games** | **90** |

More runs:
```bash
python game_anything_anki.py --demo --game sorter --game orbit -o decks
python game_anything_anki.py --demo --split -o decks
python game_anything_anki.py --demo -o decks --timestamp 1765270000
```
`--split` writes one .apkg per game. `--timestamp` makes the file byte-reproducible.

### From a live Game-Anything checkout
```text
git clone https://github.com/HKUDS/Game-Anything
python game_anything_anki.py --from Game-Anything -o decks
```
New games and edited rules are picked up the next time you run it. The English title (`game/i18n/en.json`) is used when a game's default language is another one.

### Use the .apkg writer on its own
```text
import game_anything_anki as gaa
model = {"id": 1607392319, "name": "Basic", "fields": [{"name": "Front"}, {"name": "Back"}],
         "templates": [{"name": "Card 1", "qfmt": "{{Front}}", "afmt": "{{FrontSide}}<hr id=answer>{{Back}}"}]}
gaa.write_apkg("capitals.apkg", [{"id": 2059400110, "name": "Capitals",
                                  "notes": [{"model": model, "fields": ["Argentina", "Buenos Aires"]}]}])
```
Supports front/back and cloze models, several templates per model, tags, custom guid, due, sort field, several decks per package and media files.

## Use with Claude Code
```text
/plugin marketplace add Dodai0419/game-anything-anki
/plugin install game-anything-anki@game-anything-anki
```
Then ask: "Make Anki flashcards from the Game-Anything games and show me three cards."

## Use with Codex (ChatGPT)
Plugin route: this repo ships `.codex-plugin/plugin.json` and `.agents/plugins/marketplace.json`; add the repo as a Codex plugin source.

Skill route:
```text
git clone https://github.com/Dodai0419/game-anything-anki && cp -r game-anything-anki/skills/* ~/.codex/skills/
```
Or copy `AGENTS.md` into your project root.

## Benchmarks
Windows 11, Python 3.11, genanki 0.13.1. Min-median of 5 runs. Each range spans two bench runs at different machine load (A/A spread 5% both times); speed-ups are same-run ratios of the minimums. Command: `python bench.py <folder made by: pip install --target X genanki>`

| | genanki | game-anything-anki | |
|---|---|---|---|
| cold: new process, import, write the 90-card package | 799-1,002 ms | 412-559 ms | 1.6-1.9x faster |
| warm: write a 2,000-note deck in-process | 313-419 ms | 266-342 ms | 1.1-1.4x faster |
| same package as upstream genanki | | 22/22 recorded cases | every table, row by row |
| lines (package writer; both include the same 178 lines of SQL) | 904 (+ chevron, pyyaml) | 344 | |
| runtime dependencies | chevron, frozendict, cached-property, pyyaml | none | |

The recorded cases (`tests/upstream_cases.jsonl`, made by `tools/record_genanki.py` running genanki itself) cover reversed and optional-reverse models, an "any field" template, cloze numbering, tags, custom guid and due, sort fields, field fonts, unicode, nested deck names, two decks, mixed models, 1,000 notes, a fractional timestamp, media files, duplicate notes and three kinds of bad input. Differences are listed in [KNOWN-DIFFS.md](KNOWN-DIFFS.md).

## Inspired by
- [HKUDS/Game-Anything](https://github.com/HKUDS/Game-Anything): the games and their knowledge files (snapshot in `data/games.json`, MIT).
- [kerrickstaley/genanki](https://github.com/kerrickstaley/genanki): the .apkg format, schema and required-field logic (ported, MIT).

## Roadmap
- [ ] Chinese decks from the games' zh-CN text.
- [ ] A second card per rule from its `verification` worked example.
- [ ] Watch mode: rebuild the deck when a game's knowledge.json changes.

## License
MIT. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
