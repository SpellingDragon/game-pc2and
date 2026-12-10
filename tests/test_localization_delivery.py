"""09.4：五引擎翻译面设备硬门（Aoi / Pasture / SRPG Studio / Artemis / Bishop）。

五台各一条具名用例（`aoi_/pasture_/srpgstudio_/artemis_/bishop_localization_face_renders_chinese_and_lands`），
负锚 `localization_unit_miss_is_fatal`；unittest 的发现要求方法名以 `test_` 开头，锚名逐字留在
方法名内（`-k` 子串命中）。每台的判定面（09-localization design D5、tasks 09.4）：
`--export-table` 只读导出 → /tmp 填标题/菜单/场景三处译文（面无可覆盖文本：界面为位图、
文案为适配器自有、或引擎态不可达，faces JSON 里该面写 `gap`+`observation`+`substitute`，
记具名缺口并以替代 face 观测，同一 substitute 键可跨多个 gap 面复用）→
`--localization-source workbook` 构建
（`CRYSIRROR_SOURCE` = 集成树）→ 安装启动 → 按 faces JSON 的可选 `navigate` 动作序列
（`keyevent`/`tap`/`sleep_ms`，经 `adb shell input`）跨过位图标题 → 断言导航后观测面的
key 命中、`missing_glyphs` 空、语言门绿 → before/after 截图与
`localization-evidence.tsv` 绑 APK/installed sha256 与日期。

三态门（沿用 05 口径）：`PC2A_DEVICE_TEST` 未设 → 具名 skip（计缺口）；设置但找不到 adb
或无在线设备 → Fatal（不是 skip）；门开且设备在线 → 实跑。游戏目录与三处面由运行者提供
（`PC2A_<ENGINE>_GAME`、`PC2A_L10N_FACES` 指向的 /tmp JSON），未设 → 具名 skip 并计缺口；
设了但不可读 → 红。测试不读游戏字节：导出与构建都走 CLI，三处面的 key/target 从 /tmp
运行期映射取（抽取器 key 只带定位，把「哪个 key 是标题」写进仓库等于复制抽取器内部知识
并把零售文本入仓）。

翻译面可观测性（宿主已定稿，`skills/pc2android/README.md`「设备可读翻译通道」）：
- `crates/crysirror-runtime/src/translation.rs` 的 `Status` 有 matched/missed/missing_glyphs
  三个计数，逐 key 证据只有 `log::info!("translation: matched <key>")` 一行；
- `crates/crysirror-mobile` 在 `Native.initialize` 安装 android_logger（tag `P2ATranslation`，
  只放行 `crysirror_runtime::translation`），该行因此逐 key 进 logcat；
- `skills/pc2android/templates/crysirror-host/.../MainActivity.java` 在暂存根存在
  `pc2android-l10n.tsv` 时把其绝对路径作为 `translation` 传给 `Native.start`；status 轮询读
  `Status.translation`，计数变化时写同 tag 一行 `matched=<n> missed=<n> missing_glyphs=<n>`，
  未挂载表的会话不写行。
本文件把硬门拆两层：构建期可证项（导出/填表/构建产物/覆盖产物解析/语言门/集成树
接口面/APK 内的产物条目）先跑完并把证据落盘；设备侧由 `device_translation_channel()` 逐项
核对宿主接线，并按上述两类行解析（计数行取最后一条为当前总数、首命中行逐 key），缺行即
按具名缺口红（不 skip、不拿标题或首句截图冒充命中）。未过项一律红并具名。
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import localization_table  # noqa: E402
from tests.temp_sweep import sweep_stale_p2a  # noqa: E402

SCRIPT = SCRIPTS / 'pc2android.py'
HOST_TEMPLATE = ROOT / 'skills' / 'pc2android' / 'templates' / 'crysirror-host'
HOST_ACTIVITY = HOST_TEMPLATE / 'app' / 'src' / 'main' / 'java' / 'org' / 'crysirror' / 'player' / 'MainActivity.java'
INTEGRATION = Path(os.environ.get('PC2A_CRYSIRROR_SOURCE') or '/tmp/wt-integration')

DEVICE_GATE = 'PC2A_DEVICE_TEST'
FACES_ENV = 'PC2A_L10N_FACES'
EVIDENCE_ENV = 'PC2A_L10N_EVIDENCE_DIR'
OVERRIDE = localization_table.OVERRIDE_NAME
PAK_MAGIC = b'PC2APAK1'
ACTIVITY = 'org.crysirror.player.MainActivity'
OBSERVE_SECONDS = 30

ENGINES = ('aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop')
GAME_ENV = {
    'aoi': 'PC2A_AOI_GAME',
    'pasture': 'PC2A_PASTURE_GAME',
    'srpgstudio': 'PC2A_SRPGSTUDIO_GAME',
    'artemis': 'PC2A_ARTEMIS_GAME',
    'bishop': 'PC2A_BISHOP_GAME',
}
# 构建身份；包名带 l10n 段，避免覆盖 05 域真机锚的安装。
BUILDS = {
    'aoi': ('AoIL10n', 'com.pc2android.l10n.aoi'),
    'pasture': ('PastureL10n', 'com.pc2android.l10n.pasture'),
    'srpgstudio': ('SrpgStudioL10n', 'com.pc2android.l10n.srpgstudio'),
    'artemis': ('ArtemisL10n', 'com.pc2android.l10n.artemis'),
    'bishop': ('BishopL10n', 'com.pc2android.l10n.bishop'),
}
EVIDENCE_COLUMNS = ('engine', 'kind', 'path', 'sha256', 'date', 'detail')
EVIDENCE_KINDS = ('apk', 'installed', 'override', 'screenshot-boot', 'screenshot-before',
                  'screenshot-after')
# 覆盖产物被放进 game.pak 时散文件已删除，APK 成员名仍证明它随包出厂（行内容以构建日志为准）。
REQUIRED_EVIDENCE = ('apk', 'installed', 'screenshot-before', 'screenshot-after')


# --- 三处翻译面（D5）与运行期映射 -----------------------------------------

def load_faces(path):
    """Read the operator face map; it lives in /tmp and never ships with the repo."""
    source = Path(path)
    document = json.loads(source.read_text(encoding='utf-8'))
    if not isinstance(document, dict):
        raise ValueError(f'face map {source} must be a JSON object keyed by engine')
    return document


def _face(engine, name, face):
    if not isinstance(face, dict):
        raise ValueError(f'{engine}: {name} face must be an object with key and target')
    key = str(face.get('key') or '').strip()
    target = str(face.get('target') or '')
    if not key:
        raise ValueError(f'{engine}: {name} face has no key')
    if not key.startswith(f'{engine}:'):
        raise ValueError(f'{engine}: {name} face key {key!r} does not carry the engine prefix')
    if not target.strip():
        raise ValueError(f'{engine}: {name} face has no target')
    return {'face': name, 'key': key, 'target': target, 'gap': '', 'observation': ''}


def _gap_face(engine, name, face, spec):
    """Resolve one missing face into its slot and the substitute face observed instead.

    The gap names why the surface carries no overridable text (``gap``), where
    the operator observes instead (``observation``) and which text face stands
    in (``substitute``). The substitute's key becomes the slot's key, so the
    substitute's translation is still asserted on the navigated screen: a gap
    records a missing surface, it never drops a third of the gate. W5-L10N14
    lifts the face restriction: any face of any engine may be a gap when the
    UI is a bitmap or adapter-owned copy (a runtime override cannot reach it)
    or the engine state is unreachable, and the reason travels with the face.
    """
    reason = str(face.get('gap') or '').strip()
    if not reason:
        raise ValueError(f'{engine}: the {name} gap needs a reason')
    observation = str(face.get('observation') or '').strip()
    substitute = face.get('substitute')
    if name == 'title' and not (observation and isinstance(substitute, dict)):
        # 09.4 之前的形状把标题的替代观测放在条目顶层；Aoi/Pasture 现存的 faces
        # JSON 就是这个形状，仍然解析。
        observation = observation or str(spec.get('observation') or '').strip()
        substitute = substitute if isinstance(substitute, dict) else spec.get('substitute')
    if not observation:
        raise ValueError(
            f'{engine}: the {name} gap needs the substitute observation note '
            '（「标题后首屏」等），否则无从核对替代观测点')
    if not isinstance(substitute, dict):
        raise ValueError(f'{engine}: the {name} gap needs a substitute face')
    observed = _face(engine, f'{name} substitute', substitute)
    return {'face': name, 'key': observed['key'], 'target': observed['target'],
            'gap': reason, 'observation': observation}


def three_faces(engine, spec):
    """Resolve the D5 triple for one engine: title, menu, scene.

    A face is either a text face ``{'key', 'target'}`` or a named gap
    ``{'gap', 'observation', 'substitute'}``: the surface carries no
    overridable text, so the substitute face is observed instead and the gap
    is recorded by name. Both forms contribute one key per slot, so all three
    slots keep one key in the matched assertion. Non-gap faces keep their own
    keys (two surfaces cannot be observed through one key), while two gaps may
    reuse one substitute key as long as each names its own observation point
    (W5-L10N14). Anything else fails by name; a fabricated translation is
    never accepted.
    """
    if engine not in ENGINES:
        raise ValueError(f'unknown engine {engine!r}')
    if not isinstance(spec, dict):
        raise ValueError(f'{engine}: face map entry must be an object')
    faces = []
    for name in ('title', 'menu', 'scene'):
        face = spec.get(name)
        if not isinstance(face, dict):
            raise ValueError(
                f'{engine}: {name} face must be an object with key and target, '
                'or a gap with observation and substitute')
        faces.append(_gap_face(engine, name, face, spec) if 'gap' in face
                     else _face(engine, name, face))
    text_keys = [face['key'] for face in faces if not face['gap']]
    gap_keys = [face['key'] for face in faces if face['gap']]
    if len(set(text_keys)) != len(text_keys) or set(text_keys) & set(gap_keys):
        raise ValueError(
            f'{engine}: the non-gap faces must name distinct keys and may not sit on a gap '
            f'substitute key, got {[face["key"] for face in faces]}')
    reused = {}
    for face in faces:
        if not face['gap']:
            continue
        notes = reused.setdefault(face['key'], set())
        if face['observation'] in notes:
            raise ValueError(
                f'{engine}: two gaps reuse the substitute key {face["key"]!r} with one '
                'observation note; each gap names its own observation point')
        notes.add(face['observation'])
    return faces


def navigate_steps(engine, spec):
    """Ordered navigation between launch and the observed frame.

    ``navigate`` is optional: a title that already shows text faces needs no
    actions, so an absent key keeps the older face maps working. Each step is
    ``[verb, …]`` — ``keyevent <code>``, ``tap [x, y]``, ``sleep_ms <ms>`` —
    and anything else fails by name rather than inventing an adb command.
    """
    raw = spec.get('navigate')
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError(f'{engine}: navigate must be a list of [verb, …] steps')
    steps = []
    for index, item in enumerate(raw):
        if not isinstance(item, list) or not item:
            raise ValueError(f'{engine}: navigate step {index} must be a non-empty list')
        verb, arguments = str(item[0]), list(item[1:])
        if verb == 'keyevent':
            if len(arguments) != 1:
                raise ValueError(f'{engine}: navigate step {index} keyevent needs one key code')
            steps.append(('input', ['keyevent', str(arguments[0])]))
        elif verb == 'tap':
            point = arguments[0] if len(arguments) == 1 else arguments
            if not isinstance(point, list) or len(point) != 2:
                raise ValueError(f'{engine}: navigate step {index} tap needs [x, y]')
            steps.append(('input', ['tap', str(point[0]), str(point[1])]))
        elif verb == 'sleep_ms':
            if len(arguments) != 1:
                raise ValueError(f'{engine}: navigate step {index} sleep_ms needs one duration')
            steps.append(('sleep', int(arguments[0])))
        else:
            raise ValueError(f'{engine}: navigate step {index} verb {verb!r} is not '
                             'keyevent/tap/sleep_ms')
    return steps


def run_navigation(device, steps, sleep=time.sleep):
    """Run the resolved steps through ``adb shell input`` in order.

    Returns the ``input`` command lines issued, so the evidence can name what
    crossed the bitmap title; a sleep step waits instead of touching the device.
    """
    issued = []
    for kind, value in steps:
        if kind == 'sleep':
            sleep(value / 1000.0)
            continue
        device.shell('input', *value)
        issued.append(['input', *value])
    return issued


def apply_faces(table, faces):
    """Fill the three targets by key and return the sources behind them.

    Fails by name when a key is not in the extracted table, when a target
    still carries source-language kana (the 09.2b gate), or when two non-gap
    faces share one source: the runtime table is keyed by source, so a shared
    source cannot carry two targets (design R12). Two gaps may stand on one
    substitute source (W5-L10N14) as long as they name one target: the slot
    holds a single row, so a second target would never render.
    """
    by_key = {entry.key: entry for entry in table.entries}
    missing = [face['key'] for face in faces if face['key'] not in by_key]
    if missing:
        raise ValueError(f'{table.engine}: these face keys are not in the exported table: {missing}')
    seen = {}
    for face in faces:
        entry = by_key[face['key']]
        if localization_table.target_leaks_source_language(entry.source, face['target']):
            raise ValueError(
                f'{table.engine}: {face["face"]} target for {face["key"]!r} still carries '
                'source-language kana: the language gate would reject it')
        previous = seen.get(entry.source)
        if previous is not None:
            if not (previous.get('gap') and face.get('gap')):
                raise ValueError(
                    f'{table.engine}: faces {previous["face"]} and {face["face"]} share one '
                    'source; the runtime table is keyed by source, so the two faces cannot '
                    'differ (design R12)')
            if previous['target'] != face['target']:
                raise ValueError(
                    f'{table.engine}: gaps {previous["face"]} and {face["face"]} reuse the '
                    f'substitute source of {face["key"]!r} with different targets; one source '
                    'carries one translation')
        seen[entry.source] = face
        entry.target = face['target']
    return list(seen)


# --- 设备侧翻译面通道探测 --------------------------------------------------

# 宿主源码里那一行写法（`Log.i("P2ATranslation", "matched=" + … + " missing_glyphs=" + …)`）。
COUNTERS_LOG = re.compile(r'Log\.[dviwe]\(\s*"P2ATranslation"\s*,\s*"matched="')
# logcat 里的定稿形状：tag P2ATranslation，正文 matched=<n> missed=<n> missing_glyphs=<n>。
COUNTERS_LINE = re.compile(
    r'P2ATranslation[^\n]*?matched=(\d+) missed=(\d+) missing_glyphs=(\d+)')


def device_translation_channel(integration=INTEGRATION, activity=HOST_ACTIVITY):
    """Report which device-readable channels exist; ``None`` means present.

    ``mount``   — the Android host passes ``Options.translation`` at all;
    ``matched`` — the runtime's per-key ``translation: matched <key>`` line
                  reaches logcat (needs the Android log sink);
    ``counters``— the host writes the one ``P2ATranslation`` count line
                  ``matched=<n> missed=<n> missing_glyphs=<n>``.
    Everything else is a named gap, never an assumed capability.
    """
    activity = Path(activity)
    host = activity.read_text(encoding='utf-8', errors='replace') if activity.is_file() else ''
    mount = None
    if '"translation"' not in host:
        mount = ('宿主 Native.start 的选项不含 translation：设备端没有挂载 '
                 f'{OVERRIDE} 的入口（{activity}）')
    mobile = Path(integration) / 'crates' / 'crysirror-mobile' / 'Cargo.toml'
    mobile_text = mobile.read_text(encoding='utf-8', errors='replace') if mobile.is_file() else ''
    matched = None
    if 'android_logger' not in mobile_text:
        matched = ('Rust 侧没有 Android log sink（crysirror-mobile 未声明 android_logger），'
                   '`translation: matched <key>` 不进 logcat')
    counters = None
    if not COUNTERS_LOG.search(host):
        counters = ('宿主 status 轮询没有写 tag P2ATranslation 的计数行 '
                    '（`Log.i("P2ATranslation", "matched=" … "missing_glyphs=")`）：'
                    'Status.translation 不进 logcat 或状态层')
    return {'mount': mount, 'matched': matched, 'counters': counters}


def matched_keys_from_logcat(text):
    """Keys the runtime logged as matched, one line each (09.2a, bounded at 1024).

    The sink is the `P2ATranslation` android_logger tag, so the body is the
    runtime's own `translation: matched <key>` line; untagged lines are other
    processes' noise and never count as evidence.
    """
    return {match.strip() for match in
            re.findall(r'P2ATranslation[^\n]*translation: matched (\S+)', text or '')}


def counters_from_logcat(text):
    """``Status.translation`` counters as the host's one logcat line renders them.

    `MainActivity` writes tag `P2ATranslation` body `matched=<n> missed=<n>
    missing_glyphs=<n>` on every counter change, so the last line is the
    current total (a Java `JSONObject.toString()` never enters this path).
    No line means the table was not mounted: `None`, never a zero.
    """
    found = None
    for match in COUNTERS_LINE.finditer(text or ''):
        found = match
    if found is None:
        return None
    return {name: int(value) for name, value in
            zip(('matched', 'missed', 'missing_glyphs'), found.groups())}


def translation_face_failure(matched_keys, counters, keys):
    """Named reason the face gate is red, or ``None`` when it passes.

    Every key must be in ``matched`` (a gap face contributes its substitute's
    key): the runtime replaces only text it actually receives, so an absent key
    means the face was never submitted or was submitted unchanged. A key in
    ``matched`` is by construction not in ``missed`` — translation.rs logs one
    line per matched key and only counts misses, so the matched set is the only
    per-key evidence available. ``missing_glyphs`` non-zero marks the rendered
    string red. The counts travel in the verdict so the run's missed total is
    read from the same evidence, and a miss of table-external text (a speaker
    name, a version string) is not judged as a face failure. Never returns
    ``None`` on incomplete evidence.
    """
    counts = counters or {}
    shown = (f"matched={counts.get('matched', '?')} missed={counts.get('missed', '?')} "
             f"missing_glyphs={counts.get('missing_glyphs', '?')}")
    missing_glyphs = int(counts.get('missing_glyphs') or 0)
    absent = [key for key in keys if key not in set(matched_keys or ())]
    if missing_glyphs:
        return f'{shown}：译文里有字体未覆盖的字形'
    if absent:
        return f'{shown}：matched 不含 {absent}：三处翻译面未全部命中（该面没有被提交或未替换）'
    return None


# --- 证据行（localization-evidence.tsv） -----------------------------------

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _today():
    return datetime.date.today().isoformat()


def artifact_rows(engine, artifacts, date=None, notes=None):
    """Evidence rows for the artifacts a run judged; each binds sha256 and date."""
    day = date or _today()
    notes = notes or {}
    rows = []
    for kind in EVIDENCE_KINDS:
        path = artifacts.get(kind)
        if path is None:
            continue
        rows.append((engine, kind, str(Path(path)), sha256_file(path), day, notes.get(kind, '')))
    return rows


def gap_row(engine, detail, date=None):
    """A named gap: the run could not observe this item, so it is not a pass."""
    return (engine, 'gap', '-', '-', date or _today(), detail)


def write_evidence(path, rows):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    lines = ['\t'.join(EVIDENCE_COLUMNS)]
    for row in rows:
        cells = [str(cell).replace('\t', ' ').replace('\n', ' ').replace('\r', ' ')
                 for cell in row]
        lines.append('\t'.join(cells))
    destination.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return destination


def read_evidence(path):
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    if not lines:
        raise RuntimeError(f'evidence {path} is empty')
    header = tuple(lines[0].split('\t'))
    if header != EVIDENCE_COLUMNS:
        raise RuntimeError(f'evidence {path} header {header} != {EVIDENCE_COLUMNS}')
    rows = []
    for line in lines[1:]:
        if not line.strip():
            continue
        cells = line.split('\t')
        if len(cells) != len(EVIDENCE_COLUMNS):
            raise RuntimeError(f'evidence {path} row has {len(cells)} cells: {line!r}')
        rows.append(dict(zip(EVIDENCE_COLUMNS, cells)))
    return rows


def evidence_failures(rows):
    """Named reasons the evidence cannot bind the build it judged (empty = bound)."""
    problems = []
    by_kind = {}
    for row in rows:
        by_kind.setdefault(row['kind'], []).append(row)
        if row['kind'] == 'gap':
            if not row['detail'].strip():
                problems.append('gap row has no reason')
            continue
        if not re.fullmatch(r'[0-9a-f]{64}', row['sha256']):
            problems.append(f"{row['kind']} row carries no sha256: {row['path']}")
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', row['date']):
            problems.append(f"{row['kind']} row carries no date: {row['path']}")
    for kind in REQUIRED_EVIDENCE:
        if kind not in by_kind:
            problems.append(f'evidence has no {kind} row')
    apk = by_kind.get('apk') or []
    installed = by_kind.get('installed') or []
    if apk and installed and apk[0]['sha256'] != installed[0]['sha256']:
        problems.append('installed base.apk sha256 differs from the built APK sha256')
    return problems


# --- 构建期可证项 ----------------------------------------------------------

def _read_exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise RuntimeError('asset pak header is truncated')
    return data


def apk_override_members(apk):
    """Where the override artifact sits inside a built APK.

    A loose ``assets/game/pc2android-l10n.tsv`` or an entry name in the
    ``assets/game.pak`` header (names and sizes are plain, the payload is one
    zstd stream, so the header alone answers whether the table shipped).
    """
    found = set()
    with zipfile.ZipFile(apk) as archive:
        names = set(archive.namelist())
        loose = f'assets/game/{OVERRIDE}'
        if loose in names:
            found.add(loose)
        pak = 'assets/game.pak'
        if pak in names:
            with archive.open(pak) as stream:
                if _read_exact(stream, len(PAK_MAGIC)) != PAK_MAGIC:
                    raise RuntimeError(f'{apk} assets/game.pak is not a {PAK_MAGIC.decode()} container')
                _version, count = struct.unpack('<II', _read_exact(stream, 8))
                for _ in range(count):
                    (length,) = struct.unpack('<H', _read_exact(stream, 2))
                    name = _read_exact(stream, length).decode('utf-8')
                    _read_exact(stream, 8)
                    if name == OVERRIDE:
                        found.add(f'{pak}:{name}')
    return found


SURFACES = {
    'Options.translation': ('crates/crysirror-desktop/src/app/embedded.rs',
                            'pub translation: Option<PathBuf>'),
    'Status.translation': ('crates/crysirror-desktop/src/app/embedded.rs',
                           'pub translation: Option<crysirror_runtime::translation::Status>'),
    'install_translation_override': ('crates/crysirror-desktop/src/app/embedded.rs',
                                     'install_translation_override'),
    'matched key log line': ('crates/crysirror-runtime/src/translation.rs',
                             'translation: matched'),
    'missing glyph counter': ('crates/crysirror-runtime/src/translation.rs',
                              'missing_glyphs'),
}


def integration_surfaces(root):
    """The interface a built tree must carry for the translation face to exist."""
    root = Path(root)
    present = {}
    for name, (relative, needle) in SURFACES.items():
        path = root / relative
        present[name] = path.is_file() and needle in path.read_text(encoding='utf-8', errors='replace')
    return present


def clone_game(game, destination):
    """Clone the game tree so the filled table never touches the original bytes.

    APFS clones (``cp -c``) share extents, so a multi-GB tree stays cheap; any
    other filesystem falls back to a full copy. Only the clone is written.
    """
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == 'darwin' and shutil.which('cp'):
        result = subprocess.run(['cp', '-c', '-R', str(game), str(destination)],
                                capture_output=True, text=True)
        if result.returncode == 0:
            return destination
        shutil.rmtree(destination, ignore_errors=True)
    shutil.copytree(game, destination)
    return destination


def top_level_stamp(root):
    """Stat-only fingerprint: the run must not rewrite the original game tree."""
    root = Path(root)
    return sorted(
        (entry.name, entry.stat().st_size, entry.stat().st_mtime_ns)
        for entry in root.iterdir()
    )


def run_cli(arguments, log_path, timeout=1800):
    """One pc2android CLI call with ``CRYSIRROR_SOURCE`` bound to the integration tree."""
    command = [sys.executable, str(SCRIPT)] + [str(item) for item in arguments]
    env = dict(os.environ)
    env['CRYSIRROR_SOURCE'] = str(INTEGRATION)
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, env=env)
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).write_text(
        f'$ {" ".join(command)}\n\n[stdout]\n{result.stdout}\n[stderr]\n{result.stderr}\n',
        encoding='utf-8')
    return result


def apk_from_log(result, out, name):
    for line in result.stdout.splitlines():
        if line.startswith('APK='):
            return Path(line.split('=', 1)[1].strip())
    candidate = Path(out) / f'{name}-CrySirror.apk'
    return candidate if candidate.is_file() else None


def evidence_dir(engine):
    configured = os.environ.get(EVIDENCE_ENV)
    path = (Path(configured) / engine) if configured \
        else Path(tempfile.mkdtemp(prefix=f'p2a-l10n-{engine}-'))
    path.mkdir(parents=True, exist_ok=True)
    return path


class Device:
    """One adb entry point so every device command shares the timeout and failure text."""

    def __init__(self, test, adb):
        self.test = test
        serial = os.environ.get('PC2A_DEVICE_SERIAL')
        self.prefix = [adb] + (['-s', serial] if serial else [])

    def run(self, *arguments, check=True, timeout=180):
        result = subprocess.run(self.prefix + [str(item) for item in arguments],
                                capture_output=True, text=True, timeout=timeout)
        if check and result.returncode != 0:
            self.test.fail(
                f'adb {" ".join(str(item) for item in arguments)} 失败'
                f'（exit {result.returncode}）：{result.stderr.strip()[-500:]}')
        return result

    def shell(self, *arguments, **options):
        return self.run('shell', *arguments, **options)

    def screencap(self, path):
        result = subprocess.run(self.prefix + ['exec-out', 'screencap', '-p'],
                                capture_output=True, timeout=120)
        self.test.assertEqual(0, result.returncode, 'adb screencap 失败')
        self.test.assertGreater(len(result.stdout), 1024, 'adb screencap 输出过小，不是完整屏幕')
        Path(path).write_bytes(result.stdout)
        return Path(path)

    def focus(self):
        output = self.shell('dumpsys', 'window', check=False).stdout
        match = re.search(r'mCurrentFocus=([^\n]*)', output)
        return match.group(1).strip() if match else ''

    def pid(self, package):
        match = re.search(r'\d+', self.shell('pidof', package, check=False).stdout or '')
        return int(match.group()) if match else 0

    def pull_installed(self, package, target):
        paths = self.shell('pm', 'path', package).stdout
        candidates = [line.split(':', 1)[1].strip()
                      for line in paths.splitlines() if line.startswith('package:')]
        base = next((path for path in candidates if path.endswith('base.apk')), None)
        self.test.assertIsNotNone(base, f'pm path 未返回 base.apk：{paths}')
        self.run('pull', base, str(target), timeout=900)
        self.test.assertTrue(Path(target).is_file(), '未取回设备上的 base.apk')
        return Path(target)


class TestLocalizationDeliveryFaces(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-l10n-delivery-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _device(self):
        if not os.environ.get(DEVICE_GATE):
            self.skipTest(
                f'{DEVICE_GATE} 未设置：翻译面设备硬门跳过（计缺口；设置后缺 adb/设备是 '
                'Fatal，不是 Skip）')
        adb = shutil.which('adb')
        if adb is None:
            self.fail(f'{DEVICE_GATE}=1 但找不到 adb：有门缺设备是 Fatal，不是 Skip')
        devices = subprocess.run([adb, 'devices'], capture_output=True, text=True).stdout
        if '\tdevice' not in devices:
            self.fail(f'{DEVICE_GATE}=1 但 adb devices 无在线设备：有门缺设备是 Fatal，不是 Skip')
        return adb

    def _fixture(self, engine):
        game = os.environ.get(GAME_ENV[engine])
        if not game:
            self.skipTest(
                f'{GAME_ENV[engine]} 未设置：{engine} 翻译面设备轮缺游戏目录（计缺口）')
        game = Path(game)
        if not game.is_dir():
            self.fail(f'{GAME_ENV[engine]}={game} 不是目录')
        faces = os.environ.get(FACES_ENV)
        if not faces:
            self.skipTest(
                f'{FACES_ENV} 未设置：缺 {engine} 的标题/菜单/场景 key 与 target 运行期映射（计缺口）')
        path = Path(faces)
        if not path.is_file():
            self.fail(f'{FACES_ENV}={path} 不存在')
        spec = load_faces(path).get(engine)
        if not isinstance(spec, dict):
            self.fail(f'{path} 没有 {engine} 的面条目')
        return game, spec

    def _localization_face(self, engine):
        adb = self._device()
        game, spec = self._fixture(engine)
        faces = three_faces(engine, spec)
        steps = navigate_steps(engine, spec)
        evidence = evidence_dir(engine)
        before_stamp = top_level_stamp(game)
        # 1) 只读导出：先克隆，填表不得写原始游戏目录。
        clone = clone_game(game, self.tmp / f'{engine}-source')
        exported = self.tmp / f'{engine}-table.tsv'
        result = run_cli(['--source', clone, '--localization-engine', engine,
                          '--localization-source', 'workbook',
                          '--export-table', exported], evidence / 'export.log')
        self.assertEqual(0, result.returncode,
                         f'--export-table 失败（日志 {evidence / "export.log"}）：'
                         f'{result.stderr[-800:]}')
        table = localization_table.read_table(exported)
        self.assertEqual(engine, table.engine,
                         f'导出的标准表 engine={table.engine!r}，不是 {engine}')
        apply_faces(table, faces)
        workbook = clone / 'pc2android-l10n-workbook.tsv'
        localization_table.write_table(workbook, table)
        refilled = localization_table.read_table(workbook)
        self.assertEqual(3, refilled.filled_count(), '填进克隆树的表不是恰好三处译文')
        found = localization_table.find_table(clone)
        self.assertIsNotNone(found, f'克隆树 {clone} 里找不到填好的标准表')
        self.assertEqual(workbook.resolve(), Path(found[0]).resolve(),
                         '标准表发现器选中的不是填好的克隆树表：构建会按别的表填译文')
        # 2) workbook 路线构建：覆盖产物落 staged 游戏根，原始档案零改写。
        name, package = BUILDS[engine]
        out = evidence / 'build'
        result = run_cli(
            ['--engine', 'crysirror', '--source', clone, '--out', out, '--name', name,
             '--application-id', package, '--localization-engine', engine,
             '--localization-source', 'workbook', '--fresh'],
            evidence / 'build.log', timeout=5400)
        self.assertEqual(0, result.returncode,
                         f'APK 构建失败（日志 {evidence / "build.log"}）：\n'
                         f'{result.stdout[-1500:]}\n{result.stderr[-1500:]}')
        self.assertIn(f'wrote 3 translated row(s) into {OVERRIDE}', result.stdout,
                      f'构建日志没有写出三行覆盖产物：{result.stdout[-800:]}')
        self.assertNotIn('override language gate cleared', result.stdout,
                         '语言门清空了 target：译文没通过语言门，不得带病上机')
        apk = apk_from_log(result, out, name)
        self.assertIsNotNone(apk, f'构建日志没有 APK= 行，且 {out} 下没有 {name}-CrySirror.apk')
        self.assertTrue(apk.is_file(), f'构建产物不存在：{apk}')
        members = apk_override_members(apk)
        self.assertTrue(
            members,
            f'APK 里没有 {OVERRIDE}：assets/game 散文件与 game.pak 头都找不到它')
        staged = out / '.crysirror-work' / 'crysirror-android' / 'app' / 'src' / 'main' \
            / 'assets' / 'game' / OVERRIDE
        notes = {'apk': f'--localization-source workbook（{engine}）构建产物',
                 'installed': 'adb pm path 拉回的 base.apk；sha256 须等于 APK',
                 'override': f'staged 覆盖产物；APK 成员 {sorted(members)[0]}',
                 'screenshot-boot': '安装并清数据后的启动前帧（launcher）；与观测帧比对证明已切到播放器',
                 'screenshot-before': '启动并按 navigate 跨过位图面后的观测帧：三面断言在此刻',
                 'screenshot-after': '断言后复拍'}
        tsv = evidence / 'localization-evidence.tsv'
        if staged.is_file():
            parsed = localization_table.read_override_artifact(staged)
            self.assertEqual(engine, parsed.engine)
            self.assertEqual(3, len(parsed.entries), '覆盖产物不是三行')
            for entry in parsed.entries:
                self.assertFalse(
                    localization_table.target_leaks_source_language(entry.source, entry.target),
                    f'覆盖产物 {entry.key!r} 的 target 仍有源语言假名')
        # 3) 构建期可证项：集成树必须带着 09.2a 的接口面。
        surfaces = integration_surfaces(INTEGRATION)
        absent = sorted(item for item, present in surfaces.items() if not present)
        self.assertEqual([], absent,
                         f'集成树 {INTEGRATION} 缺翻译面接口 {absent}：'
                         'CRYSIRROR_SOURCE 不是带 09.2a 的树')
        # 4) 设备轮（09.4 顺序）：安装 → 启动 → navigate 跨过位图面 → before 截图
        #    → 三面断言 → after 截图 → 证据行。断言前先落盘证据：README 要求
        #    「基线红 → 当前绿」成对证据，红也须留下本次构建的绑定记录。
        device = Device(self, adb)
        install = device.run('install', '-r', apk, timeout=5400)
        self.assertIn('Success', install.stdout, f'adb install 未返回 Success：{install.stdout}')
        device.shell('pm', 'clear', package, check=False)
        device.shell('am', 'force-stop', package, check=False)
        device.screencap(evidence / 'screen-boot.png')
        started = time.time()
        device.shell('am', 'start', '-W', '-n', f'{package}/{ACTIVITY}', timeout=300)
        self._await_foreground(device, package, evidence)
        issued = run_navigation(device, steps)
        time.sleep(OBSERVE_SECONDS)
        device.screencap(evidence / 'screen-before.png')
        pid = device.pid(package)
        self.assertTrue(pid, '会话开始后进程已退出，无法保留 logcat')
        logcat = device.run('logcat', '-d', f'--pid={pid}', check=False, timeout=180).stdout
        (evidence / 'logcat.txt').write_text(logcat[-200000:], encoding='utf-8')
        self.assertNotIn('FATAL EXCEPTION', logcat, '本进程 logcat 出现 FATAL EXCEPTION')
        installed = device.pull_installed(package, evidence / 'installed-base.apk')
        artifacts = {
            'apk': apk,
            'installed': installed,
            'screenshot-boot': evidence / 'screen-boot.png',
            'screenshot-before': evidence / 'screen-before.png',
        }
        rows = []
        if staged.is_file():
            artifacts['override'] = staged
        rows += artifact_rows(engine, artifacts, notes=notes)
        channel = device_translation_channel()
        gaps = [(item, reason) for item, reason in channel.items() if reason]
        rows += [gap_row(engine, f'{item}: {reason}') for item, reason in gaps]
        rows += [gap_row(engine,
                         f'{face["face"]}: {face["gap"]}；替代观测「{face["observation"]}」'
                         f'→ {face["key"]}')
                 for face in faces if face['gap']]
        if not staged.is_file():
            rows.append(gap_row(
                engine,
                f'override: {OVERRIDE} 已进 game.pak（成员名在场），散文件被移除：'
                '没有 zstd 读取器时无法照抄产物字节，行内容以构建日志为准'))
        matched = matched_keys_from_logcat(logcat)
        counters = counters_from_logcat(logcat)
        shown = (f"matched={counters['matched']} missed={counters['missed']} "
                 f"missing_glyphs={counters['missing_glyphs']}" if counters
                 else 'matched=? missed=? missing_glyphs=?（logcat 无 P2ATranslation 计数行）')
        if gaps:
            # 通道缺口先说通道：观察不到就先报具名缺口，不拿「matched 不含」冒充面没落位。
            failure = ('设备硬门未过（具名缺口，不 skip 也不拿截图冒充命中）：'
                       + '；'.join(f'{item}: {reason}' for item, reason in gaps))
        elif counters is None:
            failure = f'logcat 无 P2ATranslation 计数行：{OVERRIDE} 未挂载或状态层不可读'
        else:
            failure = translation_face_failure(matched, counters,
                                               [face['key'] for face in faces])
        print(f'\n{engine} 翻译面证据：{evidence}\n'
              f'  APK={apk} sha256={sha256_file(apk)}\n'
              f'  installed={installed} sha256={sha256_file(installed)}\n'
              f'  navigate={" → ".join(" ".join(step) for step in issued) or "无"}\n'
              f'  观测帧 {evidence / "screen-before.png"} 判定：{failure or "pass"}（{shown}）\n'
              f'  boot+navigate+assert={time.time() - started:.0f}s')
        try:
            self.assertIsNone(failure, f'{engine} 翻译面红：{failure}；证据 {evidence}')
            self.assertNotEqual(
                sha256_file(evidence / 'screen-boot.png'),
                sha256_file(evidence / 'screen-before.png'),
                '启动（含 navigate）后的观测帧与启动前相同：屏幕没有切到观测面')
        finally:
            # 红也落盘：after 帧与证据行是本轮构建的绑定记录（README 成对证据）。
            device.screencap(evidence / 'screen-after.png')
            rows += artifact_rows(engine, {'screenshot-after': evidence / 'screen-after.png'},
                                  notes=notes)
            tsv = write_evidence(tsv, rows)
        problems = evidence_failures(read_evidence(tsv))
        self.assertEqual([], problems, f'证据 {tsv} 不能绑定本次构建：{problems}')
        self.assertEqual(before_stamp, top_level_stamp(game), '运行改写了原始游戏目录')

    def _await_foreground(self, device, package, evidence, deadline_seconds=180):
        deadline = time.time() + deadline_seconds
        focus = ''
        while time.time() < deadline:
            focus = device.focus()
            if package in focus:
                return
            time.sleep(2)
        device.screencap(evidence / 'screen-foreground-failure.png')
        self.fail(f'等待 {package} 成为前台 Activity 超时，当前焦点：{focus or "无"}')

    def test_aoi_localization_face_renders_chinese_and_lands(self):
        self._localization_face('aoi')

    def test_pasture_localization_face_renders_chinese_and_lands(self):
        self._localization_face('pasture')

    def test_srpgstudio_localization_face_renders_chinese_and_lands(self):
        self._localization_face('srpgstudio')

    def test_artemis_localization_face_renders_chinese_and_lands(self):
        self._localization_face('artemis')

    def test_bishop_localization_face_renders_chinese_and_lands(self):
        self._localization_face('bishop')


class TestLocalizationDeliveryUnit(unittest.TestCase):
    """无需设备的一层：面选择/填表、证据行、APK 产物定位、接口面、三态门。"""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-l10n-unit-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _table(self, engine, count=5, sources=None):
        sources = sources or [f'テスト{index}' for index in range(count)]
        return localization_table.LocalizationTable(
            engine=engine,
            entries=[localization_table.TableEntry(f'{engine}:unit#{index}', source)
                     for index, source in enumerate(sources)],
        )

    def test_face_map_selects_three_keys_and_keeps_the_bitmap_title_gap(self):
        table = self._table('aoi')
        keys = [entry.key for entry in table.entries]
        spec = {
            'observation': '标题后首屏 MessageWnd 提示窗',
            'title': {'gap': '标题菜单是 tit_a01..a04.iph 位图，无文本面'},
            'substitute': {'key': keys[0], 'target': '要不要看开场动画？'},
            'menu': {'key': keys[1], 'target': '看'},
            'scene': {'key': keys[2], 'target': '……'},
        }
        faces = three_faces('aoi', spec)
        self.assertEqual(['title', 'menu', 'scene'], [face['face'] for face in faces])
        self.assertEqual(keys[0], faces[0]['key'], '缺口面以 substitute 的 key 占位参与断言')
        self.assertEqual('标题菜单是 tit_a01..a04.iph 位图，无文本面', faces[0]['gap'])
        self.assertEqual('标题后首屏 MessageWnd 提示窗', faces[0]['observation'])
        self.assertEqual(['', ''], [face['gap'] for face in faces[1:]], '文本面不留缺口标记')
        self.assertEqual(3, len(apply_faces(table, faces)))
        self.assertEqual(3, table.filled_count())
        self.assertEqual('', table.entries[3].target, '面外的行不得被填')
        srpg = [entry.key for entry in self._table('srpgstudio').entries]
        text_title = {
            'title': {'key': srpg[0], 'target': '标题'},
            'menu': {'key': srpg[1], 'target': '读档'},
            'scene': {'key': srpg[2], 'target': '正文'},
        }
        self.assertEqual(['title', 'menu', 'scene'],
                         [face['face'] for face in three_faces('srpgstudio', text_title)])

    def test_face_map_takes_a_bitmap_menu_gap_for_any_engine(self):
        table = self._table('srpgstudio')
        keys = [entry.key for entry in table.entries]
        spec = {
            'title': {'key': keys[0], 'target': '标题'},
            'menu': {'gap': '菜单标签是位图，无文本面',
                     'observation': '菜单打开后的说明行',
                     'substitute': {'key': keys[1], 'target': '读档'}},
            'scene': {'key': keys[2], 'target': '正文'},
        }
        faces = three_faces('srpgstudio', spec)
        self.assertEqual(['', '菜单标签是位图，无文本面', ''],
                         [face['gap'] for face in faces], '缺口可落在菜单面，不限标题')
        self.assertEqual(keys[1], faces[1]['key'], '菜单缺口同样以 substitute 占位')
        self.assertEqual(3, len(apply_faces(table, faces)), '缺口面照常填译文')
        with self.assertRaisesRegex(ValueError, 'observation'):
            three_faces('srpgstudio', dict(spec, menu={
                'gap': '位图', 'substitute': {'key': keys[1], 'target': '读档'}}))
        with self.assertRaisesRegex(ValueError, 'substitute'):
            three_faces('srpgstudio', dict(spec, menu={'gap': '位图', 'observation': '说明行'}))
        with self.assertRaisesRegex(ValueError, 'needs a reason'):
            three_faces('srpgstudio', dict(spec, menu={'gap': '  ', 'observation': '说明行',
                                                       'substitute': {'key': keys[1],
                                                                      'target': '读档'}}))

    def test_navigate_actions_resolve_to_ordered_adb_input_commands(self):
        steps = navigate_steps('pasture', {'navigate': [
            ['keyevent', '66'], ['sleep_ms', 2000], ['tap', [1000, 700]]]})
        self.assertEqual([('input', ['keyevent', '66']), ('sleep', 2000),
                          ('input', ['tap', '1000', '700'])], steps)
        self.assertEqual([], navigate_steps('aoi', {}), '缺省无导航：现有面映射向后兼容')

        class FakeAdb:
            def __init__(self):
                self.shells = []

            def shell(self, *arguments):
                self.shells.append(list(arguments))

        adb, slept = FakeAdb(), []
        commands = run_navigation(adb, steps, sleep=slept.append)
        self.assertEqual([['input', 'keyevent', '66'], ['input', 'tap', '1000', '700']], commands)
        self.assertEqual(commands, adb.shells, '每步经 device.shell 走 adb shell input')
        self.assertEqual([2.0], slept, 'sleep_ms 只等待，不发 adb 命令')

    def test_navigate_rejects_unknown_verbs_and_malformed_steps(self):
        with self.assertRaisesRegex(ValueError, 'keyevent/tap/sleep_ms'):
            navigate_steps('pasture', {'navigate': [['swipe', [1, 2, 3, 4]]]})
        with self.assertRaisesRegex(ValueError, 'tap needs'):
            navigate_steps('pasture', {'navigate': [['tap', [1000]]]})
        with self.assertRaisesRegex(ValueError, 'non-empty list'):
            navigate_steps('pasture', {'navigate': ['keyevent']})
        with self.assertRaisesRegex(ValueError, 'must be a list'):
            navigate_steps('pasture', {'navigate': 'keyevent 66'})

    def test_face_maps_target_the_command_layout_and_rewritten_title_rows(self):
        """09.4 三台漂移面：srpg 命令布局键、bishop 重写标题键、artemis 点按导航。

        srpg 的标题菜单是命令布局表的三条标签（#cmd:<layout>:<index>），
        bishop 的标题菜单是适配器自有文案（#ui:<ordinal>），两者都是运行时
        真实提交的整行文本；artemis 的标题是位图按钮，进入游戏要一次点按
        再按键推进。三种形状都必须走同一套解析/填表/导航。
        """
        srpg = localization_table.LocalizationTable(engine='srpgstudio', entries=[
            localization_table.TableEntry('srpgstudio:data.dts#cmd:0:0', 'めにゅー一'),
            localization_table.TableEntry('srpgstudio:data.dts#cmd:0:1', 'めにゅー二'),
            localization_table.TableEntry('srpgstudio:data.dts#rec:b140', 'やめて――ッ！！'),
        ])
        srpg_spec = {
            'title': {'key': 'srpgstudio:data.dts#cmd:0:0', 'target': '重新开始'},
            'menu': {'key': 'srpgstudio:data.dts#cmd:0:1', 'target': '继续游戏'},
            'scene': {'key': 'srpgstudio:data.dts#rec:b140', 'target': '住手——！！'},
            'navigate': [['sleep_ms', 90000], ['keyevent', 66], ['sleep_ms', 5000]],
        }
        srpg_faces = three_faces('srpgstudio', srpg_spec)
        self.assertEqual([face['gap'] for face in srpg_faces], ['', '', ''])
        self.assertEqual(3, len(apply_faces(srpg, srpg_faces)))
        self.assertEqual(3, srpg.filled_count())
        self.assertEqual(
            [('sleep', 90000), ('input', ['keyevent', '66']), ('sleep', 5000)],
            navigate_steps('srpgstudio', srpg_spec))
        bishop = localization_table.LocalizationTable(engine='bishop', entries=[
            localization_table.TableEntry('bishop:#ui:0', '▶ 开始'),
            localization_table.TableEntry('bishop:#ui:1', '  读取'),
            localization_table.TableEntry('bishop:bsxx.dat#msg:36939', '一行目'),
        ])
        bishop_spec = {
            'title': {'key': 'bishop:#ui:0', 'target': '▶ 开始游戏'},
            'menu': {'key': 'bishop:#ui:1', 'target': '  读取进度'},
            'scene': {'key': 'bishop:bsxx.dat#msg:36939', 'target': '正文'},
            'navigate': [['sleep_ms', 30000], ['keyevent', 66], ['sleep_ms', 5000]],
        }
        bishop_faces = three_faces('bishop', bishop_spec)
        self.assertEqual(['', '', ''], [face['gap'] for face in bishop_faces],
                         '重写标题的 #ui 行是文本面，不再按缺口记')
        self.assertEqual(3, len(apply_faces(bishop, bishop_faces)))
        self.assertEqual(3, bishop.filled_count())
        artemis = navigate_steps('artemis', {'navigate': [
            ['sleep_ms', 75000], ['tap', [850, 991]], ['sleep_ms', 2500],
            ['keyevent', 66], ['sleep_ms', 2500], ['keyevent', 66], ['sleep_ms', 2500]]})
        self.assertEqual(
            [('sleep', 75000), ('input', ['tap', '850', '991']), ('sleep', 2500),
             ('input', ['keyevent', '66']), ('sleep', 2500),
             ('input', ['keyevent', '66']), ('sleep', 2500)], artemis)

    def test_face_map_rejects_a_gap_without_note_or_a_shared_key(self):
        keys = [entry.key for entry in self._table('pasture').entries]
        with self.assertRaisesRegex(ValueError, 'substitute'):
            three_faces('pasture', {'title': {'gap': '位图'}, 'observation': '首屏',
                                    'menu': {'key': keys[0], 'target': '读'},
                                    'scene': {'key': keys[1], 'target': '正文'}})
        with self.assertRaisesRegex(ValueError, 'distinct keys'):
            three_faces('pasture', {'title': {'gap': '位图'}, 'observation': '首屏',
                                    'substitute': {'key': keys[0], 'target': '看'},
                                    'menu': {'key': keys[1], 'target': '读'},
                                    'scene': {'key': keys[1], 'target': '正文'}})

    def test_face_map_takes_a_gap_on_any_engine_and_face_with_a_reused_substitute(self):
        """①任一引擎任一 face 可 gap（含 substitute 复用），W5-L10N14。"""
        for engine in ENGINES:
            table = self._table(engine, count=4)
            keys = [entry.key for entry in table.entries]
            for gap_name in ('title', 'menu', 'scene'):
                spec = {name: {'key': keys[index], 'target': f'译文{index}'}
                        for index, name in enumerate(('title', 'menu', 'scene'))}
                spec[gap_name] = {
                    'gap': f'{gap_name} 是位图/适配器自有文案，运行时覆盖命不中',
                    'observation': f'{gap_name} 后的首屏',
                    'substitute': {'key': keys[3], 'target': '替代观测'},
                }
                faces = three_faces(engine, spec)
                slots = {face['face']: face for face in faces}
                self.assertEqual(f'{gap_name} 是位图/适配器自有文案，运行时覆盖命不中',
                                 slots[gap_name]['gap'])
                self.assertEqual(keys[3], slots[gap_name]['key'],
                                 f'{engine} 的 {gap_name} 缺口以 substitute 键占位')
                self.assertEqual(f'{gap_name} 后的首屏', slots[gap_name]['observation'])
                self.assertEqual(3, len(apply_faces(table, faces)))
        table = self._table('bishop', count=4)
        keys = [entry.key for entry in table.entries]
        reused = {'gap': '标题是适配器重写的自有文案',
                  'observation': '标题后首屏对话行',
                  'substitute': {'key': keys[0], 'target': '欢迎回来'}}
        spec = {'title': dict(reused),
                'menu': dict(reused, observation='菜单打开后的说明行'),
                'scene': {'key': keys[1], 'target': '正文'}}
        faces = three_faces('bishop', spec)
        self.assertEqual([keys[0], keys[0], keys[1]], [face['key'] for face in faces],
                         '同一 substitute 键跨两个 gap 面复用')
        self.assertEqual(2, len(apply_faces(table, faces)), '两个缺口面共用一条 substitute 源')
        self.assertEqual(2, table.filled_count())
        with self.assertRaisesRegex(ValueError, 'own observation point'):
            three_faces('bishop', dict(spec, menu=dict(reused)))
        different = three_faces('bishop', dict(spec, menu=dict(
            reused, observation='菜单打开后的说明行',
            substitute={'key': keys[0], 'target': '请看'})))
        with self.assertRaisesRegex(ValueError, 'one source carries one translation'):
            apply_faces(table, different)

    def test_face_map_and_fill_still_reject_a_shared_source_between_text_faces(self):
        """②非 gap 面同源仍拒（R12）：放宽只针对 gap 面。"""
        table = self._table('srpgstudio', sources=['テスト', 'テスト', '本文'])
        keys = [entry.key for entry in table.entries]
        with self.assertRaisesRegex(ValueError, 'distinct keys'):
            three_faces('srpgstudio', {'title': {'key': keys[0], 'target': '标题'},
                                       'menu': {'key': keys[0], 'target': '读档'},
                                       'scene': {'key': keys[2], 'target': '正文'}})
        with self.assertRaisesRegex(ValueError, 'may not sit on a gap'):
            three_faces('srpgstudio', {'title': {'gap': '位图', 'observation': '首屏',
                                                 'substitute': {'key': keys[0], 'target': '读档'}},
                                       'menu': {'key': keys[0], 'target': '读档'},
                                       'scene': {'key': keys[2], 'target': '正文'}})
        with self.assertRaisesRegex(ValueError, 'share one source'):
            apply_faces(table, [{'face': 'title', 'key': keys[0], 'target': '标题'},
                                {'face': 'scene', 'key': keys[1], 'target': '正文'}])

    def test_face_map_keeps_the_gap_reason_and_observation_required(self):
        """③gap 缺 observation/reason（或 substitute）仍拒，错误具名。"""
        for engine in ENGINES:
            keys = [entry.key for entry in self._table(engine).entries]
            base = {'title': {'key': keys[3], 'target': '标题'},
                    'scene': {'key': keys[2], 'target': '正文'}}
            for broken, pattern in (
                    ({'gap': '   ', 'observation': '首屏',
                      'substitute': {'key': keys[0], 'target': '看'}}, 'needs a reason'),
                    ({'gap': '位图', 'substitute': {'key': keys[0], 'target': '看'}},
                     'observation'),
                    ({'gap': '位图', 'observation': '首屏'}, 'substitute')):
                with self.assertRaisesRegex(ValueError, pattern):
                    three_faces(engine, dict(base, menu=broken))

    def test_face_fill_rejects_kana_a_foreign_key_and_a_shared_source(self):
        table = self._table('bishop')
        keys = [entry.key for entry in table.entries]
        kana = [{'face': 'menu', 'key': keys[0], 'target': 'みる'}]
        with self.assertRaisesRegex(ValueError, 'source-language kana'):
            apply_faces(table, kana)
        foreign = [{'face': 'menu', 'key': 'aoi:pro00.txt#1', 'target': '看'}]
        with self.assertRaisesRegex(ValueError, 'not in the exported table'):
            apply_faces(table, foreign)
        shared = self._table('bishop', sources=['テスト', 'テスト', '本文', '本文'])
        shared_keys = [entry.key for entry in shared.entries]
        with self.assertRaisesRegex(ValueError, 'share one source'):
            apply_faces(shared, [
                {'face': 'menu', 'key': shared_keys[0], 'target': '看'},
                {'face': 'scene', 'key': shared_keys[1], 'target': '正文'},
            ])

    def test_evidence_rows_bind_apk_and_installed_sha256(self):
        artifacts = {}
        for kind, name in (('apk', 'a.apk'), ('installed', 'a.apk.pulled'), ('override', 'l.tsv'),
                           ('screenshot-before', 'before.png'), ('screenshot-after', 'after.png')):
            path = self.tmp / name
            # 设备上拉回的 base.apk 与安装的 APK 逐字节相同（05 的 runtime-evidence 同口径）
            path.write_bytes(b'same-bytes' if kind in ('apk', 'installed') else name.encode('utf-8'))
            artifacts[kind] = path
        rows = artifact_rows('aoi', artifacts, date='2026-12-08')
        rows.append(gap_row('aoi', 'counters: logcat 无 P2ATranslation 计数行（未挂载表）',
                            date='2026-12-08'))
        tsv = write_evidence(self.tmp / 'localization-evidence.tsv', rows)
        loaded = read_evidence(tsv)
        self.assertEqual('2026-12-08', loaded[0]['date'])
        self.assertEqual(sha256_file(artifacts['apk']), loaded[0]['sha256'])
        self.assertEqual([], evidence_failures(loaded))
        mismatched = [dict(row) for row in loaded]
        next(row for row in mismatched if row['kind'] == 'installed')['sha256'] = '0' * 64
        self.assertTrue(any('installed' in item for item in evidence_failures(mismatched)))
        missing = [row for row in loaded if row['kind'] != 'apk']
        self.assertTrue(any('apk' in item for item in evidence_failures(missing)))

    def test_apk_override_members_reads_loose_and_packed_layouts(self):
        loose = self.tmp / 'loose.apk'
        with zipfile.ZipFile(loose, 'w') as archive:
            archive.writestr(f'assets/game/{OVERRIDE}', 'key\tsource\ttarget\n')
        self.assertEqual({f'assets/game/{OVERRIDE}'}, apk_override_members(loose))
        packed = self.tmp / 'packed.apk'
        header = [PAK_MAGIC, struct.pack('<II', 1, 1)]
        name = OVERRIDE.encode('utf-8')
        header += [struct.pack('<H', len(name)), name, struct.pack('<Q', 16)]
        with zipfile.ZipFile(packed, 'w') as archive:
            archive.writestr('assets/game.pak', b''.join(header))
        self.assertEqual({f'assets/game.pak:{OVERRIDE}'}, apk_override_members(packed))
        broken = self.tmp / 'broken.apk'
        with zipfile.ZipFile(broken, 'w') as archive:
            archive.writestr('assets/game.pak', b'NOTAPAK\x00')
        with self.assertRaisesRegex(RuntimeError, 'container'):
            apk_override_members(broken)

    def test_host_translation_surfaces_exist_in_the_integration_tree(self):
        if not INTEGRATION.is_dir():
            self.skipTest(f'集成树 {INTEGRATION} 不在场：接口面核对跳过（PC2A_CRYSIRROR_SOURCE 可覆盖）')
        absent = sorted(item for item, present in integration_surfaces(INTEGRATION).items()
                        if not present)
        self.assertEqual([], absent, f'{INTEGRATION} 缺翻译面接口 {absent}')

    def test_device_log_lines_parse_to_the_counts_and_the_matched_key(self):
        logcat = (
            '12-08 13:53:05.100  4242  4242 I P2ATranslation: matched=3 missed=0 missing_glyphs=0\n'
            '12-08 13:53:05.200  4242  4242 I P2ATranslation: translation: matched aoi:pro00.txt#12\n'
            '12-08 13:53:07.100  4242  4242 I P2ATranslation: matched=4 missed=0 missing_glyphs=1\n'
            '12-08 13:53:07.300   111   111 I ActivityManager: matched=9 missed=9 missing_glyphs=9\n')
        self.assertEqual({'matched': 4, 'missed': 0, 'missing_glyphs': 1},
                         counters_from_logcat(logcat), '计数行取最后一条：宿主只在计数变化时写行')
        self.assertEqual({'aoi:pro00.txt#12'}, matched_keys_from_logcat(logcat))
        self.assertIsNone(counters_from_logcat('I/x: boot\n'), '没有计数行不能当零')
        self.assertEqual(set(), matched_keys_from_logcat('I/x: boot\n'))
        self.assertIsNone(counters_from_logcat(None))

    def test_device_translation_channel_detects_the_landed_wiring(self):
        activity = self.tmp / 'MainActivity.java'
        activity.write_text(
            'object("translation", path);\n'
            'Log.i("P2ATranslation", "matched=" + matched + " missed=" + missed\n'
            '        + " missing_glyphs=" + glyphs);\n', encoding='utf-8')
        mobile = self.tmp / 'tree' / 'crates' / 'crysirror-mobile'
        mobile.mkdir(parents=True)
        (mobile / 'Cargo.toml').write_text('android_logger = { version = "0.15" }\n',
                                           encoding='utf-8')
        self.assertEqual({'mount': None, 'matched': None, 'counters': None},
                         device_translation_channel(self.tmp / 'tree', activity))
        stale = self.tmp / 'stale.java'
        stale.write_text('object("game", game);\n', encoding='utf-8')
        gaps = device_translation_channel(self.tmp / 'tree', stale)
        self.assertIn('translation', gaps['mount'])
        self.assertIn('P2ATranslation', gaps['counters'])

    def test_device_gate_without_adb_is_fatal(self):
        env = {DEVICE_GATE: '1', 'PATH': '/nonexistent'}
        result = subprocess.run(
            [sys.executable, '-m', 'unittest',
             'tests.test_localization_delivery.TestLocalizationDeliveryFaces'
             '.test_aoi_localization_face_renders_chinese_and_lands'],
            capture_output=True, text=True, env=env, cwd=ROOT)
        self.assertNotEqual(0, result.returncode)
        self.assertIn('找不到 adb', result.stderr)

    def test_localization_unit_miss_is_fatal(self):
        """负锚：三 key 缺一即红；正面控制证明这个判定不是恒红。"""
        keys = ('aoi:pro00.txt#12', 'aoi:pro00.txt#34', 'aoi:pro00.txt#2')
        clean = {'matched': 3, 'missed': 0, 'missing_glyphs': 0}
        self.assertIsNone(translation_face_failure(set(keys), clean, keys))
        self.assertIn('未全部命中',
                      translation_face_failure(set(keys[:2]), clean, keys))
        self.assertIn('missing_glyphs=2',
                      translation_face_failure(set(keys), dict(clean, missing_glyphs=2), keys))
        self.assertIn('matched 不含', translation_face_failure(set(), clean, keys))
        self.assertIsNone(translation_face_failure(set(keys), dict(clean, missed=1), keys),
                          'missed 只有会话总数、无逐 key 行：键在 matched 即非 miss，'
                          '表外文本（人名/版本串）合法 miss，不按总数判红')
        self.assertIn('missed=1',
                      translation_face_failure(set(keys[:2]), dict(clean, missed=1), keys),
                      '判红时 missed 总数随消息回报')


if __name__ == '__main__':
    unittest.main()


def setUpModule():
    # Reclaim p2a-* staging clones that killed runs left behind (temp_sweep).
    from tests.temp_sweep import sweep_stale_p2a
    sweep_stale_p2a()
