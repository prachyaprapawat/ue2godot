# Roadmap

**The goal:** point the tool at an Unreal asset pack, come back later, and find a folder of Godot models you can trust, plus a short list of the few that still need a human.

Buildings and props are close to that. Trees are not. So trees come first.

| Version | Theme | What you get | Status |
|---|---|---|---|
| [0.1](#01--know-what-broke) | Know what broke | Convert a folder and see a score for every mesh | ✅ Released |
| [0.2](#02--trees-you-can-use) | Trees you can use | Brown trunks stay brown, leaves keep their colours | 🔨 Next |
| [0.3](#03--a-whole-pack-in-one-go) | A whole pack in one go | Smaller files, continue where it stopped | 📋 Planned |
| [0.4](#04--ready-for-a-game) | Ready for a game | Water, glass and collision shapes | 📋 Planned |
| [0.5](#05--works-on-your-computer-too) | Works on your computer too | More Unreal and Godot versions | 📋 Planned |
| [1.0](#10--the-whole-scene) | The whole scene | Models placed the way they were in Unreal | 💭 Idea |

There are no dates, because I build this next to my own game. Each version has a **done when** line instead, so you can check for yourself whether it is finished.

---

## 0.1 · Know what broke

✅ **Released**

- [x] Pick the bake settings from the materials of each mesh
- [x] Take the same four pictures in Unreal and in Godot and score the difference
- [x] Show the pictures side by side in a report, with a reason for every mesh that was skipped
- [x] Copy only the good ones into a Godot project

## 0.2 · Trees you can use

🔨 **Next.** Seven of the 24 nature meshes in our test failed because of their trunk. That is the biggest weakness of the tool today.

![Four trees, in Unreal above and in Godot below. Two brown trunks turned green, and two orange and yellow trees became one flat yellow](docs/compare-trees.jpg)

| Problem | What I know so far | Plan |
|---|---|---|
| **Trunks turn green** | The trunk material adds moss depending on the position in the world. The bake loses that position, so the moss covers the whole trunk | Rebuild the trunk colour from the material instead of baking it. I tried this in an older private script. It helped some trees, but not enough of them yet |
| **Leaves go flat** | The simple bake keeps the sharp leaf edges but ignores the fade from orange to yellow | Bake twice, once for the colour and once for the leaf shape, and combine the two |
| **Tiny flowers fail** | They look right, but they are only a few pixels wide, so a single pixel changes the shape score a lot | Move the camera closer for small shapes |

**Done when:** the same 24 nature meshes run again without a single `fail` caused by a trunk, and the village set does not get worse.

## 0.3 · A whole pack in one go

📋 **Planned.** Ten meshes are easy. A thousand are not.

| Problem | Plan |
|---|---|
| **Big files:** 30 to 40 MB for a single part, 200 to 530 MB for a whole house | Choose the texture size from the size of the model, and share textures between meshes that use the same material |
| **Everything is converted again every time** | Remember what was done and skip meshes that did not change |
| **A crash means starting over** | Save the progress after every mesh and continue from there |
| **A long report is hard to read** | Filter it by result and show the worst meshes first |

**Done when:** a pack of 500 meshes can be stopped half way and finished later, single parts are under 10 MB on average, and a whole house is under 50 MB, all with the default settings.

## 0.4 · Ready for a game

📋 **Planned**

| Problem | Plan |
|---|---|
| **Water and glass are skipped** | Give them a simple see-through Godot material. In my earlier trials water came out plain black, and measuring its colour from the Unreal picture fixed that for both models I tried |
| **No collision** | Bring over the simple collision shapes from Unreal |
| **Only colour and shape are checked** | Add a picture with light, so wrong normal maps and roughness show up too |

**Done when:** a house with glass windows can be dropped into a Godot level, and you can look through the windows and bump into the walls.

## 0.5 · Works on your computer too

📋 **Planned.** So far it has only been tested on one computer, with Windows, Unreal 5.8 and Godot 4.7.2.

- [ ] Unreal 5.3 to 5.7
- [ ] Older Godot 4 versions
- [ ] Folder names with Thai, Chinese and other non-English letters
- [ ] Find out what Linux and macOS need

**Done when:** the README has a table of versions, and every line in it was really tested by somebody.

**This is where you can help the most.** If you use another version, run ten meshes and tell me what happened.

## 1.0 · The whole scene

💭 **Idea.** Read where every model stands in an Unreal level and write a Godot scene with the same layout. This only makes sense once the models themselves can be trusted, so it comes last.

Characters with bones and animations may come after that.

---

## Not planned

- Turning Blueprints into GDScript
- Copying Unreal's lighting or particles

These need a different kind of tool, and I would rather do one thing well.

## Change the order

Open an [issue](https://github.com/prachyaprapawat/ue2godot/issues) and say what stops you from using the tool. Real problems from real projects go before my own ideas.
