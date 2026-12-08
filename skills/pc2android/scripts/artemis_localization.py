"""Artemis ``pf8`` text extraction for the runtime translation override.

Read-only. The four archives in a game root (``root.pfs`` plus ``.000``–``.002``)
are mounted by their inline directory only; entry payloads are decrypted with a
repeating 20-byte XOR pad that is derived per volume as
``SHA-1(index[7 : 7 + u32@3])`` — the same rule as GARbro ``ArcPFS.cs`` — so no
pad constant is stored and no plaintext entry is needed to read a volume. The
layout and the pad rule are the ones recorded in ``docs/native-api/artemis.md``
§Pack layout / §Pad derivation; the Rust reader
``crates/crysirror-artemis/src/pfs.rs`` mounts the same volumes and its census
is the number this module is checked against.

Text surface
------------
Only ``.ast`` scene tables carry player text: the 424 ``.ipt`` files hold
layout ids and no CJK at all, the single ``.iet`` script none, and the 44
``.lua`` framework files 294 CJK literals that are developer notifications
(``通知``, ``警告``, ``BGM再生``), not narrative or menu text. None of those
forms is scanned, and none is dropped silently either: :func:`census` counts
their CJK string literals as ``unscanned_cjk`` so the gap is a number, not a
claim. An ``.ast`` file is a Lua 5.1 table literal::

    ast = {
        { {"bg", file = "bg18a", ...}, {"text"} },      -- script flow block
        text = {
            [1] = {
                name = {"name", name = "由乃"},          -- speaker name
                {"「おはよう。」"}                        -- message body
            },
            [2] = { {"一行目", {"rt2"}, "二行目"} },      -- one message, three parts
        },
        label = { main = 1 },
    }

A translation unit is one string literal, never a joined line: the adapter's
runtime joins the parts of a block before it publishes a `TextRun`, and
pre-joining here would move the key away from that boundary. Collected forms:

* every positional string of a table that is not a command table (the message
  body, including each part of a split message);
* positional strings after the command name for the ``text``/``name`` commands;
* the ``name`` attribute of a ``name`` command (speaker) and the ``text``
  attribute of a ``select`` command (choice option) — measured surfaces, not a
  guess: on the installed title of the 07.8 census the ``name`` attribute holds
  15,507 CJK names and ``select``'s ``text`` attribute 15 CJK options.

Not collected, and why: command names and the ASCII id attributes (``file``,
``path``, ``face``, ``ch``, ``rule``, …) are never text; ``cond``/``exp`` hold
variable expressions and ``mw`` the single ``select`` prompt — none is a
``text``/``name`` string, so they stay out of the table and are counted by
:func:`census` instead of being dropped silently. Units without a kana or
ideograph character are skipped as non-text (the shared rule of the extraction
contract), which also removes the ASCII-only strings.

Keys
----
``artemis:<entry>#<line>:<ordinal>``: the published entry path (``\\``
normalised to ``/``), the 1-based line of the literal in the decoded source and
the 1-based ordinal of that literal among the units of the same line. Entries
come in mount order (first appearance wins; a later volume that stores the name
again replaces its payload) so two runs on the same tree return the same
sequence.

Failures
--------
Every deviation is a named :class:`ArtemisPackError` carrying the volume, the
entry or the byte offset: a missing volume, a magic that is not ``pf8`` (no
other version has sample evidence), an index or directory that runs past the
volume, an entry range outside the volume, a source that is neither UTF-8 nor
CP932-in-comments-only, or an index too small to hold its own records and
auxiliary block (the pad is then not derivable). The directory of all four
volumes is validated before a single payload is read, so a corrupt volume yields
no partial table.
"""
import hashlib
import re
import struct
from pathlib import Path

VOLUME_NAMES = ('root.pfs', 'root.pfs.000', 'root.pfs.001', 'root.pfs.002')
#: `pf8` is the version-8 magic; a `pf7`/`pf9` volume has no sample evidence.
MAGIC = b'pf8'
HEADER_LEN = 11
PAD_LEN = 20
#: Auxiliary block after the records: `u32 count + 1`, a `u32` unit size and
#: `(count + 1)` eight-byte records. Only its length is checked; it takes part
#: in the pad hash, which is why a wrong length breaks the pad derivation.
AUX_PREFIX = 8
#: Guards a corrupt entry count from running the record loop before the
#: directory length can reject it; the four retail volumes carry 10,111 at most.
MAX_ENTRIES = 1 << 20
SCRIPT_SUFFIXES = ('.ast', '.ipt', '.lua', '.iet')
MESSAGE_SUFFIX = '.ast'
CP932 = 'cp932'
TEXT_CHARACTER = re.compile('[぀-ヿ㐀-䶿一-鿿ｦ-ﾟ]')
IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
COMMAND_NAME = re.compile(r'[A-Za-z0-9_/]+')
#: Strings a command carries as its own text (positional form).
COMMAND_STRING_COMMANDS = ('text', 'name')
#: Named text attributes per command: a command's `text`/`name` string.
COMMAND_TEXT_ATTRIBUTES = {'name': ('name',), 'text': ('text',), 'select': ('text',)}
#: Known payload signatures used by :func:`census` to prove the pad from
#: plaintext. `.mp4` is the one entry stored plaintext and is left out.
FORMAT_SIGNATURES = {
    '.png': (b'\x89PNG',),
    '.ogg': (b'OggS',),
    '.asb': (b'ASB\x00',),
    '.ttf': (b'OTTO', b'\x00\x01\x00\x00'),
    '.psd': (b'8BPS',),
    '.wav': (b'RIFF',),
}
SHORT_ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', 'a': '\a', 'b': '\b', 'f': '\f',
                 'v': '\v', '\\': '\\', '"': '"', "'": "'", '\n': '\n'}


class ArtemisPackError(RuntimeError):
    """Raised when a pf8 volume or an Artemis source is not the supported form."""


def _u32(data, offset, *, where):
    if offset + 4 > len(data):
        raise ArtemisPackError(f'{where}: 4-byte field at {offset} runs past the buffer')
    return struct.unpack_from('<I', data, offset)[0]


def _derive_pad(index, where='artemis pf8 pad'):
    """Return the 20-byte payload pad of a volume: ``SHA-1`` of its index bytes."""
    if not index:
        raise ArtemisPackError(f'{where}: the index region is empty, no pad is derivable')
    return hashlib.sha1(index).digest()


def _xor(data, pad):
    """XOR ``data`` with the repeating ``pad`` (pad starts at the entry's first byte)."""
    if not data:
        return b''
    key = (pad * (len(data) // PAD_LEN + 1))[:len(data)]
    return (int.from_bytes(data, 'big') ^ int.from_bytes(key, 'big')).to_bytes(len(data), 'big')


class _Volume:
    """One mounted volume: its pad, its directory records and the file itself."""

    def __init__(self, name, path, pad, records):
        self.name = name
        self.path = path
        self.pad = pad
        self.records = records

    def read(self, entry):
        with open(self.path, 'rb') as handle:
            handle.seek(entry.offset)
            raw = handle.read(entry.size)
        if len(raw) != entry.size:
            raise ArtemisPackError(
                f'artemis pf8 `{self.name}`: entry `{entry.key}` reads {len(raw)} bytes '
                f'at {entry.offset}, {entry.size} recorded')
        return _xor(raw, self.pad)


class _Entry:
    """One published entry of the merged directory."""

    __slots__ = ('key', 'volume', 'offset', 'size')

    def __init__(self, key, volume, offset, size):
        self.key = key
        self.volume = volume
        self.offset = offset
        self.size = size


def _parse_volume(path, name):
    volume_size = path.stat().st_size
    with open(path, 'rb') as handle:
        header = handle.read(HEADER_LEN)
        if len(header) < HEADER_LEN:
            raise ArtemisPackError(
                f'artemis pf8 `{name}`: header of {len(header)} bytes at 0 is shorter '
                f'than {HEADER_LEN}')
        if header[:3] != MAGIC:
            raise ArtemisPackError(
                f'artemis pf8 `{name}`: magic {header[:3]!r} at 0 is not the version-8 '
                f'`pf8` magic; no other pf version has sample evidence')
        index_size = _u32(header, 3, where=f'artemis pf8 `{name}` header')
        count = _u32(header, 7, where=f'artemis pf8 `{name}` header')
        if count > MAX_ENTRIES:
            raise ArtemisPackError(
                f'artemis pf8 `{name}`: entry count {count} exceeds the {MAX_ENTRIES} limit')
        data_start = 7 + index_size
        if data_start > volume_size:
            raise ArtemisPackError(
                f'artemis pf8 `{name}`: u32@3 = {index_size} puts the data start at '
                f'{data_start}, past the {volume_size} byte volume')
        handle.seek(7)
        index = handle.read(index_size)
    if len(index) != index_size:
        raise ArtemisPackError(
            f'artemis pf8 `{name}`: index of {index_size} bytes at 7 is truncated at '
            f'{len(index)} bytes')
    pad = _derive_pad(index, where=f'artemis pf8 `{name}`')
    records = []
    cursor = 4
    for position in range(count):
        where = f'artemis pf8 `{name}` record {position}'
        name_length = _u32(index, cursor, where=where)
        if name_length == 0:
            raise ArtemisPackError(f'{where}: empty name')
        name_start = cursor + 4
        name_end = name_start + name_length
        if name_end > index_size:
            raise ArtemisPackError(
                f'{where}: name of {name_length} bytes at {name_start} runs past the '
                f'{index_size} byte index')
        try:
            record_name = index[name_start:name_end].decode('ascii')
        except UnicodeDecodeError as error:
            raise ArtemisPackError(
                f'{where}: name at {name_start} is not ASCII: {error}') from error
        field = name_end + 4
        offset = _u32(index, field, where=f'{where} (`{record_name}`) offset')
        size = _u32(index, field + 4, where=f'{where} (`{record_name}`) size')
        if offset < data_start:
            raise ArtemisPackError(
                f'artemis pf8 `{name}`: entry `{record_name}` offset {offset} points '
                f'inside the directory (data starts at {data_start})')
        if offset + size > volume_size:
            raise ArtemisPackError(
                f'artemis pf8 `{name}`: entry `{record_name}` range {offset}+{size} ends '
                f'past the {volume_size} byte volume')
        records.append((record_name, offset, size))
        cursor = field + 8
    auxiliary = (count + 1) * 8 + AUX_PREFIX
    if index_size < auxiliary:
        raise ArtemisPackError(
            f'artemis pf8 `{name}`: u32@3 = {index_size} is smaller than the {auxiliary} '
            f'byte auxiliary block implied by {count} entries, so no pad is derivable')
    expected = index_size - auxiliary
    if cursor != expected:
        last = records[-1][0] if records else ''
        raise ArtemisPackError(
            f'artemis pf8 `{name}`: the directory ends at {cursor} but u32@3 = '
            f'{index_size} minus the {auxiliary} byte auxiliary block implies {expected}'
            + (f' (last entry `{last}`)' if last else ''))
    return _Volume(name, path, pad, records)


def mount(game_root):
    """Return the merged entry list of the four volumes, in mount order."""
    root = Path(game_root)
    volumes = []
    for name in VOLUME_NAMES:
        path = root / name
        if not path.is_file():
            raise ArtemisPackError(
                f'artemis pf8 mount: volume {path} is missing; the four volumes '
                f'{", ".join(VOLUME_NAMES)} are required')
        volumes.append(_parse_volume(path, name))
    entries = []
    positions = {}
    for volume in volumes:
        for record_name, offset, size in volume.records:
            key = record_name.replace('\\', '/')
            entry = _Entry(key, volume, offset, size)
            if key in positions:
                entries[positions[key]] = entry
            else:
                positions[key] = len(entries)
                entries.append(entry)
    return entries, volumes


def _tokenize(text, label):
    """Split Lua source into ``(kind, value, line)`` tokens, dropping whitespace and comments.

    Only the literal forms an `.ast` scene table uses are carried: short strings
    with Lua 5.1 escapes, long strings, identifiers, numbers and punctuation.
    ``label`` names the entry in a failure.
    """
    tokens = []
    at, line, total = 0, 1, len(text)
    while at < total:
        char = text[at]
        if char == '\n':
            line += 1
            at += 1
            continue
        if char in ' \t\r':
            at += 1
            continue
        if text.startswith('--', at):
            if text.startswith('--[[', at):
                end = text.find(']]', at)
                if end < 0:
                    raise ArtemisPackError(f'{label}: unterminated long comment at line {line}')
                line += text.count('\n', at, end)
                at = end + 2
            else:
                end = text.find('\n', at)
                at = total if end < 0 else end
            continue
        if char in '"\'':
            quote, start_line = char, line
            at += 1
            buffer = []
            while at < total and text[at] != quote:
                if text[at] == '\\' and at + 1 < total:
                    following = text[at + 1]
                    if following.isdigit():
                        digits = ''
                        while at + 1 + len(digits) < total and len(digits) < 3 \
                                and text[at + 1 + len(digits)].isdigit():
                            digits += text[at + 1 + len(digits)]
                        buffer.append(chr(int(digits)))
                        at += 1 + len(digits)
                        continue
                    if following == '\n':
                        line += 1
                        at += 2
                        continue
                    buffer.append(SHORT_ESCAPES.get(following, '\\' + following))
                    at += 2
                    continue
                if text[at] == '\n':
                    line += 1
                buffer.append(text[at])
                at += 1
            if at >= total:
                raise ArtemisPackError(f'{label}: unterminated string at line {start_line}')
            at += 1
            tokens.append(('string', ''.join(buffer), start_line))
            continue
        if text.startswith('[[', at):
            end = text.find(']]', at + 2)
            if end < 0:
                raise ArtemisPackError(f'{label}: unterminated long string at line {line}')
            body = text[at + 2:end]
            tokens.append(('string', body, line))
            line += body.count('\n')
            at = end + 2
            continue
        match = IDENTIFIER.match(text, at)
        if match:
            tokens.append(('ident', match.group(0), line))
            at = match.end()
            continue
        if char.isdigit():
            end = at
            while end < total and (text[end].isdigit() or text[end] in '.xXabcdefABCDEF'):
                end += 1
            tokens.append(('number', text[at:end], line))
            at = end
            continue
        tokens.append(('punct', char, line))
        at += 1
    return tokens


def _parse(tokens, label):
    """Parse the table-literal subset of an `.ast` source.

    Returns a list of nodes: ``('table', [(key, node), …])``, ``('string', text,
    line)`` and ``('other',)`` for anything the extractor does not read (calls,
    variables, numbers).
    """
    at = [0]
    total = len(tokens)

    def value():
        kind, token, line = tokens[at[0]]
        if kind == 'string':
            at[0] += 1
            return ('string', token, line)
        if kind == 'punct' and token == '{':
            at[0] += 1
            return table()
        depth = 0
        while at[0] < total:
            kind, token, _ = tokens[at[0]]
            if kind == 'punct' and token in '([{':
                depth += 1
            elif kind == 'punct' and token in ')]}':
                if depth == 0:
                    break
                depth -= 1
            elif kind == 'punct' and token in ',;' and depth == 0:
                break
            at[0] += 1
        return ('other',)

    def table():
        fields = []
        while at[0] < total:
            kind, token, _line = tokens[at[0]]
            if kind == 'punct' and token == '}':
                at[0] += 1
                return ('table', fields)
            if kind == 'punct' and token in ',;':
                at[0] += 1
                continue
            if kind == 'punct' and token == '[':
                at[0] += 1
                key = None
                if at[0] < total and tokens[at[0]][0] == 'string':
                    key = tokens[at[0]][1]
                depth = 1
                while at[0] < total and depth:
                    kind, token, _line = tokens[at[0]]
                    if kind == 'punct' and token == '[':
                        depth += 1
                    elif kind == 'punct' and token == ']':
                        depth -= 1
                    at[0] += 1
                if at[0] < total and tokens[at[0]][:2] == ('punct', '='):
                    at[0] += 1
                fields.append((key, value()))
                continue
            if kind == 'ident' and at[0] + 1 < total and tokens[at[0] + 1][:2] == ('punct', '='):
                at[0] += 2
                fields.append((token, value()))
                continue
            fields.append((None, value()))
        raise ArtemisPackError(f'{label}: table literal is not closed')

    roots = []
    while at[0] < total:
        kind, token, _line = tokens[at[0]]
        if kind == 'punct' and token == '{':
            roots.append(value())
        else:
            at[0] += 1
    return roots


def _ast_strings(text, label):
    """Read one `.ast` source.

    Returns ``(messages, commands, excluded)``: the ``(line, string)`` message
    literals in source order, the command-name counts and the CJK attribute
    strings the contract leaves out, keyed by attribute name.
    """
    messages = []
    commands = {}
    excluded = {}

    def emit(node):
        if TEXT_CHARACTER.search(node[1]):
            messages.append((node[2], node[1]))

    def walk(fields):
        positional = [node for key, node in fields if key is None]
        command = None
        if positional and positional[0][0] == 'string' and COMMAND_NAME.fullmatch(positional[0][1]):
            command = positional[0][1]
            commands[command] = commands.get(command, 0) + 1
        if command is None:
            for node in positional:
                if node[0] == 'string':
                    emit(node)
        elif command in COMMAND_STRING_COMMANDS:
            for node in positional[1:]:
                if node[0] == 'string':
                    emit(node)
        text_attributes = COMMAND_TEXT_ATTRIBUTES.get(command, ())
        for key, node in fields:
            if key is not None and node[0] == 'string' and key not in text_attributes:
                if TEXT_CHARACTER.search(node[1]):
                    excluded[key] = excluded.get(key, 0) + 1
            elif key in text_attributes and node[0] == 'string':
                emit(node)
            elif node[0] == 'table':
                walk(node[1])

    for root in _parse(_tokenize(text, label), label):
        if root[0] == 'table':
            walk(root[1])
    return messages, commands, excluded


def _comment_only_non_ascii(text):
    """True when every non-ASCII character sits inside a Lua comment.

    The two CP932 scripts in the sample keep their Japanese in comments while the
    code is ASCII; any other non-ASCII byte means the file is not the UTF-8 form
    the engine declares and would corrupt text if decoded as CP932.
    """
    at, total = 0, len(text)
    while at < total:
        char = text[at]
        if char in '"\'':
            quote = char
            at += 1
            while at < total and text[at] != quote:
                if text[at] == '\\':
                    at += 1
                elif not text[at].isascii():
                    return False
                at += 1
            at += 1
            continue
        if text.startswith('--[[', at):
            end = text.find(']]', at)
            if end < 0:
                return False
            at = end + 2
            continue
        if text.startswith('--', at):
            end = text.find('\n', at)
            at = total if end < 0 else end
            continue
        if not char.isascii():
            return False
        at += 1
    return True


def _decode_source(entry, raw):
    """Decode one script entry; return ``(text, encoding)`` with named failures."""
    try:
        return raw.decode('utf-8'), 'utf-8'
    except UnicodeDecodeError as error:
        try:
            text = raw.decode(CP932)
        except UnicodeDecodeError as cp932_error:
            raise ArtemisPackError(
                f'artemis pf8 entry `{entry.key}` is neither UTF-8 nor CP932: '
                f'{error} / {cp932_error}') from error
        if not _comment_only_non_ascii(text):
            raise ArtemisPackError(
                f'artemis pf8 entry `{entry.key}` is not UTF-8 and its non-comment '
                f'bytes are not ASCII: {error}') from error
        return text, 'cp932-comments'


def extract_units(game_root):
    """Return ``[(key, source)]`` for every Artemis message string, in mount order."""
    entries, _volumes = mount(game_root)
    units = []
    ordinals = {}
    for entry in entries:
        if not entry.key.lower().endswith(MESSAGE_SUFFIX):
            continue
        text, _encoding = _decode_source(entry, entry.volume.read(entry))
        messages, _commands, _excluded = _ast_strings(text, f'artemis pf8 entry `{entry.key}`')
        for line, source in messages:
            ordinal = ordinals.get((entry.key, line), 0) + 1
            ordinals[(entry.key, line)] = ordinal
            units.append((f'artemis:{entry.key}#{line}:{ordinal}', source))
    return units


def census(game_root):
    """Return the read-only count of the pack, used to cross-check the adapter census.

    The numbers mirror ``docs/native-api/artemis.md`` §Script containers and the
    07.8 used surface: volumes, directory records, published entries, the patch
    overrides, the script extensions, how many scripts decode as UTF-8 against
    CP932-in-comments-only, the `.ast` command counts, the message units, the CJK
    literals of the forms the extractor does not scan and the volumes whose pad
    is confirmed by a decrypted known signature.
    """
    entries, volumes = mount(game_root)
    extensions = {}
    for entry in entries:
        suffix = Path(entry.key).suffix.lower()
        extensions[suffix] = extensions.get(suffix, 0) + 1
    scripts = [entry for entry in entries if Path(entry.key).suffix.lower() in SCRIPT_SUFFIXES]
    encodings = {}
    commands = {}
    ast_bytes = 0
    excluded_attributes = {}
    unscanned_cjk = {suffix: 0 for suffix in SCRIPT_SUFFIXES if suffix != MESSAGE_SUFFIX}
    units = 0
    for entry in scripts:
        raw = entry.volume.read(entry)
        text, encoding = _decode_source(entry, raw)
        encodings[encoding] = encodings.get(encoding, 0) + 1
        label = f'artemis pf8 entry `{entry.key}`'
        if not entry.key.lower().endswith(MESSAGE_SUFFIX):
            suffix = Path(entry.key).suffix.lower()
            found = unscanned_cjk.get(suffix, 0) + sum(
                1 for kind, value, _line in _tokenize(text, label)
                if kind == 'string' and TEXT_CHARACTER.search(value))
            unscanned_cjk[suffix] = found
            continue
        ast_bytes += len(raw)
        messages, entry_commands, entry_excluded = _ast_strings(text, label)
        units += len(messages)
        for name, count in entry_commands.items():
            commands[name] = commands.get(name, 0) + count
        for attribute, count in entry_excluded.items():
            excluded_attributes[attribute] = excluded_attributes.get(attribute, 0) + count
    verified = 0
    for volume in volumes:
        if _pad_confirmed(volume):
            verified += 1
    return {
        'volumes': len(volumes),
        'records': sum(len(volume.records) for volume in volumes),
        'entries': len(entries),
        'overridden': sum(len(volume.records) for volume in volumes) - len(entries),
        'extensions': extensions,
        'scripts': len(scripts),
        'ast_bytes': ast_bytes,
        'encodings': encodings,
        'commands': commands,
        'units': units,
        'excluded_attributes': excluded_attributes,
        'unscanned_cjk': unscanned_cjk,
        'pads_verified': verified,
    }


def _pad_confirmed(volume):
    """True when one entry of the volume decrypts to its format signature.

    The pad is a pure function of the index, so a known plaintext signature
    confirms the derivation without a stored constant; the one plaintext `.mp4`
    is outside :data:`FORMAT_SIGNATURES` and cannot be misread as evidence.
    """
    with open(volume.path, 'rb') as handle:
        for record_name, offset, size in volume.records:
            signatures = FORMAT_SIGNATURES.get(Path(record_name).suffix.lower())
            if not signatures or size < 8:
                continue
            handle.seek(offset)
            plain = _xor(handle.read(8), volume.pad)
            if any(plain.startswith(signature) for signature in signatures):
                return True
    return False


__all__ = ['ArtemisPackError', 'census', 'extract_units']
