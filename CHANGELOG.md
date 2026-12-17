# Changelog

## 0.1.0 (2026-12-17)

First public version.

- Exports static meshes with Epic's glTF exporter and picks the bake mode per mesh.
- Takes pictures from four angles in Unreal and Godot and scores colour and shape.
- Writes an HTML report with the pictures side by side, and a JSON file.
- Copies the good meshes into a Godot project without replacing files that are already there.
- Removes baked occlusion by default, because it left black patches.
- Known problems: green tree trunks, flat leaf colours, large files, and tiny meshes that fail although they look right. See [ROADMAP.md](ROADMAP.md).
