"""RGSSAD v1/v3 archive reader and writer (RPG Maker XP/VX/VX Ace).

Layout (v3): b"RGSSAD" + version byte, then u32 base magic; entry key is
``base * 9 + 3`` (u32). Each entry header stores offset/size/key/name length
XORed with that key; names XOR with the key rotated per byte; file data is
XORed with the entry key, rolling ``key = key * 7 + 3`` per 4-byte block.
"""
import struct
from pathlib import Path

MAGIC = b'RGSSAD'


class ArchiveError(RuntimeError):
    pass


def _u32(data, pos):
    if pos + 4 > len(data):
        raise ArchiveError('unexpected end of archive')
    return int.from_bytes(data[pos:pos + 4], 'little')


def _name_key_byte(key, index):
    return (key >> (8 * (index % 4))) & 0xFF


def crypt_data(data, key):
    out = bytearray(data)
    rolling = key & 0xFFFFFFFF
    for start in range(0, len(out), 4):
        for j in range(4):
            if start + j < len(out):
                out[start + j] ^= (rolling >> (8 * j)) & 0xFF
        rolling = (rolling * 7 + 3) & 0xFFFFFFFF
    return bytes(out)


class Entry:
    __slots__ = ('name', 'offset', 'size', 'key')

    def __init__(self, name, offset, size, key):
        self.name = name
        self.offset = offset
        self.size = size
        self.key = key

    def __repr__(self):
        return f'Entry({self.name!r}, offset={self.offset}, size={self.size})'


class Archive:
    def __init__(self, path):
        self.path = Path(path)
        self.version = 0
        self.entries = []
        self._data = None
        self._load()

    def _bytes(self):
        if self._data is None:
            self._data = self.path.read_bytes()
        return self._data

    def _load(self):
        data = self._bytes()
        if len(data) < 8 or not data.startswith(MAGIC):
            raise ArchiveError(f'not an RGSS archive: {self.path}')
        self.version = data[7]
        if self.version == 3:
            self._load_v3(data)
        elif self.version == 1:
            self._load_v1(data)
        else:
            raise ArchiveError(f'unsupported archive version {self.version}')

    def _load_v3(self, data):
        if len(data) < 12:
            raise ArchiveError(f'archive header truncated: {self.path}')
        base = _u32(data, 8)
        key = (base * 9 + 3) & 0xFFFFFFFF
        pos = 12
        while True:
            if pos + 4 > len(data):
                raise ArchiveError(f'truncated entry directory at {pos}')
            offset = _u32(data, pos) ^ key
            if offset == 0:
                break
            if pos + 16 > len(data):
                raise ArchiveError(f'truncated entry header at {pos}')
            size = _u32(data, pos + 4) ^ key
            entry_key = _u32(data, pos + 8) ^ key
            name_len = _u32(data, pos + 12) ^ key
            pos += 16
            if not 0 < name_len <= 4096 or pos + name_len > len(data):
                raise ArchiveError(f'bad entry name length at {pos}')
            name_bytes = bytes(
                data[pos + i] ^ _name_key_byte(key, i) for i in range(name_len))
            name = name_bytes.decode('utf-8', errors='replace').replace('\\', '/')
            pos += name_len
            if offset + size > len(data):
                raise ArchiveError(f'truncated entry {name}')
            self.entries.append(Entry(name, offset, size, entry_key))

    def _load_v1(self, data):
        key = 0xDEADCAFE
        pos = 8
        while pos < len(data):
            if pos + 4 > len(data):
                raise ArchiveError(f'truncated v1 entry header at {pos}')
            name_len = _u32(data, pos) ^ key
            key = (key * 7 + 3) & 0xFFFFFFFF
            pos += 4
            if not 0 < name_len <= 4096 or pos + name_len > len(data):
                raise ArchiveError(f'bad v1 entry name length at {pos}')
            name_bytes = bytearray(data[pos:pos + name_len])
            for i in range(name_len):
                name_bytes[i] ^= key & 0xFF
                key = (key * 7 + 3) & 0xFFFFFFFF
            name = name_bytes.decode('utf-8', errors='replace').replace('\\', '/')
            pos += name_len
            if pos + 4 > len(data):
                raise ArchiveError(f'truncated v1 entry size at {pos}')
            size = _u32(data, pos) ^ key
            key = (key * 7 + 3) & 0xFFFFFFFF
            pos += 4
            if pos + size > len(data):
                raise ArchiveError(f'truncated v1 entry {name}')
            self.entries.append(Entry(name, pos, size, key))
            pos += size

    def find(self, name):
        wanted = name.replace('\\', '/').lower()
        for entry in self.entries:
            if entry.name.lower() == wanted:
                return entry
        return None

    def read(self, entry):
        data = self._bytes()
        raw = data[entry.offset:entry.offset + entry.size]
        if len(raw) != entry.size:
            raise ArchiveError(f'truncated entry {entry.name}')
        return crypt_data(raw, entry.key)


def build_v1(entries):
    """Pack ``[(name, plain_bytes)]`` into an RGSSAD v1 archive.

    v1 is the on-disk container for both ``Game.rgssad`` (RGSS1) and
    ``Game.rgss2a`` (RGSS2). The rolling directory key and per-entry payload
    encryption mirror ``_load_v1`` exactly, so round-trips are byte-faithful.
    """
    out = bytearray(MAGIC + b'\x00\x01')
    key = 0xDEADCAFE
    for name, payload in entries:
        name_bytes = name.replace('/', '\\').encode('utf-8')
        if not 0 < len(name_bytes) <= 4096:
            raise ArchiveError(f'bad v1 entry name length {len(name_bytes)}: {name!r}')
        out += struct.pack('<I', len(name_bytes) ^ key)
        key = (key * 7 + 3) & 0xFFFFFFFF
        for byte in name_bytes:
            out.append(byte ^ (key & 0xFF))
            key = (key * 7 + 3) & 0xFFFFFFFF
        out += struct.pack('<I', len(payload) ^ key)
        key = (key * 7 + 3) & 0xFFFFFFFF
        out += crypt_data(payload, key)
    return bytes(out)


def build(entries, base_magic=0x6D6B7870, version=3):
    """Pack ``[(name, plain_bytes)]`` into an RGSSAD v3 (or v1) archive.

    Every entry re-encrypts under its own rolling key while stored names keep
    the archive-level XOR; non-listed entries are the caller's responsibility.
    """
    if version == 1:
        return build_v1(entries)
    if version != 3:
        raise ArchiveError(f'unsupported archive version {version}')
    key = (base_magic * 9 + 3) & 0xFFFFFFFF
    prepared = []
    for name, payload in entries:
        name_bytes = name.replace('/', '\\').encode('utf-8')
        entry_key = (base_magic ^ (len(prepared) * 0x9E3779B1)) & 0xFFFFFFFF
        entry_key = (entry_key * 7 + 3) & 0xFFFFFFFF
        data = crypt_data(payload, entry_key)
        prepared.append((name_bytes, entry_key, data))
    data_start = 12 + sum(16 + len(nb) for nb, _, _ in prepared) + 4
    out = bytearray(MAGIC + b'\x00\x03' + struct.pack('<I', base_magic))
    offset = data_start
    for name_bytes, entry_key, data in prepared:
        out += struct.pack('<I', offset ^ key)
        out += struct.pack('<I', len(data) ^ key)
        out += struct.pack('<I', entry_key ^ key)
        out += struct.pack('<I', len(name_bytes) ^ key)
        for i, byte in enumerate(name_bytes):
            out.append(byte ^ _name_key_byte(key, i))
        offset += len(data)
    out += struct.pack('<I', 0 ^ key)  # entry list terminator (offset 0)
    for _, _, data in prepared:
        out += data
    return bytes(out)


__all__ = ['Archive', 'ArchiveError', 'Entry', 'build', 'build_v1', 'crypt_data', 'MAGIC']
