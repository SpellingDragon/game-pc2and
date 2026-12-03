"""QLIE 管线加固的症状直译锚（先红）。

用户原话：「1.config下拉上拉，音量滚动条素材渲染错位 2.游戏界面save，然后退出在主菜单load，
进入场景素材渲染丢失，需要再过几个场景才能突然恢复 3.save、load很卡，并且过程可能出现长时间黑屏」。
直译：CONFIG 音量条按值显示进度；读档首帧素材集合不缩水；LOAD 全程无黑帧；save/load 卡顿有预算。
本文件在引擎加固完成前必须红（红日志入 openspec/changes/qlie-pipeline-hardening/acceptance/red/）。

类名冻结（D6）：TestTracks / TestProbe / TestSymptomAnchorsRed / TestBaselines（00.4 产出）。
"""
import json
import os
import struct
import tempfile
import unittest
import zlib

from tests.engine_acceptance import baselines, run_probe

BINARY = os.environ.get(
    "QLIE_PROBE_BINARY", os.path.expanduser("~/.pc2android/crysirror/target/release/crysirror"))
GAME = os.environ.get("QLIE_PROBE_GAME", "/tmp/qlie-run1")
PROBE_REQUIRED = os.environ.get("QLIE_PROBE_REQUIRED") == "1"


def probe_evidence_available():
    """The probe anchors need the local engine binary and the game tree.

    A bare CI runner has neither, so the tests skip with a reason there; only
    QLIE_PROBE_REQUIRED=1 turns an absent resource into a failure (local
    acceptance runs where the evidence must be present).
    """
    return os.path.isfile(BINARY) and os.path.isdir(GAME)


def needs_probe_evidence(test):
    if PROBE_REQUIRED:
        return test
    return unittest.skipUnless(
        probe_evidence_available(),
        f"QLIE probe evidence unavailable: {BINARY} / {GAME}",
    )(test)

TRACKS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tracks")
TRACK_FILES = ("title-config.json", "config-scroll-drag.json", "save.json", "load.json")
TRACK_KEYS = {"frame", "down", "pressed", "pointer", "text"}
CANVAS_WIDTH, CANVAS_HEIGHT = 1280, 720  # track coordinates are authored on this canvas


def read_track(name):
    with open(os.path.join(TRACKS_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def probe(scenario):
    if not os.path.isfile(BINARY):
        raise AssertionError(f"probe binary missing: {BINARY}（设置 QLIE_PROBE_BINARY）")
    if not os.path.isdir(GAME):
        raise AssertionError(f"probe game missing: {GAME}（设置 QLIE_PROBE_GAME）")
    return run_probe.probe(BINARY, GAME, scenario)


class TestTracks(unittest.TestCase):
    def test_config_volume_track_shape(self):
        track = run_probe.config_volume_track()
        self.assertGreater(len(track), 0)
        frames = [entry["frame"] for entry in track]
        self.assertEqual(frames, sorted(frames))
        self.assertEqual(len(frames), len(set(frames)))
        for entry in track:
            self.assertLessEqual(set(entry), {"frame", "down", "pressed", "pointer", "text"})
            if "pointer" in entry:
                self.assertEqual(len(entry["pointer"]), 2)

    def test_track_files_exist(self):
        for name in TRACK_FILES:
            with self.subTest(track=name):
                self.assertTrue(os.path.isfile(os.path.join(TRACKS_DIR, name)), name)

    def test_track_files_parse(self):
        for name in TRACK_FILES:
            with self.subTest(track=name):
                track = read_track(name)
                self.assertIsInstance(track, list)
                self.assertGreater(len(track), 0)
                for entry in track:
                    self.assertIsInstance(entry, dict)

    def test_track_files_frames_strictly_increasing(self):
        for name in TRACK_FILES:
            with self.subTest(track=name):
                frames = [entry.get("frame") for entry in read_track(name)]
                for frame in frames:
                    self.assertIsInstance(frame, int)
                self.assertEqual(frames, sorted(set(frames)))

    def test_track_files_keys_legal(self):
        for name in TRACK_FILES:
            with self.subTest(track=name):
                for index, entry in enumerate(read_track(name)):
                    context = f"{name}[{index}]"
                    self.assertIn("frame", entry, context)
                    self.assertLessEqual(set(entry), TRACK_KEYS, context)
                    if "pointer" in entry:
                        pointer = entry["pointer"]
                        self.assertEqual(len(pointer), 2, context)
                        self.assertTrue(0 <= pointer[0] < CANVAS_WIDTH, context)
                        self.assertTrue(0 <= pointer[1] < CANVAS_HEIGHT, context)
                    for key in ("down", "pressed"):
                        if key in entry:
                            self.assertIsInstance(entry[key], list, context)
                            self.assertTrue(
                                all(isinstance(button, str) for button in entry[key]), context)
                    if "text" in entry:
                        self.assertIsInstance(entry["text"], str, context)


class TestProbe(unittest.TestCase):
    def test_probe_unknown_scenario_rejected(self):
        with self.assertRaises(ValueError) as caught:
            run_probe.probe(BINARY, GAME, "nonsense")
        self.assertIn("unknown scenario", str(caught.exception))

    def test_probe_missing_game_rejected(self):
        with self.assertRaises(ValueError) as caught:
            run_probe.probe(BINARY, "/nonexistent/qlie-game", "config-volume")
        self.assertIn("game directory", str(caught.exception))

    def test_black_frame_detection_thresholds(self):
        self.assertEqual(run_probe.classify_black([1.0, 4.99, 5.0, 40.0]), [True, True, False, False])

    def test_stable_window_grouping(self):
        windows = run_probe.stable_windows(["a", "a", "b", "b", "b", "a"])
        self.assertEqual(windows, [(0, 2), (2, 5)])

    @needs_probe_evidence
    def test_config_scroll_probe(self):
        result = run_probe.main([
            "--binary", BINARY, "--game", GAME,
            "--scenario", "config-scroll", "--out", tempfile.mkdtemp(prefix="cfg-scroll-")])
        self.assertEqual(result, 0, "config-scroll probe must pass")

    def test_stable_cover_window_semantics(self):
        def report(windows, rebuild):
            return {"windows": windows, "rebuild_window": rebuild}

        # A stable window that ends before the rebuild cannot cover it, even
        # when it is far longer than the rebuild (title screen before load).
        prefix = {"start": 0, "end": 600, "digest": "x", "mean": 80.0}
        self.assertFalse(run_probe.has_stable_cover_window(
            report([prefix], {"start": 3000, "end": 3150})))
        # Covering the last rebuild frame in a non-black window passes.
        cover = {"start": 3040, "end": 3120, "digest": "x", "mean": 116.8}
        self.assertTrue(run_probe.has_stable_cover_window(
            report([prefix, cover], {"start": 2996, "end": 3104})))
        # A window stopping one frame short of the rebuild end does not cover it.
        short = {"start": 3040, "end": 3103, "digest": "x", "mean": 116.8}
        self.assertFalse(run_probe.has_stable_cover_window(
            report([short], {"start": 2996, "end": 3104})))
        # A zero-width rebuild has no end frame to cover.
        self.assertFalse(run_probe.has_stable_cover_window(
            report([cover], {"start": 5, "end": 5})))
        # A black window is not a cover (boot frames).
        black = {"start": 0, "end": 40, "digest": "x", "mean": 0.0}
        self.assertFalse(run_probe.has_stable_cover_window(
            report([black], {"start": 10, "end": 20})))
        self.assertFalse(run_probe.has_stable_cover_window(report([cover], None)))

    def test_load_assertions_fail_without_engine_markers(self):
        report = {"frames": [40, 80], "black_frames": [40, 80], "windows": [],
                  "rebuild_window": None,
                  "object_set": {"saved": [], "restored": []}}
        assertions = {entry["name"]: entry for entry in run_probe.load_window_assertions(report)}
        self.assertFalse(assertions["load-window-no-black"]["pass"])
        self.assertIn("markers missing", assertions["load-window-no-black"]["detail"])
        self.assertFalse(assertions["load-window-cover"]["pass"])
        self.assertFalse(assertions["load-object-set"]["pass"])
        self.assertIn("saved-object-set missing",
                      assertions["load-object-set"]["detail"])

    def test_load_assertions_fail_when_begin_outruns_captures(self):
        report = {"frames": [40, 80], "black_frames": [], "windows": [],
                  "rebuild_window": {"start": 900, "end": 980},
                  "object_set": {"saved": ["object/1"], "restored": ["object/1"],
                                 "saved_kinds": ["img"], "restored_kinds": ["img"]}}
        assertions = {entry["name"]: entry for entry in run_probe.load_window_assertions(report)}
        self.assertFalse(assertions["load-window-no-black"]["pass"])
        self.assertIn("past the last capture", assertions["load-window-no-black"]["detail"])

    def test_png_unknown_filter_rejected(self):
        def chunk(tag, payload):
            return (struct.pack(">I", len(payload)) + tag + payload
                    + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

        width = height = 2
        rows = b"".join(bytes([9]) + bytes([1, 2, 3]) * width for _ in range(height))
        data = (b"\x89PNG\r\n\x1a\n"
                + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(rows))
                + chunk(b"IEND", b""))
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "bad-filter.png")
            with open(path, "wb") as handle:
                handle.write(data)
            with self.assertRaises(ValueError) as caught:
                run_probe.read_png(path)
            self.assertIn("unsupported png filter 9", str(caught.exception))

    def test_pixel_out_of_bounds_rejected(self):
        image = (2, 2, 3, bytes([10, 20, 30] * 4))
        self.assertEqual(run_probe.pixel(image, 1, 1), (10, 20, 30))
        for x, y in ((-1, 0), (0, -1), (2, 0), (0, 2)):
            with self.subTest(point=(x, y)):
                with self.assertRaises(ValueError):
                    run_probe.pixel(image, x, y)

    def test_read_canvas_png_rejects_other_sizes(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "small.png")
            baselines.write_png(path, 16, 12, (0, 0, 0))
            with self.assertRaises(run_probe.ProbeUnavailable) as caught:
                run_probe.read_canvas_png(path)
            self.assertIn("16x12", str(caught.exception))

    def test_capture_dir_drops_stale_frames(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("frame.png", "frame-000050.png", "keep.png"):
                with open(os.path.join(root, name), "wb") as handle:
                    handle.write(b"x")
            run_probe.prepare_capture_dir(root)
            self.assertEqual(sorted(os.listdir(root)), ["keep.png"])

    def test_prepare_out_dir_drops_stale_report(self):
        with tempfile.TemporaryDirectory() as root:
            stale = os.path.join(root, "report.json")
            with open(stale, "w", encoding="utf-8") as handle:
                handle.write('{"scenario": "stale"}')
            run_probe.prepare_out_dir(root)
            self.assertEqual(os.listdir(root), [])

    def test_pacing_log_parses_hyphen_and_fractional_phase(self):
        log = "\n".join([
            "qlie-save-blocking phase=thumbnail-encode ms=12 frame=frame",
            "qlie-save-blocking phase=capture ms=7.5 frame=frame",
            "qlie-save-blocking phase=capture ms=7 frame=frame",
            "qlie-save-pool phase=restore.begin ms=3.25 thread=worker",
            "[INFO] qlie-save-pool phase=parse ms=4 thread=worker",
        ])
        blocking, pool = run_probe.parse_pacing_log(log)
        self.assertEqual([entry["phase"] for entry in blocking],
                         ["thumbnail-encode", "capture", "capture"])
        self.assertEqual([entry["ms"] for entry in blocking], [12, 7.5, 7])
        self.assertEqual(pool,
                         [{"phase": "restore.begin", "ms": 3.25, "thread": "worker"},
                          {"phase": "parse", "ms": 4, "thread": "worker"}])

    def test_save_slots_lists_isolated_state(self):
        with tempfile.TemporaryDirectory() as root:
            save_dir = os.path.join(root, "qlie", "game", "save")
            os.makedirs(save_dir)
            self.assertEqual(run_probe.save_slots(root), [])
            slot = os.path.join(save_dir, "savedata0.svd")
            with open(slot, "wb") as handle:
                handle.write(b"slot")
            self.assertEqual(run_probe.save_slots(root), [slot])

    def test_run_headless_passes_data_dir_and_times_out(self):
        with tempfile.TemporaryDirectory() as root:
            args_file = os.path.join(root, "args.txt")
            binary = os.path.join(root, "fake-crysirror")
            with open(binary, "w", encoding="utf-8") as handle:
                handle.write(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > {args_file}\n")
            os.chmod(binary, 0o755)
            state = os.path.join(root, "state")
            track = os.path.join(root, "track.json")
            with open(track, "w", encoding="utf-8") as handle:
                handle.write("[]")
            run_probe.run_headless(binary, root, 10, track,
                                   os.path.join(root, "frames"), None, state, timeout=30)
            with open(args_file, encoding="utf-8") as handle:
                argv = handle.read().split()
            self.assertIn("--data-dir", argv)
            self.assertEqual(argv[argv.index("--data-dir") + 1], state)

            slow = os.path.join(root, "slow-crysirror")
            with open(slow, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\nsleep 5\n")
            os.chmod(slow, 0o755)
            with self.assertRaises(RuntimeError) as caught:
                run_probe.run_headless(slow, root, 10, track,
                                       os.path.join(root, "frames"), None, state, timeout=0.2)
            self.assertIn("exceeded", str(caught.exception))

    def test_probe_font_env_override_and_size_limit(self):
        with tempfile.TemporaryDirectory() as root:
            big = os.path.join(root, "big.ttc")
            small = os.path.join(root, "small.ttc")
            with open(big, "wb") as handle:
                handle.truncate(run_probe.PROBE_FONT_LIMIT + 1)
            with open(small, "wb") as handle:
                handle.write(b"font")
            previous = os.environ.get("QLIE_PROBE_FONT")
            try:
                os.environ["QLIE_PROBE_FONT"] = big
                self.assertIsNone(run_probe.probe_font())
                os.environ["QLIE_PROBE_FONT"] = small
                self.assertEqual(run_probe.probe_font(), small)
            finally:
                if previous is None:
                    os.environ.pop("QLIE_PROBE_FONT", None)
                else:
                    os.environ["QLIE_PROBE_FONT"] = previous


@needs_probe_evidence
class TestSymptomAnchorsRed(unittest.TestCase):
    def test_config_volume_fill_progress(self):
        report = probe("config-volume")
        self.assertTrue(run_probe.assert_fill_progress(report))

    def test_load_window_no_black(self):
        report = probe("load-window")
        begin = (report.get("rebuild_window") or {}).get("start")
        self.assertIsNotNone(begin, "rebuild_window missing from report")
        black_after = [frame for frame in report["black_frames"] if frame >= begin]
        self.assertEqual(black_after, [], "no black frame from the load trigger onward")
        self.assertTrue(run_probe.has_stable_cover_window(report))

    def test_load_restores_object_set(self):
        report = probe("load-object-set")
        self.assertTrue(run_probe.object_set_superset(report))

    def test_save_blocking_budget(self):
        report = probe("save-blocking")
        self.assertIsNotNone(run_probe.SAVE_BLOCKING_BUDGET_MS)
        self.assertLessEqual(max(entry["ms"] for entry in report["blocking_frames"]),
                             run_probe.SAVE_BLOCKING_BUDGET_MS)


class TestBaselines(unittest.TestCase):
    def test_selftest_three_states(self):
        self.assertEqual(baselines.main(["--selftest"]), 0)

    def test_cli_requires_explicit_store(self):
        # A default store inside the repository would commit game frames (D7).
        with tempfile.TemporaryDirectory() as root:
            frame = os.path.join(root, "frame.png")
            baselines.write_png(frame, 4, 4, (0, 0, 0))
            with self.assertRaises(SystemExit) as caught:
                baselines.main(["check", "--scenario", "load-window", "--frame", frame])
            self.assertEqual(caught.exception.code, 2)
            with self.assertRaises(SystemExit) as caught:
                baselines.main(["record", "--scenario", "load-window", "--frame", frame])
            self.assertEqual(caught.exception.code, 2)

    def test_record_check_roundtrip_and_manifest_contract(self):
        with tempfile.TemporaryDirectory() as root:
            store = os.path.join(root, "store")
            frame = os.path.join(root, "frame.png")
            baselines.write_png(frame, 16, 12, (10, 20, 30))
            baselines.record(store, "load-window", frame,
                             [{"name": "row0", "rect": [0, 0, 15, 11]}])
            self.assertEqual(baselines.check(store, "load-window", frame), [])
            with open(os.path.join(store, "manifest.json"), encoding="utf-8") as handle:
                manifest = json.load(handle)
            entry = manifest["load-window"]
            self.assertEqual(set(entry), {"frame", "sha256", "regions"})
            self.assertEqual(entry["frame"], "load-window.png")
            self.assertEqual(len(entry["sha256"]), 64)
            region = entry["regions"][0]
            self.assertEqual(set(region), {"name", "rect", "expect"})
            self.assertEqual(len(region["expect"]), 5)  # 4 corners + center
            self.assertEqual(region["expect"][0], {"point": [0, 0], "rgb": [10, 20, 30]})

    def test_check_detects_frame_mismatch(self):
        with tempfile.TemporaryDirectory() as root:
            store = os.path.join(root, "store")
            frame_a = os.path.join(root, "a.png")
            frame_b = os.path.join(root, "b.png")
            baselines.write_png(frame_a, 16, 12, (10, 20, 30))
            baselines.write_png(frame_b, 16, 12, (200, 100, 50))
            baselines.record(store, "load-window", frame_a,
                             [{"name": "row0", "rect": [0, 0, 15, 11]}])
            failures = baselines.check(store, "load-window", frame_b)
            self.assertTrue(any("sha256 mismatch" in failure for failure in failures))
            self.assertTrue(any("region row0" in failure for failure in failures))

    def test_missing_baseline_is_named_failure(self):
        with tempfile.TemporaryDirectory() as root:
            store = os.path.join(root, "store")  # not recorded yet
            frame = os.path.join(root, "frame.png")
            baselines.write_png(frame, 4, 4, (0, 0, 0))
            self.assertEqual(baselines.check(store, "load-window", frame),
                             ["missing baseline: load-window"])
            baselines.record(store, "other-scenario", frame)
            self.assertEqual(baselines.check(store, "load-window", frame),
                             ["missing baseline: load-window"])
            self.assertEqual(
                baselines.main(["check", "--store", store, "--scenario", "load-window",
                                "--frame", frame]), 1)


if __name__ == "__main__":
    unittest.main()
