# Known differences from upstream genanki

All 19 recorded packages match genanki 0.13.1 table by table and row by row (col, notes, cards,
revlog, graves, schema), plus the media map and zip entries. The 3 bad-input cases raise the same
exception type; one message differs:

| Input | genanki | game-anything-anki | Why |
|---|---|---|---|
| note with 1 field on a 2-field model | `ValueError: Number of fields in Model does not match number of fields in Note: Model(model_id=..., ...) has 2 fields, but Note(...) has 1 fields.` | `ValueError: Number of fields in Model does not match number of fields in Note: model has 2 fields, but note has 1 fields.` | there are no Model/Note objects to print; the test compares the text up to the first ":" |

Not ported (not used by a Game-Anything deck): genanki's built-in models and their deprecated-field
fix-up, the invalid-HTML-tag warning, YAML strings for fields and templates, and
`write_to_collection_from_addon`. Templates are rendered by a small mustache subset (variables,
`{{{x}}}`, `{{&x}}`, sections, inverted sections, comments) instead of chevron; that is enough for
genanki's required-field check on Anki's usual templates and is covered by the recorded cases.
