"""Glyph coverage detection and self-healing font injection for WebView games.

RPG Maker games render text through a WebView, so a translation only shows up
if the game fonts actually contain the translated characters. A game pinned to a
Japanese font drops every Simplified Chinese glyph. When such a gap exists the
build downloads Noto Sans SC (Source Han Sans) and prepends it to the font
stack, which leaves the game's own font untouched and lets the browser fall
through per glyph.

The download is skipped entirely when the game fonts already cover the text, and
a source that fails — or that arrives without the missing glyphs — never leaves
a partial font behind. If every source fails the build keeps the translation and
relies on Android's own Noto Sans CJK per-glyph fallback.
"""
import os
import shutil
import urllib.request
from pathlib import Path

try:
    from fontTools.ttLib import TTFont
    FONTTOOLS_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised only without the dependency
    TTFont = None
    FONTTOOLS_AVAILABLE = False

FONT_FAMILY = 'PC2A Source Han Sans'
FONT_FILE_NAME = 'pc2a-source-han.otf'
CSS_FILE_NAME = 'pc2a-font.css'
FONT_DIRS = ('fonts', 'www/fonts')
FONT_SUFFIXES = ('.ttf', '.otf', '.ttc', '.woff', '.woff2')
FONT_TIMEOUT_S = 120
FONT_SOURCES = (
    'https://cdn.jsdelivr.net/gh/notofonts/noto-cjk@main/Sans/SubsetOTF/SC/NotoSansSC-Regular.otf',
    'https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/SubsetOTF/SC/NotoSansSC-Regular.otf',
    'https://cdn.jsdelivr.net/npm/@fontsource/noto-sans-sc@5/files/'
    'noto-sans-sc-chinese-simplified-400-normal.woff2',
)


def fonttools_available():
    return FONTTOOLS_AVAILABLE


def _ignorable(char):
    code = ord(char)
    return char.isspace() or code < 0x20 or 0x7F <= code < 0xA0


def _required_codepoints(text):
    return {ord(char) for char in text if not _ignorable(char)}


def _cmap(path):
    """Return the code point set of a font, releasing the reader afterwards.

    The file is opened here rather than by ``TTFont`` so a font that cannot be
    parsed at all still releases its handle.
    """
    options = {'lazy': True}
    if Path(path).suffix.lower() == '.ttc':
        options['fontNumber'] = 0
    with open(path, 'rb') as stream:
        font = TTFont(stream, **options)
        try:
            cmap = font.getBestCmap()
        finally:
            font.close()
    return set(cmap) if cmap else set()


def _covers(path, required):
    return required.issubset(_cmap(path))


def _font_family(path):
    """Family name a font registers under (mkxp-z keys its Fonts/ map by it)."""
    options = {'lazy': True}
    if Path(path).suffix.lower() == '.ttc':
        options['fontNumber'] = 0
    with open(path, 'rb') as stream:
        font = TTFont(stream, **options)
        try:
            return font['name'].getDebugName(1) or ''
        finally:
            font.close()


def _game_codepoints(root, notes):
    """Union of every game font's code points.

    A font that cannot be parsed contributes nothing instead of aborting the
    run: an unreadable file is not evidence that the glyphs are missing, but it
    is also not evidence that they are present.
    """
    covered = set()
    for directory in FONT_DIRS:
        base = root / directory
        if not base.is_dir():
            continue
        for path in sorted(base.rglob('*')):
            if not path.is_file() or path.suffix.lower() not in FONT_SUFFIXES:
                continue
            if path.name == FONT_FILE_NAME:
                continue
            try:
                covered |= _cmap(path)
            except Exception as error:
                notes.append(f'unreadable game font treated as no coverage: {path.name} ({error})')
    return covered


def _fetch(url, destination):
    with urllib.request.urlopen(url, timeout=FONT_TIMEOUT_S) as response:
        payload = response.read()
    Path(destination).write_bytes(payload)
    return Path(destination)


def _download_font(destination, required, downloader, notes):
    fetch = downloader or _fetch
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + '.part')
    for url in FONT_SOURCES:
        temporary.unlink(missing_ok=True)
        try:
            result = fetch(url, temporary)
            candidate = Path(result) if result is not None else temporary
            if not candidate.is_file():
                raise RuntimeError('downloader produced no file')
            if not _covers(candidate, required):
                notes.append(f'font source does not cover the missing glyphs: {url}')
                continue
            if candidate.resolve() != temporary.resolve():
                shutil.copyfile(candidate, temporary)
            os.replace(temporary, destination)
            return True
        except Exception as error:
            notes.append(f'font source failed: {url} ({error})')
            temporary.unlink(missing_ok=True)
    temporary.unlink(missing_ok=True)
    return False


def _write_css(root):
    css_dir = root / 'css'
    css_dir.mkdir(parents=True, exist_ok=True)
    css = (
        '@font-face {\n'
        f'  font-family: "{FONT_FAMILY}";\n'
        f'  src: url("../fonts/{FONT_FILE_NAME}");\n'
        '  font-display: swap;\n'
        '}\n'
        f'* {{ font-family: "{FONT_FAMILY}", GameFont, sans-serif !important; }}\n'
    )
    (css_dir / CSS_FILE_NAME).write_text(css, encoding='utf-8')


def _inject_link(root):
    """Add the stylesheet link to ``index.html`` when the game has one.

    ``surrogateescape`` keeps any byte the HTML declares in another encoding
    intact when the file is written back.
    """
    index = root / 'index.html'
    if not index.is_file():
        return
    text = index.read_text(encoding='utf-8', errors='surrogateescape')
    if CSS_FILE_NAME in text:
        return
    link = f'<link rel="stylesheet" href="css/{CSS_FILE_NAME}">'
    if '</head>' in text:
        text = text.replace('</head>', f'{link}\n</head>', 1)
    else:
        text = f'{link}\n{text}'
    index.write_text(text, encoding='utf-8', errors='surrogateescape')


def _result(covered, missing, font_path, injected, fallback, notes):
    return {
        'covered': covered,
        'missing': missing,
        'font_path': font_path,
        'injected': injected,
        'fallback': fallback,
        'notes': notes,
    }


def ensure_glyph_coverage(assets, text, *, downloader=None):
    """Make sure the game's WebView can render ``text``.

    ``covered`` reports whether the game fonts already contain every code point;
    ``injected`` reports that a downloaded font was added and verified;
    ``fallback`` is ``'system'`` when no source could supply the missing glyphs.
    """
    root = Path(assets)
    notes = []
    required = _required_codepoints(text)
    covered_codes = _game_codepoints(root, notes)
    missing = sorted(code for code in required if code not in covered_codes)
    if not missing:
        return _result(True, [], None, False, None, notes)
    if not FONTTOOLS_AVAILABLE:
        notes.append('fontTools is unavailable; glyph coverage cannot be verified, '
                     'falling back to the system font')
        return _result(False, missing, None, False, 'system', notes)
    destination = root / 'fonts' / FONT_FILE_NAME
    if not (destination.is_file() and _covers(destination, set(missing))):
        if not _download_font(destination, set(missing), downloader, notes):
            notes.append('font download failed for every source; '
                         'falling back to the system font')
            return _result(False, missing, None, False, 'system', notes)
    _write_css(root)
    try:
        _inject_link(root)
    except Exception as error:
        notes.append(f'index.html link injection failed ({error})')
    return _result(False, missing, str(destination), True, None, notes)
