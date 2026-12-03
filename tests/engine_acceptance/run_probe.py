"""Headless acceptance probe for QLIE pipeline hardening (D6 frozen API).

CLI: run_probe.py --binary <path> --game <dir> --scenario <name> --out <dir>
Module API: probe(), assert_fill_progress(), has_stable_cover_window(),
object_set_superset(), SAVE_BLOCKING_BUDGET_MS.

Report fields are fixed by design D6. Frame captures are decoded with a
stdlib PNG reader so the harness needs no third-party packages.
"""

import argparse
import hashlib
from collections import Counter
import re
import json
import os
import struct
import subprocess
import sys
import tempfile
import zlib

SCENARIOS = ("config-volume", "config-scroll", "load-window", "load-object-set", "save-blocking")

SAVE_BLOCKING_BUDGET_MS = 50  # mirrored from engine const (03.1 measurement)

CANVAS_WIDTH, CANVAS_HEIGHT = 1280, 720  # every track coordinate is authored here
BLACK_MEAN = 5.0  # D6 black-frame threshold: mean < 5 is black
PROBE_TIMEOUT_SECONDS = 1800  # one engine run; QLIE_PROBE_TIMEOUT_SECONDS overrides

_TITLE_TO_CONFIG = [
    {"frame": 1500},
    {"frame": 1502, "pressed": ["right"]},
    {"frame": 1504},
    {"frame": 1506, "pressed": ["right"]},
    {"frame": 1508},
    {"frame": 1510, "pressed": ["enter"]},
]


def _click(frame, point, hold=38):
    return [
        {"frame": frame, "pointer": list(point)},
        {"frame": frame + 2, "pointer": list(point), "down": ["mouse_left"], "pressed": ["mouse_left"]},
        {"frame": frame + hold, "pointer": list(point), "down": ["mouse_left"]},
        {"frame": frame + hold + 10, "pointer": list(point), "down": []},
    ]


def config_volume_track():
    track = list(_TITLE_TO_CONFIG)
    track.append({"frame": 1820, "pointer": [1133, 420]})
    track += _click(1860, (1133, 420), hold=30)
    track += _click(1960, (843, 176))   # 全体 70%
    track += _click(2030, (693, 221))   # 音楽 30%
    track += _click(2100, (954, 271))   # 効果音 100%
    track.append({"frame": 2400})
    return track


VOLUME_ROWS = (
    # (bar object label, row center y after scroll, value 0-10 after clicks)
    ("object/72", 176, 7),
    ("object/73", 221, 3),
    ("object/74", 271, 10),
)
VOLUME_TRACK_X = 580
VOLUME_TRACK_W = 376
EMPTY_REF_ROW_Y = 361  # object/76 stays at 5/10: its right half is empty


class ProbeUnavailable(RuntimeError):
    """Named red state: scenario needs engine-side instrumentation from a later leaf."""


def read_png(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"not a png: {path}")
    pos, idat = 8, b""
    width = height = bit = ctype = None
    interlace = 0
    while pos < len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        ctype_chunk = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype_chunk == b"IHDR":
            width = int.from_bytes(chunk[0:4], "big")
            height = int.from_bytes(chunk[4:8], "big")
            bit, ctype = chunk[8], chunk[9]
            interlace = chunk[12]
        elif ctype_chunk == b"IDAT":
            idat += chunk
        elif ctype_chunk == b"IEND":
            break
    if bit != 8 or interlace != 0 or ctype not in (2, 6):
        raise ValueError(f"unsupported png: bit={bit} ctype={ctype} interlace={interlace}")
    bpp = 3 if ctype == 2 else 4
    raw = zlib.decompress(idat)
    stride = width * bpp
    out = bytearray(height * stride)
    prev = bytearray(stride)
    pos = 0
    for y in range(height):
        filt = raw[pos]
        pos += 1
        line = bytearray(raw[pos:pos + stride])
        pos += stride
        if filt == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif filt == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif filt == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 255
        elif filt != 0:
            # A filter byte outside the PNG spec would otherwise pass through
            # as "no filter" and silently return wrong pixels.
            raise ValueError(f"unsupported png filter {filt} at row {y} in {path}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return width, height, bpp, bytes(out)


def read_canvas_png(path):
    """Decode an engine capture and reject frames that are not the track canvas."""
    image = read_png(path)
    if (image[0], image[1]) != (CANVAS_WIDTH, CANVAS_HEIGHT):
        raise ProbeUnavailable(
            f"frame {path} is {image[0]}x{image[1]}, but tracks are authored on "
            f"{CANVAS_WIDTH}x{CANVAS_HEIGHT}")
    return image


def pixel(image, x, y):
    width, height, bpp, data = image
    if not (0 <= x < width and 0 <= y < height):
        # Clamping would hide an out-of-canvas sample as a plausible edge color.
        raise ValueError(f"pixel ({x},{y}) outside {width}x{height} image")
    off = y * width * bpp + x * bpp
    return data[off], data[off + 1], data[off + 2]


def frame_mean(image):
    width, height, bpp, data = image
    step = max(1, (width * height) // 20000)
    total = count = 0
    for index in range(0, width * height, step):
        off = index * bpp
        total += data[off] + data[off + 1] + data[off + 2]
        count += 3
    return total / max(1, count)


def frame_digest(image):
    return hashlib.sha256(image[3]).hexdigest()[:16]


def black_frame(mean):
    return mean < BLACK_MEAN


def classify_black(means):
    return [black_frame(mean) for mean in means]


def stable_windows(digests):
    windows = []
    start = 0
    for index in range(1, len(digests) + 1):
        if index == len(digests) or digests[index] != digests[start]:
            if index - start >= 2:
                windows.append((start, index))
            start = index
    return windows


def prepare_capture_dir(capture_dir):
    """Create the capture directory and drop frames left by an earlier session.

    run_headless enumerates every `frame*.png` it finds, so a reused directory
    would mix stale captures into stable-window grouping.
    """
    os.makedirs(capture_dir, exist_ok=True)
    for name in os.listdir(capture_dir):
        if name.startswith("frame") and name.endswith(".png"):
            os.remove(os.path.join(capture_dir, name))


def _probe_timeout(timeout):
    if timeout is not None:
        return timeout
    return float(os.environ.get("QLIE_PROBE_TIMEOUT_SECONDS", PROBE_TIMEOUT_SECONDS))


PROBE_FONT_LIMIT = 32 * 1024 * 1024  # the engine rejects faces above 32 MiB


def probe_font():
    """A CJK-complete system font for headless probes, or None.

    With a clean state directory the engine falls back to the platform system
    font; on macOS that is a Japanese face without some simplified-Chinese
    glyphs, so a translated line can abort the run while the target platform's
    system font covers it. Pinning an explicit CJK face keeps the probe close
    to Android and the run deterministic. QLIE_PROBE_FONT overrides.
    """
    override = os.environ.get("QLIE_PROBE_FONT")
    candidates = [override] if override else [
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "C:\\Windows\\Fonts\\msyh.ttc",
    ]
    for path in candidates:
        if path and os.path.isfile(path) and os.path.getsize(path) <= PROBE_FONT_LIMIT:
            return path
    return None


def run_headless(binary, game, frames, track_path, capture_dir, capture_every, data_dir,
                 timeout=None):
    """Run one scripted capture session inside an isolated engine state directory.

    data_dir is passed as `--data-dir`: the engine roots save/cache mounts under
    it (`DiskVfs::new(assets, writable)`), so a probe neither reads the player's
    real save slots nor overwrites them. probe_font() pins a CJK face because a
    clean state falls back to the platform font (`--font`).
    """
    prepare_capture_dir(capture_dir)
    capture = os.path.join(capture_dir, "frame.png")
    command = [binary, "play", game, "--headless", "--no-audio", "--frames", str(frames),
               "--input-track", track_path, "--capture", capture, "--data-dir", data_dir]
    font = probe_font()
    if font:
        command += ["--font", font]
    env = dict(os.environ)
    if capture_every:
        env["CRYSIRROR_HEADLESS_CAPTURE_EVERY"] = str(int(capture_every))
    else:
        # The harness owns the sampling pace; an inherited debug value here
        # would silently change which frames the report describes.
        env.pop("CRYSIRROR_HEADLESS_CAPTURE_EVERY", None)
    limit = _probe_timeout(timeout)
    try:
        proc = subprocess.run(command, capture_output=True, text=True, env=env, timeout=limit)
    except subprocess.TimeoutExpired as expired:
        raise RuntimeError(
            f"crysirror exceeded {limit:.0f}s for {frames} frames ({os.path.basename(track_path)})"
        ) from expired
    if proc.returncode != 0:
        raise RuntimeError(f"crysirror exited {proc.returncode}: {proc.stderr[-2000:]}")
    prefix = os.path.splitext(capture)[0]
    shots = {}
    for name in sorted(os.listdir(capture_dir)):
        if name.startswith(os.path.basename(prefix)) and name.endswith(".png"):
            suffix = name[len(os.path.basename(prefix)):].lstrip("-")
            if suffix[:1].isdigit():
                shots[int(suffix.split(".")[0])] = os.path.join(capture_dir, name)
    if os.path.isfile(capture):
        shots[frames] = capture
    return shots, proc.stderr


def frame_metrics(shots, frames, reuse=None):
    """One decode per frame; returns (means, digests).

    `reuse` maps a frame number to an image the caller already decoded (frames
    it also samples pixels from), so those PNGs are not decoded twice. Images
    are dropped after their metrics are taken, so peak memory stays at one
    full frame.
    """
    reuse = reuse or {}
    means, digests = [], []
    for frame in frames:
        image = reuse.get(frame)
        if image is None:
            image = read_canvas_png(shots[frame])
        means.append(frame_mean(image))
        digests.append(frame_digest(image))
    return means, digests


def probe_config_volume(binary, game, out_dir):
    track = config_volume_track()
    track_path = os.path.join(out_dir, "track.json")
    with open(track_path, "w", encoding="utf-8") as handle:
        json.dump(track, handle)
    capture_dir = os.path.join(out_dir, "frames")
    shots, _ = run_headless(binary, game, 2400, track_path, capture_dir, 50,
                            os.path.join(out_dir, "state"))
    frames = sorted(shots)
    last = frames[-1]
    image = read_canvas_png(shots[last])
    empty_ref = pixel(image, VOLUME_TRACK_X + VOLUME_TRACK_W - 10, EMPTY_REF_ROW_Y)
    fill_progress = []
    for label, row_y, value in VOLUME_ROWS:
        # Longest horizontal run of pixels that differ from the empty-track
        # reference (fill endcaps may leave a transparent pixel or two).
        actual = run = 0
        for x in range(VOLUME_TRACK_X + 1, VOLUME_TRACK_X + VOLUME_TRACK_W):
            rgb = pixel(image, x, row_y)
            if max(abs(rgb[i] - empty_ref[i]) for i in range(3)) > 12:
                run += 1
                actual = max(actual, run)
            else:
                run = 0
        expect = round(VOLUME_TRACK_W * value / 10)
        fill_progress.append({
            "object": label, "value": value,
            "expect_px": expect, "actual_px": actual,
        })
    assertions = [{
        "name": f"fill-progress:{entry['object']}",
        "pass": abs(entry["actual_px"] - entry["expect_px"]) <= 2,
        "detail": f"expect {entry['expect_px']}px got {entry['actual_px']}px",
    } for entry in fill_progress]
    means, digests = frame_metrics(shots, frames, reuse={last: image})
    return {
        "scenario": "config-volume",
        "frames": frames,
        "binary_sha256": sha256_file(binary),
        "black_frames": [f for f, mean in zip(frames, means) if black_frame(mean)],
        "blocking_frames": [],
        "object_set": {"saved": [], "restored": []},
        "windows": [
            {"start": frames[a], "end": frames[b - 1], "digest": digests[a],
             "mean": round(sum(means[a:b]) / max(1, b - a), 3)}
            for a, b in stable_windows(digests)
        ],
        "rebuild_window": None,
        "fill_progress": fill_progress,
        "assertions": assertions,
    }


def config_scroll_track():
    track = list(_TITLE_TO_CONFIG)
    track.append({"frame": 1820, "pointer": [1133, 420]})
    track += _click(1860, (1133, 420), hold=30)
    track.append({"frame": 2400})
    return track


def thumb_run(image, x, top, bottom):
    """Longest bright vertical run inside the scrollbar track (the thumb)."""
    best = (0, -1)
    start = None
    for y in range(top, bottom + 1):
        r, g, b = pixel(image, x, y)
        bright = (r + g + b) / 3 > 140
        if bright and start is None:
            start = y
        elif not bright and start is not None:
            if y - start > best[1] - best[0]:
                best = (start, y - 1)
            start = None
    if start is not None and bottom + 1 - start > best[1] - best[0]:
        best = (start, bottom)
    return best


def probe_config_scroll(binary, game, out_dir):
    track = config_scroll_track()
    track_path = os.path.join(out_dir, "track.json")
    with open(track_path, "w", encoding="utf-8") as handle:
        json.dump(track, handle)
    capture_dir = os.path.join(out_dir, "frames")
    shots, _ = run_headless(binary, game, 2400, track_path, capture_dir, 50,
                            os.path.join(out_dir, "state"))
    frames = sorted(shots)
    before_frame = min(frames, key=lambda f: abs(f - 1850))
    after_frame = frames[-1]
    before = read_canvas_png(shots[before_frame])
    after = read_canvas_png(shots[after_frame])
    before_thumb = thumb_run(before, 1133, 140, 570)
    after_thumb = thumb_run(after, 1133, 140, 570)
    region_before = pixel(before, 600, 176)
    region_after = pixel(after, 600, 176)
    assertions = [
        {
            "name": "scrollbar-thumb-moves",
            "pass": abs(after_thumb[0] - before_thumb[0]) > 40,
            "detail": f"thumb start {before_thumb[0]} -> {after_thumb[0]}",
        },
        {
            "name": "config-list-scrolls",
            "pass": region_before != region_after,
            "detail": f"region pixel {region_before} -> {region_after}",
        },
    ]
    means, _ = frame_metrics(shots, frames, reuse={before_frame: before, after_frame: after})
    return {
        "scenario": "config-scroll",
        "frames": frames,
        "binary_sha256": sha256_file(binary),
        "black_frames": [f for f, mean in zip(frames, means) if black_frame(mean)],
        "blocking_frames": [],
        "object_set": {"saved": [], "restored": []},
        "windows": [],
        "rebuild_window": None,
        "fill_progress": [],
        "assertions": assertions,
    }


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


LOAD_TRACK_FILENAME = "tracks/load.json"
LOAD_FRAMES = 5600
LOAD_CAPTURE_EVERY = 40


def _json_array(line, key="ids"):
    match = re.search(rf"{key}=(\[.*?\])(?:\s|$)", line)
    return json.loads(match.group(1)) if match else []


def save_slots(state_dir):
    """Every regular file under a `save` directory of the given state root."""
    slots = []
    for root, _dirs, names in os.walk(state_dir):
        if os.path.basename(root) != "save":
            continue
        slots += [os.path.join(root, name) for name in names]
    return slots


def seed_save_state(binary, game, state_dir, capture_dir):
    """Write the save slot the load track reads, inside the probe's own state dir.

    The load scenario is self-sufficient: it plays the save track first in the
    same isolated `--data-dir`, so a clean machine never depends on (and never
    reuses) the player's real save slots. A save phase that leaves no slot is a
    named unavailability, never a later mystery on the load side.
    """
    track_path = os.path.join(os.path.dirname(__file__), SAVE_TRACK_FILENAME)
    if not os.path.isfile(track_path):
        raise ProbeUnavailable(f"save track missing for load seeding: {track_path}")
    run_headless(binary, game, SAVE_FRAMES, track_path, capture_dir, None, state_dir)
    if not save_slots(state_dir):
        raise ProbeUnavailable(f"save phase produced no save slot under {state_dir}")


def probe_load(binary, game, out_dir):
    track_path = os.path.join(os.path.dirname(__file__), LOAD_TRACK_FILENAME)
    if not os.path.isfile(track_path):
        raise ProbeUnavailable(f"load track missing: {track_path}")
    state_dir = os.path.join(out_dir, "state")
    seed_save_state(binary, game, state_dir, os.path.join(out_dir, "seed-frames"))
    capture_dir = os.path.join(out_dir, "frames")
    shots, stderr = run_headless(
        binary, game, LOAD_FRAMES, track_path, capture_dir, LOAD_CAPTURE_EVERY, state_dir)
    frames = sorted(shots)
    means, digests = frame_metrics(shots, frames)
    begin = end = None
    saved_set = restored_set = None
    saved_kinds = restored_kinds = None
    for line in stderr.splitlines():
        match = re.search(r"qlie-load-begin frame=(\d+)", line)
        if match:
            begin = int(match.group(1))
        match = re.search(r"qlie-load-end frame=(\d+)", line)
        if match:
            end = int(match.group(1))
        if "qlie-load-saved-object-set" in line:
            saved_set = _json_array(line)
            saved_kinds = _json_array(line, "kinds")
        if "qlie-restored-object-set" in line:
            restored_set = _json_array(line)
            restored_kinds = _json_array(line, "kinds")
    # Clock semantics: capture filenames carry the host loop index (`launch.rs`
    # writes `<output>-<frame:06>.png` from its own counter), while
    # `qlie-load-begin/end frame=N` carries the QLIE adapter's render-update
    # counter (render.rs `update`): it advances when the adapter is stepped plus
    # once per draw/zero syscall, and is skipped on host ticks where the adapter
    # is not stepped. The two therefore drift in either direction and the
    # harness has no constant conversion. Consequences: `>= begin` includes
    # pre-trigger captures when the adapter counter lags (measured: begin=2996
    # at host frame ~3030, so the scope is conservative there), would scope late
    # when it leads (load_window_assertions fails if begin is past the last
    # capture instead of accepting an empty scope), and the cover criterion
    # compares these two clocks directly as the frozen D6 semantics prescribe.
    rebuild_window = {"start": begin, "end": end} if begin is not None and end is not None else None
    windows = [
        {"start": frames[a], "end": frames[b - 1], "digest": digests[a],
         "mean": round(sum(means[a:b]) / max(1, b - a), 3)}
        for a, b in stable_windows(digests)
    ]
    black = [f for f, mean in zip(frames, means) if black_frame(mean)]
    report = {
        "scenario": "load-window",
        "frames": frames,
        "binary_sha256": sha256_file(binary),
        "black_frames": black,
        "blocking_frames": [],
        "object_set": {"saved": saved_set or [], "restored": restored_set or [],
                       "saved_kinds": saved_kinds or [], "restored_kinds": restored_kinds or []},
        "windows": windows,
        "rebuild_window": rebuild_window,
        "fill_progress": [],
        "assertions": [],
    }
    report["assertions"] = load_window_assertions(report)
    return report


SAVE_TRACK_FILENAME = "tracks/save.json"
SAVE_FRAMES = 5400
SAVE_CAPTURE_EVERY = 100


def probe_save_blocking(binary, game, out_dir):
    track_path = os.path.join(os.path.dirname(__file__), SAVE_TRACK_FILENAME)
    if not os.path.isfile(track_path):
        raise ProbeUnavailable(f"save track missing: {track_path}")
    capture_dir = os.path.join(out_dir, "frames")
    shots, stderr = run_headless(
        binary, game, SAVE_FRAMES, track_path, capture_dir, SAVE_CAPTURE_EVERY,
        os.path.join(out_dir, "state"))
    frames = sorted(shots)
    means, _ = frame_metrics(shots, frames)
    blocking, pool = parse_pacing_log(stderr)
    over = [entry for entry in blocking if entry["ms"] > SAVE_BLOCKING_BUDGET_MS]
    report = {
        "scenario": "save-blocking",
        "frames": frames,
        "binary_sha256": sha256_file(binary),
        "black_frames": [f for f, mean in zip(frames, means) if black_frame(mean)],
        "blocking_frames": blocking,
        "object_set": {"saved": [], "restored": []},
        "windows": [],
        "rebuild_window": None,
        "fill_progress": [],
        "assertions": [
            {"name": "save-blocking-budget",
             "pass": bool(blocking) and not over,
             "detail": f"budget {SAVE_BLOCKING_BUDGET_MS}ms phases {[(e['phase'], e['ms']) for e in blocking]} over={over}"},
            {"name": "save-offloads-parse",
             "pass": any(entry["thread"] not in ("frame", "main") for entry in pool),
             "detail": f"pool phases {[(e['phase'], e['thread']) for e in pool]}"},
        ],
    }
    return report


def probe(binary, game, scenario):
    if scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario '{scenario}'")
    if not os.path.isdir(game):
        raise ValueError(f"game directory not found: {game}")
    with tempfile.TemporaryDirectory(prefix="qlie-probe-") as out_dir:
        if scenario == "config-volume":
            return probe_config_volume(binary, game, out_dir)
        if scenario == "config-scroll":
            return probe_config_scroll(binary, game, out_dir)
        if scenario in ("load-window", "load-object-set"):
            report = probe_load(binary, game, out_dir)
            report["scenario"] = scenario
            return report
        if scenario == "save-blocking":
            return probe_save_blocking(binary, game, out_dir)
        raise ProbeUnavailable(
            f"scenario '{scenario}' instrumentation lands with its domain leaf "
            "(save-blocking: 03.5)")


def assert_fill_progress(report):
    failures = [entry for entry in report.get("fill_progress", [])
                if abs(entry["actual_px"] - entry["expect_px"]) > 2]
    if failures:
        detail = ", ".join(
            f"{entry['object']} value={entry['value']} expect={entry['expect_px']}px actual={entry['actual_px']}px"
            for entry in failures)
        raise AssertionError(f"fill progress mismatch: {detail}")
    if not report.get("fill_progress"):
        raise AssertionError("fill_progress missing from report")
    return True


def has_stable_cover_window(report):
    """True when a stable, non-black window covers the rebuild interval's end.

    A window qualifies only when it contains the last rebuild frame
    (w.start <= rebuild.end <= w.end) and its mean is not a black frame: a
    pre-load title window, a zero-width rebuild or a black boot window must
    never satisfy the load-cover criterion.
    """
    rebuild = report.get("rebuild_window")
    if not rebuild:
        return False
    start, end = rebuild["start"], rebuild["end"]
    if end - start <= 0:
        return False
    return any(
        window["start"] <= end <= window["end"] and window.get("mean", 0.0) >= BLACK_MEAN
        for window in report.get("windows", []))


def load_window_assertions(report):
    """Load-window assertions; missing engine markers fail with a named reason.

    An absent `qlie-load-begin` used to leave the no-black filter empty and the
    assertion green, so a build without the instrumentation could pass.
    """
    rebuild = report.get("rebuild_window") or {}
    begin, end = rebuild.get("start"), rebuild.get("end")
    frames = report.get("frames") or []
    object_set = report.get("object_set") or {}
    saved = object_set.get("saved") or []
    restored = object_set.get("restored") or []
    black = report.get("black_frames") or []
    black_after = [frame for frame in black if begin is not None and frame >= begin]
    if begin is None or end is None:
        scope_detail = f"qlie-load-begin/end markers missing (rebuild {report.get('rebuild_window')})"
        scoped = False
    elif not frames or begin > frames[-1]:
        scope_detail = f"load begin {begin} is past the last capture {frames[-1] if frames else None}"
        scoped = False
    else:
        scope_detail = f"black frames after load begin {begin}: {black_after}"
        scoped = True
    return [
        {"name": "load-window-no-black", "pass": scoped and not black_after,
         "detail": scope_detail},
        {"name": "load-window-cover",
         "pass": scoped and has_stable_cover_window(report),
         "detail": (scope_detail if not scoped else
                    f"rebuild {report.get('rebuild_window')} windows "
                    f"{[(w['start'], w['end']) for w in report.get('windows', [])]}")},
        {"name": "load-object-set", "pass": bool(saved) and object_set_superset(report),
         "detail": ("qlie-load-saved-object-set missing from engine log" if not saved
                    else f"saved {len(saved)} restored {len(restored)}")},
    ]


def _milliseconds(text):
    """Engine logs emit integer ms; accept fractional values without changing
    the integer shape of the report for the current format."""
    value = float(text)
    return int(value) if value.is_integer() else value


def parse_pacing_log(text):
    """Parse qlie-save-blocking/pool lines; returns (blocking, pool)."""
    blocking, pool = [], []
    for line in text.splitlines():
        match = re.search(
            r"qlie-save-blocking phase=([-\w.]+) ms=(\d+(?:\.\d+)?) frame=(\S+)", line)
        if match:
            blocking.append({"phase": match.group(1), "ms": _milliseconds(match.group(2)),
                             "thread": match.group(3)})
        match = re.search(
            r"qlie-save-pool phase=([-\w.]+) ms=(\d+(?:\.\d+)?) thread=(\S+)", line)
        if match:
            pool.append({"phase": match.group(1), "ms": _milliseconds(match.group(2)),
                         "thread": match.group(3)})
    return blocking, pool


VISUAL_KINDS = {"img", "btn", "sbtn", "bar", "msg", "eff", "capture", "theora",
                "cam", "camex", "simg", "csr", "scsr"}


def object_set_superset(report):
    saved_kinds = Counter(report.get("object_set", {}).get("saved_kinds", []))
    restored_kinds = Counter(report.get("object_set", {}).get("restored_kinds", []))
    for kind, count in saved_kinds.items():
        if kind in VISUAL_KINDS and restored_kinds.get(kind, 0) < count:
            return False
    return bool(saved_kinds)


def prepare_out_dir(out):
    """Create the report directory and drop a previous report.

    A failed probe writes no report, so a stale report.json from an earlier run
    would otherwise survive as evidence for a run that never passed.
    """
    os.makedirs(out, exist_ok=True)
    report = os.path.join(out, "report.json")
    if os.path.exists(report):
        os.remove(report)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="QLIE headless acceptance probe")
    parser.add_argument("--binary", required=True)
    parser.add_argument("--game", required=True)
    parser.add_argument("--scenario", required=True, choices=SCENARIOS)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    prepare_out_dir(args.out)
    try:
        report = probe(args.binary, args.game, args.scenario)
    except (ProbeUnavailable, ValueError, RuntimeError) as error:
        print(f"probe failed: {error}", file=sys.stderr)
        return 1
    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    failing = [entry for entry in report["assertions"] if not entry["pass"]]
    for entry in report["assertions"]:
        print(f"{'PASS' if entry['pass'] else 'FAIL'} {entry['name']}: {entry['detail']}")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
