"""CrySirror host on-screen keypad: button -> InputFrame bit and tap geometry.

The source of truth is the Android template
`skills/pc2android/templates/crysirror-host/app/src/main/java/org/crysirror/player/MainActivity.java`
(`keyMask`, `PAD_KEY_CODES`, `PAD_LABELS`, `layoutPad`). A touch-only device has
no hardware key channel for ENTER/DPAD/ESC, so the delivery harness presses the
game through the pad: tap the button center this module computes, and the pad
sends one press frame plus one release frame through the same path as hardware
keys. `tests/test_crysirror_host_input.py` parses the Java file and fails when
either side drifts.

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


def pad_geometry(width, height):
    """Tap centers (x, y) per pad key id, plus the 'handle' point, in pixels."""
    cells, unit, (hx, hy, hs) = _pad_cells(width, height)
    taps = {key: (x + unit // 2, y + unit // 2) for key, (x, y) in cells.items()}
    taps['handle'] = (hx + hs // 2, hy + hs // 2)
    return taps


def pad_rects(width, height):
    """Button rectangles (x0, y0, x1, y1) the pad paints, handle included.

    Frame judges that ask "did the game draw" over the whole screenshot must
    exclude these: a default-visible pad lights its own pixels and would turn
    an otherwise black frame into a false "drawn" pass.
    """
    cells, unit, (hx, hy, hs) = _pad_cells(width, height)
    rects = [(x, y, x + unit, y + unit) for (x, y) in cells.values()]
    rects.append((hx, hy, hx + hs, hy + hs))
    return rects


def pad_tap(key, width, height):
    """Tap center for one pad key id ('up', 'ok', ..., 'handle')."""
    return pad_geometry(width, height)[key]
