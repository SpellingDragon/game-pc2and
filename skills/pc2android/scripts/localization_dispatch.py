"""Route localization work to the engine-specific adapter.

Each engine adapter lives in its own module and exports
``localize_<engine>_game(game_root, catalog, executable=None)``. The engine
modules are imported lazily so an unknown engine name can never import or write
anything (design D6).
"""
import importlib
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

ENGINES = ('krkr', 'reallive', 'malie', 'siglus')


def localize_game(engine, game_root, catalog, executable=None) -> dict:
    """Run the ``engine`` adapter for ``game_root`` and return its report."""
    if engine not in ENGINES:
        raise ValueError(f'unsupported localization engine: {engine!r}')
    module = importlib.import_module(f'{engine}_localization')
    entry = getattr(module, f'localize_{engine}_game')
    return entry(game_root, catalog, executable=executable)
