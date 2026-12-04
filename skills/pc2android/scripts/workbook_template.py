"""Translation workbook discovery, template export and content cache keys.

A translation workbook is an ``.xlsx`` whose first two columns are source and
target text. Games ship one next to the executable, but players also drop them
into sub-folders, so discovery walks the whole game tree instead of only the
root. The tree also contains this repository's own backend directories and the
staging area, which must never be mistaken for game content.

``write_workbook_template`` closes the loop for games that ship no workbook:
the caller extracts source text from the engine assets and exports an empty
target column for a translator to fill in. The written file has to stay
readable by the loader the build already uses, so no second xlsx reader is
introduced here.
"""
import hashlib
import os
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

WORKBOOK_SUFFIX = '.xlsx'
# Directories that belong to this repository or to the build staging area, not
# to the game: a workbook found below them is never the game's own table.
BACKEND_DIRS = frozenset({'skills', 'openspec', '.git', '.android-port-work'})
# Header tokens accepted in the first two cells of the first row. They mirror
# the header set the loader skips, so a real table is never rejected for having
# a header and a mis-named spreadsheet is never adopted.
HEADER_TOKENS = frozenset({
    '原文', '译文', '日文', '中文', 'japanese', 'chinese', 'source', 'target',
})
TEMPLATE_HEADERS = ('原文', '译文')
CACHE_KEY_SEPARATOR = '\x00'

_MAIN_NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
_REL_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_SHEET_NAME = '对照'
_XML_DECLARATION = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


def _backend():
    """Return the ``pc2android`` module that owns the workbook reader.

    The import is resolved per call because ``pc2android`` imports this module
    for its WebView wiring; a module-level import would close an import cycle
    and hand back a half-initialised module. Only stateless members (the reader
    and the filename marker tuple) are taken from it.
    """
    import pc2android
    return pc2android


def _cell_text(cell, shared, namespace):
    value = cell.find('m:v', namespace)
    text = '' if value is None or value.text is None else value.text
    if cell.get('t') == 's' and text:
        text = shared[int(text)]
    elif cell.get('t') == 'inlineStr':
        text = ''.join(node.text or '' for node in cell.findall('.//m:t', namespace))
    return text


def _first_row(path):
    """Return the first two cell texts of the first row of the first sheet."""
    namespace = {'m': _MAIN_NS}
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        shared = []
        if 'xl/sharedStrings.xml' in names:
            root = ElementTree.fromstring(archive.read('xl/sharedStrings.xml'))
            shared = [
                ''.join(node.text or '' for node in item.findall('.//m:t', namespace))
                for item in root.findall('m:si', namespace)
            ]
        sheets = sorted(
            name for name in names
            if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', name)
        )
        for sheet in sheets:
            root = ElementTree.fromstring(archive.read(sheet))
            for row in root.findall('.//m:row', namespace):
                values = []
                for cell in row.findall('m:c', namespace):
                    values.append(_cell_text(cell, shared, namespace))
                    if len(values) == 2:
                        break
                return values
    return []


def _has_translation_header(path):
    try:
        values = _first_row(path)
    except Exception:
        return False
    if len(values) < 2:
        return False
    return all(value.strip().lower() in HEADER_TOKENS for value in values[:2])


def _prune(name):
    return name.startswith('.') or name in BACKEND_DIRS


def find_workbook(source):
    """Locate the richest translation workbook inside a game tree.

    Returns ``(path, translations)`` where ``translations`` maps source text to
    target text exactly as ``load_translation_workbook(..., include_unchanged=True)``
    produces it, or ``None`` when the game ships no usable table.

    Candidates in the root directory keep the historical behaviour and are not
    header-checked; candidates below it must carry a source/target header in
    their first row so that a spreadsheet merely named "中文对照" is not adopted.
    A blank target means "not translated yet", so the table with the most
    filled entries wins and ties go to the shallower directory; a table whose
    targets are all blank (an exported template) is not a candidate at all.
    """
    root = Path(source)
    if not root.is_dir():
        return None
    backend = _backend()
    markers = backend.TRANSLATION_WORKBOOK_MARKERS
    load = backend.load_translation_workbook
    best = None
    for current, directories, names in os.walk(root):
        directories[:] = sorted(name for name in directories if not _prune(name))
        depth = len(Path(current).relative_to(root).parts)
        for name in sorted(names):
            if not name.lower().endswith(WORKBOOK_SUFFIX):
                continue
            path = Path(current) / name
            if not any(marker in path.stem.lower() for marker in markers):
                continue
            if depth and not _has_translation_header(path):
                continue
            try:
                translations = load(path, include_unchanged=True)
            except Exception:
                continue
            filled = sum(1 for target in translations.values() if target and target.strip())
            if not filled:
                continue
            rank = (-filled, depth)
            if best is None or rank < best[0]:
                best = (rank, path, translations)
    if best is None:
        return None
    return best[1], best[2]


def rows_from_scripts(scripts):
    """Flatten ``{path: [text, ...]}`` into de-duplicated rows in first-seen order."""
    rows = []
    seen = set()
    for texts in scripts.values():
        for text in texts:
            if text and text not in seen:
                seen.add(text)
                rows.append(text)
    return rows


def content_cache_key(rows):
    """Content hash of the extracted rows.

    The key depends on the text only, so two tables with the same content but
    different file names share one translation cache entry.
    """
    joined = CACHE_KEY_SEPARATOR.join(rows)
    return hashlib.sha256(joined.encode('utf-8')).hexdigest()


def write_workbook_template(path, rows):
    """Write an xlsx template with the source column filled and the target empty.

    Rows without text are dropped because the loader ignores them as well, so
    the file always reads back with the same source set that was handed in.
    """
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    entries = [row for row in rows if row]
    shared = []
    index = {}

    def shared_index(text):
        if text not in index:
            index[text] = len(shared)
            shared.append(text)
        return index[text]

    def cell_xml(reference, position):
        return f'<c r="{reference}" t="s"><v>{position}</v></c>'

    shared_index('')
    sheet = [
        '<row r="1">'
        f'{cell_xml("A1", shared_index(TEMPLATE_HEADERS[0]))}'
        f'{cell_xml("B1", shared_index(TEMPLATE_HEADERS[1]))}'
        '</row>'
    ]
    for number, source in enumerate(entries, start=2):
        sheet.append(
            f'<row r="{number}">'
            f'{cell_xml(f"A{number}", shared_index(source))}'
            f'{cell_xml(f"B{number}", shared_index(""))}'
            '</row>'
        )
    strings = ''.join(
        f'<si><t xml:space="preserve">{escape(text)}</t></si>' for text in shared
    )
    temporary = destination.with_name(destination.name + '.tmp')
    parts = {
        '[Content_Types].xml': (
            _XML_DECLARATION
            + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            + '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            + '<Default Extension="xml" ContentType="application/xml"/>'
            + '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            + '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            + '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
            + '</Types>'
        ),
        '_rels/.rels': (
            _XML_DECLARATION
            + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + f'<Relationship Id="rId1" Type="{_REL_NS}/officeDocument" Target="xl/workbook.xml"/>'
            + '</Relationships>'
        ),
        'xl/workbook.xml': (
            _XML_DECLARATION
            + f'<workbook xmlns="{_MAIN_NS}" xmlns:r="{_REL_NS}">'
            + f'<sheets><sheet name="{_SHEET_NAME}" sheetId="1" r:id="rId1"/></sheets>'
            + '</workbook>'
        ),
        'xl/_rels/workbook.xml.rels': (
            _XML_DECLARATION
            + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + f'<Relationship Id="rId1" Type="{_REL_NS}/worksheet" Target="worksheets/sheet1.xml"/>'
            + f'<Relationship Id="rId2" Type="{_REL_NS}/sharedStrings" Target="sharedStrings.xml"/>'
            + '</Relationships>'
        ),
        'xl/worksheets/sheet1.xml': (
            _XML_DECLARATION
            + f'<worksheet xmlns="{_MAIN_NS}"><sheetData>{"".join(sheet)}</sheetData></worksheet>'
        ),
        'xl/sharedStrings.xml': (
            _XML_DECLARATION
            + f'<sst xmlns="{_MAIN_NS}" count="{len(shared)}" uniqueCount="{len(shared)}">'
            + f'{strings}</sst>'
        ),
    }
    try:
        with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, content in parts.items():
                archive.writestr(name, content)
        os.replace(temporary, destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return destination
