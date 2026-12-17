# Contributing

Thank you for having a look. Bug reports are as useful as code here, because every asset pack is built differently.

## Reporting a model that broke

Tell me what kind of material it was (leaves, layered rock, plain wood and so on), your Unreal and Godot versions, and the scores from the report. Please **do not upload paid models**, and check logs and JSON files for private folder names first.

## Changing the code

1. `python -m pip install -r requirements.txt`
2. Make your change. Keep it small if you can.
3. `python -m unittest discover tests` (no Unreal or Godot needed)
4. If you changed the export or the pictures, run it on a few real meshes with `--limit 10` and write the before and after numbers in the pull request.

| File | What it does |
|---|---|
| `ue2godot.py` | The command, starts everything and writes the report |
| `unreal/export_meshes.py` | Runs inside Unreal: picks the bake mode, exports, takes pictures |
| `godot/render.gd` | Runs inside Godot: takes the same pictures |
| `compare.py` | Scores the pictures |
| `glb.py` | Reads and cleans up `.glb` files |

One rule for the scores: a change may make them stricter or fairer, but not just friendlier. A broken model must never get a `pass`.
