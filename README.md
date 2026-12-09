# CutKit

Laser-cut storage bins with finger joints, from one command. Type the inside size of the bin you need, and CutKit draws all five panels (open top), fits them on one sheet, and engraves a label on each part.

Built to make shop organization faster: measure the tool, make a bin that fits it, label it.

```
python cutkit.py --width 100 --depth 60 --height 40 --thickness 3 --kerf 0.15 --label "Calipers" -o calipers_bin.svg
```

No installs needed. Python 3.9+ standard library only.

## What it does

- Finger joints on every corner. Mating edges are exact complements, so the box locks together square.
- Kerf compensation. The laser burns away a thin line of material. CutKit grows every outline by half the kerf so joints stay snug after cutting.
- Checks before you waste material: rejects a kerf thicker than the sheet, fingers too thin to survive, and parts that do not fit the bed.
- Red hairlines (`#FF0000`, 0.01 mm) for cuts, blue text (`#0000FF`) for engraved labels.

## Options (all in mm)

| Flag | Meaning | Default |
|---|---|---|
| `--width --depth --height` | inside size of the bin | required |
| `--thickness` | sheet thickness, measured | 3.0 |
| `--kerf` | laser kerf, measured | 0.15 |
| `--finger` | target finger width | 12 |
| `--bed` | sheet or bed size, `WxH` | 600x450 |
| `--label` | text engraved on each part | none |

## First-time guide for new laser users

Read this before your first cut. Your shop's own training and staff come first; if anything here disagrees with them, follow them.

1. **Get trained and signed off** on the laser before using it. Never leave a running laser alone.
2. **Use only approved materials.** Plywood and cast acrylic are common. Some plastics (PVC, vinyl) release toxic gas when cut. If you are not sure what a sheet is, do not cut it.
3. **Measure your sheet** with calipers in three spots and use the average for `--thickness`. "3 mm" plywood is often 2.7 to 3.2 mm.
4. **Measure your kerf** with a test cut: cut a 20 mm square, measure it, and use `kerf = 20 - measured size`.
5. **Ask staff for the power and speed settings** for your material. They depend on the machine, lens and material.
6. **Check the file** in the laser software: red lines should show as cuts and blue text as engraving.
7. **Watch the whole job.** Small flames can happen. Know where the stop button and fire extinguisher are.
8. **Assemble** by pressing walls into the bottom first, then the sides. A tight joint needs no glue; a loose one means the kerf was set too small.

## Tests

```
python -m unittest discover -s tests -v
```

11 tests cover joint complements, axis-aligned outlines, kerf growth, a sweep across the front/bottom joint that checks every point belongs to exactly one panel, input checks, bed-size parsing, label escaping, output-file errors, and bed-fit errors. They run on every push in GitHub Actions.
