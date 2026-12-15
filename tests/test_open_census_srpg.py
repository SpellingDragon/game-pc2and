import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

TERMINAL_CATEGORIES = frozenset({
    "implemented",
    "unsupported",
    "host-substitute",
    "unreachable",
    "preprocess-substitute",
})


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 srpgstudio check")


def _extract_srpg_open_members(host_api_text: str, table_symbol: str) -> list[str]:
    rest = host_api_text.split(f"pub const {table_symbol}", 1)[1]
    block = rest.split("\n];", 1)[0]
    found = []
    for chunk in block.split("root_row(")[1:]:
        if "Status::Open" in chunk:
            m = re.match(r'\s*"([^"]+)"', chunk)
            if m:
                found.append(m.group(1))
    return found


UNEXERCISED_MEMBERS = (
    "setAppScreenMode",
    "setAppSoftScreenSize",
    "getFullScreenModeFromGameIni",
    "setSoftwareFullScreenInterpolationMode",
    "getLanguageCode",
    "getLocalizationFolder",
    "setSystemSettings",
    "watchTime",
    "getElapsedTime",
    "getCycleTime",
    "getFPS",
    "resetConsole",
    "saveScreenShot",
    "createStateInvocation",
    "setRandomNumberSeed",
    "setGlobalCustomRenderer",
    "setMaxParameter",
    "getWindowWidth",
    "getWindowHeight",
    "getSteamManager",
    "getModManager",
    "getUserFileManager",
    "getCustomizationOptionsManager",
    "getEventCommandIndex",
    "appendBacklogCommand",
    "changeInputDevice",
    "getInputDeviceType",
    "getKeyBinding",
    "setKeyBinding",
    "getGamepadBinding",
    "setGamepadBinding",
    "readTestFile",
    "writeTestFile",
)

DANGLING_SATD_IDS = (
    "SATD-srpgstudio-class-custom",
    "SATD-srpgstudio-class-list",
    "SATD-srpgstudio-sound-table",
    "SATD-srpgstudio-unit-chip",
    "SATD-srpgstudio-map-scene",
    "SATD-srpgstudio-material-voice",
    "SATD-srpgstudio-user-data",
    "SATD-srpgstudio-unit-custom",
    "SATD-srpgstudio-skill-reference-list",
    "SATD-srpgstudio-scenario-driver",
    "SATD-srpgstudio-battle-setup",
    "SATD-srpgstudio-map-info",
    "SATD-srpgstudio-map-list",
    "SATD-srpgstudio-title-surface",
)


def _read_tsv_rows(path: Path) -> list[dict[str, str]]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    headers = lines[0].split("\t")
    return [dict(zip(headers, line.split("\t"))) for line in lines[1:]]


class TestOpenCensusSrpg(unittest.TestCase):
    def test_srpg_long_tail_adjudicated(self):
        ROOT_MEMBERS = "ROOT_MEMBERS"
        root = crysirror_root()
        host_api_path = root / "crates" / "crysirror-srpgstudio" / "src" / "host_api.rs"
        ledger_path = root / "crates" / "crysirror-srpgstudio" / "open-ledger.tsv"
        rs_test_path = root / "crates" / "crysirror-srpgstudio" / "tests" / "open_ledger.rs"

        self.assertTrue(host_api_path.is_file(), f"missing {host_api_path}")
        self.assertTrue(ledger_path.is_file(), f"missing SRPG open-ledger.tsv: {ledger_path}")
        self.assertTrue(rs_test_path.is_file(), f"missing SRPG open_ledger.rs: {rs_test_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")

        host_api_text = host_api_path.read_text(encoding="utf-8")
        self.assertIn(ROOT_MEMBERS, host_api_text)
        open_members = _extract_srpg_open_members(host_api_text, ROOT_MEMBERS)
        self.assertEqual(len(open_members), 5, f"expected 5 Status::Open members in {ROOT_MEMBERS}")

        rows = _read_tsv_rows(ledger_path)
        surfaces = {row.get("surface", "").strip() for row in rows}
        for member in open_members:
            self.assertIn(member, surfaces, f"SRPG open-ledger missing ROOT_MEMBERS row: {member}")
        for row in rows:
            self.assertIn(row.get("category", "").strip(), TERMINAL_CATEGORIES)
            self.assertTrue(row.get("evidence", "").strip())

        satd_path = root / "crates" / "crysirror-srpgstudio" / "SATD.md"
        self.assertTrue(satd_path.is_file(), f"missing {satd_path}")
        satd_text = satd_path.read_text(encoding="utf-8")
        self.assertNotIn("SATD-srpgstudio-scenario-driver", satd_text)
        by_surface = {row.get("surface", "").strip(): row for row in rows}
        for name in UNEXERCISED_MEMBERS:
            row = by_surface.get(name)
            self.assertIsNotNone(row, f"SRPG open-ledger missing uncalled member row: {name}")
            self.assertEqual(row.get("category", "").strip(), "unreachable", name)
        for line in satd_text.splitlines():
            if line.startswith("## SATD-srpgstudio-"):
                satd_id = line.split()[1]
                self.assertIn(satd_id, surfaces, f"SRPG open-ledger missing SATD heading row: {satd_id}")
        for satd_id in DANGLING_SATD_IDS:
            self.assertIn(satd_id, surfaces, f"SRPG open-ledger missing dangling id row: {satd_id}")

        from open_census import scan_engine, unadjudicated

        report = scan_engine(root, "srpgstudio")
        self.assertEqual(unadjudicated(report), 0, f"SRPG Studio still has unadjudicated rows: {report}")

    def test_srpg_rejects_reopened_open_row(self):
        root = crysirror_root()
        ledger_path = root / "crates" / "crysirror-srpgstudio" / "open-ledger.tsv"
        self.assertTrue(ledger_path.is_file(), f"missing SRPG open-ledger.tsv: {ledger_path}")
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            crate = tmp_root / "crates" / "crysirror-srpgstudio"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "srpg-reopen\tgetDataEditor\tOpen\topen\treopened\n",
                encoding="utf-8",
            )
            try:
                report = scan_engine(tmp_root, "srpgstudio")
            except NotImplementedError:
                raise
            except (ValueError, KeyError):
                report = None
            else:
                if not isinstance(report, dict) or not (
                    unadjudicated(report) > 0 or bool(report.get("errors"))
                ):
                    self.fail(f"reopened SRPG Open row must be rejected: {report}")


if __name__ == "__main__":
    unittest.main()
