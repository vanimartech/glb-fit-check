import contextlib
import io
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "examples")]
import glbfit  # noqa: E402
import make_box  # noqa: E402

HALF = 0.5 ** 0.5


def fixes(info, **options):
    return [m for level, m in glbfit.judge(info, **options) if level == "FIX"]


class GlbTest(unittest.TestCase):
    def test_box(self):
        info = glbfit.inspect(make_box.box(0.3, 0.2, 0.1))
        self.assertEqual(info["size_meters"], [0.3, 0.2, 0.1])
        self.assertEqual(info["triangles"], 12)
        self.assertEqual(fixes(info), [])

    def test_rotation_swaps_axes(self):
        turned = make_box.box(0.3, 0.2, 0.1, node={"rotation": [0, 0, HALF, HALF]})
        self.assertEqual(glbfit.inspect(turned)["size_meters"], [0.2, 0.3, 0.1])

    def test_matrix_node(self):
        scene, binary = glbfit.read_glb(make_box.box(1, 1, 1))
        scene["nodes"] = [{"mesh": 0, "matrix": [2, 0, 0, 0, 0, 3, 0, 0, 0, 0, 4, 0, 9, 9, 9, 1]}]
        self.assertEqual(glbfit.inspect(make_box.pack(scene, binary))["size_meters"], [2, 3, 4])

    def test_parent_scale_and_repeated_mesh(self):
        scene, binary = glbfit.read_glb(make_box.box(1, 1, 1))
        scene["nodes"] = [{"scale": [0.5, 0.5, 0.5], "children": [1, 2]},
                          {"mesh": 0}, {"mesh": 0, "translation": [3, 0, 0]}]
        info = glbfit.inspect(make_box.pack(scene, binary))
        self.assertEqual(info["size_meters"], [2, 0.5, 0.5])
        self.assertEqual(info["triangles"], 24)

    def test_expected_size(self):
        info = glbfit.inspect(make_box.box(0.3, 0.2, 0.1))
        self.assertEqual(fixes(info, expect=[0.1, 0.3, 0.2]), [])
        self.assertEqual(len(fixes(info, expect=[30, 20, 10])), 1)

    def test_limits(self):
        info = glbfit.inspect(make_box.box(1, 1, 1))
        self.assertEqual(len(fixes(info, limits={"triangles": 5})), 1)

    def test_texture_size(self):
        png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 4096, 1024) + b"\0" * 8
        jpeg = (b"\xff\xd8\xff\xe0" + struct.pack(">H", 4) + b"\0\0"
                + b"\xff\xc0" + struct.pack(">HBHH", 11, 8, 600, 800) + b"\0" * 8)
        self.assertEqual(tuple(glbfit.image_size(png)), (4096, 1024))
        self.assertEqual(glbfit.image_size(jpeg), (800, 600))
        self.assertIsNone(glbfit.image_size(b"other"))

    def test_large_and_linked_textures(self):
        scene, binary = glbfit.read_glb(make_box.box(1, 1, 1))
        png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 4096, 1024)
        scene["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(png)})
        scene["images"] = [{"bufferView": 2, "mimeType": "image/png"}, {"uri": "wood.png"}]
        info = glbfit.inspect(make_box.pack(scene, binary + png))
        self.assertEqual(info["textures"], [[4096, 1024], None])
        self.assertEqual(len(fixes(info)), 2)

    def test_copyright_is_reported(self):
        info = glbfit.inspect(make_box.box(1, 1, 1, copyright_line="By Someone"))
        self.assertTrue(any("keep it: By Someone" in m for _, m in glbfit.judge(info)))

    def test_damaged_files(self):
        good = make_box.box(1, 1, 1)
        for bad in (b"", b"hello" * 10, good[:-4]):
            with self.assertRaises(ValueError):
                glbfit.inspect(bad)

    def test_each_file_is_judged_on_its_own(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = [str(Path(folder, n)) for n in ("ok.glb", "empty.glb", "broken.glb")]
            Path(paths[0]).write_bytes(make_box.box(1, 1, 1))
            Path(paths[1]).write_bytes(make_box.pack({"asset": {"version": "2.0"}}))
            Path(paths[2]).write_bytes(b"broken")
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                codes = [glbfit.main(paths[:1]), glbfit.main(paths[:2])]
                out.truncate(0), out.seek(0)
                codes.append(glbfit.main(["--json"] + paths))
            self.assertEqual(codes, [0, 1, 2])
            self.assertEqual(len(json.loads(out.getvalue())), 2)
            self.assertIn("broken.glb", err.getvalue())

    def test_loop_is_refused(self):
        with self.assertRaises(ValueError):
            glbfit.inspect(make_box.pack({"asset": {"version": "2.0"}, "scenes": [{"nodes": [0]}],
                                          "nodes": [{"children": [0]}]}))


if __name__ == "__main__":
    unittest.main()
