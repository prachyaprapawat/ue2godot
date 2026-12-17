# ue2godot

![A small village scene in Godot, built from models that were converted from Unreal](docs/scene.jpg)

*Rendered in Godot 4. Every house, tree, rock and plant here was converted from Unreal with this tool; the ground, sky and light were added in Godot. It is not perfect: the birches only got a `warn`, because their leaves were orange and yellow in Unreal.*

[![tests](https://github.com/prachyaprapawat/ue2godot/actions/workflows/tests.yml/badge.svg)](https://github.com/prachyaprapawat/ue2godot/actions/workflows/tests.yml) [![licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

**Export Unreal Engine static meshes to `.glb` for Godot 4, then see which ones really survived.**

Each converted mesh is photographed in Unreal and in Godot from the same four angles. The tool compares the pictures, scores every mesh as `pass`, `warn` or `fail`, and writes a report with the pictures side by side. Meshes that could not be converted or compared are listed too, with the reason.

```
python ue2godot.py --content /Game/MyPack --limit 10
```

![Four models, in Unreal above and in Godot below: two whole houses, a cliff and mushrooms. They look nearly the same and all got pass](docs/compare-good.jpg)

*These are the real pictures the tool compares: plain colour, no lighting.*

> **Early version (0.1).** It already saves me a lot of checking, but it has known problems and they are all listed here. Please read [what works and what does not](#what-works-and-what-does-not) first.

**Contents:** [The problem](#the-problem) · [How it works](#how-it-works) · [What works](#what-works-and-what-does-not) · [Our own test](#our-own-test) · [Try it](#try-it) · [Plans](#plans) · [Help](#help-and-bug-reports) · [ภาษาไทย](#ภาษาไทย)

## The problem

I make games in Godot, but many of the models I own were made for Unreal, more than a thousand of them. Moving them over did not go well:

| What went wrong | What causes it | What this tool does |
|---|---|---|
| **The export says it worked, but the model is broken.** You find out later, inside your game | The exporter cannot know how the result looks in another engine | Takes pictures in both engines and scores the difference |
| **Leaves turn into blurry blobs** | Baking on the lightmap UVs smears the cut-out mask | Detects cut-out materials and bakes them in a mode that keeps the mask sharp |
| **Rocks and cliffs get the wrong colours** | Layered and world-aligned materials depend on the real mesh | Detects solid materials and bakes them on the mesh itself |
| **Black patches on wood and stone** | The baked occlusion map has nearly black areas | Removes that map, unless you ask to keep it |
| **Checking by hand takes forever** | Hundreds of models per pack, opened one by one | Converts a whole folder and sorts the report by result |
| **Unreal sometimes hangs after the export** | It finishes its work but never closes | Notices this and closes the Unreal it started |

So I started building a tool for myself. The biggest lesson was this: **a file that opens is not the same as a model that looks right.** Choosing better settings helped, but having something that says "this one broke" helped more.

I thought other people probably have the same problem, so I cleaned it up and put it here. If it sounds useful, please take it and try it. I would be happy to hear how it goes, including when it breaks.

## How it works

```mermaid
flowchart LR
    A[Unreal content folder] --> B[Look at each material]
    B -->|cut-out, like leaves| C[Simple bake, 4096 px]
    B -->|solid, like rock or wood| D[Bake on the real mesh, 2048 px]
    B -->|see-through| E[Skip and say why]
    C --> F[.glb by Epic's exporter]
    D --> F
    F --> G[4 pictures in Unreal]
    F --> H[4 pictures in Godot]
    G --> I[Compare colour and shape]
    H --> I
    I --> J[Report: pass, warn, fail]
    J -->|pass and warn| K[Your Godot project]
```

The export itself is done by **Epic's own glTF exporter**, which is good at its job. This tool chooses its settings per mesh, cleans up the result and checks it. The pictures show plain base colour without any lighting, so the comparison is about the model and not about how each engine lights it.

## What works and what does not

| Type of model | Expect | Why |
|---|---|---|
| Solid props: houses, walls, crates, tools | Good | Plain materials bake cleanly |
| Rocks and cliffs with layered materials | Often good | Baked on the real mesh; bad lightmap UVs can still break them |
| Leaves, grass, bushes | Mixed | The cut-out shape usually survives, but colour variation can be lost |
| Tree trunks with moss or snow layers | Often wrong | The layer mask can bake at full strength |
| Very large models | Can be blurry | One baked texture has to cover everything |
| Water, glass and other see-through materials | **Skipped** | The tool looks at the blend mode. If any material on the mesh is translucent, additive or similar, the whole mesh is skipped and listed as `unsupported`. Our test packs had none, so this part has not been tried on real models yet |
| Wind, scrolling textures, anything animated in the material | **Lost** | This tool does not convert it; you get one frozen moment |

Other things we know about:

- **Files are big.** Meshes do not share textures, every file carries its own: about 30 to 40 MB on average in our test of single parts, and **200 to 530 MB for a whole house** made of many materials. This is the next big thing to fix after trees. Until then, use `--size-opaque` and `--size-masked` to shrink them.
- **Baked occlusion is removed by default.** In our tests it left black patches on wood and stone. `--keep-ao` keeps it.
- **Very small meshes are hard to score.** A flower a few pixels wide can get `fail` for its shape although it looks fine. Look at the picture before you throw it away.
- **Black in Unreal too?** Some meshes are black on their own because their colour comes from the level. If such a mesh would pass, it gets a `warn` with that reason instead.

**Not converted at all:** skeletal meshes and animations, levels, Blueprints, particles, landscapes, sounds, collision shapes and lights.

The check compares **base colour and shape only**. Roughness, metal and normal maps are left to Epic's exporter and are not scored, so a `pass` does not promise that the model looks identical under your lights.

### Our own test

Randomly picked meshes from two stylised asset packs, with the default settings (Unreal 5.8, Godot 4.7.2):

| Set | Meshes | `pass` | `warn` | `fail` |
|---|---|---|---|---|
| Mostly village parts: walls, roofs, furniture, fences, bridges | 30 | 26 | 4 | 0 |
| Nature: trees, grass, flowers | 24 | 8 | 7 | 9 |

![Four trees, in Unreal above and in Godot below. Two brown trunks turned green, and two orange and yellow trees became one flat yellow](docs/compare-trees.jpg)

In short: **buildings and props go well, trees are the weak spot.** Seven of the nine fails are elm and oak trees whose brown trunks turned green. The other two are tiny flowers that look right but are only a few pixels wide in the picture. The birches got a `warn` because their orange-to-yellow leaves became one flat yellow.

I also converted seven whole houses from the village set. All seven got `pass`, but the files are very big (207 to 526 MB each).

Two packs is a small test. Yours may do better or worse, so try a few meshes first.

## What you need

- Windows (the only system it was tested on)
- Unreal Engine 5 (tested with 5.8 only) with the plugins **Python Editor Script Plugin** and **glTF Exporter** enabled in your project
- Godot 4 (tested with 4.7.2 only)
- Python 3.9 or newer
- A working graphics card driver, and free disk space for the models and pictures

## Try it

```
python -m pip install -r requirements.txt
```

Copy `config.example.json` to `config.json` and fill in your own paths (with `/`, not `\`). A `work_dir` without spaces is the safest. Close the Unreal editor, then start with a few meshes:

```
python ue2godot.py --content /Game/MyPack --limit 10
```

Open the `report.html` it names at the end. If you like what you see, convert the whole folder and copy the good ones into your game:

```
python ue2godot.py --content /Game/MyPack --to C:/my_godot_game
```

Only `pass` and `warn` meshes are copied, into a folder called `ue2godot` inside your Godot project. Files that are already there are left alone unless you add `--overwrite`.

| Option | What it does |
|---|---|
| `--limit 10` | Convert only 10 meshes, picked at random |
| `--match "rock\|cliff"` | Only meshes whose path matches |
| `--keep pass` | Copy only the ones that passed |
| `--overwrite` | Let `--to` replace files that are already there |
| `--keep-ao` | Keep the baked occlusion texture |
| `--no-compare` | Export only, no pictures and no scores. With `--to`, everything that exported is copied unchecked |
| `--size-opaque 1024` | Smaller textures (default 2048; leaves use `--size-masked`, default 4096) |

In Git Bash, put `MSYS_NO_PATHCONV=1` in front, or `/Game/...` gets turned into a Windows path. PowerShell and Command Prompt are fine.

The tool never saves your Unreal assets or levels. Unreal itself may still write its usual cache folders. If Unreal or Godot hangs or takes longer than `--timeout`, the tool force-closes the one it started, never one you opened yourself.

## How the score works

| | Colour difference (average) | Worst spot | Same shape |
|---|---|---|---|
| `pass` | 5 or less | 10 or less | 95% or more |
| `warn` | 10 or less | 25 or less | 90% or more |
| `fail` | anything worse | | |

Colour difference is CIEDE2000, where about 2 is hard to notice. "Worst spot" is the worst small block of the picture (32 x 32 pixels), not a single pixel. The worst of the four angles decides, and a mesh that could not be compared from all four never gets a `pass`.

## Plans

**The goal:** point the tool at an asset pack, come back later, and find a folder of Godot models you can trust, plus a short list of the few that still need a human.

| Version | Theme | Done when | Status |
|---|---|---|---|
| **0.1** | Know what broke | Every mesh gets a score and a reason | ✅ Released |
| **0.2** | Trees you can use | No tree in our test fails because of its trunk | 🔨 Next |
| **0.3** | A whole pack in one go | 500 meshes can be stopped and continued, single parts under 10 MB and houses under 50 MB | 📋 Planned |
| **0.4** | Ready for a game | A house with glass windows works in a level, with collision | 📋 Planned |
| **0.5** | Works on your computer too | Several Unreal and Godot versions really tested | 📋 Planned |
| **1.0** | The whole scene | Models stand where they stood in the Unreal level | 💭 Idea |

For each version, the **[roadmap](ROADMAP.md)** explains the problem, what I already found out and how I plan to fix it. There are no dates, because I build this next to my own game. If something here matters to you, say so in an issue. It really does change the order.

## Please check the licence of your models

This repository contains no models, only small pictures of test results. The models in the pictures belong to the artists who made them. Being able to convert a model does not mean you are allowed to use it outside Unreal. Some asset licences only allow use in Unreal Engine, so please read the licence of each pack first.

## Help and bug reports

Open an issue with your Unreal and Godot versions, what kind of material it was, and what went wrong.

**Look before you post.** Everything runs on your own computer and nothing is uploaded, but the files it makes can contain private things:

- `config.json`, the `.json` files and the logs can hold your Windows user name, folder names, project name and model names.
- The output folder holds converted models and pictures of them. If you bought those models, you are probably not allowed to share them.

So please do not upload the whole output folder, and clean up anything you paste.

To run the tests (no Unreal or Godot needed): `python -m unittest discover tests`

Want to help with code? See [CONTRIBUTING.md](CONTRIBUTING.md).

## Coming from Unity?

This tool does not read Unity projects. Have a look at [Unidot Importer](https://github.com/V-Sekai/unidot_importer), which does.

## Licence

[MIT](LICENSE). Built with help from AI coding assistants, and tested on real Unreal and Godot projects. Not affiliated with Epic Games or the Godot project. Unreal Engine is a trademark of Epic Games.

---

## ภาษาไทย

เครื่องมือแปลงโมเดล (Static Mesh) จาก Unreal เป็น `.glb` ไป Godot 4 แล้ว**ถ่ายภาพเทียบให้ดูทีละชิ้น** ว่าชิ้นไหนออกมาใกล้เคียง ชิ้นไหนเพี้ยน ชิ้นที่แปลงหรือเทียบไม่ได้ก็จะบอกเหตุผลไว้

### ทำไมถึงทำตัวนี้ขึ้นมา

ผมทำเกมใน Godot แต่โมเดลที่มีอยู่หลายชุดทำมาสำหรับ Unreal พอต้องแปลงจาก Unreal ไป Godot แล้วมันแปลงไม่ค่อยได้ บางชิ้นออกมาดำ ใบไม้เสียทรง หินสีเพี้ยน แถมไม่มีอะไรบอกเลยว่าพัง ต้องเปิดดูเองทีละชิ้น

ผมเลยลองทำตัวนี้ขึ้นมาใช้เอง มันเลือกวิธีแปลงให้ตามชนิดของวัสดุ แล้วเทียบภาพจาก Unreal กับ Godot ให้ด้วย คิดว่าน่าจะมีคนเจอปัญหาเดียวกันอยู่ไม่น้อย ก็เลยพัฒนาต่อแล้วเอามาแบ่งกันครับ ใครสนใจหยิบไปลองใช้ได้เลย ใช้แล้วเป็นยังไง หรือพังตรงไหน มาเล่าให้ฟังได้ครับ

### แปลงอะไรได้ดี อะไรยังไม่ดี

- **ได้ดี:** ของทึบธรรมดา เช่น บ้าน กำแพง ลัง เครื่องมือ
- **ส่วนใหญ่ได้:** หินและหน้าผา
- **ได้บ้างไม่ได้บ้าง:** ใบไม้ หญ้า พุ่มไม้ (ส่วนใหญ่ทรงยังอยู่ แต่สีที่ไล่เฉดอาจหาย)
- **มักเพี้ยน:** ลำต้นไม้ที่มีชั้นมอสหรือหิมะ และโมเดลชิ้นใหญ่มากที่ภาพอาจเบลอ
- **ไฟล์ค่อนข้างใหญ่:** แต่ละชิ้นมีภาพผิวของตัวเอง ชิ้นส่วนเดี่ยวเฉลี่ยราว 30-40 MB แต่บ้านทั้งหลังที่มีหลายวัสดุใหญ่ถึง 200-530 MB ตอนนี้ลดได้ด้วย `--size-opaque` และ `--size-masked`
- **ชิ้นจิ๋วมาก** เช่น ดอกไม้เล็กๆ อาจขึ้นว่าพังทั้งที่ดูดี ดูภาพประกอบก่อนทิ้งนะครับ
- **ข้ามให้เลย:** น้ำ กระจก และของโปร่งใส ถ้ามีวัสดุแบบนี้แม้ส่วนเดียวก็ข้ามทั้งชิ้น (ส่วนนี้ยังไม่ได้ลองกับโมเดลจริง)
- **ยังไม่รองรับ:** ตัวละครมีกระดูก แอนิเมชัน ฉากทั้งฉาก Blueprint เอฟเฟกต์ และเสียง

**ผลที่ลองเอง:** ชุดหมู่บ้าน 30 ชิ้น ผ่าน 26 พอใช้ 4 พัง 0 ส่วนชุดธรรมชาติ 24 ชิ้น ผ่าน 8 พอใช้ 7 พัง 9 ที่พังส่วนใหญ่คือต้นเอล์มกับต้นโอ๊กที่ลำต้นสีน้ำตาลกลายเป็นสีเขียว ลองบ้านทั้งหลังเพิ่มอีก 7 หลัง ผ่านทั้งหมด แต่ไฟล์ใหญ่มาก

ตอนนี้เป็นรุ่นทดลอง ทดสอบบน Windows, Unreal 5.8 และ Godot 4.7.2 เท่านั้น แนะนำให้ลอง `--limit 10` ก่อน และอย่าลืมดูใบอนุญาตของโมเดลด้วยว่าให้ใช้นอก Unreal ได้ไหมครับ

### ก่อนโพสต์หรือแจ้งปัญหา

โปรแกรมทำงานบนเครื่องของคุณทั้งหมด ไม่ได้อัปโหลดอะไร แต่ไฟล์ที่มันสร้างอาจมีข้อมูลส่วนตัวติดอยู่

- `config.json` ไฟล์ `.json` อื่นๆ และไฟล์ log อาจมีชื่อผู้ใช้ Windows ชื่อโฟลเดอร์ และชื่อโปรเจกต์
- โฟลเดอร์ผลลัพธ์มีตัวโมเดลและภาพของโมเดล ถ้าเป็นของที่ซื้อมา ส่วนใหญ่แจกต่อไม่ได้

**อย่าอัปโหลดทั้งโฟลเดอร์ผลลัพธ์** และลบข้อมูลส่วนตัวออกก่อนโพสต์นะครับ

ถ้าใช้ `--to` ไฟล์ที่มีอยู่แล้วในเกมจะไม่ถูกเขียนทับ นอกจากใส่ `--overwrite` เอง

### แผนพัฒนาต่อ

**เป้าหมาย:** ชี้ไปที่ชุดโมเดลของ Unreal แล้วได้โมเดลที่ใช้ใน Godot ได้จริงกลับมาทั้งโฟลเดอร์ เหลือแค่ไม่กี่ชิ้นที่ต้องดูเอง

| รุ่น | เรื่องหลัก | ถือว่าเสร็จเมื่อ | สถานะ |
|---|---|---|---|
| **0.1** | รู้ว่าชิ้นไหนพัง | ทุกชิ้นมีคะแนนและเหตุผล | ✅ ออกแล้ว |
| **0.2** | ต้นไม้ใช้ได้จริง | ไม่มีต้นไหนในชุดทดสอบพังเพราะลำต้น | 🔨 กำลังจะทำ |
| **0.3** | แปลงทั้งชุดรวดเดียว | หยุดกลางทางแล้วทำต่อได้ที่ 500 ชิ้น ชิ้นเดี่ยวเฉลี่ยไม่เกิน 10 MB บ้านไม่เกิน 50 MB | 📋 วางแผนไว้ |
| **0.4** | พร้อมใช้ในเกม | บ้านที่มีกระจกมองทะลุได้ และเดินชนกำแพงได้ | 📋 วางแผนไว้ |
| **0.5** | ใช้ได้กับเครื่องคนอื่น | ทดสอบจริงกับ Unreal และ Godot หลายรุ่น | 📋 วางแผนไว้ |
| **1.0** | ยกมาทั้งฉาก | โมเดลวางอยู่ตำแหน่งเดิมเหมือนใน Unreal | 💭 ไอเดีย |

รายละเอียดว่าแต่ละรุ่นแก้ปัญหาอะไรและจะแก้ยังไง อยู่ใน [ROADMAP.md](ROADMAP.md) (ภาษาอังกฤษ) อยากได้อันไหนก่อน เปิด issue มาบอกได้เลยครับ พิมพ์ไทยได้
