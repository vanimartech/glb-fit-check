---
name: glb-fit-check
description: Inspects a GLB 3D model before it goes on a product page, campaign site or presentation, and reports real size in meters, file weight, triangles, materials, texture resolution, missing linked files and any copyright notice stored inside. Use when someone adds, buys, converts or commissions a 3D model for the web, or when a 3D page loads slowly or shows an object at the wrong scale.
license: MIT
compatibility: Python 3.9 or later. Standard library only. No network access or 3D software needed.
metadata:
  author: vanimartech
  version: "1.0.0"
---

# GLB Fit Check

Created by vanimartech.

A model that looks fine in a 3D program can still be too heavy for a phone, or ten times too large. This skill finds out before the page goes live.

## Workflow

1. Ask where the model will appear and the real size of the object.
2. Run: `python scripts/glbfit.py model.glb --expect 0.11x0.09x0.08`
3. Adjust limits to the page with `--max-mb`, `--max-triangles` and `--max-texture`. To check a whole set, pass several files: `python scripts/glbfit.py models/*.glb`
4. Report every `FIX` with the number found and the limit. Explain each `REVIEW`.
5. Suggest the smallest change first: shrink textures, then reduce triangles, then merge materials.
6. Run the check again on the new file. Then open the page on a real phone.

No model at hand? `python examples/make_box.py box.glb` writes a small one.

## Reading the result

- Size comes from the default scene in meters. `--expect` ignores axis order, because exports often turn the model.
- A rotated object is measured by its outer box, so the reading can be larger than the object.
- Triangles count each time a mesh is shown, not once per mesh.
- The default limits are starting points for a phone-friendly page. They are not a standard.

## Does the model suit the job?

- Realistic models of equipment, storage, tools and everyday objects suit product scenes, training material and room or warehouse views.
- They are a poor match for characters, cartoons and stylized games, where a consistent art style matters more than exact size.
- A model made for simulation can carry weight, friction and joints. Converting it to GLB often drops them, so do not promise them on the page.

## Rules

- Models from one library are not equally complete. Check every file, never one sample on behalf of the rest.
- Keep any copyright notice stored in the file, including after conversion or compression.
- No notice does not mean free to use. Check the page the model came from.
- Exact models of real products can involve design and trademark rights. Point this out to the user.
- Never edit the original. Work on a copy.
