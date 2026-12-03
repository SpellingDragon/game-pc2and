"""Baseline store tooling for QLIE L2 acceptance (spec C4).

CLI:
  baselines.py record --scenario NAME --frame FRAME.png --store DIR [--regions REGIONS.json]
  baselines.py check  --scenario NAME --frame FRAME.png --store DIR
  baselines.py --selftest

--store is required: baselines hold game frame PNGs, so a default inside the
repository would commit screenshots (D7 keeps captures out of the tree).

Store contract: DIR/manifest.json maps scenario -> entry:
  {scenario: {"frame": "<scenario>.png", "sha256": "<hex>",
              "regions": [{"name": str, "rect": [x0, y0, x1, y1],
                           "expect": [{"point": [x, y], "rgb": [r, g, b]}, ...]}]}}
record copies FRAME.png into DIR/<scenario>.png and freezes the SHA-256 plus one
sampled RGB triple per region point (rect corners + center). check re-hashes the
current frame and re-samples the region points within TOLERANCE per channel.
A missing store, missing scenario entry or missing baseline frame is a named
failure ("missing baseline: ..."), never a silent pass (spec C4). Baseline data
itself is re-recorded after 01 acceptance; this leaf ships tool and contract.
"""

import argparse
import json
import os
import shutil
import struct
import sys
import tempfile
import zlib

try:
    from . import run_probe
except ImportError:  # direct script execution: python3 baselines.py
    import run_probe

MANIFEST = "manifest.json"
TOLERANCE = 12  # per-channel RGB tolerance, matches run_probe fill threshold


def write_png(path, width, height, rgb):
    """Minimal 8-bit truecolor PNG writer for --selftest and tests."""

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    row = b"\x00" + bytes(rgb) * width
    data = (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(row * height))
            + chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(data)


def region_points(rect):
    x0, y0, x1, y1 = rect
    return [[x0, y0], [x1, y0], [x0, y1], [x1, y1], [(x0 + x1) // 2, (y0 + y1) // 2]]


def load_manifest(store):
    path = os.path.join(store, MANIFEST)
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_manifest(store, manifest):
    os.makedirs(store, exist_ok=True)
    path = os.path.join(store, MANIFEST)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=1, sort_keys=True)
        handle.write("\n")


def record(store, scenario, frame_path, region_specs=None):
    """Freeze FRAME.png as the baseline for scenario; returns the manifest entry."""
    image = run_probe.read_png(frame_path)
    regions = []
    for spec in region_specs or []:
        rect = list(spec["rect"])
        regions.append({
            "name": spec["name"],
            "rect": rect,
            "expect": [
                {"point": point, "rgb": list(run_probe.pixel(image, point[0], point[1]))}
                for point in region_points(rect)
            ],
        })
    os.makedirs(store, exist_ok=True)
    baseline_frame = f"{scenario}.png"
    baseline_path = os.path.join(store, baseline_frame)
    shutil.copyfile(frame_path, baseline_path)
    entry = {"frame": baseline_frame,
             "sha256": run_probe.sha256_file(baseline_path),
             "regions": regions}
    manifest = load_manifest(store)
    manifest[scenario] = entry
    save_manifest(store, manifest)
    return entry


def check(store, scenario, frame_path):
    """Return a list of named failures; empty list means the frame matches."""
    manifest = load_manifest(store)
    if scenario not in manifest:
        return [f"missing baseline: {scenario}"]
    entry = manifest[scenario]
    baseline_path = os.path.join(store, entry["frame"])
    if not os.path.isfile(baseline_path):
        return [f"missing baseline frame: {baseline_path}"]
    failures = []
    expected = entry["sha256"]
    actual = run_probe.sha256_file(frame_path)
    if actual != expected:
        failures.append(f"sha256 mismatch: expected {expected} actual {actual}")
    image = run_probe.read_png(frame_path)
    for region in entry.get("regions", []):
        for expect in region.get("expect", []):
            point = expect["point"]
            want = tuple(expect["rgb"])
            got = run_probe.pixel(image, point[0], point[1])
            if max(abs(got[i] - want[i]) for i in range(3)) > TOLERANCE:
                failures.append(
                    f"region {region['name']} point {tuple(point)}: expect {want} got {got}")
    return failures


def selftest():
    """Exercise record/check, mismatch and missing-baseline states on temp files."""
    states = []
    with tempfile.TemporaryDirectory(prefix="qlie-baselines-") as root:
        store = os.path.join(root, "store")
        frame_a = os.path.join(root, "frame-a.png")
        frame_b = os.path.join(root, "frame-b.png")
        write_png(frame_a, 16, 12, (10, 20, 30))
        write_png(frame_b, 16, 12, (200, 100, 50))
        record(store, "selftest-scenario", frame_a,
               [{"name": "full", "rect": [0, 0, 15, 11]}])
        states.append(("record+check match", check(store, "selftest-scenario", frame_a) == []))
        mismatch = check(store, "selftest-scenario", frame_b)
        states.append(("record+check mismatch",
                       any("sha256 mismatch" in failure for failure in mismatch)
                       and any("region full" in failure for failure in mismatch)))
        states.append(("missing baseline",
                       check(store, "absent-scenario", frame_a)
                       == ["missing baseline: absent-scenario"]))
    passed = True
    for name, okay in states:
        print(f"{'PASS' if okay else 'FAIL'} selftest: {name}")
        passed = passed and okay
    return 0 if passed else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return selftest()
    parser = argparse.ArgumentParser(description="QLIE baseline record/check tool")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("record", "check"):
        command = commands.add_parser(name)
        command.add_argument("--scenario", required=True)
        command.add_argument("--frame", required=True)
        command.add_argument("--store", required=True,
                             help="baseline store directory outside the repository")
        if name == "record":
            command.add_argument("--regions",
                                 help="JSON list of {name, rect:[x0,y0,x1,y1]} specs")
    parsed = parser.parse_args(args)
    if parsed.command == "record":
        specs = []
        if parsed.regions:
            with open(parsed.regions, encoding="utf-8") as handle:
                specs = json.load(handle)
        entry = record(parsed.store, parsed.scenario, parsed.frame, specs)
        print(f"recorded {parsed.scenario} -> {os.path.join(parsed.store, entry['frame'])} "
              f"sha256={entry['sha256']} regions={len(entry['regions'])}")
        return 0
    failures = check(parsed.store, parsed.scenario, parsed.frame)
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        return 1
    print(f"PASS {parsed.scenario} baseline matches")
    return 0


if __name__ == "__main__":
    sys.exit(main())
