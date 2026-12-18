"""素材级渲染证据门禁单测（合成 PNG/JPEG/SRTS fixture，不依赖本机 Downloads/M1 证据）。

覆盖：
- SRPG 标题必须是 scene table `titleback` 推导出的素材（黑底+四行文字判红；贴入素材判过）；
- 近黑/纯色/仅文字/重复帧不通过视觉平面；
- `delivery-frames-<engine>.tsv` 必须绑定 runtime-evidence 行的 artifact_sha，缺帧、
  无帧 sha、帧文件缺失或 sha 不符、near-black/failed 一律 blocker；
- 只有手写 runtime-evidence 六列（旧纸面 pass）没有帧证据 → 门禁判红；
- SRTS v10 解析器对合成夹具的布局校验；零售 runtime.rts 解析按 `SRPG_CENSUS_GAME`
  门控（未设置显式 skip）。
"""

import base64
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skills" / "pc2android" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import pc2android  # noqa: E402
import render_evidence  # noqa: E402


# 16x16 baseline JPEG gradient (generated locally, no game data) for the DC-only decoder.
TINY_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQAASABIAAD/4QBMRXhpZgAATU0AKgAAAAgAAYdpAAQAAAABAAAAGgAAAAAAA6ABAAMAAAAB"
    "AAEAAKACAAQAAAABAAAAEKADAAQAAAABAAAAEAAAAAD/7QA4UGhvdG9zaG9wIDMuMAA4QklNBAQAAAAAAAA4QklN"
    "BCUAAAAAABDUHYzZjwCyBOmACZjs+EJ+/8AAEQgAEAAQAwEiAAIRAQMRAf/EAB8AAAEFAQEBAQEBAAAAAAAAAAAB"
    "AgMEBQYHCAkKC//EALUQAAIBAwMCBAMFBQQEAAABfQECAwAEEQUSITFBBhNRYQcicRQygZGhCCNCscEVUtHwJDNi"
    "coIJChYXGBkaJSYnKCkqNDU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6g4SFhoeIiYqSk5SV"
    "lpeYmZqio6Slpqeoqaqys7S1tre4ubrCw8TFxsfIycrS09TV1tfY2drh4uPk5ebn6Onq8fLz9PX29/j5+v/EAB8B"
    "AAMBAQEBAQEBAQEAAAAAAAABAgMEBQYHCAkKC//EALURAAIBAgQEAwQHBQQEAAECdwABAgMRBAUhMQYSQVEHYXET"
    "IjKBCBRCkaGxwQkjM1LwFWJy0QoWJDThJfEXGBkaJicoKSo1Njc4OTpDREVGR0hJSlNUVVZXWFlaY2RlZmdoaWpz"
    "dHV2d3h5eoKDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uLj5OXm"
    "5+jp6vLz9PX29/j5+v/bAEMAAgICAgICAwICAwUDAwMFBgUFBQUGCAYGBgYGCAoICAgICAgKCgoKCgoKCgwMDAwM"
    "DA4ODg4ODw8PDw8PDw8PD//bAEMBAgICBAQEBwQEBxALCQsQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQ"
    "EBAQEBAQEBAQEBAQEBAQEBAQEP/dAAQAAf/aAAwDAQACEQMRAD8A+APCnwq+5+5/Svpnwn8Kfufuf0r6T8J/Cr7n7n9"
    "K+mvCnwp+5+59O1ehxj4wb++L6Nvj1/D/AHnY/9k="
)

# 16x16 progressive (SOF2) JPEG fixture for the DC-only decoder.
PROGRESSIVE_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAMCAgMCAgMDAwMEAwMEBQgFBQQEBQoHBwYIDAoMDAsKCwsNDhIQDQ4RDgsLEBYQERMU"
    "FRUVDA8XGBYUGBIUFRT/2wBDAQMEBAUEBQkFBQkUDQsNFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQU"
    "FBQUFBQUFBT/wgARCAAQABADAREAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAABgf/xAAYAQACAwAAAAAAAAAAAAAAAAAFBwMG"
    "CP/aAAwDAQACEAMQAAABlNqgZA2qyB5iZgmt/8QAFxAAAwEAAAAAAAAAAAAAAAAAAAQFE//aAAgBAQABBQJSVgKSsBSVgKysD//E"
    "ABgRAAIDAAAAAAAAAAAAAAAAAAAEBRET/9oACAEDAQE/AY1/WiNf1ojX9aI1/Wj/xAAdEQABAgcAAAAAAAAAAAAAAAARAAMEEhZR"
    "YoGR/9oACAECAQE/AXoyns59Adunoyns59Adunoyns59Adunoyns59Aduv/EABYQAQEBAAAAAAAAAAAAAAAAABEAMf/aAAgBAQAG"
    "PwLFsWxbFv/EABYQAAMAAAAAAAAAAAAAAAAAAAAhwf/aAAgBAQABPyFOYRmE5heY/9oADAMBAAIAAwAAABBUr//EABgRAAIDAAAA"
    "AAAAAAAAAAAAAAARMUGB/9oACAEDAQE/ELJLZLJLZLJLZLJLZP/EABoRAAIDAQEAAAAAAAAAAAAAABEhQWFx8AD/2gAIAQIBAT8Q"
    "YfducgSUw+7c5Akph925yBJ8w+7c5Akr/8QAGRAAAQUAAAAAAAAAAAAAAAAAABEhUZHB/9oACAEBAAE/EMFsS5MVsS5MFsS5MlsS"
    "5P/Z"
)


def write_png(path, width, height, rows):
    def chunk(tag, payload):
        body = tag + payload
        return (struct.pack(">I", len(payload)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 6))
        + chunk(b"IEND", b""))


def pattern_rows(width, height):
    rows = []
    for y in range(height):
        row = bytearray()
        for x in range(width):
            row.extend(((x * 255) // max(1, width - 1),
                        (y * 255) // max(1, height - 1),
                        40 + (((x // 4) + (y // 4)) % 2) * 180))
        rows.append(row)
    return rows


def frame_rows(width, height, asset_rows=None, text=False, noise_seed=None):
    rows = [bytearray(width * 3) for _ in range(height)]
    if asset_rows is not None:
        aw = len(asset_rows[0]) // 3
        ah = len(asset_rows)
        x0, y0, x1, y1 = render_evidence.fit_region((width, height), (aw, ah))
        for y in range(y0, y1):
            ay = min(ah - 1, (y - y0) * ah // (y1 - y0))
            for x in range(x0, x1):
                ax = min(aw - 1, (x - x0) * aw // (x1 - x0))
                off = ax * 3
                rows[y][x * 3:x * 3 + 3] = asset_rows[ay][off:off + 3]
    if text:
        shades = (235, 205, 175, 145)
        for line in range(4):
            y = height // 4 + line * 16
            for x in range(width // 3, width // 3 + width // 3, 2):
                for dy in range(2):
                    if 0 <= y + dy < height:
                        shade = shades[(line + dy) % len(shades)]
                        o = x * 3
                        rows[y + dy][o:o + 3] = bytes((shade, shade, shade))
    if noise_seed is not None:
        state = noise_seed & 0xFFFFFFFF
        for y in range(height):
            for x in range(width):
                state = (1103515245 * state + 12345) & 0xFFFFFFFF
                r = (state >> 16) & 255
                state = (1103515245 * state + 12345) & 0xFFFFFFFF
                g = (state >> 16) & 255
                state = (1103515245 * state + 12345) & 0xFFFFFFFF
                b = (state >> 16) & 255
                o = x * 3
                rows[y][o:o + 3] = bytes((r, g, b))
    return rows


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build_srts(pool_records):
    """Build a minimal SRTS v10 image for `{(set, slot): [(name, id, flag, parts)]}`."""
    header = bytearray(0x90)
    header[0:4] = b"SRTS"
    struct.pack_into("<I", header, 4, 10)
    body = bytearray()
    base = 0x90
    empty_offset = base
    body.extend(b"\x00\x00\x00\x00")
    pointers = {}
    for key, records in pool_records.items():
        table_offset = base + len(body)
        pointers[key] = table_offset
        count = len(records)
        relative = 4 + 4 * count
        blobs = []
        relatives = []
        for name, record_id, flag, parts in records:
            name_bytes = name.encode("utf-16le")
            blob = bytearray()
            blob.extend(struct.pack("<I", len(name_bytes)))
            blob.extend(name_bytes)
            blob.extend(struct.pack("<IIH2x", record_id, flag, len(parts)))
            for part in parts:
                blob.extend(struct.pack("<I", len(part)))
            for part in parts:
                blob.extend(part)
            relatives.append(relative)
            relative += len(blob)
            blobs.append(bytes(blob))
        body.extend(struct.pack("<I", count))
        for rel in relatives:
            body.extend(struct.pack("<I", rel))
        for blob in blobs:
            body.extend(blob)
    total = base + len(body)
    struct.pack_into("<I", header, 8, total)
    for set_name, header_base, slots in (("A", 0x0C, 16), ("B", 0x4C, 2), ("C", 0x54, 15)):
        for slot in range(slots):
            struct.pack_into("<I", header, header_base + 4 * slot,
                             pointers.get((set_name, slot), empty_offset))
    return bytes(header) + bytes(body)


def write_frames_manifest_raw(path, engine, artifact_sha, rows, meta_sha=True):
    lines = [f"# engine={engine}"]
    if meta_sha:
        lines.append(f"# artifact_sha={artifact_sha}")
    lines.append("engine\tstep\tframe\tsha256\tasset\tscore\tverdict")
    lines.extend("\t".join(str(col) for col in row) for row in rows)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_sdts(groups, store_run=None):
    """Build a minimal SDTS v1 fixture (`data.dts`).

    `groups` maps group index 0..33 to `[(name, payload_len)]`; `store_run`
    maps store index to `[(name, data_len)]` and is placed at the trailing
    35th table entry (the real retail container points there too).
    """
    data_base = 0xA8
    header = bytearray(0x120)
    header[0:4] = b"SDTS"
    struct.pack_into("<I", header, 4, 1)
    struct.pack_into("<I", header, 8, 0x524)
    name = "genndai32W".encode("utf-16le")
    struct.pack_into("<I", header, 0xF0, len(name))
    header[0xF4:0xF4 + len(name)] = name
    struct.pack_into("<I", header, 0xA8, 17)
    body = bytearray()

    def absolute():
        return header_size + len(body)

    header_size = 0x120
    group_starts = []
    for index in range(34):
        group_starts.append(absolute())
        records = groups.get(index, [])
        count = len(records)
        blobs = []
        for ordinal, (record_name, payload_len) in enumerate(records):
            encoded = (record_name + "\x00").encode("utf-16le")
            blob = bytearray()
            blob.extend(struct.pack("<I", len(encoded)))
            blob.extend(encoded)
            blob.extend(struct.pack("<III", ordinal, 0, 1))
            blob.extend(struct.pack("<I", int(payload_len)))
            blob.extend(b"x" * int(payload_len))
            blobs.append(bytes(blob))
        table_end = 4 + 4 * count
        relatives = []
        offset = table_end
        for blob in blobs:
            relatives.append(offset)
            offset += len(blob)
        body.extend(struct.pack("<I", count))
        for relative in relatives:
            body.extend(struct.pack("<I", relative))
        for blob in blobs:
            body.extend(blob)
    trailing_start = absolute()
    stores = store_run if store_run is not None else {
        0: [("base\\base-top.js", 8)]}
    for store_index in sorted(stores):
        records = stores[store_index]
        body.extend(struct.pack("<I", len(records)))
        for record_name, data_len in records:
            encoded = (record_name + "\x00").encode("utf-16le")
            body.extend(struct.pack("<I", len(encoded)))
            body.extend(encoded)
            body.extend(struct.pack("<I", int(data_len)))
            body.extend(b"y" * int(data_len))
    payload_end = header_size + len(body)
    struct.pack_into("<I", header, 0x14, payload_end - data_base)
    for index, start in enumerate(group_starts):
        struct.pack_into("<I", header, 0x1C + 4 * index, start - data_base)
    struct.pack_into("<I", header, 0x1C + 4 * 34, trailing_start - data_base)
    return bytes(header) + bytes(body)


def _build_aoi_iph(width, height, rgb_rows):
    header = bytearray(0x58)
    header[0:8] = b"RIFF\x38\x00\x00\x00"
    header[8:12] = b"IPH\x00"
    header[0x38:0x3C] = b"bmp "
    struct.pack_into("<HH", header, 0x40, width, height)
    struct.pack_into("<HH", header, 0x50, 16, 0)
    words = bytearray()
    for row in rgb_rows:
        for x in range(width):
            r, g, b = row[x * 3], row[x * 3 + 1], row[x * 3 + 2]
            val = ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)
            words.extend(struct.pack("<H", val))
    return bytes(header) + bytes(words)


def _build_aoi_vfs(entries):
    stride = 32
    header = b"VF" + struct.pack("<HHH", 0x101, len(entries), stride) + b"\x00" * 8
    data_offset = 16 + len(entries) * stride
    table = bytearray()
    data = bytearray()
    for name, payload in entries:
        encoded = name.encode("cp932")
        entry = bytearray(stride)
        entry[:len(encoded)] = encoded[:19]
        struct.pack_into("<II", entry, 19, data_offset + len(data), len(payload))
        table.extend(entry)
        data.extend(payload)
    return header + bytes(table) + bytes(data)


def _build_pasture_tad(png_list):
    prefix = f"{len(png_list)} q" + "".join(f"{len(item)} q" for item in png_list)
    return prefix.encode("ascii") + b"".join(png_list)


def _build_artemis_pf8(entries):
    count = len(entries)
    encoded_names = [name.encode("ascii") for name, _ in entries]
    dir_bytes = 4 + sum(4 + len(raw) + 12 for raw in encoded_names)
    aux_bytes = (count + 1) * 8 + 8
    index_size = dir_bytes + aux_bytes
    data_start = 7 + index_size
    index = bytearray(struct.pack("<I", count))
    cursor = data_start
    for raw_name, (_, payload) in zip(encoded_names, entries):
        index.extend(struct.pack("<I", len(raw_name)))
        index.extend(raw_name)
        index.extend(struct.pack("<III", 0, cursor, len(payload)))
        cursor += len(payload)
    index.extend(b"\x00" * aux_bytes)
    pad = hashlib.sha1(bytes(index)).digest()
    body = bytearray()
    for _, payload in entries:
        key = (pad * (len(payload) // len(pad) + 1))[:len(payload)]
        xored = (int.from_bytes(payload, "big") ^ int.from_bytes(key, "big")).to_bytes(
            len(payload), "big") if payload else b""
        body.extend(xored)
    return b"pf8" + struct.pack("<I", index_size) + bytes(index) + bytes(body)


def _build_bishop_bsg(width, height, rgb_rows):
    planes = [[], [], [], []]
    for y in range(height - 1, -1, -1):
        row = rgb_rows[y]
        for x in range(width):
            r, g, b = row[x * 3], row[x * 3 + 1], row[x * 3 + 2]
            planes[0].append(b)
            planes[1].append(g)
            planes[2].append(r)
            planes[3].append(255)
    rle = bytearray()
    for channel in planes:
        chunk = bytearray()
        pos = 0
        while pos < len(channel):
            run = min(128, len(channel) - pos)
            chunk.append(run - 1)
            chunk.extend(channel[pos:pos + run])
            pos += run
        rle.extend(struct.pack("<i", len(chunk)))
        rle.extend(chunk)
    header = bytearray(0x40)
    header[0:13] = b"BSS-Graphics\x00"
    struct.pack_into("<i", header, 0x12, width * height * 4)
    struct.pack_into("<HH", header, 0x16, width, height)
    header[0x30] = 0
    header[0x31] = 1
    struct.pack_into("<ii", header, 0x32, 0x40, len(rle))
    return bytes(header) + bytes(rle)


def _build_bishop_bsa(entries):
    records = []
    data = bytearray()
    data_base = 16
    for rel_path, payload in entries:
        parts = rel_path.split("/")
        for folder in parts[:-1]:
            records.append((f">{folder}".encode("cp932"), 0, 0))
        offset = data_base + len(data)
        data.extend(payload)
        records.append((parts[-1].encode("cp932"), offset, len(payload)))
        for _ in parts[:-1]:
            records.append((b"<", 0, 0))
    index_offset = data_base + len(data)
    block = bytearray()
    names = bytearray()
    for raw_name, offset, size in records:
        name_off = len(names)
        names.extend(raw_name + b"\x00")
        block.extend(struct.pack("<iII", name_off, offset, size))
    header = bytearray(16)
    header[0:6] = b"BSArc\x00"
    struct.pack_into("<hhI", header, 8, 3, len(records), index_offset)
    return bytes(header) + bytes(data) + bytes(block) + bytes(names)


def _build_willplus_pnap(width, height, png_list):
    header = b"PNAP" + struct.pack("<IIII", 0, width, height, len(png_list))
    table = bytearray()
    for item in png_list:
        rec = bytearray(40)
        struct.pack_into("<iiII", rec, 8, 0, 0, width, height)
        struct.pack_into("<I", rec, 36, len(item))
        table.extend(rec)
    return header + bytes(table) + b"".join(png_list)


def _build_willplus_arc(entries):
    table = bytearray()
    data = bytearray()
    for name, payload in entries:
        table.extend(struct.pack("<II", len(payload), len(data)))
        table.extend(name.encode("utf-16-le") + b"\x00\x00")
        data.extend(payload)
    return struct.pack("<II", len(entries), len(table)) + bytes(table) + bytes(data)


def _qlie_padw(left, right):
    result = 0
    for index in range(4):
        lane = ((left >> (index * 16)) & 0xFFFF) + ((right >> (index * 16)) & 0xFFFF)
        result |= (lane & 0xFFFF) << (index * 16)
    return result


def _qlie_seed(key_table):
    key = 0
    result = 0
    for offset in range(0, len(key_table) - 7, 8):
        key = _qlie_padw(key, 0x0307030703070307)
        block = struct.unpack_from("<Q", key_table, offset)[0]
        result = _qlie_padw(result, block ^ key)
    result ^= result >> 32
    return result & 0x0FFFFFFF


def _qlie_encode_name(name, seed):
    raw = name.encode("cp932")
    marker = ((seed ^ 0x3E) + len(raw)) & 0xFF
    encoded = bytearray()
    for index, value in enumerate(raw):
        position = (index + 1) & 0xFF
        encoded.append(value ^ (((position ^ marker) + position) & 0xFF))
    return bytes(encoded)


def _build_qlie_pack(entries):
    payloads = bytearray()
    table = bytearray()
    key_table = bytes(1024)
    seed = _qlie_seed(key_table[:256])
    for name, payload in entries:
        offset = len(payloads)
        payloads.extend(payload)
        encoded = _qlie_encode_name(name, seed)
        table.extend(struct.pack("<H", len(encoded)))
        table.extend(encoded)
        table.extend(struct.pack("<QIIIII", offset, len(payload), len(payload), 0, 0, 0))
    table.extend(b"HashVer1.3\x00" + b"\x00" * 17)
    table.extend(struct.pack("<I", 0))
    table.extend(b"\x00" * 36)
    table.extend(key_table)
    table_offset = len(payloads)
    tail = (b"FilePackVer3.0\x00\x00" + struct.pack("<I", len(entries))
            + struct.pack("<Q", table_offset))
    return bytes(payloads) + bytes(table) + tail


def _build_qlie_abmp(image_name, png_bytes):
    header = b"abmp12" + b"\x00" * 10
    section = b"abimage10" + b"\x00" * 7
    name = image_name.encode("cp932")
    record = (b"abimgdat13" + b"\x00" * 6 + struct.pack("<H", len(name)) + name
              + struct.pack("<H", 0) + bytes([3]) + b"\x00" * 12
              + struct.pack("<I", len(png_bytes)) + png_bytes)
    return header + section + bytes([1]) + record


def _build_krkr_xp3(entries, version=2, compress_index=True):
    header_size = 23 + (17 if version == 2 else 0)
    payloads = bytearray()
    table = bytearray()
    for name, payload in entries:
        offset = header_size + len(payloads)
        payloads.extend(payload)
        encoded = name.encode("utf-16-le")
        info = (struct.pack("<IQQ", 0, len(payload), len(payload))
                + struct.pack("<H", len(name)) + encoded)
        segm = struct.pack("<IQQQ", 0, offset, len(payload), len(payload))
        adler = struct.pack("<I", zlib.crc32(encoded) & 0xFFFFFFFF)
        body = bytearray()
        for tag, chunk in ((b"info", info), (b"segm", segm), (b"adlr", adler)):
            body.extend(tag)
            body.extend(struct.pack("<Q", len(chunk)))
            body.extend(chunk)
        table.extend(b"File")
        table.extend(struct.pack("<Q", len(body)))
        table.extend(body)
    table_offset = header_size + len(payloads)
    if compress_index:
        packed = zlib.compress(bytes(table))
        index = bytes([0x01]) + struct.pack("<QQ", len(packed), len(table)) + packed
    else:
        index = bytes([0x00]) + struct.pack("<Q", len(table)) + bytes(table)
    header = (b"XP3\r\n \n\x1a\x8bg\x01"
              + struct.pack("<Q", 23 if version == 2 else table_offset)
              + struct.pack("<I", 1 if version == 2 else 0))
    if version == 2:
        prefix = header + b"\x00" * 9 + struct.pack("<Q", table_offset) + bytes(payloads)
    else:
        prefix = header + bytes(payloads)
    return prefix + bytes(index)


def _tree_digest(root):
    snap = []
    for path in sorted(Path(root).rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            snap.append((path.relative_to(root).as_posix(), len(raw),
                         hashlib.sha256(raw).hexdigest()))
    return snap


class TestRenderEvidenceGate(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp(prefix="p2a-render-gate-"))
        self.addCleanup(shutil.rmtree, self.work, True)
        self.asset_rows = pattern_rows(64, 48)
        self.asset_path = self.work / "titleback.png"
        write_png(self.asset_path, 64, 48, self.asset_rows)
        self.asset_bytes = self.asset_path.read_bytes()
        self.expected = {
            "engine": "srpgstudio",
            "status": "available",
            "assets": {
                "title-background": {
                    "step": "title",
                    "name": "风景",
                    "kind": "png",
                    "size": (64, 48),
                    "bytes": self.asset_bytes,
                    "required": True,
                }
            },
        }

    def _frame(self, name, asset_rows=None, text=False, noise_seed=None, size=(480, 216)):
        path = self.work / name
        write_png(path, size[0], size[1],
                  frame_rows(size[0], size[1], asset_rows=asset_rows, text=text,
                             noise_seed=noise_seed))
        return path

    def test_srpg_title_requires_scene_background_asset(self):
        black_text = self._frame("black-text.png", text=True)
        with_asset = self._frame("with-asset.png", asset_rows=self.asset_rows, text=True)
        noise = self._frame("noise.png", noise_seed=7)

        stats = render_evidence.frame_stats(black_text)
        self.assertTrue(stats["near_black"], stats)
        verdict, score, detail = render_evidence.evaluate_frame(
            "srpgstudio", "title", black_text, self.expected)
        self.assertEqual("failed", verdict, detail)
        self.assertLess(score, 0.45)

        verdict, score, detail = render_evidence.evaluate_frame(
            "srpgstudio", "title", with_asset, self.expected)
        self.assertEqual("passed", verdict, detail)
        self.assertGreaterEqual(score, 0.45)

        verdict, _score, detail = render_evidence.evaluate_frame(
            "srpgstudio", "title", noise, self.expected)
        self.assertEqual("failed", verdict, detail)

        matched = render_evidence.match_asset(with_asset, self.asset_bytes)
        self.assertTrue(matched["passed"], matched["detail"])
        self.assertGreater(matched["score"], 0.9)
        matched_black = render_evidence.match_asset(black_text, self.asset_bytes)
        self.assertFalse(matched_black["passed"], matched_black["detail"])
        self.assertLess(matched_black["score"], 0.2)

        # Missing srpg title expectation fails by name instead of silently passing.
        verdict, _score, detail = render_evidence.evaluate_frame(
            "srpgstudio", "title", with_asset, {"engine": "srpgstudio",
                                                 "status": "unavailable",
                                                 "assets": {}})
        self.assertEqual("failed", verdict)
        self.assertIn("title-background", detail)

        # The legacy rendered() criterion would have passed the black+text frame.
        from tests.test_engine_onboarding import frames
        from tests.test_delivery_path import rendered

        image = frames.read_png(str(black_text))
        _mean, _colours, _lit, legacy_drawn = rendered(image)
        self.assertTrue(legacy_drawn,
                        "旧 rendered() 会把黑底+四行文字帧当作已绘制（本门禁即堵此漏洞）")

    def test_near_black_frames_never_pass_visual_plane(self):
        black = self._frame("pure-black.png", size=(64, 64))
        text = self._frame("text-only.png", text=True)
        solid = self.work / "solid.png"
        write_png(solid, 16, 16, [bytearray(b"\x50\x50\x50" * 16) for _ in range(16)])
        for path in (black, text, solid):
            stats = render_evidence.frame_stats(path)
            self.assertFalse(stats["visible"], f"{path.name}: {stats}")
            verdict, _score, _detail = render_evidence.evaluate_frame(
                "aoi", "title", path,
                {"engine": "aoi", "status": "unavailable", "assets": {}})
            self.assertEqual("failed", verdict, f"{path.name} 不得通过视觉平面")
        self.assertTrue(render_evidence.frame_stats(black)["near_black"])
        self.assertTrue(render_evidence.frame_stats(text)["near_black"])
        self.assertFalse(render_evidence.frame_stats(text)["near_uniform"],
                         "仅文字帧有多档灰度仍必须靠 near_black 判红")
        self.assertTrue(render_evidence.frame_stats(solid)["near_uniform"])

        # A hand-written manifest claiming passed on a near-black frame is rejected.
        title = self.work / "title-black.png"
        write_png(title, 16, 16, [bytearray(16 * 3) for _ in range(16)])
        play = self._frame("play-visible.png")
        manifest = self.work / "delivery-frames-srpgstudio.tsv"
        write_frames_manifest_raw(manifest, "srpgstudio", "a" * 64, [
            ["srpgstudio", "title", title.name, sha256(title),
             "title-background", "0.9000", "passed"],
            ["srpgstudio", "play-scene", play.name, sha256(play),
             "visible", "0.8000", "passed"],
        ])
        errs = render_evidence.verify_frames_manifest(manifest, "srpgstudio",
                                                      artifact_sha="a" * 64)
        self.assertTrue(any("near-black-or-uniform" in err for err in errs), errs)

        # Repeated title/play frame (same sha) is rejected.
        same_play = self.work / "play-same.png"
        shutil.copyfile(self.asset_path, same_play)
        write_frames_manifest_raw(manifest, "srpgstudio", "a" * 64, [
            ["srpgstudio", "title", same_play.name, sha256(same_play),
             "title-background", "0.9000", "passed"],
            ["srpgstudio", "play-scene", same_play.name, sha256(same_play),
             "visible", "0.8000", "passed"],
        ])
        errs = render_evidence.verify_frames_manifest(manifest, "srpgstudio",
                                                      artifact_sha="a" * 64)
        self.assertTrue(any("duplicate-of-title" in err for err in errs), errs)

    def _passing_resources(self, engine="srpgstudio", artifact_sha="a" * 64):
        inventory_source = "derived" if engine == "srpgstudio" else "unavailable"
        rows = []
        for kind in ("image", "audio", "font"):
            rows.append({
                "engine": engine, "state": "category", "kind": kind, "name": "-",
                "expected": 1, "observed": 1, "substitution": 0,
                "verdict": "passed", "detail": f"{kind} fixture"})
            rows.append({
                "engine": engine, "state": "resource", "kind": kind,
                "name": f"{kind}:fixture", "expected": "ok", "observed": "ok",
                "substitution": "none", "verdict": "passed",
                "detail": "fixture"})
        rows.append({
            "engine": engine, "state": "category", "kind": "video", "name": "-",
            "expected": 0, "observed": 0, "substitution": 0,
            "verdict": "passed", "detail": "video_count=0;no video resources"})
        return render_evidence.write_resources_manifest(
            self.work / f"delivery-resources-{engine}.tsv", rows,
            engine=engine, artifact_sha=artifact_sha,
            inventory_source=inventory_source)

    def _passing_frames(self, engine="srpgstudio", artifact_sha="a" * 64):
        title = self.work / f"{engine}-title.png"
        write_png(title, 64, 48, self.asset_rows)
        play = self._frame(f"{engine}-play-after.png", asset_rows=self.asset_rows)
        asset = "title-background" if engine == "srpgstudio" else "visible"
        manifest = self.work / f"delivery-frames-{engine}.tsv"
        render_evidence.write_frames_manifest(manifest, [
            {"engine": engine, "step": "title", "frame": title.name,
             "sha256": sha256(title), "asset": asset, "score": 0.9,
             "verdict": "passed"},
            {"engine": engine, "step": "play-scene", "frame": play.name,
             "sha256": sha256(play), "asset": "visible", "score": 0.8,
             "verdict": "passed"},
        ], engine=engine, artifact_sha=artifact_sha)
        self._passing_resources(engine, artifact_sha)
        return manifest, title, play

    def _runtime_table(self, engine="srpgstudio", artifact_sha="a" * 64):
        table = self.work / "runtime-evidence.tsv"
        table.write_text(
            "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes\n"
            f"{engine}\t{'1' * 64}\t{artifact_sha}\t{artifact_sha}\tnon-silent\t0\tpass\tfixture\n",
            encoding="utf-8")
        return table

    def test_frame_evidence_must_be_harness_bound_to_artifact_sha(self):
        sha = "a" * 64
        table = self._runtime_table("srpgstudio", sha)
        manifest, title, _play = self._passing_frames("srpgstudio", sha)
        self.assertEqual(
            render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio"), [])

        errs = render_evidence.verify_frames_manifest(manifest, "srpgstudio",
                                                      artifact_sha="b" * 64)
        self.assertTrue(any("frame-evidence-sha-mismatch:srpgstudio" in err for err in errs),
                        errs)

        # Manifest meta bound to a different artifact sha.
        self._passing_frames("srpgstudio", "b" * 64)
        errs = render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio")
        self.assertTrue(any("frame-evidence-sha-mismatch:srpgstudio" in err for err in errs),
                        errs)

        # Missing manifest → missing-frame-evidence (restore the a-sha resource manifest).
        manifest.unlink()
        self._passing_resources("srpgstudio", sha)
        self.assertEqual(render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio"),
                         ["missing-frame-evidence:srpgstudio"])

        # Empty manifest → explicit blocker.
        manifest.write_text("", encoding="utf-8")
        errs = render_evidence.verify_frames_manifest(manifest, "srpgstudio",
                                                      artifact_sha=sha)
        self.assertTrue(any("frame-evidence-empty:srpgstudio" in err for err in errs), errs)

        # Row without a real frame sha (self-report) → blocker.
        manifest, title, play = self._passing_frames("srpgstudio", sha)
        write_frames_manifest_raw(manifest, "srpgstudio", sha, [
            ["srpgstudio", "title", title.name, "-", "title-background",
             "0.9000", "passed"],
            ["srpgstudio", "play-scene", play.name, sha256(play),
             "visible", "0.8000", "passed"],
        ])
        errs = render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio")
        self.assertTrue(any("frame-evidence-missing-sha:srpgstudio:title" in err
                            for err in errs), errs)

        # Frame file missing / sha tampered → blockers.
        manifest, title, _play = self._passing_frames("srpgstudio", sha)
        title.unlink()
        errs = render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio")
        self.assertTrue(any("frame-file-missing:srpgstudio:title" in err for err in errs),
                        errs)
        manifest, title, _play = self._passing_frames("srpgstudio", sha)
        write_png(title, 66, 48, pattern_rows(66, 48))
        errs = render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio")
        self.assertTrue(any("frame-file-sha-mismatch:srpgstudio:title" in err
                            for err in errs), errs)

        # Other engines need a non-empty visible title marker (no title-background).
        table = self._runtime_table("aoi", sha)
        self._passing_frames("aoi", sha)
        self.assertEqual(render_evidence.evaluate_frame_evidence_bound(table, "aoi"), [])

    def test_gate_rejects_self_reported_runtime_evidence_without_frames(self):
        sha = "a" * 64
        table = self._runtime_table("srpgstudio", sha)
        # Only the hand-written 6-column runtime-evidence row (old paper pass): no frames.
        self.assertEqual(
            sorted(render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio")),
            ["missing-frame-evidence:srpgstudio",
             "missing-resource-evidence:srpgstudio"])

        # Manifest without artifact_sha meta or frame sha is still blocked.
        title = self.work / "srpgstudio-title.png"
        write_png(title, 64, 48, self.asset_rows)
        manifest = self.work / "delivery-frames-srpgstudio.tsv"
        write_frames_manifest_raw(manifest, "srpgstudio", sha, [
            ["srpgstudio", "title", title.name, sha256(title),
             "title-background", "0.9000", "passed"],
            ["srpgstudio", "play-scene", title.name, sha256(title),
             "visible", "0.8000", "passed"],
        ], meta_sha=False)
        errs = render_evidence.evaluate_frame_evidence_bound(table, "srpgstudio")
        self.assertTrue(any("frame-evidence-missing-sha:srpgstudio" in err
                            for err in errs), errs)

        # write_frames_manifest refuses rows without a real 64-hex frame sha.
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.write_frames_manifest(
                self.work / "bad.tsv",
                [{"engine": "srpgstudio", "step": "title", "frame": title.name,
                  "sha256": "-", "asset": "title-background", "score": 0.9,
                  "verdict": "passed"}],
                engine="srpgstudio", artifact_sha=sha)

    def test_srts_parser_matches_known_layout(self):
        tiny_png = self.asset_bytes
        cursor_png = tiny_png
        feather_png = tiny_png
        blob = build_srts({
            ("A", 0): [("室外", 0, 0, [tiny_png])],
            ("A", 11): [("风景", 0, 0, [tiny_png])],
            ("C", 10): [("手型光标", 0, 0, [cursor_png]),
                        ("羽毛光标", 1, 0, [feather_png])],
        })
        parsed = render_evidence.srts_records(blob)
        self.assertEqual(len(parsed["pools"]), 33)
        self.assertEqual(parsed["logical_size"], len(blob))
        a0 = render_evidence.srts_slot_records(parsed, "A", 0)
        self.assertEqual([rec["name"] for rec in a0], ["室外"])
        a11 = render_evidence.srts_slot_records(parsed, "A", 11)
        self.assertEqual(a11[0]["name"], "风景")
        self.assertEqual(a11[0]["id"], 0)
        self.assertEqual(a11[0]["parts"][0]["kind"], "png")
        payload = render_evidence.srts_payload(blob, a11[0]["parts"][0])
        self.assertEqual(payload, tiny_png)
        c10 = render_evidence.srts_slot_records(parsed, "C", 10)
        self.assertEqual([rec["name"] for rec in c10], ["手型光标", "羽毛光标"])
        self.assertEqual(render_evidence.srts_slot_records(parsed, "B", 0), [])

        bad_magic = bytearray(blob)
        bad_magic[0:4] = b"NOPE"
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.srts_records(bytes(bad_magic))
        bad_version = bytearray(blob)
        struct.pack_into("<I", bad_version, 4, 9)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.srts_records(bytes(bad_version))
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.srts_records(blob[:0x40])

        # srpgstudio_expected_assets derives title-background from the same layout.
        game = self.work / "srpg-game"
        game.mkdir()
        (game / "runtime.rts").write_bytes(blob)
        expected = render_evidence.expected_assets("srpgstudio", game)
        self.assertEqual(expected["status"], "available")
        title = expected["assets"]["title-background"]
        self.assertEqual(title["name"], "风景")
        self.assertEqual(title["size"], (64, 48))
        self.assertEqual(title["kind"], "png")
        self.assertEqual(title["bytes"], tiny_png)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.expected_assets("srpgstudio", self.work / "missing-game")

        # Baseline JPEG DC thumbnail decoder on a standalone 16x16 gradient fixture.
        jpeg = base64.b64decode(TINY_JPEG_B64)
        width, height, thumb_w, thumb_h, rgb = render_evidence.decode_jpeg_dc(jpeg)
        self.assertEqual((width, height), (16, 16))
        self.assertEqual((thumb_w, thumb_h), (2, 2))
        self.assertEqual(len(rgb), 12)
        luma = [rgb[i] + rgb[i + 1] + rgb[i + 2] for i in range(0, 12, 3)]
        self.assertLess(luma[0], luma[3], "gradient thumbnail increases to the right")
        self.assertLess(luma[0], luma[2], "gradient thumbnail increases downward")
        decoded = render_evidence.decode_image(jpeg)
        self.assertEqual(decoded["kind"], "jpeg")
        self.assertEqual(decoded["size"], (16, 16))

    def _resource_expected(self):
        expected = {
            "engine": "aoi",
            "status": "available",
            "inventory_source": "manifest",
            "resources": [
                {"kind": "image", "name": "img:title", "format": "jpeg",
                 "allowed_substitutions": ["format", "asset"], "required": True},
                {"kind": "image", "name": "img:menu", "format": "png",
                 "allowed_substitutions": ["format", "asset"], "required": True},
                {"kind": "audio", "name": "aud:se", "format": "mp3",
                 "allowed_substitutions": ["format", "asset"], "required": True},
                {"kind": "font", "name": "font:main", "format": "sdts-font",
                 "allowed_substitutions": ["asset"], "required": True},
            ],
            "inventory": {
                "image": {"count": 2, "names": ["img:title", "img:menu"]},
                "audio": {"count": 1, "names": ["aud:se"]},
                "video": {"count": 0, "names": []},
                "font": {"count": 1, "names": ["font:main"]},
                "text": {"count": 0, "names": []},
            },
        }
        return expected

    def _resource_observed(self):
        return [
            {"kind": "image", "name": "img:title", "format": "jpeg",
             "verdict": "passed"},
            {"kind": "image", "name": "img:menu", "format": "png",
             "verdict": "passed"},
            {"kind": "audio", "name": "aud:se", "format": "mp3",
             "verdict": "passed"},
            {"kind": "font", "name": "font:main", "format": "sdts-font",
             "verdict": "passed"},
        ]

    def _resource_manifest_rows(self, expected, observations=None,
                                substitutions=()):
        """Build manifest rows for `_resource_expected()` with optional edits."""
        obs_map = {(item["kind"], item["name"]): item
                   for item in (observations or self._resource_observed())}
        sub_by_key = {(item["kind"], item["name"]): item
                      for item in substitutions}
        resource_rows = []
        counts = {kind: 0 for kind in render_evidence.RESOURCE_KINDS}
        sub_counts = {kind: 0 for kind in render_evidence.RESOURCE_KINDS}
        for spec in expected["resources"]:
            kind = spec["kind"]
            name = spec["name"]
            sub = sub_by_key.get((kind, name))
            observed = obs_map.get((kind, name))
            fmt = spec.get("format", "resource")
            if sub and sub["type"] == "asset":
                observed_name = sub["observed_name"]
                observed = obs_map.get((kind, observed_name), observed)
                text = f"asset:{sub['from']}->{sub['to']}"
                observed_col = observed_name
                sub_counts[kind] += 1
            elif sub and sub["type"] == "format":
                text = f"format:{sub['from']}->{sub['to']}"
                observed_col = sub.get("observed_format", observed.get("format", fmt)
                                       if observed else fmt)
                sub_counts[kind] += 1
            else:
                text = "none"
                observed_col = observed.get("format", fmt) if observed else fmt
            verdict = observed.get("verdict", "passed") if observed else "failed"
            detail = observed.get("detail", "checks=decoded;visible;non_silent;missing_glyphs=0") \
                if observed else "anomaly=missing"
            if observed and observed.get("anomaly"):
                detail += f";anomaly={observed['anomaly']}"
            resource_rows.append({
                "engine": expected["engine"], "state": "resource",
                "kind": kind, "name": name, "expected": fmt,
                "observed": observed_col, "substitution": text,
                "verdict": verdict, "detail": detail})
            counts[kind] += 1
        rows = []
        for kind in ("image", "audio", "video", "font"):
            rows.append({
                "engine": expected["engine"], "state": "category",
                "kind": kind, "name": "-",
                "expected": counts[kind], "observed": counts[kind],
                "substitution": sub_counts[kind],
                "verdict": "passed", "detail": f"{kind} inventory"})
        rows.extend(resource_rows)
        return rows

    def test_resource_manifest_completeness_rejects_extra_and_missing(self):
        expected = self._resource_expected()
        observed = self._resource_observed()
        self.assertEqual(render_evidence.verify_resource_set(expected, observed), [])

        missing = [item for item in observed if item["name"] != "img:menu"]
        errs = render_evidence.verify_resource_set(expected, missing)
        self.assertIn("resource-missing:image:img:menu", errs)

        extra = observed + [{"kind": "image", "name": "img:extra",
                             "format": "png", "verdict": "passed"}]
        errs = render_evidence.verify_resource_set(expected, extra)
        self.assertIn("resource-unexpected:image:img:extra", errs)

        sha = "a" * 64
        manifest = self.work / "delivery-resources-aoi.tsv"
        rows = self._resource_manifest_rows(expected, observed)
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        self.assertEqual(
            render_evidence.verify_resource_manifest(
                manifest, "aoi", artifact_sha=sha, expected_resources=expected), [])

        missing_rows = [row for row in rows
                        if not (row["state"] == "resource"
                                and row["name"] == "img:menu")]
        render_evidence.write_resources_manifest(
            manifest, missing_rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any(e.startswith("resource-missing:image:img:menu")
                            for e in errs), errs)

        extra_rows = rows + [{
            "engine": "aoi", "state": "resource", "kind": "image",
            "name": "img:extra", "expected": "png", "observed": "png",
            "substitution": "none", "verdict": "passed", "detail": "extra"}]
        for row in extra_rows:
            if row["state"] == "category" and row["kind"] == "image":
                row["observed"] = 3
        render_evidence.write_resources_manifest(
            manifest, extra_rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any(e.startswith("resource-unexpected:image:img:extra")
                            for e in errs), errs)

        # Missing category row / failed verdict are named blockers.
        no_video = [row for row in rows
                    if not (row["state"] == "category" and row["kind"] == "video")]
        render_evidence.write_resources_manifest(
            manifest, no_video, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any("category-missing" in e for e in errs), errs)

        failed_rows = [dict(row) for row in rows]
        for row in failed_rows:
            if row["state"] == "category" and row["kind"] == "audio":
                row["verdict"] = "failed"
        render_evidence.write_resources_manifest(
            manifest, failed_rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any("category-verdict=failed" in e for e in errs), errs)

    def test_allowed_format_and_asset_substitution_without_anomaly(self):
        expected = self._resource_expected()
        observed = [
            {"kind": "image", "name": "img:title", "format": "png",
             "verdict": "passed",
             "checks": {"decoded": True, "visible": True, "match_passed": True}},
            {"kind": "image", "name": "img:menu", "format": "png",
             "verdict": "passed"},
            {"kind": "audio", "name": "aud:se", "format": "ogg",
             "verdict": "passed",
             "checks": {"decoded": True, "non_silent": True, "open_error": ""}},
            {"kind": "font", "name": "default", "format": "",
             "verdict": "passed",
             "checks": {"decoded": True, "missing_glyphs": 0, "visible": True}},
        ]
        substitutions = [
            {"kind": "image", "name": "img:title", "type": "format",
             "from": "jpeg", "to": "png", "observed_name": "img:title",
             "observed_format": "png"},
            {"kind": "audio", "name": "aud:se", "type": "format",
             "from": "mp3", "to": "ogg", "observed_name": "aud:se",
             "observed_format": "ogg"},
            {"kind": "font", "name": "font:main", "type": "asset",
             "from": "sdts-font", "to": "default", "observed_name": "default"},
        ]
        self.assertEqual(
            render_evidence.verify_resource_set(expected, observed, substitutions), [])

        sha = "a" * 64
        manifest = self.work / "delivery-resources-aoi.tsv"
        rows = self._resource_manifest_rows(expected, observed, substitutions)
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        self.assertEqual(
            render_evidence.verify_resource_manifest(
                manifest, "aoi", artifact_sha=sha, expected_resources=expected), [])
        # Gate path without the derived expected document still passes and the
        # manifest records each registered substitution.
        self.assertEqual(
            render_evidence.verify_resource_manifest(manifest, "aoi", artifact_sha=sha), [])
        text = manifest.read_text(encoding="utf-8")
        self.assertIn("format:jpeg->png", text)
        self.assertIn("format:mp3->ogg", text)
        self.assertIn("asset:sdts-font->default", text)
        image_category = next(row for row in rows
                              if row["state"] == "category" and row["kind"] == "image")
        self.assertEqual(image_category["substitution"], 1)
        audio_category = next(row for row in rows
                              if row["state"] == "category" and row["kind"] == "audio")
        self.assertEqual(audio_category["substitution"], 1)
        font_category = next(row for row in rows
                             if row["state"] == "category" and row["kind"] == "font")
        self.assertEqual(font_category["substitution"], 1)
        # No extra resource was reported for any substitution.
        self.assertNotIn("resource-unexpected", text)

    def test_resource_manifest_rejects_unregistered_substitution_anomaly(self):
        expected = self._resource_expected()
        observed = [
            {"kind": "image", "name": "img:title", "format": "png",
             "verdict": "passed"},
            {"kind": "image", "name": "img:menu", "format": "png",
             "verdict": "passed"},
            {"kind": "audio", "name": "aud:se", "format": "ogg",
             "verdict": "passed"},
            {"kind": "font", "name": "default", "format": "",
             "verdict": "passed"},
        ]
        base_subs = [
            {"kind": "image", "name": "img:title", "type": "format",
             "from": "jpeg", "to": "png", "observed_name": "img:title",
             "observed_format": "png"},
            {"kind": "audio", "name": "aud:se", "type": "format",
             "from": "mp3", "to": "ogg", "observed_name": "aud:se",
             "observed_format": "ogg"},
            {"kind": "font", "name": "font:main", "type": "asset",
             "from": "sdts-font", "to": "default", "observed_name": "default"},
        ]

        # Unregistered format substitution: observed png vs expected jpeg, no registration.
        errs = render_evidence.verify_resource_set(expected, observed, base_subs[1:])
        self.assertTrue(any(e.startswith("resource-substitution-unregistered:image:img:title")
                            for e in errs), errs)

        # Disallowed substitution type (font only allows asset) and unregistered flag.
        disallowed = [dict(sub) for sub in base_subs]
        disallowed[2] = {"kind": "font", "name": "font:main", "type": "format",
                         "from": "sdts-font", "to": "default",
                         "observed_name": "default", "observed_format": "default"}
        errs = render_evidence.verify_resource_set(expected, observed, disallowed)
        self.assertTrue(any(e.startswith("resource-substitution-unregistered:font:font:main")
                            for e in errs), errs)
        unflagged = [dict(sub) for sub in base_subs]
        unflagged[2]["registered"] = False
        errs = render_evidence.verify_resource_set(expected, observed, unflagged)
        self.assertTrue(any("registered=false" in e for e in errs), errs)

        # Substitution anomalies: decode fail, black frame, missing glyphs, silent,
        # open error, undecodable video.
        def with_checks(index, checks):
            copy = [dict(item) for item in observed]
            copy[index]["checks"] = checks
            return copy

        errs = render_evidence.verify_resource_set(
            expected, with_checks(0, {"decoded": False}), base_subs)
        self.assertTrue(any(e.startswith(
            "resource-substitution-anomaly:image:img:title:decode-failed") for e in errs), errs)

        errs = render_evidence.verify_resource_set(
            expected, with_checks(0, {"visible": False}), base_subs)
        self.assertTrue(any(e.startswith(
            "resource-substitution-anomaly:image:img:title:black-frame") for e in errs), errs)

        errs = render_evidence.verify_resource_set(
            expected, with_checks(2, {"non_silent": False}), base_subs)
        self.assertTrue(any(e.startswith(
            "resource-substitution-anomaly:audio:aud:se:silent") for e in errs), errs)

        errs = render_evidence.verify_resource_set(
            expected, with_checks(2, {"open_error": "Open: sound table"}), base_subs)
        self.assertTrue(any(e.startswith(
            "resource-substitution-anomaly:audio:aud:se:open-error") for e in errs), errs)

        errs = render_evidence.verify_resource_set(
            expected, with_checks(3, {"missing_glyphs": 3}), base_subs)
        self.assertTrue(any(e.startswith(
            "resource-substitution-anomaly:font:font:main:missing_glyphs=3") for e in errs), errs)

        video_expected = {
            "engine": "aoi", "status": "available",
            "inventory_source": "manifest",
            "resources": [
                {"kind": "video", "name": "movie:op", "format": "avi",
                 "allowed_substitutions": ["format", "asset"], "required": True}],
        }
        video_observed = [{"kind": "video", "name": "movie:op", "format": "ogv",
                           "verdict": "passed",
                           "checks": {"video_decoded": False}}]
        video_subs = [{"kind": "video", "name": "movie:op", "type": "format",
                       "from": "avi", "to": "ogv", "observed_name": "movie:op",
                       "observed_format": "ogv"}]
        errs = render_evidence.verify_resource_set(
            video_expected, video_observed, video_subs)
        self.assertTrue(any(e.startswith(
            "resource-substitution-anomaly:video:movie:op:video-undecodable")
            for e in errs), errs)

        # Manifest-level: unregistered substitution, anomaly with fake passed verdict,
        # and a failed substitution row are blocked by name.
        sha = "a" * 64
        manifest = self.work / "delivery-resources-aoi.tsv"
        rows = self._resource_manifest_rows(expected, observed, base_subs)
        for row in rows:
            if row["state"] == "resource" and row["name"] == "img:title":
                row["substitution"] = "none"
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any(e.startswith("resource-substitution-unregistered:image:img:title")
                            for e in errs), errs)

        rows = self._resource_manifest_rows(expected, observed, base_subs)
        for row in rows:
            if row["state"] == "resource" and row["name"] == "aud:se":
                # Verdict stays "passed" while the runtime detail reports silence:
                # the anomaly token must still block (no paper pass).
                row["detail"] = "non_silent=false;open_errors=0"
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any(e.startswith("resource-substitution-anomaly:audio:aud:se:silent")
                            for e in errs), errs)

        rows = self._resource_manifest_rows(expected, observed, base_subs)
        for row in rows:
            if row["state"] == "resource" and row["name"] == "font:main":
                row["verdict"] = "failed"
                row["detail"] = "anomaly=missing_glyphs=2"
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source="manifest")
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any(e.startswith(
            "resource-substitution-anomaly:font:font:main:missing_glyphs=2") for e in errs), errs)

    def test_derive_expected_resources_srpg_synthetic_fixture(self):
        game = self.work / "srpg-synth"
        game.mkdir()
        jpeg = base64.b64decode(TINY_JPEG_B64)
        tiny_png = self.asset_bytes
        ogg = b"OggS" + b"\x00" * 16
        rts = build_srts({
            ("A", 11): [("风景", 0, 0, [jpeg])],
            ("B", 1): [("命令光标", 0, 0, [ogg])],
            ("C", 10): [("手型光标", 0, 0, [tiny_png])],
        })
        (game / "runtime.rts").write_bytes(rts)
        (game / "data.dts").write_bytes(build_sdts({
            0: [("室外", 8), ("室内", 8)],
            15: [("青ウインドウ改", 8)],
            30: [("am_white", 8)],
            31: [("ショックビーム", 8)],
            32: [("MagicRing", 8), ("萝莉体 第二版", 8), ("LGBaseFont", 8)],
        }, store_run={0: [("base\\base-top.js", 8)]}))
        expected = render_evidence.derive_expected_resources("srpgstudio", game)
        self.assertEqual(expected["status"], "available")
        self.assertEqual(expected["inventory_source"], "runtime.rts+data.dts")
        self.assertEqual(expected["inventory"]["image"]["count"], 5)
        self.assertEqual(expected["inventory"]["audio"]["count"], 3)
        self.assertEqual(expected["inventory"]["video"]["count"], 0)
        self.assertEqual(expected["inventory"]["font"]["count"], 3)
        self.assertEqual(expected["key_resources"]["title-background"],
                         "runtime.rts:A:11:0")
        self.assertEqual(expected["key_resources"]["title-menu-cursor"],
                         "runtime.rts:C:10:0")
        self.assertEqual(expected["key_resources"]["message-window"],
                         "data.dts:15:0")
        title = next(r for r in expected["resources"]
                     if r["name"] == "runtime.rts:A:11:0")
        self.assertEqual(title["record_name"], "风景")
        self.assertEqual(title["format"], "jpeg")
        self.assertEqual(title["size"], (16, 16))
        self.assertEqual(title["role"], "title-background")
        self.assertEqual(title["allowed_substitutions"], ["format", "asset"])
        self.assertGreater(len(title["sha256"]), 0)
        window = next(r for r in expected["resources"]
                      if r["name"] == "data.dts:15:0")
        self.assertEqual(window["record_name"], "青ウインドウ改")
        self.assertEqual(window["role"], "message-window")
        self.assertIsNone(window["sha256"])
        self.assertEqual(window["bytes"], 8)
        self.assertEqual(expected["boundaries"][0]["store_count"], 1)
        self.assertEqual(expected["boundaries"][0]["record_counts"], [1])
        self.assertIn("audio", expected["unassigned_roles"])
        self.assertTrue(expected["unassigned_roles"]["audio"]["commandselect"]
                        .startswith("unassigned"))

        # Missing files fail by name instead of returning an empty inventory.
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources("srpgstudio", self.work)
        no_dts = self.work / "srpg-no-dts"
        no_dts.mkdir()
        (no_dts / "runtime.rts").write_bytes(rts)
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources("srpgstudio", no_dts)
        # Non-empty unclassified group fails by name.
        bad_group = self.work / "srpg-bad-group"
        bad_group.mkdir()
        (bad_group / "runtime.rts").write_bytes(rts)
        (bad_group / "data.dts").write_bytes(build_sdts({5: [("未知", 8)]}))
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources("srpgstudio", bad_group)

    def test_derive_expected_resources_srpg_retail(self):
        game = os.environ.get("SRPG_CENSUS_GAME")
        if not game:
            self.skipTest("SRPG_CENSUS_GAME not set; skipped")
        root = Path(game)
        if root.is_file():
            root = root.parent
        expected = render_evidence.derive_expected_resources("srpgstudio", root)
        self.assertEqual(expected["status"], "available")
        counts = {kind: expected["inventory"][kind]["count"]
                  for kind in ("image", "audio", "video", "font", "text")}
        # Retail copy 新説魔法少女/L2217 (2026-12-15):
        # image = runtime A 395 + runtime C 76 + data groups 3534 + store-run 19 PNG = 4024;
        # audio = runtime B 157 + data group 30 (BGM 107) + group 31 (SE 198) = 462;
        # video = 0; font = data group 32 (3); text = 0 (255 script records are logic boundary).
        self.assertEqual(counts, {"image": 4024, "audio": 462, "video": 0,
                                  "font": 3, "text": 0})
        store_images = [entry for entry in expected["resources"]
                        if entry["kind"] == "image" and entry["name"].startswith("data.dts:store")]
        self.assertEqual(len(store_images), 19, "data.dts store-run PNGs belong to the image inventory")
        self.assertEqual(store_images[0]["record_name"], "CursorEx\\カーソル.png")
        by_name = {entry["name"]: entry for entry in expected["resources"]}
        title = by_name[expected["key_resources"]["title-background"]]
        self.assertEqual(title["name"], "runtime.rts:A:11:0")
        self.assertEqual(title["record_name"], "风景")
        self.assertEqual(title["format"], "jpeg")
        self.assertEqual(title["size"], (640, 480))
        self.assertEqual(title["role"], "title-background")
        self.assertEqual(title["allowed_substitutions"], ["format", "asset"])
        cursor = by_name[expected["key_resources"]["title-menu-cursor"]]
        self.assertEqual(cursor["record_name"], "手型光标")
        self.assertEqual(cursor["format"], "png")
        self.assertEqual(cursor["role"], "title-menu-cursor")
        window = by_name[expected["key_resources"]["message-window"]]
        self.assertEqual(window["name"], "data.dts:15:0")
        self.assertEqual(window["record_name"], "青ウインドウ改")
        fonts = [by_name[f"data.dts:32:{index}"]["record_name"] for index in range(3)]
        self.assertEqual(fonts, ["MagicRing", "萝莉体 第二版", "LGBaseFont"])
        for index, name in enumerate(fonts):
            self.assertEqual(expected["key_resources"][f"font:{name}"],
                             f"data.dts:32:{index}")
        runtime_b = [entry for entry in expected["resources"]
                     if entry["kind"] == "audio" and entry.get("pool_set") == "B"]
        self.assertEqual(len(runtime_b), 157)
        self.assertEqual(runtime_b[0]["record_name"], "命令光标")
        bgm = [entry for entry in expected["resources"]
               if entry.get("audio_role") == "bgm"]
        se = [entry for entry in expected["resources"]
              if entry.get("audio_role") == "se"]
        self.assertEqual((len(bgm), len(se)), (107, 198))
        self.assertEqual(expected["boundaries"][0]["record_counts"], [255, 19])
        self.assertEqual(expected["boundaries"][0]["store_count"], 2)
        audio_unassigned = expected["unassigned_roles"]["audio"]
        self.assertTrue(audio_unassigned["commandselect"].startswith("unassigned"))
        self.assertTrue(audio_unassigned["operationblock"].startswith("unassigned"))

    def test_manifest_resources_extension_and_unavailable_inventory(self):
        manifest = self.work / "expected.json"
        manifest.write_text(json.dumps({"engines": {"aoi": {"resources": [
            {"kind": "video", "name": "movie:op", "format": "avi",
             "substitutions": ["format"]},
            {"kind": "audio", "name": "bgm:main", "format": "ogg"},
        ]}}}), encoding="utf-8")
        expected = render_evidence.derive_expected_resources(
            "aoi", manifest_path=manifest)
        self.assertEqual(expected["status"], "available")
        self.assertEqual(expected["inventory_source"], "manifest")
        self.assertEqual(expected["inventory"]["video"]["count"], 1)
        self.assertEqual(expected["inventory"]["audio"]["count"], 1)
        video = next(r for r in expected["resources"] if r["kind"] == "video")
        self.assertEqual(video["allowed_substitutions"], ["format"])
        # `expectations_from_manifest` ignores the resources key (not an asset step).
        self.assertEqual(render_evidence.expectations_from_manifest(manifest), {"aoi": {}})
        unavailable = render_evidence.derive_expected_resources(
            "pasture", manifest_path=manifest)
        self.assertEqual(unavailable["status"], "unavailable")
        self.assertEqual(unavailable["inventory"], "unavailable")
        self.assertTrue(unavailable["reason"].startswith("no-derived-resources:"))
        self.assertEqual(unavailable["resources"], [])
        bad = self.work / "bad-expected.json"
        bad.write_text(json.dumps({"engines": {"aoi": {"resources": [
            {"kind": "font", "name": "font:main", "substitutions": ["bogus"]}]}}}),
            encoding="utf-8")
        with self.assertRaises(render_evidence.RenderEvidenceError):
            render_evidence.derive_expected_resources("aoi", manifest_path=bad)

    def test_build_resource_manifest_rows_tracks_run_observations(self):
        expected = self._resource_expected()
        expected["resources"][0]["role"] = "title-background"
        expected["resources"][0]["record_name"] = "风景"
        base_observations = {
            "frames": [
                {"step": "title", "frame": "title.png", "sha256": "1" * 64,
                 "asset": "title-background", "score": 0.9, "verdict": "passed"},
                {"step": "play-scene", "frame": "play.png", "sha256": "2" * 64,
                 "asset": "visible", "score": 0.8, "verdict": "passed"},
            ],
            "audio": {"records": [{"non_silent": True, "open_error": ""}],
                      "errors": []},
            "translation": [{"step": "translate-title", "state": "passed",
                             "counts": {"matched": 3, "missed": 0,
                                        "missing_glyphs": 0}}],
            "video": [],
            "substitutions": [],
        }
        sha = "a" * 64
        manifest = self.work / "delivery-resources-aoi.tsv"
        rows, source = render_evidence.build_resource_manifest_rows(
            "aoi", expected, base_observations)
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source=source)
        self.assertEqual(
            render_evidence.verify_resource_manifest(
                manifest, "aoi", artifact_sha=sha, expected_resources=expected), [])

        silent = json.loads(json.dumps(base_observations))
        silent["audio"] = {"records": [{"non_silent": False, "open_error": ""}],
                           "errors": None}
        rows, source = render_evidence.build_resource_manifest_rows(
            "aoi", expected, silent)
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source=source)
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any("audio" in e and "silent" in e for e in errs), errs)

        bad_glyphs = json.loads(json.dumps(base_observations))
        bad_glyphs["translation"] = [{"step": "translate-title", "state": "failed",
                                      "counts": {"matched": 1, "missed": 0,
                                                 "missing_glyphs": 2}}]
        rows, source = render_evidence.build_resource_manifest_rows(
            "aoi", expected, bad_glyphs)
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source=source)
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any("missing_glyphs=2" in e for e in errs), errs)

        bad_title = json.loads(json.dumps(base_observations))
        bad_title["frames"][0]["verdict"] = "failed"
        rows, source = render_evidence.build_resource_manifest_rows(
            "aoi", expected, bad_title)
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source=source)
        errs = render_evidence.verify_resource_manifest(
            manifest, "aoi", artifact_sha=sha, expected_resources=expected)
        self.assertTrue(any(e.startswith("resource-verdict-failed:image:img:title")
                            for e in errs), errs)

        # Unavailable inventory: observed base rows only (image/audio/font + empty video).
        unavailable = render_evidence.derive_expected_resources("aoi")
        rows, source = render_evidence.build_resource_manifest_rows(
            "aoi", unavailable, base_observations)
        self.assertEqual(source, "unavailable")
        render_evidence.write_resources_manifest(
            manifest, rows, engine="aoi", artifact_sha=sha,
            inventory_source=source)
        self.assertEqual(
            render_evidence.verify_resource_manifest(
                manifest, "aoi", artifact_sha=sha, expected_resources=unavailable), [])
        kinds = [row["kind"] for row in rows if row["state"] == "category"]
        self.assertEqual(kinds, ["image", "audio", "font", "video"])

    def test_srts_parser_matches_retail_runtime_rts(self):
        game = os.environ.get("SRPG_CENSUS_GAME")
        if not game:
            self.skipTest("SRPG_CENSUS_GAME not set; skipped")
        root = Path(game)
        rts = root if root.is_file() else root / "runtime.rts"
        parsed = render_evidence.srts_records(rts.read_bytes())
        a0 = render_evidence.srts_slot_records(parsed, "A", 0)
        self.assertEqual(len(a0), 7)
        self.assertEqual(a0[0]["name"], "室外")
        a11 = render_evidence.srts_slot_records(parsed, "A", 11)
        self.assertEqual(len(a11), 7)
        self.assertEqual(a11[0]["name"], "风景")
        self.assertIn(a11[0]["parts"][0]["kind"], ("png", "jpeg"))
        c10 = render_evidence.srts_slot_records(parsed, "C", 10)
        self.assertEqual([rec["name"] for rec in c10], ["手型光标", "羽毛光标"])
        expected = render_evidence.srpgstudio_expected_assets(rts.parent)
        title = expected["assets"]["title-background"]
        self.assertEqual(title["name"], "风景")
        self.assertEqual(title["size"], (640, 480))
        self.assertEqual(title["kind"], "jpeg")
        self.assertGreater(len(title["bytes"]), 0)

    def test_carryover_five_engines_derive_expected_resources(self):
        wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + b"\x00" * 24
        ogg_bytes = b"OggS" + b"\x00" * 24
        avi_bytes = b"RIFF\x20\x00\x00\x00AVI " + b"\x00" * 24
        mpg_bytes = b"\x00\x00\x01\xba" + b"\x00" * 24
        wmv_bytes = (
            b"\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6\xd9\x00\xaa\x00\x62\xce\x6c"
            + b"\x00" * 16
        )
        ttf_bytes = b"\x00\x01\x00\x00" + b"\x00" * 24
        alt_rows = frame_rows(64, 48, noise_seed=17)
        alt_png_path = self.work / "alt-asset.png"
        write_png(alt_png_path, 64, 48, alt_rows)
        alt_png = alt_png_path.read_bytes()

        # 1. Aoi fixture
        aoi_dir = self.work / "fixture-aoi"
        aoi_dir.mkdir()
        (aoi_dir / "AGS.dll").write_bytes(b"MZ" + b"\x00" * 16)
        tit_iph = _build_aoi_iph(64, 48, self.asset_rows)
        (aoi_dir / "chip.vfs").write_bytes(_build_aoi_vfs([
            ("tit_a00.iph", tit_iph),
            ("bg01.iph", tit_iph),
            ("pro.box", b"AOIBOX8\x00" + b"\x00" * 8),
        ]))
        (aoi_dir / "se.vfs").write_bytes(_build_aoi_vfs([
            ("se01.wav", wav_bytes),
            ("voice01.aog", b"AoiOgg" + b"\x00" * 38 + ogg_bytes),
        ]))
        (aoi_dir / "dragon.avi").write_bytes(avi_bytes)
        (aoi_dir / "staff.dat").write_bytes(avi_bytes)
        (aoi_dir / "uninst.dat").write_bytes(b"uninstall metadata")
        (aoi_dir / "font").mkdir()
        (aoi_dir / "font" / "ui.ttf").write_bytes(ttf_bytes)

        # 2. Pasture fixture
        pasture_dir = self.work / "fixture-pasture"
        (pasture_dir / "system").mkdir(parents=True)
        (pasture_dir / "pic").mkdir()
        (pasture_dir / "sound" / "bgm").mkdir(parents=True)
        (pasture_dir / "font").mkdir()
        (pasture_dir / "system" / "system.dat").write_bytes(b"\x00" * (261 * 4))
        (pasture_dir / "pic" / "title.tad").write_bytes(
            _build_pasture_tad([self.asset_bytes, alt_png]))
        (pasture_dir / "sound" / "bgm" / "1.wav").write_bytes(wav_bytes)
        (pasture_dir / "font" / "main.ttf").write_bytes(ttf_bytes)

        # 3. Artemis fixture (dynamic multi-volume pf8 + loose override)
        artemis_dir = self.work / "fixture-artemis"
        artemis_dir.mkdir()
        csv_tbl = b'title = { [[pa/ui/title/bg]] }\n["ui_title"] = { ["bg"] = { file="title/bg" } }\n'
        (artemis_dir / "root.pfs").write_bytes(_build_artemis_pf8([
            ("pa\\ui\\title\\bg.png", alt_png),
            ("sound\\bgm01.ogg", ogg_bytes),
            ("pa\\movie\\op.ogv", b"OggS" + b"\x00" * 24),
            ("font\\VL-Gothic-Regular.ttf", ttf_bytes),
            ("system\\csv_android.tbl", csv_tbl),
            ("script\\00_pro.ast", b"ast = {}"),
        ]))
        (artemis_dir / "root.pfs.000").write_bytes(_build_artemis_pf8([
            ("pa\\ui\\title\\bg.png", self.asset_bytes),
            ("pa\\cg\\ev01.png", alt_png),
        ]))

        # 4. Bishop fixture (bsxx.ini + data/*.bsa + movie + font)
        bishop_dir = self.work / "fixture-bishop"
        (bishop_dir / "data" / "movie").mkdir(parents=True)
        (bishop_dir / "bsxx.ini").write_bytes(b"BISHOP")
        title_bsg = _build_bishop_bsg(64, 48, self.asset_rows)
        (bishop_dir / "data" / "Graphics.bsa").write_bytes(_build_bishop_bsa([
            ("system/title/title_base.bsg", title_bsg),
            ("system/title/alias.link", b"title_base.bsg\r\n"),
        ]))
        (bishop_dir / "data" / "bgm.bsa").write_bytes(_build_bishop_bsa([
            ("bgm01.ogg", ogg_bytes),
        ]))
        (bishop_dir / "data" / "movie" / "op.mpg").write_bytes(mpg_bytes)
        (bishop_dir / "data" / "bsxx.ttf").write_bytes(ttf_bytes)

        # 5. WillPlus fixture (AdvHD.exe + Pulltop ARC + PNAP + video .dat)
        willplus_wrapper = self.work / "fixture-willplus"
        willplus_dir = willplus_wrapper / "Data"
        willplus_dir.mkdir(parents=True)
        (willplus_dir / "AdvHD.exe").write_bytes(b"MZ" + b"\x00" * 16)
        title_pna = _build_willplus_pnap(64, 48, [self.asset_bytes, alt_png])
        (willplus_dir / "SysGraphic.arc").write_bytes(_build_willplus_arc([
            ("SYS_Title.pna", title_pna),
            ("BG001.png", alt_png),
        ]))
        (willplus_dir / "Bgm.arc").write_bytes(_build_willplus_arc([
            ("bgm01.ogg", ogg_bytes),
        ]))
        (willplus_dir / "Rio.arc").write_bytes(_build_willplus_arc([
            ("start.ws2", b"\x00" * 16),
        ]))
        (willplus_dir / "ED.dat").write_bytes(mpg_bytes)
        (willplus_dir / "EV001_A.dat").write_bytes(wmv_bytes)
        (willplus_dir / "font").mkdir()
        (willplus_dir / "font" / "ui.otf").write_bytes(b"OTTO" + b"\x00" * 24)

        cases = [
            ("aoi", aoi_dir, {"image": 2, "audio": 2, "video": 2, "font": 1},
             "chip.vfs:tit_a00.iph"),
            ("pasture", pasture_dir, {"image": 2, "audio": 1, "video": 0, "font": 1},
             "pic/title.tad#0"),
            ("artemis", artemis_dir, {"image": 2, "audio": 1, "video": 1, "font": 1},
             "pa/ui/title/bg.png"),
            ("bishop", bishop_dir, {"image": 1, "audio": 1, "video": 1, "font": 1},
             "data/Graphics.bsa:system/title/title_base.bsg"),
            ("willplus", willplus_dir, {"image": 2, "audio": 1, "video": 2, "font": 1},
             "SysGraphic.arc:SYS_Title.pna"),
            ("willplus", willplus_wrapper, {"image": 2, "audio": 1, "video": 2, "font": 1},
             "SysGraphic.arc:SYS_Title.pna"),
        ]
        for idx, (engine, game_dir, expected_counts, title_key) in enumerate(cases):
            before = _tree_digest(game_dir)
            derived = render_evidence.derive_expected_resources(engine, game_dir)
            derived_again = render_evidence.derive_expected_resources(engine, game_dir)
            assets = render_evidence.expected_assets(engine, game_dir)
            after = _tree_digest(game_dir)
            self.assertEqual(before, after, f"{engine}: game_dir modified")
            self.assertEqual(derived, derived_again, f"{engine}: non-idempotent")
            self.assertEqual(derived["status"], "available")
            self.assertEqual(derived["inventory_source"], "derived")
            actual_counts = {
                kind: derived["inventory"][kind]["count"]
                for kind in ("image", "audio", "video", "font")
            }
            self.assertEqual(actual_counts, expected_counts, engine)
            self.assertEqual(derived["key_resources"].get("title-background"), title_key)

            self.assertEqual(assets["status"], "available")
            title_spec = assets["assets"]["title-background"]
            self.assertEqual(title_spec["step"], "title")
            self.assertEqual(title_spec["size"], (64, 48))
            self.assertGreater(len(title_spec["bytes"]), 0)

            ev_dir = self.work / f"ev-{engine}-{idx}"
            ev_dir.mkdir()
            title_frame = ev_dir / f"{engine}-title.png"
            title_frame.write_bytes(title_spec["bytes"])
            verdict, score, _detail = render_evidence.evaluate_frame(
                engine, "title", title_frame, assets)
            self.assertEqual(verdict, "passed", f"{engine}: score={score}")
            self.assertGreaterEqual(score, 0.9)

            black_frame = ev_dir / f"{engine}-black.png"
            write_png(black_frame, 64, 48, frame_rows(64, 48))
            bad_verdict, _bad_score, _ = render_evidence.evaluate_frame(
                engine, "title", black_frame, assets)
            self.assertEqual(bad_verdict, "failed", engine)

            play_frame = ev_dir / f"{engine}-play.png"
            write_png(play_frame, 64, 48, alt_rows)
            sha = f"{idx + 1:064x}"
            rt_table = ev_dir / "runtime-evidence.tsv"
            rt_table.write_text(
                "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes\n"
                f"{engine}\t{'1' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tfixture\n",
                encoding="utf-8")
            manifest_frame_rows = [
                {"engine": engine, "step": "title", "frame": title_frame.name,
                 "sha256": sha256(title_frame), "asset": "title-background",
                 "score": score, "verdict": "passed"},
                {"engine": engine, "step": "play-scene", "frame": play_frame.name,
                 "sha256": sha256(play_frame), "asset": "visible",
                 "score": 0.9, "verdict": "passed"},
            ]
            render_evidence.write_frames_manifest(
                ev_dir / f"delivery-frames-{engine}.tsv", manifest_frame_rows,
                engine=engine, artifact_sha=sha)
            observations = {
                "frames": manifest_frame_rows,
                "audio": {"records": [{"non_silent": True, "open_error": ""}], "errors": []},
                "translation": [{"step": "translate-title", "state": "passed",
                                 "counts": {"matched": 1, "missed": 0, "missing_glyphs": 0}}],
                "video": [],
                "substitutions": [],
            }
            res_rows, inv_src = render_evidence.build_resource_manifest_rows(
                engine, derived, observations)
            self.assertEqual(inv_src, "derived", engine)
            res_manifest = ev_dir / f"delivery-resources-{engine}.tsv"
            render_evidence.write_resources_manifest(
                res_manifest, res_rows, engine=engine, artifact_sha=sha,
                inventory_source=inv_src)

            self.assertEqual(
                pc2android.evaluate_render_evidence_bound(rt_table, engine, ev_dir),
                [], engine)
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(
                    rt_table, engine, ev_dir, game_dir=game_dir),
                [], engine)

            render_evidence.write_resources_manifest(
                res_manifest, res_rows, engine=engine, artifact_sha=sha,
                inventory_source="unavailable")
            stale_errs = pc2android.evaluate_resource_evidence_bound(
                rt_table, engine, ev_dir, game_dir=game_dir)
            self.assertTrue(
                any("expected-derived" in err for err in stale_errs),
                f"{engine}: {stale_errs}")

    def test_carryover_derivation_rejects_empty_game_dir(self):
        empty = self.work / "empty-game-dir"
        empty.mkdir()
        missing = self.work / "does-not-exist"
        for engine in ("aoi", "pasture", "artemis", "bishop", "willplus"):
            for target in (empty, missing):
                with self.assertRaises(render_evidence.RenderEvidenceError, msg=f"{engine}:{target}"):
                    render_evidence.derive_expected_resources(engine, target)
                with self.assertRaises(render_evidence.RenderEvidenceError, msg=f"{engine}:{target}"):
                    render_evidence.expected_assets(engine, target)

        aoi_no_vfs = self.work / "aoi-no-vfs"
        aoi_no_vfs.mkdir()
        (aoi_no_vfs / "AGS.dll").write_bytes(b"MZ")
        pasture_bad_sys = self.work / "pasture-bad-sys"
        (pasture_bad_sys / "system").mkdir(parents=True)
        (pasture_bad_sys / "pic").mkdir()
        (pasture_bad_sys / "system" / "system.dat").write_bytes(b"\x00" * 16)
        (pasture_bad_sys / "pic" / "title.tad").write_bytes(
            _build_pasture_tad([self.asset_bytes]))
        artemis_no_base = self.work / "artemis-no-base"
        artemis_no_base.mkdir()
        (artemis_no_base / "root.pfs.000").write_bytes(b"pf8" + b"\x00" * 32)
        bishop_no_bsa = self.work / "bishop-no-bsa"
        (bishop_no_bsa / "data").mkdir(parents=True)
        (bishop_no_bsa / "bsxx.ini").write_bytes(b"BISHOP")
        willplus_no_arc = self.work / "willplus-no-arc"
        willplus_no_arc.mkdir()
        (willplus_no_arc / "AdvHD.exe").write_bytes(b"MZ")

        for engine, broken_dir in (
            ("aoi", aoi_no_vfs),
            ("pasture", pasture_bad_sys),
            ("artemis", artemis_no_base),
            ("bishop", bishop_no_bsa),
            ("willplus", willplus_no_arc),
        ):
            with self.assertRaises(render_evidence.RenderEvidenceError, msg=engine):
                render_evidence.derive_expected_resources(engine, broken_dir)
            with self.assertRaises(render_evidence.RenderEvidenceError, msg=engine):
                render_evidence.expected_assets(engine, broken_dir)


    def test_progressive_jpeg_dc_thumbnail(self):
        raw = base64.b64decode(PROGRESSIVE_JPEG_B64)
        decoded = render_evidence.decode_image(raw)
        self.assertEqual(decoded["kind"], "jpeg")
        self.assertEqual(decoded["size"], (16, 16))
        width, height, bpp, pixels = decoded["image"]
        self.assertEqual((width, height), (2, 2))
        self.assertEqual(bpp, 3)
        self.assertEqual(len(pixels), 2 * 2 * 3)
        self.assertNotEqual(pixels[0:3], pixels[3:6])

    def test_qlie_and_krkr_derive_expected_resources(self):
        wav_bytes = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00" + b"\x00" * 24
        ogg_bytes = b"OggS" + b"\x00" * 24
        mpg_bytes = b"\x00\x00\x01\xba" + b"\x00" * 24
        ttf_bytes = b"\x00\x01\x00\x00" + b"\x00" * 24
        alt_rows = frame_rows(64, 48, noise_seed=17)
        alt_png_path = self.work / "alt-asset-alt.png"
        write_png(alt_png_path, 64, 48, alt_rows)
        alt_png = alt_png_path.read_bytes()

        qlie_dir = self.work / "fixture-qlie"
        (qlie_dir / "GameData" / "movie").mkdir(parents=True)
        (qlie_dir / "image").mkdir()
        (qlie_dir / "image" / "loose.png").write_bytes(alt_png)
        (qlie_dir / "GameData" / "movie" / "loose.ogv").write_bytes(ogg_bytes)
        (qlie_dir / "GameData" / "data0.pack").write_bytes(_build_qlie_pack([
            ("system\\font\\fontdata.dat", b"\x00" * 64),
            ("script\\title\\back.b", _build_qlie_abmp("Back", self.asset_bytes)),
            ("画像\\bg\\bg01.png", alt_png),
            ("sound\\se01.ogg", ogg_bytes),
            ("movie\\op.ogv", ogg_bytes),
            ("scenario\\root.s", b"@@start"),
        ]))

        krkr_dir = self.work / "fixture-krkr"
        (krkr_dir / "bgimage").mkdir(parents=True)
        (krkr_dir / "bgm").mkdir()
        (krkr_dir / "movie").mkdir()
        (krkr_dir / "font").mkdir()
        (krkr_dir / "system").mkdir()
        (krkr_dir / "bgimage" / "loose.png").write_bytes(alt_png)
        (krkr_dir / "bgm" / "bgm01.ogg").write_bytes(ogg_bytes)
        (krkr_dir / "movie" / "loose.mpg").write_bytes(mpg_bytes)
        (krkr_dir / "font" / "ui.otf").write_bytes(b"OTTO" + b"\x00" * 24)
        (krkr_dir / "system" / "startup.tjs").write_bytes(b"// script")
        (krkr_dir / "data.xp3").write_bytes(_build_krkr_xp3([
            ("image/title_bg.png", self.asset_bytes),
            ("bgimage/cg_01.png", alt_png),
            ("sound/se01.ogg", ogg_bytes),
            ("voice/v01.wav", wav_bytes),
            ("video/op.mpg", mpg_bytes),
            ("system/font.ttf", ttf_bytes),
            ("scenario/start.ks", b"*start"),
        ], version=2, compress_index=True))
        (krkr_dir / "patch.xp3").write_bytes(_build_krkr_xp3([
            ("image/extra.png", alt_png),
            ("scenario/patch.ks", b"*patch"),
        ], version=1, compress_index=False))

        cases = [
            ("qlie", qlie_dir, {"image": 3, "audio": 1, "video": 2, "font": 1},
             "GameData/data0.pack:script\\title\\back.b"),
            ("krkr", krkr_dir, {"image": 4, "audio": 3, "video": 2, "font": 2},
             "data.xp3:image/title_bg.png"),
        ]
        for idx, (engine, game_dir, expected_counts, title_key) in enumerate(cases):
            before = _tree_digest(game_dir)
            derived = render_evidence.derive_expected_resources(engine, game_dir)
            derived_again = render_evidence.derive_expected_resources(engine, game_dir)
            assets = render_evidence.expected_assets(engine, game_dir)
            after = _tree_digest(game_dir)
            self.assertEqual(before, after, f"{engine}: game_dir modified")
            self.assertEqual(derived, derived_again, f"{engine}: non-idempotent")
            self.assertEqual(derived["status"], "available")
            self.assertEqual(derived["inventory_source"], "derived")
            actual_counts = {
                kind: derived["inventory"][kind]["count"]
                for kind in ("image", "audio", "video", "font")
            }
            self.assertEqual(actual_counts, expected_counts, engine)
            self.assertEqual(derived["key_resources"].get("title-background"), title_key)

            self.assertEqual(assets["status"], "available")
            title_spec = assets["assets"]["title-background"]
            self.assertEqual(title_spec["step"], "title")
            self.assertEqual(title_spec["size"], (64, 48))
            self.assertGreater(len(title_spec["bytes"]), 0)

            ev_dir = self.work / f"ev-{engine}"
            ev_dir.mkdir()
            title_frame = ev_dir / f"{engine}-title.png"
            title_frame.write_bytes(title_spec["bytes"])
            verdict, score, _detail = render_evidence.evaluate_frame(
                engine, "title", title_frame, assets)
            self.assertEqual(verdict, "passed", f"{engine}: score={score}")

            sha = f"{idx + 1:064x}"
            rt_table = ev_dir / "runtime-evidence.tsv"
            rt_table.write_text(
                "engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\tverdict\tnotes\n"
                f"{engine}\t{'1' * 64}\t{sha}\t{sha}\tnon-silent\t0\tpass\tfixture\n",
                encoding="utf-8")
            manifest_rows = [
                {"engine": engine, "step": "title", "frame": title_frame.name,
                 "sha256": sha256(title_frame), "asset": "title-background",
                 "score": score, "verdict": "passed"},
            ]
            observations = {
                "frames": manifest_rows,
                "audio": {"records": [{"non_silent": True, "open_error": ""}], "errors": []},
                "translation": [{"step": "translate-title", "state": "passed",
                                 "counts": {"matched": 1, "missed": 0, "missing_glyphs": 0}}],
                "video": [],
                "substitutions": [],
            }
            res_rows, inv_src = render_evidence.build_resource_manifest_rows(
                engine, derived, observations)
            self.assertEqual(inv_src, "derived", engine)
            res_manifest = ev_dir / f"delivery-resources-{engine}.tsv"
            render_evidence.write_resources_manifest(
                res_manifest, res_rows, engine=engine, artifact_sha=sha,
                inventory_source=inv_src)
            self.assertEqual(
                pc2android.evaluate_resource_evidence_bound(
                    rt_table, engine, ev_dir, game_dir=game_dir),
                [], engine)
            render_evidence.write_resources_manifest(
                res_manifest, res_rows, engine=engine, artifact_sha=sha,
                inventory_source="unavailable")
            stale_errs = pc2android.evaluate_resource_evidence_bound(
                rt_table, engine, ev_dir, game_dir=game_dir)
            self.assertTrue(
                any("expected-derived" in err for err in stale_errs),
                f"{engine}: {stale_errs}")

        real_qlie = Path("/Users/pengweiye/Downloads/上老王论坛当老王-催眠游戏/解压")
        if (real_qlie / "zzvc").is_dir():
            derived = render_evidence.derive_expected_resources("qlie", real_qlie)
            self.assertEqual(derived["inventory_source"], "derived")
            self.assertEqual(
                {kind: derived["inventory"][kind]["count"]
                 for kind in ("image", "audio", "video", "font")},
                {"image": 1924, "audio": 7550, "video": 3, "font": 1})
            self.assertEqual(
                derived["key_resources"].get("title-background"),
                "GameData/data7.pack:script\\title\\back.b")
            real_assets = render_evidence.expected_assets("qlie", real_qlie)
            self.assertEqual(real_assets["status"], "available")
            spec = real_assets["assets"]["title-background"]
            self.assertEqual(spec["kind"], "jpeg")
            self.assertEqual(spec["size"], (1280, 720))
            self.assertEqual(spec["name"], "Back")

        real_krkr = Path("/Users/pengweiye/Downloads/膣内の異物-解压/app")
        if (real_krkr / "data.xp3").is_file():
            derived = render_evidence.derive_expected_resources("krkr", real_krkr)
            self.assertEqual(derived["inventory_source"], "derived")
            self.assertEqual(
                {kind: derived["inventory"][kind]["count"]
                 for kind in ("image", "audio", "video", "font")},
                {"image": 369, "audio": 1527, "video": 18, "font": 0})
            self.assertEqual(
                derived["key_resources"].get("title-background"),
                "data.xp3:image/title_bg.png")
            real_assets = render_evidence.expected_assets("krkr", real_krkr)
            spec = real_assets["assets"]["title-background"]
            self.assertEqual(spec["kind"], "png")
            self.assertEqual(spec["size"], (800, 600))

    def test_qlie_krkr_derivation_rejects_missing_archives(self):
        empty = self.work / "empty-game-dir"
        empty.mkdir()
        missing = self.work / "does-not-exist"
        for engine in ("qlie", "krkr"):
            for target in (empty, missing):
                with self.assertRaises(render_evidence.RenderEvidenceError,
                                       msg=f"{engine}:{target}"):
                    render_evidence.derive_expected_resources(engine, target)
                with self.assertRaises(render_evidence.RenderEvidenceError,
                                       msg=f"{engine}:{target}"):
                    render_evidence.expected_assets(engine, target)

        qlie_no_pack = self.work / "qlie-no-pack"
        (qlie_no_pack / "GameData" / "movie").mkdir(parents=True)
        (qlie_no_pack / "GameData" / "movie" / "op.ogv").write_bytes(b"OggS")
        qlie_bad_magic = self.work / "qlie-bad-magic"
        (qlie_bad_magic / "GameData").mkdir(parents=True)
        (qlie_bad_magic / "GameData" / "data0.pack").write_bytes(
            b"not a pack" + b"\x00" * 64)
        krkr_bad_xp3 = self.work / "krkr-bad-xp3"
        krkr_bad_xp3.mkdir()
        (krkr_bad_xp3 / "data.xp3").write_bytes(b"broken xp3" + b"\x00" * 64)
        krkr_stray = self.work / "krkr-stray"
        krkr_stray.mkdir()
        (krkr_stray / "readme.txt").write_bytes(b"no game here")

        for engine, broken_dir in (
            ("qlie", qlie_no_pack),
            ("qlie", qlie_bad_magic),
            ("krkr", krkr_bad_xp3),
            ("krkr", krkr_stray),
        ):
            with self.assertRaises(render_evidence.RenderEvidenceError, msg=engine):
                render_evidence.derive_expected_resources(engine, broken_dir)
            with self.assertRaises(render_evidence.RenderEvidenceError, msg=engine):
                render_evidence.expected_assets(engine, broken_dir)


if __name__ == "__main__":
    unittest.main()
