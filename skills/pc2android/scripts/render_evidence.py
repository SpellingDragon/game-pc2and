"""素材级渲染证据（确定性；PNG/JPEG/BMP 纯标准库，WebP 按需用 Pillow 解码）。

本模块把「截图不是纯黑」升级为「截图里的画面来自引擎逻辑推导出的素材」：

1. 轻量 PNG 解码（8-bit 灰度/RGB/调色板/灰度+alpha/RGBA，filter 0..4）与
   基线 JPEG 的 DC 缩略图解码（每个 8x8 块一个 DC 系数 → 1/8 分辨率缩略图），
   用于读设备 2400x1080 截图与 SRPG Studio 的 JPEG 标题背景。
2. `frame_stats(path)`：均值/暗像素占比/亮像素占比/采样颜色数，判 near-black
   与 near-uniform；`r4_02_title.png` 这类 98% 近黑 + 四行文字的帧必须判黑。
3. `srts_records(bytes)`：按 `crates/crysirror-srpgstudio/src/archive/srts.rs`
   的 SRTS v10 布局解析 33 个 pool（A 16 / B 2 / C 15）与记录（UTF-16LE 名、
   id、flag、division 数、division 长度与 payload 签名分类）。
4. `srpgstudio_expected_assets(game_dir)`：从 retail `runtime.rts` 推导标题
   背景素材（scene table `titleback` → PoolSet A slot 11 record 0「风景」，
   实际 payload 为 640x480 JPEG）等；解析失败显式抛 `RenderEvidenceError`，
   不静默返回空。
5. `match_asset(frame_path, asset_bytes, region=None)`：把帧裁剪/缩放后与素材
   下采样网格比较亮度相关、颜色直方图与 RGB 误差，返回 0..1 分数与阈值判定
   （默认 ≥0.45 且区域非近黑/非均匀）。
6. `evaluate_frame(engine, step, frame_path, expected)` 与帧证据清单
   `delivery-frames-<engine>.tsv`（列 `engine step frame sha256 asset score verdict`，
   头部 `# engine=` / `# artifact_sha=`）的写入与校验：缺失、空文件、仅自报
   无帧 sha、sha 不匹配、near-black 或 verdict 非 passed 一律输出 blocker。
"""

from __future__ import annotations

import hashlib
import json
import math
import mmap
import os
import re
import struct
import zlib
from pathlib import Path

try:
    import rgss3_archive as _rgss3_archive
except ImportError:
    import importlib.util
    _RGSS_ARCHIVE_PATH = Path(__file__).resolve().parent / "rgss3_archive.py"
    _RGSS_ARCHIVE_SPEC = importlib.util.spec_from_file_location(
        "pc2android_rgss3_archive", _RGSS_ARCHIVE_PATH)
    _rgss3_archive = importlib.util.module_from_spec(_RGSS_ARCHIVE_SPEC)
    _RGSS_ARCHIVE_SPEC.loader.exec_module(_rgss3_archive)

try:
    import webview_preflight as _webview_preflight
except ImportError:
    import importlib.util
    _WEBVIEW_PREFLIGHT_PATH = Path(__file__).resolve().parent / "webview_preflight.py"
    _WEBVIEW_PREFLIGHT_SPEC = importlib.util.spec_from_file_location(
        "pc2android_webview_preflight", _WEBVIEW_PREFLIGHT_PATH)
    _webview_preflight = importlib.util.module_from_spec(_WEBVIEW_PREFLIGHT_SPEC)
    _WEBVIEW_PREFLIGHT_SPEC.loader.exec_module(_webview_preflight)

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
SRTS_MAGIC = b"SRTS"
SRTS_VERSION = 10
SRTS_MIN_HEADER_LEN = 0x90
SRTS_MAX_NAME_BYTES = 512
SRTS_MAX_PARTS = 64
SRTS_RECORD_TAIL_LEN = 0x0C
SRTS_POOL_SETS = (("A", 0x0C, 16), ("B", 0x4C, 2), ("C", 0x54, 15))

DARK_LUMA = 24
LIT_RGB_SUM = 30
NEAR_BLACK_DARK_FRACTION = 0.95
NEAR_BLACK_LIT_FRACTION = 0.05
UNIFORM_MAX_COLOURS = 2
SAMPLE_BUDGET = 60000
GRID_COLUMNS = 32
DEFAULT_MATCH_THRESHOLD = 0.45
FRAMES_COLUMNS = ("engine", "step", "frame", "sha256", "asset", "score", "verdict")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class RenderEvidenceError(RuntimeError):
    """具名失败：素材推导/解码/清单校验无法继续。"""


def _require(condition, message):
    if not condition:
        raise RenderEvidenceError(message)


# ---------------------------------------------------------------------------
# PNG decode (8-bit colour types 0/2/3/4/6, non-interlaced, filters 0..4)
# ---------------------------------------------------------------------------

def decode_png(data):
    """Decode PNG bytes to `(width, height, bpp, raw_pixels)`.

    Palette images are expanded to RGB (bpp=3); gray stays bpp=1, gray+alpha
    bpp=2, RGB bpp=3, RGBA bpp=4. Only 8-bit non-interlaced frames are accepted,
    matching what the device screenshots and game assets use.
    """
    if not isinstance(data, (bytes, bytearray)):
        raise RenderEvidenceError("png: bytes required")
    data = bytes(data)
    if data[:8] != PNG_MAGIC:
        raise RenderEvidenceError("png: missing 8-byte signature")
    pos = 8
    width = height = bit = colour_type = None
    interlace = 0
    palette = None
    idat = bytearray()
    while pos + 8 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        ctype = data[pos + 4:pos + 8]
        start = pos + 8
        end = start + length
        if end + 4 > len(data):
            raise RenderEvidenceError("png: truncated chunk")
        chunk = data[start:end]
        pos = end + 4
        if ctype == b"IHDR":
            if length != 13:
                raise RenderEvidenceError("png: malformed IHDR")
            width, height, bit, colour_type, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = bytes(chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if width is None or colour_type is None:
        raise RenderEvidenceError("png: missing IHDR")
    if bit != 8 or interlace != 0 or colour_type not in (0, 2, 3, 4, 6):
        raise RenderEvidenceError(
            f"png: unsupported format bit={bit} colour_type={colour_type} "
            f"interlace={interlace}")
    if width <= 0 or height <= 0:
        raise RenderEvidenceError(f"png: bad size {width}x{height}")
    raw_bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour_type]
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise RenderEvidenceError(f"png: zlib decompress failed: {exc}") from exc
    stride = width * raw_bpp
    if len(raw) < height * (stride + 1):
        raise RenderEvidenceError("png: truncated image data")
    out = bytearray(height * stride)
    prev = bytearray(stride)
    pos = 0
    for y in range(height):
        filt = raw[pos]
        pos += 1
        line = bytearray(raw[pos:pos + stride])
        pos += stride
        if filt == 0:
            pass
        elif filt == 1:
            for i in range(raw_bpp, stride):
                line[i] = (line[i] + line[i - raw_bpp]) & 255
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif filt == 3:
            for i in range(stride):
                left = line[i - raw_bpp] if i >= raw_bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif filt == 4:
            for i in range(stride):
                a = line[i - raw_bpp] if i >= raw_bpp else 0
                b = prev[i]
                c = prev[i - raw_bpp] if i >= raw_bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 255
        else:
            raise RenderEvidenceError(f"png: unsupported filter {filt} at row {y}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    if colour_type == 3:
        if palette is None or len(palette) < 3:
            raise RenderEvidenceError("png: palette image without PLTE")
        entries = len(palette) // 3
        expanded = bytearray(width * height * 3)
        for index, value in enumerate(out):
            if value >= entries:
                raise RenderEvidenceError("png: palette index out of range")
            o = index * 3
            expanded[o:o + 3] = palette[value * 3:value * 3 + 3]
        return width, height, 3, bytes(expanded)
    return width, height, raw_bpp, bytes(out)


def _rgb_at(width, bpp, data, x, y):
    off = (y * width + x) * bpp
    if bpp >= 3:
        return data[off], data[off + 1], data[off + 2]
    value = data[off]
    return value, value, value


# ---------------------------------------------------------------------------
# Baseline JPEG DC-only thumbnail (1/8 resolution, one DC coefficient/block)
# ---------------------------------------------------------------------------

def _jpeg_build_huffman(counts, symbols):
    table = {}
    code = 0
    idx = 0
    for length in range(1, 17):
        for _ in range(counts[length - 1]):
            if idx >= len(symbols):
                raise RenderEvidenceError("jpeg: huffman symbol table truncated")
            table[(length, code)] = symbols[idx]
            idx += 1
            code += 1
        code <<= 1
    return table


class _JpegBits:
    __slots__ = ("data", "pos", "buf", "bits")

    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.buf = 0
        self.bits = 0

    def read_bit(self):
        if self.bits == 0:
            if self.pos >= len(self.data):
                raise RenderEvidenceError("jpeg: entropy stream truncated")
            self.buf = self.data[self.pos]
            self.pos += 1
            self.bits = 8
        self.bits -= 1
        return (self.buf >> self.bits) & 1

    def read_bits(self, count):
        value = 0
        for _ in range(count):
            value = (value << 1) | self.read_bit()
        return value


def _jpeg_decode_huff(reader, table):
    code = 0
    for length in range(1, 17):
        code = (code << 1) | reader.read_bit()
        symbol = table.get((length, code))
        if symbol is not None:
            return symbol
    raise RenderEvidenceError("jpeg: invalid huffman code")


def _jpeg_extend(value, size):
    if size == 0:
        return 0
    if value < (1 << (size - 1)):
        return value - (1 << size) + 1
    return value


def _clamp_round(value):
    return max(0, min(255, int(round(value))))


def decode_jpeg_dc(data):
    """Decode a baseline or progressive JPEG to a DC-only RGB thumbnail.

    Returns `(width, height, thumb_w, thumb_h, rgb_bytes)`: `width/height` are
    the original frame dimensions, `thumb_w/thumb_h` the 8x8-block grid the
    DC coefficients produce. Baseline SOF0 uses its single scan; progressive
    SOF2 consumes the DC scans and skips the AC scans.
    """
    data = bytes(data)
    if data[:3] != b"\xff\xd8\xff":
        raise RenderEvidenceError("jpeg: missing SOI marker")
    quant = {}
    huff = {}
    sof = None
    sos = None
    restart_interval = 0
    pos = 2
    scan_start = None
    while pos < len(data):
        if data[pos] != 0xFF:
            raise RenderEvidenceError(f"jpeg: expected marker at {pos:#x}")
        while pos + 1 < len(data) and data[pos + 1] == 0xFF:
            pos += 1
        marker = data[pos + 1]
        pos += 2
        if marker == 0xD9:
            break
        if marker == 0xD8 or 0xD0 <= marker <= 0xD7:
            continue
        if pos + 2 > len(data):
            raise RenderEvidenceError("jpeg: truncated marker")
        length = struct.unpack_from(">H", data, pos)[0]
        if length < 2 or pos + length > len(data):
            raise RenderEvidenceError("jpeg: malformed segment length")
        seg = data[pos + 2:pos + length]
        pos += length
        if marker == 0xDB:
            k = 0
            while k < len(seg):
                pq = seg[k] >> 4
                tq = seg[k] & 15
                k += 1
                if pq == 0:
                    if k + 64 > len(seg):
                        raise RenderEvidenceError("jpeg: truncated DQT")
                    quant[tq] = list(seg[k:k + 64])
                    k += 64
                elif pq == 1:
                    if k + 128 > len(seg):
                        raise RenderEvidenceError("jpeg: truncated DQT")
                    quant[tq] = list(struct.unpack(">64H", seg[k:k + 128]))
                    k += 128
                else:
                    raise RenderEvidenceError(f"jpeg: bad DQT precision {pq}")
        elif marker == 0xC4:
            k = 0
            while k < len(seg):
                if k + 17 > len(seg):
                    raise RenderEvidenceError("jpeg: truncated DHT")
                tc = seg[k] >> 4
                th = seg[k] & 15
                k += 1
                counts = list(seg[k:k + 16])
                k += 16
                total = sum(counts)
                if k + total > len(seg):
                    raise RenderEvidenceError("jpeg: truncated DHT symbols")
                symbols = list(seg[k:k + total])
                k += total
                huff[(tc, th)] = _jpeg_build_huffman(counts, symbols)
        elif marker == 0xC0:
            if len(seg) < 6:
                raise RenderEvidenceError("jpeg: truncated SOF0")
            precision, height, width, ncomp = struct.unpack_from(">BHHB", seg, 0)
            if precision != 8:
                raise RenderEvidenceError(f"jpeg: unsupported precision {precision}")
            comps = []
            for c in range(ncomp):
                off = 6 + 3 * c
                if off + 3 > len(seg):
                    raise RenderEvidenceError("jpeg: truncated SOF0 components")
                cid, samp, tq = seg[off], seg[off + 1], seg[off + 2]
                comps.append({"id": cid, "h": samp >> 4, "v": samp & 15, "tq": tq})
            sof = {"width": width, "height": height, "components": comps}
        elif marker == 0xC2:
            return _decode_jpeg_progressive_dc(data)
        elif marker in (0xC1, 0xC3, 0xC5, 0xC6, 0xC7,
                        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            raise RenderEvidenceError(
                f"jpeg: unsupported SOF marker {marker:#x} (baseline SOF0 only)")
        elif marker == 0xDD:
            if len(seg) < 2:
                raise RenderEvidenceError("jpeg: truncated DRI")
            restart_interval = struct.unpack_from(">H", seg, 0)[0]
        elif marker == 0xDA:
            if len(seg) < 1:
                raise RenderEvidenceError("jpeg: truncated SOS")
            ns = seg[0]
            if len(seg) < 1 + 2 * ns + 3:
                raise RenderEvidenceError("jpeg: truncated SOS scan header")
            scan = []
            for c in range(ns):
                cid = seg[1 + 2 * c]
                tdta = seg[2 + 2 * c]
                scan.append({"id": cid, "td": tdta >> 4, "ta": tdta & 15})
            sos = {"components": scan}
            scan_start = pos
            break
    if sof is None:
        raise RenderEvidenceError("jpeg: missing SOF0")
    if sos is None or scan_start is None:
        raise RenderEvidenceError("jpeg: missing SOS")
    segments = []
    cur = bytearray()
    p = scan_start
    while p < len(data):
        byte = data[p]
        if byte == 0xFF:
            if p + 1 >= len(data):
                break
            nxt = data[p + 1]
            if nxt == 0x00:
                cur.append(0xFF)
                p += 2
                continue
            if 0xD0 <= nxt <= 0xD7:
                segments.append(bytes(cur))
                cur = bytearray()
                p += 2
                continue
            if nxt == 0xD9:
                p += 2
                break
            break
        cur.append(byte)
        p += 1
    segments.append(bytes(cur))
    if not any(segments):
        raise RenderEvidenceError("jpeg: empty entropy stream")
    width = sof["width"]
    height = sof["height"]
    comps = sof["components"]
    if not comps:
        raise RenderEvidenceError("jpeg: no components")
    if len(sos["components"]) != len(comps):
        raise RenderEvidenceError("jpeg: only one interleaved scan is supported")
    scan_by_id = {entry["id"]: entry for entry in sos["components"]}
    hmax = max(c["h"] for c in comps)
    vmax = max(c["v"] for c in comps)
    if hmax < 1 or vmax < 1:
        raise RenderEvidenceError("jpeg: invalid sampling factors")
    mcu_cols = (width + 8 * hmax - 1) // (8 * hmax)
    mcu_rows = (height + 8 * vmax - 1) // (8 * vmax)
    total_mcus = mcu_cols * mcu_rows
    dc_tables = {}
    ac_tables = {}
    for c in comps:
        if c["tq"] not in quant:
            raise RenderEvidenceError(f"jpeg: quantization table {c['tq']} missing")
        entry = scan_by_id.get(c["id"])
        if entry is None:
            raise RenderEvidenceError("jpeg: scan misses a frame component")
        if (0, entry["td"]) not in huff or (1, entry["ta"]) not in huff:
            raise RenderEvidenceError("jpeg: huffman table missing")
        dc_tables[c["id"]] = huff[(0, entry["td"])]
        ac_tables[c["id"]] = huff[(1, entry["ta"])]
        c["bw"] = (width * c["h"] + 8 * hmax - 1) // (8 * hmax)
        c["bh"] = (height * c["v"] + 8 * vmax - 1) // (8 * vmax)
        c["plane"] = [0] * (c["bw"] * c["bh"])
    readers = [_JpegBits(seg) for seg in segments]
    mcus_per_segment = restart_interval if restart_interval > 0 else total_mcus
    predictors = {c["id"]: 0 for c in comps}
    for mcu in range(total_mcus):
        seg_index = mcu // mcus_per_segment
        if seg_index >= len(readers):
            raise RenderEvidenceError("jpeg: restart segments shorter than MCU count")
        reader = readers[seg_index]
        if mcu % mcus_per_segment == 0:
            predictors = {c["id"]: 0 for c in comps}
        mx = mcu % mcu_cols
        my = mcu // mcu_cols
        for c in comps:
            cid = c["id"]
            dct = dc_tables[cid]
            act = ac_tables[cid]
            qt0 = quant[c["tq"]][0]
            for ly in range(c["v"]):
                for lx in range(c["h"]):
                    size = _jpeg_decode_huff(reader, dct)
                    diff = _jpeg_extend(reader.read_bits(size), size) if size else 0
                    predictors[cid] += diff
                    dc_value = predictors[cid]
                    while True:
                        symbol = _jpeg_decode_huff(reader, act)
                        if symbol == 0x00:
                            break
                        if symbol == 0xF0:
                            continue
                        ac_size = symbol & 15
                        if ac_size:
                            reader.read_bits(ac_size)
                    bx = mx * c["h"] + lx
                    by = my * c["v"] + ly
                    if bx < c["bw"] and by < c["bh"]:
                        c["plane"][by * c["bw"] + bx] = dc_value * qt0
    first = comps[0]
    out_w, out_h = first["bw"], first["bh"]
    if out_w <= 0 or out_h <= 0:
        raise RenderEvidenceError("jpeg: empty output grid")

    def sample_comp(c, bx, by):
        if c is first:
            value = c["plane"][by * c["bw"] + bx]
        else:
            cx = min(c["bw"] - 1, (bx * c["h"]) // max(1, first["h"]))
            cy = min(c["bh"] - 1, (by * c["v"]) // max(1, first["v"]))
            value = c["plane"][cy * c["bw"] + cx]
        return _clamp_round(value / 8.0 + 128.0)

    out = bytearray(out_w * out_h * 3)
    for by in range(out_h):
        for bx in range(out_w):
            y = sample_comp(first, bx, by)
            if len(comps) >= 3:
                cb = sample_comp(comps[1], bx, by)
                cr = sample_comp(comps[2], bx, by)
                r = _clamp_round(y + 1.402 * (cr - 128))
                g = _clamp_round(y - 0.344136 * (cb - 128) - 0.714136 * (cr - 128))
                b = _clamp_round(y + 1.772 * (cb - 128))
            elif len(comps) == 1:
                r = g = b = y
            else:
                raise RenderEvidenceError("jpeg: two-component colour is unsupported")
            off = (by * out_w + bx) * 3
            out[off] = r
            out[off + 1] = g
            out[off + 2] = b
    return width, height, out_w, out_h, bytes(out)


def _decode_jpeg_progressive_dc(data):
    """Decode a progressive SOF2 JPEG from its DC scans to a DC thumbnail.

    Progressive files split coefficients across scans; the DC value is built
    from the first DC scan (Huffman coded, shifted by Al) and its refinement
    scan (one bit per block). AC scans are skipped after their entropy data is
    walked, so no AC Huffman decoding is needed.
    """
    data = bytes(data)
    if data[:3] != b"\xff\xd8\xff":
        raise RenderEvidenceError("jpeg: missing SOI marker")
    quant = {}
    huff = {}
    sof = None
    restart_interval = 0
    scans = []
    pos = 2
    while pos < len(data):
        if data[pos] != 0xFF:
            raise RenderEvidenceError(f"jpeg: expected marker at {pos:#x}")
        while pos + 1 < len(data) and data[pos + 1] == 0xFF:
            pos += 1
        marker = data[pos + 1]
        pos += 2
        if marker == 0xD9:
            break
        if marker == 0xD8 or 0xD0 <= marker <= 0xD7:
            continue
        if pos + 2 > len(data):
            raise RenderEvidenceError("jpeg: truncated marker")
        length = struct.unpack_from(">H", data, pos)[0]
        if length < 2 or pos + length > len(data):
            raise RenderEvidenceError("jpeg: malformed segment length")
        seg = data[pos + 2:pos + length]
        pos += length
        if marker == 0xDB:
            k = 0
            while k < len(seg):
                pq = seg[k] >> 4
                tq = seg[k] & 15
                k += 1
                if pq == 0:
                    if k + 64 > len(seg):
                        raise RenderEvidenceError("jpeg: truncated DQT")
                    quant[tq] = list(seg[k:k + 64])
                    k += 64
                elif pq == 1:
                    if k + 128 > len(seg):
                        raise RenderEvidenceError("jpeg: truncated DQT")
                    quant[tq] = list(struct.unpack(">64H", seg[k:k + 128]))
                    k += 128
                else:
                    raise RenderEvidenceError(f"jpeg: bad DQT precision {pq}")
        elif marker == 0xC4:
            k = 0
            while k < len(seg):
                if k + 17 > len(seg):
                    raise RenderEvidenceError("jpeg: truncated DHT")
                tc = seg[k] >> 4
                th = seg[k] & 15
                k += 1
                counts = list(seg[k:k + 16])
                k += 16
                total = sum(counts)
                if k + total > len(seg):
                    raise RenderEvidenceError("jpeg: truncated DHT symbols")
                symbols = list(seg[k:k + total])
                k += total
                huff[(tc, th)] = _jpeg_build_huffman(counts, symbols)
        elif marker == 0xC2:
            if len(seg) < 6:
                raise RenderEvidenceError("jpeg: truncated SOF2")
            precision, height, width, ncomp = struct.unpack_from(">BHHB", seg, 0)
            if precision != 8:
                raise RenderEvidenceError(f"jpeg: unsupported precision {precision}")
            comps = []
            for c in range(ncomp):
                off = 6 + 3 * c
                if off + 3 > len(seg):
                    raise RenderEvidenceError("jpeg: truncated SOF2 components")
                cid, samp, tq = seg[off], seg[off + 1], seg[off + 2]
                comps.append({"id": cid, "h": samp >> 4, "v": samp & 15, "tq": tq})
            sof = {"width": width, "height": height, "components": comps}
        elif marker == 0xDD:
            if len(seg) < 2:
                raise RenderEvidenceError("jpeg: truncated DRI")
            restart_interval = struct.unpack_from(">H", seg, 0)[0]
        elif marker == 0xDA:
            if len(seg) < 1:
                raise RenderEvidenceError("jpeg: truncated SOS")
            ns = seg[0]
            if len(seg) < 1 + 2 * ns + 3:
                raise RenderEvidenceError("jpeg: truncated SOS scan header")
            scan_comps = []
            for c in range(ns):
                cid = seg[1 + 2 * c]
                tdta = seg[2 + 2 * c]
                scan_comps.append({"id": cid, "td": tdta >> 4, "ta": tdta & 15})
            ss, se, ahal = seg[1 + 2 * ns:4 + 2 * ns]
            ah, al = ahal >> 4, ahal & 15
            segments = []
            cur = bytearray()
            p = pos
            while p < len(data):
                byte = data[p]
                if byte == 0xFF:
                    if p + 1 >= len(data):
                        break
                    nxt = data[p + 1]
                    if nxt == 0x00:
                        cur.append(0xFF)
                        p += 2
                        continue
                    if 0xD0 <= nxt <= 0xD7:
                        segments.append(bytes(cur))
                        cur = bytearray()
                        p += 2
                        continue
                    break
                cur.append(byte)
                p += 1
            segments.append(bytes(cur))
            pos = p
            dc_tables = {}
            for entry in scan_comps:
                table = huff.get((0, entry["td"]))
                if table is not None:
                    dc_tables[entry["id"]] = table
            scans.append({
                "comps": scan_comps, "ss": ss, "se": se,
                "ah": ah, "al": al, "segments": segments,
                "dc_tables": dc_tables,
            })
        elif marker in (0xC0, 0xC1, 0xC3, 0xC5, 0xC6, 0xC7,
                        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            raise RenderEvidenceError(
                f"jpeg: unsupported SOF marker {marker:#x} in progressive stream")
    if sof is None:
        raise RenderEvidenceError("jpeg: missing SOF2")
    width = sof["width"]
    height = sof["height"]
    comps = sof["components"]
    if not comps:
        raise RenderEvidenceError("jpeg: no components")
    if len(comps) not in (1, 3):
        raise RenderEvidenceError("jpeg: two-component colour is unsupported")
    hmax = max(c["h"] for c in comps)
    vmax = max(c["v"] for c in comps)
    if hmax < 1 or vmax < 1:
        raise RenderEvidenceError("jpeg: invalid sampling factors")
    mcu_cols = (width + 8 * hmax - 1) // (8 * hmax)
    mcu_rows = (height + 8 * vmax - 1) // (8 * vmax)
    by_id = {}
    for c in comps:
        if c["tq"] not in quant:
            raise RenderEvidenceError(f"jpeg: quantization table {c['tq']} missing")
        by_id[c["id"]] = c
        c["bw"] = (width * c["h"] + 8 * hmax - 1) // (8 * hmax)
        c["bh"] = (height * c["v"] + 8 * vmax - 1) // (8 * vmax)
        c["plane"] = [0] * (c["bw"] * c["bh"])
    for scan in scans:
        if scan["ss"] != 0 or scan["se"] != 0:
            continue
        scan_comps = scan["comps"]
        if not scan_comps:
            continue
        try:
            c_list = [by_id[entry["id"]] for entry in scan_comps]
        except KeyError as exc:
            raise RenderEvidenceError(
                f"jpeg: scan references unknown component {exc}") from exc
        segments = scan["segments"]
        if not any(segments):
            raise RenderEvidenceError("jpeg: empty entropy stream")
        readers = [_JpegBits(seg) for seg in segments]
        interleaved = len(c_list) > 1
        if interleaved:
            total_units = mcu_cols * mcu_rows
        else:
            total_units = c_list[0]["bw"] * c_list[0]["bh"]
        if total_units <= 0:
            raise RenderEvidenceError("jpeg: empty progressive scan grid")
        units_per_segment = restart_interval if restart_interval > 0 else total_units

        def blocks():
            if interleaved:
                for unit in range(total_units):
                    mx = unit % mcu_cols
                    my = unit // mcu_cols
                    for entry, comp in zip(scan_comps, c_list):
                        for ly in range(comp["v"]):
                            for lx in range(comp["h"]):
                                bx = mx * comp["h"] + lx
                                by = my * comp["v"] + ly
                                if bx < comp["bw"] and by < comp["bh"]:
                                    yield unit, entry, comp, by * comp["bw"] + bx
            else:
                comp = c_list[0]
                entry = scan_comps[0]
                for unit in range(total_units):
                    yield unit, entry, comp, unit

        if scan["ah"] == 0:
            predictors = {}
            last_segment = {}
            for unit, entry, comp, index in blocks():
                seg_index = unit // units_per_segment
                if seg_index >= len(readers):
                    raise RenderEvidenceError("jpeg: restart segments shorter than MCU count")
                if last_segment.get(comp["id"]) != seg_index:
                    predictors[comp["id"]] = 0
                    last_segment[comp["id"]] = seg_index
                table = scan["dc_tables"].get(entry["id"])
                if table is None:
                    raise RenderEvidenceError("jpeg: DC huffman table missing")
                size = _jpeg_decode_huff(readers[seg_index], table)
                diff = _jpeg_extend(readers[seg_index].read_bits(size), size) if size else 0
                predictors[comp["id"]] += diff
                comp["plane"][index] = predictors[comp["id"]] << scan["al"]
        else:
            for unit, entry, comp, index in blocks():
                seg_index = unit // units_per_segment
                if seg_index >= len(readers):
                    raise RenderEvidenceError("jpeg: restart segments shorter than MCU count")
                if readers[seg_index].read_bit():
                    comp["plane"][index] |= 1 << scan["al"]
    first = comps[0]
    out_w, out_h = first["bw"], first["bh"]
    if out_w <= 0 or out_h <= 0:
        raise RenderEvidenceError("jpeg: empty output grid")

    def sample_comp(c, bx, by):
        if c is first:
            index = by * c["bw"] + bx
        else:
            cx = min(c["bw"] - 1, (bx * c["h"]) // max(1, first["h"]))
            cy = min(c["bh"] - 1, (by * c["v"]) // max(1, first["v"]))
            index = cy * c["bw"] + cx
        return _clamp_round(c["plane"][index] * quant[c["tq"]][0] / 8.0 + 128.0)

    out = bytearray(out_w * out_h * 3)
    for by in range(out_h):
        for bx in range(out_w):
            y = sample_comp(first, bx, by)
            if len(comps) >= 3:
                cb = sample_comp(comps[1], bx, by)
                cr = sample_comp(comps[2], bx, by)
                r = _clamp_round(y + 1.402 * (cr - 128))
                g = _clamp_round(y - 0.344136 * (cb - 128) - 0.714136 * (cr - 128))
                b = _clamp_round(y + 1.772 * (cb - 128))
            else:
                r = g = b = y
            off = (by * out_w + bx) * 3
            out[off] = r
            out[off + 1] = g
            out[off + 2] = b
    return width, height, out_w, out_h, bytes(out)


def _decode_webp(raw):
    if not isinstance(raw, (bytes, bytearray)):
        raise RenderEvidenceError("webp: bytes required")
    raw = bytes(raw)
    if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        raise RenderEvidenceError("webp: missing RIFF/WEBP signature")
    try:
        import io
        from PIL import Image
    except Exception as exc:
        raise RenderEvidenceError(f"webp: PIL.Image unavailable: {exc}") from exc
    try:
        with Image.open(io.BytesIO(raw)) as img:
            if (img.format or "").upper() != "WEBP":
                raise RenderEvidenceError(
                    f"webp: unexpected decoded format {img.format!r}")
            img.load()
            rgb = img.convert("RGB")
            width, height = rgb.size
            pixels = rgb.tobytes()
    except RenderEvidenceError:
        raise
    except Exception as exc:
        raise RenderEvidenceError(f"webp: decode failed: {exc}") from exc
    if width <= 0 or height <= 0 or len(pixels) != width * height * 3:
        raise RenderEvidenceError(
            f"webp: invalid decoded image dimensions {width}x{height}")
    return width, height, 3, pixels


def decode_image(data):
    """Decode PNG, JPEG, or WebP bytes to a uniform dict.

    Returns `{"kind": "png"|"jpeg"|"webp", "size": (orig_w, orig_h), "image": (w,h,bpp,bytes)}`.
    JPEG yields its DC thumbnail grid while `size` keeps the original frame size
    (used for aspect/fit geometry).
    """
    if not isinstance(data, (bytes, bytearray)):
        raise RenderEvidenceError("image: bytes required")
    raw = bytes(data)
    if raw[:8] == PNG_MAGIC:
        w, h, bpp, pixels = decode_png(raw)
        return {"kind": "png", "size": (w, h), "image": (w, h, bpp, pixels)}
    if raw[:3] == b"\xff\xd8\xff":
        w, h, tw, th, pixels = decode_jpeg_dc(raw)
        return {"kind": "jpeg", "size": (w, h), "image": (tw, th, 3, pixels)}
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        w, h, bpp, pixels = _decode_webp(raw)
        return {"kind": "webp", "size": (w, h), "image": (w, h, bpp, pixels)}
    raise RenderEvidenceError("image: unsupported format (PNG, JPEG, or WebP required)")


# ---------------------------------------------------------------------------
# Frame statistics (near-black / near-uniform gates)
# ---------------------------------------------------------------------------

def _stats_from_image(image, mask_rects=(), region=None):
    width, height, bpp, data = image
    x0, y0, x1, y1 = region if region is not None else (0, 0, width, height)
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(width, x1)
    y1 = min(height, y1)
    rw = x1 - x0
    rh = y1 - y0
    if rw <= 0 or rh <= 0:
        raise RenderEvidenceError(f"frame_stats: empty region {(x0, y0, x1, y1)}")
    total_px = rw * rh
    step = max(1, total_px // SAMPLE_BUDGET)
    mask = tuple(tuple(rect) for rect in (mask_rects or ()))
    dark = lit = total = 0
    luma_sum = 0
    colours = set()
    for index in range(0, total_px, step):
        x = x0 + index % rw
        y = y0 + index // rw
        if mask and any(mx0 <= x < mx1 and my0 <= y < my1
                        for (mx0, my0, mx1, my1) in mask):
            continue
        r, g, b = _rgb_at(width, bpp, data, x, y)
        luma = (r * 299 + g * 587 + b * 114) // 1000
        if luma < DARK_LUMA:
            dark += 1
        if r + g + b > LIT_RGB_SUM:
            lit += 1
        colours.add((r, g, b))
        luma_sum += luma
        total += 1
    if total == 0:
        raise RenderEvidenceError("frame_stats: every sampled pixel is masked out")
    dark_fraction = dark / total
    lit_fraction = lit / total
    near_black = (dark_fraction >= NEAR_BLACK_DARK_FRACTION
                  and lit_fraction < NEAR_BLACK_LIT_FRACTION)
    near_uniform = len(colours) <= UNIFORM_MAX_COLOURS
    return {
        "width": width,
        "height": height,
        "size": (width, height),
        "mean": round(luma_sum / total, 2),
        "dark_fraction": round(dark_fraction, 4),
        "lit_fraction": round(lit_fraction, 4),
        "unique_colors": len(colours),
        "near_black": bool(near_black),
        "near_uniform": bool(near_uniform),
        "visible": bool(not near_black and not near_uniform),
    }


def frame_stats(path, mask_rects=()):
    """Sample stats for a PNG frame; `mask_rects` excludes host keypad rects."""
    raw = Path(path).read_bytes()
    decoded = decode_image(raw)
    if decoded["kind"] != "png":
        raise RenderEvidenceError("frame_stats: frame must be a PNG screenshot")
    stats = _stats_from_image(decoded["image"], mask_rects=mask_rects)
    stats["path"] = str(path)
    return stats


# ---------------------------------------------------------------------------
# Asset matching (downsampled grid: luma correlation + colour histogram + RGB)
# ---------------------------------------------------------------------------

def fit_region(frame_size, asset_size):
    """Centered `contain` rectangle: the `Viewport::fit` geometry."""
    fw, fh = int(frame_size[0]), int(frame_size[1])
    aw, ah = int(asset_size[0]), int(asset_size[1])
    if fw <= 0 or fh <= 0 or aw <= 0 or ah <= 0:
        raise RenderEvidenceError(f"fit_region: bad sizes {frame_size} {asset_size}")
    scale = min(fw / aw, fh / ah)
    rw = max(1, min(fw, int(round(aw * scale))))
    rh = max(1, min(fh, int(round(ah * scale))))
    x0 = (fw - rw) // 2
    y0 = (fh - rh) // 2
    return (x0, y0, x0 + rw, y0 + rh)


def _candidate_regions(frame_size, asset_size, region=None):
    fw, fh = frame_size
    aw, ah = asset_size
    if region is not None:
        x0, y0, x1, y1 = (int(v) for v in region)
        if not (0 <= x0 < x1 <= fw and 0 <= y0 < y1 <= fh):
            raise RenderEvidenceError(
                f"match_asset: region {region} outside frame {frame_size}")
        return [("explicit", (x0, y0, x1, y1))]
    fit = fit_region((fw, fh), (aw, ah))
    candidates = [("fit", fit)]
    fx0, fy0, fx1, fy1 = fit
    small_w = max(1, int(round((fx1 - fx0) * 0.75)))
    small_h = max(1, int(round((fy1 - fy0) * 0.75)))
    sx0 = (fw - small_w) // 2
    sy0 = (fh - small_h) // 2
    candidates.append(("fit-0.75", (sx0, sy0, sx0 + small_w, sy0 + small_h)))
    candidates.append(("stretch", (0, 0, fw, fh)))
    return candidates


def _sample_axis(low, high):
    if high <= low:
        high = low + 1
    first = low + (high - low) // 4
    second = low + (3 * (high - low)) // 4
    return (min(first, high - 1), min(second, high - 1))


def _sample_grid(image, region, grid_w, grid_h):
    width, height, bpp, data = image
    x0, y0, x1, y1 = region
    rw = max(1, x1 - x0)
    rh = max(1, y1 - y0)
    cells = []
    for gy in range(grid_h):
        ya = y0 + (gy * rh) // grid_h
        yb = y0 + ((gy + 1) * rh) // grid_h
        ys = _sample_axis(ya, yb)
        for gx in range(grid_w):
            xa = x0 + (gx * rw) // grid_w
            xb = x0 + ((gx + 1) * rw) // grid_w
            xs = _sample_axis(xa, xb)
            sr = sg = sb = 0
            for y in ys:
                for x in xs:
                    r, g, b = _rgb_at(width, bpp, data, x, y)
                    sr += r
                    sg += g
                    sb += b
            cells.append((sr / 4.0, sg / 4.0, sb / 4.0))
    return cells


def _grid_score(asset_grid, frame_grid):
    n = len(asset_grid)
    if n == 0 or n != len(frame_grid):
        raise RenderEvidenceError("match_asset: empty comparison grid")
    al = [0.299 * r + 0.587 * g + 0.114 * b for (r, g, b) in asset_grid]
    fl = [0.299 * r + 0.587 * g + 0.114 * b for (r, g, b) in frame_grid]
    ma = sum(al) / n
    mf = sum(fl) / n
    va = sum((x - ma) ** 2 for x in al)
    vf = sum((x - mf) ** 2 for x in fl)
    if va < 1e-9 or vf < 1e-9:
        if va < 1e-9 and vf < 1e-9 and abs(ma - mf) < 12.0:
            luma_corr = 1.0
        else:
            luma_corr = 0.0
    else:
        cov = sum((a - ma) * (f - mf) for a, f in zip(al, fl))
        luma_corr = max(0.0, min(1.0, cov / math.sqrt(va * vf)))
    mad = sum(abs(ar - fr) + abs(ag - fg) + abs(ab - fb)
              for (ar, ag, ab), (fr, fg, fb) in zip(asset_grid, frame_grid))
    mad /= 3.0 * n
    color_sim = max(0.0, min(1.0, 1.0 - mad / 128.0))

    def quant(rgb):
        r, g, b = rgb
        return ((int(r) >> 5) << 6) | ((int(g) >> 5) << 3) | (int(b) >> 5)

    ha = {}
    hf = {}
    for cell in asset_grid:
        key = quant(cell)
        ha[key] = ha.get(key, 0) + 1
    for cell in frame_grid:
        key = quant(cell)
        hf[key] = hf.get(key, 0) + 1
    hist_sim = sum(min(ha.get(k, 0), hf.get(k, 0)) for k in set(ha) | set(hf)) / n
    score = 0.45 * luma_corr + 0.30 * color_sim + 0.25 * hist_sim
    score = max(0.0, min(1.0, score))
    return round(score, 4), {
        "luma_corr": round(luma_corr, 4),
        "color_sim": round(color_sim, 4),
        "hist_sim": round(hist_sim, 4),
        "mad": round(mad, 2),
    }


def match_asset(frame_path, asset_png_bytes, region=None,
                threshold=DEFAULT_MATCH_THRESHOLD, mask_rects=()):
    """Score how well a screenshot matches an expected asset.

    `asset_png_bytes` accepts PNG, JPEG, or WebP bytes (the SRPG title
    background is JPEG in the retail pool; WebView titles may be WebP). When `region` is omitted the
    centered `Viewport::fit` rectangle is tried first, then a 75% centered
    canvas and a full-frame stretch; the best score wins. Verdict requires
    `score >= threshold` and a region that is neither near-black nor uniform.
    """
    raw = Path(frame_path).read_bytes()
    frame = decode_image(raw)
    if frame["kind"] != "png":
        raise RenderEvidenceError("match_asset: frame must be a PNG screenshot")
    asset = decode_image(asset_png_bytes)
    fw, fh = frame["size"]
    aw, ah = asset["size"]
    frame_image = frame["image"]
    asset_image = asset["image"]
    grid_w = GRID_COLUMNS
    grid_h = max(4, min(64, int(round(grid_w * ah / aw))))
    asset_grid = _sample_grid(asset_image,
                              (0, 0, asset_image[0], asset_image[1]),
                              grid_w, grid_h)
    best = None
    for label, rect in _candidate_regions((fw, fh), (aw, ah), region):
        frame_grid = _sample_grid(frame_image, rect, grid_w, grid_h)
        score, metrics = _grid_score(asset_grid, frame_grid)
        region_stats = _stats_from_image(frame_image, mask_rects=mask_rects,
                                         region=rect)
        candidate = {
            "label": label,
            "region": rect,
            "score": score,
            "metrics": metrics,
            "region_stats": region_stats,
        }
        if best is None or score > best["score"]:
            best = candidate
    overall_stats = _stats_from_image(frame_image, mask_rects=mask_rects)
    region_stats = best["region_stats"]
    passed = bool(best["score"] >= float(threshold) and region_stats["visible"])
    detail = (
        f"score={best['score']:.4f} threshold={float(threshold):.2f} "
        f"region={best['region']} ({best['label']}) "
        f"luma_corr={best['metrics']['luma_corr']:.3f} "
        f"hist={best['metrics']['hist_sim']:.3f} "
        f"colour={best['metrics']['color_sim']:.3f} "
        f"near_black={region_stats['near_black']} "
        f"near_uniform={region_stats['near_uniform']}")
    return {
        "score": best["score"],
        "passed": passed,
        "threshold": float(threshold),
        "region": best["region"],
        "region_label": best["label"],
        "metrics": best["metrics"],
        "frame_stats": overall_stats,
        "region_stats": region_stats,
        "near_black": bool(region_stats["near_black"]),
        "near_uniform": bool(region_stats["near_uniform"]),
        "detail": detail,
    }


# ---------------------------------------------------------------------------
# SRTS v10 parser (mirrors crysirror-srpgstudio/src/archive/srts.rs)
# ---------------------------------------------------------------------------

def _u16_at(data, offset, field):
    if offset + 2 > len(data):
        raise RenderEvidenceError(f"srts: {field} at {offset:#x} past end")
    return struct.unpack_from("<H", data, offset)[0]


def _u32_at(data, offset, field):
    if offset + 4 > len(data):
        raise RenderEvidenceError(f"srts: {field} at {offset:#x} past end")
    return struct.unpack_from("<I", data, offset)[0]


def _sniff_media_kind(payload):
    if payload.startswith(PNG_MAGIC):
        return "png"
    if payload.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if payload.startswith(b"OggS"):
        return "ogg"
    if len(payload) >= 12 and payload[:4] == b"RIFF" and payload[8:12] == b"WAVE":
        return "wav"
    if payload.startswith(b"ID3") or (len(payload) >= 2 and payload[0] == 0xFF
                                      and payload[1] & 0xE0 == 0xE0):
        return "mp3"
    return None


def srts_records(data):
    """Parse an SRTS v10 image; returns `logical_size`, `pools` and `records`.

    Layout per `crates/crysirror-srpgstudio/src/archive/srts.rs`: magic/version/
    logical size at 0..0x0C, 33 pool pointers (A 16 at 0x0C, B 2 at 0x4C, C 15
    at 0x54); each pool table is `u32 count` + `count` relative `u32` record
    offsets; each record is `u32 name_len` + UTF-16LE name + `u32 id` +
    `u32 flag` + `u16 parts` + `u16 pad` + `u32 len[parts]` + payloads.
    """
    if not isinstance(data, (bytes, bytearray)):
        raise RenderEvidenceError("srts: bytes required")
    data = bytes(data)
    if len(data) < SRTS_MIN_HEADER_LEN:
        raise RenderEvidenceError(
            f"srts: header truncated: {len(data)} bytes is shorter than "
            f"{SRTS_MIN_HEADER_LEN}")
    if data[:4] != SRTS_MAGIC:
        raise RenderEvidenceError("srts: magic is not SRTS")
    version = _u32_at(data, 4, "version")
    if version != SRTS_VERSION:
        raise RenderEvidenceError(
            f"srts: unsupported version {version} (expected {SRTS_VERSION})")
    logical_size = _u32_at(data, 8, "logical size")
    limit = logical_size
    if limit > len(data):
        raise RenderEvidenceError(
            f"srts: logical size {logical_size:#x} exceeds file length {len(data):#x}")
    if limit < SRTS_MIN_HEADER_LEN:
        raise RenderEvidenceError(
            f"srts: logical size {logical_size:#x} below header {SRTS_MIN_HEADER_LEN:#x}")
    pools = []
    records = []
    pool_index = 0
    for set_name, base, slots in SRTS_POOL_SETS:
        for slot in range(slots):
            field = base + 4 * slot
            offset = _u32_at(data, field, "pool pointer")
            if offset + 4 > limit:
                raise RenderEvidenceError(
                    f"srts: pool pointer at header {field:#04x} (set {set_name} "
                    f"slot {slot}) = {offset:#x} is beyond logical size {logical_size:#x}")
            count = _u32_at(data, offset, "pool record count")
            table_end = offset + 4 + 4 * count
            if table_end > limit:
                raise RenderEvidenceError(
                    f"srts: pool {pool_index} record count {count} at {offset:#x} "
                    f"runs past logical size {logical_size:#x}")
            record_start = len(records)
            previous_end = table_end
            for entry in range(count):
                relative = _u32_at(data, offset + 4 + 4 * entry, "pool record offset")
                record_offset = offset + relative
                if not (table_end <= record_offset <= limit):
                    raise RenderEvidenceError(
                        f"srts: pool {pool_index} entry {entry} = {relative:#x} "
                        f"addresses {record_offset:#x}, outside "
                        f"[{table_end:#x}, {logical_size:#x}]")
                if record_offset < previous_end:
                    raise RenderEvidenceError(
                        f"srts: pool {pool_index} entry {entry} starts at "
                        f"{record_offset:#x}, overlapping previous end {previous_end:#x}")
                name_len = _u32_at(data, record_offset, "record name length")
                if name_len % 2 != 0 or name_len > SRTS_MAX_NAME_BYTES:
                    raise RenderEvidenceError(
                        f"srts: record at {record_offset:#x} declares a {name_len}-byte "
                        "name, not a bounded UTF-16LE length")
                name_start = record_offset + 4
                name_end = name_start + name_len
                if name_end + SRTS_RECORD_TAIL_LEN > limit:
                    raise RenderEvidenceError(
                        f"srts: record at {record_offset:#x} name overruns logical "
                        f"size {limit:#x}")
                raw_name = data[name_start:name_end]
                try:
                    name_text = raw_name.decode("utf-16le")
                except UnicodeDecodeError as exc:
                    raise RenderEvidenceError(
                        f"srts: record at {record_offset:#x} name is not valid "
                        f"UTF-16LE: {exc}") from exc
                nul = name_text.find("\x00")
                if nul >= 0:
                    name_text = name_text[:nul]
                record_id = _u32_at(data, name_end, "record id")
                flag = _u32_at(data, name_end + 4, "record flag")
                part_count = _u16_at(data, name_end + 8, "record division count")
                if part_count > SRTS_MAX_PARTS:
                    raise RenderEvidenceError(
                        f"srts: record at {record_offset:#x} declares {part_count} "
                        f"divisions, above the {SRTS_MAX_PARTS} bound")
                lengths_start = name_end + SRTS_RECORD_TAIL_LEN
                payload_offset = lengths_start + 4 * part_count
                if payload_offset > limit:
                    raise RenderEvidenceError(
                        f"srts: record at {record_offset:#x} division lengths overrun "
                        f"logical size {logical_size:#x}")
                parts = []
                cursor = payload_offset
                for division in range(part_count):
                    part_len = _u32_at(data, lengths_start + 4 * division,
                                       "record division length")
                    part_end = cursor + part_len
                    if part_end > limit:
                        raise RenderEvidenceError(
                            f"srts: record at {record_offset:#x} division {division} "
                            f"of {part_len} bytes at {cursor:#x} overruns logical "
                            f"size {logical_size:#x}")
                    kind = _sniff_media_kind(data[cursor:part_end])
                    if kind is None:
                        raise RenderEvidenceError(
                            f"srts: pool {pool_index} record {entry} division "
                            f"{division} at {cursor:#x} has an unrecognised payload "
                            "signature")
                    parts.append({"offset": cursor, "len": part_len, "kind": kind})
                    cursor = part_end
                records.append({
                    "pool_set": set_name,
                    "slot": slot,
                    "index": entry,
                    "id": record_id,
                    "flag": flag,
                    "name": name_text,
                    "parts": parts,
                })
                previous_end = cursor
            pools.append({
                "pool_set": set_name,
                "slot": slot,
                "offset": offset,
                "record_count": count,
                "record_start": record_start,
                "record_end": len(records),
            })
            pool_index += 1
    return {"logical_size": logical_size, "pools": pools, "records": records}


def srts_slot_records(parsed, pool_set, slot):
    """Records of one pool slot from `srts_records()` output."""
    pool = next((entry for entry in parsed["pools"]
                 if entry["pool_set"] == pool_set and entry["slot"] == slot), None)
    if pool is None:
        raise RenderEvidenceError(f"srts: pool set {pool_set} slot {slot} not present")
    return parsed["records"][pool["record_start"]:pool["record_end"]]


def srts_payload(data, part):
    """Slice one division payload out of the original SRTS bytes."""
    offset = int(part["offset"])
    length = int(part["len"])
    if offset < 0 or length < 0 or offset + length > len(data):
        raise RenderEvidenceError(
            f"srts: payload [{offset:#x}, {offset + length:#x}) outside {len(data)} bytes")
    return bytes(data[offset:offset + length])


def srpgstudio_expected_assets(game_dir):
    """Derive SRPG Studio title expectations from the retail runtime.rts.

    `scene table titleback` addresses `runtime.rts` PoolSet A slot 11 record 0
    (`风景`, 640x480 baseline JPEG in this copy). PoolSet C slot 10 record 0
    (`手型光标`) is carried as optional metadata (`step=None`, not gate-required).
    Parse/decode failures raise `RenderEvidenceError` by name.
    """
    root = Path(game_dir)
    rts = root / "runtime.rts"
    if not rts.is_file():
        raise RenderEvidenceError(f"srpgstudio: runtime.rts not found under {root}")
    try:
        data = rts.read_bytes()
    except OSError as exc:
        raise RenderEvidenceError(f"srpgstudio: cannot read {rts}: {exc}") from exc
    parsed = srts_records(data)
    slot_a = srts_slot_records(parsed, "A", 11)
    if not slot_a:
        raise RenderEvidenceError(
            "srpgstudio: runtime.rts PoolSet A slot 11 declares no records "
            "(titleback asset missing)")
    record = slot_a[0]
    if not record["parts"]:
        raise RenderEvidenceError(
            f"srpgstudio: PoolSet A slot 11 record 0 ({record['name']}) has no division")
    part = record["parts"][0]
    payload = srts_payload(data, part)
    decoded = decode_image(payload)
    assets = {
        "title-background": {
            "step": "title",
            "name": record["name"],
            "pool_set": "A",
            "slot": 11,
            "record": 0,
            "kind": decoded["kind"],
            "size": decoded["size"],
            "bytes": payload,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "required": True,
        }
    }
    slot_c = srts_slot_records(parsed, "C", 10)
    if slot_c and slot_c[0]["parts"]:
        cursor_rec = slot_c[0]
        cursor_payload = srts_payload(data, cursor_rec["parts"][0])
        cursor_decoded = decode_image(cursor_payload)
        assets["title-menu-cursor"] = {
            "step": None,
            "name": cursor_rec["name"],
            "pool_set": "C",
            "slot": 10,
            "record": 0,
            "kind": cursor_decoded["kind"],
            "size": cursor_decoded["size"],
            "bytes": cursor_payload,
            "sha256": hashlib.sha256(cursor_payload).hexdigest(),
            "required": False,
        }
    return {
        "engine": "srpgstudio",
        "status": "available",
        "source": str(rts),
        "runtime_rts": str(rts),
        "assets": assets,
    }


RGSS_ENGINES = ("rgss1", "rgss2", "rgss3")
WEBVIEW_DERIVED_ENGINES = ("rmmv", "rmmz", "electron", "nwjs")
CARRYOVER_ENGINES = ("aoi", "pasture", "artemis", "bishop", "willplus")
HARD_DERIVED_ENGINES = ("qlie", "krkr", "reallive", "malie", "siglus")
DERIVED_RESOURCE_ENGINES = (
    ("srpgstudio", "godot")
    + CARRYOVER_ENGINES
    + HARD_DERIVED_ENGINES
    + RGSS_ENGINES
    + WEBVIEW_DERIVED_ENGINES
)

_COMMON_IMAGE_EXTS = frozenset(("png", "jpg", "jpeg", "bmp", "webp", "psd"))
_COMMON_AUDIO_EXTS = frozenset(("ogg", "wav", "mp3", "flac", "opus"))
_COMMON_VIDEO_EXTS = frozenset(("avi", "ogv", "mp4", "mpg", "mpeg", "wmv", "webm", "mkv"))
_COMMON_FONT_EXTS = frozenset(("ttf", "otf", "ttc"))
_ASF_VIDEO_GUID = b"\x30\x26\xb2\x75\x8e\x66\xcf\x11\xa6\xd9\x00\xaa\x00\x62\xce\x6c"
_PASTURE_SYSTEM_DAT_BYTES = 261 * 4
_ARTEMIS_PF8_MAGIC = b"pf8"
_ARTEMIS_PF8_HEADER_LEN = 11
_ARTEMIS_PF8_PAD_LEN = 20
_ARTEMIS_PF8_AUX_PREFIX = 8
_ARTEMIS_PF8_MAX_ENTRIES = 1 << 20
_BISHOP_BSA_NAMES_LIMIT = 16 << 20
_BISHOP_BSG_SIG = b"BSS-Graphics\x00"
_BISHOP_BSC_SIG = b"BSS-Composition\x00"
_WILLPLUS_MAX_ENTRIES = 200_000
_AOI_TITLE_CANDIDATES = ("tit_a00.iph", "tit_b00.iph", "tit_b01.iph", "logoani.iph")
_AOI_LOOSE_SUBDIRS = frozenset((
    "bgm", "se", "voice", "sound", "movie", "movies", "video", "font", "fonts",
))
_WILLPLUS_LOOSE_SUBDIRS = frozenset((
    "bgm", "se", "voice", "sound", "movie", "movies", "video", "font", "fonts",
))
_PASTURE_AUDIO_SUBDIRS = frozenset(("sound", "bgm", "se", "voice"))
_PASTURE_EXTRA_SUBDIRS = frozenset(("movie", "movies", "video", "font", "fonts"))
_ARTEMIS_CSV_TITLE_RE = re.compile(
    r'\[\s*["\']bg["\']\s*\]\s*=\s*\{[^}]*?\bfile\s*=\s*["\']([^"\']+)["\']'
)
_ARTEMIS_CSV_BRACKET_RE = re.compile(
    r'\btitle\s*=\s*\{\s*\[\[([^\]]+)\]\]', re.DOTALL
)
_QLIE_PACK_MAGIC = b"FilePackVer3.0\x00\x00"
_QLIE_PACK_V31_MAGIC = b"FilePackVer3.1\x00\x00"
_QLIE_MAX_PACK_ENTRIES = 1_000_000
_QLIE_MAX_ENTRY_SIZE = 1 << 30
_QLIE_KEY_BYTES = 1024
_QLIE_IMAGE_EXTS = _COMMON_IMAGE_EXTS | frozenset(("b",))
_QLIE_LOOSE_SKIP_DIRS = frozenset(("savedata", "save", "saves", "dll", "__pycache__"))
_KRKR_XP3_MAGIC = b"XP3\r\n \n\x1a\x8bg\x01"
_KRKR_MAX_INDEX_BYTES = 64 * 1024 * 1024
_KRKR_IMAGE_EXTS = _COMMON_IMAGE_EXTS | frozenset(("tlg", "ma", "gif"))
_KRKR_LOOSE_SKIP_DIRS = frozenset(("savedata", "save", "saves", "__pycache__"))
_QLIE_ABMP_IMAGE_KINDS = {0: "bmp", 1: "jpg", 2: "png", 3: "png", 4: "m", 5: "argb", 6: "b", 7: "ogv", 8: "mdl"}


def _ext_lower(name):
    dot = name.rfind(".")
    if dot < 0 or dot == len(name) - 1:
        return ""
    return name[dot + 1:].lower()


def _read_file_head(path, size=16):
    try:
        with open(path, "rb") as handle:
            return handle.read(size)
    except OSError as exc:
        raise RenderEvidenceError(f"cannot read {path}: {exc}") from exc


def _read_file_slice(path, offset, size, label):
    try:
        with open(path, "rb") as handle:
            handle.seek(offset)
            raw = handle.read(size)
    except OSError as exc:
        raise RenderEvidenceError(f"{label}: cannot read {path}: {exc}") from exc
    if len(raw) != size:
        raise RenderEvidenceError(
            f"{label}: read {len(raw)} bytes at {offset}, expected {size}")
    return raw


def _sniff_video_format(header):
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"AVI ":
        return "avi"
    if len(header) >= 16 and header[:16] == _ASF_VIDEO_GUID:
        return "wmv"
    if len(header) >= 4 and header[:4] in (b"\x00\x00\x01\xba", b"\x00\x00\x01\xb3"):
        return "mpg"
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "mp4"
    if len(header) >= 4 and header[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    return None


def _encode_png_rgb(width, height, rgb_bytes):
    expected_len = width * height * 3
    if width <= 0 or height <= 0 or len(rgb_bytes) != expected_len:
        raise RenderEvidenceError(
            f"png encode size mismatch: {width}x{height} got {len(rgb_bytes)} bytes")
    stride = width * 3
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        src = y * stride
        dst = y * (stride + 1)
        raw[dst] = 0
        raw[dst + 1:dst + 1 + stride] = rgb_bytes[src:src + stride]

    def _chunk(tag, payload):
        body = tag + payload
        return (struct.pack(">I", len(payload)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    return (
        PNG_MAGIC
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 1))
        + _chunk(b"IEND", b"")
    )


def _make_resource_entry(kind, name, source, record_name, fmt, byte_size,
                         sha256=None, role=None, extra=None):
    entry = {
        "kind": kind,
        "name": name,
        "source": source,
        "record_name": record_name,
        "format": fmt,
        "required": True,
        "allowed_substitutions": _resource_allowed(kind),
        "sha256": sha256,
        "bytes": int(byte_size),
    }
    if role:
        entry["role"] = role
    if extra:
        entry.update(extra)
    return entry


def _carryover_resource_doc(engine, source, resources, key_resources,
                            boundaries=None, unassigned_roles=None):
    return {
        "engine": engine,
        "status": "available",
        "source": str(source),
        "inventory_source": "derived",
        "inventory": _build_resource_inventory(resources),
        "resources": resources,
        "key_resources": dict(key_resources),
        "boundaries": list(boundaries or ()),
        "unassigned_roles": dict(unassigned_roles or {}),
    }


def _carryover_asset_doc(engine, source, assets):
    return {
        "engine": engine,
        "status": "available",
        "source": str(source),
        "assets": assets,
    }


def _xor_repeating(data, pad):
    if not data:
        return b""
    pad_len = len(pad)
    key = (pad * (len(data) // pad_len + 1))[:len(data)]
    return (int.from_bytes(data, "big") ^ int.from_bytes(key, "big")).to_bytes(
        len(data), "big")


def aoi_vfs_entries(path):
    """Parse one Aoi VFS container header and entry table (0x100/0x101/0x200)."""
    vfs_path = Path(path)
    try:
        file_size = vfs_path.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"aoi: cannot stat {vfs_path}: {exc}") from exc
    if file_size < 16:
        raise RenderEvidenceError(
            f"aoi: VFS {vfs_path.name} truncated ({file_size} bytes < 16)")
    with open(vfs_path, "rb") as handle:
        header = handle.read(16)
        if header[:2] != b"VF":
            raise RenderEvidenceError(
                f"aoi: VFS {vfs_path.name} signature {header[:2]!r} is not b'VF'")
        ver, count, stride = struct.unpack_from("<HHH", header, 2)
        if ver not in (0x100, 0x101, 0x200):
            raise RenderEvidenceError(
                f"aoi: VFS {vfs_path.name} unsupported version {ver:#06x}")
        min_stride = 18 if ver == 0x200 else 27
        if stride < min_stride:
            raise RenderEvidenceError(
                f"aoi: VFS {vfs_path.name} stride {stride} < {min_stride}")
        table_size = count * stride
        table_end = 16 + table_size
        if table_end > file_size:
            raise RenderEvidenceError(
                f"aoi: VFS {vfs_path.name} table ({count}x{stride}) runs past EOF")
        table = handle.read(table_size)
        if len(table) != table_size:
            raise RenderEvidenceError(
                f"aoi: VFS {vfs_path.name} table read truncated")
        entries = []
        if ver == 0x200:
            name_base = table_end + 8
            if name_base > file_size:
                raise RenderEvidenceError(
                    f"aoi: VFS {vfs_path.name} v200 name table past EOF")
            raw_rows = []
            min_data_off = file_size
            for index in range(count):
                at = index * stride
                name_off = struct.unpack_from("<I", table, at)[0]
                offset, size = struct.unpack_from("<II", table, at + 10)
                if offset + size > file_size:
                    raise RenderEvidenceError(
                        f"aoi: VFS {vfs_path.name} entry {index} out of bounds")
                if size > 0 and offset >= name_base:
                    min_data_off = min(min_data_off, offset)
                raw_rows.append((name_off, offset, size))
            names_len = max(0, min_data_off - name_base)
            handle.seek(name_base)
            name_buf = handle.read(names_len)
            for index, (name_off, offset, size) in enumerate(raw_rows):
                start = name_off * 2
                if start >= len(name_buf):
                    raise RenderEvidenceError(
                        f"aoi: VFS {vfs_path.name} entry {index} name offset out of range")
                pos = start
                while pos + 2 <= len(name_buf) and name_buf[pos:pos + 2] != b"\x00\x00":
                    pos += 2
                name = name_buf[start:pos].decode("utf-16-le", errors="replace")
                entries.append((name, offset, size))
        else:
            for index in range(count):
                at = index * stride
                raw_name = table[at:at + 19].split(b"\x00", 1)[0]
                try:
                    name = raw_name.decode("cp932")
                except UnicodeDecodeError:
                    name = raw_name.decode("latin-1")
                offset, size = struct.unpack_from("<II", table, at + 19)
                if offset + size > file_size:
                    raise RenderEvidenceError(
                        f"aoi: VFS {vfs_path.name} entry {index} ({name}) out of bounds")
                entries.append((name, offset, size))
    return entries


def decode_aoi_iph(data):
    """Decode one Aoi 16-bit BGR555 IPH image to `(width, height, rgb_bytes)`."""
    if (len(data) < 0x58
            or data[8:12] not in (b"IPH\x00", b"IPH ")
            or data[0x38:0x3C] != b"bmp "):
        raise RenderEvidenceError("aoi: invalid IPH header or missing bmp marker")
    width, height = struct.unpack_from("<HH", data, 0x40)
    bpp, compressed = struct.unpack_from("<HH", data, 0x50)
    if width <= 0 or height <= 0 or bpp != 16:
        raise RenderEvidenceError(
            f"aoi: unsupported IPH geometry {width}x{height} bpp={bpp}")
    pixel_count = width * height
    pos = 0x58
    if not compressed:
        needed = pixel_count * 2
        if pos + needed > len(data):
            raise RenderEvidenceError("aoi: uncompressed IPH payload truncated")
        words = struct.unpack_from(f"<{pixel_count}H", data, pos)
    else:
        words = [0] * pixel_count
        extra_len = width * 2
        limit = len(data)
        for y in range(height):
            row = y * width
            if pos >= limit:
                raise RenderEvidenceError("aoi: compressed IPH truncated at row flag")
            if data[pos] != 0:
                pos += 1
                x = row
                pixel = 0
                while True:
                    if pos >= limit:
                        raise RenderEvidenceError("aoi: compressed IPH truncated in row")
                    ctrl = data[pos]
                    pos += 1
                    if ctrl == 255:
                        break
                    if ctrl == 254:
                        if pos + 3 > limit:
                            raise RenderEvidenceError("aoi: compressed IPH truncated in run")
                        run = data[pos] + 1
                        pixel = data[pos + 1] | (data[pos + 2] << 8)
                        pos += 3
                        if x + run > pixel_count:
                            raise RenderEvidenceError("aoi: IPH run outside canvas")
                        words[x:x + run] = [pixel] * run
                        x += run
                    elif ctrl < 128:
                        if pos >= limit:
                            raise RenderEvidenceError("aoi: compressed IPH truncated in literal")
                        pixel = (ctrl << 8) | data[pos]
                        pos += 1
                        if x >= pixel_count:
                            raise RenderEvidenceError("aoi: IPH literal outside canvas")
                        words[x] = pixel
                        x += 1
                    else:
                        delta = ctrl & 127
                        r = (pixel & 0x7C00) >> 10
                        g = (pixel & 0x03E0) >> 5
                        b = pixel & 31
                        pixel = (
                            (b + (delta // 25) % 5 - 2)
                            | ((g + (delta // 5) % 5 - 2) << 5)
                            | ((r + delta % 5 - 2) << 10)
                        ) & 0xFFFF
                        if x >= pixel_count:
                            raise RenderEvidenceError("aoi: IPH delta outside canvas")
                        words[x] = pixel
                        x += 1
                    if x == pixel_count:
                        break
            else:
                pos += 1
                row_bytes = width * 2
                if pos + row_bytes > limit:
                    raise RenderEvidenceError("aoi: raw IPH scanline truncated")
                words[row:row + width] = struct.unpack_from(f"<{width}H", data, pos)
                pos += row_bytes
            if pos >= limit:
                raise RenderEvidenceError("aoi: compressed IPH truncated at alpha flag")
            if data[pos] != 0:
                pos += 1
                ex = 0
                while ex < extra_len:
                    if pos >= limit:
                        raise RenderEvidenceError("aoi: compressed IPH truncated in alpha")
                    ctrl = data[pos]
                    pos += 1
                    if ctrl == 255:
                        break
                    if ctrl >= 128:
                        if pos >= limit:
                            raise RenderEvidenceError("aoi: compressed IPH truncated in alpha run")
                        run = data[pos] + 1
                        pos += 1
                    else:
                        run = 1
                    ex += run
            else:
                pos += 2
    rgb = bytearray(pixel_count * 3)
    for idx, px in enumerate(words):
        out = idx * 3
        rgb[out] = ((px >> 10) & 31) * 255 // 31
        rgb[out + 1] = ((px >> 5) & 31) * 255 // 31
        rgb[out + 2] = (px & 31) * 255 // 31
    return width, height, bytes(rgb)


def _aoi_scan(root):
    root = Path(root)
    if not root.is_dir():
        raise RenderEvidenceError(f"aoi: game directory not found: {root}")
    vfs_files = sorted(
        (p for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".vfs"),
        key=lambda p: p.name.lower(),
    )
    if not vfs_files:
        raise RenderEvidenceError(f"aoi: no *.vfs archives found under {root}")
    resources = []
    image_locators = []
    non_media = 0
    seen = set()
    for vfs in vfs_files:
        for entry_name, offset, size in aoi_vfs_entries(vfs):
            ext = _ext_lower(entry_name)
            if ext in ("iph", "agf") or ext in _COMMON_IMAGE_EXTS:
                kind = "image"
                fmt = "jpg" if ext == "jpeg" else ext
            elif ext in ("aog", "wav", "ogg", "mp3"):
                kind = "audio"
                fmt = ext
            elif ext in _COMMON_VIDEO_EXTS:
                kind = "video"
                fmt = "mpg" if ext == "mpeg" else ext
            elif ext in _COMMON_FONT_EXTS:
                kind = "font"
                fmt = ext
            else:
                non_media += 1
                continue
            res_name = f"{vfs.name}:{entry_name}"
            if (kind, res_name) in seen:
                continue
            seen.add((kind, res_name))
            entry = _make_resource_entry(
                kind, res_name, f"{vfs.name} entry {entry_name}",
                entry_name, fmt, size)
            resources.append(entry)
            if kind == "image":
                image_locators.append((entry_name, res_name, vfs, offset, size, fmt))

    loose_candidates = []
    for item in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if item.is_file():
            loose_candidates.append(item)
        elif item.is_dir() and item.name.lower() in _AOI_LOOSE_SUBDIRS:
            for sub in sorted(item.rglob("*"), key=lambda p: p.as_posix().lower()):
                if sub.is_file():
                    loose_candidates.append(sub)
    for path in loose_candidates:
        rel = path.relative_to(root).as_posix()
        ext = _ext_lower(path.name)
        size = path.stat().st_size
        kind = None
        fmt = ext
        if ext in _COMMON_VIDEO_EXTS:
            kind = "video"
            fmt = "mpg" if ext == "mpeg" else ext
        elif ext == "dat":
            sniffed = _sniff_video_format(_read_file_head(path, 16))
            if sniffed:
                kind = "video"
                fmt = sniffed
        elif ext in _COMMON_AUDIO_EXTS or ext == "aog":
            kind = "audio"
        elif ext in _COMMON_FONT_EXTS:
            kind = "font"
        elif ext in _COMMON_IMAGE_EXTS or ext in ("iph", "agf"):
            kind = "image"
            fmt = "jpg" if ext == "jpeg" else ext
        if kind is None or (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        entry = _make_resource_entry(
            kind, rel, f"loose {rel}", path.name, fmt, size)
        resources.append(entry)
        if kind == "image":
            image_locators.append((path.name, rel, path, 0, size, fmt))

    if not resources:
        raise RenderEvidenceError(
            f"aoi: {len(vfs_files)} *.vfs archive(s) under {root} contain no media resources")
    boundaries = [{
        "id": "aoi:vfs-non-media",
        "detail": (
            f"scanned {len(vfs_files)} *.vfs archive(s); "
            f"{non_media} non-media script/index entries excluded"),
        "vfs_count": len(vfs_files),
        "non_media_entries": non_media,
    }]
    return root, vfs_files, resources, image_locators, boundaries


def _aoi_decode_locator_png(locator):
    _entry_name, res_name, file_path, offset, size, fmt = locator
    raw = _read_file_slice(file_path, offset, size, f"aoi {res_name}")
    if fmt == "iph":
        w, h, rgb = decode_aoi_iph(raw)
        png = _encode_png_rgb(w, h, rgb)
        decoded = decode_image(png)
        return png, decoded
    decoded = decode_image(raw)
    return raw, decoded


def _aoi_pick_title_locators(image_locators):
    by_lower = {}
    for loc in image_locators:
        key = loc[0].lower()
        if key not in by_lower:
            by_lower[key] = loc
    picked = []
    for candidate in _AOI_TITLE_CANDIDATES:
        if candidate in by_lower:
            picked.append(by_lower[candidate])
    if picked:
        return picked
    for loc in image_locators:
        lower = loc[0].lower()
        if ("tit" in lower or "title" in lower) and loc[5] in ("iph", "png", "jpg", "jpeg"):
            return [loc]
    for loc in image_locators:
        if loc[5] in ("iph", "png", "jpg", "jpeg"):
            return [loc]
    return []


def aoi_expected_assets(game_dir):
    root, _vfs_files, _resources, image_locators, _boundaries = _aoi_scan(game_dir)
    picked = _aoi_pick_title_locators(image_locators)
    if not picked:
        raise RenderEvidenceError(f"aoi: no decodable title image found under {root}")
    primary = picked[0]
    alternates = []
    if primary[5] == "iph":
        raw = _read_file_slice(primary[2], primary[3], primary[4], f"aoi {primary[1]}")
        w, h, rgb = decode_aoi_iph(raw)
        if primary[0].lower() == "tit_a00.iph" and h > 480:
            primary_bytes = _encode_png_rgb(w, 480, rgb[:w * 480 * 3])
            decoded = decode_image(primary_bytes)
            alternates.append(_encode_png_rgb(w, 480, rgb[(h - 480) * w * 3:]))
        else:
            primary_bytes = _encode_png_rgb(w, h, rgb)
            decoded = decode_image(primary_bytes)
    else:
        primary_bytes, decoded = _aoi_decode_locator_png(primary)
    for alt_loc in picked[1:]:
        if alt_loc[0].lower() in ("tit_b00.iph", "tit_b01.iph"):
            alt_png, _ = _aoi_decode_locator_png(alt_loc)
            alternates.append(alt_png)
    spec = {
        "step": "title",
        "name": primary[0],
        "resource": primary[1],
        "kind": decoded["kind"],
        "size": decoded["size"],
        "bytes": primary_bytes,
        "sha256": hashlib.sha256(primary_bytes).hexdigest(),
        "required": True,
    }
    if alternates:
        spec["alternates"] = alternates
    return _carryover_asset_doc("aoi", root, {"title-background": spec})


def _aoi_expected_resources(game_dir):
    root, vfs_files, resources, image_locators, boundaries = _aoi_scan(game_dir)
    picked = _aoi_pick_title_locators(image_locators)
    key_resources = {}
    if picked:
        primary_res = picked[0][1]
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == primary_res:
                entry["role"] = "title-background"
                key_resources["title-background"] = primary_res
                break
    return _carryover_resource_doc(
        "aoi", f"{root} ({len(vfs_files)} vfs)", resources, key_resources, boundaries)


def pasture_tad_segments(path):
    """Parse one Pasture .tad q-container into `[(index, offset, size), ...]`."""
    tad_path = Path(path)
    try:
        file_size = tad_path.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"pasture: cannot stat {tad_path}: {exc}") from exc
    if file_size < 16:
        raise RenderEvidenceError(f"pasture: {tad_path.name} too short ({file_size} bytes)")
    with open(tad_path, "rb") as handle:
        head = handle.read(min(file_size, 4096))
        pos = 0

        def _ensure_head(needed):
            nonlocal head
            while needed > len(head) and len(head) < file_size:
                more = handle.read(min(file_size - len(head), 4096))
                if not more:
                    break
                head += more

        def _take_number(token):
            nonlocal pos
            _ensure_head(pos + 32)
            start = pos
            while pos < len(head) and 48 <= head[pos] <= 57:
                pos += 1
                if pos == len(head):
                    _ensure_head(pos + 32)
            if pos == start:
                raise RenderEvidenceError(
                    f"pasture: {tad_path.name} token {token} at {start} is not decimal")
            _ensure_head(pos + 2)
            if head[pos:pos + 2] != b" q":
                raise RenderEvidenceError(
                    f"pasture: {tad_path.name} token {token} missing ' q' marker")
            value = int(head[start:pos])
            pos += 2
            return value

        count = _take_number(0)
        if count <= 0 or count > 100_000:
            raise RenderEvidenceError(
                f"pasture: {tad_path.name} invalid segment count {count}")
        sizes = [_take_number(token) for token in range(1, count + 1)]
        declared = sum(sizes)
        if pos + declared != file_size:
            raise RenderEvidenceError(
                f"pasture: {tad_path.name} length mismatch: "
                f"header {pos} + segments {declared} != {file_size}")
        segments = []
        offset = pos
        for idx, seg_size in enumerate(sizes):
            if seg_size < len(PNG_MAGIC):
                raise RenderEvidenceError(
                    f"pasture: {tad_path.name} segment {idx} smaller than PNG header")
            handle.seek(offset)
            sig = handle.read(len(PNG_MAGIC))
            if sig != PNG_MAGIC:
                raise RenderEvidenceError(
                    f"pasture: {tad_path.name} segment {idx} at {offset} is not PNG")
            segments.append((idx, offset, seg_size))
            offset += seg_size
    return segments


def _pasture_find_subdir(root, name):
    direct = root / name
    if direct.is_dir():
        return direct
    target = name.lower()
    for item in root.iterdir():
        if item.is_dir() and item.name.lower() == target:
            return item
    return None


def _pasture_scan(root):
    root = Path(root)
    if not root.is_dir():
        raise RenderEvidenceError(f"pasture: game directory not found: {root}")
    sys_dir = _pasture_find_subdir(root, "system")
    sys_dat = None
    if sys_dir is not None:
        for item in sys_dir.iterdir():
            if item.is_file() and item.name.lower() == "system.dat":
                sys_dat = item
                break
    if sys_dat is None or not sys_dat.is_file():
        raise RenderEvidenceError(
            f"pasture: system/system.dat not found under {root}")
    sys_size = sys_dat.stat().st_size
    if sys_size != _PASTURE_SYSTEM_DAT_BYTES:
        raise RenderEvidenceError(
            f"pasture: system/system.dat size {sys_size} != {_PASTURE_SYSTEM_DAT_BYTES}")
    pic_dir = _pasture_find_subdir(root, "pic")
    if pic_dir is None:
        raise RenderEvidenceError(f"pasture: pic/ directory not found under {root}")
    tad_files = sorted(
        (p for p in pic_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".tad"),
        key=lambda p: p.relative_to(root).as_posix().lower(),
    )
    if not tad_files:
        raise RenderEvidenceError(f"pasture: no pic/*.tad files found under {root}")
    resources = []
    tad_index = []
    for tad in tad_files:
        rel = tad.relative_to(root).as_posix()
        segments = pasture_tad_segments(tad)
        tad_index.append((rel, tad, segments))
        for idx, _offset, seg_size in segments:
            name = f"{rel}#{idx}"
            resources.append(_make_resource_entry(
                "image", name, f"{rel} segment {idx}",
                f"{tad.name}#{idx}", "png", seg_size))

    seen_other = set()
    for item in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if item.is_dir():
            low = item.name.lower()
            if low in _PASTURE_AUDIO_SUBDIRS or low in _PASTURE_EXTRA_SUBDIRS:
                for sub in sorted(item.rglob("*"), key=lambda p: p.as_posix().lower()):
                    if not sub.is_file():
                        continue
                    rel = sub.relative_to(root).as_posix()
                    ext = _ext_lower(sub.name)
                    size = sub.stat().st_size
                    if ext in _COMMON_AUDIO_EXTS:
                        if ext == "wav":
                            hdr = _read_file_head(sub, 12)
                            if not (len(hdr) >= 12 and hdr[:4] == b"RIFF" and hdr[8:12] == b"WAVE"):
                                raise RenderEvidenceError(
                                    f"pasture: {rel} is not a RIFF WAVE file")
                        key = ("audio", rel)
                        if key not in seen_other:
                            seen_other.add(key)
                            resources.append(_make_resource_entry(
                                "audio", rel, f"file {rel}", sub.name, ext, size))
                    elif ext in _COMMON_VIDEO_EXTS:
                        key = ("video", rel)
                        if key not in seen_other:
                            seen_other.add(key)
                            resources.append(_make_resource_entry(
                                "video", rel, f"file {rel}", sub.name,
                                "mpg" if ext == "mpeg" else ext, size))
                    elif ext in _COMMON_FONT_EXTS:
                        key = ("font", rel)
                        if key not in seen_other:
                            seen_other.add(key)
                            resources.append(_make_resource_entry(
                                "font", rel, f"file {rel}", sub.name, ext, size))
        elif item.is_file():
            rel = item.relative_to(root).as_posix()
            ext = _ext_lower(item.name)
            size = item.stat().st_size
            if ext in _COMMON_VIDEO_EXTS:
                resources.append(_make_resource_entry(
                    "video", rel, f"file {rel}", item.name,
                    "mpg" if ext == "mpeg" else ext, size))
            elif ext in _COMMON_FONT_EXTS:
                resources.append(_make_resource_entry(
                    "font", rel, f"file {rel}", item.name, ext, size))

    title_tad = next(
        (item for item in tad_index if item[0].lower() == "pic/title.tad"),
        None,
    )
    if title_tad is None:
        title_tad = next(
            (item for item in tad_index if "title" in item[0].lower()),
            tad_index[0],
        )
    boundaries = [{
        "id": "pasture:system-dat",
        "detail": (
            f"validated system/system.dat ({sys_size} bytes) and "
            f"{len(tad_files)} pic/*.tad containers"),
        "tad_files": len(tad_files),
    }]
    return root, sys_dat, tad_index, title_tad, resources, boundaries


def pasture_expected_assets(game_dir):
    root, _sys_dat, _tad_index, title_tad, _resources, _boundaries = _pasture_scan(game_dir)
    rel, tad_path, segments = title_tad
    _idx0, off0, sz0 = segments[0]
    payload = _read_file_slice(tad_path, off0, sz0, f"pasture {rel}#0")
    decoded = decode_image(payload)
    assets = {
        "title-background": {
            "step": "title",
            "name": f"{tad_path.name}#0",
            "resource": f"{rel}#0",
            "kind": decoded["kind"],
            "size": decoded["size"],
            "bytes": payload,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "required": True,
        }
    }
    if rel.lower() == "pic/title.tad" and len(segments) > 1:
        _idx1, off1, sz1 = segments[1]
        logo_payload = _read_file_slice(tad_path, off1, sz1, f"pasture {rel}#1")
        logo_decoded = decode_image(logo_payload)
        assets["title-logo"] = {
            "step": None,
            "name": f"{tad_path.name}#1",
            "resource": f"{rel}#1",
            "kind": logo_decoded["kind"],
            "size": logo_decoded["size"],
            "bytes": logo_payload,
            "sha256": hashlib.sha256(logo_payload).hexdigest(),
            "required": False,
        }
    return _carryover_asset_doc("pasture", str(tad_path), assets)


def _pasture_expected_resources(game_dir):
    root, _sys_dat, _tad_index, title_tad, resources, boundaries = _pasture_scan(game_dir)
    title_name = f"{title_tad[0]}#0"
    key_resources = {}
    for entry in resources:
        if entry["kind"] == "image" and entry["name"] == title_name:
            entry["role"] = "title-background"
            key_resources["title-background"] = title_name
            break
    return _carryover_resource_doc(
        "pasture", f"{root} (system.dat+{len(_tad_index)} tad)",
        resources, key_resources, boundaries)


def artemis_discover_volumes(root):
    """Discover `root.pfs` and every numeric `root.pfs.<digits>` in mount order."""
    root = Path(root)
    if not root.is_dir():
        raise RenderEvidenceError(f"artemis: game directory not found: {root}")
    volumes = []
    for item in root.iterdir():
        if not item.is_file():
            continue
        name = item.name
        if name == "root.pfs":
            volumes.append((0, item))
        elif name.startswith("root.pfs."):
            suffix = name[len("root.pfs."):]
            if suffix.isdigit():
                volumes.append((int(suffix) + 1, item))
    if not any(order == 0 for order, _ in volumes):
        raise RenderEvidenceError(f"artemis: root.pfs not found under {root}")
    volumes.sort(key=lambda pair: (pair[0], pair[1].name))
    return [path for _, path in volumes]


def artemis_pf8_entries(path):
    """Parse one Artemis pf8 volume directory and derive its 20-byte SHA-1 pad."""
    vol_path = Path(path)
    try:
        file_size = vol_path.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"artemis: cannot stat {vol_path}: {exc}") from exc
    if file_size < _ARTEMIS_PF8_HEADER_LEN:
        raise RenderEvidenceError(
            f"artemis: pf8 {vol_path.name} header truncated ({file_size} bytes)")
    with open(vol_path, "rb") as handle:
        header = handle.read(_ARTEMIS_PF8_HEADER_LEN)
        if header[:3] != _ARTEMIS_PF8_MAGIC:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} magic {header[:3]!r} is not b'pf8'")
        index_size, count = struct.unpack_from("<II", header, 3)
        if count > _ARTEMIS_PF8_MAX_ENTRIES:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} entry count {count} exceeds limit")
        data_start = 7 + index_size
        if data_start > file_size:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} index end {data_start} past EOF {file_size}")
        handle.seek(7)
        index = handle.read(index_size)
    if len(index) != index_size:
        raise RenderEvidenceError(
            f"artemis: pf8 {vol_path.name} index truncated ({len(index)} < {index_size})")
    pad = hashlib.sha1(index).digest()
    records = []
    cursor = 4
    for pos in range(count):
        if cursor + 4 > index_size:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} record {pos} name length past index")
        name_len = struct.unpack_from("<I", index, cursor)[0]
        if name_len == 0:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} record {pos} empty name")
        name_start = cursor + 4
        name_end = name_start + name_len
        if name_end + 12 > index_size:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} record {pos} runs past index")
        try:
            raw_name = index[name_start:name_end].decode("ascii")
        except UnicodeDecodeError as exc:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} record {pos} name not ASCII: {exc}") from exc
        norm_name = raw_name.replace("\\", "/").lstrip("/")
        offset, size = struct.unpack_from("<II", index, name_end + 4)
        if offset < data_start or offset + size > file_size:
            raise RenderEvidenceError(
                f"artemis: pf8 {vol_path.name} entry {norm_name} range "
                f"{offset}+{size} outside [{data_start}, {file_size}]")
        records.append((norm_name, offset, size))
        cursor = name_end + 12
    aux_bytes = (count + 1) * 8 + _ARTEMIS_PF8_AUX_PREFIX
    if index_size < aux_bytes or cursor != index_size - aux_bytes:
        raise RenderEvidenceError(
            f"artemis: pf8 {vol_path.name} directory end {cursor} != "
            f"expected {index_size - aux_bytes}")
    return pad, records


def _artemis_scan(root):
    root = Path(root)
    volumes = artemis_discover_volumes(root)
    merged = {}
    order = []
    overrides = 0
    raw_records = 0
    for vol in volumes:
        pad, records = artemis_pf8_entries(vol)
        raw_records += len(records)
        for name, offset, size in records:
            key = name.lower()
            if key in merged:
                overrides += 1
            else:
                order.append(key)
            merged[key] = (name, vol, offset, size, pad, False)

    loose_overrides = 0
    for item in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix().lower()):
        if not item.is_file():
            continue
        rel = item.relative_to(root).as_posix()
        if rel == "root.pfs" or (rel.startswith("root.pfs.") and rel[9:].isdigit()):
            continue
        ext = _ext_lower(item.name)
        if ext not in (_COMMON_IMAGE_EXTS | _COMMON_AUDIO_EXTS
                       | _COMMON_VIDEO_EXTS | _COMMON_FONT_EXTS):
            continue
        key = rel.lower()
        size = item.stat().st_size
        if key in merged:
            loose_overrides += 1
        else:
            order.append(key)
        merged[key] = (rel, item, 0, size, None, True)

    resources = []
    non_media = 0
    for key in order:
        name, src_path, _offset, size, _pad, is_loose = merged[key]
        ext = _ext_lower(name)
        if ext in _COMMON_IMAGE_EXTS:
            kind = "image"
            fmt = "jpg" if ext == "jpeg" else ext
        elif ext in _COMMON_AUDIO_EXTS:
            kind = "audio"
            fmt = ext
        elif ext in _COMMON_VIDEO_EXTS:
            kind = "video"
            fmt = "mpg" if ext == "mpeg" else ext
        elif ext in _COMMON_FONT_EXTS:
            kind = "font"
            fmt = ext
        else:
            non_media += 1
            continue
        source = f"loose {name}" if is_loose else f"{src_path.name} entry {name}"
        resources.append(_make_resource_entry(
            kind, name, source, Path(name).name, fmt, size))

    if not resources:
        raise RenderEvidenceError(
            f"artemis: {len(volumes)} pf8 volume(s) under {root} contain no media resources")
    boundaries = [{
        "id": "artemis:pf8-volumes",
        "detail": (
            f"mounted {len(volumes)} pf8 volume(s) ({raw_records} records, "
            f"{overrides} volume overrides, {loose_overrides} loose overrides); "
            f"{non_media} non-media script/table entries excluded"),
        "volumes": [v.name for v in volumes],
        "volume_count": len(volumes),
        "raw_records": raw_records,
        "override_count": overrides,
        "loose_overrides": loose_overrides,
        "non_media_entries": non_media,
    }]
    return root, volumes, merged, order, resources, boundaries


def _artemis_read_entry(record):
    name, src_path, offset, size, pad, is_loose = record
    raw = _read_file_slice(src_path, offset, size, f"artemis {name}")
    if is_loose or pad is None:
        return raw
    return _xor_repeating(raw, pad)


def _artemis_pick_title_entry(merged, order):
    for tbl_key in ("system/csv_android.tbl", "system/csv_windows.tbl"):
        rec = merged.get(tbl_key)
        if rec is None:
            continue
        text = _artemis_read_entry(rec).decode("utf-8", errors="replace")
        match = _ARTEMIS_CSV_BRACKET_RE.search(text)
        if match:
            stem = match.group(1).strip().replace("\\", "/").lstrip("/")
            for ext in ("", ".png", ".jpg", ".jpeg"):
                cand = merged.get((stem + ext).lower())
                if cand is not None and _ext_lower(cand[0]) in ("png", "jpg", "jpeg"):
                    return cand
        match = _ARTEMIS_CSV_TITLE_RE.search(text)
        if match:
            frag = match.group(1).strip().replace("\\", "/").lstrip("/").lower()
            for key in order:
                if (key.endswith(f"/{frag}.png") or key == f"{frag}.png"
                        or key.endswith(f"/{frag}.jpg") or key == f"{frag}.jpg"):
                    return merged[key]

    decodable = [
        merged[key] for key in order
        if _ext_lower(merged[key][0]) in ("png", "jpg", "jpeg")
    ]
    for rec in decodable:
        lower = rec[0].lower()
        stem = Path(lower).stem
        if "title" in lower and stem in ("bg", "title", "title_bg", "titlebg", "back"):
            return rec
    for rec in decodable:
        if "title" in rec[0].lower():
            return rec
    return decodable[0] if decodable else None


def artemis_expected_assets(game_dir):
    root, volumes, merged, order, _resources, _boundaries = _artemis_scan(game_dir)
    picked = _artemis_pick_title_entry(merged, order)
    if picked is None:
        raise RenderEvidenceError(f"artemis: no decodable title image found under {root}")
    payload = _artemis_read_entry(picked)
    decoded = decode_image(payload)
    return _carryover_asset_doc("artemis", f"{root} ({len(volumes)} pf8)", {
        "title-background": {
            "step": "title",
            "name": Path(picked[0]).name,
            "resource": picked[0],
            "kind": decoded["kind"],
            "size": decoded["size"],
            "bytes": payload,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "required": True,
        }
    })


def _artemis_expected_resources(game_dir):
    root, volumes, merged, order, resources, boundaries = _artemis_scan(game_dir)
    picked = _artemis_pick_title_entry(merged, order)
    key_resources = {}
    if picked is not None:
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked[0]:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked[0]
                break
    return _carryover_resource_doc(
        "artemis", f"{root} ({len(volumes)} pf8)", resources, key_resources, boundaries)


def bishop_bsa_entries(path):
    """Parse one Bishop BSA archive (v1/v2/v3) via tail-index bounded reads."""
    bsa_path = Path(path)
    try:
        file_size = bsa_path.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"bishop: cannot stat {bsa_path}: {exc}") from exc
    if file_size < 16:
        raise RenderEvidenceError(
            f"bishop: BSA {bsa_path.name} header truncated ({file_size} bytes)")
    with open(bsa_path, "rb") as handle:
        header = handle.read(16)
        if header[:6] != b"BSArc\x00":
            raise RenderEvidenceError(
                f"bishop: BSA {bsa_path.name} signature {header[:6]!r} is not b'BSArc\\x00'")
        version, count = struct.unpack_from("<hh", header, 8)
        if version not in (1, 2, 3):
            raise RenderEvidenceError(
                f"bishop: BSA {bsa_path.name} unsupported version {version}")
        if count <= 0:
            raise RenderEvidenceError(
                f"bishop: BSA {bsa_path.name} entry count {count} <= 0")
        index_offset = struct.unpack_from("<I", header, 12)[0]
        entry_len = 0x28 if version == 1 else 12
        index_bytes = count * entry_len
        if index_offset + index_bytes > file_size:
            raise RenderEvidenceError(
                f"bishop: BSA {bsa_path.name} index at {index_offset} truncated")
        handle.seek(index_offset)
        block = handle.read(index_bytes)
        names = b""
        if version > 1:
            names_len = file_size - (index_offset + index_bytes)
            if names_len > _BISHOP_BSA_NAMES_LIMIT:
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} name area {names_len} exceeds limit")
            names = handle.read(names_len)
    entries = []
    directories = []
    seen = set()
    for idx in range(count):
        if version == 1:
            at = idx * 0x28
            raw_name = block[at:at + 0x20].split(b"\x00", 1)[0]
            offset, size = struct.unpack_from("<II", block, at + 0x20)
        else:
            at = idx * 12
            name_off, offset, size = struct.unpack_from("<iII", block, at)
            if name_off < 0 or name_off >= len(names):
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} record {idx} name offset {name_off} out of range")
            nul = names.find(b"\x00", name_off)
            if nul < 0:
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} record {idx} name not NUL-terminated")
            raw_name = names[name_off:nul]
        if not raw_name:
            raise RenderEvidenceError(
                f"bishop: BSA {bsa_path.name} record {idx} empty name")
        if raw_name[:1] == b">":
            try:
                seg = raw_name[1:].decode("cp932")
            except UnicodeDecodeError as exc:
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} dir {idx} not CP932: {exc}") from exc
            if not seg or seg in (".", "..") or "/" in seg:
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} invalid directory marker {seg!r}")
            directories.append(seg)
        elif raw_name == b"<":
            if directories:
                directories.pop()
        else:
            try:
                leaf = raw_name.decode("cp932")
            except UnicodeDecodeError as exc:
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} record {idx} not CP932: {exc}") from exc
            rel = "/".join(directories + [leaf]) if directories else leaf
            if offset + size > file_size:
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} entry {rel} range {offset}+{size} past EOF")
            if rel in seen:
                raise RenderEvidenceError(
                    f"bishop: BSA {bsa_path.name} duplicate entry {rel}")
            seen.add(rel)
            entries.append((rel, offset, size))
    return entries


def decode_bishop_bsg(data):
    """Decode one Bishop BSS-Graphics image (or first layer of BSS-Composition)."""
    if data.startswith(_BISHOP_BSC_SIG):
        if len(data) < 0x20:
            raise RenderEvidenceError("bishop: BSS-Composition header truncated")
        layer_size = struct.unpack_from("<I", data, 0x20 + 0x36)[0] + 0x40
        if 0x20 + layer_size > len(data):
            raise RenderEvidenceError("bishop: BSS-Composition first layer truncated")
        data = data[0x20:0x20 + layer_size]
    if len(data) < 0x40 or not data.startswith(_BISHOP_BSG_SIG):
        raise RenderEvidenceError("bishop: invalid BSS-Graphics header")
    width, height = struct.unpack_from("<HH", data, 0x16)
    if width <= 0 or height <= 0:
        raise RenderEvidenceError(f"bishop: invalid BSG dimensions {width}x{height}")
    color = data[0x30]
    compression = data[0x31]
    if color not in (0, 1, 2) or compression not in (0, 1, 2):
        raise RenderEvidenceError(
            f"bishop: unsupported BSG mode color={color} compression={compression}")
    unpacked = struct.unpack_from("<i", data, 0x12)[0]
    data_off, data_sz = struct.unpack_from("<ii", data, 0x32)
    pal_off = struct.unpack_from("<i", data, 0x3A)[0]
    stride = 1 if color == 2 else 4
    plane_count = 4 if color == 0 else (3 if color == 1 else 1)
    pixels = width * height
    if unpacked < pixels * stride:
        raise RenderEvidenceError("bishop: BSG unpacked size smaller than canvas")
    if data_off < 0 or data_sz < 0 or data_off + data_sz > len(data):
        raise RenderEvidenceError("bishop: BSG payload range out of bounds")
    payload = data[data_off:data_off + data_sz]
    palette = None
    if color == 2 and pal_off != 0:
        if pal_off < 0 or pal_off + 256 * 4 > len(data):
            raise RenderEvidenceError("bishop: BSG palette out of bounds")
        palette = data[pal_off:pal_off + 256 * 4]

    planes = bytearray(pixels * stride)
    if compression == 0:
        if color == 1:
            if len(payload) != pixels * 3:
                raise RenderEvidenceError("bishop: BSG raw BGR24 size mismatch")
            planes[0::4] = payload[0::3]
            planes[1::4] = payload[1::3]
            planes[2::4] = payload[2::3]
        else:
            if len(payload) != len(planes):
                raise RenderEvidenceError("bishop: BSG raw payload size mismatch")
            planes[:] = payload
    elif compression == 1:
        at = 0
        limit = len(payload)
        for plane in range(plane_count):
            if at + 4 > limit:
                raise RenderEvidenceError("bishop: BSG RLE header truncated")
            rem = struct.unpack_from("<i", payload, at)[0]
            at += 4
            if rem < 0 or at + rem > limit:
                raise RenderEvidenceError("bishop: BSG RLE plane length invalid")
            target = plane
            end_plane = len(planes)
            while rem > 0:
                cnt = struct.unpack_from("<b", payload, at)[0]
                at += 1
                rem -= 1
                if cnt >= 0:
                    run = cnt + 1
                    if rem < run or target + (run - 1) * stride >= end_plane:
                        raise RenderEvidenceError("bishop: BSG RLE literal overrun")
                    planes[target:target + run * stride:stride] = payload[at:at + run]
                    at += run
                    rem -= run
                    target += run * stride
                else:
                    run = 1 - cnt
                    if rem < 1 or target + (run - 1) * stride >= end_plane:
                        raise RenderEvidenceError("bishop: BSG RLE repeat overrun")
                    val = payload[at]
                    at += 1
                    rem -= 1
                    planes[target:target + run * stride:stride] = bytes((val,)) * run
                    target += run * stride
        if at != limit:
            raise RenderEvidenceError("bishop: BSG RLE trailing bytes")
    else:
        at = 0
        limit = len(payload)
        for plane in range(plane_count):
            if at + 5 > limit:
                raise RenderEvidenceError("bishop: BSG LZ header truncated")
            control = payload[at]
            declared = struct.unpack_from("<i", payload, at + 1)[0]
            at += 5
            if declared < 5 or at + (declared - 5) > limit:
                raise RenderEvidenceError("bishop: BSG LZ plane length invalid")
            rem = declared - 5
            target = plane
            end_plane = len(planes)
            while rem > 0:
                byte = payload[at]
                at += 1
                rem -= 1
                if byte == control:
                    if rem < 1:
                        raise RenderEvidenceError("bishop: BSG LZ escape truncated")
                    dist = payload[at]
                    at += 1
                    rem -= 1
                    if dist != control:
                        if rem < 1:
                            raise RenderEvidenceError("bishop: BSG LZ match truncated")
                        run = payload[at]
                        at += 1
                        rem -= 1
                        if dist > control:
                            dist -= 1
                        step = dist * stride
                        if step <= 0 or target < step:
                            raise RenderEvidenceError("bishop: BSG LZ match distance invalid")
                        for _ in range(run):
                            if target >= end_plane:
                                raise RenderEvidenceError("bishop: BSG LZ match overrun")
                            planes[target] = planes[target - step]
                            target += stride
                        continue
                if target >= end_plane:
                    raise RenderEvidenceError("bishop: BSG LZ literal overrun")
                planes[target] = byte
                target += stride
            acc = planes[plane]
            for pos in range(plane + stride, end_plane, stride):
                acc = (acc + planes[pos]) & 0xFF
                planes[pos] = acc
        if at != limit:
            raise RenderEvidenceError("bishop: BSG LZ trailing bytes")

    rgb = bytearray(pixels * 3)
    row_src = width * stride
    row_dst = width * 3
    for y in range(height):
        src_base = (height - 1 - y) * row_src
        dst_base = y * row_dst
        row_slice = planes[src_base:src_base + row_src]
        if color in (0, 1):
            rgb[dst_base:dst_base + row_dst:3] = row_slice[2::4]
            rgb[dst_base + 1:dst_base + row_dst:3] = row_slice[1::4]
            rgb[dst_base + 2:dst_base + row_dst:3] = row_slice[0::4]
        elif palette is not None:
            for x in range(width):
                pe = row_slice[x] * 4
                out = dst_base + x * 3
                rgb[out] = palette[pe + 2]
                rgb[out + 1] = palette[pe + 1]
                rgb[out + 2] = palette[pe]
        else:
            rgb[dst_base:dst_base + row_dst:3] = row_slice
            rgb[dst_base + 1:dst_base + row_dst:3] = row_slice
            rgb[dst_base + 2:dst_base + row_dst:3] = row_slice
    return width, height, bytes(rgb)


def _bishop_scan(root):
    root = Path(root)
    if not root.is_dir():
        raise RenderEvidenceError(f"bishop: game directory not found: {root}")
    ini_path = root / "bsxx.ini"
    if not ini_path.is_file():
        alt_ini = root / "data" / "bsxx.ini"
        if alt_ini.is_file():
            ini_path = alt_ini
        else:
            raise RenderEvidenceError(f"bishop: bsxx.ini not found under {root}")
    data_dir = root / "data"
    if not data_dir.is_dir():
        raise RenderEvidenceError(f"bishop: data/ directory not found under {root}")
    bsa_files = sorted(
        (p for p in data_dir.iterdir() if p.is_file() and p.suffix.lower() == ".bsa"),
        key=lambda p: p.name.lower(),
    )
    if not bsa_files:
        raise RenderEvidenceError(f"bishop: no data/*.bsa archives found under {root}")
    resources = []
    image_locators = []
    link_count = 0
    non_media = 0
    seen = set()
    for bsa in bsa_files:
        bsa_rel = f"data/{bsa.name}"
        for entry_path, offset, size in bishop_bsa_entries(bsa):
            ext = _ext_lower(entry_path)
            if ext in ("bsg", "gsa") or ext in _COMMON_IMAGE_EXTS:
                kind = "image"
                fmt = "jpg" if ext == "jpeg" else ext
            elif ext in _COMMON_AUDIO_EXTS:
                kind = "audio"
                fmt = ext
            elif ext in _COMMON_VIDEO_EXTS:
                kind = "video"
                fmt = "mpg" if ext == "mpeg" else ext
            elif ext in _COMMON_FONT_EXTS:
                kind = "font"
                fmt = ext
            elif ext == "link":
                link_count += 1
                continue
            else:
                non_media += 1
                continue
            res_name = f"{bsa_rel}:{entry_path}"
            if (kind, res_name) in seen:
                continue
            seen.add((kind, res_name))
            resources.append(_make_resource_entry(
                kind, res_name, f"{bsa_rel} entry {entry_path}",
                entry_path, fmt, size))
            if kind == "image":
                image_locators.append((bsa.name, entry_path, res_name, bsa, offset, size, fmt))

    for sub in sorted(data_dir.rglob("*"), key=lambda p: p.relative_to(root).as_posix().lower()):
        if not sub.is_file() or sub.suffix.lower() == ".bsa":
            continue
        rel = sub.relative_to(root).as_posix()
        ext = _ext_lower(sub.name)
        size = sub.stat().st_size
        if ext in _COMMON_VIDEO_EXTS:
            kind, fmt = "video", ("mpg" if ext == "mpeg" else ext)
        elif ext in _COMMON_FONT_EXTS:
            kind, fmt = "font", ext
        elif ext in _COMMON_AUDIO_EXTS:
            kind, fmt = "audio", ext
        elif ext in _COMMON_IMAGE_EXTS or ext in ("bsg", "gsa"):
            kind, fmt = "image", ("jpg" if ext == "jpeg" else ext)
        else:
            continue
        if (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"file {rel}", sub.name, fmt, size))
        if kind == "image":
            image_locators.append(("", rel, rel, sub, 0, size, fmt))

    for item in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not item.is_file():
            continue
        ext = _ext_lower(item.name)
        rel = item.name
        size = item.stat().st_size
        if ext in _COMMON_VIDEO_EXTS:
            kind, fmt = "video", ("mpg" if ext == "mpeg" else ext)
        elif ext in _COMMON_FONT_EXTS:
            kind, fmt = "font", ext
        else:
            continue
        if (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"file {rel}", item.name, fmt, size))

    if not resources:
        raise RenderEvidenceError(
            f"bishop: {len(bsa_files)} BSA archive(s) under {root} contain no media resources")
    boundaries = [{
        "id": "bishop:bsa-non-media",
        "detail": (
            f"scanned {len(bsa_files)} data/*.bsa archive(s) alongside {ini_path.name}; "
            f"{link_count} .link aliases and {non_media} script/layout entries excluded"),
        "bsa_count": len(bsa_files),
        "link_aliases": link_count,
        "non_media_entries": non_media,
    }]
    return root, ini_path, bsa_files, resources, image_locators, boundaries


def _bishop_pick_title_locator(image_locators):
    for loc in image_locators:
        if loc[1].lower() == "system/title/title_base.bsg":
            return loc
    for loc in image_locators:
        if "title" in loc[1].lower() and loc[6] in ("bsg", "png", "jpg", "jpeg"):
            return loc
    for loc in image_locators:
        if loc[6] in ("bsg", "png", "jpg", "jpeg"):
            return loc
    return None


def bishop_expected_assets(game_dir):
    root, _ini, bsa_files, _resources, image_locators, _boundaries = _bishop_scan(game_dir)
    picked = _bishop_pick_title_locator(image_locators)
    if picked is None:
        raise RenderEvidenceError(f"bishop: no decodable title image found under {root}")
    _bsa_name, entry_path, res_name, file_path, offset, size, fmt = picked
    raw = _read_file_slice(file_path, offset, size, f"bishop {res_name}")
    if fmt == "bsg":
        w, h, rgb = decode_bishop_bsg(raw)
        payload = _encode_png_rgb(w, h, rgb)
    else:
        payload = raw
    decoded = decode_image(payload)
    return _carryover_asset_doc("bishop", f"{root} ({len(bsa_files)} bsa)", {
        "title-background": {
            "step": "title",
            "name": entry_path,
            "resource": res_name,
            "kind": decoded["kind"],
            "size": decoded["size"],
            "bytes": payload,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "required": True,
        }
    })


def _bishop_expected_resources(game_dir):
    root, _ini, bsa_files, resources, image_locators, boundaries = _bishop_scan(game_dir)
    picked = _bishop_pick_title_locator(image_locators)
    key_resources = {}
    if picked is not None:
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked[2]:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked[2]
                break
    return _carryover_resource_doc(
        "bishop", f"{root} ({len(bsa_files)} bsa)", resources, key_resources, boundaries)


def _willplus_parse_pulltop(handle, file_size, label):
    if file_size < 8:
        return None
    handle.seek(0)
    header = handle.read(8)
    count, table_size = struct.unpack_from("<II", header, 0)
    table_end = 8 + table_size
    if count == 0 or count > _WILLPLUS_MAX_ENTRIES or table_end > file_size:
        return None
    table = handle.read(table_size)
    if len(table) != table_size:
        return None
    at = 0
    entries = []
    for _ in range(count):
        if at + 10 > table_size:
            return None
        size, offset = struct.unpack_from("<II", table, at)
        at += 8
        start = at
        while at + 2 <= table_size and table[at:at + 2] != b"\x00\x00":
            at += 2
        if at + 2 > table_size:
            return None
        try:
            name = table[start:at].decode("utf-16-le")
        except UnicodeDecodeError:
            return None
        at += 2
        if not name:
            return None
        abs_offset = table_end + offset
        if abs_offset + size > file_size:
            return None
        entries.append((name, abs_offset, size))
    if at != table_size:
        return None
    return entries


def _willplus_parse_will_arc(handle, file_size, label):
    if file_size < 16:
        return None
    handle.seek(0)
    dir_count = struct.unpack_from("<I", handle.read(4), 0)[0]
    if dir_count == 0 or dir_count > 100:
        return None
    dir_bytes = dir_count * 12
    if 4 + dir_bytes > file_size:
        return None
    raw_dirs = handle.read(dir_bytes)
    dirs = []
    for idx in range(dir_count):
        at = idx * 12
        ext_bytes = raw_dirs[at:at + 4].split(b"\x00", 1)[0]
        try:
            ext = ext_bytes.decode("ascii")
        except UnicodeDecodeError:
            return None
        if not ext:
            return None
        cnt, table_off = struct.unpack_from("<II", raw_dirs, at + 4)
        dirs.append((ext, cnt, table_off))
    for name_size in (9, 13):
        entry_len = name_size + 8
        min_off = 4 + dir_bytes + sum(cnt * entry_len for _, cnt, _ in dirs)
        if min_off > file_size:
            continue
        entries = []
        valid = True
        for ext, cnt, table_off in dirs:
            span = cnt * entry_len
            if table_off + span > file_size:
                valid = False
                break
            handle.seek(table_off)
            chunk = handle.read(span)
            for pos in range(cnt):
                at = pos * entry_len
                raw_name = chunk[at:at + name_size].split(b"\x00", 1)[0]
                try:
                    stem = raw_name.decode("cp932")
                except UnicodeDecodeError:
                    valid = False
                    break
                size, offset = struct.unpack_from("<II", chunk, at + name_size)
                if not stem or offset < min_off or offset + size > file_size:
                    valid = False
                    break
                entries.append((f"{stem}.{ext}", offset, size))
            if not valid:
                break
        if valid and entries:
            return entries
    return None


def willplus_arc_entries(path):
    """Parse one WillPlus/AdvHD ARC archive (Pulltop UTF-16LE or legacy Will)."""
    arc_path = Path(path)
    try:
        file_size = arc_path.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"willplus: cannot stat {arc_path}: {exc}") from exc
    with open(arc_path, "rb") as handle:
        entries = _willplus_parse_pulltop(handle, file_size, arc_path.name)
        if entries is None:
            entries = _willplus_parse_will_arc(handle, file_size, arc_path.name)
    if entries is None:
        raise RenderEvidenceError(
            f"willplus: {arc_path.name} is neither Pulltop nor legacy Will ARC layout")
    return entries


def willplus_pnap_records(blob):
    """Parse one WillPlus PNAP sprite atlas into `(canvas_w, canvas_h, records)`."""
    if len(blob) < 20 or blob[:4] != b"PNAP":
        raise RenderEvidenceError("willplus: invalid PNAP header")
    canvas_w, canvas_h, count = struct.unpack_from("<III", blob, 8)
    table_end = 20 + count * 40
    if count <= 0 or table_end > len(blob):
        raise RenderEvidenceError("willplus: PNAP record table truncated")
    pos = table_end
    records = []
    for idx in range(count):
        rec_at = 20 + idx * 40
        _ox, _oy, rw, rh = struct.unpack_from("<iiII", blob, rec_at + 8)
        rsz = struct.unpack_from("<I", blob, rec_at + 36)[0]
        if pos + rsz > len(blob):
            raise RenderEvidenceError(f"willplus: PNAP record {idx} past end")
        if rsz > 0:
            records.append((idx, rw, rh, pos, rsz))
            pos += rsz
    return canvas_w, canvas_h, records


def _willplus_resolve_root(root):
    root = Path(root)
    if not root.is_dir():
        raise RenderEvidenceError(f"willplus: game directory not found: {root}")
    arcs = sorted(
        (p for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".arc"),
        key=lambda p: p.name.lower(),
    )
    if arcs:
        return root, arcs
    data_dir = root / "Data"
    if data_dir.is_dir():
        arcs = sorted(
            (p for p in data_dir.iterdir() if p.is_file() and p.suffix.lower() == ".arc"),
            key=lambda p: p.name.lower(),
        )
        if arcs:
            return data_dir, arcs
    raise RenderEvidenceError(f"willplus: no *.arc archives found under {root}")


def _willplus_scan(root):
    base, arc_files = _willplus_resolve_root(root)
    resources = []
    image_locators = []
    non_media = 0
    seen = set()
    for arc in arc_files:
        for entry_name, offset, size in willplus_arc_entries(arc):
            ext = _ext_lower(entry_name)
            if ext in ("pna", "mos", "wip", "msk") or ext in _COMMON_IMAGE_EXTS:
                kind = "image"
                fmt = "jpg" if ext == "jpeg" else ext
            elif ext in _COMMON_AUDIO_EXTS:
                kind = "audio"
                fmt = ext
            elif ext in _COMMON_VIDEO_EXTS:
                kind = "video"
                fmt = "mpg" if ext == "mpeg" else ext
            elif ext in _COMMON_FONT_EXTS:
                kind = "font"
                fmt = ext
            else:
                non_media += 1
                continue
            res_name = f"{arc.name}:{entry_name}"
            if (kind, res_name) in seen:
                continue
            seen.add((kind, res_name))
            resources.append(_make_resource_entry(
                kind, res_name, f"{arc.name} entry {entry_name}",
                entry_name, fmt, size))
            if kind == "image":
                image_locators.append((arc.name, entry_name, res_name, arc, offset, size, fmt))

    loose_candidates = []
    for item in sorted(base.iterdir(), key=lambda p: p.name.lower()):
        if item.is_file():
            loose_candidates.append(item)
        elif item.is_dir() and item.name.lower() in _WILLPLUS_LOOSE_SUBDIRS:
            for sub in sorted(item.rglob("*"), key=lambda p: p.as_posix().lower()):
                if sub.is_file():
                    loose_candidates.append(sub)
    for path in loose_candidates:
        if path.suffix.lower() == ".arc":
            continue
        rel = path.relative_to(base).as_posix()
        ext = _ext_lower(path.name)
        size = path.stat().st_size
        kind = None
        fmt = ext
        if ext in _COMMON_VIDEO_EXTS:
            kind = "video"
            fmt = "mpg" if ext == "mpeg" else ext
        elif ext == "dat":
            sniffed = _sniff_video_format(_read_file_head(path, 16))
            if sniffed:
                kind = "video"
                fmt = sniffed
        elif ext in _COMMON_AUDIO_EXTS:
            kind = "audio"
        elif ext in _COMMON_FONT_EXTS:
            kind = "font"
        elif ext in _COMMON_IMAGE_EXTS or ext in ("pna", "mos", "wip", "msk"):
            kind = "image"
            fmt = "jpg" if ext == "jpeg" else ext
        if kind is None or (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"loose {rel}", path.name, fmt, size))
        if kind == "image":
            image_locators.append(("", path.name, rel, path, 0, size, fmt))

    if not resources:
        raise RenderEvidenceError(
            f"willplus: {len(arc_files)} *.arc archive(s) under {base} contain no media resources")
    boundaries = [{
        "id": "willplus:arc-non-media",
        "detail": (
            f"scanned {len(arc_files)} *.arc archive(s) under {base.name}; "
            f"{non_media} non-media script/shader entries excluded"),
        "arc_count": len(arc_files),
        "non_media_entries": non_media,
    }]
    return base, arc_files, resources, image_locators, boundaries


def _willplus_pick_title_locator(image_locators):
    for loc in image_locators:
        if loc[1].lower() == "sys_title.pna":
            return loc
    for loc in image_locators:
        if "title" in loc[1].lower() and loc[6] in ("pna", "png", "jpg", "jpeg"):
            return loc
    for loc in image_locators:
        if loc[6] in ("pna", "png", "jpg", "jpeg"):
            return loc
    return None


def willplus_expected_assets(game_dir):
    base, arc_files, _resources, image_locators, _boundaries = _willplus_scan(game_dir)
    picked = _willplus_pick_title_locator(image_locators)
    if picked is None:
        raise RenderEvidenceError(f"willplus: no decodable title image found under {base}")
    _arc_name, entry_name, res_name, file_path, offset, size, fmt = picked
    raw = _read_file_slice(file_path, offset, size, f"willplus {res_name}")
    alternates = []
    if fmt == "pna":
        canvas_w, canvas_h, records = willplus_pnap_records(raw)
        png_records = [
            rec for rec in records
            if raw[rec[3]:rec[3] + len(PNG_MAGIC)] == PNG_MAGIC
        ]
        if not png_records:
            raise RenderEvidenceError(f"willplus: {res_name} carries no PNG records")
        full_canvas = [
            rec for rec in png_records
            if rec[1] == canvas_w and rec[2] == canvas_h
        ]
        chosen = full_canvas if full_canvas else [max(png_records, key=lambda r: r[4])]
        primary_rec = chosen[0]
        payload = raw[primary_rec[3]:primary_rec[3] + primary_rec[4]]
        decoded = decode_image(payload)
        for alt_rec in chosen[1:12]:
            alt_bytes = raw[alt_rec[3]:alt_rec[3] + alt_rec[4]]
            decode_image(alt_bytes)
            alternates.append(alt_bytes)
    else:
        payload = raw
        decoded = decode_image(payload)
    spec = {
        "step": "title",
        "name": entry_name,
        "resource": res_name,
        "kind": decoded["kind"],
        "size": decoded["size"],
        "bytes": payload,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "required": True,
    }
    if alternates:
        spec["alternates"] = alternates
    return _carryover_asset_doc("willplus", f"{base} ({len(arc_files)} arc)", {
        "title-background": spec,
    })


def _willplus_expected_resources(game_dir):
    base, arc_files, resources, image_locators, boundaries = _willplus_scan(game_dir)
    picked = _willplus_pick_title_locator(image_locators)
    key_resources = {}
    if picked is not None:
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked[2]:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked[2]
                break
    return _carryover_resource_doc(
        "willplus", f"{base} ({len(arc_files)} arc)", resources, key_resources, boundaries)


def _qlie_padw(left, right):
    result = 0
    for index in range(4):
        lane = ((left >> (index * 16)) & 0xFFFF) + ((right >> (index * 16)) & 0xFFFF)
        result |= (lane & 0xFFFF) << (index * 16)
    return result


def _qlie_padd(left, right):
    low = ((left & 0xFFFFFFFF) + (right & 0xFFFFFFFF)) & 0xFFFFFFFF
    high = (((left >> 32) + (right >> 32)) & 0xFFFFFFFF) << 32
    return low | high


def _qlie_padb(left, right):
    result = 0
    for index in range(8):
        lane = ((left >> (index * 8)) & 0xFF) + ((right >> (index * 8)) & 0xFF)
        result |= (lane & 0xFF) << (index * 8)
    return result


def _qlie_derive_seed(data):
    key = 0
    result = 0
    for offset in range(0, len(data) - 7, 8):
        key = _qlie_padw(key, 0x0307030703070307)
        block = struct.unpack_from("<Q", data, offset)[0]
        result = _qlie_padw(result, block ^ key)
    result ^= result >> 32
    return result & 0x0FFFFFFF


class _QlieMersenne:
    def __init__(self, seed):
        state = [0] * 64
        state[0] = seed
        for index in range(1, 64):
            state[index] = (
                (state[index - 1] ^ (state[index - 1] >> 30)) * 1712438297 + index
            ) & 0xFFFFFFFF
        self.state = state
        self.offset = 64

    def next(self):
        state = self.state
        if self.offset >= 64:
            for index in range(63):
                mixed = (state[index] & 0x80000000) | ((state[index + 1] & 0x7FFFFFFF) >> 1)
                state[index] = (
                    state[(index + 39) % 64] ^ mixed
                    ^ (0x9908B0DF if state[index + 1] & 1 else 0)
                ) & 0xFFFFFFFF
            mixed = (state[63] & 0x80000000) | ((state[0] & 0x7FFFFFFF) >> 1)
            state[63] = (state[38] ^ mixed ^ (0x9908B0DF if state[63] & 1 else 0)) & 0xFFFFFFFF
            self.offset = 0
        value = state[self.offset]
        self.offset += 1
        value ^= value >> 11
        value ^= (value << 7) & 0x9C4F88E3
        value ^= (value << 15) & 0xE7F70000
        value ^= value >> 18
        return value & 0xFFFFFFFF

    def wide(self):
        return self.next() | (self.next() << 32)

    def xor_state(self, key):
        for index in range(min(len(key) // 4, 64)):
            self.state[index] ^= struct.unpack_from("<I", key, index * 4)[0]


def _qlie_feedback_decrypt(data, seed):
    output = bytearray(data)
    initial = ((seed + len(data)) & 0xFFFFFFFF) ^ 0xFEC9753E
    previous = initial | (initial << 32)
    key = 0xA73C5F9DA73C5F9D
    for offset in range(0, len(output) - (len(output) % 8), 8):
        key = _qlie_padd(key, 0xCE24F523CE24F523) ^ previous
        block = struct.unpack_from("<Q", output, offset)[0]
        value = block ^ key
        previous = value
        struct.pack_into("<Q", output, offset, value)
    return bytes(output)


def _qlie_decrypt(data, seed, name, key1, key2):
    if key1 is None and key2 is None:
        return _qlie_feedback_decrypt(data, seed)
    output = bytearray(data)
    mutator = 0x85F532
    state = 0x33F641
    for index, byte in enumerate(name):
        mutator = (mutator + byte * (index & 0xFF)) & 0xFFFFFFFF
        state ^= mutator
    length = len(data) & 0xFFFFFFFF
    state = (
        state + (seed ^ ((7 * length + length + mutator + (mutator ^ length ^ 0x8F32DC)) & 0xFFFFFFFF))
    ) & 0xFFFFFFFF
    state = ((state & 0xFFFFFF) * 9) & 0xFFFFFFFF
    if key2:
        state ^= 0x453A
    stream = _QlieMersenne(state)
    if key1:
        stream.xor_state(key1)
    if key2:
        stream.xor_state(key2)
    table = [stream.wide() for _ in range(16)]
    for _ in range(9):
        stream.next()
    state = stream.wide()
    index = stream.next() % 16
    for offset in range(0, len(output) - (len(output) % 8), 8):
        state ^= table[index]
        state = _qlie_padd(state, table[index])
        value = struct.unpack_from("<Q", output, offset)[0] ^ state
        struct.pack_into("<Q", output, offset, value)
        state = _qlie_padb(state, value) ^ value
        state = (state << 1) & 0xFFFFFFFEFFFFFFFE
        state = _qlie_padw(state, value)
        index = (index + 1) % 16
    return bytes(output)


def _qlie_decompress(data, size):
    pos = 0

    def take(count):
        nonlocal pos
        if pos + count > len(data):
            raise RenderEvidenceError("qlie: compressed stream is truncated")
        chunk = data[pos:pos + count]
        pos += count
        return chunk

    if take(4) != b"1PC\xff":
        raise RenderEvidenceError("qlie: entry is not in the QLIE compressed format")
    short = struct.unpack("<I", take(4))[0] > 0
    if struct.unpack("<I", take(4))[0] != size:
        raise RenderEvidenceError("qlie: compressed size header does not match the entry table")
    output = bytearray()
    while pos < len(data):
        direct = list(range(256))
        chained = [0] * 256
        index = 0
        while index < 256:
            count = take(1)[0]
            if count > 127:
                index += count - 127
                count = 0
                if index >= 256:
                    break
            for _ in range(count + 1):
                if index >= 256:
                    raise RenderEvidenceError("qlie: dictionary exceeded 256 entries")
                direct[index] = take(1)[0]
                if direct[index] != index:
                    chained[index] = take(1)[0]
                index += 1
        remaining = struct.unpack("<H" if short else "<I", take(2 if short else 4))[0]
        stack = []
        steps = 0
        while len(output) < size:
            steps += 1
            if steps > size * 512 + 1:
                raise RenderEvidenceError("qlie: dictionary cycle detected")
            if stack:
                value = stack.pop()
            else:
                if remaining == 0:
                    break
                remaining -= 1
                value = take(1)[0]
            if direct[value] == value:
                output.append(value)
            else:
                if len(stack) > 254:
                    raise RenderEvidenceError("qlie: dictionary stack overflow")
                stack.append(chained[value])
                stack.append(direct[value])
    if len(output) != size:
        raise RenderEvidenceError(
            f"qlie: decompressed size {len(output)} does not match {size}")
    return bytes(output)


def _qlie31_checksum(data):
    def add_lanes(left, right):
        result = 0
        for lane in range(4):
            shift = lane * 16
            lane_sum = (((left >> shift) & 0xFFFF) + ((right >> shift) & 0xFFFF)) & 0xFFFF
            result |= lane_sum << shift
        return result

    state = 0
    total = 0
    for offset in range(0, len(data) - (len(data) % 8), 8):
        state = add_lanes(state, 0xA35793A7A35793A7)
        block = struct.unpack_from("<Q", data, offset)[0]
        added = add_lanes(total, block ^ state)
        low = ((added & 0xFFFFFFFF) << 3 | (added & 0xFFFFFFFF) >> 29) & 0xFFFFFFFF
        high = (((added >> 32) & 0xFFFFFFFF) << 3 | ((added >> 32) & 0xFFFFFFFF) >> 29) & 0xFFFFFFFF
        total = low | (high << 32)

    def lane(index):
        value = (total >> (16 * index)) & 0xFFFF
        return value - 0x10000 if value & 0x8000 else value

    return (lane(0) * lane(2) + lane(1) * lane(3)) & 0xFFFFFFFF


def _qlie31_filename(raw, seed):
    if len(raw) % 2:
        raise RenderEvidenceError("qlie: 3.1 entry name has an odd byte length")
    count = len(raw) // 2
    salt = (count * count ^ count ^ 0x3E13 ^ (seed >> 16) ^ seed) & 0xFFFF
    state = salt
    units = []
    for index in range(count):
        state = (state * 8 + salt + index) & 0xFFFFFFFF
        pair = struct.unpack_from("<H", raw, index * 2)[0]
        units.append(pair ^ (state & 0xFFFF))
    try:
        return struct.pack(f"<{count}H", *units).decode("utf-16-le")
    except UnicodeDecodeError as exc:
        raise RenderEvidenceError("qlie: 3.1 entry name is not UTF-16") from exc


def _qlie31_entries(handle, size, label):
    footer = size - 28
    seed_at = size - 0x41C
    if seed_at < 0:
        raise RenderEvidenceError(f"qlie: {label} is too small for FilePackVer3.1")
    handle.seek(seed_at)
    seed_bytes = handle.read(256)
    if len(seed_bytes) != 256:
        raise RenderEvidenceError(f"qlie: {label} key table is truncated")
    seed = _qlie31_checksum(seed_bytes) & 0x0FFFFFFF
    handle.seek(footer)
    tail = handle.read(28)
    count = struct.unpack_from("<I", tail, 16)[0]
    table_offset = struct.unpack_from("<Q", tail, 20)[0]
    if count > _QLIE_MAX_PACK_ENTRIES:
        raise RenderEvidenceError(f"qlie: {label} entry count {count} exceeds budget")
    if table_offset > seed_at:
        raise RenderEvidenceError(f"qlie: {label} index offset {table_offset} is invalid")
    handle.seek(table_offset)
    table = handle.read(seed_at - table_offset)
    pos = 0

    def take(count):
        nonlocal pos
        if pos + count > len(table):
            raise RenderEvidenceError(f"qlie: {label} index is truncated")
        chunk = table[pos:pos + count]
        pos += count
        return chunk

    entries = []
    for _ in range(count):
        chars = struct.unpack("<H", take(2))[0]
        if chars == 0 or chars > 4096:
            raise RenderEvidenceError(f"qlie: {label} 3.1 name length {chars} is invalid")
        name = _qlie31_filename(take(chars * 2), seed)
        offset = struct.unpack("<Q", take(8))[0]
        stored = struct.unpack("<I", take(4))[0]
        expanded = struct.unpack("<I", take(4))[0]
        compressed = struct.unpack("<I", take(4))[0] != 0
        cipher = struct.unpack("<I", take(4))[0]
        checksum = struct.unpack("<I", take(4))[0]
        if expanded > _QLIE_MAX_ENTRY_SIZE:
            raise RenderEvidenceError(f"qlie: {label} entry {name} exceeds size budget")
        if offset + stored > table_offset:
            raise RenderEvidenceError(f"qlie: {label} entry {name} overlaps the index")
        if cipher > 2:
            raise RenderEvidenceError(
                f"qlie: {label} entry {name} uses unsupported cipher {cipher}")
        entries.append({
            "name": name, "offset": offset, "stored": stored, "size": expanded,
            "compressed": compressed, "encrypted": cipher != 0,
            "cipher": cipher, "checksum": checksum, "version": 31,
        })
    return seed, entries, table_offset


def qlie_pack_entries(path):
    """Parse one FilePackVer3.0/3.1 index and return `(seed, entries, offset)`."""
    pack = Path(path)
    try:
        size = pack.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"qlie: cannot stat {pack}: {exc}") from exc
    label = pack.name
    if size < 28:
        raise RenderEvidenceError(f"qlie: pack {label} is too small ({size} bytes)")
    try:
        with open(pack, "rb") as handle:
            handle.seek(size - 28)
            tail = handle.read(28)
            if tail[:16] == _QLIE_PACK_V31_MAGIC:
                return _qlie31_entries(handle, size, label)
            if tail[:16] != _QLIE_PACK_MAGIC:
                raise RenderEvidenceError(
                    f"qlie: {label} is not a FilePackVer3.0/3.1 archive")
            count = struct.unpack_from("<I", tail, 16)[0]
            table_offset = struct.unpack_from("<Q", tail, 20)[0]
            if count > _QLIE_MAX_PACK_ENTRIES:
                raise RenderEvidenceError(f"qlie: {label} entry count {count} exceeds budget")
            if table_offset > size - 28:
                raise RenderEvidenceError(f"qlie: {label} index offset {table_offset} is invalid")
            handle.seek(table_offset)
            table = handle.read(size - 28 - table_offset)
    except OSError as exc:
        raise RenderEvidenceError(f"qlie: cannot read {pack}: {exc}") from exc
    pos = 0

    def take(count):
        nonlocal pos
        if pos + count > len(table):
            raise RenderEvidenceError(f"qlie: {label} index is truncated")
        chunk = table[pos:pos + count]
        pos += count
        return chunk

    for _ in range(count):
        name_size = struct.unpack("<H", take(2))[0]
        take(name_size + 28)
    header = take(28)
    if not (header.startswith(b"HashVer1.3\x00") or header.startswith(b"HashVer1.4\x00")):
        raise RenderEvidenceError(f"qlie: {label} hash directory header is unsupported")
    hash14 = header.startswith(b"HashVer1.4\x00")
    extra = struct.unpack("<I", take(4))[0]
    take(extra)
    key_offset = len(table) - _QLIE_KEY_BYTES
    if key_offset < 0:
        raise RenderEvidenceError(f"qlie: {label} key table is missing")
    if pos + (72 if hash14 else 36) != key_offset:
        raise RenderEvidenceError(f"qlie: {label} hash/key trailer layout is invalid")
    seed = _qlie_derive_seed(table[key_offset:key_offset + 256])
    pos = 0
    entries = []
    for _ in range(count):
        name_size = struct.unpack("<H", take(2))[0]
        raw = bytearray(take(name_size))
        marker = ((seed ^ 0x3E) + name_size) & 0xFF
        for index in range(name_size):
            position = (index + 1) & 0xFF
            raw[index] ^= ((position ^ marker) + position) & 0xFF
        try:
            name = bytes(raw).decode("cp932")
        except UnicodeDecodeError as exc:
            raise RenderEvidenceError(f"qlie: {label} entry name is not CP932") from exc
        offset = struct.unpack("<Q", take(8))[0]
        stored = struct.unpack("<I", take(4))[0]
        expanded = struct.unpack("<I", take(4))[0]
        compressed = struct.unpack("<I", take(4))[0] > 0
        encrypted = struct.unpack("<I", take(4))[0] > 0
        take(4)
        if stored > _QLIE_MAX_ENTRY_SIZE or expanded > _QLIE_MAX_ENTRY_SIZE:
            raise RenderEvidenceError(f"qlie: {label} entry {name} exceeds size budget")
        if offset + stored > table_offset:
            raise RenderEvidenceError(
                f"qlie: {label} entry {name} points outside the payload area")
        entries.append({
            "name": name, "offset": offset, "stored": stored, "size": expanded,
            "compressed": compressed, "encrypted": encrypted,
            "cipher": 0, "checksum": None, "version": 30,
        })
    return seed, entries, table_offset


def _qlie_icon_key(data):
    component = b"\x06TImage\x0cIconKeyImage"
    marker = b"\x0cPicture.Data\x0a"
    keys = []
    start = 0
    while True:
        offset = data.find(component, start)
        if offset < 0:
            break
        start = offset + 1
        property_at = data.find(marker, offset, min(len(data), offset + 65536))
        if property_at < 0:
            continue
        value_at = property_at + len(marker)
        if value_at + 4 > len(data):
            continue
        length = struct.unpack_from("<I", data, value_at)[0]
        value_at += 4
        value = data[value_at:value_at + length]
        if len(value) < 262 or not value.startswith(b"\x05TIcon"):
            continue
        keys.append(bytes(value[6:262]))
    distinct = set(keys)
    if len(distinct) > 1:
        raise RenderEvidenceError("qlie: executable contains conflicting icon keys")
    return next(iter(distinct), None)


def _qlie_key_material(root):
    fkey = None
    for relative in ("DLL/key.fkey", "key.fkey"):
        path = Path(root) / relative
        if not path.is_file():
            continue
        if path.stat().st_size > 1024 * 1024:
            raise RenderEvidenceError(f"qlie: key file {path} exceeds budget")
        fkey = path.read_bytes()
        if len(fkey) < 256:
            raise RenderEvidenceError(f"qlie: key file {path} is shorter than 256 bytes")
        break
    icon_keys = []
    for path in sorted(Path(root).glob("*.exe")):
        lowered = path.name.lower()
        if lowered.startswith(("unins", "uninstall")) or path.name == "エンジン設定.exe":
            continue
        try:
            if path.stat().st_size > 128 * 1024 * 1024:
                continue
            key = _qlie_icon_key(path.read_bytes())
        except (OSError, RenderEvidenceError):
            continue
        if key is not None and key not in icon_keys:
            icon_keys.append(key)
    return {"fkey": fkey, "icon_keys": icon_keys}


def _qlie_resolve_key1(pack, entries, seed, key_material, key2):
    keyfile = next((
        entry for entry in entries
        if "pack_keyfile" in entry["name"].replace("\\", "/").rsplit("/", 1)[-1]
    ), None)
    base = key_material.get("fkey")
    if keyfile is None:
        return base
    raw = _read_file_slice(
        Path(pack), keyfile["offset"], keyfile["stored"], f"qlie {keyfile['name']}")
    data = _qlie_decrypt(raw, seed, keyfile["name"].encode("cp932"), base, key2)
    if keyfile["compressed"]:
        data = _qlie_decompress(data, keyfile["size"])
    if len(data) != keyfile["size"]:
        raise RenderEvidenceError(f"qlie: key entry {keyfile['name']} size mismatch")
    return data


def _qlie_entry_payload(pack, entry, seed, entries, key_material):
    path = Path(pack)
    raw = _read_file_slice(path, entry["offset"], entry["stored"], f"qlie {entry['name']}")
    size = entry["size"]
    if not entry["encrypted"]:
        data = _qlie_decompress(raw, size) if entry["compressed"] else raw
        if len(data) != size:
            raise RenderEvidenceError(f"qlie: entry {entry['name']} size mismatch")
        return data
    if entry.get("version") == 31:
        if entry["cipher"] != 0:
            raise RenderEvidenceError(
                f"qlie: FilePackVer3.1 cipher {entry['cipher']} for {entry['name']} is unsupported")
        data = _qlie_decompress(raw, size) if entry["compressed"] else raw
        if len(data) != size:
            raise RenderEvidenceError(f"qlie: entry {entry['name']} size mismatch")
        return data
    last_error = None
    for key2 in list(key_material.get("icon_keys") or ()) + [None]:
        try:
            key1 = _qlie_resolve_key1(path, entries, seed, key_material, key2)
        except (RenderEvidenceError, OSError, struct.error, ValueError) as exc:
            last_error = exc
            key1 = key_material.get("fkey")
        try:
            data = _qlie_decrypt(raw, seed, entry["name"].encode("cp932"), key1, key2)
            if entry["compressed"]:
                data = _qlie_decompress(data, size)
            if len(data) != size:
                raise RenderEvidenceError(f"qlie: entry {entry['name']} size mismatch")
            return data
        except (RenderEvidenceError, UnicodeEncodeError, struct.error) as exc:
            last_error = exc
            continue
    raise RenderEvidenceError(f"qlie: cannot decode entry {entry['name']}: {last_error}")


def _qlie_abmp_images(data):
    blob = bytes(data)
    if len(blob) < 16 or blob[:4] != b"abmp":
        raise RenderEvidenceError("qlie: ABMP header magic missing")
    at = 16
    total = len(blob)
    images = []
    while at < total:
        if at + 16 > total:
            raise RenderEvidenceError("qlie: ABMP section tag is truncated")
        tag = blob[at:at + 16].split(b"\x00", 1)[0]
        at += 16
        if tag.startswith(b"abdata"):
            if at + 4 > total:
                raise RenderEvidenceError("qlie: ABMP data section is truncated")
            size = struct.unpack_from("<I", blob, at)[0]
            at += 4 + size
            if at > total:
                raise RenderEvidenceError("qlie: ABMP data section runs past the container")
            continue
        if tag not in (b"abimage10", b"absound10"):
            raise RenderEvidenceError(f"qlie: unknown ABMP section {tag!r}")
        if at >= total:
            raise RenderEvidenceError("qlie: ABMP resource count is truncated")
        count = blob[at]
        at += 1
        for _ in range(count):
            if at + 18 > total:
                raise RenderEvidenceError("qlie: ABMP resource header is truncated")
            subtag = blob[at:at + 16].split(b"\x00", 1)[0]
            name_len = struct.unpack_from("<H", blob, at + 16)[0]
            at += 18
            if at + name_len > total:
                raise RenderEvidenceError("qlie: ABMP resource name is truncated")
            native_name = blob[at:at + name_len].decode("cp932", errors="replace")
            at += name_len
            if subtag in (b"absnddat11", b"abimgdat11", b"abimgdat13", b"abimgdat14"):
                if at + 2 > total:
                    raise RenderEvidenceError("qlie: ABMP hash name length is truncated")
                hash_len = struct.unpack_from("<H", blob, at)[0]
                at += 2 + hash_len
            elif subtag not in (b"abimgdat10", b"absnddat10"):
                raise RenderEvidenceError(f"qlie: unknown ABMP resource {subtag!r}")
            if at >= total:
                raise RenderEvidenceError("qlie: ABMP resource kind is truncated")
            kind = blob[at]
            at += 1
            if subtag == b"abimgdat14":
                at += 76
            if subtag == b"abimgdat13":
                at += 12
            if at + 4 > total:
                raise RenderEvidenceError("qlie: ABMP resource size is truncated")
            size = struct.unpack_from("<I", blob, at)[0]
            at += 4
            if at + size > total:
                raise RenderEvidenceError("qlie: ABMP resource payload is truncated")
            payload = blob[at:at + size]
            at += size
            if subtag.startswith(b"abimg"):
                if kind not in _QLIE_ABMP_IMAGE_KINDS:
                    raise RenderEvidenceError(f"qlie: ABMP image kind {kind} is unsupported")
                images.append({"kind": kind, "name": native_name, "bytes": payload})
    return images


def _qlie_pick_abmp_image(data, depth=0):
    records = _qlie_abmp_images(data)
    candidates = [rec for rec in records if rec["kind"] in (1, 2, 3) and rec["bytes"]]
    ordered = []
    for rec in candidates:
        if rec["name"].lower() in ("back", "bg", "background", "main"):
            ordered.append(rec)
    for rec in candidates:
        base = rec["name"].lower()
        if rec not in ordered and ("back" in base or "bg" in base):
            ordered.append(rec)
    ordered.extend(rec for rec in candidates if rec not in ordered)
    for rec in ordered:
        try:
            decode_image(rec["bytes"])
        except RenderEvidenceError:
            continue
        return rec["bytes"], rec["name"]
    if depth == 0:
        for rec in records:
            if rec["kind"] == 6 and rec["bytes"]:
                try:
                    return _qlie_pick_abmp_image(rec["bytes"], depth + 1)
                except RenderEvidenceError:
                    continue
    raise RenderEvidenceError("qlie: ABMP container carries no decodable image")


def _qlie_classify(name):
    normalized = name.replace("\\", "/")
    ext = _ext_lower(normalized)
    if ext in _QLIE_IMAGE_EXTS:
        return "image", ("jpg" if ext == "jpeg" else ext)
    if ext in _COMMON_AUDIO_EXTS:
        return "audio", ext
    if ext in _COMMON_VIDEO_EXTS:
        return "video", ("mpg" if ext == "mpeg" else ext)
    if ext in _COMMON_FONT_EXTS or "font" in normalized.lower().split("/")[:-1]:
        return "font", (ext or "dat")
    return None, None


def _qlie_resolve_root(root):
    root = Path(root)
    if not root.is_dir():
        raise RenderEvidenceError(f"qlie: game directory not found: {root}")

    def has_packs(path):
        game_data = path / "GameData"
        return (any(p.is_file() for p in game_data.glob("data*.pack"))
                or any(p.is_file() for p in path.glob("data*.pack")))

    if has_packs(root):
        return root
    found = []
    pending = [(root, 0)]
    skip = {"gamedata", "dll", "savedata", "save", "saves", "system", "movie", ".git", "__pycache__"}
    while pending:
        current, depth = pending.pop()
        if depth >= 8:
            continue
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for entry in entries:
            if not entry.is_dir() or entry.name.startswith(".") or entry.name.lower() in skip:
                continue
            if has_packs(entry):
                found.append(entry)
            else:
                pending.append((entry, depth + 1))
    unique = sorted(set(found))
    if len(unique) > 1:
        listed = ", ".join(str(path) for path in unique)
        raise RenderEvidenceError(f"qlie: multiple data*.pack roots under {root}: {listed}")
    if len(unique) == 1:
        return unique[0]
    return root


def _qlie_scan(game_dir):
    root = _qlie_resolve_root(game_dir)
    game_data = root / "GameData"
    packs = (sorted((p for p in game_data.glob("data*.pack") if p.is_file()),
                    key=lambda p: p.name.lower())
             if game_data.is_dir() else [])
    if not packs:
        packs = sorted((p for p in root.glob("data*.pack") if p.is_file()),
                       key=lambda p: p.name.lower())
    if not packs:
        raise RenderEvidenceError(f"qlie: no data*.pack archives found under {root}")
    resources = []
    image_locators = []
    non_media = 0
    seen = set()
    for pack in packs:
        seed, entries, _table_offset = qlie_pack_entries(pack)
        pack_rel = pack.relative_to(root).as_posix()
        for entry in entries:
            name = entry["name"]
            kind, fmt = _qlie_classify(name)
            if kind is None:
                non_media += 1
                continue
            res_name = f"{pack_rel}:{name}"
            if (kind, res_name) in seen:
                continue
            seen.add((kind, res_name))
            resources.append(_make_resource_entry(
                kind, res_name, f"{pack_rel} entry {name}", name, fmt, entry["size"]))
            if kind == "image":
                image_locators.append({
                    "name": name, "norm": name.replace("\\", "/").lower(),
                    "res_name": res_name, "kind": kind, "fmt": fmt,
                    "pack": pack, "entries": entries, "entry": entry, "seed": seed,
                    "path": None,
                })
    for path in sorted(root.rglob("*"), key=lambda p: p.as_posix().lower()):
        if not path.is_file():
            continue
        parts = path.relative_to(root).parts[:-1]
        if any(part.lower() in _QLIE_LOOSE_SKIP_DIRS for part in parts):
            continue
        if path.suffix.lower() == ".pack":
            continue
        rel = path.relative_to(root).as_posix()
        kind, fmt = _qlie_classify(rel)
        if kind is None or (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"loose {rel}", path.name, fmt, path.stat().st_size))
        if kind == "image":
            image_locators.append({
                "name": path.name, "norm": rel.lower(), "res_name": rel,
                "kind": kind, "fmt": fmt, "pack": None, "entries": None,
                "entry": None, "seed": None, "path": path,
            })
    if not resources:
        raise RenderEvidenceError(
            f"qlie: {len(packs)} data*.pack archive(s) under {root} contain no media resources")
    boundaries = [{
        "id": "qlie:pack-non-media",
        "detail": (f"scanned {len(packs)} data*.pack archive(s) under {root}; "
                   f"{non_media} non-media script/data entries excluded"),
        "pack_count": len(packs),
        "non_media_entries": non_media,
    }]
    return root, packs, resources, image_locators, boundaries


def _qlie_title_priority(locator):
    norm = locator["norm"]
    base = norm.rsplit("/", 1)[-1]
    ext = _ext_lower(base)
    image_exts = _QLIE_IMAGE_EXTS
    if norm.startswith("script/title/") and base in ("back.b", "bg.b", "background.b"):
        return 0
    if "title" in norm and base in ("back.b", "bg.b", "background.b"):
        return 1
    if norm.startswith("script/title/") and ext in image_exts:
        return 2
    if "title" in norm and ext in image_exts:
        return 3
    if ext == "b":
        return 4
    if ext in ("png", "jpg", "jpeg"):
        return 5
    return 99


def _qlie_title_candidates(image_locators):
    ordered = []
    for locator in image_locators:
        priority = _qlie_title_priority(locator)
        if priority < 99:
            ordered.append((priority, locator["norm"], locator))
    ordered.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in ordered]


def _qlie_pick_title_locator(image_locators):
    candidates = _qlie_title_candidates(image_locators)
    return candidates[0] if candidates else None


def _qlie_locator_image(locator, key_material):
    if locator["pack"] is not None:
        payload = _qlie_entry_payload(
            locator["pack"], locator["entry"], locator["seed"],
            locator["entries"], key_material)
    else:
        try:
            payload = Path(locator["path"]).read_bytes()
        except OSError as exc:
            raise RenderEvidenceError(f"qlie: cannot read {locator['path']}: {exc}") from exc
    if locator["fmt"] == "b" or payload[:4] == b"abmp":
        return _qlie_pick_abmp_image(payload)
    return payload, locator["name"]


def qlie_expected_assets(game_dir):
    root, packs, _resources, image_locators, _boundaries = _qlie_scan(game_dir)
    key_material = _qlie_key_material(root)
    last_error = None
    locator = None
    for candidate in _qlie_title_candidates(image_locators):
        try:
            payload, record_name = _qlie_locator_image(candidate, key_material)
            decoded = decode_image(payload)
            locator = candidate
            break
        except (RenderEvidenceError, OSError, struct.error, ValueError) as exc:
            last_error = exc
            continue
    if locator is None:
        raise RenderEvidenceError(
            f"qlie: no decodable title image found under {root}"
            + (f" ({last_error})" if last_error else ""))
    spec = {
        "step": "title",
        "name": record_name,
        "resource": locator["res_name"],
        "kind": decoded["kind"],
        "size": decoded["size"],
        "bytes": payload,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "required": True,
    }
    return _carryover_asset_doc(
        "qlie", f"{root} ({len(packs)} pack)", {"title-background": spec})


def _qlie_expected_resources(game_dir):
    root, packs, resources, image_locators, boundaries = _qlie_scan(game_dir)
    picked = _qlie_pick_title_locator(image_locators)
    key_resources = {}
    if picked is not None:
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked["res_name"]:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked["res_name"]
                break
    return _carryover_resource_doc(
        "qlie", f"{root} ({len(packs)} pack)", resources, key_resources, boundaries)


def _krkr_read_index(handle, size, at, label):
    table = bytearray()
    visited = set()
    while True:
        if at in visited or len(visited) >= 1024:
            raise RenderEvidenceError(f"krkr: {label} index chain is cyclic")
        visited.add(at)
        if at >= size:
            raise RenderEvidenceError(f"krkr: {label} index offset is beyond the archive")
        handle.seek(at)
        flag_bytes = handle.read(1)
        if not flag_bytes:
            raise RenderEvidenceError(f"krkr: {label} index header is truncated")
        flag = flag_bytes[0]
        method = flag & 0x7F
        if method > 1:
            raise RenderEvidenceError(f"krkr: {label} unsupported index method {flag:#x}")
        if method == 1:
            sizes = handle.read(16)
            if len(sizes) != 16:
                raise RenderEvidenceError(f"krkr: {label} index header is truncated")
            packed, decoded = struct.unpack("<QQ", sizes)
        else:
            sizes = handle.read(8)
            if len(sizes) != 8:
                raise RenderEvidenceError(f"krkr: {label} index header is truncated")
            packed = struct.unpack("<Q", sizes)[0]
            decoded = packed
        if packed > size or decoded > _KRKR_MAX_INDEX_BYTES:
            raise RenderEvidenceError(f"krkr: {label} index exceeds the byte limit")
        if len(table) + decoded > _KRKR_MAX_INDEX_BYTES:
            raise RenderEvidenceError(f"krkr: {label} index exceeds the byte limit")
        body_at = at + 1 + (16 if method == 1 else 8)
        if body_at + packed > size:
            raise RenderEvidenceError(f"krkr: {label} index chunk is truncated")
        handle.seek(body_at)
        chunk = handle.read(packed)
        if len(chunk) != packed:
            raise RenderEvidenceError(f"krkr: {label} index chunk is truncated")
        if method == 1:
            try:
                chunk = zlib.decompress(chunk)
            except zlib.error as exc:
                raise RenderEvidenceError(
                    f"krkr: {label} index zlib decode failed: {exc}") from exc
            if len(chunk) != decoded:
                raise RenderEvidenceError(f"krkr: {label} index decoded size mismatch")
        table.extend(chunk)
        if not flag & 0x80:
            return bytes(table)
        at = body_at + packed
        handle.seek(at)
        next_bytes = handle.read(8)
        if len(next_bytes) != 8:
            raise RenderEvidenceError(f"krkr: {label} index continuation is truncated")
        at = struct.unpack("<Q", next_bytes)[0]


def _krkr_parse_file(body, size, label):
    chunks = {}
    at = 0
    while at < len(body):
        if at + 12 > len(body):
            raise RenderEvidenceError(f"krkr: {label} file record is truncated")
        tag = body[at:at + 4]
        length = struct.unpack_from("<Q", body, at + 4)[0]
        start = at + 12
        if start + length > len(body):
            raise RenderEvidenceError(f"krkr: {label} file chunk is truncated")
        chunks[tag] = body[start:start + length]
        at = start + length
    info = chunks.get(b"info")
    segments = chunks.get(b"segm")
    adler = chunks.get(b"adlr")
    if info is None or segments is None or adler is None:
        raise RenderEvidenceError(f"krkr: {label} file record is missing info/segm/adlr chunks")
    if len(info) < 22:
        raise RenderEvidenceError(f"krkr: {label} info chunk is truncated")
    flags = struct.unpack_from("<I", info, 0)[0]
    chars = struct.unpack_from("<H", info, 20)[0]
    if 22 + chars * 2 > len(info):
        raise RenderEvidenceError(f"krkr: {label} file name is truncated")
    name = info[22:22 + chars * 2].decode("utf-16-le", errors="replace")
    if len(segments) % 28:
        raise RenderEvidenceError(f"krkr: {label} segment chunk has an invalid size")
    segs = []
    for offset in range(0, len(segments), 28):
        seg_flags = struct.unpack_from("<I", segments, offset)[0]
        start = struct.unpack_from("<Q", segments, offset + 4)[0]
        seg_size = struct.unpack_from("<Q", segments, offset + 12)[0]
        seg_stored = struct.unpack_from("<Q", segments, offset + 20)[0]
        if seg_flags & ~7:
            raise RenderEvidenceError(f"krkr: {label} unsupported segment flags {seg_flags:#x}")
        if start + seg_stored > size:
            raise RenderEvidenceError(f"krkr: {label} segment points beyond the archive")
        segs.append({"compressed": bool(seg_flags & 7), "offset": start,
                     "size": seg_size, "stored": seg_stored})
    return {
        "name": name,
        "adler": struct.unpack_from("<I", adler, 0)[0] if len(adler) >= 4 else 0,
        "flags": flags,
        "size": sum(seg["size"] for seg in segs),
        "stored": sum(seg["stored"] for seg in segs),
        "segments": segs,
    }


def krkr_xp3_entries(path):
    """Parse one XP3 v1/v2 index (plain or zlib) and return file records."""
    archive = Path(path)
    try:
        size = archive.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"krkr: cannot stat {archive}: {exc}") from exc
    label = archive.name
    try:
        with open(archive, "rb") as handle:
            header = handle.read(23)
            if len(header) < 23 or header[:11] != _KRKR_XP3_MAGIC:
                raise RenderEvidenceError(f"krkr: {label} XP3 magic mismatch")
            first = struct.unpack_from("<Q", header, 11)[0]
            version = struct.unpack_from("<I", header, 19)[0]
            if version == 1:
                if first + 17 > size:
                    raise RenderEvidenceError(f"krkr: {label} version 2 header is truncated")
                handle.seek(first)
                extra = handle.read(17)
                if len(extra) != 17:
                    raise RenderEvidenceError(f"krkr: {label} version 2 header is truncated")
                table_offset = struct.unpack_from("<Q", extra, 9)[0]
            else:
                table_offset = first
            table = _krkr_read_index(handle, size, table_offset, label)
    except OSError as exc:
        raise RenderEvidenceError(f"krkr: cannot read {archive}: {exc}") from exc
    names = {}
    entries = []
    position = 0
    while position < len(table):
        if position + 12 > len(table):
            raise RenderEvidenceError(f"krkr: {label} index record is truncated")
        tag = table[position:position + 4]
        length = struct.unpack_from("<Q", table, position + 4)[0]
        start = position + 12
        if start + length > len(table):
            raise RenderEvidenceError(f"krkr: {label} index record is truncated")
        body = table[start:start + length]
        position = start + length
        if tag == b"File":
            entry = _krkr_parse_file(body, size, label)
            entry["name"] = names.get(entry["adler"], entry["name"])
            entries.append(entry)
        elif tag in (b"hnfn", b"eliF"):
            if len(body) < 6:
                raise RenderEvidenceError(f"krkr: {label} name record is truncated")
            adler = struct.unpack_from("<I", body, 0)[0]
            chars = struct.unpack_from("<H", body, 4)[0]
            if 6 + chars * 2 > len(body):
                raise RenderEvidenceError(f"krkr: {label} name record is truncated")
            names[adler] = body[6:6 + chars * 2].decode("utf-16-le", errors="replace")
        else:
            raise RenderEvidenceError(f"krkr: {label} unsupported index record {tag!r}")
    return entries


def krkr_xp3_read_entry(path, entry):
    """Read and decompress all segments of one XP3 file record."""
    archive = Path(path)
    parts = []
    try:
        with open(archive, "rb") as handle:
            for segment in entry["segments"]:
                handle.seek(segment["offset"])
                raw = handle.read(segment["stored"])
                if len(raw) != segment["stored"]:
                    raise RenderEvidenceError(f"krkr: {archive.name} segment is truncated")
                if segment["compressed"]:
                    try:
                        raw = zlib.decompress(raw)
                    except zlib.error as exc:
                        raise RenderEvidenceError(
                            f"krkr: {archive.name} segment zlib decode failed: {exc}") from exc
                if len(raw) != segment["size"]:
                    raise RenderEvidenceError(f"krkr: {archive.name} segment size mismatch")
                parts.append(raw)
    except OSError as exc:
        raise RenderEvidenceError(f"krkr: cannot read {archive}: {exc}") from exc
    return b"".join(parts)


def _krkr_classify(name):
    normalized = name.replace("\\", "/")
    ext = _ext_lower(normalized)
    if ext in _KRKR_IMAGE_EXTS:
        return "image", ("jpg" if ext == "jpeg" else ext)
    if ext in _COMMON_AUDIO_EXTS:
        return "audio", ext
    if ext in _COMMON_VIDEO_EXTS:
        return "video", ("mpg" if ext == "mpeg" else ext)
    if ext in _COMMON_FONT_EXTS:
        return "font", ext
    return None, None


def _krkr_resolve_root(root):
    root = Path(root)
    if not root.is_dir():
        raise RenderEvidenceError(f"krkr: game directory not found: {root}")

    def is_root(path):
        if any(p.is_file() for p in path.glob("*.xp3")):
            return True
        if not (any(path.rglob("*.ks")) or any(path.rglob("*.tjs"))):
            return False
        return any((path / name).is_dir() for name in (
            "bgimage", "fgimage", "bgm", "sound", "voice", "movie", "image"))

    if is_root(root):
        return root
    found = []
    pending = [(root, 0)]
    skip = {".git", "__pycache__", "savedata", "save", "saves"}
    while pending:
        current, depth = pending.pop()
        if depth >= 8:
            continue
        try:
            entries = sorted(current.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for entry in entries:
            if not entry.is_dir() or entry.name.startswith(".") or entry.name.lower() in skip:
                continue
            if is_root(entry):
                found.append(entry)
            else:
                pending.append((entry, depth + 1))
    unique = sorted(set(found))
    if len(unique) > 1:
        listed = ", ".join(str(path) for path in unique)
        raise RenderEvidenceError(f"krkr: multiple game roots under {root}: {listed}")
    if len(unique) == 1:
        return unique[0]
    return root


def _krkr_scan(game_dir):
    root = _krkr_resolve_root(game_dir)
    xp3_files = sorted((p for p in root.glob("*.xp3") if p.is_file()),
                       key=lambda p: p.name.lower())
    resources = []
    image_locators = []
    non_media = 0
    seen = set()
    for archive in xp3_files:
        entries = krkr_xp3_entries(archive)
        for entry in entries:
            name = entry["name"].replace("\\", "/")
            kind, fmt = _krkr_classify(name)
            if kind is None:
                non_media += 1
                continue
            res_name = f"{archive.name}:{name}"
            if (kind, res_name) in seen:
                continue
            seen.add((kind, res_name))
            resources.append(_make_resource_entry(
                kind, res_name, f"{archive.name} entry {name}", name, fmt, entry["size"]))
            if kind == "image":
                image_locators.append({
                    "name": name, "norm": name.lower(), "res_name": res_name,
                    "kind": kind, "fmt": fmt, "archive": archive, "entry": entry,
                    "path": None,
                })
    script_found = False
    for path in sorted(root.rglob("*"), key=lambda p: p.as_posix().lower()):
        if not path.is_file():
            continue
        parts = path.relative_to(root).parts[:-1]
        if any(part.lower() in _KRKR_LOOSE_SKIP_DIRS for part in parts):
            continue
        if path.suffix.lower() == ".xp3":
            continue
        if path.suffix.lower() in (".ks", ".tjs"):
            script_found = True
        rel = path.relative_to(root).as_posix()
        kind, fmt = _krkr_classify(rel)
        if kind is None or (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"loose {rel}", path.name, fmt, path.stat().st_size))
        if kind == "image":
            image_locators.append({
                "name": path.name, "norm": rel.lower(), "res_name": rel,
                "kind": kind, "fmt": fmt, "archive": None, "entry": None, "path": path,
            })
    if not xp3_files and not script_found:
        raise RenderEvidenceError(
            f"krkr: no *.xp3 archive or KiriKiri scripts found under {root}")
    if not resources:
        raise RenderEvidenceError(f"krkr: no media resources found under {root}")
    boundaries = [{
        "id": "krkr:xp3-non-media",
        "detail": (f"scanned {len(xp3_files)} *.xp3 archive(s) under {root}; "
                   f"{non_media} non-media script/layout entries excluded"),
        "xp3_count": len(xp3_files),
        "non_media_entries": non_media,
    }]
    return root, xp3_files, resources, image_locators, boundaries


def _krkr_title_priority(locator):
    norm = locator["norm"]
    base = norm.rsplit("/", 1)[-1]
    ext = _ext_lower(base)
    if ext not in ("png", "jpg", "jpeg"):
        return 99
    if base in ("title_bg.png", "title_bg.jpg", "title_bg.jpeg"):
        return 0
    if norm.startswith("image/") and "title" in base and ("bg" in base or "back" in base):
        return 1
    if "title" in norm and ("bg" in norm or "back" in base):
        return 2
    if "title" in norm:
        return 3
    if "title" in base:
        return 4
    return 5


def _krkr_title_candidates(image_locators):
    ordered = []
    for locator in image_locators:
        priority = _krkr_title_priority(locator)
        if priority < 99:
            ordered.append((priority, locator["norm"], locator))
    ordered.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in ordered]


def _krkr_pick_title_locator(image_locators):
    candidates = _krkr_title_candidates(image_locators)
    return candidates[0] if candidates else None


def krkr_expected_assets(game_dir):
    root, xp3_files, _resources, image_locators, _boundaries = _krkr_scan(game_dir)
    last_error = None
    locator = None
    for candidate in _krkr_title_candidates(image_locators):
        try:
            if candidate["archive"] is not None:
                payload = krkr_xp3_read_entry(candidate["archive"], candidate["entry"])
            else:
                payload = Path(candidate["path"]).read_bytes()
            decoded = decode_image(payload)
            locator = candidate
            break
        except (RenderEvidenceError, OSError, struct.error, ValueError) as exc:
            last_error = exc
            continue
    if locator is None:
        raise RenderEvidenceError(
            f"krkr: no decodable title image found under {root}"
            + (f" ({last_error})" if last_error else ""))
    spec = {
        "step": "title",
        "name": locator["name"],
        "resource": locator["res_name"],
        "kind": decoded["kind"],
        "size": decoded["size"],
        "bytes": payload,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "required": True,
    }
    return _carryover_asset_doc(
        "krkr", f"{root} ({len(xp3_files)} xp3)", {"title-background": spec})


def _krkr_expected_resources(game_dir):
    root, xp3_files, resources, image_locators, boundaries = _krkr_scan(game_dir)
    picked = _krkr_pick_title_locator(image_locators)
    key_resources = {}
    if picked is not None:
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked["res_name"]:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked["res_name"]
                break
    return _carryover_resource_doc(
        "krkr", f"{root} ({len(xp3_files)} xp3)", resources, key_resources, boundaries)


# ---------------------------------------------------------------------------
# RealLive / Malie / Siglus (T3) resource derivation (pure standard library)
# ---------------------------------------------------------------------------

_REALLIVE_TOC_ENTRIES = 10_000
_REALLIVE_SCENE_HEADER_SIZE = 0x1D0
_REALLIVE_IMAGE_EXTS = frozenset(("g00", "pdt", "png", "bmp", "jpg"))
_REALLIVE_AUDIO_EXTS = frozenset(("nwa", "ogg", "wav", "ovk", "koe"))
_REALLIVE_VIDEO_EXTS = frozenset(("mpg", "wmv", "mp4", "avi"))
_REALLIVE_FONT_EXTS = frozenset(("ttf", "otf", "ttc"))

_MALIE_PACK_MAGIC = b"LIBP"
_MALIE_PACK_HEADER_SIZE = 16
_MALIE_DIRECTORY_RECORD_SIZE = 32
_MALIE_DIRECTORY_NAME_BYTES = 20
_MALIE_DIRECTORY_FLAG_MASK = 0x30000
_MALIE_OFFSET_UNIT = 1024
_MALIE_DATA_ALIGNMENT = 4096
_MALIE_MAX_PACK_ENTRIES = 200_000
_MALIE_MAX_ENTRY_SIZE = 512 * 1024 * 1024
_MALIE_MAX_DIRECTORY_DEPTH = 256
_MALIE_IMAGE_EXTS = frozenset(("png", "bmp", "jpg", "webp", "mgf", "dzi"))
_MALIE_AUDIO_EXTS = frozenset(("ogg", "wav", "opus"))
_MALIE_VIDEO_EXTS = frozenset(("ogv", "mp4", "mpg", "wmv"))
_MALIE_FONT_EXTS = frozenset(("ttf", "otf", "ttc"))

_SIGLUS_PACK_SIGNATURE = b"pack_scn"
_SIGLUS_PACK_HEADER_FIELDS = 23
_SIGLUS_PACK_HEADER_SIZE = _SIGLUS_PACK_HEADER_FIELDS * 4
_SIGLUS_MIN_HEADER_SIZE = 92
_SIGLUS_INDEX_LIST_OFS = 17
_SIGLUS_INDEX_LIST_CNT = 18
_SIGLUS_DATA_LIST_OFS = 19
_SIGLUS_DATA_LIST_CNT = 20
_SIGLUS_ORIGINAL_HEADER_SIZE = 22
_SIGLUS_IMAGE_EXTS = frozenset(("g00", "png", "bmp", "jpg"))
_SIGLUS_AUDIO_EXTS = frozenset(("ogg", "wav", "ovk", "owp", "nwa"))
_SIGLUS_VIDEO_EXTS = frozenset(("omv", "mp4", "wmv", "mpg"))
_SIGLUS_FONT_EXTS = frozenset(("ttf", "otf", "ttc"))

_TITLE_DECODABLE_EXTS = ("png", "jpg", "jpeg", "bmp")


def _classify_media(name, image_exts, audio_exts, video_exts, font_exts):
    ext = _ext_lower(name.replace("\\", "/"))
    if ext in image_exts:
        return "image", ("jpg" if ext == "jpeg" else ext)
    if ext in audio_exts:
        return "audio", ext
    if ext in video_exts:
        return "video", ("mpg" if ext == "mpeg" else ext)
    if ext in font_exts:
        return "font", ext
    return None, None


def _title_candidate_priority(locator, decodable_exts=_TITLE_DECODABLE_EXTS):
    norm = locator["norm"]
    base = norm.rsplit("/", 1)[-1]
    ext = _ext_lower(base)
    decodable = 0 if ext in decodable_exts else 1
    if "title" in norm and ("bg" in norm or "back" in base):
        rank = 0
    elif "title" in norm:
        rank = 1
    elif "bg" in base or "back" in base:
        rank = 2
    else:
        rank = 3
    return (decodable, rank)


def _ordered_title_locators(image_locators, decodable_exts=_TITLE_DECODABLE_EXTS):
    return sorted(
        image_locators,
        key=lambda locator: (
            _title_candidate_priority(locator, decodable_exts),
            locator["norm"],
            locator["res_name"],
        ),
    )


def _bmp_title_asset(data):
    """Decode an uncompressed 24/32-bit BMP title candidate into PNG bytes."""
    raw = bytes(data)
    if len(raw) < 26 or raw[:2] != b"BM":
        raise RenderEvidenceError("bmp: missing BM signature")
    pixel_offset = struct.unpack_from("<I", raw, 10)[0]
    dib_size = struct.unpack_from("<I", raw, 14)[0]
    if dib_size < 40 or 14 + dib_size > len(raw):
        raise RenderEvidenceError("bmp: DIB header is truncated")
    if pixel_offset < 14 + dib_size:
        raise RenderEvidenceError(
            f"bmp: pixel offset {pixel_offset} overlaps the DIB header")
    width, height = struct.unpack_from("<ii", raw, 18)
    planes, bpp = struct.unpack_from("<HH", raw, 26)
    compression = struct.unpack_from("<I", raw, 30)[0]
    if planes != 1 or bpp not in (24, 32) or compression != 0:
        raise RenderEvidenceError(
            f"bmp: unsupported format planes={planes} bpp={bpp} "
            f"compression={compression}")
    if width <= 0 or height == 0:
        raise RenderEvidenceError(f"bmp: bad size {width}x{height}")
    top_down = height < 0
    rows = abs(height)
    bytes_per_pixel = bpp // 8
    stride = ((width * bytes_per_pixel + 3) // 4) * 4
    if pixel_offset + stride * rows > len(raw):
        raise RenderEvidenceError("bmp: pixel data is truncated")
    rgb = bytearray(width * rows * 3)
    for y in range(rows):
        source_y = y if top_down else rows - 1 - y
        line = pixel_offset + source_y * stride
        target = y * width * 3
        for x in range(width):
            at = line + x * bytes_per_pixel
            rgb[target + x * 3:target + x * 3 + 3] = bytes(
                (raw[at + 2], raw[at + 1], raw[at]))
    return _encode_png_rgb(width, rows, bytes(rgb)), "bmp", (width, rows)


def _title_asset_doc(engine, source, image_locators, loader,
                     decodable_exts=_TITLE_DECODABLE_EXTS):
    for locator in _ordered_title_locators(image_locators, decodable_exts):
        try:
            payload, name = loader(locator)
        except (RenderEvidenceError, OSError, struct.error, ValueError):
            continue
        asset_bytes = payload
        try:
            decoded = decode_image(payload)
            kind = decoded["kind"]
            size = decoded["size"]
        except (RenderEvidenceError, struct.error, ValueError):
            if locator.get("fmt") != "bmp":
                continue
            try:
                asset_bytes, kind, size = _bmp_title_asset(payload)
            except (RenderEvidenceError, struct.error, ValueError):
                continue
        spec = {
            "step": "title",
            "name": name,
            "resource": locator["res_name"],
            "kind": kind,
            "size": size,
            "bytes": asset_bytes,
            "sha256": hashlib.sha256(asset_bytes).hexdigest(),
            "required": True,
        }
        return _carryover_asset_doc(engine, source, {"title-background": spec})
    return _carryover_asset_doc(engine, source, {})


def _resource_doc_with_title(engine, source, resources, image_locators, boundaries):
    key_resources = {}
    ordered = _ordered_title_locators(image_locators)
    if ordered:
        picked = ordered[0]
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked["res_name"]:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked["res_name"]
                break
    return _carryover_resource_doc(engine, source, resources, key_resources, boundaries)


def _loose_title_loader(engine, locator):
    try:
        return Path(locator["path"]).read_bytes(), locator["name"]
    except OSError as exc:
        raise RenderEvidenceError(
            f"{engine}: cannot read {locator['path']}: {exc}") from exc


def _reallive_root_file(root, wanted_lower):
    for candidate in sorted(root.iterdir(), key=lambda entry: entry.name.lower()):
        if candidate.is_file() and candidate.name.lower() == wanted_lower:
            return candidate
    return None


def _reallive_loose_scenes(root):
    scenes = {}
    for candidate in sorted(root.iterdir(), key=lambda entry: entry.name.lower()):
        if not candidate.is_file():
            continue
        upper = candidate.name.upper()
        if len(upper) == 12 and upper.startswith("SEEN") and upper.endswith(".TXT"):
            number = upper[4:8]
            if number.isdigit():
                scenes[int(number)] = candidate
    return scenes


def _reallive_check_scene_header(head, label):
    if len(head) < 4:
        raise RenderEvidenceError(f"reallive: {label} header is truncated")
    size = struct.unpack_from("<i", head, 0)[0]
    if size != _REALLIVE_SCENE_HEADER_SIZE:
        raise RenderEvidenceError(
            f"reallive: {label} scenario header size {size:#x} is not "
            f"{_REALLIVE_SCENE_HEADER_SIZE:#x}")


def _reallive_scan(game_dir):
    root = Path(game_dir)
    if not root.is_dir():
        raise RenderEvidenceError(f"reallive: game directory not found: {root}")
    if _reallive_root_file(root, "gameexe.ini") is None:
        raise RenderEvidenceError(f"reallive: Gameexe.ini not found under {root}")
    archive = _reallive_root_file(root, "seen.txt")
    loose_scenes = _reallive_loose_scenes(root)
    if archive is None and not loose_scenes:
        raise RenderEvidenceError(
            f"reallive: Seen.txt (or SEENnnnn.TXT scenes) not found under {root}")
    resources = []
    image_locators = []
    seen = set()
    scene_count = 0
    if archive is not None:
        toc_bytes = _REALLIVE_TOC_ENTRIES * 8
        try:
            size = archive.stat().st_size
        except OSError as exc:
            raise RenderEvidenceError(f"reallive: cannot stat {archive}: {exc}") from exc
        if size < toc_bytes:
            raise RenderEvidenceError(
                f"reallive: Seen.txt table is truncated ({size} bytes < {toc_bytes})")
        try:
            with archive.open("rb") as handle:
                toc = handle.read(toc_bytes)
                if len(toc) != toc_bytes:
                    raise RenderEvidenceError("reallive: Seen.txt table is truncated")
                for number in range(_REALLIVE_TOC_ENTRIES):
                    offset, length = struct.unpack_from("<II", toc, number * 8)
                    if offset == 0:
                        continue
                    if offset < toc_bytes or offset + length > size:
                        raise RenderEvidenceError(
                            f"reallive: Seen.txt scene {number} range exceeds the archive")
                    if length < _REALLIVE_SCENE_HEADER_SIZE:
                        raise RenderEvidenceError(
                            f"reallive: Seen.txt scene {number} is truncated ({length} bytes)")
                    handle.seek(offset)
                    _reallive_check_scene_header(
                        handle.read(4), f"Seen.txt scene {number}")
                    scene_count += 1
        except OSError as exc:
            raise RenderEvidenceError(f"reallive: cannot read {archive}: {exc}") from exc
        rel = archive.relative_to(root).as_posix()
        seen.add(("text", rel))
        resources.append(_make_resource_entry(
            "text", rel, f"loose {rel}", archive.name, "txt", size))
    for _number, path in sorted(loose_scenes.items()):
        try:
            payload = path.read_bytes()
        except OSError as exc:
            raise RenderEvidenceError(f"reallive: cannot read {path}: {exc}") from exc
        if len(payload) < _REALLIVE_SCENE_HEADER_SIZE:
            raise RenderEvidenceError(
                f"reallive: loose scene {path.name} is truncated ({len(payload)} bytes)")
        _reallive_check_scene_header(payload[:4], f"loose scene {path.name}")
        scene_count += 1
        rel = path.relative_to(root).as_posix()
        seen.add(("text", rel))
        resources.append(_make_resource_entry(
            "text", rel, f"loose {rel}", path.name, "txt", len(payload)))
    if scene_count == 0:
        raise RenderEvidenceError(f"reallive: Seen.txt contains no scene entries under {root}")
    for path in sorted(root.rglob("*"), key=lambda entry: entry.as_posix().lower()):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        kind, fmt = _classify_media(
            rel, _REALLIVE_IMAGE_EXTS, _REALLIVE_AUDIO_EXTS,
            _REALLIVE_VIDEO_EXTS, _REALLIVE_FONT_EXTS)
        if kind is None or (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"loose {rel}", path.name, fmt, path.stat().st_size))
        if kind == "image":
            image_locators.append({
                "name": path.name, "norm": rel.lower(), "res_name": rel,
                "kind": kind, "fmt": fmt, "path": path,
            })
    boundaries = [{
        "id": "reallive:seen-scenes",
        "detail": (
            f"Seen.txt/scene table carries {scene_count} scenario entries; "
            f"{len(resources)} resources registered under {root}"),
        "scene_count": scene_count,
    }]
    return root, resources, image_locators, boundaries


def reallive_expected_assets(game_dir):
    root, _resources, image_locators, _boundaries = _reallive_scan(game_dir)
    return _title_asset_doc(
        "reallive", str(root), image_locators,
        lambda locator: _loose_title_loader("reallive", locator))


def _reallive_expected_resources(game_dir):
    root, resources, image_locators, boundaries = _reallive_scan(game_dir)
    return _resource_doc_with_title(
        "reallive", str(root), resources, image_locators, boundaries)


def malie_pack_entries(path):
    """Parse one plaintext Malie LIBP archive directory tree and return its files."""
    archive = Path(path)
    try:
        size = archive.stat().st_size
        with archive.open("rb") as handle:
            header = handle.read(_MALIE_PACK_HEADER_SIZE)
            if len(header) != _MALIE_PACK_HEADER_SIZE:
                raise RenderEvidenceError(f"malie: {archive.name} header is truncated")
            if header[:4] != _MALIE_PACK_MAGIC:
                raise RenderEvidenceError(
                    f"malie: {archive.name} is not a plaintext LIBP archive")
            count, units = struct.unpack_from("<II", header, 4)
            if not 0 < count <= _MALIE_MAX_PACK_ENTRIES or units > _MALIE_MAX_PACK_ENTRIES:
                raise RenderEvidenceError(f"malie: {archive.name} index budget violated")
            table_bytes = count * _MALIE_DIRECTORY_RECORD_SIZE + units * 4
            if _MALIE_PACK_HEADER_SIZE + table_bytes > size:
                raise RenderEvidenceError(f"malie: {archive.name} index is truncated")
            table = handle.read(table_bytes)
            if len(table) != table_bytes:
                raise RenderEvidenceError(f"malie: {archive.name} index is truncated")
    except OSError as exc:
        raise RenderEvidenceError(f"malie: cannot read {archive}: {exc}") from exc
    base = (_MALIE_PACK_HEADER_SIZE + table_bytes + _MALIE_DATA_ALIGNMENT - 1) & ~(
        _MALIE_DATA_ALIGNMENT - 1)
    offsets = struct.unpack_from(f"<{units}I", table, count * _MALIE_DIRECTORY_RECORD_SIZE)
    records = [
        table[index * _MALIE_DIRECTORY_RECORD_SIZE:(index + 1) * _MALIE_DIRECTORY_RECORD_SIZE]
        for index in range(count)
    ]
    entries = []
    names = set()
    visited = set()
    stack = [(0, "", 0)]
    while stack:
        index, parent, depth = stack.pop()
        if index >= count or index in visited or depth > _MALIE_MAX_DIRECTORY_DEPTH:
            raise RenderEvidenceError(
                f"malie: {archive.name} directory table is cyclic or too deep")
        visited.add(index)
        record = records[index]
        raw_name = record[:_MALIE_DIRECTORY_NAME_BYTES]
        end = raw_name.find(b"\0")
        if end >= 0:
            raw_name = raw_name[:end]
        try:
            name = raw_name.decode("cp932").replace("\\", "/")
        except UnicodeDecodeError as exc:
            raise RenderEvidenceError(
                f"malie: {archive.name} entry name is not CP932") from exc
        flags, offset, length = struct.unpack_from(
            "<III", record, _MALIE_DIRECTORY_NAME_BYTES)
        current = name if not parent else (f"{parent}/{name}" if name else parent)
        if flags & _MALIE_DIRECTORY_FLAG_MASK:
            if offset >= units or length > _MALIE_MAX_ENTRY_SIZE:
                raise RenderEvidenceError(f"malie: {archive.name} entry table is invalid")
            position = base + offsets[offset] * _MALIE_OFFSET_UNIT
            if position + length > size or not current:
                raise RenderEvidenceError(
                    f"malie: {archive.name} entry is outside the archive: {current or '?'}")
            if (current.startswith("/") or ":" in current or "\0" in current
                    or any(part in ("", ".", "..") for part in current.split("/"))):
                raise RenderEvidenceError(
                    f"malie: {archive.name} entry path is invalid: {current!r}")
            if current in names:
                raise RenderEvidenceError(
                    f"malie: {archive.name} entry is duplicated: {current}")
            names.add(current)
            entries.append({"name": current, "offset": position, "size": length})
            continue
        if offset <= index or offset + length > count:
            raise RenderEvidenceError(f"malie: {archive.name} directory range is invalid")
        for child in reversed(range(offset, offset + length)):
            stack.append((child, current, depth + 1))
    return entries


def _malie_scan(game_dir):
    root = Path(game_dir)
    if not root.is_dir():
        raise RenderEvidenceError(f"malie: game directory not found: {root}")
    root_files = {
        entry.name.lower(): entry for entry in root.iterdir() if entry.is_file()
    }
    if "malie.ini" not in root_files:
        raise RenderEvidenceError(f"malie: malie.ini not found under {root}")
    data_packs = sorted(
        (entry for name, entry in root_files.items()
         if name.startswith("data") and name.endswith(".dat")),
        key=lambda entry: entry.name.lower())
    if not data_packs:
        raise RenderEvidenceError(f"malie: no data*.dat archives found under {root}")
    extra_packs = sorted(
        (entry for name, entry in root_files.items()
         if name.endswith(".pack")
         or (name.endswith(".dat") and not name.startswith("data"))),
        key=lambda entry: entry.name.lower())
    data_pack_set = set(data_packs)
    resources = []
    image_locators = []
    seen = set()
    non_media = 0
    parsed_packs = []
    encrypted = []
    for pack in data_packs + extra_packs:
        try:
            pack_size = pack.stat().st_size
            with pack.open("rb") as handle:
                magic = handle.read(4)
        except OSError as exc:
            raise RenderEvidenceError(f"malie: cannot read {pack}: {exc}") from exc
        if pack_size < _MALIE_PACK_HEADER_SIZE:
            raise RenderEvidenceError(
                f"malie: {pack.name} is truncated ({pack_size} bytes < "
                f"{_MALIE_PACK_HEADER_SIZE})")
        if pack in data_pack_set and magic != _MALIE_PACK_MAGIC:
            encrypted.append({"name": pack.name, "bytes": pack.stat().st_size})
            continue
        entries = malie_pack_entries(pack)
        parsed_packs.append(pack.name)
        for entry in entries:
            kind, fmt = _classify_media(
                entry["name"], _MALIE_IMAGE_EXTS, _MALIE_AUDIO_EXTS,
                _MALIE_VIDEO_EXTS, _MALIE_FONT_EXTS)
            if kind is None:
                non_media += 1
                continue
            res_name = f"{pack.name}:{entry['name']}"
            if (kind, res_name) in seen:
                continue
            seen.add((kind, res_name))
            resources.append(_make_resource_entry(
                kind, res_name, f"{pack.name} entry {entry['name']}",
                entry["name"], fmt, entry["size"]))
            if kind == "image":
                image_locators.append({
                    "name": entry["name"], "norm": entry["name"].lower(),
                    "res_name": res_name, "kind": kind, "fmt": fmt,
                    "archive": pack, "entry": entry, "path": None,
                })
    scanned = data_pack_set | set(extra_packs)
    for path in sorted(root.rglob("*"), key=lambda entry: entry.as_posix().lower()):
        if not path.is_file() or path in scanned:
            continue
        rel = path.relative_to(root).as_posix()
        kind, fmt = _classify_media(
            rel, _MALIE_IMAGE_EXTS, _MALIE_AUDIO_EXTS,
            _MALIE_VIDEO_EXTS, _MALIE_FONT_EXTS)
        if kind is None or (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"loose {rel}", path.name, fmt, path.stat().st_size))
        if kind == "image":
            image_locators.append({
                "name": path.name, "norm": rel.lower(), "res_name": rel,
                "kind": kind, "fmt": fmt, "archive": None, "entry": None, "path": path,
            })
    boundaries = [{
        "id": "malie:pack-non-media",
        "detail": (
            f"scanned {len(parsed_packs)} plaintext LIBP archive(s) under {root}; "
            f"{non_media} non-media entries excluded; "
            f"{len(encrypted)} encrypted CFI data*.dat archive(s) registered by metadata"),
        "pack_count": len(parsed_packs),
        "non_media_entries": non_media,
    }]
    if encrypted:
        boundaries.append({
            "id": "malie:encrypted-archive",
            "detail": (
                f"{len(encrypted)} encrypted CFI data*.dat archive(s) cannot be parsed "
                "as plaintext LIBP; inventory registers loose resources and overlay "
                "packs alongside their file metadata"),
            "encrypted_archives": encrypted,
        })
    return root, resources, image_locators, boundaries


def _malie_title_loader(locator):
    entry = locator.get("entry")
    if locator.get("archive") is not None and entry is not None:
        payload = _read_file_slice(
            locator["archive"], entry["offset"], entry["size"],
            f"malie:{locator['archive'].name}")
        return payload, entry["name"]
    try:
        return Path(locator["path"]).read_bytes(), locator["name"]
    except OSError as exc:
        raise RenderEvidenceError(f"malie: cannot read {locator['path']}: {exc}") from exc


def malie_expected_assets(game_dir):
    root, _resources, image_locators, _boundaries = _malie_scan(game_dir)
    return _title_asset_doc("malie", str(root), image_locators, _malie_title_loader)


def _malie_expected_resources(game_dir):
    root, resources, image_locators, boundaries = _malie_scan(game_dir)
    return _resource_doc_with_title(
        "malie", str(root), resources, image_locators, boundaries)


def _siglus_find_scene_pack(root):
    for parent in (root, root / "Data"):
        if not parent.is_dir():
            continue
        for candidate in sorted(parent.iterdir(), key=lambda entry: entry.name.lower()):
            if candidate.is_file() and candidate.name.lower() == "scene.pck":
                return candidate
    return None


def siglus_scene_pack_header(path):
    """Parse the 92-byte Siglus pack header and validate its scene index table."""
    archive = Path(path)
    try:
        size = archive.stat().st_size
        with archive.open("rb") as handle:
            head = handle.read(8)
            if len(head) < 8:
                raise RenderEvidenceError(f"siglus: {archive.name} header is truncated")
            start = 8 if head == _SIGLUS_PACK_SIGNATURE else 0
            handle.seek(start)
            raw = handle.read(_SIGLUS_PACK_HEADER_SIZE)
            if len(raw) != _SIGLUS_PACK_HEADER_SIZE:
                raise RenderEvidenceError(
                    f"siglus: {archive.name} header is truncated "
                    f"({len(raw)} bytes < {_SIGLUS_PACK_HEADER_SIZE})")
            header = struct.unpack(f"<{_SIGLUS_PACK_HEADER_FIELDS}i", raw)
            if header[0] < _SIGLUS_MIN_HEADER_SIZE or header[0] > size - start:
                raise RenderEvidenceError(f"siglus: {archive.name} header size is invalid")
            index_ofs = header[_SIGLUS_INDEX_LIST_OFS]
            index_cnt = header[_SIGLUS_INDEX_LIST_CNT]
            data_ofs = header[_SIGLUS_DATA_LIST_OFS]
            data_cnt = header[_SIGLUS_DATA_LIST_CNT]
            scene_count = data_cnt if data_cnt > 0 else index_cnt
            if scene_count <= 0:
                raise RenderEvidenceError(f"siglus: {archive.name} declares no scenes")
            if index_cnt < scene_count or index_ofs < start + _SIGLUS_PACK_HEADER_SIZE:
                raise RenderEvidenceError(
                    f"siglus: {archive.name} scene index table is invalid")
            if index_ofs + scene_count * 8 > size:
                raise RenderEvidenceError(
                    f"siglus: {archive.name} scene index table is truncated")
            if data_ofs < 0 or data_ofs > size:
                raise RenderEvidenceError(
                    f"siglus: {archive.name} scene data offset is invalid")
            handle.seek(index_ofs)
            table = handle.read(scene_count * 8)
            if len(table) != scene_count * 8:
                raise RenderEvidenceError(
                    f"siglus: {archive.name} scene index table is truncated")
            for scene_no in range(scene_count):
                offset, length = struct.unpack_from("<ii", table, scene_no * 8)
                if offset < 0 or length < 0 or data_ofs + offset + length > size:
                    raise RenderEvidenceError(
                        f"siglus: {archive.name} scene {scene_no} chunk points outside the pack")
    except OSError as exc:
        raise RenderEvidenceError(f"siglus: cannot read {archive}: {exc}") from exc
    return {
        "name": archive.name,
        "header_size": header[0],
        "scene_count": scene_count,
        "index_offset": index_ofs,
        "data_offset": data_ofs,
        "compressed": header[_SIGLUS_ORIGINAL_HEADER_SIZE] > 0,
    }


def _siglus_scan(game_dir):
    root = Path(game_dir)
    if not root.is_dir():
        raise RenderEvidenceError(f"siglus: game directory not found: {root}")
    root_names = {
        entry.name.lower() for entry in root.iterdir() if entry.is_file()
    }
    if "gameexe.dat" not in root_names and "gameexe.ini" not in root_names:
        raise RenderEvidenceError(f"siglus: Gameexe.dat/Gameexe.ini not found under {root}")
    scene_pack = _siglus_find_scene_pack(root)
    if scene_pack is None:
        raise RenderEvidenceError(f"siglus: Scene.pck not found under {root}")
    info = siglus_scene_pack_header(scene_pack)
    resources = []
    image_locators = []
    seen = set()
    for path in sorted(root.rglob("*"), key=lambda entry: entry.as_posix().lower()):
        if not path.is_file() or path == scene_pack:
            continue
        rel = path.relative_to(root).as_posix()
        kind, fmt = _classify_media(
            rel, _SIGLUS_IMAGE_EXTS, _SIGLUS_AUDIO_EXTS,
            _SIGLUS_VIDEO_EXTS, _SIGLUS_FONT_EXTS)
        if kind is None or (kind, rel) in seen:
            continue
        seen.add((kind, rel))
        resources.append(_make_resource_entry(
            kind, rel, f"loose {rel}", path.name, fmt, path.stat().st_size))
        if kind == "image":
            image_locators.append({
                "name": path.name, "norm": rel.lower(), "res_name": rel,
                "kind": kind, "fmt": fmt, "path": path,
            })
    boundaries = [{
        "id": "siglus:scene-pack",
        "detail": (
            f"parsed {scene_pack.relative_to(root).as_posix()} header "
            f"({info['scene_count']} scenes, header_size={info['header_size']}); "
            f"{len(resources)} media resources registered under {root}"),
        "scene_count": info["scene_count"],
    }]
    return root, resources, image_locators, boundaries


def siglus_expected_assets(game_dir):
    root, _resources, image_locators, _boundaries = _siglus_scan(game_dir)
    return _title_asset_doc(
        "siglus", str(root), image_locators,
        lambda locator: _loose_title_loader("siglus", locator))


def _siglus_expected_resources(game_dir):
    root, resources, image_locators, boundaries = _siglus_scan(game_dir)
    return _resource_doc_with_title(
        "siglus", str(root), resources, image_locators, boundaries)


# ---------------------------------------------------------------------------
# Godot 3/4 project directory, PCK (v1..v4) and embedded-PCK derivation
# ---------------------------------------------------------------------------

GODOT_IMAGE_EXTS = frozenset((
    "png", "jpg", "jpeg", "bmp", "webp", "svg", "ctex", "stex"))
GODOT_AUDIO_EXTS = frozenset((
    "ogg", "wav", "mp3", "opus", "oggvorbisstr", "sample"))
GODOT_FONT_EXTS = frozenset((
    "ttf", "otf", "ttc", "woff", "woff2", "fontdata"))
GODOT_VIDEO_EXTS = frozenset(("ogv", "webm", "mp4"))
_GODOT_SKIP_DIRS = frozenset((
    ".git", ".godot", ".import", "__pycache__", "node_modules", ".svn", ".hg"))
_GODOT_PROJECT_CONFIG_NAMES = ("project.godot", "project.binary", "engine.cfg")
_GODOT_TSCN_PATH_RE = re.compile(r'path\s*=\s*"res://([^"]+)"')
_GODOT_RES_PATH_RE = re.compile(rb"res://[A-Za-z0-9_./%+~@\-]+")
_GODOT_PCK_MAGIC = b"GDPC"


class _GodotSourceView:
    __slots__ = (
        "label", "kind", "major", "config_version", "is_csharp",
        "settings", "files", "boundaries")

    def __init__(self, label, kind, major, config_version, is_csharp,
                 settings, files, boundaries=None):
        self.label = str(label)
        self.kind = kind
        self.major = int(major)
        self.config_version = int(config_version)
        self.is_csharp = bool(is_csharp)
        self.settings = dict(settings or {})
        self.files = files
        self.boundaries = list(boundaries or ())


def _godot_norm_name(name):
    text = str(name).replace("\\", "/").strip()
    if text.startswith("res://"):
        text = text[len("res://"):]
    while text.startswith("./"):
        text = text[2:]
    return text.lstrip("/")


def _godot_config_text(raw):
    for encoding in ("utf-8-sig", "cp932", "gbk"):
        try:
            return bytes(raw).decode(encoding)
        except UnicodeDecodeError:
            continue
    return bytes(raw).decode("utf-8", errors="replace")


def _godot_config_string(value):
    text = str(value).strip()
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        body = text[1:-1]
        try:
            return json.loads('"' + body + '"')
        except ValueError:
            return body.replace('\\"', '"').replace("\\\\", "\\")
    return text


def _godot_parse_config_text(text):
    sections = {}
    current = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        match = re.match(r"^\[([^\]]+)\]$", line)
        if match:
            current = match.group(1).strip()
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        full = f"{current}/{key}" if current else key
        sections[full] = _godot_config_string(value)
    return sections


def _godot_config_version_from_text(text):
    match = re.search(r"^\s*config_version\s*=\s*(\d+)\s*$", text, re.MULTILINE)
    if match:
        version = int(match.group(1))
        if version not in (4, 5):
            raise RenderEvidenceError(
                f"godot: unsupported project config_version {version}")
        return version
    feature = re.search(
        r"config/features\s*=\s*(?:Packed|Pool)StringArray\(\s*\"(\d+)\.", text)
    if feature:
        major = int(feature.group(1))
        if major in (3, 4):
            return 4 if major == 3 else 5
    raise RenderEvidenceError("godot: project.godot has no supported config_version")


def _godot_feature_major(text):
    match = re.search(
        r"config/features\s*=\s*(?:Packed|Pool)StringArray\(([^)]*)\)", text)
    if not match:
        return None
    version = re.search(r"\"(\d+)\.\d+", match.group(1))
    return int(version.group(1)) if version else None


def _godot_text_is_csharp(text, names):
    if text and re.search(r"^\s*\[(?:dotnet|mono)\]\s*$", text, re.MULTILINE):
        return True
    for name in names:
        lower = name.lower()
        if lower.endswith(".csproj") or lower.endswith(".cs"):
            return True
        if lower.startswith(".mono/"):
            return True
    return False


def _godot_binary_settings(payload):
    data = bytes(payload)
    settings = {}
    for setting in ("application/boot_splash/image",
                    "application/config/icon",
                    "application/run/main_scene"):
        needle = setting.encode("utf-8")
        start = 0
        while True:
            index = data.find(needle, start)
            if index < 0:
                break
            window = data[index + len(needle):index + len(needle) + 160]
            match = _GODOT_RES_PATH_RE.search(window)
            if match:
                settings[setting] = match.group(0).decode("utf-8", "replace")
                break
            start = index + 1
    return settings


def _godot_pck_read_table(path, pack_start=0, pack_size=None):
    path = Path(path)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"godot: cannot stat {path}: {exc}") from exc
    pack_end = size if pack_size is None else pack_start + int(pack_size)
    if pack_start < 0 or pack_end > size or pack_start + 40 > pack_end:
        raise RenderEvidenceError(
            f"godot: PCK header is truncated in {path} at {pack_start}")

    def read_at(offset, count, field):
        if offset < pack_start or offset + count > pack_end:
            raise RenderEvidenceError(
                f"godot: PCK {path} truncated while reading {field} at {offset}")
        with open(path, "rb") as handle:
            handle.seek(offset)
            raw = handle.read(count)
        if len(raw) != count:
            raise RenderEvidenceError(
                f"godot: PCK {path} truncated while reading {field} at {offset}")
        return raw

    header = read_at(pack_start, 40, "header")
    magic, version, ver_major, ver_minor, ver_patch = struct.unpack_from(
        "<4sIIII", header, 0)
    if magic != _GODOT_PCK_MAGIC:
        raise RenderEvidenceError(
            f"godot: {path} is not a GDPC pack (magic {magic!r})")
    if version not in (1, 2, 3, 4):
        raise RenderEvidenceError(
            f"godot: unsupported PCK format version {version} in {path}")
    if ver_major not in (3, 4):
        raise RenderEvidenceError(
            f"godot: unsupported Godot engine version "
            f"{ver_major}.{ver_minor}.{ver_patch} in {path}")
    if version == 1 and ver_major != 3:
        raise RenderEvidenceError(
            f"godot: PCK v1 does not match engine {ver_major}.x in {path}")
    if version != 1 and ver_major != 4:
        raise RenderEvidenceError(
            f"godot: PCK v{version} does not match engine {ver_major}.x in {path}")

    entries = {}
    if version == 1:
        read_at(pack_start + 20, 64, "reserved header")
        (file_count,) = struct.unpack(
            "<I", read_at(pack_start + 84, 4, "file count"))
        if file_count > (1 << 20):
            raise RenderEvidenceError(
                f"godot: PCK {path} file count {file_count} is implausible")
        pos = pack_start + 88
        for index in range(file_count):
            (path_len,) = struct.unpack("<I", read_at(pos, 4, "path length"))
            pos += 4
            if path_len > (1 << 16):
                raise RenderEvidenceError(
                    f"godot: PCK {path} entry {index} path length {path_len} is invalid")
            raw_path = read_at(pos, path_len, f"entry {index} path")
            pos += path_len
            name = _godot_norm_name(
                raw_path.rstrip(b"\x00").decode("utf-8", "replace"))
            offset, entry_size = struct.unpack(
                "<QQ", read_at(pos, 16, f"entry {index} offset"))
            pos += 16
            read_at(pos, 16, f"entry {index} md5")
            pos += 16
            data_offset = pack_start + offset
            if offset < 0 or data_offset < pack_start:
                raise RenderEvidenceError(
                    f"godot: PCK {path} entry {name} offset {offset} is invalid")
            if data_offset + entry_size > pack_end:
                raise RenderEvidenceError(
                    f"godot: PCK {path} entry {name} range exceeds the pack")
            entries[name] = {
                "offset": data_offset,
                "size": int(entry_size),
                "flags": 0,
                "encrypted": False,
                "pack": path,
            }
    else:
        pack_flags, = struct.unpack_from("<I", header, 20)
        (file_base,) = struct.unpack_from("<Q", header, 24)
        if pack_flags & 0x1:
            raise RenderEvidenceError(
                f"godot: encrypted PCK directory is not supported in {path}")
        if pack_flags & ~0x7:
            raise RenderEvidenceError(
                f"godot: unknown PCK flags {pack_flags:#x} in {path}")
        rel_filebase = bool(pack_flags & 0x2)
        file_base_abs = int(file_base)
        if version in (3, 4) or rel_filebase:
            file_base_abs += pack_start
        if version in (3, 4):
            (dir_offset,) = struct.unpack_from("<Q", header, 32)
            dir_address = pack_start + int(dir_offset)
            if dir_address < pack_start or dir_address + 4 > pack_end:
                raise RenderEvidenceError(
                    f"godot: PCK {path} directory offset is out of range")
            pos = dir_address
        else:
            pos = pack_start + 32 + 64
        (file_count,) = struct.unpack("<I", read_at(pos, 4, "file count"))
        pos += 4
        if file_count > (1 << 20):
            raise RenderEvidenceError(
                f"godot: PCK {path} file count {file_count} is implausible")
        for index in range(file_count):
            (path_len,) = struct.unpack("<I", read_at(pos, 4, "path length"))
            pos += 4
            if path_len > (1 << 16):
                raise RenderEvidenceError(
                    f"godot: PCK {path} entry {index} path length {path_len} is invalid")
            raw_path = read_at(pos, path_len, f"entry {index} path")
            pos += path_len
            name = _godot_norm_name(
                raw_path.rstrip(b"\x00").decode("utf-8", "replace"))
            offset, entry_size = struct.unpack(
                "<QQ", read_at(pos, 16, f"entry {index} offset"))
            pos += 16
            read_at(pos, 16, f"entry {index} md5")
            pos += 16
            (entry_flags,) = struct.unpack(
                "<I", read_at(pos, 4, f"entry {index} flags"))
            pos += 4
            if entry_flags & 0x2:
                continue
            data_offset = file_base_abs + int(offset)
            if data_offset < pack_start or data_offset + entry_size > pack_end:
                raise RenderEvidenceError(
                    f"godot: PCK {path} entry {name} range exceeds the pack")
            entries[name] = {
                "offset": data_offset,
                "size": int(entry_size),
                "flags": int(entry_flags),
                "encrypted": bool(entry_flags & 0x1),
                "pack": path,
            }
    return {
        "path": path,
        "version": version,
        "major": ver_major,
        "minor": ver_minor,
        "patch": ver_patch,
        "entries": entries,
        "pack_start": pack_start,
        "pack_size": pack_end - pack_start,
    }


def _godot_embedded_pack_range(path):
    path = Path(path)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise RenderEvidenceError(f"godot: cannot stat {path}: {exc}") from exc
    if size < 16:
        raise RenderEvidenceError(
            f"godot: {path} is too small to carry an embedded PCK")
    with open(path, "rb") as handle:
        handle.seek(size - 4)
        tail = handle.read(4)
        if tail != _GODOT_PCK_MAGIC:
            raise RenderEvidenceError(
                f"godot: {path} has no trailing GDPC footer")
        handle.seek(size - 12)
        footer = handle.read(8)
        (pack_size,) = struct.unpack("<Q", footer)
        pack_start = size - 12 - int(pack_size)
        if pack_size == 0 or pack_start < 0:
            raise RenderEvidenceError(
                f"godot: {path} embedded PCK size {pack_size} is invalid")
        handle.seek(pack_start)
        if handle.read(4) != _GODOT_PCK_MAGIC:
            raise RenderEvidenceError(
                f"godot: {path} embedded PCK header not found at {pack_start}")
    return pack_start, int(pack_size)


def _godot_read_entry_bytes(entry):
    if entry.get("encrypted"):
        raise RenderEvidenceError("godot: encrypted PCK entry cannot be read")
    pack = Path(entry["pack"])
    offset = entry["offset"]
    size = entry["size"]
    try:
        with open(pack, "rb") as handle:
            handle.seek(offset)
            data = handle.read(size)
    except OSError as exc:
        raise RenderEvidenceError(f"godot: cannot read {pack}: {exc}") from exc
    if len(data) != size:
        raise RenderEvidenceError(
            f"godot: entry at {offset} in {pack} is truncated")
    return data


def _godot_source_view_from_dir(root):
    root = Path(root)
    project_file = root / "project.godot"
    try:
        project_text = _godot_config_text(project_file.read_bytes())
    except OSError as exc:
        raise RenderEvidenceError(
            f"godot: cannot read project.godot under {root}: {exc}") from exc
    config_version = _godot_config_version_from_text(project_text)
    major = 3 if config_version == 4 else 4
    feature_major = _godot_feature_major(project_text)
    if feature_major is not None and feature_major != major:
        raise RenderEvidenceError(
            f"godot: project.godot features major {feature_major} does not match "
            f"config_version {config_version}")
    settings = _godot_parse_config_text(project_text)
    files = {}
    names = []
    for current, directories, entries in os.walk(root):
        directories[:] = sorted(
            name for name in directories if name not in _GODOT_SKIP_DIRS)
        for name in sorted(entries):
            path = Path(current) / name
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            names.append(rel)
            files[rel] = {
                "path": path,
                "size": path.stat().st_size,
                "ext": _ext_lower(rel),
            }
    is_csharp = _godot_text_is_csharp(project_text, names)
    if not is_csharp and (root / ".mono").exists():
        is_csharp = True
    boundaries = [{
        "id": "godot:source-layout",
        "detail": (
            f"layout=source_dir; major={major}; config_version={config_version}; "
            f"is_csharp={is_csharp}; files={len(files)}"),
    }]
    return _GodotSourceView(
        str(root), "source_dir", major, config_version, is_csharp,
        settings, files, boundaries)


def _godot_source_view_from_tables(tables, label, kind):
    files = {}
    for table in tables:
        for name, entry in table["entries"].items():
            files[name] = entry
    if not files:
        raise RenderEvidenceError(f"godot: {label} carries no files")
    config_names = {name.lower(): name for name in files}
    project_name = None
    for candidate in _GODOT_PROJECT_CONFIG_NAMES:
        if candidate in config_names:
            project_name = config_names[candidate]
            break
    if project_name is None:
        raise RenderEvidenceError(
            f"godot: {label} has no project.godot/project.binary/engine.cfg")
    project_text = None
    settings = {}
    if project_name.lower() == "project.binary":
        payload = _godot_read_entry_bytes(files[project_name])
        if len(payload) < 8 or payload[:4] != b"ECFG":
            raise RenderEvidenceError(
                f"godot: {label} project.binary has an invalid ECFG header")
        settings = _godot_binary_settings(payload)
        major = tables[0]["major"]
        config_version = 4 if major == 3 else 5
        project_blob = payload
    else:
        project_text = _godot_config_text(
            _godot_read_entry_bytes(files[project_name]))
        config_version = _godot_config_version_from_text(project_text)
        settings = _godot_parse_config_text(project_text)
        major = 3 if config_version == 4 else 4
        feature_major = _godot_feature_major(project_text)
        if feature_major is not None and feature_major != major:
            raise RenderEvidenceError(
                f"godot: {label} project features major {feature_major} does not "
                f"match config_version {config_version}")
        project_blob = project_text.encode("utf-8")
    pack_major = tables[0]["major"]
    if pack_major != major:
        raise RenderEvidenceError(
            f"godot: {label} project config implies Godot {major}.x but pack "
            f"reports {pack_major}.x")
    names = list(files)
    is_csharp = _godot_text_is_csharp(project_text, names)
    if not is_csharp and b"dotnet" in project_blob.lower():
        is_csharp = True
    for name, entry in files.items():
        entry.setdefault("ext", _ext_lower(name))
    versions = sorted({(t["version"], t["major"], t["minor"], t["patch"]) for t in tables})
    boundaries = [{
        "id": "godot:pck-layout",
        "detail": (
            f"layout={kind}; pack_versions={[item[0] for item in versions]}; "
            f"engine={versions[0][1]}.{versions[0][2]}.{versions[0][3]}; "
            f"is_csharp={is_csharp}; files={len(files)}"),
    }]
    return _GodotSourceView(
        label, kind, major, config_version, is_csharp, settings, files, boundaries)


def _godot_load_source(game_dir):
    path = Path(game_dir).expanduser()
    if not path.exists():
        raise RenderEvidenceError(f"godot: source not found: {path}")
    if path.is_dir():
        if (path / "project.godot").is_file():
            return _godot_source_view_from_dir(path)
        pcks = []
        executables = []
        for current, directories, entries in os.walk(path):
            directories[:] = sorted(
                name for name in directories
                if not name.startswith(".") and name not in ("__MACOSX", "node_modules"))
            for name in sorted(entries):
                item = Path(current) / name
                if not item.is_file():
                    continue
                lower = name.lower()
                if lower.endswith(".pck"):
                    pcks.append(item)
                elif lower.endswith((".exe", ".x86_64", ".x64")):
                    try:
                        with open(item, "rb") as handle:
                            handle.seek(0, os.SEEK_END)
                            if handle.tell() >= 4:
                                handle.seek(-4, os.SEEK_END)
                                if handle.read(4) == _GODOT_PCK_MAGIC:
                                    executables.append(item)
                    except OSError:
                        continue
        if not pcks and not executables:
            raise RenderEvidenceError(
                f"godot: no project.godot or PCK found under {path}")
        tables = []
        for item in sorted(pcks, key=lambda p: str(p).casefold()):
            tables.append(_godot_pck_read_table(item))
        for item in sorted(executables, key=lambda p: str(p).casefold()):
            pack_start, pack_size = _godot_embedded_pack_range(item)
            tables.append(_godot_pck_read_table(
                item, pack_start=pack_start, pack_size=pack_size))
        majors = {table["major"] for table in tables}
        if len(majors) > 1:
            raise RenderEvidenceError(
                f"godot: packs under {path} disagree on engine major: {sorted(majors)}")
        return _godot_source_view_from_tables(tables, str(path), "pck_dir")
    if path.is_file():
        try:
            with open(path, "rb") as handle:
                head = handle.read(4)
        except OSError as exc:
            raise RenderEvidenceError(f"godot: cannot read {path}: {exc}") from exc
        if head == _GODOT_PCK_MAGIC:
            return _godot_source_view_from_tables(
                [_godot_pck_read_table(path)], str(path), "pck_file")
        if path.suffix.lower() == ".pck":
            raise RenderEvidenceError(
                f"godot: {path} is not a GDPC pack (magic {head!r})")
        pack_start, pack_size = _godot_embedded_pack_range(path)
        label = f"{path} (embedded pck @ 0x{pack_start:x})"
        return _godot_source_view_from_tables(
            [_godot_pck_read_table(path, pack_start=pack_start, pack_size=pack_size)],
            label, "embedded_pck")
    raise RenderEvidenceError(f"godot: unsupported source path {path}")


def _godot_file_bytes(view, name):
    entry = view.files.get(name)
    if entry is None:
        raise RenderEvidenceError(f"godot: missing entry {name} in {view.label}")
    if "offset" in entry:
        return _godot_read_entry_bytes(entry)
    try:
        return Path(entry["path"]).read_bytes()
    except OSError as exc:
        raise RenderEvidenceError(
            f"godot: cannot read {entry['path']}: {exc}") from exc


def _godot_resolve_path(view, value):
    name = _godot_norm_name(value)
    if not name:
        return None
    if name in view.files:
        return name
    lowered = {key.lower(): key for key in view.files}
    if name.lower() in lowered:
        return lowered[name.lower()]
    import_name = None
    for candidate in (f"{name}.import", f"{name}.remap"):
        if candidate in view.files:
            import_name = candidate
            break
        if candidate.lower() in lowered:
            import_name = lowered[candidate.lower()]
            break
    if import_name is not None:
        try:
            text = _godot_config_text(_godot_file_bytes(view, import_name))
        except RenderEvidenceError:
            return None
        match = re.search(r'\bpath(?:\.[A-Za-z0-9_]+)?\s*=\s*"res://([^"]+)"', text)
        if match:
            target = _godot_norm_name(match.group(1))
            if target in view.files:
                return target
            if target.lower() in lowered:
                return lowered[target.lower()]
    return None


def _godot_scene_texture_paths(view):
    paths = []
    main_scene = view.settings.get("application/run/main_scene")
    ordered_scenes = []
    if main_scene:
        resolved = _godot_resolve_path(view, main_scene)
        if resolved:
            ordered_scenes.append(resolved)
    for name in sorted(view.files):
        if name.lower().endswith(".tscn") and name not in ordered_scenes:
            ordered_scenes.append(name)
    for scene in ordered_scenes:
        try:
            text = _godot_config_text(_godot_file_bytes(view, scene))
        except RenderEvidenceError:
            continue
        for match in _GODOT_TSCN_PATH_RE.finditer(text):
            candidate = _godot_norm_name(match.group(1))
            if _ext_lower(candidate) in GODOT_IMAGE_EXTS:
                paths.append(candidate)
    return paths


def _godot_title_candidates(view):
    ordered = []

    def add(name, resolve=True):
        candidate = _godot_resolve_path(view, name) if resolve else name
        if candidate and _ext_lower(candidate) in GODOT_IMAGE_EXTS:
            if candidate not in ordered:
                ordered.append(candidate)

    splash = view.settings.get("application/boot_splash/image")
    if splash:
        add(splash)
    for path in _godot_scene_texture_paths(view):
        add(path)
    icon = view.settings.get("application/config/icon")
    if icon:
        add(icon)

    def rank(name):
        lower = name.lower()
        ext = _ext_lower(name)
        if any(token in lower for token in (
                "boot", "splash", "title", "logo", "start", "cover")):
            name_rank = 0
        elif "icon" in lower:
            name_rank = 1
        elif "bg" in lower or "back" in lower or "menu" in lower:
            name_rank = 2
        else:
            name_rank = 3
        if ext in ("png", "jpg", "jpeg", "bmp"):
            ext_rank = 0
        elif ext in ("ctex", "stex"):
            ext_rank = 1
        else:
            ext_rank = 2
        return (name_rank, ext_rank, name.lower())

    for name in sorted(view.files, key=rank):
        if _ext_lower(name) in GODOT_IMAGE_EXTS:
            add(name, resolve=False)
    return ordered


def _godot_decode_texture_container(data, ext, label):
    raw = bytes(data)
    if ext == "ctex":
        if len(raw) < 52 or raw[:4] != b"GST2":
            raise RenderEvidenceError(
                f"godot: {label} is not a GST2 compressed texture")
        (version,) = struct.unpack_from("<I", raw, 4)
        if version > 1:
            raise RenderEvidenceError(
                f"godot: {label} GST2 version {version} is unsupported")
        width, height = struct.unpack_from("<II", raw, 8)
        _data_format, _limit = struct.unpack_from("<II", raw, 16)
        stream = 36
        (payload_format,) = struct.unpack_from("<I", raw, stream)
        w16, h16 = struct.unpack_from("<HH", raw, stream + 4)
        _mipmaps, image_format = struct.unpack_from("<II", raw, stream + 8)
        if payload_format in (1, 2, 3):
            if len(raw) < stream + 20:
                raise RenderEvidenceError(
                    f"godot: {label} ctex payload is truncated")
            (first_size,) = struct.unpack_from("<I", raw, stream + 16)
            payload = raw[stream + 20:stream + 20 + first_size]
            if len(payload) != first_size:
                raise RenderEvidenceError(
                    f"godot: {label} ctex payload is truncated")
            if payload_format == 1:
                decoded = decode_image(payload)
                return payload, decoded["kind"], decoded["size"]
            if (payload[:8] == PNG_MAGIC or payload[:3] == b"\xff\xd8\xff"
                    or (len(payload) >= 12 and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP")):
                decoded = decode_image(payload)
                return payload, decoded["kind"], decoded["size"]
            raise RenderEvidenceError(
                f"godot: {label} ctex payload format {payload_format} is not "
                "decodable")
        if payload_format == 0:
            width = w16 or width
            height = h16 or height
            if width <= 0 or height <= 0:
                raise RenderEvidenceError(
                    f"godot: {label} raw image dimensions {width}x{height} "
                    "are invalid")
            channels = {0: 1, 2: 1, 3: 2, 4: 3, 5: 4}.get(image_format)
            if channels is None:
                raise RenderEvidenceError(
                    f"godot: {label} raw image format {image_format} is unsupported")
            need = width * height * channels
            payload = raw[stream + 16:stream + 16 + need]
            if len(payload) < need:
                raise RenderEvidenceError(f"godot: {label} raw pixels are truncated")
            rgb = bytearray(width * height * 3)
            for index in range(width * height):
                base = index * channels
                if channels == 1:
                    value = payload[base]
                    rgb[index * 3:index * 3 + 3] = bytes((value, value, value))
                elif channels == 2:
                    value = payload[base]
                    rgb[index * 3:index * 3 + 3] = bytes((value, value, value))
                elif channels == 3:
                    rgb[index * 3:index * 3 + 3] = payload[base:base + 3]
                else:
                    rgb[index * 3:index * 3 + 3] = payload[base:base + 3]
            png = _encode_png_rgb(width, height, bytes(rgb))
            decoded = decode_image(png)
            return png, decoded["kind"], decoded["size"]
        raise RenderEvidenceError(
            f"godot: {label} ctex data format {payload_format} is unsupported")
    if ext == "stex":
        if len(raw) < 28 or raw[:4] != b"GDST":
            raise RenderEvidenceError(
                f"godot: {label} is not a GDST stream texture")
        _tw, _twc, _th, _thc = struct.unpack_from("<HHHH", raw, 4)
        _flags, data_format = struct.unpack_from("<II", raw, 12)
        if data_format & ((1 << 20) | (1 << 21)):
            mipmaps, size = struct.unpack_from("<II", raw, 20)
            if mipmaps < 1:
                raise RenderEvidenceError(f"godot: {label} stex carries no mipmaps")
            payload = raw[28:28 + size]
            if len(payload) != size:
                raise RenderEvidenceError(f"godot: {label} stex payload is truncated")
            if data_format & (1 << 20):
                decoded = decode_image(payload)
                return payload, decoded["kind"], decoded["size"]
            if (payload[:8] == PNG_MAGIC or payload[:3] == b"\xff\xd8\xff"
                    or (len(payload) >= 12 and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP")):
                decoded = decode_image(payload)
                return payload, decoded["kind"], decoded["size"]
            raise RenderEvidenceError(
                f"godot: {label} stex payload is not decodable")
        raise RenderEvidenceError(
            f"godot: {label} stex data format {data_format} is unsupported")
    raise RenderEvidenceError(f"godot: {label} is not a texture container")


def _godot_decode_title_payload(data, ext, label):
    raw = bytes(data)
    if ext == "bmp" or raw[:2] == b"BM":
        if (raw[:8] == PNG_MAGIC or raw[:3] == b"\xff\xd8\xff"
                or (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP")):
            decoded = decode_image(raw)
            return raw, decoded["kind"], decoded["size"]
        asset_bytes, kind, size = _bmp_title_asset(raw)
        return asset_bytes, kind, size
    if ext in ("ctex", "stex"):
        return _godot_decode_texture_container(raw, ext, label)
    decoded = decode_image(raw)
    return raw, decoded["kind"], decoded["size"]


def _godot_pick_title(view):
    for name in _godot_title_candidates(view):
        try:
            payload = _godot_file_bytes(view, name)
            asset_bytes, kind, size = _godot_decode_title_payload(
                payload, _ext_lower(name), name)
        except (RenderEvidenceError, OSError, struct.error, ValueError, zlib.error):
            continue
        return {
            "name": name,
            "kind": kind,
            "size": size,
            "bytes": asset_bytes,
            "sha256": hashlib.sha256(asset_bytes).hexdigest(),
        }
    return None


def godot_expected_assets(game_dir):
    view = _godot_load_source(game_dir)
    picked = _godot_pick_title(view)
    if picked is None:
        raise RenderEvidenceError(
            f"godot: no decodable title image found under {view.label}")
    spec = {
        "step": "title",
        "name": picked["name"],
        "resource": picked["name"],
        "kind": picked["kind"],
        "size": picked["size"],
        "bytes": picked["bytes"],
        "sha256": picked["sha256"],
        "required": True,
    }
    return _carryover_asset_doc(
        "godot", view.label, {"title-background": spec})


def _godot_expected_resources(game_dir):
    view = _godot_load_source(game_dir)
    resources = []
    for name in sorted(view.files):
        kind, fmt = _classify_media(
            name, GODOT_IMAGE_EXTS, GODOT_AUDIO_EXTS,
            GODOT_VIDEO_EXTS, GODOT_FONT_EXTS)
        if kind is None:
            continue
        entry = view.files[name]
        if "offset" in entry:
            source_label = f"{view.label} entry {name}"
        else:
            source_label = f"file {name}"
        resources.append(_make_resource_entry(
            kind, name, source_label, name.rsplit("/", 1)[-1], fmt,
            entry.get("size", 0)))
    if not resources:
        raise RenderEvidenceError(
            f"godot: no image/audio/video/font resources found under {view.label}")
    key_resources = {}
    picked = _godot_pick_title(view)
    if picked is not None:
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked["name"]:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked["name"]
                break
    return _carryover_resource_doc(
        "godot", view.label, resources, key_resources, view.boundaries)


_RGSS_ARCHIVE_NAMES = {
    "rgss1": "Game.rgssad",
    "rgss2": "Game.rgss2a",
    "rgss3": "Game.rgss3a",
}
_RGSS_DATA_SUFFIXES = {
    "rgss1": ".rxdata",
    "rgss2": ".rvdata",
    "rgss3": ".rvdata2",
}
_RGSS_LOOSE_DIRS = ("Data", "Graphics", "Audio", "Fonts", "Movies")
_RGSS_IMAGE_EXTS = _COMMON_IMAGE_EXTS | frozenset(("gif",))
_RGSS_AUDIO_EXTS = _COMMON_AUDIO_EXTS | frozenset(("mid", "midi", "wma", "aif", "aiff"))
_RGSS_VIDEO_EXTS = _COMMON_VIDEO_EXTS
_RGSS_FONT_EXTS = _COMMON_FONT_EXTS
_RGSS_NON_MEDIA_EXTS = frozenset((
    "ini", "txt", "rb", "dll", "exe", "so", "json", "cfg", "dat", "lnk",
    "bat", "sh", "md", "csv", "xml", "html", "js", "rxdata", "rvdata", "rvdata2",
))


def _rgss_decode_marshal_text(raw):
    for encoding in ("utf-8", "cp932"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


class _RgssSymbol:
    __slots__ = ("name",)

    def __init__(self, name):
        self.name = name


class _RgssObject:
    __slots__ = ("cls", "ivars")

    def __init__(self, cls=None):
        self.cls = cls
        self.ivars = {}


class _RgssHash:
    __slots__ = ("pairs",)

    def __init__(self):
        self.pairs = []


class _RgssMarshalReader:
    """Minimal Ruby Marshal 4.8 reader for RPG::System title fields."""

    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.symbols = []
        self.objects = []

    def _u8(self):
        if self.pos >= len(self.data):
            raise RenderEvidenceError("rgss: Marshal stream truncated")
        value = self.data[self.pos]
        self.pos += 1
        return value

    def _take(self, count):
        if count < 0 or self.pos + count > len(self.data):
            raise RenderEvidenceError("rgss: Marshal stream truncated")
        chunk = self.data[self.pos:self.pos + count]
        self.pos += count
        return chunk

    def fixnum(self):
        first = self._u8()
        if first == 0:
            return 0
        if 0 < first <= 4:
            return int.from_bytes(self._take(first), "little")
        if 0xFC <= first <= 0xFF:
            count = 256 - first
            return int.from_bytes(self._take(count), "little") - (1 << (8 * count))
        if first >= 0x80:
            return first - 256 + 5
        return first - 5

    def _string(self):
        length = self.fixnum()
        if length < 0:
            raise RenderEvidenceError("rgss: negative Marshal string length")
        return _rgss_decode_marshal_text(self._take(length))

    def _count(self):
        count = self.fixnum()
        if count < 0:
            raise RenderEvidenceError("rgss: negative Marshal element count")
        return count

    def read_value(self):
        tag = chr(self._u8())
        if tag == "0":
            return None
        if tag in "TF":
            return tag == "T"
        if tag == "i":
            return self.fixnum()
        if tag == ":":
            length = self.fixnum()
            if length < 0:
                raise RenderEvidenceError("rgss: negative Marshal symbol length")
            name = self._take(length).decode("utf-8", errors="replace")
            self.symbols.append(name)
            return _RgssSymbol(name)
        if tag == ";":
            index = self.fixnum()
            if not 0 <= index < len(self.symbols):
                raise RenderEvidenceError("rgss: Marshal symbol link out of range")
            return _RgssSymbol(self.symbols[index])
        if tag == "@":
            index = self.fixnum()
            if not 0 <= index < len(self.objects):
                raise RenderEvidenceError("rgss: Marshal object link out of range")
            return self.objects[index]
        if tag == '"':
            self.objects.append(None)
            slot = len(self.objects) - 1
            text = self._string()
            self.objects[slot] = text
            return text
        if tag == "I":
            inner = self.read_value()
            for _ in range(self._count()):
                self.read_value()
                self.read_value()
            if isinstance(inner, bytes):
                return _rgss_decode_marshal_text(inner)
            return inner
        if tag == "[":
            items = []
            self.objects.append(items)
            for _ in range(self._count()):
                items.append(self.read_value())
            return items
        if tag == "{":
            table = _RgssHash()
            self.objects.append(table)
            for _ in range(self._count()):
                key = self.read_value()
                value = self.read_value()
                table.pairs.append((key, value))
            return table
        if tag == "}":
            table = _RgssHash()
            self.objects.append(table)
            for _ in range(self._count()):
                key = self.read_value()
                value = self.read_value()
                table.pairs.append((key, value))
            self.read_value()
            return table
        if tag in ("o", "S"):
            obj = _RgssObject()
            self.objects.append(obj)
            cls = self.read_value()
            obj.cls = cls.name if isinstance(cls, _RgssSymbol) else None
            for _ in range(self._count()):
                key = self.read_value()
                value = self.read_value()
                if isinstance(key, _RgssSymbol):
                    obj.ivars[key.name] = value
            return obj
        if tag == "u":
            self.read_value()
            length = self.fixnum()
            if length < 0:
                raise RenderEvidenceError("rgss: negative Marshal userdef length")
            raw = self._take(length)
            self.objects.append(raw)
            return raw
        if tag == "U":
            self.objects.append(None)
            slot = len(self.objects) - 1
            self.read_value()
            value = self.read_value()
            self.objects[slot] = value
            return value
        if tag in ("e", "C"):
            self.read_value()
            return self.read_value()
        if tag == "f":
            length = self.fixnum()
            if length < 0:
                raise RenderEvidenceError("rgss: negative Marshal float length")
            self._take(length)
            self.objects.append(None)
            return None
        if tag == "l":
            sign = self._u8()
            if sign not in (0x2B, 0x2D):
                raise RenderEvidenceError("rgss: invalid Marshal bignum sign")
            count = self.fixnum()
            if count < 0:
                raise RenderEvidenceError("rgss: negative Marshal bignum length")
            self._take(count * 2)
            self.objects.append(None)
            return None
        if tag in ("c", "m", "M"):
            self.objects.append(None)
            slot = len(self.objects) - 1
            length = self.fixnum()
            if length < 0:
                raise RenderEvidenceError("rgss: negative Marshal string length")
            text = _rgss_decode_marshal_text(self._take(length))
            self.objects[slot] = text
            return text
        if tag == "/":
            length = self.fixnum()
            if length < 0:
                raise RenderEvidenceError("rgss: negative Marshal regexp length")
            self._take(length)
            self._u8()
            self.objects.append(None)
            return None
        raise RenderEvidenceError(f"rgss: unsupported Marshal tag {tag!r}")


def _rgss_title_names(data):
    if len(data) < 2 or data[0] != 4 or data[1] != 8:
        raise RenderEvidenceError("rgss: not a Marshal 4.8 stream")
    reader = _RgssMarshalReader(bytes(data))
    reader.pos = 2
    root = reader.read_value()
    names = {}
    seen = set()

    def visit(value):
        if value is None or isinstance(value, (str, int, float, bool, bytes, _RgssSymbol)):
            return
        ident = id(value)
        if ident in seen:
            return
        seen.add(ident)
        if isinstance(value, _RgssObject):
            if value.cls == "RPG::System":
                for field in ("@title_name", "@title1_name", "@title2_name"):
                    item = value.ivars.get(field)
                    if isinstance(item, str) and item.strip():
                        names.setdefault(field, item.strip())
            for item in value.ivars.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
        elif isinstance(value, _RgssHash):
            for key, item in value.pairs:
                visit(key)
                visit(item)

    visit(root)
    return names


def _rgss_subdir(root, name):
    direct = root / name
    if direct.is_dir():
        return direct
    target = name.lower()
    for item in root.iterdir():
        if item.is_dir() and item.name.lower() == target:
            return item
    return None


def _rgss_norm(rel):
    normalized = rel.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/")


def _rgss_classify(rel):
    lower = rel.lower()
    ext = _ext_lower(lower)
    if ext in _RGSS_IMAGE_EXTS:
        return "image", "jpg" if ext == "jpeg" else ext
    if ext in _RGSS_AUDIO_EXTS:
        return "audio", ext
    if ext in _RGSS_VIDEO_EXTS:
        return "video", "mpg" if ext == "mpeg" else ext
    if ext in _RGSS_FONT_EXTS:
        return "font", ext
    if ext in _RGSS_NON_MEDIA_EXTS:
        return None, None
    top = lower.split("/", 1)[0]
    if top == "graphics":
        return "image", ext or "image"
    if top == "audio":
        return "audio", ext or "audio"
    if top in ("fonts", "font"):
        return "font", ext or "font"
    if top in ("movies", "movie", "video"):
        return "video", ext or "video"
    return None, None


def _rgss_read_record(rec, archive):
    if rec["source"] == "archive":
        try:
            return archive.read(rec["entry"])
        except (_rgss3_archive.ArchiveError, OSError, ValueError, struct.error) as exc:
            raise RenderEvidenceError(
                f"rgss: cannot read archive entry {rec['rel']}: {exc}") from exc
    try:
        return Path(rec["path"]).read_bytes()
    except OSError as exc:
        raise RenderEvidenceError(f"rgss: cannot read {rec['path']}: {exc}") from exc


def _rgss_scan(engine, game_dir):
    if engine not in RGSS_ENGINES:
        raise RenderEvidenceError(f"rgss: unknown engine {engine}")
    root = Path(game_dir)
    if not root.is_dir():
        raise RenderEvidenceError(f"{engine}: game directory not found: {root}")
    archive_name = _RGSS_ARCHIVE_NAMES[engine]
    archive_path = None
    for item in sorted(root.iterdir(), key=lambda entry: entry.name.lower()):
        if item.is_file() and item.name.lower() == archive_name.lower():
            archive_path = item
            break
    files = {}
    archive = None
    archive_entries = 0
    if archive_path is not None:
        try:
            archive = _rgss3_archive.Archive(archive_path)
        except (_rgss3_archive.ArchiveError, OSError, ValueError, struct.error) as exc:
            raise RenderEvidenceError(
                f"{engine}: cannot read archive {archive_path.name}: {exc}") from exc
        for entry in archive.entries:
            rel = _rgss_norm(entry.name)
            if not rel:
                continue
            files[rel.lower()] = {
                "rel": rel,
                "name": rel.rsplit("/", 1)[-1],
                "size": int(entry.size),
                "source": "archive",
                "entry": entry,
                "path": None,
            }
            archive_entries += 1
    loose_dirs = []
    loose_count = 0
    for dirname in _RGSS_LOOSE_DIRS:
        found = _rgss_subdir(root, dirname)
        if found is None:
            continue
        loose_dirs.append(dirname)
        for path in sorted(found.rglob("*"), key=lambda entry: entry.as_posix().lower()):
            if not path.is_file():
                continue
            rel = _rgss_norm(path.relative_to(root).as_posix())
            files[rel.lower()] = {
                "rel": rel,
                "name": path.name,
                "size": path.stat().st_size,
                "source": "loose",
                "entry": None,
                "path": path,
            }
            loose_count += 1
    has_loose_layout = (
        _rgss_subdir(root, "Data") is not None
        and _rgss_subdir(root, "Graphics") is not None
    )
    if archive is None and not has_loose_layout:
        raise RenderEvidenceError(
            f"{engine}: no {archive_name} archive and no loose Data/+Graphics/ under {root}")
    resources = []
    non_media = 0
    for key in sorted(files):
        rec = files[key]
        kind, fmt = _rgss_classify(rec["rel"])
        if kind is None:
            non_media += 1
            continue
        resources.append((rec, kind, fmt))
    return {
        "root": root,
        "engine": engine,
        "archive": archive,
        "archive_name": archive_name,
        "archive_path": archive_path,
        "archive_entries": archive_entries,
        "loose_dirs": loose_dirs,
        "loose_count": loose_count,
        "non_media": non_media,
        "files": files,
        "resources": resources,
    }


def _rgss_title_ext_rank(key):
    ext = _ext_lower(key.rsplit("/", 1)[-1])
    if ext == "png":
        return 0
    if ext in ("jpg", "jpeg"):
        return 1
    if ext == "bmp":
        return 2
    return 99


def _rgss_title_candidate_keys(engine, files, names):
    ordered = []

    def add_prefix(prefix):
        lowered = prefix.lower()
        matches = [key for key in files
                   if key.rsplit(".", 1)[0] == lowered
                   and _rgss_title_ext_rank(key) < 99]
        matches.sort(key=lambda key: (_rgss_title_ext_rank(key), key))
        ordered.extend(matches)

    if engine == "rgss1":
        name = names.get("@title_name")
        if name:
            add_prefix(f"Graphics/Titles/{name}")
        add_prefix("Graphics/Titles/Title")
    elif engine == "rgss2":
        name = names.get("@title_name")
        if name:
            add_prefix(f"Graphics/Titles/{name}")
            add_prefix(f"Graphics/System/{name}")
        add_prefix("Graphics/System/Title")
        add_prefix("Graphics/Titles/Title")
    else:
        first = names.get("@title1_name")
        second = names.get("@title2_name")
        if first:
            add_prefix(f"Graphics/Titles1/{first}")
        if second:
            add_prefix(f"Graphics/Titles2/{second}")
    scan = []
    for key in files:
        ext_rank = _rgss_title_ext_rank(key)
        if ext_rank >= 99:
            continue
        base = key.rsplit("/", 1)[-1]
        if key.startswith("graphics/titles"):
            if engine == "rgss3" and key.startswith("graphics/titles1/"):
                rank = 0
            elif engine == "rgss3" and key.startswith("graphics/titles2/"):
                rank = 1
            elif engine == "rgss1":
                rank = 0
            elif engine == "rgss2":
                rank = 2
            else:
                rank = 2
        elif key.startswith("graphics/system/") and base.startswith("title"):
            rank = 0 if engine == "rgss2" else 3
        else:
            continue
        scan.append((rank, ext_rank, key))
    scan.sort()
    ordered.extend(item[2] for item in scan)
    result = []
    seen = set()
    for key in ordered:
        if key in seen:
            continue
        seen.add(key)
        result.append(key)
    return result


def _rgss_decode_title_bytes(data):
    raw = bytes(data)
    if raw[:2] == b"BM":
        asset_bytes, kind, size = _bmp_title_asset(raw)
        return asset_bytes, kind, size
    decoded = decode_image(raw)
    return raw, decoded["kind"], decoded["size"]


def _rgss_title_selection(engine, scan):
    files = scan["files"]
    system_key = f"data/system{_RGSS_DATA_SUFFIXES[engine]}"
    names = {}
    if system_key in files:
        try:
            payload = _rgss_read_record(files[system_key], scan["archive"])
            names = _rgss_title_names(payload)
        except (RenderEvidenceError, ValueError, struct.error, IndexError):
            names = {}
    last_error = None
    for key in _rgss_title_candidate_keys(engine, files, names):
        rec = files[key]
        try:
            payload = _rgss_read_record(rec, scan["archive"])
            asset_bytes, kind, size = _rgss_decode_title_bytes(payload)
        except (RenderEvidenceError, OSError, struct.error, ValueError) as exc:
            last_error = exc
            continue
        return rec, asset_bytes, kind, size
    if last_error is not None:
        raise RenderEvidenceError(
            f"{engine}: no decodable title image found under {scan['root']} ({last_error})")
    raise RenderEvidenceError(f"{engine}: no title image found under {scan['root']}")


def _rgss_resource_name(scan, rec):
    if rec["source"] == "archive":
        return f"{scan['archive_name']}:{rec['rel']}"
    return rec["rel"]


def _rgss_source_label(scan):
    if scan["archive"] is not None:
        return f"{scan['root']} ({scan['archive_name']})"
    return f"{scan['root']} (loose)"


def rgss_expected_assets(engine, game_dir):
    scan = _rgss_scan(engine, game_dir)
    rec, asset_bytes, kind, size = _rgss_title_selection(engine, scan)
    spec = {
        "step": "title",
        "name": rec["rel"],
        "resource": _rgss_resource_name(scan, rec),
        "kind": kind,
        "size": size,
        "bytes": asset_bytes,
        "sha256": hashlib.sha256(asset_bytes).hexdigest(),
        "required": True,
    }
    return _carryover_asset_doc(
        engine, _rgss_source_label(scan), {"title-background": spec})


def rgss_expected_resources(engine, game_dir):
    scan = _rgss_scan(engine, game_dir)
    resources = []
    for rec, kind, fmt in scan["resources"]:
        if rec["source"] == "archive":
            source = f"{scan['archive_name']} entry {rec['rel']}"
        else:
            source = f"loose {rec['rel']}"
        resources.append(_make_resource_entry(
            kind, _rgss_resource_name(scan, rec), source, rec["name"], fmt, rec["size"]))
    if not resources:
        raise RenderEvidenceError(
            f"{engine}: no media resources found under {scan['root']}")
    key_resources = {}
    try:
        picked, _payload, _kind, _size = _rgss_title_selection(engine, scan)
    except RenderEvidenceError:
        picked = None
    if picked is not None:
        picked_name = _rgss_resource_name(scan, picked)
        for entry in resources:
            if entry["kind"] == "image" and entry["name"] == picked_name:
                entry["role"] = "title-background"
                key_resources["title-background"] = picked_name
                break
    boundaries = [{
        "id": f"{engine}:archive-non-media",
        "detail": (
            f"scanned {scan['archive_entries']} entries from "
            f"{scan['archive_name'] if scan['archive'] is not None else 'no archive'}; "
            f"merged {scan['loose_count']} loose files from {sorted(scan['loose_dirs'])}; "
            f"{scan['non_media']} non-media script/data entries excluded"),
        "archive_entries": scan["archive_entries"],
        "loose_files": scan["loose_count"],
        "non_media_entries": scan["non_media"],
    }]
    return _carryover_resource_doc(
        engine, _rgss_source_label(scan), resources, key_resources, boundaries)


def rgss1_expected_assets(game_dir):
    return rgss_expected_assets("rgss1", game_dir)


def rgss2_expected_assets(game_dir):
    return rgss_expected_assets("rgss2", game_dir)


def rgss3_expected_assets(game_dir):
    return rgss_expected_assets("rgss3", game_dir)


def _rgss1_expected_resources(game_dir):
    return rgss_expected_resources("rgss1", game_dir)


def _rgss2_expected_resources(game_dir):
    return rgss_expected_resources("rgss2", game_dir)


def _rgss3_expected_resources(game_dir):
    return rgss_expected_resources("rgss3", game_dir)


_RPGM_IMAGE_EXTS = frozenset(("png", "jpg", "jpeg", "webp", "bmp", "gif", "png_", "rpgmvp"))
_RPGM_AUDIO_EXTS = frozenset(("ogg", "m4a", "mp3", "wav", "opus", "ogg_", "m4a_", "rpgmvo", "rpgmvm"))
_RPGM_FONT_EXTS = frozenset(("ttf", "otf", "ttc", "woff", "woff2"))
_RPGM_VIDEO_EXTS = frozenset(("webm", "mp4", "ogv", "m4v"))
_RPGM_ENCRYPTED_IMAGE_EXTS = frozenset(("png_", "rpgmvp"))
_RPGM_TITLE_EXT_ORDER = ("png", "png_", "rpgmvp", "jpg", "jpeg", "bmp", "webp")
_RPGM_SKIP_DIRS = frozenset((
    ".git", ".hg", ".svn", "__pycache__", "node_modules",
    ".mz-timeline-backups", "swiftshader", "Dictionaries",
))

_WEBVIEW_IMAGE_EXTS = frozenset(("png", "jpg", "jpeg", "webp", "bmp", "gif"))
_WEBVIEW_AUDIO_EXTS = frozenset(("ogg", "mp3", "wav", "m4a", "opus", "flac"))
_WEBVIEW_FONT_EXTS = frozenset(("ttf", "otf", "ttc", "woff", "woff2"))
_WEBVIEW_VIDEO_EXTS = frozenset(("mp4", "webm", "ogv", "mkv"))
_WEBVIEW_DECODABLE_IMAGE_EXTS = frozenset(("png", "jpg", "jpeg", "bmp", "webp"))
_WEBVIEW_SKIP_DIRS = frozenset((
    ".git", ".hg", ".svn", "__pycache__", "node_modules",
    "swiftshader", "locales", "Dictionaries", "licenses",
))
_WEBVIEW_HTML_REF_RE = re.compile(
    r"""(?:src|href)\s*=\s*['"]([^'"#?]+)['"]|url\(\s*['"]?([^'"()#?]+)['"]?\s*\)""",
    re.IGNORECASE,
)
_WEBVIEW_TITLE_KEYWORDS = (
    "title", "cover", "splash", "keyvisual", "key_visual",
    "banner", "hero", "start", "main_bg", "bg", "logo",
)
_WEBVIEW_ICON_PATH_RE = re.compile(
    r"(?:^|[/!._-])"
    r"(?:favicon|appicon|app[_-]icon|icons?|"
    r"16x16|20x20|24x24|32x32|40x40|48x48|512x512)"
    r"(?:$|[/._-])",
)


def _is_backup_filename(name):
    lower = name.lower()
    return ".bak" in lower or ".before-" in lower or lower.startswith("_backup_")


def _rpgm_resolve_root(game_dir, engine):
    base = Path(game_dir).expanduser()
    if not base.is_dir():
        raise RenderEvidenceError(f"{engine}: game directory not found: {base}")
    for candidate in (base, base / "www", base / "data_Win"):
        if (candidate / "data" / "System.json").is_file():
            root = candidate
            break
    else:
        found = []
        queue = [(base, 0)]
        skip = _RPGM_SKIP_DIRS | frozenset(("img", "audio", "fonts", "movies", "js", "data", "save"))
        while queue:
            current, depth = queue.pop(0)
            if depth >= 5:
                continue
            try:
                entries = sorted(current.iterdir(), key=lambda item: item.name)
            except OSError:
                continue
            for entry in entries:
                if not entry.is_dir() or entry.is_symlink():
                    continue
                if entry.name.startswith(".") or entry.name in skip:
                    continue
                if (entry / "data" / "System.json").is_file():
                    found.append(entry)
                else:
                    queue.append((entry, depth + 1))
        if not found:
            raise RenderEvidenceError(
                f"{engine}: data/System.json not found under {base}")
        if len(found) > 1:
            listed = ", ".join(str(path) for path in found)
            raise RenderEvidenceError(
                f"{engine}: multiple data/System.json roots under {base}: {listed}")
        root = found[0]
    if not (root / "index.html").is_file() and not (root / "js").is_dir():
        raise RenderEvidenceError(
            f"{engine}: neither index.html nor js/ found alongside data/System.json in {root}")
    return root


def _rpgm_load_system(root, engine):
    system_path = root / "data" / "System.json"
    try:
        parsed = json.loads(system_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise RenderEvidenceError(
            f"{engine}: malformed data/System.json in {root}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RenderEvidenceError(
            f"{engine}: data/System.json is not a JSON object in {root}")
    return parsed


def _rpgm_encryption_key(system, engine):
    raw_key = str(system.get("encryptionKey") or "").strip()
    if not raw_key:
        raise RenderEvidenceError(
            f"{engine}: encrypted image requires encryptionKey in data/System.json")
    try:
        key = bytes.fromhex(raw_key)
    except ValueError as exc:
        raise RenderEvidenceError(
            f"{engine}: malformed encryptionKey in data/System.json: {exc}") from exc
    if len(key) != 16:
        raise RenderEvidenceError(
            f"{engine}: encryptionKey length {len(key)} bytes (expected 16)")
    return key


def _rpgm_decrypt_image_bytes(raw, system, engine, label):
    data = bytes(raw)
    if len(data) < 32:
        raise RenderEvidenceError(
            f"{engine}: encrypted image {label} truncated ({len(data)} bytes)")
    key = _rpgm_encryption_key(system, engine)
    header = bytes(data[16 + index] ^ key[index] for index in range(16))
    return header + data[32:]


def _rpgm_decode_image_file(path, system, engine, rel_name):
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RenderEvidenceError(f"{engine}: cannot read {path}: {exc}") from exc
    ext = _ext_lower(path.name)
    payload = raw
    if ext in _RPGM_ENCRYPTED_IMAGE_EXTS or (
        len(raw) >= 32 and raw[:5] == b"RPGMV"
        and raw[:8] != PNG_MAGIC and raw[:3] != b"\xff\xd8\xff"
    ):
        payload = _rpgm_decrypt_image_bytes(raw, system, engine, rel_name)
    if payload[:2] == b"BM":
        return _bmp_title_asset(payload)
    decoded = decode_image(payload)
    return payload, decoded["kind"], decoded["size"]


def _rpgm_find_named_title(directory, stem, root):
    if not directory.is_dir():
        return []
    wanted_exact = stem
    wanted_lower = stem.lower()
    ext_rank = {ext: idx for idx, ext in enumerate(_RPGM_TITLE_EXT_ORDER)}
    candidates = []
    for entry in sorted(directory.iterdir(), key=lambda item: item.name):
        if not entry.is_file() or entry.is_symlink() or _is_backup_filename(entry.name):
            continue
        ext = _ext_lower(entry.name)
        if ext not in _RPGM_IMAGE_EXTS:
            continue
        base_stem = entry.name[:-(len(ext) + 1)]
        if base_stem == wanted_exact:
            case_rank = 0
        elif base_stem.lower() == wanted_lower:
            case_rank = 1
        else:
            continue
        candidates.append((case_rank, ext_rank.get(ext, 99), entry.name, entry))
    candidates.sort()
    return [(item[3], item[3].relative_to(root).as_posix()) for item in candidates]


def _rpgm_pick_title(root, system, engine):
    title1 = str(system.get("title1Name") or "").strip()
    title2 = str(system.get("title2Name") or "").strip()
    candidates = []
    explicit_named = False
    if title1:
        explicit_named = True
        candidates.extend(_rpgm_find_named_title(root / "img" / "titles1", title1, root))
    if title2:
        explicit_named = True
        candidates.extend(_rpgm_find_named_title(root / "img" / "titles2", title2, root))
    if not explicit_named:
        titles_dir = root / "img" / "titles1"
        if titles_dir.is_dir():
            for entry in sorted(titles_dir.iterdir(), key=lambda item: item.name):
                if entry.is_file() and not entry.is_symlink() and not _is_backup_filename(entry.name):
                    if _ext_lower(entry.name) in _RPGM_IMAGE_EXTS:
                        candidates.append((entry, entry.relative_to(root).as_posix()))
    last_error = None
    for path, rel in candidates:
        try:
            asset_bytes, kind, size = _rpgm_decode_image_file(path, system, engine, rel)
        except (RenderEvidenceError, OSError, struct.error, ValueError, zlib.error) as exc:
            last_error = exc
            continue
        return {
            "name": rel,
            "kind": kind,
            "size": size,
            "bytes": asset_bytes,
            "sha256": hashlib.sha256(asset_bytes).hexdigest(),
        }
    if last_error is not None:
        raise RenderEvidenceError(
            f"{engine}: failed to decode title image under {root}: {last_error}") from last_error
    raise RenderEvidenceError(
        f"{engine}: no valid title image found in img/titles1 (title1Name={title1!r}) under {root}")


def _rpgm_scan_resources(root, system, engine):
    dir_specs = (
        ("img", "image", _RPGM_IMAGE_EXTS),
        ("audio", "audio", _RPGM_AUDIO_EXTS),
        ("fonts", "font", _RPGM_FONT_EXTS),
        ("movies", "video", _RPGM_VIDEO_EXTS),
    )
    resources = []
    for subdir, kind, exts in dir_specs:
        folder = root / subdir
        if not folder.is_dir():
            continue
        for current, directories, files in os.walk(folder):
            directories[:] = sorted(
                name for name in directories
                if not name.startswith(".") and name not in _RPGM_SKIP_DIRS
            )
            cur = Path(current)
            for name in sorted(files):
                if name.startswith(".") or _is_backup_filename(name):
                    continue
                path = cur / name
                if path.is_symlink() or not path.is_file():
                    continue
                ext = _ext_lower(name)
                if ext not in exts:
                    continue
                rel = path.relative_to(root).as_posix()
                fmt = "jpg" if ext == "jpeg" else ext
                try:
                    size = path.stat().st_size
                except OSError:
                    size = 0
                resources.append(_make_resource_entry(
                    kind, rel, f"file {rel}", name, fmt, size))
    if not resources:
        raise RenderEvidenceError(
            f"{engine}: no image/audio/video/font resources found under {root}")
    picked = _rpgm_pick_title(root, system, engine)
    key_resources = {}
    for entry in resources:
        if entry["kind"] == "image" and entry["name"] == picked["name"]:
            entry["role"] = "title-background"
            key_resources["title-background"] = picked["name"]
            break
    if "title-background" not in key_resources:
        raise RenderEvidenceError(
            f"{engine}: derived title image {picked['name']} missing from resource inventory")
    return resources, key_resources, picked


def _rpgm_expected_assets(engine, game_dir):
    root = _rpgm_resolve_root(game_dir, engine)
    system = _rpgm_load_system(root, engine)
    picked = _rpgm_pick_title(root, system, engine)
    spec = {
        "step": "title",
        "name": picked["name"],
        "resource": picked["name"],
        "kind": picked["kind"],
        "size": picked["size"],
        "bytes": picked["bytes"],
        "sha256": picked["sha256"],
        "required": True,
    }
    return _carryover_asset_doc(engine, str(root), {"title-background": spec})


def _rpgm_expected_resources(engine, game_dir):
    root = _rpgm_resolve_root(game_dir, engine)
    system = _rpgm_load_system(root, engine)
    resources, key_resources, _picked = _rpgm_scan_resources(root, system, engine)
    return _carryover_resource_doc(engine, str(root), resources, key_resources)


def rmmv_expected_assets(game_dir):
    return _rpgm_expected_assets("rmmv", game_dir)


def rmmz_expected_assets(game_dir):
    return _rpgm_expected_assets("rmmz", game_dir)


def _rmmv_expected_resources(game_dir):
    return _rpgm_expected_resources("rmmv", game_dir)


def _rmmz_expected_resources(game_dir):
    return _rpgm_expected_resources("rmmz", game_dir)


def _parse_asar_nonneg_int(raw, field_name, rel):
    if raw is None:
        return 0
    if isinstance(raw, (bool, float)):
        raise RenderEvidenceError(f"corrupt ASAR {field_name} for {rel}: {raw!r}")
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise RenderEvidenceError(
            f"corrupt ASAR {field_name} for {rel}: {raw!r}") from exc
    if value < 0:
        raise RenderEvidenceError(f"negative ASAR {field_name} for {rel}: {value}")
    return value


def _asar_walk_header(tree, prefix=""):
    files = tree.get("files") if isinstance(tree, dict) else None
    if not isinstance(files, dict):
        return
    for name in sorted(files):
        node = files[name]
        if not isinstance(node, dict):
            continue
        rel = f"{prefix}/{name}" if prefix else name
        if isinstance(node.get("files"), dict):
            yield from _asar_walk_header(node, rel)
        elif "link" in node:
            continue
        else:
            size = _parse_asar_nonneg_int(node.get("size", 0), "size", rel)
            if not node.get("unpacked") and "offset" in node:
                _parse_asar_nonneg_int(node.get("offset"), "offset", rel)
            yield rel, size


def _select_electron_asars(source):
    if source.is_file() and source.suffix.lower() == ".asar":
        return [source]
    if not source.is_dir():
        return []
    candidates = [
        item for item in source.rglob("*.asar")
        if item.is_file() and not item.is_symlink()
    ]

    def _priority(item):
        rel = item.relative_to(source).as_posix()
        parts = [part.lower() for part in rel.split("/")]
        if len(parts) == 3 and parts[0] == "data" and parts[1] == "resources":
            tier = 0
        elif len(parts) == 2 and parts[0] == "resources":
            tier = 1
        elif len(parts) == 1:
            tier = 2
        else:
            tier = 3
        return (tier, len(parts), rel)

    selected = []
    seen_names = set()
    for item in sorted(candidates, key=_priority):
        key = item.name.lower()
        if key in seen_names:
            continue
        seen_names.add(key)
        selected.append(item)
    selected.sort(key=lambda item: item.relative_to(source).as_posix())
    return selected


def _webview_base_root(source, entry_info):
    if source.is_file():
        return source
    rel = entry_info.get("asar") or entry_info.get("root") or "."
    if rel == ".":
        return source
    parts = [part for part in rel.replace("\\", "/").split("/") if part]
    lower = [part.lower() for part in parts]
    if len(parts) >= 3 and lower[-3] == "data" and lower[-2] == "resources":
        prefix = parts[:-3]
    elif len(parts) >= 2 and lower[-2] == "resources":
        prefix = parts[:-2]
    elif len(parts) >= 1 and lower[-1].endswith(".asar"):
        prefix = parts[:-1]
    elif len(parts) >= 1 and lower[-1] == "app":
        prefix = parts[:-1]
    else:
        prefix = parts
    return source.joinpath(*prefix) if prefix else source


def _webview_load_view(engine, game_dir):
    raw_source = Path(game_dir).expanduser()
    if not raw_source.exists():
        raise RenderEvidenceError(f"{engine}: source not found: {raw_source}")
    try:
        raw_entry = _webview_preflight.discover_electron_entry(raw_source)
    except (_webview_preflight.WebViewPreflightError, OSError, ValueError, TypeError) as exc:
        raise RenderEvidenceError(f"{engine}: {exc}") from exc
    source = _webview_base_root(raw_source, raw_entry)
    try:
        entry_info = (
            raw_entry if source == raw_source
            else _webview_preflight.discover_electron_entry(source)
        )
    except (_webview_preflight.WebViewPreflightError, OSError, ValueError, TypeError) as exc:
        raise RenderEvidenceError(f"{engine}: {exc}") from exc

    resources = []
    image_locators = []
    seen_res = set()

    def add_media(res_name, source_label, record_name, byte_size, locator):
        kind, fmt = _classify_media(
            record_name, _WEBVIEW_IMAGE_EXTS, _WEBVIEW_AUDIO_EXTS,
            _WEBVIEW_VIDEO_EXTS, _WEBVIEW_FONT_EXTS)
        if kind is None:
            return
        key = (kind, res_name)
        if key in seen_res:
            return
        seen_res.add(key)
        resources.append(_make_resource_entry(
            kind, res_name, source_label, record_name, fmt, byte_size))
        if kind == "image":
            image_locators.append({
                "res_name": res_name,
                "record_name": record_name,
                "norm": res_name.lower(),
                "ext": fmt,
                "size": int(byte_size),
                "locator": locator,
            })

    asars = _select_electron_asars(source)
    for asar in asars:
        asar_rel = asar.name if source.is_file() else asar.relative_to(source).as_posix()
        try:
            header = _webview_preflight.read_asar_header(asar)
        except (_webview_preflight.WebViewPreflightError, OSError, ValueError, TypeError) as exc:
            raise RenderEvidenceError(f"{engine}: {exc}") from exc
        for member, size in _asar_walk_header(header):
            if _is_backup_filename(member.rsplit("/", 1)[-1]):
                continue
            res_name = f"{asar_rel}!{member}"
            add_media(
                res_name, f"{asar_rel} entry {member}", member.rsplit("/", 1)[-1],
                size, ("asar", asar, member),
            )

    if source.is_dir() and (not asars or entry_info.get("kind") == "directory"):
        root_rel = entry_info.get("root") or "."
        scan_root = source if root_rel == "." else source / root_rel
        if scan_root.is_dir():
            for current, directories, files in os.walk(scan_root):
                directories[:] = sorted(
                    name for name in directories
                    if not name.startswith(".") and name not in _WEBVIEW_SKIP_DIRS
                )
                cur = Path(current)
                for name in sorted(files):
                    if name.startswith(".") or _is_backup_filename(name):
                        continue
                    path = cur / name
                    if path.is_symlink() or not path.is_file():
                        continue
                    rel = path.relative_to(source).as_posix()
                    try:
                        size = path.stat().st_size
                    except OSError:
                        size = 0
                    add_media(rel, f"file {rel}", name, size, ("file", path, rel))

    if not resources:
        raise RenderEvidenceError(
            f"{engine}: no image/audio/video/font resources found under {source}")
    return {
        "source": source,
        "entry": entry_info,
        "resources": resources,
        "image_locators": image_locators,
    }


def _webview_entry_html_refs(view):
    source = view["source"]
    entry = view["entry"]
    html = ""
    try:
        if entry.get("kind") == "asar" and entry.get("asar"):
            asar_path = source if source.is_file() else source / entry["asar"]
            raw = _webview_preflight.read_asar_file(
                asar_path, entry["entry"], max_bytes=262144)
            html = raw.decode("utf-8", errors="ignore")
        else:
            target = source / entry["entry_path"]
            if target.is_file():
                html = target.read_bytes()[:262144].decode("utf-8", errors="ignore")
    except (_webview_preflight.WebViewPreflightError, OSError, ValueError, TypeError):
        html = ""
    refs = set()
    for match in _WEBVIEW_HTML_REF_RE.finditer(html):
        token = (match.group(1) or match.group(2) or "").strip().replace("\\", "/")
        while token.startswith("./") or token.startswith("../"):
            token = token[2:] if token.startswith("./") else token[3:]
        token = token.lstrip("/").lower()
        if not token:
            continue
        refs.add(token)
        refs.add(token.rsplit("/", 1)[-1])
    return refs


def _webview_read_locator(locator, max_bytes=None):
    kind = locator[0]
    if kind == "asar":
        _kind, asar_path, member = locator
        try:
            return _webview_preflight.read_asar_file(asar_path, member, max_bytes=max_bytes)
        except (_webview_preflight.WebViewPreflightError, OSError, ValueError, TypeError) as exc:
            raise RenderEvidenceError(str(exc)) from exc
    _kind, path, _rel = locator
    try:
        with open(path, "rb") as handle:
            return handle.read() if max_bytes is None else handle.read(max_bytes)
    except OSError as exc:
        raise RenderEvidenceError(f"cannot read {path}: {exc}") from exc


def _is_decodable_image_magic(head):
    return (
        len(head) >= 8 and head[:8] == PNG_MAGIC
        or len(head) >= 3 and head[:3] == b"\xff\xd8\xff"
        or len(head) >= 2 and head[:2] == b"BM"
        or len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    )


def _is_webview_icon_path(norm):
    text = str(norm).replace("\\", "/").lower()
    return bool(_WEBVIEW_ICON_PATH_RE.search(text))


def _webview_pick_title(engine, view):
    refs = _webview_entry_html_refs(view)
    candidates = [
        item for item in view["image_locators"]
        if item["ext"] in _WEBVIEW_DECODABLE_IMAGE_EXTS
        and not _is_webview_icon_path(item["norm"])
    ]

    def priority(item):
        norm = item["norm"]
        base = item["record_name"].lower()
        member = norm.split("!", 1)[-1]
        if member in refs or base in refs:
            group = 0
            kw_rank = 0
        else:
            kw_rank = next(
                (idx for idx, token in enumerate(_WEBVIEW_TITLE_KEYWORDS) if token in member),
                len(_WEBVIEW_TITLE_KEYWORDS),
            )
            group = 1 if kw_rank < len(_WEBVIEW_TITLE_KEYWORDS) else 2
        return (group, kw_rank, -item["size"], item["res_name"])

    ordered = sorted(candidates, key=priority)
    last_error = None
    decoded_attempts = 0
    for item in ordered:
        try:
            head = _webview_read_locator(item["locator"], max_bytes=12)
        except (RenderEvidenceError, OSError) as exc:
            last_error = exc
            continue
        if not _is_decodable_image_magic(head):
            continue
        decoded_attempts += 1
        try:
            raw = _webview_read_locator(item["locator"])
            if head[:2] == b"BM":
                asset_bytes, kind, size = _bmp_title_asset(raw)
            else:
                decoded = decode_image(raw)
                asset_bytes, kind, size = raw, decoded["kind"], decoded["size"]
        except (RenderEvidenceError, OSError, struct.error, ValueError, zlib.error) as exc:
            last_error = exc
            if decoded_attempts >= 32:
                break
            continue
        return {
            "name": item["res_name"],
            "kind": kind,
            "size": size,
            "bytes": asset_bytes,
            "sha256": hashlib.sha256(asset_bytes).hexdigest(),
        }
    if last_error is not None:
        raise RenderEvidenceError(
            f"{engine}: failed to decode title image under {view['source']}: {last_error}") from last_error
    raise RenderEvidenceError(
        f"{engine}: no decodable title image found under {view['source']}")


def _webview_expected_assets(engine, game_dir):
    view = _webview_load_view(engine, game_dir)
    picked = _webview_pick_title(engine, view)
    spec = {
        "step": "title",
        "name": picked["name"],
        "resource": picked["name"],
        "kind": picked["kind"],
        "size": picked["size"],
        "bytes": picked["bytes"],
        "sha256": picked["sha256"],
        "required": True,
    }
    return _carryover_asset_doc(engine, str(view["source"]), {"title-background": spec})


def _webview_expected_resources(engine, game_dir):
    view = _webview_load_view(engine, game_dir)
    picked = _webview_pick_title(engine, view)
    resources = view["resources"]
    key_resources = {}
    for entry in resources:
        if entry["kind"] == "image" and entry["name"] == picked["name"]:
            entry["role"] = "title-background"
            key_resources["title-background"] = picked["name"]
            break
    if "title-background" not in key_resources:
        raise RenderEvidenceError(
            f"{engine}: derived title image {picked['name']} missing from resource inventory")
    return _carryover_resource_doc(engine, str(view["source"]), resources, key_resources)


def electron_expected_assets(game_dir):
    return _webview_expected_assets("electron", game_dir)


def _electron_expected_resources(game_dir):
    return _webview_expected_resources("electron", game_dir)


def nwjs_expected_assets(game_dir):
    return _webview_expected_assets("nwjs", game_dir)


def _nwjs_expected_resources(game_dir):
    return _webview_expected_resources("nwjs", game_dir)


_CARRYOVER_ASSET_DERIVERS = {
    "aoi": aoi_expected_assets,
    "pasture": pasture_expected_assets,
    "artemis": artemis_expected_assets,
    "bishop": bishop_expected_assets,
    "willplus": willplus_expected_assets,
    "qlie": qlie_expected_assets,
    "krkr": krkr_expected_assets,
    "reallive": reallive_expected_assets,
    "malie": malie_expected_assets,
    "siglus": siglus_expected_assets,
    "rgss1": rgss1_expected_assets,
    "rgss2": rgss2_expected_assets,
    "rgss3": rgss3_expected_assets,
    "rmmv": rmmv_expected_assets,
    "rmmz": rmmz_expected_assets,
    "electron": electron_expected_assets,
    "nwjs": nwjs_expected_assets,
}

_CARRYOVER_RESOURCE_DERIVERS = {
    "aoi": _aoi_expected_resources,
    "pasture": _pasture_expected_resources,
    "artemis": _artemis_expected_resources,
    "bishop": _bishop_expected_resources,
    "willplus": _willplus_expected_resources,
    "qlie": _qlie_expected_resources,
    "krkr": _krkr_expected_resources,
    "reallive": _reallive_expected_resources,
    "malie": _malie_expected_resources,
    "siglus": _siglus_expected_resources,
    "rgss1": _rgss1_expected_resources,
    "rgss2": _rgss2_expected_resources,
    "rgss3": _rgss3_expected_resources,
    "rmmv": _rmmv_expected_resources,
    "rmmz": _rmmz_expected_resources,
    "electron": _electron_expected_resources,
    "nwjs": _nwjs_expected_resources,
}


def expectations_from_manifest(path):
    """Load explicit asset expectations from a JSON manifest.

    Accepted shapes:
    - `{"engines": {"<engine>": {"<step>": {"asset": "rel.png", "region": [...],
      "threshold": 0.45}}}}`
    - `{"<engine>": {"<step>": "rel.png" | {"asset": "rel.png", ...}}}`

    Asset paths resolve relative to the manifest directory; missing files or
    malformed JSON raise `RenderEvidenceError` by name.
    """
    manifest = Path(path)
    if not manifest.is_file():
        raise RenderEvidenceError(f"expected-assets manifest missing: {manifest}")
    try:
        document = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RenderEvidenceError(
            f"expected-assets manifest unreadable: {manifest}: {exc}") from exc
    if not isinstance(document, dict):
        raise RenderEvidenceError(f"expected-assets manifest is not an object: {manifest}")
    engines = document.get("engines", document)
    if not isinstance(engines, dict):
        raise RenderEvidenceError(f"expected-assets engines is not an object: {manifest}")
    result = {}
    base = manifest.parent
    for engine, steps in engines.items():
        if not isinstance(steps, dict):
            raise RenderEvidenceError(
                f"expected-assets entry for {engine} is not an object")
        assets = {}
        for step, spec in steps.items():
            if step == "resources":
                # Resource inventory extension (`resources: [...]`); parsed by
                # `manifest_resources`, never an image asset expectation.
                continue
            if isinstance(spec, str):
                spec = {"asset": spec}
            if not isinstance(spec, dict):
                raise RenderEvidenceError(
                    f"expected-assets entry for {engine}/{step} is not an object")
            relative = spec.get("asset") or spec.get("path")
            if not relative:
                raise RenderEvidenceError(
                    f"expected-assets entry for {engine}/{step} has no asset path")
            asset_path = Path(relative)
            if not asset_path.is_absolute():
                asset_path = base / asset_path
            if not asset_path.is_file():
                raise RenderEvidenceError(
                    f"expected-assets asset for {engine}/{step} missing: {asset_path}")
            payload = asset_path.read_bytes()
            decoded = decode_image(payload)
            name = spec.get("name") or asset_path.name
            entry = {
                "step": step,
                "name": name,
                "kind": decoded["kind"],
                "size": decoded["size"],
                "bytes": payload,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "required": bool(spec.get("required", True)),
            }
            if "region" in spec:
                region = spec["region"]
                if not isinstance(region, (list, tuple)) or len(region) != 4:
                    raise RenderEvidenceError(
                        f"expected-assets region for {engine}/{step} must be 4 ints")
                entry["region"] = tuple(int(v) for v in region)
            if "threshold" in spec:
                entry["threshold"] = float(spec["threshold"])
            assets[name] = entry
        result[engine] = assets
    return result


def expected_assets(engine, game_dir=None, manifest_path=None):
    """Derived expectations for an engine, or a named `unavailable` status.

    SRPG Studio is hard-required: deriving its title asset from `runtime.rts`
    either succeeds or raises `RenderEvidenceError`. Other engines may be
    extended through `PC2A_EXPECTED_ASSETS` (or an explicit `manifest_path`);
    without a manifest entry they return `status="unavailable"` with the named
    reason `no-derived-assets:<engine>` so the gate can apply the visibility
    check instead of inventing asset filenames.
    """
    manifest_path = manifest_path or os.environ.get("PC2A_EXPECTED_ASSETS")
    manifest = expectations_from_manifest(manifest_path) if manifest_path else {}
    if (engine in RGSS_ENGINES or engine in WEBVIEW_DERIVED_ENGINES) and game_dir is None:
        raise RenderEvidenceError(f"{engine} expected assets require game_dir")
    if engine == "godot":
        if game_dir is None:
            raise RenderEvidenceError(
                "godot expected assets require game_dir (project.godot or .pck)")
        result = godot_expected_assets(game_dir)
        for name, spec in manifest.get(engine, {}).items():
            if name not in result["assets"]:
                result["assets"][name] = spec
        return result
    if engine == "srpgstudio":
        if game_dir is None:
            raise RenderEvidenceError(
                "srpgstudio expected assets require game_dir (runtime.rts)")
        result = srpgstudio_expected_assets(game_dir)
        for name, spec in manifest.get(engine, {}).items():
            if name not in result["assets"]:
                result["assets"][name] = spec
        return result
    if engine in _CARRYOVER_ASSET_DERIVERS and game_dir is not None:
        result = _CARRYOVER_ASSET_DERIVERS[engine](game_dir)
        for name, spec in manifest.get(engine, {}).items():
            if name not in result["assets"]:
                result["assets"][name] = spec
        return result
    if engine in manifest:
        return {
            "engine": engine,
            "status": "available",
            "source": str(manifest_path),
            "assets": manifest[engine],
        }
    return {
        "engine": engine,
        "status": "unavailable",
        "reason": f"no-derived-assets:{engine}",
        "source": "",
        "assets": {},
    }


def title_asset_name(expected, engine):
    assets = (expected or {}).get("assets", {}) if isinstance(expected, dict) else {}
    for name, spec in assets.items():
        if isinstance(spec, dict) and spec.get("step") == "title":
            return name
    return ("title-background"
            if engine in ("srpgstudio", "godot") or engine in WEBVIEW_DERIVED_ENGINES
            else "visible")


def evaluate_frame(engine, step, frame_path, expected=None,
                   threshold=None, mask_rects=()):
    """Judge one frame: asset match when an expectation exists, else visibility.

    Returns `(verdict, score, detail)`. `verdict` is `"passed"` or `"failed"`.
    SRPG Studio's `title` step must find its derived `title-background` asset;
    a missing expectation fails by name instead of silently passing.
    """
    assets = (expected or {}).get("assets", {}) if isinstance(expected, dict) else {}
    spec = None
    spec_name = ""
    for name, candidate in assets.items():
        if not isinstance(candidate, dict):
            continue
        if candidate.get("step") == step:
            spec = candidate
            spec_name = name
            break
    if spec is not None:
        limit = float(threshold if threshold is not None
                      else spec.get("threshold", DEFAULT_MATCH_THRESHOLD))
        candidates = [spec["bytes"]] + list(spec.get("alternates") or ())
        matched = None
        for candidate_bytes in candidates:
            attempt = match_asset(
                frame_path, candidate_bytes, region=spec.get("region"),
                threshold=limit, mask_rects=mask_rects)
            if matched is None or attempt["score"] > matched["score"]:
                matched = attempt
            if matched["passed"]:
                break
        verdict = "passed" if matched["passed"] else "failed"
        detail = (
            f"asset={spec_name} name={spec.get('name', '')} "
            f"kind={spec.get('kind', '')} {matched['detail']}")
        return verdict, matched["score"], detail
    if engine == "srpgstudio" and step == "title":
        stats = frame_stats(frame_path, mask_rects=mask_rects)
        return ("failed", 0.0,
                "srpgstudio title requires derived title-background asset "
                f"(missing); dark_fraction={stats['dark_fraction']:.4f} "
                f"lit_fraction={stats['lit_fraction']:.4f}")
    stats = frame_stats(frame_path, mask_rects=mask_rects)
    score = round(1.0 - stats["dark_fraction"], 4)
    verdict = "passed" if stats["visible"] else "failed"
    reason = ("near-black" if stats["near_black"]
              else ("near-uniform" if stats["near_uniform"] else "visible"))
    detail = (
        f"no derived asset for {engine}/{step}: visibility={reason} "
        f"dark_fraction={stats['dark_fraction']:.4f} "
        f"lit_fraction={stats['lit_fraction']:.4f} "
        f"unique_colors={stats['unique_colors']}")
    return verdict, score, detail


# ---------------------------------------------------------------------------
# delivery-frames-<engine>.tsv manifest
# ---------------------------------------------------------------------------

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest().lower()


def write_frames_manifest(path, rows, engine=None, artifact_sha=None):
    """Write `delivery-frames-<engine>.tsv` with meta header and frame rows.

    Rows are dicts with keys `engine step frame sha256 asset score verdict`
    (missing engine/artifact_sha may come from kwargs). A row without a real
    64-hex frame sha256 is refused: the manifest binds real archived frames,
    never a bare self-report.
    """
    rows = [dict(row) for row in rows]
    if not rows:
        raise RenderEvidenceError("write_frames_manifest: refusing to write empty manifest")
    row_engines = {str(row.get("engine")) for row in rows if row.get("engine")}
    if engine is None:
        if len(row_engines) != 1:
            raise RenderEvidenceError(
                "write_frames_manifest: engine missing and rows disagree")
        engine = next(iter(row_engines))
    engine = str(engine)
    row_shas = {str(row.get("artifact_sha")).lower()
                for row in rows if row.get("artifact_sha")}
    if artifact_sha is None and len(row_shas) == 1:
        artifact_sha = next(iter(row_shas))
    artifact_sha = str(artifact_sha or "").lower()
    if not SHA256_RE.match(artifact_sha):
        raise RenderEvidenceError(
            "write_frames_manifest: artifact_sha must be a 64-hex SHA-256")
    lines = [
        f"# engine={engine}",
        f"# artifact_sha={artifact_sha}",
        "\t".join(FRAMES_COLUMNS),
    ]
    for index, row in enumerate(rows, 1):
        row_engine = str(row.get("engine") or engine)
        if row_engine != engine:
            raise RenderEvidenceError(
                f"write_frames_manifest: row {index} engine {row_engine!r} != {engine!r}")
        step = str(row.get("step") or "").strip()
        frame = str(row.get("frame") or "").strip()
        sha = str(row.get("sha256") or "").lower()
        if not step or not frame:
            raise RenderEvidenceError(
                f"write_frames_manifest: row {index} missing step/frame")
        if not SHA256_RE.match(sha):
            raise RenderEvidenceError(
                f"write_frames_manifest: row {index} ({step}) missing real 64-hex sha256")
        asset = str(row.get("asset") or "visible").strip()
        score = row.get("score", 0.0)
        score_text = score.strip() if isinstance(score, str) else f"{float(score):.4f}"
        verdict = str(row.get("verdict") or "failed").strip()
        lines.append("\t".join((row_engine, step, frame, sha, asset, score_text, verdict)))
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def _parse_frames_manifest(text):
    meta = {}
    header = None
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("#"):
            body = line.lstrip("#").strip()
            if "=" in body:
                key, value = body.split("=", 1)
                meta[key.strip()] = value.strip()
            continue
        cols = line.split("\t")
        if header is None:
            header = [col.strip() for col in cols]
            continue
        rows.append(cols)
    return meta, header, rows


def _dedupe(items):
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def verify_frames_manifest(path, engine, artifact_sha=None, frames_dir=None):
    """Validate a `delivery-frames-<engine>.tsv` manifest and return blockers.

    Checks: file exists, header columns, meta `# engine=` and
    `# artifact_sha=` (matching `artifact_sha` when given), every row's frame
    file exists next to the manifest (or `frames_dir`) and its real sha256
    matches, every frame re-decoded is visible (not near-black/uniform),
    every verdict is `passed`, title row has the right asset
    (`title-background` for srpgstudio, any non-empty visible marker otherwise)
    and there is a passed play/visual step row.
    """
    manifest = Path(path)
    if not manifest.is_file():
        return [f"missing-frame-evidence:{engine}"]
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"missing-frame-evidence:{engine}:{exc}"]
    meta, header, raw_rows = _parse_frames_manifest(text)
    base = Path(frames_dir) if frames_dir is not None else manifest.parent
    blockers = []
    if header != list(FRAMES_COLUMNS):
        blockers.append(f"malformed-frame-evidence:{engine}:header")
    if not raw_rows:
        blockers.append(f"frame-evidence-empty:{engine}")
    meta_engine = meta.get("engine")
    if meta_engine != engine:
        blockers.append(
            f"frame-evidence-engine-mismatch:{engine}:{meta_engine or 'missing'}")
    meta_sha = (meta.get("artifact_sha") or "").lower()
    if not SHA256_RE.match(meta_sha):
        blockers.append(f"frame-evidence-missing-sha:{engine}")
    elif artifact_sha is not None and meta_sha != str(artifact_sha).lower():
        blockers.append(
            f"frame-evidence-sha-mismatch:{engine}:{meta_sha}!={str(artifact_sha).lower()}")
    title_present = False
    title_ok = False
    play_present = False
    play_ok = False
    title_shas = set()
    for index, cols in enumerate(raw_rows, 1):
        if len(cols) != len(FRAMES_COLUMNS):
            blockers.append(f"malformed-frame-evidence:{engine}:row{index}")
            continue
        row_engine, step, frame, sha, asset, score, verdict = (
            col.strip() for col in cols)
        if row_engine != engine:
            blockers.append(
                f"frame-evidence-engine-mismatch:{engine}:{step}:{row_engine}")
        sha_l = sha.lower()
        if not SHA256_RE.match(sha_l):
            blockers.append(f"frame-evidence-missing-sha:{engine}:{step}")
            continue
        frame_path = Path(frame)
        if not frame_path.is_absolute():
            frame_path = base / frame_path
        if not frame_path.is_file():
            blockers.append(f"frame-file-missing:{engine}:{step}:{frame}")
            continue
        actual_sha = sha256_file(frame_path)
        if actual_sha != sha_l:
            blockers.append(f"frame-file-sha-mismatch:{engine}:{step}:{frame}")
        try:
            score_value = float(score)
        except (TypeError, ValueError):
            score_value = None
            blockers.append(f"malformed-frame-evidence:{engine}:{step}:score")
        if score_value is not None and not (0.0 <= score_value <= 1.0):
            blockers.append(f"malformed-frame-evidence:{engine}:{step}:score")
        stats = None
        try:
            stats = frame_stats(frame_path)
        except RenderEvidenceError as exc:
            blockers.append(f"frame-asset-failed:{engine}:{step}:undecodable:{exc}")
        row_passed = verdict == "passed"
        if stats is not None and row_passed and not stats["visible"]:
            blockers.append(f"frame-asset-failed:{engine}:{step}:near-black-or-uniform")
            row_passed = False
        if verdict != "passed":
            blockers.append(f"frame-asset-failed:{engine}:{step}:{verdict or 'missing'}")
        if step == "title":
            title_present = True
            title_shas.add(sha_l)
            if engine in ("srpgstudio", "godot") or engine in WEBVIEW_DERIVED_ENGINES:
                if asset != "title-background":
                    blockers.append(
                        f"frame-asset-failed:{engine}:title:asset={asset or 'missing'}"
                        "(expected-title-background)")
                elif row_passed:
                    title_ok = True
            else:
                if asset in ("", "-", "missing"):
                    blockers.append(
                        f"frame-asset-failed:{engine}:title:asset={asset or 'missing'}")
                elif row_passed:
                    title_ok = True
        elif (step.startswith("play") or "visual" in step):
            play_present = True
            if sha_l in title_shas:
                blockers.append(
                    f"frame-asset-failed:{engine}:{step}:duplicate-of-title")
                row_passed = False
            if row_passed:
                play_ok = True
    if not title_present:
        blockers.append(f"missing-title-frame-evidence:{engine}")
    elif not title_ok:
        blockers.append(f"frame-asset-failed:{engine}:title")
    if not play_present:
        blockers.append(f"missing-play-frame-evidence:{engine}")
    elif not play_ok:
        blockers.append(f"frame-asset-failed:{engine}:play")
    return _dedupe(blockers)


def evaluate_frames_manifest(manifest_path, engine=None, artifact_sha=None,
                             evidence_dir=None):
    """Evaluate `delivery-frames-<engine>.tsv` and return blockers.

    When `manifest_path` is None and `evidence_dir` + `engine` are given the
    conventional `evidence_dir/delivery-frames-<engine>.tsv` is resolved.
    `evidence_dir` also overrides frame file resolution when the manifest lives
    elsewhere.
    """
    if manifest_path is None:
        if evidence_dir is None or engine is None:
            raise RenderEvidenceError(
                "evaluate_frames_manifest: manifest_path or evidence_dir+engine required")
        manifest_path = Path(evidence_dir) / f"delivery-frames-{engine}.tsv"
    if engine is None:
        manifest = Path(manifest_path)
        if manifest.is_file():
            meta, _header, _rows = _parse_frames_manifest(
                manifest.read_text(encoding="utf-8"))
            engine = meta.get("engine") or "unknown"
        else:
            engine = "unknown"
    return verify_frames_manifest(manifest_path, engine, artifact_sha=artifact_sha,
                                  frames_dir=evidence_dir)


def _runtime_evidence_row(manifest_path, engine):
    manifest = Path(manifest_path)
    if not manifest.is_file():
        return None
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if cols and cols[0].strip() == "engine":
            continue
        if cols and cols[0].strip() == engine:
            return cols
    return None


def evaluate_frame_evidence_bound(runtime_manifest_path, engine, evidence_dir=None,
                                  game_dir=None, expected_resources=None):
    """Gate: bind `delivery-frames-<engine>.tsv` and
    `delivery-resources-<engine>.tsv` to the runtime-evidence sha.

    The manifests must live next to the runtime-evidence manifest (or in
    `evidence_dir`), carry the same `artifact_sha` as the runtime-evidence row,
    and pass both `verify_frames_manifest` and `verify_resource_manifest`.
    """
    manifest = Path(runtime_manifest_path)
    frames_dir = Path(evidence_dir) if evidence_dir is not None else manifest.parent
    frames_path = frames_dir / f"delivery-frames-{engine}.tsv"
    row = _runtime_evidence_row(manifest, engine)
    artifact_sha = None
    if row is not None and len(row) >= 3:
        candidate = row[2].strip().lower()
        if SHA256_RE.match(candidate):
            artifact_sha = candidate
    if artifact_sha is None:
        blockers = []
        if not manifest.is_file():
            blockers.append(f"missing-runtime-evidence:{engine}")
        else:
            blockers.append(f"engine-not-bound:{engine}")
        if not frames_path.is_file():
            blockers.append(f"missing-frame-evidence:{engine}")
        blockers.extend(evaluate_resource_evidence_bound(
            manifest, engine, evidence_dir=evidence_dir, game_dir=game_dir,
            expected_resources=expected_resources))
        return _dedupe(blockers)
    return _dedupe(
        verify_frames_manifest(frames_path, engine, artifact_sha=artifact_sha)
        + evaluate_resource_evidence_bound(
            manifest, engine, evidence_dir=evidence_dir, game_dir=game_dir,
            expected_resources=expected_resources))


# ---------------------------------------------------------------------------
# SDTS v1 parser (mirrors crysirror-srpgstudio/src/archive/sdts.rs)
# ---------------------------------------------------------------------------

SDTS_MAGIC = b"SDTS"
SDTS_VERSION = 1
SDTS_DATA_BASE = 0xA8
SDTS_GROUP_TABLE_OFFSET = 0x1C
SDTS_GROUP_TABLE_LEN = 35
SDTS_SCRIPT_TABLE_OFFSET = 0xA8
SDTS_SCRIPT_TABLE_LEN = 17
SDTS_NAME_LENGTH_OFFSET = 0xF0
SDTS_HEADER_LEN = 0x120
SDTS_MAX_RECORDS = 1 << 20
SDTS_MAX_NAME_BYTES = 4096

# Resource categories. `image / audio / video / font` are the required
# delivery categories (every manifest must carry a category row for each);
# `text` is accepted for engines that derive textual resources.
RESOURCE_KINDS = ("image", "audio", "video", "font", "text")
REQUIRED_RESOURCE_KINDS = ("image", "audio", "video", "font")
SUBSTITUTION_TYPES = ("format", "asset")
RESOURCE_ALLOWED_SUBSTITUTIONS = {
    "image": ("format", "asset"),
    "audio": ("format", "asset"),
    "video": ("format", "asset"),
    "font": ("asset",),
    "text": ("asset",),
}
RESOURCE_COLUMNS = ("engine", "state", "kind", "name", "expected", "observed",
                    "substitution", "verdict", "detail")

# SRPG Studio classification derived from the native resource layout:
#   runtime.rts PoolSet A (16 slots) and C (15 slots) hold pictures,
#   PoolSet B slot 1 holds SE Ogg streams;
#   data.dts group 0..29 image bulk groups (5/6/7/11 empty in the retail copy),
#   group 30 = project BGM, group 31 = project SE, group 32 = fonts,
#   group 33 empty; the 35th table entry points at the trailing name-indexed
#   store run (scripts + files), recorded as a named boundary.
SRPG_RUNTIME_POOL_KIND = {"A": "image", "B": "audio", "C": "image"}
SRPG_IMAGE_GROUPS = (0, 1, 2, 3, 4, 8, 9, 10, 12, 13, 14) + tuple(range(15, 30))
SRPG_AUDIO_GROUPS = (30, 31)
SRPG_FONT_GROUPS = (32,)
SRPG_RUNTIME_ROLES = {
    ("A", 11, 0): "title-background",
    ("A", 11, 1): "gameover-background",
    ("A", 11, 2): "ending-background",
    ("C", 10, 0): "title-menu-cursor",
}
SRPG_DATA_ROLES = {(15, 0): "message-window"}
SRPG_UNASSIGNED_AUDIO_ROLES = {
    "commandselect": "unassigned: JS sound key -> sound-table record mapping is "
                     "not derived (the sound table lives in the encrypted data section)",
    "operationblock": "unassigned: JS sound key -> sound-table record mapping is "
                      "not derived (the sound table lives in the encrypted data section)",
}


def _read_u32(buf, offset, field, limit=None):
    limit = len(buf) if limit is None else limit
    if offset < 0 or offset + 4 > limit:
        raise RenderEvidenceError(
            f"sdts: {field} at {offset:#x} is past limit {limit:#x}")
    return struct.unpack_from("<I", buf, offset)[0]


def _open_buffer(source):
    if isinstance(source, (bytes, bytearray, memoryview)):
        return source, None
    path = Path(source)
    handle = open(path, "rb")
    try:
        view = mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)
    except Exception:
        handle.close()
        raise
    return view, (handle, view)


def _close_buffer(handle):
    if handle is None:
        return
    file_handle, view = handle
    view.close()
    file_handle.close()


def _sdts_parse_header(buf):
    if len(buf) < SDTS_HEADER_LEN:
        raise RenderEvidenceError(
            f"sdts: header truncated (need {SDTS_HEADER_LEN} bytes, got {len(buf)})")
    if bytes(buf[0:4]) != SDTS_MAGIC:
        raise RenderEvidenceError("sdts: bad magic (expected SDTS)")
    version = _read_u32(buf, 4, "version")
    if version != SDTS_VERSION:
        raise RenderEvidenceError(
            f"sdts: unsupported version {version} (only {SDTS_VERSION} is known)")
    tag = _read_u32(buf, 8, "tag")
    payload_end = _read_u32(buf, 0x14, "payload end") + SDTS_DATA_BASE
    if payload_end < SDTS_HEADER_LEN:
        raise RenderEvidenceError(
            f"sdts: payload end {payload_end:#x} precedes the header")
    if payload_end > len(buf):
        raise RenderEvidenceError(
            f"sdts: payload end {payload_end:#x} exceeds file length {len(buf):#x}")
    groups = []
    for index in range(SDTS_GROUP_TABLE_LEN):
        at = SDTS_GROUP_TABLE_OFFSET + index * 4
        absolute = _read_u32(buf, at, f"group {index} offset") + SDTS_DATA_BASE
        if groups and absolute < groups[-1]:
            raise RenderEvidenceError(
                f"sdts: group table not increasing at entry {index} "
                f"({groups[-1]:#x} then {absolute:#x})")
        if absolute < SDTS_HEADER_LEN:
            raise RenderEvidenceError(
                f"sdts: group {index} starts inside the header ({absolute:#x})")
        if absolute > payload_end:
            raise RenderEvidenceError(
                f"sdts: group {index} starts past payload end ({absolute:#x} > {payload_end:#x})")
        groups.append(absolute)
    script_groups = []
    for index in range(SDTS_SCRIPT_TABLE_LEN):
        at = SDTS_SCRIPT_TABLE_OFFSET + 4 + index * 4
        script_groups.append(
            _read_u32(buf, at, f"script group {index} offset") + SDTS_DATA_BASE)
    name_len = _read_u32(buf, SDTS_NAME_LENGTH_OFFSET, "header name length")
    if name_len == 0 or name_len % 2 or name_len > SDTS_MAX_NAME_BYTES:
        raise RenderEvidenceError(
            f"sdts: header name length {name_len} out of range")
    if 0xF4 + name_len > SDTS_HEADER_LEN:
        raise RenderEvidenceError(
            f"sdts: header name of {name_len} bytes overruns header")
    raw_name = bytes(buf[0xF4:0xF4 + name_len])
    try:
        name = raw_name.decode("utf-16le").rstrip("\x00")
    except UnicodeDecodeError as exc:
        raise RenderEvidenceError(
            f"sdts: header name is not valid UTF-16LE: {exc}") from exc
    return {
        "version": version,
        "tag": tag,
        "payload_end": payload_end,
        "groups": groups,
        "script_groups": script_groups,
        "name": name,
    }


def _sdts_decode_name(raw, what):
    try:
        return bytes(raw).decode("utf-16le").rstrip("\x00")
    except UnicodeDecodeError as exc:
        raise RenderEvidenceError(f"sdts: {what} is not valid UTF-16LE: {exc}") from exc


def _sdts_parse_offset_group(buf, start, end, index):
    size = end - start
    if size < 4:
        raise RenderEvidenceError(
            f"sdts: group {index} at {start:#x} is shorter than its count word")
    count = _read_u32(buf, start, f"group {index} count", end)
    if count > SDTS_MAX_RECORDS:
        raise RenderEvidenceError(
            f"sdts: group {index} declares {count} records (limit {SDTS_MAX_RECORDS})")
    table_end = 4 + 4 * count
    if table_end > size:
        raise RenderEvidenceError(
            f"sdts: group {index} index table exceeds the group "
            f"({table_end:#x} > {size:#x})")
    starts = []
    for record in range(count):
        relative = _read_u32(buf, start + 4 + 4 * record,
                             f"group {index} record {record} offset", end)
        if relative > size:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} offset {relative:#x} "
                f"exceeds the group size {size:#x}")
        if starts and relative < starts[-1]:
            raise RenderEvidenceError(
                f"sdts: group {index} index not increasing at record {record}")
        starts.append(relative)
    records = []
    for record, relative in enumerate(starts):
        if relative < table_end:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} starts inside the index "
                f"table ({relative:#x} < {table_end:#x})")
        record_start = start + relative
        record_end = start + starts[record + 1] if record + 1 < count else end
        if record_start + 4 > record_end:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} name length truncated")
        name_len = _read_u32(buf, record_start,
                             f"group {index} record {record} name length", record_end)
        if name_len == 0 or name_len > SDTS_MAX_NAME_BYTES or name_len % 2:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} name length {name_len} "
                "out of range")
        if record_start + 4 + name_len + 12 > record_end:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} header overruns its slot")
        name = _sdts_decode_name(
            buf[record_start + 4:record_start + 4 + name_len],
            f"group {index} record {record} name")
        pos = record_start + 4 + name_len
        stored_index = _read_u32(buf, pos, "group record index", record_end)
        flag = _read_u32(buf, pos + 4, "group record flag", record_end)
        parts = _read_u32(buf, pos + 8, "group record parts", record_end)
        if parts > SDTS_MAX_RECORDS:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} declares {parts} parts")
        pos += 12
        if pos + 4 * parts > record_end:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} part lengths truncated")
        part_lengths = []
        for part in range(parts):
            part_lengths.append(
                _read_u32(buf, pos + 4 * part,
                          f"group {index} record {record} part {part} length",
                          record_end))
        payload_offset = pos + 4 * parts
        payload_len = sum(part_lengths)
        if payload_offset + payload_len > record_end:
            raise RenderEvidenceError(
                f"sdts: group {index} record {record} payload {payload_len:#x} "
                f"exceeds its slot {record_end - payload_offset:#x}")
        records.append({
            "name": name,
            "index": stored_index,
            "flag": flag,
            "parts": part_lengths,
            "payload_offset": payload_offset,
            "payload_len": payload_len,
        })
    return records


def _sdts_parse_store_run(buf, start, end):
    pos = start
    stores = []
    while pos < end:
        store_start = pos
        count = _read_u32(buf, pos, "store count", end)
        pos += 4
        if count > SDTS_MAX_RECORDS:
            raise RenderEvidenceError(
                f"sdts: store at {store_start:#x} declares {count} records")
        records = []
        for record in range(count):
            if pos + 4 > end:
                raise RenderEvidenceError(
                    f"sdts: store at {store_start:#x} record {record} truncated")
            name_len = _read_u32(buf, pos, "store record name length", end)
            pos += 4
            if name_len == 0 or name_len > SDTS_MAX_NAME_BYTES or name_len % 2:
                raise RenderEvidenceError(
                    f"sdts: store record {record} of store {store_start:#x} "
                    f"has name length {name_len}")
            if pos + name_len > end:
                raise RenderEvidenceError(
                    f"sdts: store record {record} name truncated")
            name = _sdts_decode_name(
                buf[pos:pos + name_len],
                f"store record {record} name")
            pos += name_len
            if pos + 4 > end:
                raise RenderEvidenceError(
                    f"sdts: store record {record} data length truncated")
            data_len = _read_u32(buf, pos, "store record data length", end)
            pos += 4
            data_offset = pos
            if pos + data_len > end:
                raise RenderEvidenceError(
                    f"sdts: store record {record} data truncated")
            pos += data_len
            magic = bytes(buf[data_offset:data_offset + min(8, data_len)])
            records.append({
                "name": name,
                "data_offset": data_offset,
                "len": data_len,
                "magic": magic.hex(),
            })
        stores.append({"offset": store_start, "end": pos, "records": records})
    if pos != end:
        raise RenderEvidenceError(
            f"sdts: store run ended at {pos:#x}, expected {end:#x}")
    return stores


def sdts_groups(source):
    """Parse an SDTS v1 container (`data.dts`, pure standard library).

    Returns header fields, the 34 offset-indexed bulk groups (0..33, record
    names/counts/payload extents — payloads stay encrypted and are never
    presented as plaintext) and, when the 35th table entry is not an offset
    group, the trailing name-indexed store run as a named boundary. Mirrors
    `crates/crysirror-srpgstudio/src/archive/sdts.rs`.
    """
    buf, handle = _open_buffer(source)
    try:
        header = _sdts_parse_header(buf)
        groups = []
        for index in range(SDTS_GROUP_TABLE_LEN - 1):
            start = header["groups"][index]
            end = header["groups"][index + 1]
            records = _sdts_parse_offset_group(buf, start, end, index)
            groups.append({
                "index": index,
                "start": start,
                "end": end,
                "count": len(records),
                "records": records,
            })
        trailing_start = header["groups"][SDTS_GROUP_TABLE_LEN - 1]
        trailing_end = header["payload_end"]
        store_run = None
        try:
            trailing_records = _sdts_parse_offset_group(
                buf, trailing_start, trailing_end, SDTS_GROUP_TABLE_LEN - 1)
        except RenderEvidenceError as group_error:
            try:
                stores = _sdts_parse_store_run(buf, trailing_start, trailing_end)
            except RenderEvidenceError as store_error:
                raise RenderEvidenceError(
                    "sdts: trailing table entry 34 is neither an offset-indexed "
                    f"group nor a name-indexed store run ({group_error}; {store_error})"
                ) from store_error
            store_run = {
                "start": trailing_start,
                "end": trailing_end,
                "stores": [
                    {
                        "offset": store["offset"],
                        "end": store["end"],
                        "count": len(store["records"]),
                        "first_names": [rec["name"] for rec in store["records"][:3]],
                        "records": [
                            {
                                "name": rec["name"],
                                "len": rec["len"],
                                "magic": rec["magic"],
                            }
                            for rec in store["records"]
                        ],
                    }
                    for store in stores
                ],
                "store_count": len(stores),
                "record_counts": [len(store["records"]) for store in stores],
                "total_records": sum(len(store["records"]) for store in stores),
            }
        else:
            if trailing_records:
                raise RenderEvidenceError(
                    f"sdts: trailing table entry 34 carries "
                    f"{len(trailing_records)} offset-group records with no "
                    "resource classification")
            groups.append({
                "index": SDTS_GROUP_TABLE_LEN - 1,
                "start": trailing_start,
                "end": trailing_end,
                "count": 0,
                "records": [],
            })
        return {
            "header": header,
            "groups": groups,
            "store_run": store_run,
        }
    finally:
        _close_buffer(handle)


def _resource_allowed(kind):
    return list(RESOURCE_ALLOWED_SUBSTITUTIONS.get(kind, ("asset",)))


def _build_resource_inventory(resources):
    inventory = {}
    for kind in RESOURCE_KINDS:
        entries = [entry for entry in resources if entry["kind"] == kind]
        inventory[kind] = {
            "count": len(entries),
            "names": [entry["name"] for entry in entries],
        }
    return inventory


def _unavailable_resources(engine):
    return {
        "engine": engine,
        "status": "unavailable",
        "reason": f"no-derived-resources:{engine}",
        "source": "",
        "inventory_source": "unavailable",
        "inventory": "unavailable",
        "resources": [],
        "key_resources": {},
        "boundaries": [],
        "unassigned_roles": {},
    }


def _srpgstudio_expected_resources(root):
    root = Path(root)
    rts = root / "runtime.rts"
    dts = root / "data.dts"
    if not rts.is_file():
        raise RenderEvidenceError(f"srpgstudio: runtime.rts not found under {root}")
    if not dts.is_file():
        raise RenderEvidenceError(f"srpgstudio: data.dts not found under {root}")
    try:
        rts_bytes = rts.read_bytes()
    except OSError as exc:
        raise RenderEvidenceError(f"srpgstudio: cannot read {rts}: {exc}") from exc
    parsed = srts_records(rts_bytes)
    resources = []
    for set_name, _header_base, slots in SRTS_POOL_SETS:
        kind = SRPG_RUNTIME_POOL_KIND[set_name]
        for slot in range(slots):
            records = srts_slot_records(parsed, set_name, slot)
            for index, record in enumerate(records):
                if not record["parts"]:
                    raise RenderEvidenceError(
                        f"srpgstudio: runtime.rts PoolSet {set_name} slot {slot} "
                        f"record {index} ({record['name']}) has no division")
                name = f"runtime.rts:{set_name}:{slot}:{index}"
                formats = _dedupe([part["kind"] for part in record["parts"]])
                digest = hashlib.sha256()
                total_bytes = 0
                for part in record["parts"]:
                    payload = srts_payload(rts_bytes, part)
                    total_bytes += len(payload)
                    digest.update(payload)
                entry = {
                    "kind": kind,
                    "name": name,
                    "source": (
                        f"runtime.rts PoolSet {set_name} slot {slot} record {index}"),
                    "record_name": record["name"],
                    "format": formats[0] if len(formats) == 1 else "+".join(formats),
                    "required": True,
                    "allowed_substitutions": _resource_allowed(kind),
                    "sha256": digest.hexdigest(),
                    "bytes": total_bytes,
                    "pool_set": set_name,
                    "slot": slot,
                    "record": index,
                    "record_id": record["id"],
                    "parts": len(record["parts"]),
                }
                role = SRPG_RUNTIME_ROLES.get((set_name, slot, index))
                if role:
                    entry["role"] = role
                    if role in ("title-background", "title-menu-cursor"):
                        payload = srts_payload(rts_bytes, record["parts"][0])
                        decoded = decode_image(payload)
                        entry["size"] = decoded["size"]
                        entry["format"] = decoded["kind"]
                resources.append(entry)

    sdts = sdts_groups(dts)
    boundaries = []
    unassigned_roles = {}
    for group in sdts["groups"]:
        group_index = group["index"]
        count = group["count"]
        if group_index in SRPG_IMAGE_GROUPS:
            kind = "image"
        elif group_index in SRPG_AUDIO_GROUPS:
            kind = "audio"
        elif group_index in SRPG_FONT_GROUPS:
            kind = "font"
        else:
            if count:
                raise RenderEvidenceError(
                    f"srpgstudio: data.dts group {group_index} carries {count} "
                    "records with no resource classification")
            continue
        for ordinal, record in enumerate(group["records"]):
            name = f"data.dts:{group_index}:{ordinal}"
            entry = {
                "kind": kind,
                "name": name,
                "source": f"data.dts group {group_index} record {ordinal}",
                "record_name": record["name"],
                "format": f"sdts-{kind}",
                "required": True,
                "allowed_substitutions": _resource_allowed(kind),
                "sha256": None,
                "bytes": record["payload_len"],
                "group": group_index,
                "record": ordinal,
                "record_id": record["index"],
                "record_flag": record["flag"],
                "parts": len(record["parts"]),
                "encrypted": True,
            }
            role = SRPG_DATA_ROLES.get((group_index, ordinal))
            if role:
                entry["role"] = role
            if kind == "audio":
                entry["audio_role"] = "bgm" if group_index == 30 else "se"
            if kind == "font":
                entry["font_name"] = record["name"]
            resources.append(entry)
    store_run = sdts.get("store_run")
    if store_run is not None:
        script_records = 0
        store_image_records = 0
        for store_index, store in enumerate(store_run.get("stores") or []):
            for ordinal, record in enumerate(store.get("records") or []):
                lower = record["name"].lower()
                magic = (record.get("magic") or "").lower()
                if magic.startswith("89504e470d0a1a0a") or lower.endswith(
                        (".png", ".jpg", ".jpeg", ".bmp")):
                    kind = "image"
                    fmt = ("png" if lower.endswith(".png") or magic.startswith("89504e470d0a1a0a")
                           else "jpg" if lower.endswith((".jpg", ".jpeg")) or magic.startswith("ffd8ff")
                           else "bmp")
                    store_image_records += 1
                elif lower.endswith((".ogg", ".mp3", ".wav")) or magic.startswith(("4f676753", "494433", "52494646")):
                    kind = "audio"
                    fmt = "ogg" if lower.endswith(".ogg") or magic.startswith("4f676753") else (
                        "mp3" if lower.endswith(".mp3") or magic.startswith("494433") else "wav")
                elif lower.endswith((".ttf", ".otf", ".ttc")):
                    kind = "font"
                    fmt = "ttf" if lower.endswith((".ttf", ".ttc")) else "otf"
                else:
                    script_records += 1
                    continue
                name = f"data.dts:store{store_index}:{ordinal}"
                resources.append({
                    "kind": kind,
                    "name": name,
                    "source": (
                        f"data.dts store {store_index} record {ordinal} "
                        f"({record['name']})"),
                    "record_name": record["name"],
                    "format": fmt,
                    "required": True,
                    "allowed_substitutions": _resource_allowed(kind),
                    "sha256": None,
                    "bytes": record["len"],
                    "store": store_index,
                    "record": ordinal,
                    "encrypted": False,
                })
        boundaries.append({
            "id": "data.dts:entry34-store-run",
            "detail": (
                "data.dts group table entry 34 points at the trailing name-indexed "
                f"store run (not an offset-indexed group): {store_run['store_count']} "
                f"stores with record counts {store_run['record_counts']}; "
                f"{store_image_records} store image/audio/font records included in the "
                f"resource inventory by signature/extension, {script_records} script "
                "records excluded as engine logic (not render assets)"),
            "store_count": store_run["store_count"],
            "record_counts": store_run["record_counts"],
            "total_records": store_run["total_records"],
            "image_records": store_image_records,
            "script_records": script_records,
        })
    unassigned_roles["audio"] = dict(SRPG_UNASSIGNED_AUDIO_ROLES)

    key_resources = {}
    for entry in resources:
        role = entry.get("role")
        if role:
            key_resources[role] = entry["name"]
        if entry["kind"] == "font":
            key_resources[f"font:{entry.get('font_name') or entry['record_name']}"] = entry["name"]
    if "title-background" not in key_resources:
        raise RenderEvidenceError(
            "srpgstudio: runtime.rts PoolSet A slot 11 record 0 (titleback) "
            "is missing from the derived resource inventory")
    return {
        "engine": "srpgstudio",
        "status": "available",
        "source": f"{rts}+{dts}",
        "inventory_source": "runtime.rts+data.dts",
        "inventory": _build_resource_inventory(resources),
        "resources": resources,
        "key_resources": key_resources,
        "boundaries": boundaries,
        "unassigned_roles": unassigned_roles,
    }


def manifest_resources(manifest_path):
    """Load `resources: [...]` expectations from an expected-assets manifest.

    Accepted shapes mirror `expectations_from_manifest`:
    `{"engines": {"<engine>": {"resources": [...]}}}` or
    `{"<engine>": {"resources": [...]}}`. Each resource is an object with
    `kind` (image/audio/video/font/text), `name`, optional `format`,
    `required`, and `substitutions`/`allowed_substitutions`.
    """
    manifest = Path(manifest_path)
    if not manifest.is_file():
        raise RenderEvidenceError(f"expected-assets manifest missing: {manifest}")
    try:
        document = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RenderEvidenceError(
            f"expected-assets manifest unreadable: {manifest}: {exc}") from exc
    if not isinstance(document, dict):
        raise RenderEvidenceError(
            f"expected-assets manifest is not an object: {manifest}")
    engines = document.get("engines", document)
    if not isinstance(engines, dict):
        raise RenderEvidenceError(
            f"expected-assets engines is not an object: {manifest}")
    result = {}
    for engine, entry in engines.items():
        if not isinstance(entry, dict):
            continue
        specs = entry.get("resources")
        if specs is None:
            continue
        if not isinstance(specs, list):
            raise RenderEvidenceError(
                f"expected-assets resources for {engine} is not a list")
        result[engine] = specs
    return result


def _resources_from_manifest(engine, specs, manifest_path):
    resources = []
    seen = set()
    for index, spec in enumerate(specs):
        if not isinstance(spec, dict):
            raise RenderEvidenceError(
                f"expected-assets resources[{index}] for {engine} is not an object")
        kind = spec.get("kind")
        name = spec.get("name")
        if kind not in RESOURCE_KINDS:
            raise RenderEvidenceError(
                f"expected-assets resources[{index}] for {engine} has unknown "
                f"kind {kind!r}")
        if not isinstance(name, str) or not name.strip():
            raise RenderEvidenceError(
                f"expected-assets resources[{index}] for {engine} has no name")
        name = name.strip()
        if (kind, name) in seen:
            raise RenderEvidenceError(
                f"expected-assets resources for {engine} repeats {kind}:{name}")
        seen.add((kind, name))
        allowed = spec.get("substitutions")
        if allowed is None:
            allowed = spec.get("allowed_substitutions")
        if allowed is None:
            allowed = _resource_allowed(kind)
        if isinstance(allowed, str):
            allowed = [allowed]
        if not isinstance(allowed, (list, tuple)):
            raise RenderEvidenceError(
                f"expected-assets resources[{index}] for {engine} substitutions "
                "must be a list")
        allowed = [str(item) for item in allowed]
        for item in allowed:
            if item not in SUBSTITUTION_TYPES:
                raise RenderEvidenceError(
                    f"expected-assets resources[{index}] for {engine} declares "
                    f"unknown substitution {item!r}")
        entry = {
            "kind": kind,
            "name": name,
            "source": f"{manifest_path} resources[{index}]",
            "record_name": str(spec.get("record_name") or name),
            "format": str(spec.get("format") or ""),
            "required": bool(spec.get("required", True)),
            "allowed_substitutions": allowed,
            "sha256": spec.get("sha256"),
            "bytes": spec.get("bytes"),
        }
        if spec.get("role"):
            entry["role"] = str(spec["role"])
        resources.append(entry)
    return resources


def derive_expected_resources(engine, game_dir=None, manifest_path=None):
    """Derive the exact expected resource inventory for one engine.

    SRPG Studio is hard-derived from `runtime.rts` (PoolSet A/C pictures,
    PoolSet B audio) and `data.dts` (bulk groups 0..29 images, group 30 BGM,
    group 31 SE, group 32 fonts). Counts and identifier sets come from the
    data parse, never from literal constants. Other engines may declare
    `resources` in the `PC2A_EXPECTED_ASSETS` manifest; when no inventory can
    be derived the result is `status="unavailable"`, `inventory="unavailable"`
    with named reason `no-derived-resources:<engine>` (never invented names).
    """
    manifest_path = manifest_path or os.environ.get("PC2A_EXPECTED_ASSETS")
    manifest_specs = {}
    if manifest_path:
        manifest_specs = manifest_resources(manifest_path)
    if (engine in RGSS_ENGINES or engine in WEBVIEW_DERIVED_ENGINES) and game_dir is None:
        raise RenderEvidenceError(f"{engine} expected resources require game_dir")
    if engine == "godot":
        if game_dir is None:
            raise RenderEvidenceError(
                "godot expected resources require game_dir (project.godot or .pck)")
        result = _godot_expected_resources(game_dir)
        extra = manifest_specs.get(engine)
        if extra:
            known = {(entry["kind"], entry["name"]) for entry in result["resources"]}
            for entry in _resources_from_manifest(engine, extra, manifest_path):
                if (entry["kind"], entry["name"]) in known:
                    raise RenderEvidenceError(
                        f"expected-assets resources for {engine} repeats "
                        f"{entry['kind']}:{entry['name']}")
                result["resources"].append(entry)
            result["inventory"] = _build_resource_inventory(result["resources"])
        return result
    if engine == "srpgstudio":
        if game_dir is None:
            raise RenderEvidenceError(
                "srpgstudio expected resources require game_dir (runtime.rts + data.dts)")
        result = _srpgstudio_expected_resources(game_dir)
        extra = manifest_specs.get(engine)
        if extra:
            known = {(entry["kind"], entry["name"]) for entry in result["resources"]}
            for entry in _resources_from_manifest(engine, extra, manifest_path):
                if (entry["kind"], entry["name"]) in known:
                    raise RenderEvidenceError(
                        f"expected-assets resources for {engine} repeats "
                        f"{entry['kind']}:{entry['name']}")
                result["resources"].append(entry)
            result["inventory"] = _build_resource_inventory(result["resources"])
        return result
    if engine in _CARRYOVER_RESOURCE_DERIVERS and game_dir is not None:
        result = _CARRYOVER_RESOURCE_DERIVERS[engine](game_dir)
        extra = manifest_specs.get(engine)
        if extra:
            known = {(entry["kind"], entry["name"]) for entry in result["resources"]}
            for entry in _resources_from_manifest(engine, extra, manifest_path):
                if (entry["kind"], entry["name"]) in known:
                    raise RenderEvidenceError(
                        f"expected-assets resources for {engine} repeats "
                        f"{entry['kind']}:{entry['name']}")
                result["resources"].append(entry)
            result["inventory"] = _build_resource_inventory(result["resources"])
        return result
    specs = manifest_specs.get(engine)
    if specs:
        resources = _resources_from_manifest(engine, specs, manifest_path)
        return {
            "engine": engine,
            "status": "available",
            "source": str(manifest_path),
            "inventory_source": "manifest",
            "inventory": _build_resource_inventory(resources),
            "resources": resources,
            "key_resources": {},
            "boundaries": [],
            "unassigned_roles": {},
        }
    return _unavailable_resources(engine)


def _expected_resource_list(expected_doc):
    if expected_doc is None:
        return None
    if isinstance(expected_doc, dict):
        if (expected_doc.get("inventory") == "unavailable"
                or expected_doc.get("status") == "unavailable"):
            return None
        if "resources" in expected_doc:
            return [dict(entry) for entry in expected_doc["resources"]]
        resources = []
        for kind, value in expected_doc.items():
            if kind not in RESOURCE_KINDS:
                continue
            items = []
            if isinstance(value, dict):
                items = value.get("names") or value.get("resources") or []
            elif isinstance(value, (list, tuple)):
                items = value
            for item in items:
                if isinstance(item, str):
                    resources.append({"kind": kind, "name": item})
                elif isinstance(item, dict):
                    entry = dict(item)
                    entry.setdefault("kind", kind)
                    resources.append(entry)
        return resources
    return [dict(entry) for entry in expected_doc]


def _normalize_observed_resources(observed):
    if isinstance(observed, dict):
        items = []
        for kind, value in observed.items():
            if kind not in RESOURCE_KINDS:
                continue
            entries = []
            if isinstance(value, dict):
                entries = value.get("names") or value.get("resources") or []
            elif isinstance(value, (list, tuple)):
                entries = value
            for item in entries:
                if isinstance(item, str):
                    items.append({"kind": kind, "name": item})
                elif isinstance(item, dict):
                    entry = dict(item)
                    entry.setdefault("kind", kind)
                    items.append(entry)
        return items
    return [dict(entry) for entry in observed]


def _normalize_substitutions(substitutions):
    items = []
    if substitutions is None:
        return items
    values = substitutions.values() if isinstance(substitutions, dict) else substitutions
    for item in values:
        if not isinstance(item, dict):
            continue
        entry = dict(item)
        if "type" not in entry and entry.get("substitution"):
            parsed = _parse_resource_substitution(entry["substitution"])
            if parsed:
                entry["type"] = parsed["type"]
                entry.setdefault("from", parsed["from"])
                entry.setdefault("to", parsed["to"])
        items.append(entry)
    return items


def _observed_anomaly(obs):
    """Named anomaly reason for one observation/substitution, or empty string."""
    if not isinstance(obs, dict):
        return ""
    why = str(obs.get("anomaly") or "").strip()
    if why:
        return why
    checks = obs.get("checks")
    if isinstance(checks, dict):
        if checks.get("missing_glyphs") not in (None, 0, "0"):
            return f"missing_glyphs={checks['missing_glyphs']}"
        if checks.get("silent") is True or checks.get("non_silent") is False:
            return "silent"
        if checks.get("open_error"):
            return f"open-error:{checks['open_error']}"
        if checks.get("decoded") is False:
            return "decode-failed"
        if checks.get("decode_error"):
            return f"decode-failed:{checks['decode_error']}"
        if checks.get("visible") is False or checks.get("black") is True:
            return "black-frame"
        if checks.get("match_passed") is False:
            return "match-failed"
        if checks.get("video_decoded") is False or checks.get("video_black") is True:
            return "video-undecodable"
    detail = str(obs.get("detail") or "")
    m = re.search(r"missing_glyphs=(\d+)", detail)
    if m and int(m.group(1)) > 0:
        return f"missing_glyphs={m.group(1)}"
    m = re.search(r"anomaly=([^;\t]+)", detail)
    if m:
        return m.group(1).strip()
    m = re.search(r"non_silent=(true|false)", detail)
    if m and m.group(1) == "false":
        return "silent"
    for token in ("decode-failed", "video-undecodable", "black-frame",
                  "match-failed", "missing-glyph", "open-error"):
        if token in detail:
            return token
    if re.search(r"(?<![a-z_-])silent(?![a-z_-])", detail):
        return "silent"
    verdict = obs.get("verdict")
    if verdict and verdict != "passed":
        return f"verdict={verdict}"
    return ""


def verify_resource_set(expected_resources, observed_resources, substitutions=()):
    """Compare an exact expected resource set with the observed set.

    Returns named blockers:
    - missing expected item: `resource-missing:<kind>:<name>`;
    - extra observed item: `resource-unexpected:<kind>:<name>`;
    - format/asset substitution not registered or not allowed:
      `resource-substitution-unregistered:<kind>:<name>[:why]`;
    - substitution check anomaly (silent / missing_glyphs / decode / black):
      `resource-substitution-anomaly:<kind>:<name>:<why>`;
    - non-substituted observed check failure:
      `resource-verdict-failed:<kind>:<name>:<why>`.
    `expected_resources` accepts a `derive_expected_resources` dict, a list of
    resource specs, or a `{kind: [names]}` mapping; `observed_resources` a list
    or mapping of `{kind, name, format, verdict, checks, anomaly, detail}`.
    """
    expected_list = _expected_resource_list(expected_resources)
    if expected_list is None:
        expected_list = []
    observed_list = _normalize_observed_resources(observed_resources)
    blockers = []
    expected_map = {}
    for spec in expected_list:
        kind = spec.get("kind")
        name = spec.get("name")
        if kind not in RESOURCE_KINDS or not name:
            blockers.append(f"malformed-resource-expectation:{kind}:{name}")
            continue
        key = (kind, str(name))
        if key in expected_map:
            blockers.append(f"resource-inventory-mismatch:{kind}:{name}:duplicate-expected")
        expected_map[key] = spec
    observed_map = {}
    for obs in observed_list:
        kind = obs.get("kind")
        name = obs.get("name")
        if kind not in RESOURCE_KINDS or not name:
            blockers.append(f"malformed-resource-observation:{kind}:{name}")
            continue
        key = (kind, str(name))
        if key in observed_map:
            blockers.append(f"resource-inventory-mismatch:{kind}:{name}:duplicate-observed")
            continue
        observed_map[key] = obs
    sub_by_key = {}
    for item in _normalize_substitutions(substitutions):
        kind = item.get("kind")
        name = item.get("name")
        if kind not in RESOURCE_KINDS or not name:
            blockers.append(f"malformed-resource-substitution:{kind}:{name}")
            continue
        key = (kind, str(name))
        if key in sub_by_key:
            blockers.append(
                f"resource-inventory-mismatch:{kind}:{name}:duplicate-substitution")
        sub_by_key[key] = item
    consumed_observed = set()
    for key in sorted(expected_map):
        kind, name = key
        spec = expected_map[key]
        sub = sub_by_key.get(key)
        exp_fmt = str(spec.get("format") or "")
        if sub is not None:
            sub_type = str(sub.get("type") or "")
            allowed = spec.get("allowed_substitutions")
            if allowed is None:
                allowed = _resource_allowed(kind)
            allowed = tuple(str(item) for item in allowed)
            if sub_type not in SUBSTITUTION_TYPES:
                blockers.append(
                    f"resource-substitution-unregistered:{kind}:{name}:"
                    f"type={sub_type or 'missing'}")
            elif sub_type not in allowed:
                blockers.append(
                    f"resource-substitution-unregistered:{kind}:{name}:"
                    f"type={sub_type}-not-allowed")
            if sub.get("registered") is False:
                blockers.append(
                    f"resource-substitution-unregistered:{kind}:{name}:registered=false")
            if sub_type == "format":
                declared_from = str(sub.get("from") or "")
                if declared_from and exp_fmt and declared_from != exp_fmt:
                    blockers.append(
                        f"resource-substitution-unregistered:{kind}:{name}:"
                        f"from={declared_from}!=expected={exp_fmt}")
            observed_name = str(sub.get("observed_name") or name)
            observed_key = (kind, observed_name)
            observed = observed_map.get(observed_key)
            if observed is None:
                blockers.append(f"resource-missing:{kind}:{name}")
                continue
            consumed_observed.add(observed_key)
            why = str(sub.get("anomaly") or "").strip() or _observed_anomaly(observed)
            if why:
                blockers.append(f"resource-substitution-anomaly:{kind}:{name}:{why}")
            continue
        observed = observed_map.get(key)
        if observed is None:
            blockers.append(f"resource-missing:{kind}:{name}")
            continue
        consumed_observed.add(key)
        obs_fmt = str(observed.get("format") or "")
        if exp_fmt and obs_fmt and exp_fmt != obs_fmt:
            blockers.append(
                f"resource-substitution-unregistered:{kind}:{name}:"
                f"format={exp_fmt}->{obs_fmt}")
        why = _observed_anomaly(observed)
        if why:
            blockers.append(f"resource-verdict-failed:{kind}:{name}:{why}")
    for key in sorted(sub_by_key):
        if key not in expected_map:
            kind, name = key
            blockers.append(
                f"resource-substitution-unregistered:{kind}:{name}:unknown-expected")
    for key in sorted(observed_map):
        if key not in consumed_observed:
            kind, name = key
            blockers.append(f"resource-unexpected:{kind}:{name}")
    return _dedupe(blockers)


def _parse_resource_substitution(text):
    text = str(text or "").strip()
    if text in ("", "-", "none"):
        return None
    if ":" not in text:
        raise RenderEvidenceError(f"substitution {text!r} has no type prefix")
    kind, rest = text.split(":", 1)
    if kind not in SUBSTITUTION_TYPES:
        raise RenderEvidenceError(f"substitution {text!r} has unknown type {kind!r}")
    if "->" not in rest:
        raise RenderEvidenceError(f"substitution {text!r} is missing '->'")
    source, target = rest.split("->", 1)
    source = source.strip()
    target = target.strip()
    if not source or not target:
        raise RenderEvidenceError(f"substitution {text!r} has an empty side")
    return {"type": kind, "from": source, "to": target}


def _resource_cell(value):
    text = str(value if value is not None else "")
    text = text.replace("\t", " ").replace("\r", " ").replace("\n", " ").strip()
    return text


def write_resources_manifest(path, rows, engine=None, artifact_sha=None,
                             inventory_source="unavailable"):
    """Write `delivery-resources-<engine>.tsv` atomically.

    Columns: `engine state kind name expected observed substitution verdict
    detail`, meta `# engine=` / `# artifact_sha=` / `# inventory_source=`.
    Rows with verdict `failed` are kept on disk as evidence (never dropped);
    the file is written to a sibling temporary path and swapped atomically so a
    failure cannot leave half a manifest.
    """
    rows = [dict(row) for row in rows]
    if not rows:
        raise RenderEvidenceError(
            "write_resources_manifest: refusing to write empty manifest")
    row_engines = {str(row.get("engine")) for row in rows if row.get("engine")}
    if engine is None:
        if len(row_engines) != 1:
            raise RenderEvidenceError(
                "write_resources_manifest: engine missing and rows disagree")
        engine = next(iter(row_engines))
    engine = str(engine)
    row_shas = {str(row.get("artifact_sha")).lower()
                for row in rows if row.get("artifact_sha")}
    if artifact_sha is None and len(row_shas) == 1:
        artifact_sha = next(iter(row_shas))
    artifact_sha = str(artifact_sha or "").lower()
    if not SHA256_RE.match(artifact_sha):
        raise RenderEvidenceError(
            "write_resources_manifest: artifact_sha must be a 64-hex SHA-256")
    inventory_source = str(inventory_source or "unavailable").strip()
    if inventory_source not in ("derived", "manifest", "unavailable"):
        raise RenderEvidenceError(
            f"write_resources_manifest: unknown inventory_source {inventory_source!r}")
    lines = [
        f"# engine={engine}",
        f"# artifact_sha={artifact_sha}",
        f"# inventory_source={inventory_source}",
        "\t".join(RESOURCE_COLUMNS),
    ]
    for index, row in enumerate(rows, 1):
        row_engine = str(row.get("engine") or engine)
        if row_engine != engine:
            raise RenderEvidenceError(
                f"write_resources_manifest: row {index} engine {row_engine!r} != {engine!r}")
        state = str(row.get("state") or "").strip()
        if state not in ("category", "resource"):
            raise RenderEvidenceError(
                f"write_resources_manifest: row {index} state {state!r} invalid")
        kind = str(row.get("kind") or "").strip()
        if kind not in RESOURCE_KINDS:
            raise RenderEvidenceError(
                f"write_resources_manifest: row {index} kind {kind!r} invalid")
        name = str(row.get("name") or "").strip()
        if not name:
            raise RenderEvidenceError(
                f"write_resources_manifest: row {index} missing name")
        expected_text = _resource_cell(row.get("expected"))
        observed_text = _resource_cell(row.get("observed"))
        if not expected_text or not observed_text:
            raise RenderEvidenceError(
                f"write_resources_manifest: row {index} missing expected/observed")
        substitution = str(row.get("substitution") or "none").strip() or "none"
        if state == "category":
            if substitution not in ("-", "none") and not substitution.isdigit():
                raise RenderEvidenceError(
                    f"write_resources_manifest: row {index} category substitution "
                    f"{substitution!r} must be a count")
        elif substitution not in ("none", "-"):
            _parse_resource_substitution(substitution)
        verdict = str(row.get("verdict") or "failed").strip()
        if verdict not in ("passed", "failed"):
            raise RenderEvidenceError(
                f"write_resources_manifest: row {index} verdict {verdict!r} invalid")
        detail = _resource_cell(row.get("detail"))
        lines.append("\t".join((
            row_engine, state, kind, name, expected_text, observed_text,
            substitution, verdict, detail)))
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.tmp-{os.getpid()}")
    try:
        temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def verify_resource_manifest(path, engine, artifact_sha=None, game_dir=None,
                             expected_resources=None):
    """Validate `delivery-resources-<engine>.tsv` and return blockers.

    Checks: file exists; header columns; meta `# engine=`, 64-hex
    `# artifact_sha=` (matching `artifact_sha` when given) and
    `# inventory_source=`; category rows for `image/audio/video/font` exist
    and are `passed`; category counts match derived counts (when the expected
    inventory is supplied or derivable from `game_dir`) and match the resource
    rows; the observed resource set equals the derived/manifest expected set
    (missing and extra both blocked); format/asset substitutions are registered
    and allowed, and carry no anomaly (decode/black/silent/missing glyphs/
    video); failed rows are blocked by name.
    """
    manifest = Path(path)
    if not manifest.is_file():
        return [f"missing-resource-evidence:{engine}"]
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"missing-resource-evidence:{engine}:{exc}"]
    meta, header, raw_rows = _parse_frames_manifest(text)
    blockers = []
    if header != list(RESOURCE_COLUMNS):
        blockers.append(f"malformed-resource-evidence:{engine}:header")
    if not raw_rows:
        blockers.append(f"resource-evidence-empty:{engine}")
    meta_engine = meta.get("engine")
    if meta_engine != engine:
        blockers.append(
            f"resource-evidence-engine-mismatch:{engine}:{meta_engine or 'missing'}")
    meta_sha = (meta.get("artifact_sha") or "").lower()
    if not SHA256_RE.match(meta_sha):
        blockers.append(f"resource-evidence-missing-sha:{engine}")
    elif artifact_sha is not None and meta_sha != str(artifact_sha).lower():
        blockers.append(
            f"resource-sha-mismatch:{engine}:{meta_sha}!={str(artifact_sha).lower()}")
    meta_source = (meta.get("inventory_source") or "").strip() or "unavailable"
    if meta_source not in ("derived", "manifest", "unavailable"):
        blockers.append(f"malformed-resource-evidence:{engine}:inventory_source")
    if (engine == "srpgstudio" or engine == "godot" or engine in RGSS_ENGINES
            or engine in WEBVIEW_DERIVED_ENGINES
            or (engine in CARRYOVER_ENGINES + HARD_DERIVED_ENGINES
                and game_dir is not None)) and meta_source != "derived":
        blockers.append(
            f"resource-inventory-mismatch:{engine}:"
            f"inventory_source={meta_source}(expected-derived)")

    categories = {}
    resource_rows = []
    for index, cols in enumerate(raw_rows, 1):
        if len(cols) != len(RESOURCE_COLUMNS):
            blockers.append(f"malformed-resource-evidence:{engine}:row{index}")
            continue
        (row_engine, state, kind, name, expected_col, observed_col,
         substitution, verdict, detail) = (col.strip() for col in cols)
        if row_engine != engine:
            blockers.append(
                f"resource-evidence-engine-mismatch:{engine}:row{index}:{row_engine}")
            continue
        if kind not in RESOURCE_KINDS:
            blockers.append(
                f"malformed-resource-evidence:{engine}:row{index}:kind={kind}")
            continue
        if state == "category":
            if kind in categories:
                blockers.append(
                    f"resource-inventory-mismatch:{engine}:{kind}:category-duplicate")
                continue
            try:
                expected_count = None if expected_col in ("-", "") else int(expected_col)
                observed_count = int(observed_col)
                substitution_count = (0 if substitution in ("", "-", "none")
                                      else int(substitution))
            except ValueError:
                blockers.append(
                    f"malformed-resource-evidence:{engine}:{kind}:category-count")
                continue
            ver = verdict or "missing"
            if ver != "passed":
                blockers.append(
                    f"resource-inventory-mismatch:{engine}:{kind}:category-verdict={ver}")
            why = _observed_anomaly({"detail": detail})
            if why:
                blockers.append(f"resource-anomaly:{kind}:category:{why}")
            categories[kind] = {
                "expected": expected_count,
                "observed": observed_count,
                "substitutions": substitution_count,
                "verdict": ver,
                "detail": detail,
            }
            continue
        if state != "resource":
            blockers.append(
                f"malformed-resource-evidence:{engine}:row{index}:state={state}")
            continue
        if not name:
            blockers.append(
                f"malformed-resource-evidence:{engine}:row{index}:name")
            continue
        if verdict not in ("passed", "failed"):
            blockers.append(
                f"malformed-resource-evidence:{engine}:{kind}:{name}:verdict={verdict}")
            continue
        try:
            parsed_sub = _parse_resource_substitution(substitution)
        except RenderEvidenceError as exc:
            blockers.append(
                f"malformed-resource-evidence:{engine}:{kind}:{name}:substitution")
            parsed_sub = None
            if substitution not in ("", "-", "none"):
                continue
        resource_rows.append({
            "kind": kind,
            "name": name,
            "expected": expected_col,
            "observed": observed_col,
            "substitution": substitution or "none",
            "parsed_substitution": parsed_sub,
            "verdict": verdict,
            "detail": detail,
        })

    expected_doc = expected_resources
    expected_list = _expected_resource_list(expected_doc)
    if expected_doc is None and game_dir is not None and engine in DERIVED_RESOURCE_ENGINES:
        try:
            expected_doc = derive_expected_resources(engine, game_dir)
            expected_list = _expected_resource_list(expected_doc)
        except RenderEvidenceError as exc:
            blockers.append(
                f"resource-inventory-mismatch:{engine}:derive:{exc}")
            expected_doc = None
            expected_list = None

    required_kinds = list(REQUIRED_RESOURCE_KINDS)
    if isinstance(expected_doc, dict) and isinstance(expected_doc.get("inventory"), dict):
        for kind, info in expected_doc["inventory"].items():
            count = info.get("count", 0) if isinstance(info, dict) else 0
            if count and kind in RESOURCE_KINDS and kind not in required_kinds:
                required_kinds.append(kind)
    for kind in required_kinds:
        if kind not in categories:
            blockers.append(
                f"resource-inventory-mismatch:{engine}:{kind}:category-missing")

    rows_by_kind = {kind: [] for kind in RESOURCE_KINDS}
    for row in resource_rows:
        rows_by_kind[row["kind"]].append(row)
    derived_counts = None
    if expected_list is not None:
        derived_counts = {
            kind: sum(1 for spec in expected_list if spec.get("kind") == kind)
            for kind in RESOURCE_KINDS
        }
    for kind, category in categories.items():
        rows = rows_by_kind.get(kind, [])
        if category["observed"] != len(rows):
            blockers.append(
                f"resource-inventory-mismatch:{engine}:{kind}:"
                f"observed={category['observed']}!=rows={len(rows)}")
        if derived_counts is not None:
            derived_count = derived_counts.get(kind, 0)
            if category["expected"] != derived_count:
                blockers.append(
                    f"resource-inventory-mismatch:{engine}:{kind}:"
                    f"expected={category['expected']}!=derived={derived_count}")
        elif meta_source == "unavailable":
            if (category["expected"] is not None
                    and category["expected"] != category["observed"]):
                blockers.append(
                    f"resource-inventory-mismatch:{engine}:{kind}:"
                    f"expected={category['expected']}!=observed={category['observed']}")
        else:
            if (category["expected"] is None
                    or category["expected"] != category["observed"]):
                blockers.append(
                    f"resource-inventory-mismatch:{engine}:{kind}:"
                    f"expected={category['expected']}!=observed={category['observed']}")
        actual_substitutions = sum(
            1 for row in rows if row["substitution"] not in ("none", "-"))
        if category["substitutions"] != actual_substitutions:
            blockers.append(
                f"resource-inventory-mismatch:{engine}:{kind}:"
                f"substitutions={category['substitutions']}!=rows={actual_substitutions}")

    observed_entries = []
    substitution_entries = []
    for row in resource_rows:
        parsed = row["parsed_substitution"]
        base = {
            "kind": row["kind"],
            "verdict": row["verdict"],
            "detail": row["detail"],
        }
        if parsed is None:
            observed_entries.append({
                **base,
                "name": row["name"],
                "format": row["observed"] or row["expected"],
            })
            continue
        if parsed["type"] == "format":
            observed_entries.append({
                **base,
                "name": row["name"],
                "format": row["observed"] or parsed["to"],
            })
            substitution_entries.append({
                "kind": row["kind"],
                "name": row["name"],
                "type": "format",
                "from": parsed["from"],
                "to": parsed["to"],
                "observed_name": row["name"],
                "observed_format": row["observed"] or parsed["to"],
                "registered": True,
            })
        else:
            observed_name = row["observed"] or parsed["to"]
            observed_entries.append({
                **base,
                "name": observed_name,
                "format": "",
            })
            substitution_entries.append({
                "kind": row["kind"],
                "name": row["name"],
                "type": "asset",
                "from": parsed["from"],
                "to": parsed["to"],
                "observed_name": observed_name,
                "registered": True,
            })

    if expected_list is not None:
        blockers.extend(verify_resource_set(
            expected_doc, observed_entries, substitution_entries))
    else:
        for row in resource_rows:
            parsed = row["parsed_substitution"]
            if (meta_source != "unavailable"
                    and parsed is None and row["expected"] not in ("-", "")
                    and row["observed"] not in ("-", "")
                    and row["expected"] != row["observed"]):
                blockers.append(
                    f"resource-substitution-unregistered:{row['kind']}:{row['name']}:"
                    f"{row['expected']}->{row['observed']}")
            if parsed is not None:
                allowed = RESOURCE_ALLOWED_SUBSTITUTIONS.get(row["kind"], ("asset",))
                if parsed["type"] not in allowed:
                    blockers.append(
                        f"resource-substitution-unregistered:{row['kind']}:"
                        f"{row['name']}:type={parsed['type']}-not-allowed")
            why = _observed_anomaly({
                "verdict": row["verdict"],
                "detail": row["detail"],
            })
            if why:
                if parsed is not None:
                    blockers.append(
                        f"resource-substitution-anomaly:{row['kind']}:{row['name']}:{why}")
                else:
                    blockers.append(
                        f"resource-verdict-failed:{row['kind']}:{row['name']}:{why}")
    return _dedupe(blockers)


def evaluate_resource_evidence_bound(runtime_manifest_path, engine,
                                     evidence_dir=None, game_dir=None,
                                     expected_resources=None):
    """Gate: bind `delivery-resources-<engine>.tsv` to the runtime-evidence sha."""
    manifest = Path(runtime_manifest_path)
    resources_dir = Path(evidence_dir) if evidence_dir is not None else manifest.parent
    resources_path = resources_dir / f"delivery-resources-{engine}.tsv"
    row = _runtime_evidence_row(manifest, engine)
    artifact_sha = None
    if row is not None and len(row) >= 3:
        candidate = row[2].strip().lower()
        if SHA256_RE.match(candidate):
            artifact_sha = candidate
    if artifact_sha is None:
        blockers = []
        if not manifest.is_file():
            blockers.append(f"missing-runtime-evidence:{engine}")
        else:
            blockers.append(f"engine-not-bound:{engine}")
        if not resources_path.is_file():
            blockers.append(f"missing-resource-evidence:{engine}")
        return blockers
    return verify_resource_manifest(
        resources_path, engine, artifact_sha=artifact_sha, game_dir=game_dir,
        expected_resources=expected_resources)


def evaluate_resources_manifest(manifest_path=None, engine=None, artifact_sha=None,
                                evidence_dir=None, game_dir=None,
                                expected_resources=None):
    """Resolve `delivery-resources-<engine>.tsv` and verify it."""
    if manifest_path is None:
        if evidence_dir is None or engine is None:
            raise RenderEvidenceError(
                "evaluate_resources_manifest: manifest_path or evidence_dir+engine required")
        manifest_path = Path(evidence_dir) / f"delivery-resources-{engine}.tsv"
    if engine is None:
        manifest = Path(manifest_path)
        if manifest.is_file():
            meta, _header, _rows = _parse_frames_manifest(
                manifest.read_text(encoding="utf-8"))
            engine = meta.get("engine") or "unknown"
        else:
            engine = "unknown"
    return verify_resource_manifest(
        manifest_path, engine, artifact_sha=artifact_sha, game_dir=game_dir,
        expected_resources=expected_resources)


def _category_resource_row(engine, kind, expected_count, observed_count,
                           substitution_count, verdict, detail):
    return {
        "engine": engine,
        "state": "category",
        "kind": kind,
        "name": "-",
        "expected": "-" if expected_count is None else str(expected_count),
        "observed": str(observed_count),
        "substitution": str(substitution_count),
        "verdict": verdict,
        "detail": detail,
    }


def _resource_row(engine, kind, name, expected, observed, substitution,
                  verdict, detail):
    return {
        "engine": engine,
        "state": "resource",
        "kind": kind,
        "name": name,
        "expected": expected,
        "observed": observed,
        "substitution": substitution,
        "verdict": verdict,
        "detail": detail,
    }


def _audio_observation_summary(audio):
    if not isinstance(audio, dict):
        return False, "anomaly=audio-probe-missing", ""
    records = audio.get("records") or []
    errors = audio.get("errors")
    if errors is None:
        errors = []
        if not records or not any(rec.get("non_silent") and not rec.get("open_error")
                                  for rec in records):
            errors = ["audio-plane:all-silent-or-open-error"]
        for rec in records:
            if rec.get("open_error"):
                errors.append(f"audio-plane:open-error:{rec['open_error']}")
    non_silent = any(bool(rec.get("non_silent")) for rec in records
                     if isinstance(rec, dict))
    open_errors = [rec.get("open_error") for rec in records
                   if isinstance(rec, dict) and rec.get("open_error")]
    detail = (f"audio_probe=records:{len(records)};"
              f"non_silent={'true' if non_silent else 'false'};"
              f"open_errors={len(open_errors)}")
    if errors or not records or not non_silent:
        reason = "|".join(str(err) for err in errors) or "audio-probe-failed"
        return False, detail + f";anomaly={reason}", reason
    return True, detail, ""


def _font_observation_summary(translations):
    observed_counts = []
    failed_steps = []
    for item in translations or []:
        if not isinstance(item, dict):
            continue
        counts = item.get("counts")
        if isinstance(counts, dict):
            observed_counts.append(counts)
        if item.get("state") == "failed":
            failed_steps.append(item.get("step") or "translation")
    if not observed_counts:
        return (False,
                "gap=no-translation-observations;missing_glyphs=unobserved;"
                "anomaly=missing-glyphs-unobserved", "")
    max_missing = max(int(counts.get("missing_glyphs", 0) or 0)
                      for counts in observed_counts)
    if max_missing > 0:
        return (False,
                f"missing_glyphs={max_missing};anomaly=missing_glyphs={max_missing}",
                f"missing_glyphs={max_missing}")
    if failed_steps:
        return (False,
                "missing_glyphs=0;anomaly=translation-face-failed",
                "translation-face-failed")
    return (True,
            f"missing_glyphs=0;observations={len(observed_counts)};glyphs=visible",
            "")


def build_resource_manifest_rows(engine, expected_resources, observations=None):
    """Build `delivery-resources-<engine>.tsv` rows from the run observations.

    `observations` carries actual run results: `frames` (frame_rows with step
    verdicts/scores), `audio` (`records` from `audio_probe_records` + errors),
    `translation` (per-step `state`/`counts`), `video` and `substitutions`.
    With a derived/manifest inventory every expected resource gets one row;
    title/audio/font/video observations attach to the corresponding rows and
    the category row. Without a derivable inventory only observed base rows
    are written (image visibility frames, audio non-silent probe, font
    missing_glyphs; video empty set row; never invented resource names).
    Returns `(rows, inventory_source)`.
    """
    observations = observations or {}
    expected_doc = expected_resources or {}
    resources = _expected_resource_list(expected_doc) or []
    inventory_source = "unavailable"
    if isinstance(expected_doc, dict):
        source = expected_doc.get("inventory_source")
        if isinstance(expected_doc.get("inventory"), dict):
            inventory_source = str(source or "derived")
            if expected_doc.get("status") == "available" and source in (
                    "runtime.rts+data.dts", "manifest"):
                inventory_source = "derived" if source == "runtime.rts+data.dts" else "manifest"
        if expected_doc.get("status") == "unavailable":
            inventory_source = "unavailable"
    if resources and inventory_source == "unavailable":
        inventory_source = "derived"
    frames = list(observations.get("frames") or [])
    title_row = next((row for row in frames if str(row.get("step")) == "title"), None)
    audio = observations.get("audio")
    translations = list(observations.get("translation") or [])
    video_observations = list(observations.get("video") or [])
    extra_substitutions = {
        (item.get("kind"), item.get("name")): item
        for item in (observations.get("substitutions") or [])
        if isinstance(item, dict)
    }

    if resources:
        rows_by_key = {}
        order = []
        for spec in resources:
            kind = spec["kind"]
            name = str(spec["name"])
            fmt = str(spec.get("format") or "") or "resource"
            detail = f"source={spec.get('source', '')}"
            if spec.get("record_name"):
                detail += f";record={spec.get('record_name')}"
            detail += ";presence=derived"
            row = _resource_row(engine, kind, name, fmt, fmt, "none", "passed", detail)
            rows_by_key[(kind, name)] = row
            order.append((kind, name))
        roles = {}
        for spec in resources:
            role = spec.get("role")
            if role:
                roles[str(role)] = str(spec["name"])
        title_name = roles.get("title-background")
        if title_row is not None and title_name:
            row = rows_by_key.get(("image", title_name))
            if row is not None:
                row["detail"] += (
                    f";frame=title;match={title_row.get('verdict', 'failed')};"
                    f"score={title_row.get('score', '')}")
                if title_row.get("verdict") != "passed":
                    row["verdict"] = "failed"
                    row["detail"] += (
                        f";anomaly=title-frame-{title_row.get('verdict') or 'failed'}")
        for role in ("title-menu-cursor", "message-window"):
            name = roles.get(role)
            row = rows_by_key.get(("image", name)) if name else None
            if row is None:
                continue
            if title_row is not None and title_row.get("verdict") != "passed":
                row["verdict"] = "failed"
                row["detail"] += ";frame=title;anomaly=title-frame-failed"
            elif title_row is not None:
                row["detail"] += ";frame=title;visibility=passed;isolation=not-isolated"
        audio_ok, audio_detail, _ = _audio_observation_summary(audio)
        for key in order:
            if key[0] != "audio":
                continue
            row = rows_by_key[key]
            row["detail"] += f";{audio_detail}"
            if not audio_ok:
                row["verdict"] = "failed"
        font_ok, font_detail, _ = _font_observation_summary(translations)
        for key in order:
            if key[0] != "font":
                continue
            row = rows_by_key[key]
            row["detail"] += f";{font_detail}"
            if not font_ok:
                row["verdict"] = "failed"
        video_rows = []
        for item in video_observations:
            if not isinstance(item, dict) or not item.get("name"):
                continue
            key = ("video", str(item["name"]))
            fmt = str(item.get("observed") or item.get("format") or "video")
            row = _resource_row(
                engine, "video", key[1], str(item.get("expected") or fmt), fmt,
                str(item.get("substitution") or "none"),
                str(item.get("verdict") or "passed"),
                str(item.get("detail") or "video=observed"))
            rows_by_key[key] = row
            video_rows.append(row)
        for (kind, name), sub in extra_substitutions.items():
            row = rows_by_key.get((kind, name))
            if row is None:
                continue
            sub_text = str(sub.get("substitution") or "")
            if not sub_text:
                sub_text = f"{sub.get('type')}:{sub.get('from')}->{sub.get('to')}"
            row["substitution"] = sub_text
            if sub.get("observed") is not None:
                row["observed"] = str(sub["observed"])
            if sub.get("checks"):
                row["detail"] += f";checks={sub['checks']}"
            if sub.get("anomaly"):
                row["verdict"] = "failed"
                row["detail"] += f";anomaly={sub['anomaly']}"
        category_rows = []
        expected_counts = {
            kind: sum(1 for spec in resources if spec["kind"] == kind)
            for kind in RESOURCE_KINDS
        }
        kinds = list(REQUIRED_RESOURCE_KINDS)
        for kind in RESOURCE_KINDS:
            if expected_counts.get(kind) and kind not in kinds:
                kinds.append(kind)
        ordered_keys = set(order)
        for kind in kinds:
            rows = [rows_by_key[key] for key in order if key[0] == kind]
            rows.extend(
                row for row in video_rows
                if row["kind"] == kind and ("video", row["name"]) not in ordered_keys)
            substitution_count = sum(
                1 for row in rows if row["substitution"] not in ("none", "-", ""))
            verdict = "passed" if all(row["verdict"] == "passed" for row in rows) else "failed"
            detail = (f"inventory={inventory_source};count={expected_counts.get(kind, 0)};"
                      f"rows={len(rows)};substitutions={substitution_count}")
            if kind == "audio":
                detail += f";{audio_detail}"
            elif kind == "font":
                detail += f";{font_detail}"
            elif kind == "video":
                if video_rows:
                    detail += f";video_observed={len(video_rows)}"
                elif rows:
                    detail += f";video_count={len(rows)}"
                else:
                    detail += ";video_count=0;no video resources"
            elif kind == "image":
                if title_row is not None:
                    detail += (f";title_frame={title_row.get('verdict', 'failed')};"
                               f"score={title_row.get('score', '')}")
                else:
                    detail += ";title_frame=missing"
            category_rows.append(_category_resource_row(
                engine, kind, expected_counts.get(kind, 0), len(rows),
                substitution_count, verdict, detail))
        rows = category_rows + [rows_by_key[key] for key in order]
        rows.extend(row for row in video_rows if ("video", row["name"]) not in ordered_keys)
        return rows, inventory_source

    # No derived/manifest inventory: write observed base rows only.
    rows = []
    image_rows = []
    seen_frames = set()
    for frame_row in frames:
        if not isinstance(frame_row, dict):
            continue
        step = str(frame_row.get("step") or "")
        frame = str(frame_row.get("frame") or "")
        name = f"frames:{step}:{frame}"
        if name in seen_frames:
            continue
        seen_frames.add(name)
        verdict = ("passed" if frame_row.get("verdict") == "passed" else "failed")
        image_rows.append(_resource_row(
            engine, "image", name, "visible", "visible", "none", verdict,
            f"sha256={frame_row.get('sha256', '')};score={frame_row.get('score', '')};"
            f"asset={frame_row.get('asset', '')};visibility={verdict}"))
    image_ok = bool(image_rows) and all(row["verdict"] == "passed" for row in image_rows)
    image_detail = f"visibility_frames={len(image_rows)}"
    if not image_rows:
        image_detail += ";anomaly=no-frame-observations"
    elif not image_ok:
        image_detail += ";anomaly=frame-visibility-failed"
    rows.extend(image_rows)
    audio_ok, audio_detail, _ = _audio_observation_summary(audio)
    audio_row = _resource_row(
        engine, "audio", "audio:probe", "non-silent+zero-open",
        "non-silent" if audio_ok else "anomaly", "none",
        "passed" if audio_ok else "failed", audio_detail)
    rows.append(audio_row)
    font_ok, font_detail, _ = _font_observation_summary(translations)
    font_row = _resource_row(
        engine, "font", "font:glyphs", "missing_glyphs=0",
        "missing_glyphs=0" if font_ok else "missing_glyphs-unverified", "none",
        "passed" if font_ok else "failed", font_detail)
    rows.append(font_row)
    video_rows = []
    for item in video_observations:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        fmt = str(item.get("observed") or item.get("format") or "video")
        video_rows.append(_resource_row(
            engine, "video", str(item["name"]), str(item.get("expected") or fmt),
            fmt, str(item.get("substitution") or "none"),
            str(item.get("verdict") or "passed"),
            str(item.get("detail") or "video=observed")))
    rows.extend(video_rows)
    video_ok = all(row["verdict"] == "passed" for row in video_rows)
    categories = [
        _category_resource_row(
            engine, "image", None, len(image_rows), 0,
            "passed" if image_ok else "failed", image_detail),
        _category_resource_row(
            engine, "audio", None, 1, 0,
            "passed" if audio_ok else "failed", audio_detail),
        _category_resource_row(
            engine, "font", None, 1, 0,
            "passed" if font_ok else "failed", font_detail),
        _category_resource_row(
            engine, "video", 0, len(video_rows), 0,
            "passed" if video_ok else "failed",
            f"video_count={len(video_rows)};no-derived-video"
            if not video_rows else f"video_observed={len(video_rows)}"),
    ]
    return categories + rows, "unavailable"
