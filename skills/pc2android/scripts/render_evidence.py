"""素材级渲染证据（纯标准库、确定性）。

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
    """Decode a baseline JPEG to a DC-only RGB thumbnail.

    Returns `(width, height, thumb_w, thumb_h, rgb_bytes)`: `width/height` are
    the original frame dimensions, `thumb_w/thumb_h` the 8x8-block grid the
    DC coefficients produce. Only SOF0 baseline, 8-bit precision and one
    interleaved scan are accepted; anything else fails by name.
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
        elif marker in (0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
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


def decode_image(data):
    """Decode PNG or baseline JPEG bytes to a uniform dict.

    Returns `{"kind": "png"|"jpeg", "size": (orig_w, orig_h), "image": (w,h,bpp,bytes)}`.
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
    raise RenderEvidenceError("image: unsupported format (PNG or baseline JPEG required)")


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

    `asset_png_bytes` accepts PNG or baseline JPEG bytes (the SRPG title
    background is JPEG in the retail pool). When `region` is omitted the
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
    if engine == "srpgstudio":
        if game_dir is None:
            raise RenderEvidenceError(
                "srpgstudio expected assets require game_dir (runtime.rts)")
        result = srpgstudio_expected_assets(game_dir)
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
    return "title-background" if engine == "srpgstudio" else "visible"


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
        matched = match_asset(frame_path, spec["bytes"], region=spec.get("region"),
                              threshold=limit, mask_rects=mask_rects)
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
            if engine == "srpgstudio":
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
    if engine == "srpgstudio" and meta_source != "derived":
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
    if expected_doc is None and game_dir is not None and engine == "srpgstudio":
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
        for kind in kinds:
            rows = [rows_by_key[key] for key in order if key[0] == kind]
            rows.extend(row for row in video_rows if row["kind"] == kind)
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
        ordered_keys = set(order)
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
