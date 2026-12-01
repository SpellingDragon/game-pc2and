import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills/pc2android/scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import localization_dispatch
from tests import localization_fixtures as fx

# The production modules this change owns: the zero-hook promise (C5) is a
# property of this closed set. An explicit list beats a directory glob because
# a renamed or added translation layer must be a deliberate widening of the
# promise, and every listed module is asserted present.
RUNTIME_SCAN = (
    'localization_core.py',
    'localization_dispatch.py',
    'krkr_localization.py',
    'reallive_localization.py',
    'malie_localization.py',
    'siglus_localization.py',
)


class TestDispatch(unittest.TestCase):
    def test_dispatch_routes_all_engines(self):
        for engine in localization_dispatch.ENGINES:
            module = types.ModuleType(f'{engine}_localization')
            calls = []

            def stub(game_root, catalog, executable=None, _engine=engine, _calls=calls):
                _calls.append((game_root, catalog, executable))
                return {'engine': _engine}

            setattr(module, f'localize_{engine}_game', stub)
            with self.subTest(engine=engine), mock.patch.dict(
                sys.modules, {f'{engine}_localization': module},
            ):
                report = localization_dispatch.localize_game(engine, '/game', 'catalog', 'game.exe')
                self.assertEqual(report, {'engine': engine})
                self.assertEqual(calls, [('/game', 'catalog', 'game.exe')])
        self.assertEqual(set(localization_dispatch.ENGINES), {'krkr', 'reallive', 'malie', 'siglus'})

    def test_dispatch_unknown_engine_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'data.xp3').write_bytes(b'unchanged')
            before = sorted(path.name for path in root.iterdir())
            with self.assertRaises(ValueError):
                localization_dispatch.localize_game('tyrano', root, 'catalog')
            self.assertEqual(sorted(path.name for path in root.iterdir()), before)
            self.assertEqual((root / 'data.xp3').read_bytes(), b'unchanged')

    def test_dispatch_rerun_idempotent(self):
        game_root = fx.build_fixture_game('krkr')
        catalog = fx.build_catalog('krkr')
        first = fx.localize('krkr', game_root, catalog)
        first_bytes = (game_root / first['override_path']).read_bytes()
        second = fx.localize('krkr', game_root, catalog)
        second_bytes = (game_root / second['override_path']).read_bytes()
        self.assertEqual(first, second)
        self.assertEqual(first_bytes, second_bytes)

    def test_no_runtime_translation_layer(self):
        # C5 (zero hooks): the translation rides in the override artifacts
        # only. Production code must never grow a runtime translation layer.
        scripts = ROOT / 'skills/pc2android/scripts'
        present = [name for name in RUNTIME_SCAN if (scripts / name).is_file()]
        self.assertEqual(present, list(RUNTIME_SCAN), 'production scan target missing')
        bodies = {
            name: (scripts / name).read_text(encoding='utf-8', errors='replace')
            for name in RUNTIME_SCAN
        }
        self.assertTrue(all(bodies.values()), 'production scan read an empty module')
        offenders = [name for name, body in bodies.items() if 'runtime_translation' in body]
        self.assertEqual(offenders, [])


if __name__ == '__main__':
    unittest.main()
