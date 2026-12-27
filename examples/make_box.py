#!/usr/bin/env python3
"""Write a plain box as a GLB file, so the checker can be tried without a download.

Created by vanimartech. MIT License.
"""
import json
import struct
import sys

CORNERS = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
FACES = [0, 1, 3, 0, 3, 2, 4, 6, 7, 4, 7, 5, 0, 4, 5, 0, 5, 1,
         2, 3, 7, 2, 7, 6, 0, 2, 6, 0, 6, 4, 1, 5, 7, 1, 7, 3]


def box(width, height, depth, node=None, copyright_line=None):
    points = b"".join(struct.pack("<3f", *c) for c in CORNERS)
    faces = struct.pack(f"<{len(FACES)}H", *FACES)
    binary = points + faces
    asset = {"version": "2.0"}
    if copyright_line:
        asset["copyright"] = copyright_line
    scene = {
        "asset": asset, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [dict({"mesh": 0, "scale": [width, height, depth]}, **(node or {}))],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.6, 0.4, 1]}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 1]},
            {"bufferView": 1, "componentType": 5123, "count": len(FACES), "type": "SCALAR"}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(points)},
                        {"buffer": 0, "byteOffset": len(points), "byteLength": len(faces)}],
        "buffers": [{"byteLength": len(binary)}],
    }
    return pack(scene, binary)


def pack(scene, binary=b""):
    text = json.dumps(scene).encode("utf-8")
    text += b" " * (-len(text) % 4)
    binary += b"\0" * (-len(binary) % 4)
    body = struct.pack("<I4s", len(text), b"JSON") + text
    if binary:
        body += struct.pack("<I4s", len(binary), b"BIN\0") + binary
    return b"glTF" + struct.pack("<II", 2, 12 + len(body)) + body


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "box.glb"
    with open(target, "wb") as handle:
        handle.write(box(0.3, 0.2, 0.1, copyright_line="Box by vanimartech, MIT License"))
    print(f"Wrote {target}")
