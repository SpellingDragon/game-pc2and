"""RPG Maker MV/MZ synthetic fixture: staged WebView assets with every text shape.

The builder writes the ``www`` layout the WebView pipeline stages before a
build: ``data/*.json`` holding event command lists, database records and troop
event lists, a fonts directory and the shell ``index.html``. Every command code
the adapter classifies is present at least once, including the script and
comment codes that must stay untouched, so a classification mistake shows up as
a wrong unit list rather than as a silently missing translation.

``MapInfos.json`` carries a ``name`` field too; it is not a database file, so a
name extracted from it means the adapter stopped respecting the file set.
"""
import hashlib
import json
from pathlib import Path

MAP_EVENTS = [
    {'code': 101, 'indent': 0, 'parameters': ['', 0, 0, 2]},
    {'code': 401, 'indent': 0, 'parameters': ['こんにちは']},
    {'code': 401, 'indent': 0, 'parameters': ['\\C[1]ハルカ\\C[0]\n二行目']},
    {'code': 102, 'indent': 0, 'parameters': [['はい', 'いいえ'], 0, 0, 2]},
    {'code': 355, 'indent': 0, 'parameters': ['console.log("こんにちは");']},
    {'code': 108, 'indent': 0, 'parameters': ['コメント']},
    {'code': 405, 'indent': 0, 'parameters': ['スクロール']},
    {'code': 401, 'indent': 0, 'parameters': ['\\P[1]は\\N[2]から\\I[3]を\\{受け取り\\}、\\V[4]を得た。']},
    {'code': 0, 'indent': 0, 'parameters': []},
]
COMMON_EVENTS = [
    {'id': 1, 'name': '', 'list': [{'code': 401, 'indent': 0, 'parameters': ['共通イベント']}]},
]
TROOPS = [
    {'id': 1, 'name': '敵', 'members': [], 'list': [
        {'code': 401, 'indent': 0, 'parameters': ['戦闘メッセージ']},
    ]},
]
ACTORS = [{'id': 1, 'name': 'ハルカ', 'nickname': 'ハル', 'profile': 'プロフィール'}]
ITEMS = [{'id': 1, 'name': '薬', 'description': '回復'}]
SKILLS = [{
    'id': 1, 'name': '斬る', 'description': '説明',
    'message1': 'MPを消費', 'message2': '%1にダメージ', 'iconIndex': 1,
}]
STATES = [{
    'id': 1, 'name': '毒', 'message1': '毒1', 'message2': '毒2',
    'message3': '毒3', 'message4': '毒4',
}]
MAP_INFOS = [{'id': 1, 'name': '村'}]

DATA_FILES = {
    'Actors.json': ACTORS,
    'CommonEvents.json': COMMON_EVENTS,
    'Items.json': ITEMS,
    'Map001.json': {
        'id': 1,
        'events': [{
            'id': 1, 'name': 'EV001', 'x': 1, 'y': 1,
            'pages': [{'list': MAP_EVENTS}],
        }],
    },
    'MapInfos.json': MAP_INFOS,
    'Skills.json': SKILLS,
    'States.json': STATES,
    'Troops.json': TROOPS,
}

# Units in document order, per data file. Script (355) and comment (108)
# commands carry no unit, and MapInfos is not a database file.
EXPECTED_UNITS = {
    'data/Actors.json': ['ハルカ'],
    'data/CommonEvents.json': ['共通イベント'],
    'data/Items.json': ['薬', '回復'],
    'data/Map001.json': ['こんにちは', '\\C[1]ハルカ\\C[0]\n二行目', 'はい', 'いいえ', 'スクロール',
                         '\\P[1]は\\N[2]から\\I[3]を\\{受け取り\\}、\\V[4]を得た。'],
    'data/MapInfos.json': [],
    'data/Skills.json': ['斬る', '説明', 'MPを消費', '%1にダメージ'],
    'data/States.json': ['毒', '毒1', '毒2', '毒3', '毒4'],
    'data/Troops.json': ['戦闘メッセージ'],
}

# Every unit paired with a same-shape translation, used by the write-back tests.
FULL_CATALOG = {
    'こんにちは': '你好',
    '\\C[1]ハルカ\\C[0]\n二行目': '\\C[1]遥\\C[0]\n第二行',
    'はい': '是',
    'いいえ': '否',
    'スクロール': '滚动',
    '\\P[1]は\\N[2]から\\I[3]を\\{受け取り\\}、\\V[4]を得た。':
        '\\P[1]从\\N[2]处\\{收下\\}\\I[3]，获得\\V[4]。',
    '共通イベント': '公共事件',
    '戦闘メッセージ': '战斗消息',
    'ハルカ': '遥',
    '薬': '药',
    '回復': '恢复',
    '斬る': '斩',
    '説明': '说明',
    'MPを消費': '消耗MP',
    '%1にダメージ': '对%1造成伤害',
    '毒': '中毒',
    '毒1': '毒一',
    '毒2': '毒二',
    '毒3': '毒三',
    '毒4': '毒四',
}

BROKEN_GAME_FONT = b'\x00\x00\x00\x00'
INDEX_HTML = (
    '<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n'
    '<title>fixture</title>\n</head>\n<body></body>\n</html>\n'
)


def write_assets(root, *, fonts=True, index_html=True):
    """Create a staged ``www`` tree under ``root`` and return it."""
    root = Path(root)
    (root / 'js').mkdir(parents=True, exist_ok=True)
    (root / 'data').mkdir(parents=True, exist_ok=True)
    (root / 'js' / 'rpg_core.js').write_text('// rpg_core\n', encoding='utf-8')
    for name, document in DATA_FILES.items():
        (root / 'data' / name).write_text(
            json.dumps(document, ensure_ascii=False), encoding='utf-8')
    if fonts:
        (root / 'fonts').mkdir(parents=True, exist_ok=True)
        (root / 'fonts' / 'mplus-1p-regular.ttf').write_bytes(BROKEN_GAME_FONT)
    if index_html:
        (root / 'index.html').write_text(INDEX_HTML, encoding='utf-8')
    return root


def build_font(path, text):
    """Write a minimal TrueType-flavoured font covering ``text`` and return it."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    characters = sorted(set(text))
    names = ['.notdef'] + [f'uni{ord(char):04X}' for char in characters]
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder(names)
    builder.setupCharacterMap({ord(char): f'uni{ord(char):04X}' for char in characters})
    builder.setupGlyf({name: TTGlyphPen(None).glyph() for name in names})
    builder.setupHorizontalMetrics({name: (500, 0) for name in names})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({'familyName': 'P2A Fixture', 'styleName': 'Regular'})
    builder.setupOS2()
    builder.setupPost()
    builder.save(str(path))
    return Path(path)


def hash_tree(root):
    digest = hashlib.sha256()
    for path in sorted(item for item in Path(root).rglob('*') if item.is_file()):
        digest.update(str(path.relative_to(root)).encode('utf-8'))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def command_codes(document):
    """Every event command code in document order."""
    codes = []

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get('code'), int) and isinstance(node.get('parameters'), list):
                codes.append(node['code'])
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(document)
    return codes
