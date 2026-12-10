"""Check the real baked-family CLI without importing Blender or reading assets."""

import argparse
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "blender/viewmodels/build_baked_family.py"
REQUIRED = ["--familia", "ak", "--arma", "ak", "--mint", "/unused/mint.glb", "--len", "0.88"]


class BuilderReached(Exception):
    pass


def entrypoints(arguments):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    functions = [node for node in tree.body
                 if isinstance(node, ast.FunctionDef) and node.name in {"parse_args", "main"}]
    assert len(functions) == 2, "Expected the actual parse_args and main functions"
    module = ast.Module(body=functions, type_ignores=[])
    argv = SimpleNamespace(argv=["blender", "--background", "--python", str(SOURCE), "--", *arguments])
    captured = []

    def build():
        captured.append(argv.argv.copy())
        raise BuilderReached

    namespace = {
        "__doc__": "Baked-family argument regression check",
        "argparse": argparse,
        "Path": Path,
        "sys": argv,
        "Vector": tuple,
        "_bpf": SimpleNamespace(build=build),
    }
    # Imports and scene helpers are never executed. The sentinel stops main
    # at the builder boundary, before its first bpy access.
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace, captured


class BakedFamilyManifestCheck(unittest.TestCase):
    def assert_forwarded(self, arguments, expected):
        namespace, captured = entrypoints(arguments)
        with self.assertRaises(BuilderReached):
            namespace["main"]()
        self.assertEqual(captured, [expected])

    def test_explicit_manifest_preserves_spaces(self):
        manifest = "/unused/licensed pack/paid manifest.json"
        for flag in (["--manifest", manifest], [f"--manifest={manifest}"]):
            with self.subTest(flag=flag):
                self.assert_forwarded(
                    REQUIRED + flag,
                    ["blender", "--", "--family", "ak", "--manifest", manifest],
                )

    def test_omitted_manifest_preserves_family_only_default(self):
        self.assert_forwarded(REQUIRED, ["blender", "--", "--family", "ak"])

    def test_original_options_and_family_mapping(self):
        options = [
            "--familia=pistol", "--arma=glock", "--mint=/unused/mint pistol.glb", "--len=0.25",
            "--gripz=0.62", "--residuo=1,2,3", "--magbox=0,0,0,1,1,1", "--render-only",
            "--template=/unused/template.smd", "--template-pose=/unused/idle.smd",
            "--template-origin=4,5,6", "--template-scale=0.5", "--bst=/unused/source tools",
        ]
        namespace, _ = entrypoints(options)
        args = namespace["parse_args"]()
        self.assertIsNone(vars(args).pop("manifest", None))
        self.assertEqual(vars(args), {
            "familia": "pistol", "arma": "glock", "mint": Path("/unused/mint pistol.glb"),
            "length": 0.25, "gripz": 0.62, "residuo": "1,2,3", "magbox": "0,0,0,1,1,1",
            "render_only": True, "template": Path("/unused/template.smd"),
            "template_pose": Path("/unused/idle.smd"), "template_origin": "4,5,6",
            "template_scale": 0.5, "bst": Path("/unused/source tools"),
        })
        self.assert_forwarded(options, ["blender", "--", "--family", "pistol"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
