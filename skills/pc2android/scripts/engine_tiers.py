"""Authoritative engine support tiers and maturity catalog (read-only facts).

This module is the single source of truth for engine maturity exposed through
``pc2android --list-engines`` and ``studio_inspect.support_tier``. It performs
no I/O and imports nothing from the build pipeline so any consumer can query
it without creating an import cycle.

Tier 1: production engines with unified asset/frame/resource delivery gate
        evidence, zero-unadjudicated open-ledger census and a device or
        zero-mock closed loop.
Tier 2: conditionally supported engines (managed multi-version runtimes, T3
        localization overlay packs, or pure-JS WebView with no native addons).
Tier 3: experimental L1 passthrough engines recognised by CrySirror signature
        only; never presented as production engines.
L0:     explicit unsupported boundaries (native .node/FFI addons, GDExtension,
        Unity, Unreal, native x86 executables and engines not integrated).
"""

TIER_LABELS = ('Tier 1', 'Tier 2', 'Tier 3', 'L0')
ENGINE_TIERS = TIER_LABELS


def _engine(engine_id, name, tier, maturity, backend, localization,
            delivery_gate, signatures, notes):
    return {
        'id': engine_id,
        'name': name,
        'tier': tier,
        'maturity': maturity,
        'backend': backend,
        'localization': localization,
        'delivery_gate': delivery_gate,
        'signatures': tuple(signatures),
        'notes': notes,
    }


ENGINE_TIER_CATALOG = (
    _engine(
        'aoi', 'Aoi/AGS', 'Tier 1', 'production', 'crysirror',
        'crysirror-override', 'unified-tsv', ('Aoi/AGS',),
        '生产主力：素材级帧/资源门禁、零未裁定清册与真机闭环已通过'),
    _engine(
        'pasture', 'Pasture (Prison)', 'Tier 1', 'production', 'crysirror',
        'crysirror-override', 'unified-tsv', ('Prison',),
        '生产主力：CRYSIRROR 清册 id 为 pasture，签名名为 Prison'),
    _engine(
        'srpgstudio', 'SRPG Studio', 'Tier 1', 'production', 'crysirror',
        'crysirror-override', 'unified-tsv', ('SRPG Studio',),
        '生产主力：素材推导、双 TSV 门禁与真机闭环已通过'),
    _engine(
        'artemis', 'Artemis', 'Tier 1', 'production', 'crysirror',
        'crysirror-override', 'unified-tsv', ('Artemis',),
        '生产主力：动态 root.pfs* 分卷指纹与真机闭环已通过'),
    _engine(
        'bishop', 'Bishop/BSX', 'Tier 1', 'production', 'crysirror',
        'crysirror-override', 'unified-tsv', ('Bishop/BSX',),
        '生产主力：真机五平面闭环与素材门禁已通过'),
    _engine(
        'willplus', 'WillPlus/AdvHD', 'Tier 1', 'production', 'crysirror',
        'extract-units', 'unified-tsv', ('WillPlus/AdvHD',),
        '生产主力：标准 extract_units 与真机闭环已通过'),
    _engine(
        'qlie', 'QLIE', 'Tier 1', 'production', 'crysirror',
        'extract-units', 'unified-tsv', ('QLIE',),
        '生产主力：零未裁定清册、资源推导与真机闭环已通过'),
    _engine(
        'krkr', 'KiriKiri', 'Tier 1', 'production', 'crysirror',
        'extract-units', 'unified-tsv', ('KiriKiri',),
        '生产主力：零未裁定清册、资源推导与真机闭环已通过'),
    _engine(
        'rmmv', 'RPG Maker MV', 'Tier 1', 'production', 'webview-android',
        'rpgm-adapter', 'unified-tsv', ('RPG Maker MV',),
        '生产主力：rpgm preflight、资产门禁与真机闭环已通过'),
    _engine(
        'rmmz', 'RPG Maker MZ', 'Tier 1', 'production', 'webview-android',
        'rpgm-adapter', 'unified-tsv', ('RPG Maker MZ',),
        '生产主力：rpgm preflight、资产门禁与真机闭环已通过'),
    _engine(
        'rgss1', 'RGSS1 (RPG Maker XP)', 'Tier 1', 'production', 'mkxp-z-android',
        'rgss-adapter', 'unified-tsv', ('RPG Maker XP',),
        '生产主力：RGSSAD v1、散装 Data/ 与统一 TSV 门禁已通过'),
    _engine(
        'rgss2', 'RGSS2 (RPG Maker VX)', 'Tier 1', 'production', 'mkxp-z-android',
        'rgss-adapter', 'unified-tsv', ('RPG Maker VX',),
        '生产主力：RGSSAD v2 (.rgss2a) 与统一 TSV 门禁已通过'),
    _engine(
        'rgss3', 'RGSS3 (RPG Maker VX Ace)', 'Tier 1', 'production', 'mkxp-z-android',
        'rgss-adapter', 'unified-tsv', ('RPG Maker VX Ace',),
        '生产主力：RGSSAD v3、断点续跑与统一 TSV 门禁已通过'),
    _engine(
        'godot', 'Godot 3/4 (GDScript/C#)', 'Tier 1', 'production', 'godot-android',
        'godot-l10n', 'unified-tsv', ('Godot',),
        '生产主力：Godot 3/4 与 C# 多版本、本地化与统一门禁已落地'),

    _engine(
        'reallive', 'RealLive', 'Tier 2', 'conditional', 'crysirror',
        'extract-units', 'fixture-closed-loop', ('RealLive',),
        'T3 引擎：标准 extract_units 与 SEEN*.TXT 覆盖挂载，合成夹具闭环'),
    _engine(
        'malie', 'Malie', 'Tier 2', 'conditional', 'crysirror',
        'extract-units', 'fixture-closed-loop', ('Malie',),
        'T3 引擎：标准 extract_units 与 *-loc.pack 原生覆盖挂载，合成夹具闭环'),
    _engine(
        'siglus', 'Siglus', 'Tier 2', 'conditional', 'crysirror',
        'extract-units', 'fixture-closed-loop', ('Siglus',),
        'T3 引擎：标准 extract_units 与 Scene-loc.pck 优先覆盖挂载，合成夹具闭环'),
    _engine(
        'electron', 'Electron', 'Tier 2', 'conditional', 'webview-android',
        'none', 'unified-tsv-conditional', ('Electron',),
        '条件支持：仅纯 JS/HTML 的 app.asar；webview_preflight 阻断原生 .node/FFI 插件，generic preflight'),
    _engine(
        'nwjs', 'NW.js', 'Tier 2', 'conditional', 'webview-android',
        'none', 'unified-tsv-conditional', ('NW.js',),
        '条件支持：仅纯 JS/HTML 源码目录；禁止 .node/FFI 原生插件，强制 generic preflight'),

    _engine(
        'avg32', 'AVG32', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('AVG32',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'bgi', 'BGI/Ethornell', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('BGI/Ethornell',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'softpal', 'SoftPAL', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('SoftPAL',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'rfvp', 'RFVP', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('RFVP',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'nscripter', 'NScripter', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('NScripter',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'circus', 'Circus', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('Circus',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'catsystem2', 'CatSystem2', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('CatSystem2',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'majiro', 'Majiro', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('Majiro',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'alicesoft4', 'AliceSoft System 4', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('AliceSoft System 4',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'systemnnn', 'System-NNN', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('System-NNN',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'sugarpot', 'SugarPot', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('SugarPot',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'codex', 'codeX RScript', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('codeX RScript',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'nsystem', 'N-System', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('N-System',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'n2system', 'N2System', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('N2System',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'cmvs', 'CMVS', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('CMVS',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'exhibit', 'ExHibit', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('ExHibit',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'minori', 'minori', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('minori',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'cvns', 'CVNS', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('CVNS',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'cm3d2', 'CM3D2', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('CM3D2',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'com3d2', 'COM3D2', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('COM3D2',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'amanatsulocation', 'AmanatsuLocation', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('AmanatsuLocation',),
        'L1 透传：仅 CrySirror 签名识别，无门禁与本地化闭环'),
    _engine(
        'kirikiri_plugins', 'KiriKiri plugins', 'Tier 3', 'experimental-passthrough', 'crysirror',
        'none', 'none', ('KiriKiri plugins',),
        'L1 透传：仅 CrySirror 插件签名识别，无门禁与本地化闭环'),

    _engine(
        'renpy', "Ren'Py", 'L0', 'unsupported', 'none',
        'none', 'blocked', ('Ren\'Py',),
        'CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界'),
    _engine(
        'unity', 'Unity', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('Unity',),
        '原生 Unity 运行时（IL2CPP/Mono）不在支持范围内，显式 L0 边界'),
    _engine(
        'tyrano', 'TyranoScript', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('TyranoScript',),
        'CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界'),
    _engine(
        'cocos2d', 'Cocos2d', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('Cocos2d',),
        'CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界'),
    _engine(
        'naughty_dog', 'Naughty Dog', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('Naughty Dog',),
        'CrySirror 上游新增未接引擎，未接入维护 fork，显式 L0 边界'),
    _engine(
        'unreal', 'Unreal Engine', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('Unreal',),
        'Unreal 原生运行时不受支持，显式 L0 边界'),
    _engine(
        'gdextension', 'Godot GDExtension/GDNative', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('GDExtension', 'GDNative'),
        'Godot 含 .gdextension/.gdnlib 原生扩展时明确拒绝，显式 L0 边界'),
    _engine(
        'windows', 'Windows native x86 executable', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('Win32', 'Windows executable'),
        '原生 x86 Win32 可执行不在支持范围内，应使用 Winlator'),
    _engine(
        'webview_native_addon', 'Electron/NW.js native .node/FFI addons', 'L0', 'unsupported', 'none',
        'none', 'blocked', ('native addon',),
        '含原生 .node/FFI/动态库插件的 Electron/NW.js 包由 webview_preflight 具名阻断'),
    _engine(
        'unknown', 'Unknown engine', 'L0', 'unsupported', 'none',
        'none', 'blocked', (),
        '未识别引擎，按显式不支持边界（L0）处理'),
)


def _lookup_key(value):
    return ''.join(ch for ch in str(value or '').lower() if ch.isalnum())


def _build_index(catalog):
    index = {}
    for record in catalog:
        keys = [record['id'], record['name'], *record.get('signatures', ())]
        for key in keys:
            normalized = _lookup_key(key)
            if normalized and normalized not in index:
                index[normalized] = record
    return index


_ENGINE_INDEX = _build_index(ENGINE_TIER_CATALOG)


def _public_record(record):
    copied = dict(record)
    copied['signatures'] = tuple(record.get('signatures', ()))
    return copied


def get_engine_tier(engine_id, sub_engine=None):
    """Return the catalog record for ``engine_id`` (or ``sub_engine``), or None."""
    for candidate in (sub_engine, engine_id):
        if candidate is None:
            continue
        record = _ENGINE_INDEX.get(_lookup_key(candidate))
        if record is not None:
            return _public_record(record)
    return None


def engine_tier_info(engine, sub_engine=None):
    """Return the maturity record for an engine, falling back to an L0 record.

    ``sub_engine`` resolves a detected ``crysirror`` game through its signature
    name (``Aoi/AGS``, ``QLIE``, ``KiriKiri``...). Unrecognized engines return
    a synthesized L0 record so callers always receive a complete tier payload.
    """
    record = get_engine_tier(engine, sub_engine)
    if record is not None:
        return record
    label = engine
    if sub_engine is not None and _lookup_key(engine) == 'crysirror':
        label = sub_engine
    label = str(label or 'unknown')
    return {
        'id': _lookup_key(label) or 'unknown',
        'name': label,
        'tier': 'L0',
        'maturity': 'unsupported',
        'backend': 'none',
        'localization': 'none',
        'delivery_gate': 'blocked',
        'signatures': (),
        'notes': '未识别的引擎，按显式不支持边界（L0）处理',
    }


def _normalize_tier(value):
    text = str(value).strip().lower().replace('-', ' ').replace('_', ' ')
    text = ' '.join(text.split())
    if text in ('l0', '0', 'tier 0', 'tier0', 'l 0', 'unsupported'):
        return 'L0'
    digits = text.replace('tier', '').strip()
    if digits in ('1', '2', '3'):
        return f'Tier {digits}'
    raise ValueError(
        f'unknown engine tier: {value!r} (expected Tier 1, Tier 2, Tier 3 or L0)')


def list_engine_tiers(tier=None):
    """Return the authoritative engine tier catalog as a list of dicts.

    With ``tier=None`` every record is returned in catalog order; otherwise
    ``tier`` accepts ``1``/``2``/``3``/``0``, ``'Tier 1'``... or ``'L0'``.
    """
    wanted = _normalize_tier(tier) if tier is not None else None
    records = []
    for record in ENGINE_TIER_CATALOG:
        if wanted is not None and record['tier'] != wanted:
            continue
        records.append(_public_record(record))
    return records


def format_engine_tiers_text(entries=None, tier=None):
    """Render the tier catalog as readable text for ``--list-engines``."""
    if entries is None:
        entries = list_engine_tiers(tier)
    lines = []
    for label in TIER_LABELS:
        group = [record for record in entries if record.get('tier') == label]
        if not group:
            continue
        if lines:
            lines.append('')
        lines.append(f'{label}:')
        for record in group:
            lines.append(
                f"  - {record.get('id', '')} ({record.get('name', '')}): "
                f"maturity={record.get('maturity', '')}; "
                f"backend={record.get('backend', '')}; "
                f"localization={record.get('localization', '')}; "
                f"gate={record.get('delivery_gate', '')}; "
                f"notes={record.get('notes', '')}")
    return '\n'.join(lines)
