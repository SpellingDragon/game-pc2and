"""CrySirror host on-screen keypad: button -> InputFrame bit, tap geometry, and input profile.

The source of truth for key codes and pixel geometry is the Android template
`skills/pc2android/templates/crysirror-host/app/src/main/java/org/crysirror/player/MainActivity.java`
(`keyMask`, `PAD_IDS`, `PAD_KEY_CODES`, `PAD_LABELS`, `layoutPad`). A touch-only
device has no hardware key channel for ENTER/DPAD/ESC, so the host reads
`assets/input-profile.json` to decide whether the pad starts collapsed (`touch`
games, clean screen with a subtle `KEY` toggle) or visible with only the keys
the engine/game actually needs (`rich` games), while keeping deterministic cell
coordinates for every enabled button. `tests/test_crysirror_host_input.py`
parses the Java file and fails when either side drifts.

Geometry (`layoutPad`, integer division, width x height = full-screen view):
    m      = min(width, height)
    unit   = 9 * m // 100        button side
    gap    = unit // 4           gap between buttons
    mx     = 2 * width // 100    side margin
    my     = 3 * height // 100   top/bottom margin
    handle = 7 * m // 100        top-right visibility handle (long-press toggles)
DPAD cross at the bottom-left 3x3 grid, ENTER/ESC at the bottom-right, and the
secondary row CTRL SHIFT SPACE TAB PGUP PGDN along the top-left edge. A tap
point is the cell top-left corner plus (unit // 2, unit // 2); the handle point
is its top-left corner plus (handle // 2, handle // 2).
"""
import math
import os
import re
from pathlib import Path

PAD_KEYS = (
    # id, label, Android KeyEvent code, InputFrame bit (MainActivity.keyMask)
    ('up', 'UP', 19, 4),        # KEYCODE_DPAD_UP
    ('down', 'DOWN', 20, 5),    # KEYCODE_DPAD_DOWN
    ('left', 'LEFT', 21, 2),    # KEYCODE_DPAD_LEFT
    ('right', 'RIGHT', 22, 3),  # KEYCODE_DPAD_RIGHT
    ('ok', 'OK', 66, 0),        # KEYCODE_ENTER
    ('esc', 'ESC', 111, 19),    # KEYCODE_ESCAPE
    ('ctrl', 'CTRL', 113, 12),  # KEYCODE_CTRL_LEFT
    ('shift', 'SHIFT', 59, 11), # KEYCODE_SHIFT_LEFT
    ('space', 'SPACE', 62, 1),  # KEYCODE_SPACE
    ('tab', 'TAB', 61, 6),      # KEYCODE_TAB
    ('pgup', 'PGUP', 92, 23),   # KEYCODE_PAGE_UP
    ('pgdn', 'PGDN', 93, 24),   # KEYCODE_PAGE_DOWN
)

PAD_KEY_IDS = tuple(key_id for (key_id, _label, _code, _bit) in PAD_KEYS)
PAD_KEY_BY_ID = {row[0]: row for row in PAD_KEYS}
PAD_KEY_BY_CODE = {code: key_id for (key_id, _label, code, _bit) in PAD_KEYS}
INPUT_MODES = ('auto', 'touch', 'rich', 'full', 'none')
DEFAULT_PAD_ALPHA = 0.35
COLLAPSED_HANDLE_ALPHA = 0.25
CORE_RICH_KEYS = ('up', 'down', 'left', 'right', 'ok', 'esc')
DEFAULT_TOUCH_SHORTCUTS = ('ok', 'esc', 'ctrl', 'space')
DIRECTIONAL_KEYS = frozenset(('up', 'down', 'left', 'right'))
POINTER_COVERED_KEYS = frozenset(('ok', 'esc'))

# Baseline input capability per CrySirror signature name (`pc2android.crysirror_signature`).
# Derived from the CrySirror engine crates:
# - pointer_driven=True: touch (MOUSE_LEFT) + Android BACK (MOUSE_RIGHT) operate
#   menus and story progression without a permanently visible gamepad.
# - pointer_driven=False: core menus/gameplay require keyboard bits on touch-only phones.
# - continuous=True: 3D camera/movement engines requiring continuous control input.
ENGINE_INPUT_SPECS = {
    'KiriKiri': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgup', 'pgdn'),
    },
    'KiriKiri plugins': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgup', 'pgdn'),
    },
    'QLIE': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'pgup', 'pgdn'),
    },
    'Siglus': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgup', 'pgdn'),
    },
    'RealLive': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'tab'),
    },
    'AVG32': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgup', 'pgdn'),
    },
    'BGI/Ethornell': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'shift', 'space'),
    },
    'SoftPAL': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgup', 'pgdn'),
    },
    'RFVP': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'shift', 'space', 'tab'),
    },
    'NScripter': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'tab', 'pgup', 'pgdn'),
    },
    'Circus': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgup', 'pgdn'),
    },
    'CatSystem2': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space'),
    },
    'Majiro': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space'),
    },
    'AliceSoft System 4': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('up', 'down', 'left', 'right', 'ok', 'esc', 'ctrl', 'space'),
    },
    'System-NNN': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('left', 'right', 'ok', 'esc', 'ctrl', 'shift', 'space'),
    },
    'SugarPot': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgup', 'pgdn'),
    },
    'codeX RScript': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'shift', 'space', 'tab'),
    },
    'N-System': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'tab'),
    },
    'N2System': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'shift', 'space'),
    },
    'Malie': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space'),
    },
    'WillPlus/AdvHD': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('up', 'down', 'left', 'right', 'ok', 'esc', 'ctrl', 'space'),
    },
    'CMVS': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space'),
    },
    'CVNS': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space'),
    },
    'Bishop/BSX': {
        'pointer_driven': False, 'continuous': False,
        'required': ('up', 'down', 'ok', 'esc', 'shift', 'pgdn'), 'optional': (),
    },
    'Aoi/AGS': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl'),
    },
    'SRPG Studio': {
        'pointer_driven': False, 'continuous': False,
        'required': ('up', 'down', 'left', 'right', 'ok', 'esc'), 'optional': (),
    },
    'Artemis': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space'),
    },
    'Prison': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('up', 'down', 'left', 'right', 'esc', 'ctrl', 'shift'),
    },
    'ExHibit': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'space', 'pgdn'),
    },
    'minori': {
        'pointer_driven': True, 'continuous': False,
        'required': (), 'optional': ('ok', 'esc', 'ctrl', 'shift', 'space'),
    },
    'CM3D2': {
        'pointer_driven': True, 'continuous': True,
        'required': ('up', 'down', 'left', 'right', 'ok', 'esc', 'space', 'tab'),
        'optional': ('ctrl', 'shift'),
    },
    'COM3D2': {
        'pointer_driven': True, 'continuous': True,
        'required': ('up', 'down', 'left', 'right', 'ok', 'esc', 'space', 'tab'),
        'optional': ('ctrl', 'shift'),
    },
    'AmanatsuLocation': {
        'pointer_driven': True, 'continuous': True,
        'required': ('up', 'down', 'left', 'right', 'ok', 'esc', 'space'),
        'optional': ('ctrl', 'shift'),
    },
}

_SCRIPT_SUFFIXES = frozenset(('.tjs', '.ks', '.lua', '.tbl', '.ini', '.cfg', '.scr', '.js', '.json', '.xml'))
_SCRIPT_FILENAMES = frozenset(('0.txt', '1.txt', 'nscript.txt'))
_SCAN_SKIP_DIRS = frozenset(('.git', '__pycache__', 'saves', 'savedata', 'SaveData', 'licenses', 'MonoBleedingEdge'))
_SCAN_MAX_FILES = 256
_SCAN_MAX_FILE_BYTES = 256 * 1024
_SCAN_MAX_TOTAL_BYTES = 4 * 1024 * 1024

_KEY_PATTERNS = {
    'up': re.compile(r'\b(?:VK_UP|KEY_UP|INPUT_UP|KEYCODE_DPAD_UP|InputType\.UP|DirectionType\.TOP)\b'),
    'down': re.compile(r'\b(?:VK_DOWN|KEY_DOWN|INPUT_DOWN|KEYCODE_DPAD_DOWN|InputType\.DOWN|DirectionType\.BOTTOM)\b'),
    'left': re.compile(r'\b(?:VK_LEFT|KEY_LEFT|INPUT_LEFT|KEYCODE_DPAD_LEFT|InputType\.LEFT|DirectionType\.LEFT)\b'),
    'right': re.compile(r'\b(?:VK_RIGHT|KEY_RIGHT|INPUT_RIGHT|KEYCODE_DPAD_RIGHT|InputType\.RIGHT|DirectionType\.RIGHT)\b'),
    'ok': re.compile(r'\b(?:VK_RETURN|KEY_ENTER|KEY_RETURN|InputType\.SELECT|BTN1)\b'),
    'esc': re.compile(r'\b(?:VK_ESCAPE|KEY_ESCAPE|KEY_ESC|InputType\.CANCEL|BTN2)\b'),
    'ctrl': re.compile(r'\b(?:VK_CONTROL|VK_[LR]CONTROL|KEY_CTRL|KEY_CONTROL)\b'),
    'shift': re.compile(r'\b(?:VK_SHIFT|VK_[LR]SHIFT|KEY_SHIFT)\b'),
    'space': re.compile(r'\b(?:VK_SPACE|KEY_SPACE)\b'),
    'tab': re.compile(r'\b(?:VK_TAB|KEY_TAB)\b'),
    'pgup': re.compile(r'\b(?:VK_PRIOR|VK_PAGE_?UP|KEY_PAGE_?UP|KEY_PGUP)\b'),
    'pgdn': re.compile(r'\b(?:VK_NEXT|VK_PAGE_?DOWN|KEY_PAGE_?DOWN|KEY_PGDN)\b'),
}
_KEYBOARD_HOOK_RE = re.compile(
    r'\b(?:onKeyDown|onKeyUp|getKeyState|isInputState|isInputAction|InputControl|getkey|setonpush_calllua|keyconfig)\b'
)
_TOUCH_UI_RE = re.compile(
    r'\b(?:onMouseDown|SysButton|csvbtn\d*|spbtn|btndef|MouseClick|hit_bounds|CommandButton)\b'
)
_CONTINUOUS_RE = re.compile(r'\b(?:pointerLockElement|requestPointerLock|CameraController|freeCamera)\b')
_BLOCK_COMMENT_C_RE = re.compile(r'/\*.*?\*/', re.S)
_BLOCK_COMMENT_LUA_RE = re.compile(r'--\[\[.*?\]\]', re.S)


def _strip_comments(text, suffix):
    if suffix == '.lua':
        text = _BLOCK_COMMENT_LUA_RE.sub('', text)
        return re.sub(r'--[^\n]*', '', text)
    if suffix in ('.ini', '.txt', '.tbl', '.scr'):
        text = _BLOCK_COMMENT_C_RE.sub('', text)
        text = re.sub(r'//[^\n]*', '', text)
        return re.sub(r'(?m)^\s*;[^\n]*$', '', text)
    text = _BLOCK_COMMENT_C_RE.sub('', text)
    return re.sub(r'//[^\n]*', '', text)


def _canonical_keys(keys):
    wanted = set(keys)
    return [key_id for key_id in PAD_KEY_IDS if key_id in wanted]


def _key_defs(keys):
    defs = []
    for key_id in _canonical_keys(keys):
        _id, label, code, bit = PAD_KEY_BY_ID[key_id]
        defs.append({'id': key_id, 'label': label, 'keyCode': code, 'bit': bit})
    return defs


def scan_crysirror_key_signals(root):
    """Scan bounded loose text scripts/configs under `root` for key-binding evidence."""
    root = Path(root)
    key_freq = {}
    keyboard_hooks = 0
    touch_ui_hits = 0
    continuous_hits = 0
    files_scanned = 0
    bytes_read = 0
    if not root.is_dir():
        return {
            'key_freq': key_freq,
            'keyboard_hooks': 0,
            'touch_ui_hits': 0,
            'continuous_hits': 0,
            'files_scanned': 0,
        }
    for current, directories, filenames in os.walk(root):
        directories[:] = sorted(
            name for name in directories
            if not name.startswith('.') and name not in _SCAN_SKIP_DIRS
        )
        for filename in sorted(filenames):
            if files_scanned >= _SCAN_MAX_FILES or bytes_read >= _SCAN_MAX_TOTAL_BYTES:
                break
            lower = filename.lower()
            suffix = Path(lower).suffix
            if suffix not in _SCRIPT_SUFFIXES and lower not in _SCRIPT_FILENAMES:
                continue
            path = Path(current) / filename
            if path.is_symlink():
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size <= 0 or size > _SCAN_MAX_FILE_BYTES:
                continue
            if bytes_read + size > _SCAN_MAX_TOTAL_BYTES:
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            if b'\x00' in raw[:1024]:
                continue
            try:
                text = raw.decode('utf-8')
            except UnicodeDecodeError:
                text = raw.decode('cp932', errors='ignore')
            bytes_read += len(raw)
            files_scanned += 1
            cleaned = _strip_comments(text, suffix)
            for key_id, pattern in _KEY_PATTERNS.items():
                count = len(pattern.findall(cleaned))
                if count:
                    key_freq[key_id] = key_freq.get(key_id, 0) + count
            keyboard_hooks += len(_KEYBOARD_HOOK_RE.findall(cleaned))
            touch_ui_hits += len(_TOUCH_UI_RE.findall(cleaned))
            continuous_hits += len(_CONTINUOUS_RE.findall(cleaned))
        if files_scanned >= _SCAN_MAX_FILES or bytes_read >= _SCAN_MAX_TOTAL_BYTES:
            break
    return {
        'key_freq': key_freq,
        'keyboard_hooks': keyboard_hooks,
        'touch_ui_hits': touch_ui_hits,
        'continuous_hits': continuous_hits,
        'files_scanned': files_scanned,
    }


def analyze_input_profile(source, signature=None, mode='auto'):
    """Classify a CrySirror game into `touch` or `rich` and produce its pad config."""
    if mode not in INPUT_MODES:
        raise ValueError(f'Unsupported input mode: {mode!r}; expected one of {INPUT_MODES}')
    spec = ENGINE_INPUT_SPECS.get(signature)
    known_engine = spec is not None
    if spec is None:
        spec = {
            'pointer_driven': True,
            'continuous': False,
            'required': (),
            'optional': DEFAULT_TOUCH_SHORTCUTS,
        }
    signals = scan_crysirror_key_signals(source)
    scanned_freq = signals['key_freq']
    action_freq = dict(scanned_freq)
    for key_id in spec['required']:
        action_freq[key_id] = max(action_freq.get(key_id, 0), 1)

    if len(action_freq) > 1:
        total = sum(action_freq.values())
        entropy = -sum((count / total) * math.log2(count / total) for count in action_freq.values())
        h_norm = entropy / math.log2(len(action_freq))
    else:
        h_norm = 0.0

    continuous = spec['continuous'] or signals['continuous_hits'] > 0
    scanned_non_pointer = {k for k in scanned_freq if k not in POINTER_COVERED_KEYS}
    scanned_dirs = scanned_non_pointer & DIRECTIONAL_KEYS
    script_escalated = (
        spec['pointer_driven']
        and not continuous
        and signals['keyboard_hooks'] > 0
        and len(scanned_dirs) >= 2
        and len(scanned_non_pointer) >= 4
    )

    if continuous:
        h_res = 1.0
        rate_ratio = 1.0
    elif not spec['pointer_driven']:
        uncovered = set(spec['required']) | scanned_non_pointer
        h_res = min(max(len(uncovered) / 6.0, 0.75), 1.0)
        rate_ratio = 0.8
    else:
        h_res = min(len(scanned_non_pointer) / 8.0, 1.0)
        rate_ratio = 0.6 if (len(scanned_dirs) >= 2 and signals['keyboard_hooks'] > 0) else 0.2

    evidence = []
    if signature:
        evidence.append(f'engine={signature}')
    else:
        evidence.append('engine=unknown')
    if continuous:
        evidence.append('continuousControl')
    elif not spec['pointer_driven']:
        evidence.append('keyboardRequired')
    else:
        evidence.append('pointerDriven')
        evidence.append('backMapsMouseRight')
    if signals['keyboard_hooks']:
        evidence.append(f'keyboardHooks={signals["keyboard_hooks"]}')
    if signals['touch_ui_hits']:
        evidence.append(f'touchUi={signals["touch_ui_hits"]}')
    if scanned_freq:
        evidence.append('scriptKeys=' + ','.join(_canonical_keys(scanned_freq)))

    if continuous:
        klass, confidence = 'rich', 0.95
        detected_keys = _canonical_keys(set(spec['required']) | set(scanned_freq))
    elif not spec['pointer_driven']:
        klass, confidence = 'rich', 0.92
        detected_keys = _canonical_keys(set(spec['required']) | set(scanned_freq))
    elif script_escalated:
        klass, confidence = 'rich', 0.75
        detected_keys = _canonical_keys(set(scanned_freq) | {'ok', 'esc'})
        evidence.append('scriptKeyEscalation')
    else:
        klass, confidence = 'touch', (0.85 if known_engine else 0.65)
        detected_keys = []

    expandable_keys = _canonical_keys(
        set(spec['required']) | set(spec['optional']) | set(scanned_freq)
    ) or list(DEFAULT_TOUCH_SHORTCUTS)

    if mode == 'auto':
        if klass == 'rich':
            pad_mode = 'rich'
            pad_visible = True
            pad_handle = True
            pad_keys = detected_keys or list(CORE_RICH_KEYS)
        else:
            pad_mode = 'touch'
            pad_visible = False
            pad_handle = True
            pad_keys = expandable_keys
    elif mode == 'touch':
        klass = 'touch'
        pad_mode = 'touch'
        pad_visible = False
        pad_handle = True
        pad_keys = expandable_keys
        evidence.append('override=touch')
    elif mode == 'none':
        klass = 'touch'
        pad_mode = 'none'
        pad_visible = False
        pad_handle = False
        pad_keys = []
        evidence.append('override=none')
    elif mode == 'rich':
        klass = 'rich'
        pad_mode = 'rich'
        pad_visible = True
        pad_handle = True
        pad_keys = detected_keys or _canonical_keys(set(spec['optional']) | set(CORE_RICH_KEYS))
        evidence.append('override=rich')
    else:  # mode == 'full'
        klass = 'rich'
        pad_mode = 'full'
        pad_visible = True
        pad_handle = True
        pad_keys = list(PAD_KEY_IDS)
        evidence.append('override=full')

    recommended_keys = pad_keys if pad_visible else []
    return {
        'engine': 'crysirror',
        'crysirror_engine': signature or 'unknown',
        'class': klass,
        'confidence': confidence,
        'entropy': {
            'H_norm': round(h_norm, 4),
            'H_res': round(h_res, 4),
            'rate_ratio': round(rate_ratio, 4),
        },
        'evidence': evidence,
        'recommended_keys': recommended_keys,
        'keys': _key_defs(recommended_keys),
        'pad': {
            'mode': pad_mode,
            'visible': pad_visible,
            'handle': pad_handle,
            'keys': pad_keys,
            'alpha': DEFAULT_PAD_ALPHA,
            'handle_alpha': DEFAULT_PAD_ALPHA if pad_visible else COLLAPSED_HANDLE_ALPHA,
        },
    }


def _pad_cells(width, height):
    """(cells{key:(x0,y0)}, unit, handle(x0,y0,side)) in full-screen pixels."""
    m = min(width, height)
    unit = 9 * m // 100
    gap = unit // 4
    mx = 2 * width // 100
    my = 3 * height // 100
    c0, c1, c2 = mx, mx + unit + gap, mx + 2 * (unit + gap)
    r0 = height - my - 3 * unit - 2 * gap
    r1, r2 = r0 + unit + gap, r0 + 2 * (unit + gap)
    right, bottom = width - mx - unit, height - my - unit
    cells = {
        'up': (c1, r0), 'down': (c1, r2),
        'left': (c0, r1), 'right': (c2, r1),
        'ok': (right - unit - gap, bottom), 'esc': (right, bottom),
        'ctrl': (mx, my), 'shift': (mx + unit + gap, my),
        'space': (mx + 2 * (unit + gap), my), 'tab': (mx + 3 * (unit + gap), my),
        'pgup': (mx + 4 * (unit + gap), my), 'pgdn': (mx + 5 * (unit + gap), my),
    }
    handle = 7 * m // 100
    return cells, unit, (width - mx - handle, my, handle)


def pad_geometry(width, height, keys=None, handle=True):
    """Tap centers (x, y) per pad key id, plus the 'handle' point, in pixels."""
    cells, unit, (hx, hy, hs) = _pad_cells(width, height)
    allowed = None if keys is None else set(keys)
    taps = {
        key: (x + unit // 2, y + unit // 2)
        for key, (x, y) in cells.items()
        if allowed is None or key in allowed
    }
    if handle:
        taps['handle'] = (hx + hs // 2, hy + hs // 2)
    return taps


def pad_rects(width, height, keys=None, visible=True, handle=True):
    """Button rectangles (x0, y0, x1, y1) the pad paints, handle included.

    Frame judges that ask "did the game draw" over the whole screenshot must
    exclude these: a visible pad or handle lights its own pixels and would turn
    an otherwise black frame into a false "drawn" pass.
    """
    cells, unit, (hx, hy, hs) = _pad_cells(width, height)
    rects = []
    if visible:
        allowed = None if keys is None else set(keys)
        rects.extend(
            (x, y, x + unit, y + unit)
            for key, (x, y) in cells.items()
            if allowed is None or key in allowed
        )
    if handle:
        rects.append((hx, hy, hx + hs, hy + hs))
    return rects


def pad_tap(key, width, height):
    """Tap center for one pad key id ('up', 'ok', ..., 'handle')."""
    return pad_geometry(width, height)[key]


def pad_key_id(code):
    """Return the pad key id for an Android KeyEvent code, or None if unmapped."""
    return PAD_KEY_BY_CODE.get(code)


def pad_supports_code(code, keys=None):
    """Whether an Android KeyEvent code is reachable through the on-screen pad."""
    key_id = PAD_KEY_BY_CODE.get(code)
    if key_id is None:
        return False
    return keys is None or key_id in keys
