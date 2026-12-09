"""Package descriptions recorded with genanki (tools/record_genanki.py) and replayed against write_apkg."""
BASIC = {"id": 1607392319, "name": "Simple Model", "fields": [{"name": "Question"}, {"name": "Answer"}],
         "templates": [{"name": "Card 1", "qfmt": "{{Question}}", "afmt": "{{FrontSide}}<hr id=answer>{{Answer}}"}]}
REVERSED = {"id": 1485830179, "name": "Reversed", "fields": [{"name": "Front"}, {"name": "Back"}], "css": ".card{color:red}",
            "templates": [{"name": "Card 1", "qfmt": "{{Front}}", "afmt": "{{FrontSide}}<hr id=answer>{{Back}}"},
                          {"name": "Card 2", "qfmt": "{{Back}}", "afmt": "{{FrontSide}}<hr id=answer>{{Front}}"}]}
OPTIONAL = {"id": 1302002, "name": "Optional reverse", "fields": [{"name": "Front"}, {"name": "Back"}, {"name": "Add Reverse"}],
            "templates": [{"name": "Card 1", "qfmt": "{{Front}}", "afmt": "{{Back}}"},
                          {"name": "Card 2", "qfmt": "{{#Add Reverse}}{{Back}}{{/Add Reverse}}", "afmt": "{{Front}}"}]}
ANY = {"id": 99887766, "name": "Any of two", "fields": [{"name": "A"}, {"name": "B"}],
       "templates": [{"name": "Either", "qfmt": "{{#A}}{{A}}{{/A}}{{^A}}{{B}}{{/A}}", "afmt": "{{A}}{{B}}"}]}
CLOZE = {"id": 998877661, "name": "Cloze", "type": 1, "fields": [{"name": "Text"}, {"name": "Extra"}],
         "templates": [{"name": "Cloze", "qfmt": "{{cloze:Text}}", "afmt": "{{cloze:Text}}<br>{{Extra}}"}]}
FONTS = {"id": 5551, "name": "Fonts", "sortf": 1, "fields": [{"name": "Q", "font": "Arial", "size": 30}, {"name": "A", "rtl": True}],
         "templates": [{"name": "c", "qfmt": "{{! comment }}{{{Q}}}", "afmt": "{{&A}}", "bqfmt": "x"}]}
MODELS = {"basic": BASIC, "reversed": REVERSED, "optional": OPTIONAL, "any": ANY, "cloze": CLOZE, "fonts": FONTS}


def notes(model, rows, **kw):
    return [{"model": model, "fields": list(r), **kw} for r in rows]


CASES = [
    {"decks": [{"id": 2059400110, "name": "Country Capitals", "notes": notes("basic", [["Capital of Argentina", "Buenos Aires"]])}]},
    {"decks": [{"id": 1, "name": "Empty deck", "notes": []}]},
    {"decks": [{"id": 2, "name": "Two cards", "notes": notes("reversed", [["front", "back"], ["only front", ""]])}]},
    {"decks": [{"id": 3, "name": "Optional", "notes": notes("optional", [["a", "b", ""], ["c", "d", "y"]])}]},
    {"decks": [{"id": 4, "name": "Any", "notes": notes("any", [["a", ""], ["", "b"], ["", ""]])}]},
    {"decks": [{"id": 5, "name": "Cloze", "notes": notes("cloze", [["{{c1::Rome}} is in {{c2::Italy}}", ""], ["no cloze", "x"], ["{{c3::x}} {{c1::y}}", ""]])}]},
    {"decks": [{"id": 6, "name": "Tags", "notes": notes("basic", [["q", "a"]], tags=["one", "two::three"])}]},
    {"decks": [{"id": 7, "name": "Guid and due", "notes": notes("basic", [["q", "a"]], guid="customGuid", due=7)}]},
    {"decks": [{"id": 8, "name": "Sort field", "notes": notes("basic", [["q", "a"]], sort_field="zzz")}]},
    {"decks": [{"id": 9, "name": "Model sortf + fonts", "notes": notes("fonts", [["<b>Q</b>", "A"]])}]},
    {"decks": [{"id": 10, "name": "Unicode é 車 \U0001f600", "desc": "désc", "notes": notes("basic", [["¿Qué?", "車"], ["\U0001f600", "&lt;b&gt;"]])}]},
    {"decks": [{"id": 11, "name": "A::Nested::Deck", "notes": notes("basic", [["q", "a"]])}]},
    {"decks": [{"id": 12, "name": "First", "notes": notes("basic", [["1", "a"]])}, {"id": 13, "name": "Second", "notes": notes("basic", [["2", "b"]])}]},
    {"decks": [{"id": 14, "name": "Mixed models", "notes": notes("basic", [["1", "a"]]) + notes("reversed", [["2", "b"]]) + notes("cloze", [["{{c1::x}}", ""]])}]},
    {"decks": [{"id": 15, "name": "Big", "notes": notes("basic", [[f"q{i}", f"a{i}"] for i in range(1000)])}]},
    {"decks": [{"id": 16, "name": "Timestamp float", "notes": notes("basic", [["q", "a"]])}], "timestamp": 1700000000.987},
    {"decks": [{"id": 17, "name": "Media", "notes": notes("basic", [["<img src=\"a.png\">", "a"]])}], "media": [["a.png", "PNGDATA"], ["b.mp3", "MP3"]]},
    {"decks": [{"id": 18, "name": "HTML in fields", "notes": notes("basic", [["<div>x</div>", "<br>"]])}]},
    {"decks": [{"id": 19, "name": "Duplicate notes", "notes": notes("basic", [["same", "same"], ["same", "same"]])}]},
    {"decks": [{"id": 20, "name": "Wrong field count", "notes": notes("basic", [["only one"]])}]},
    {"decks": [{"id": 21, "name": "Bad tag", "notes": notes("basic", [["q", "a"]], tags=["has space"])}]},
    {"decks": [{"id": "22", "name": "String id", "notes": []}]},
]
