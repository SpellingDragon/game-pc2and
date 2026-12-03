"""Runtime evidence manifest generator (L3 build binding).

Usage:
  runtime_evidence.py --source <engine source archive> --artifact <built APK> \
      --installed <APK pulled back from the device> --out <manifest.tsv>
  runtime_evidence.py --selftest

manifest.tsv rows: role<TAB>absolute-path<TAB>sha256 for source/artifact/installed,
no header row - the format validate.sh runtime-evidence consumes directly.
source is an archive of the engine tree the build actually used - the working
tree after `ensure_crysirror_source` wrote its patches in place, so archive the
tree itself (tar excluding .git and target), not `git archive HEAD`, which
carries none of the uncommitted patches. artifact is the built APK; installed is
the APK pulled back from the device/emulator. artifact and installed must hash
equal - the pair proves the installed build is the tested build. Missing files
and hash mismatches are named failures (exit 1), no manifest is written and a
manifest left at --out by an earlier run is removed.
"""

import argparse
import contextlib
import hashlib
import io
import os
import shutil
import sys
import tempfile

FIELDS = ("source", "artifact", "installed")


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def evaluate(source, artifact, installed):
    """Return ({(path, sha256) per field}, named failures)."""
    digests = {}
    failures = []
    for field, path in (("source", source), ("artifact", artifact), ("installed", installed)):
        if os.path.isfile(path):
            digests[field] = (path, sha256_file(path))
        else:
            failures.append(f"missing file for {field}: {path}")
    if not failures and digests["artifact"][1] != digests["installed"][1]:
        failures.append("artifact/installed sha256 mismatch: "
                        f"{digests['artifact'][1]} != {digests['installed'][1]}")
    return digests, failures


def build_manifest(source, artifact, installed, out):
    digests, failures = evaluate(source, artifact, installed)
    if failures:
        for failure in failures:
            print(f"FAIL {failure}", file=sys.stderr)
        # A manifest from an earlier run must not survive a failed binding:
        # evidence readers key on file presence.
        if os.path.exists(out):
            os.remove(out)
        return 1
    with open(out, "w", encoding="utf-8") as handle:
        for field in FIELDS:
            path, digest = digests[field]
            handle.write(f"{field}\t{os.path.abspath(path)}\t{digest}\n")
    print(f"PASS runtime evidence: {out}")
    for field in FIELDS:
        print(f"{field:<8} {digests[field][1]}")
    return 0


def selftest():
    """Verify four states on temp files: match PASS, mismatch FAIL, missing FAIL,
    and a stale manifest from an earlier run removed by the failed binding."""
    states = []
    with tempfile.TemporaryDirectory(prefix="qlie-runtime-") as root:
        source = os.path.join(root, "source.tar")
        artifact = os.path.join(root, "app.apk")
        installed_ok = os.path.join(root, "installed-ok.apk")
        installed_bad = os.path.join(root, "installed-bad.apk")
        with open(source, "w", encoding="utf-8") as handle:
            handle.write("engine source archive\n")
        with open(artifact, "w", encoding="utf-8") as handle:
            handle.write("apk bytes v1\n")
        shutil.copyfile(artifact, installed_ok)
        with open(installed_bad, "w", encoding="utf-8") as handle:
            handle.write("apk bytes v2\n")

        manifest_ok = os.path.join(root, "manifest-ok.tsv")
        manifest_bad = os.path.join(root, "manifest-bad.tsv")
        manifest_missing = os.path.join(root, "manifest-missing.tsv")
        # Simulate an earlier successful binding left behind.
        with open(manifest_missing, "w", encoding="utf-8") as handle:
            handle.write("field\tpath\tsha256\nstale\t/tmp/stale\tdeadbeef\n")
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            code_ok = build_manifest(source, artifact, installed_ok, manifest_ok)
            code_bad = build_manifest(source, artifact, installed_bad, manifest_bad)
            code_missing = build_manifest(source, artifact,
                                          os.path.join(root, "no-such.apk"),
                                          manifest_missing)

        rows = {}
        if os.path.isfile(manifest_ok):
            with open(manifest_ok, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
            for line in lines:
                field, path, digest = line.split("\t")
                rows[field] = digest
        match_state = (code_ok == 0 and set(rows) == set(FIELDS)
                       and rows["artifact"] == rows["installed"]
                       and rows["source"] == sha256_file(source))
        states.append(("matching pair PASS", match_state))
        states.append(("mismatched pair FAIL",
                       code_bad != 0 and not os.path.exists(manifest_bad)))
        states.append(("missing file FAIL",
                       code_missing != 0
                       and "missing file for installed" in sink.getvalue()))
        states.append(("failed binding drops stale manifest",
                       code_missing != 0 and not os.path.exists(manifest_missing)))
    passed = True
    for name, okay in states:
        print(f"{'PASS' if okay else 'FAIL'} selftest: {name}")
        passed = passed and okay
    return 0 if passed else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return selftest()
    parser = argparse.ArgumentParser(description="QLIE runtime evidence manifest generator")
    parser.add_argument("--source", required=True,
                        help="archive of the engine working tree the build used "
                             "(tar of the tree, not git archive HEAD)")
    parser.add_argument("--artifact", required=True, help="built APK")
    parser.add_argument("--installed", required=True, help="APK pulled back from the device")
    parser.add_argument("--out", required=True, help="manifest.tsv output path")
    parsed = parser.parse_args(args)
    return build_manifest(parsed.source, parsed.artifact, parsed.installed, parsed.out)


if __name__ == "__main__":
    sys.exit(main())
