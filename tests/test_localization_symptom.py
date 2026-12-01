"""症状直译锚（R33）：用户视角端到端直译测试。

用户原话：「为各引擎准备本地化适配器……没有游戏，不强制要求实机验证，先静态分析逻辑正确性」。
直译：给定合成原始档案 + catalog，适配器 exit 0 产出覆盖包；译文回读一致、未命中保真、
原始档案字节不变、零引擎侧钩子。实现完成前本文件为红（首日红日志入
openspec/changes/engine-localization-adapters/acceptance/red/）；回滚本变更必红。
"""
import json
import unittest
from pathlib import Path

ENGINES = ("krkr", "reallive", "malie", "siglus")


def tree(root):
    """Every file under ``root``: relative path -> bytes, with no exclusions."""
    root = Path(root).resolve()
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def artifact_of(game_root, report):
    path = Path(report["override_path"])
    if not path.is_absolute():
        path = Path(game_root) / path
    return path.resolve()


def assert_no_runtime_translation_json(artifact, catalog):
    """The override artifact must never ship a JSON source->target lookup.

    A metadata manifest is allowed (RealLive records scene hashes next to its
    scenes); what the zero-hook contract forbids is a file the engine could
    read译文 from at runtime, so any JSON holding a catalog target fails.
    """
    artifact = Path(artifact)
    if artifact.is_file():
        files = [artifact]
    elif artifact.is_dir():
        files = sorted(path for path in artifact.rglob("*") if path.is_file())
    else:
        raise AssertionError(f"override artifact missing: {artifact}")
    if not files:
        raise AssertionError(f"override artifact is empty: {artifact}")
    targets = [unit.target for unit in catalog.units if unit.target]
    for path in files:
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, ValueError):
            continue
        blob = json.dumps(document, ensure_ascii=False)
        leaked = [target for target in targets if target in blob]
        if leaked:
            raise AssertionError(
                f"runtime translation manifest in the override artifact: {path}")


class TestSymptom(unittest.TestCase):
    def test_all_engines_roundtrip(self):
        # Import the fixtures first: they put skills/pc2android/scripts on
        # sys.path, which the lazy dispatch module import relies on.
        from tests import localization_fixtures as fx
        from localization_dispatch import localize_game
        for engine in ENGINES:
            with self.subTest(engine=engine):
                game_root = fx.build_fixture_game(engine)
                before = tree(game_root)
                catalog = fx.build_catalog(engine)
                report = localize_game(engine, game_root, catalog)
                fx.assert_report_schema(report)
                fx.assert_translated(game_root, report, catalog)
                fx.assert_unmatched_preserved(game_root, report)
                after = tree(game_root)
                self.assertEqual(
                    {name: data for name, data in after.items() if name in before},
                    before,
                )
                self.assertTrue(report["original_unchanged"])

                # Zero hooks: a run adds exactly the override artifact and
                # nothing else -- no sidecar file, no JSON product, no runtime
                # translation lookup anywhere in the game root.
                artifact = artifact_of(game_root, report)
                added = set(after) - set(before)
                if Path(game_root).resolve() in artifact.parents:
                    inside = artifact.relative_to(Path(game_root).resolve())
                    expected = {inside.as_posix()}
                else:
                    expected = set()
                self.assertEqual(added, expected)
                self.assertTrue(artifact.exists())
                assert_no_runtime_translation_json(artifact, catalog)

    def test_symptom_original_archive_hash_changed_rejected(self):
        from tests import localization_fixtures as fx
        game_root = fx.build_fixture_game("krkr")
        fx.corrupt_original(game_root)
        with self.assertRaises((ValueError, RuntimeError)):
            fx.localize("krkr", game_root, fx.build_catalog("krkr"))

    def test_symptom_unmatched_text_preserved(self):
        from tests import localization_fixtures as fx
        game_root = fx.build_fixture_game("krkr")
        catalog = fx.build_catalog("krkr", partial=True)
        report = fx.localize("krkr", game_root, catalog)
        fx.assert_unmatched_preserved(game_root, report)

    def test_crossread_mismatch_rejected(self):
        from tests import localization_fixtures as fx
        game_root = fx.build_fixture_game("krkr")
        report = fx.localize("krkr", game_root, fx.build_catalog("krkr"))
        fx.corrupt_override(report["override_path"])
        result = fx.run_crossread("krkr", report["override_path"])
        self.assertNotEqual(result, 0)


if __name__ == "__main__":
    unittest.main()
