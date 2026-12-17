# Roadmap

What I want to fix, in the order I plan to do it, and why. No dates: this is made next to a game. An issue from you can move something up.

## 0.2 Trees

The weakest spot. In our test, 7 of 24 nature meshes failed because of their trunk.

- [ ] **Green trunks.** Elm and oak trunks are brown in Unreal and green in Godot. The likely cause is a moss layer whose mask bakes at full strength. First step: export the same trunk with each bake mode and compare.
- [ ] **Flat leaves.** Leaves that fade from orange to yellow become one colour, because the simple bake ignores the variation. Idea: bake the colour with the mesh and the mask without it, then combine them.
- [ ] **Fair scores for tiny meshes.** A flower a few pixels wide fails on shape although it looks right. Idea: move the camera closer, or score small shapes with more tolerance.

## 0.3 Daily use

- [ ] **Smaller files.** Files average 30 to 40 MB with the default settings. Ideas: pick the texture size from the size of the model, and share textures between meshes that use the same material.
- [ ] **Only convert what is new.** Skip meshes that were converted before and have not changed.
- [ ] **Continue after a crash** instead of starting again.

## 0.4 More kinds of models

- [ ] **Water and glass.** Give them a simple see-through Godot material instead of skipping the whole mesh. The skipping itself still needs a test on real models.
- [ ] **Collision shapes** from Unreal.

## 0.5 More versions

- [ ] Test Unreal 5.3 to 5.7 and older Godot 4 versions. Only 5.8 and 4.7.2 are tested now.
- [ ] Test paths with non-English letters.
- [ ] Find out what is needed for Linux and macOS.

## Later

- [ ] Read where meshes are placed in an Unreal level and write a Godot scene with the same layout.
- [ ] Characters with bones and animations.

## Not planned

- Turning Blueprints into GDScript.
- Copying Unreal's lighting or particles.

These need a different kind of tool.
