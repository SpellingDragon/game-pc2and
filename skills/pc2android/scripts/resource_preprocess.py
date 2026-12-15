"""Resource format adaptation for the pc2and build stage.

Contract: skills/pc2android/README.md 「数据与本地化」 (资源预处理归属 pc2and
构建期) — formats outside the CrySirror-supported whitelist are converted to a
whitelisted format during packaging with a mature open-source tool; the engine
never grows a decoder for one game's resource format. Conversions and kept
decisions are recorded next to the build, so the list is reproducible.

Policy — same path, same name, different content: a converted asset keeps its
relative path and filename and only its bytes are replaced, so every engine-side
name lookup stays unchanged. The conversion mapping is recorded in the report
(TSV: source path, action, tool, target format).

Provenance (verified against the CrySirror checkout, 2026-12):
- Image decode is content-first: crates/crysirror-image/src/formats.rs:293-338,
  with the `image::guess_format` fallback at :326 and its proof test at :360-372
  (a `wrong.jpg` holding PNG bytes decodes). The registry whitelist is
  crates/crysirror-image/src/lib.rs:272-277. `.jfif` is a JPEG-content alias
  consumed through that fallback; converting it would only inflate size.
- Audio probing is pure content: symphonia-core 0.5.5 probe.rs:312-318 ignores
  the extension hint. The native opus module is
  crates/crysirror-audio/src/lib.rs:31; the decode set is the symphonia/rodio
  feature list in crates/crysirror-audio/Cargo.toml:25.
- Fonts are consumed natively: WOFF/WOFF2 via magic dispatch
  (crates/crysirror-text/src/webfont.rs:16-22, entry src/dynamic.rs:36, runtime
  crates/crysirror-runtime/src/font_resources.rs:7-9; Tyrano `@font-face`
  accepts `.woff/.woff2`, crates/crysirror-tyrano/src/vm.rs:884-902), TTC via
  `ttf_parser::fonts_in_collection`
  (crates/crysirror-siglus-integrated/src/native_vm/text_render.rs:382,:2580).
  There is no font converter and no fontTools dependency. Siglus's own
  discovery gate `is_supported_font_path` (:2628-2636) accepts only
  ttf|otf|ttc; that is an engine-side concern, not a pc2and conversion trigger.
- Video has no whitelist target in CrySirror (no consumer): kept untouched,
  reason `no-whitelist-target`, never an error, never handed to a tool.

Everything else (engine data, scripts, archives) is ignored and is not counted
as an error. Conversions use ffmpeg only, resolved as
`os.environ.get('PC2A_FFMPEG') or shutil.which('ffmpeg')`; a build that needs a
conversion without ffmpeg fails closed with a named error.
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

# crysirror-image registry extensions (lib.rs:272-277) plus the .jfif
# JPEG-content alias consumed by the content fallback (formats.rs:326).
IMAGE_EXTENSIONS = frozenset({
    'png', 'jpg', 'jpeg', 'bmp', 'dds', 'tga', 'webp', 'gif', 'tif', 'tiff',
    'pnm', 'ppm', 'pgm', 'pbm', 'ico', 'hdr', 'jfif',
})
# symphonia/rodio feature list (crysirror-audio/Cargo.toml:25) plus the native
# opus decoder (crysirror-audio/src/lib.rs:31).
AUDIO_EXTENSIONS = frozenset({'wav', 'ogg', 'oga', 'opus', 'mp3', 'flac'})
# WOFF/WOFF2 magic dispatch (crysirror-text/src/webfont.rs:16-22) and TTC via
# ttf_parser::fonts_in_collection (siglus text_render.rs:382).
FONT_EXTENSIONS = frozenset({'ttf', 'otf', 'ttc', 'woff', 'woff2'})
# No CrySirror consumer yet: kept as-is, never converted (README 「引擎行为基准」).
VIDEO_EXTENSIONS = frozenset({
    'avi', 'mpg', 'mpeg', 'm1v', 'm2v', 'wmv', 'mov', 'mp4', 'm4v', 'mkv',
    'webm', 'rmvb', 'rm', 'flv', '3gp', 'asf',
})
# ffmpeg-backed converters: extension -> (kind, output suffix, codec args).
AUDIO_CONVERSIONS = frozenset({'aif', 'aiff', 'wma', 'ape', 'm4a', 'aac', 'au', 'caf'})
IMAGE_CONVERSIONS = frozenset({'avif', 'jxl'})
# Conversion entry points implemented in the sibling pc2android.py; each name is
# checked against that source by `conversion_binding`.
NAMED_CONVERTERS = frozenset({'transcode_aoi_iv50_movies'})
STDERR_TAIL_LINES = 5


def resolve_ffmpeg():
    """Converter executable: explicit override first, then PATH."""
    return os.environ.get('PC2A_FFMPEG') or shutil.which('ffmpeg')


def _conversion(extension):
    if extension in AUDIO_CONVERSIONS:
        return 'audio', '.flac', ('-map_metadata', '-1', '-bitexact', '-c:a', 'flac'), 'flac'
    if extension in IMAGE_CONVERSIONS:
        return 'image', '.png', ('-frames:v', '1'), 'png'
    return None


def _defined_in_pc2android(name):
    source = Path(__file__).with_name('pc2android.py')
    if not source.is_file():
        return False
    pattern = re.compile(rf'^def {re.escape(name)}\(', re.MULTILINE)
    return bool(pattern.search(source.read_text(encoding='utf-8')))


def conversion_binding(evidence):
    """Resolve an open-ledger evidence string to a real conversion, or None.

    Accepts an explicit `resource_preprocess:<RULE>:<extension>` token where
    <RULE> is a module extension set containing an extension that `_conversion`
    actually routes, or a leading converter name from NAMED_CONVERTERS that is
    defined as a top-level function in the sibling pc2android.py source.
    """
    text = str(evidence or '').strip()
    if not text:
        return None
    tokens = text.split()
    for token in tokens:
        parts = token.split(':')
        if len(parts) != 3 or parts[0] != 'resource_preprocess':
            continue
        _, rule_name, extension = parts
        rule = globals().get(rule_name) if rule_name.isidentifier() else None
        extension = extension.lower().lstrip('.')
        if isinstance(rule, (set, frozenset)) and extension in rule \
                and _conversion(extension) is not None:
            return f'resource_preprocess:{rule_name}:{extension}'
    leading = tokens[0]
    if leading in NAMED_CONVERTERS and _defined_in_pc2android(leading):
        return leading
    return None


def _convert_in_place(source, relative, tool, kind, suffix, codec_args):
    """Run the converter into a temp beside the target, then swap it in atomically."""
    handle, temporary = tempfile.mkstemp(
        prefix=source.name + '.', suffix=suffix, dir=source.parent)
    os.close(handle)
    temporary = Path(temporary)
    try:
        command = [
            tool, '-v', 'error', '-y', '-i', str(source),
            *codec_args, str(temporary),
        ]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode != 0:
            stderr = result.stderr.decode('utf-8', 'replace').strip()
            tail = ' | '.join(stderr.splitlines()[-STDERR_TAIL_LINES:])
            raise RuntimeError(
                f'ffmpeg failed to convert {kind} asset {relative} with {tool} '
                f'(exit {result.returncode}): {tail}')
        os.replace(temporary, source)
    finally:
        temporary.unlink(missing_ok=True)


def preprocess_assets(root, report_path=None):
    """Convert non-whitelisted media in the staged tree in place, in sorted order."""
    root = Path(root)
    if not root.is_dir():
        raise RuntimeError(f'asset preprocessing root is not a directory: {root}')
    converted = []
    kept_whitelisted = 0
    kept_no_target = []
    ignored = 0
    rows = []
    paths = sorted((path for path in root.rglob('*') if path.is_file()),
                   key=lambda path: path.relative_to(root).as_posix())
    for path in paths:
        relative = path.relative_to(root).as_posix()
        extension = path.suffix[1:].lower() if path.suffix else ''
        conversion = _conversion(extension)
        if conversion is not None:
            kind, suffix, codec_args, note = conversion
            tool = resolve_ffmpeg()
            if not tool:
                raise RuntimeError(
                    f'no ffmpeg to convert {kind} asset {relative}; set PC2A_FFMPEG '
                    'or install ffmpeg in PATH')
            _convert_in_place(path, relative, tool, kind, suffix, codec_args)
            converted.append((relative, tool))
            rows.append((kind, relative, 'converted', tool, note))
        elif extension in IMAGE_EXTENSIONS or extension in AUDIO_EXTENSIONS \
                or extension in FONT_EXTENSIONS:
            kept_whitelisted += 1
        elif extension in VIDEO_EXTENSIONS:
            kept_no_target.append(relative)
            rows.append(('video', relative, 'kept', '', 'no-whitelist-target'))
        else:
            ignored += 1
    report = {
        'converted': converted,
        'kept_whitelisted': kept_whitelisted,
        'kept_no_target': kept_no_target,
        'ignored': ignored,
    }
    if report_path is not None:
        _write_report(Path(report_path), rows)
    return report


def _write_report(path, rows):
    """Deterministic TSV manifest; whitelisted pass-through stays a count only."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = sorted(rows, key=lambda row: row[1])
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        for row in lines:
            handle.write('\t'.join(row) + '\n')


def describe(report):
    """One-line build log summary for record_remediation."""
    return (
        f'asset preprocessing: {len(report["converted"])} converted, '
        f'{report["kept_whitelisted"]} whitelisted, '
        f'{len(report["kept_no_target"])} without a whitelist target, '
        f'{report["ignored"]} ignored')
