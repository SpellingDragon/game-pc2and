import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FIVE_ENGINES = ("aoi", "pasture", "srpgstudio", "artemis", "bishop")


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 inventory check")


def _load_inventory_module(script_path: Path):
    spec = importlib.util.spec_from_file_location("native_api_inventory_module", script_path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load module spec from {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestOpenCensusInventory(unittest.TestCase):
    def test_inventory_profiles_generate_five_engines(self):
        root = crysirror_root()
        script = root / "tools" / "native_api_inventory.py"
        self.assertTrue(script.is_file(), f"missing inventory script: {script}")

        module = _load_inventory_module(script)
        self.assertTrue(hasattr(module, "TITLES"), "native_api_inventory.py missing module-level TITLES")
        titles = module.TITLES
        self.assertIsInstance(titles, dict, "native_api_inventory.TITLES must be a dict")

        missing_profiles = [eng for eng in FIVE_ENGINES if eng not in titles]
        self.assertEqual(
            missing_profiles,
            [],
            f"tools/native_api_inventory.py TITLES missing five-engine profiles: {missing_profiles}",
        )

        with tempfile.TemporaryDirectory() as tmp:
            fixture_root = Path(tmp)
            fixtures = {
                "aoi": (
                    "crates/crysirror-aoi/src/syscalls.rs",
                    'pub const INVENTORY: &[()] = &[call("demo_call", "demo_call@0", 0x401000, "Demo", Handled, "host", "0x01")];\n',
                    "demo_call",
                ),
                "pasture": (
                    "crates/crysirror-pasture/src/rules.rs",
                    'pub const BEHAVIOURS: [Behaviour; 1] = [Behaviour { name: "demo-row", rva: 0x1000, size: S, status: Implemented }];\n',
                    "demo-row",
                ),
                "srpgstudio": (
                    "crates/crysirror-srpgstudio/src/host_api.rs",
                    'pub const ROOT_MEMBERS: &[()] = &[root_row("demoMember", &[0], ResultClass::Undefined, Dependency::Unset, "stat", "demo purpose", Status::Handled, "")];\n',
                    "demoMember",
                ),
                "artemis": (
                    "crates/crysirror-artemis/src/host_map.rs",
                    'pub const NATIVE_TAGS: &[()] = &[Entry { name: "demo_tag", route: Route::Control }];\n',
                    "demo_tag",
                ),
                "bishop": (
                    "crates/crysirror-bishop/src/system.rs",
                    'pub const API: &[()] = &[handled("native:1000", "Demo target")];\n',
                    "native:1000",
                ),
            }
            docs_dir = fixture_root / "docs" / "native-api"
            docs_dir.mkdir(parents=True)
            for eng, (rel_src, content, _) in fixtures.items():
                src_path = fixture_root / rel_src
                src_path.parent.mkdir(parents=True, exist_ok=True)
                src_path.write_text(content, encoding="utf-8")
                (docs_dir / f"{eng}.md").write_text(
                    f"# {titles[eng]}\n\n<!-- BEGIN GENERATED DISPATCH TABLES -->\n",
                    encoding="utf-8",
                )

            gen1 = subprocess.run(
                [sys.executable, str(script), "--root", str(fixture_root)],
                cwd=fixture_root,
                capture_output=True,
                text=True,
            )
            self.assertEqual(gen1.returncode, 0, f"generate failed:\n{gen1.stdout}\n{gen1.stderr}")
            first_pass = {eng: (docs_dir / f"{eng}.md").read_text(encoding="utf-8") for eng in FIVE_ENGINES}
            for eng, (_, _, marker) in fixtures.items():
                self.assertIn("<!-- BEGIN GENERATED DISPATCH TABLES -->", first_pass[eng])
                self.assertIn(marker, first_pass[eng], f"{eng} generated doc missing extracted entry {marker}")

            gen2 = subprocess.run(
                [sys.executable, str(script), "--root", str(fixture_root)],
                cwd=fixture_root,
                capture_output=True,
                text=True,
            )
            self.assertEqual(gen2.returncode, 0, f"repeat generate failed:\n{gen2.stdout}\n{gen2.stderr}")
            second_pass = {eng: (docs_dir / f"{eng}.md").read_text(encoding="utf-8") for eng in FIVE_ENGINES}
            self.assertEqual(first_pass, second_pass, "repeat generation must be byte-identical")

            chk = subprocess.run(
                [sys.executable, str(script), "--root", str(fixture_root), "--check"],
                cwd=fixture_root,
                capture_output=True,
                text=True,
            )
            self.assertEqual(chk.returncode, 0, f"--check failed on clean fixture:\n{chk.stdout}\n{chk.stderr}")

    def test_inventory_rejects_drift(self):
        root = crysirror_root()
        script = root / "tools" / "native_api_inventory.py"
        self.assertTrue(script.is_file(), f"missing inventory script: {script}")

        module = _load_inventory_module(script)
        self.assertTrue(hasattr(module, "TITLES"), "native_api_inventory.py missing module-level TITLES")
        titles = module.TITLES
        self.assertIsInstance(titles, dict, "native_api_inventory.TITLES must be a dict")

        missing_profiles = [eng for eng in FIVE_ENGINES if eng not in titles]
        self.assertEqual(
            missing_profiles,
            [],
            f"cannot test drift before five-engine profiles exist in TITLES: {missing_profiles}",
        )

        with tempfile.TemporaryDirectory() as tmp:
            fixture_root = Path(tmp)
            (fixture_root / "crates" / "crysirror-aoi" / "src").mkdir(parents=True)
            (fixture_root / "crates" / "crysirror-aoi" / "src" / "syscalls.rs").write_text(
                "pub const INVENTORY: &[()] = &[];\n",
                encoding="utf-8",
            )
            docs_dir = fixture_root / "docs" / "native-api"
            docs_dir.mkdir(parents=True)
            (docs_dir / "aoi.md").write_text(
                "# Aoi developer reference\n\n"
                "<!-- BEGIN GENERATED DISPATCH TABLES -->\n"
                "<!-- injected-drift -->\n"
                "<!-- END GENERATED DISPATCH TABLES -->\n",
                encoding="utf-8",
            )

            help_proc = subprocess.run(
                [sys.executable, str(script), "--help"],
                cwd=fixture_root,
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                help_proc.returncode,
                0,
                f"native_api_inventory.py --help failed:\n{help_proc.stdout}\n{help_proc.stderr}",
            )

            if "--root" in help_proc.stdout:
                cmd = [sys.executable, str(script), "--root", str(fixture_root), "--check"]
            else:
                fixture_tools = fixture_root / "tools"
                fixture_tools.mkdir(parents=True)
                fixture_script = fixture_tools / "native_api_inventory.py"
                shutil.copy2(script, fixture_script)
                cmd = [sys.executable, str(fixture_script), "--check"]

            drift_proc = subprocess.run(
                cmd,
                cwd=fixture_root,
                capture_output=True,
                text=True,
            )
            combined = f"{drift_proc.stdout}\n{drift_proc.stderr}"
            self.assertNotEqual(
                drift_proc.returncode,
                0,
                f"native_api_inventory.py --check must reject drifted fixture:\n{combined}",
            )
            self.assertNotIn(
                "Install tools/requirements-native-api.txt",
                combined,
                f"drift check exited due to missing dependency rather than drift:\n{combined}",
            )
            self.assertIn(
                "Outdated native API tables",
                combined,
                f"drift check did not report outdated tables:\n{combined}",
            )


if __name__ == "__main__":
    unittest.main()
