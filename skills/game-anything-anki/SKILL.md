---
name: game-anything-anki
description: Turns the rules each Game-Anything learning game teaches (games/*/design/knowledge.json) into an Anki .apkg deck - "myth or fact?" cards with the rule, its limits in the game and its source - and writes any Anki package with a zero-dependency port of genanki. Use when someone asks to "make Anki cards from Game-Anything", "flashcards for what I played", "review the rules of a learning game", "export to Anki", or needs an .apkg without installing genanki.
---

# game-anything-anki

Each rule a Game-Anything game is built on becomes one card. The front shows the misconception the game breaks ("Myth or fact?"); the back shows the rule, how the game simplifies it, its source and what to play. Rules with no misconception get a recall card instead. Paths are relative to the repo root; Python 3 standard library only.

## Run
```bash
python game_anything_anki.py --demo -o decks --preview decks/preview.html
```
- `--demo` uses the bundled snapshot of 16 games and 90 rules (`data/games.json`). `--from <Game-Anything checkout>` reads the live files instead.
- `--game sorter --game orbit` keeps only those games; `--split` writes one .apkg per game.
- `--preview <file.html>` renders every card, front and back, so you can check them without Anki. Open it before handing the deck over.
- `--timestamp <seconds>` makes the file byte-reproducible.

Import `decks/game-anything.apkg` in Anki (File > Import). Decks are named `Game-Anything::<game title>`. Note ids (guids) depend only on the game and rule id, so importing a newer build updates cards instead of duplicating them.

## Write your own Anki package
```text
import game_anything_anki as gaa
model = {"id": 1607392319, "name": "Basic", "fields": [{"name": "Front"}, {"name": "Back"}],
         "templates": [{"name": "Card 1", "qfmt": "{{Front}}", "afmt": "{{FrontSide}}<hr id=answer>{{Back}}"}]}
gaa.write_apkg("out.apkg", [{"id": 2059400110, "name": "Capitals", "notes": [{"model": model, "fields": ["Argentina", "Buenos Aires"]}]}])
```
Same database as genanki for the same notes and timestamp (front/back and cloze models, tags, guid, due, sort field, media files).

## Rules
- Bad input exits 2 with one line starting `error:` (unknown game id, a folder with no games/*/design/knowledge.json).
- Report the card count the CLI prints and where the .apkg is.
