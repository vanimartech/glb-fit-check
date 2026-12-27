#!/usr/bin/env python3
"""Check whether a GLB 3D model fits a web page: size, weight, triangles, textures.

Created by vanimartech. MIT License.
"""
import argparse
import json
import struct
import sys
from itertools import product

LIMITS = {"megabytes": 5.0, "triangles": 100000, "texture_pixels": 2048, "materials": 10}
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def read_glb(data):
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("not a GLB file")
    version, total = struct.unpack_from("<II", data, 4)
    if version != 2:
        raise ValueError(f"GLB version {version} is not supported, only 2")
    if total != len(data):
        raise ValueError("file length does not match its header, the download may be incomplete")
    scene, binary, at = None, b"", 12
    while at + 8 <= total:
        size, kind = struct.unpack_from("<I4s", data, at)
        body = data[at + 8:at + 8 + size]
        if len(body) != size:
            raise ValueError("a chunk is cut short")
        if kind == b"JSON" and scene is None:
            scene = json.loads(body.decode("utf-8"))
        elif kind == b"BIN\0" and not binary:
            binary = body
        at += 8 + size
    if not isinstance(scene, dict):
        raise ValueError("no scene description found")
    return scene, binary


def multiply(a, b):
    """Column-major 4x4 product a * b."""
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def local_matrix(node):
    if "matrix" in node:
        return node["matrix"]
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = node.get("scale", [1, 1, 1])
    tx, ty, tz = node.get("translation", [0, 0, 0])
    return [(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
            2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
            2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0,
            tx, ty, tz, 1]


def triangles(primitive, accessors):
    source = primitive.get("indices", primitive.get("attributes", {}).get("POSITION"))
    count = accessors[source]["count"] if source is not None else 0
    mode = primitive.get("mode", 4)
    return count // 3 if mode == 4 else max(0, count - 2) if mode in (5, 6) else 0


def image_size(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return struct.unpack_from(">II", data, 16)
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 < len(data):
            if data[at] != 0xFF:
                return None
            marker = data[at + 1]
            if marker == 0xFF:
                at += 1
                continue
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack_from(">HH", data, at + 5)
                return width, height
            at += 2 + struct.unpack_from(">H", data, at + 2)[0]
    return None


def inspect(data):
    scene, binary = read_glb(data)
    nodes, meshes = scene.get("nodes", []), scene.get("meshes", [])
    accessors = scene.get("accessors", [])
    low, high, total, unknown = [float("inf")] * 3, [float("-inf")] * 3, 0, 0

    scenes = scene.get("scenes", [])
    roots = scenes[scene.get("scene", 0)].get("nodes", []) if scenes else []
    stack = [(index, IDENTITY, 0) for index in roots]
    while stack:
        index, parent, depth = stack.pop()
        if depth > 500:
            raise ValueError("node tree is too deep or loops")
        node = nodes[index]
        world = multiply(parent, local_matrix(node))
        if "mesh" in node:
            for primitive in meshes[node["mesh"]].get("primitives", []):
                total += triangles(primitive, accessors)
                position = primitive.get("attributes", {}).get("POSITION")
                box = accessors[position] if position is not None else {}
                if "min" not in box or "max" not in box:
                    unknown += 1
                    continue
                for corner in product(*zip(box["min"], box["max"])):
                    for axis in range(3):
                        value = sum(world[c * 4 + axis] * corner[c] for c in range(3)) + world[12 + axis]
                        low[axis], high[axis] = min(low[axis], value), max(high[axis], value)
        stack += [(child, world, depth + 1) for child in node.get("children", [])]

    views, textures, external = scene.get("bufferViews", []), [], 0
    for image in scene.get("images", []):
        if "bufferView" not in image:
            external += 0 if image.get("uri", "").startswith("data:") else 1
            textures.append(None)
            continue
        view = views[image["bufferView"]]
        start = view.get("byteOffset", 0)
        textures.append(image_size(binary[start:start + view["byteLength"]]))
    external += sum(1 for b in scene.get("buffers", [])
                    if b.get("uri") and not b["uri"].startswith("data:"))
    asset = scene.get("asset", {})
    return {
        "megabytes": round(len(data) / 1e6, 3),
        "size_meters": [round(h - l, 4) for l, h in zip(low, high)] if high[0] >= low[0] else None,
        "triangles": total,
        "materials": len(scene.get("materials", [])),
        "textures": [list(t) if t else None for t in textures],
        "animations": len(scene.get("animations", [])),
        "external_files": external,
        "required_extensions": scene.get("extensionsRequired", []),
        "copyright": asset.get("copyright"),
        "unmeasured_parts": unknown,
    }


def judge(info, limits=None, expect=None, tolerance=0.1):
    limits = dict(LIMITS, **(limits or {}))
    found = []

    def add(level, message):
        found.append((level, message))

    for key in ("megabytes", "triangles", "materials"):
        if info[key] > limits[key]:
            add("FIX", f"{key}: {info[key]:,} is above the limit of {limits[key]:,}")
    big = [t for t in info["textures"] if t and max(t) > limits["texture_pixels"]]
    if big:
        add("FIX", f"{len(big)} texture(s) wider or taller than {limits['texture_pixels']:,} pixels")
    unread = sum(1 for t in info["textures"] if t is None)
    if unread:
        add("REVIEW", f"{unread} texture(s) could not be measured")
    if info["external_files"]:
        add("FIX", f"{info['external_files']} linked file(s) are outside the GLB and may go missing")
    if info["required_extensions"]:
        add("REVIEW", "the viewer must support: " + ", ".join(info["required_extensions"]))
    if info["unmeasured_parts"]:
        add("REVIEW", f"{info['unmeasured_parts']} part(s) have no recorded bounds")
    if info["size_meters"] is None:
        add("FIX", "no visible geometry in the default scene")
    elif expect:
        real, wanted = sorted(info["size_meters"]), sorted(expect)
        if any(abs(r - w) > w * tolerance for r, w in zip(real, wanted)):
            add("FIX", f"size {info['size_meters']} m does not match the expected {list(expect)} m")
    elif max(info["size_meters"]) > 50 or max(info["size_meters"]) < 0.005:
        add("REVIEW", f"size {info['size_meters']} m looks like a unit mistake")
    if info["copyright"]:
        add("REVIEW", f"copyright notice inside the file, keep it: {info['copyright']}")
    else:
        add("REVIEW", "no copyright notice inside the file, check the source page for the license")
    return found


def size_text(text):
    parts = [float(p) for p in text.lower().split("x")]
    if len(parts) != 3 or min(parts) <= 0:
        raise argparse.ArgumentTypeError("write width x height x depth in meters, such as 0.1x0.2x0.1")
    return parts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("models", nargs="+", metavar="model", help="one or more GLB files")
    parser.add_argument("--expect", type=size_text, help="real size in meters, such as 0.11x0.09x0.08")
    parser.add_argument("--tolerance", type=float, default=0.1, help="allowed size difference, default 0.1")
    parser.add_argument("--max-mb", type=float, default=LIMITS["megabytes"])
    parser.add_argument("--max-triangles", type=int, default=LIMITS["triangles"])
    parser.add_argument("--max-texture", type=int, default=LIMITS["texture_pixels"])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.expect and len(args.models) > 1:
        parser.error("--expect describes one object, so check that model on its own")
    limits = {"megabytes": args.max_mb, "triangles": args.max_triangles, "texture_pixels": args.max_texture}
    results, unreadable = [], False
    for path in args.models:
        try:
            with open(path, "rb") as handle:
                info = inspect(handle.read())
        except (OSError, ValueError, KeyError, IndexError, TypeError, struct.error) as error:
            print(f"error: {path}: {error.__class__.__name__}: {error}", file=sys.stderr)
            unreadable = True
            continue
        results.append((path, info, judge(info, limits, args.expect, args.tolerance)))
    if args.json:
        print(json.dumps([{"file": path, "model": info, "findings": [{"level": l, "message": m} for l, m in found]}
                          for path, info, found in results], indent=2, ensure_ascii=False))
    for path, info, found in [] if args.json else results:
        if len(args.models) > 1:
            print(f"== {path}")
        size = "unknown" if info["size_meters"] is None else " x ".join(f"{v:g}" for v in info["size_meters"]) + " m"
        print(f"{size}, {info['megabytes']} MB, {info['triangles']:,} triangles, "
              f"{info['materials']} materials, {len(info['textures'])} textures, {info['animations']} animations")
        for level, message in found:
            print(f"{level:<7}{message}")
    if unreadable:
        return 2
    return 1 if any(level == "FIX" for _, _, found in results for level, _ in found) else 0


if __name__ == "__main__":
    sys.exit(main())
