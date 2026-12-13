# Data

- `councils/<council-id>.yaml`: one file per council (blueprint section 3.4).
- `spaces/<council-id>/<slug>.yaml`: one file per space (blueprint section 3.2).

There is no real data yet. Every value in a real file must come from a source recorded in
the same file, checked on the day it is added. Test files with invented places live in
`tests/fixtures/`, never here.

Check the files with `uv run python -m pipeline.validate`. The JSON Schema files in
`schema/json/` describe the shape of each file for editors; the validator also checks the
publication rules (blueprint sections 3.3 and 3.5).
