# GLB Fit Check

Find out whether a 3D model is the right size and light enough for your page, without opening 3D software.

Created and maintained by [vanimartech](https://github.com/vanimartech).

## The problem

The supplier sends a beautiful model. The product page now takes nine seconds to load on a phone, and the coffee cup is three meters tall.

## What it does

- Measures the model in meters, with every rotation and scale applied
- Counts triangles, materials, textures and animations
- Finds oversized textures and files that were linked but not packed
- Checks a whole folder in one run and judges each file on its own
- Compares the model with the real size of the object
- Reports the copyright notice stored in the file so it is not lost

## Quick start

```bash
python examples/make_box.py box.glb
python scripts/glbfit.py box.glb --expect 0.3x0.2x0.1
```

Python 3.9 or later. Nothing to install.

## Use it as an agent skill

Copy this folder into the skills directory of any agent that reads `SKILL.md` files, then ask: "Is this model ready for our product page?"

## Tests

```bash
python -m unittest discover tests
```

## Limits

Reads GLB version 2 files. Texture size is read from PNG and JPEG only. Bones and morph targets are ignored when measuring. It does not judge how the model looks.

## Originality

The code, text and sample generator were written for this project. No third-party code, model or texture is bundled.

## License

MIT. See [LICENSE](LICENSE).
