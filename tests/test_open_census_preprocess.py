import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from resource_preprocess import preprocess_assets  # noqa: E402

SIX_ENGINES = ("aoi", "pasture", "srpgstudio", "artemis", "bishop", "willplus")


def crysirror_root() -> Path:
    env = os.environ.get("CRYSIRROR_SOURCE")
    if env:
        return Path(env)
    for candidate in (Path.home() / ".pc2android" / "crysirror", REPO_ROOT.parent / "crysirror"):
        if (candidate / "crates" / "crysirror-srpgstudio").is_dir():
            return candidate
    raise unittest.SkipTest("CRYSIRROR_SOURCE unavailable for M2 preprocess binding check")


class TestOpenCensusPreprocess(unittest.TestCase):
    def test_preprocess_substitute_rows_bind_to_real_conversion(self):
        self.assertTrue(callable(preprocess_assets))
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            assets = tmp_path / "assets"
            (assets / "img").mkdir(parents=True)
            (assets / "img" / "bg.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            report_tsv = tmp_path / "assets.preprocess.tsv"
            prep_report = preprocess_assets(assets, report_path=report_tsv)
            self.assertEqual(prep_report["kept_whitelisted"], 1)

            engine_root = tmp_path / "engine"
            crate = engine_root / "crates" / "crysirror-demo"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "demo-iv50\t0xe1\tOpen\tpreprocess-substitute\ttranscode_aoi_iv50_movies\n"
                "demo-wma\triff-wav\tOpen\tpreprocess-substitute\tresource_preprocess:AUDIO_CONVERSIONS:wma\n",
                encoding="utf-8",
            )
            census = scan_engine(engine_root, "demo")
            self.assertEqual(unadjudicated(census), 0, f"backed preprocess-substitute must pass: {census}")

        live_root = crysirror_root()
        for engine in SIX_ENGINES:
            ledger = live_root / "crates" / f"crysirror-{engine}" / "open-ledger.tsv"
            self.assertTrue(ledger.is_file(), f"missing live ledger for {engine}: {ledger}")
            live_census = scan_engine(live_root, engine)
            self.assertEqual(unadjudicated(live_census), 0, f"{engine} preprocess binding failed: {live_census}")

    def test_preprocess_substitute_rejects_unbacked_row(self):
        self.assertTrue(callable(preprocess_assets))
        self.assertTrue((SCRIPTS_DIR / "open_census.py").is_file(), "open_census.py missing")
        from open_census import scan_engine, unadjudicated

        with tempfile.TemporaryDirectory() as tmp:
            engine_root = Path(tmp)
            crate = engine_root / "crates" / "crysirror-demo"
            crate.mkdir(parents=True)
            (crate / "open-ledger.tsv").write_text(
                "id\tsurface\tnative_status\tcategory\tevidence\n"
                "demo-unbacked\t0x99\tOpen\tpreprocess-substitute\tnonexistent_magic_converter\n",
                encoding="utf-8",
            )
            try:
                census = scan_engine(engine_root, "demo")
            except NotImplementedError:
                raise
            except (ValueError, KeyError):
                census = None
            else:
                if not isinstance(census, dict) or not (
                    unadjudicated(census) > 0 or bool(census.get("errors"))
                ):
                    self.fail(f"unbacked preprocess-substitute row must be rejected: {census}")


if __name__ == "__main__":
    unittest.main()
