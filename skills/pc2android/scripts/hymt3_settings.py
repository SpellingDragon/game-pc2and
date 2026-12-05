"""Hy-MT3 defaults: config file precedence, model download chain, worker auto-tune.

Three jobs, all resolved at call time so a caller (or a test) can point
``PC2ANDROID_HOME`` at a temporary directory and get a fresh answer:

* ``load_settings`` / ``resolve_settings`` -- flag > config file > automatic default.
* ``ensure_model_chain`` -- cached model, else ModelScope, else HuggingFace.
* ``autotune_workers`` -- measure two worker counts, keep the faster one.

The default localization/target-language values are owned by ``studio_options``
(00-catalog); this module reads them instead of repeating the literals.

``pc2android.py`` imports this module, so nothing here may import ``pc2android``:
the production downloader is a self-contained monitored curl call.
"""
import json
import math
import os
import shutil
import subprocess
import time
from pathlib import Path, PurePosixPath

import studio_options

CONFIG_FILE_NAME = 'config.json'
MODEL_SOURCES = (
    'https://modelscope.cn/models/Tencent-Hunyuan/Hy-MT3-1.8B-GGUF/resolve/master/Hy-MT3-1.8B-Q4_K_M.gguf',
    'https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/main/Hy-MT3-1.8B-Q4_K_M.gguf',
)
HYMT3_MODEL_NAME = PurePosixPath(MODEL_SOURCES[0]).name
HYMT3_MODEL_SIZE = 1348432160
MINIMUM_FREE_BYTES = 2 * HYMT3_MODEL_SIZE

# Config file sections and the keys each one accepts.
CONFIG_SECTIONS = (
    ('hymt3', ('model', 'server', 'cache', 'workers', 'limit', 'model_url', 'target_language',
               'localization_source', 'pivot_language')),
    ('toolchain', ('sdk', 'java_home', 'gradle')),
)
# JSON type per key: an integer for _INT_KEYS, a string for every other key;
# anything else is rejected rather than coerced.
_INT_KEYS = ('workers', 'limit')
# Keys whose value must be one of a fixed set.
_ENUM_KEYS = {'localization_source': ('auto', 'none', 'workbook', 'hymt3')}

REMEDIATION = []


def record_remediation(message):
    REMEDIATION.append(message)
    print(f'[remediation] {message}', flush=True)


class ModelDownloadError(RuntimeError):
    """No source produced a Hy-MT3 model file of the expected size."""


def pc2android_home(home=None):
    """Resolve the toolchain home now, never at import time."""
    if home is not None:
        return Path(home).expanduser()
    return Path(os.environ.get('PC2ANDROID_HOME') or (Path.home() / '.pc2android')).expanduser()


def config_path(home=None):
    return pc2android_home(home) / CONFIG_FILE_NAME


def baseline_workers():
    return max(1, min(16, math.ceil((os.cpu_count() or 1) * 0.6)))


def default_model_path(home=None):
    return pc2android_home(home) / 'hymt3' / HYMT3_MODEL_NAME


def _valid(section, key, value):
    if key in _INT_KEYS:
        ok = isinstance(value, int) and not isinstance(value, bool)
    else:
        ok = isinstance(value, str)
    if not ok:
        expected = 'an integer' if key in _INT_KEYS else 'a string'
        record_remediation(
            f'ignored {CONFIG_FILE_NAME} {section}.{key}: expected {expected}, got {type(value).__name__}')
        return False
    if key in _ENUM_KEYS and value not in _ENUM_KEYS[key]:
        record_remediation(
            f'ignored {CONFIG_FILE_NAME} {section}.{key}: expected one of {list(_ENUM_KEYS[key])}, '
            f'got {value!r}')
        return False
    return True


def load_settings(home=None):
    """Read ``config.json``; a missing, unreadable or malformed file yields ``{}``."""
    path = config_path(home)
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        record_remediation(f'ignored unreadable {CONFIG_FILE_NAME} at {path}: {error}')
        return {}
    if not isinstance(raw, dict):
        record_remediation(f'ignored {CONFIG_FILE_NAME} at {path}: the top level must be an object')
        return {}
    settings = {}
    for section, keys in CONFIG_SECTIONS:
        values = raw.get(section)
        if values is None:
            continue
        if not isinstance(values, dict):
            record_remediation(f'ignored {CONFIG_FILE_NAME} section {section}: expected an object')
            continue
        for key in values:
            if key not in keys:
                record_remediation(f'ignored {CONFIG_FILE_NAME} {section}.{key}: unknown key')
        kept = {key: values[key] for key in keys if key in values and _valid(section, key, values[key])}
        if kept:
            settings[section] = kept
    return settings


_MISSING = object()


def _flag(args, name):
    """argparse sentinel: ``None`` means the flag was not given.

    ``parse_args`` writes the resolved value back onto the namespace for later
    readers and keeps the raw flag under ``_explicit_<name>``, so a second
    resolve at run time still sees the sentinel instead of the written-back
    value.
    """
    raw = getattr(args, '__dict__', {}).get('_explicit_' + name, _MISSING)
    return raw if raw is not _MISSING else getattr(args, name, None)


def resolve_settings(args, settings):
    """Merge flag > config file > automatic default into the runtime keys."""
    settings = settings if isinstance(settings, dict) else {}
    hymt3 = settings.get('hymt3')
    hymt3 = hymt3 if isinstance(hymt3, dict) else {}

    def pick(name, key, default):
        explicit = _flag(args, name)
        if explicit is not None:
            return explicit
        if key in hymt3:
            return hymt3[key]
        return default

    model = pick('hymt3_model', 'model', None)
    cache = pick('hymt3_cache', 'cache', None)
    workers = pick('hymt3_workers', 'workers', baseline_workers())
    limit = pick('hymt3_limit', 'limit', None)
    return {
        'model': Path(model).expanduser() if model is not None else default_model_path(),
        'server': pick('hymt3_server', 'server', None),
        'cache': Path(cache).expanduser() if cache is not None else None,
        'workers': int(workers),
        'workers_explicit': _flag(args, 'hymt3_workers') is not None or 'workers' in hymt3,
        'limit': int(limit) if limit is not None else None,
        'model_url': pick('hymt3_model_url', 'model_url', None),
        'target_language': pick('target_language', 'target_language', studio_options.DEFAULT_TARGET_LANGUAGE),
        'localization_source': pick(
            'localization_source', 'localization_source', studio_options.DEFAULT_LOCALIZATION),
        'pivot_language': pick('hymt3_pivot', 'pivot_language', None),
    }


def _curl_download(url, destination):
    """Production downloader: one monitored curl run, retried by curl itself."""
    curl = shutil.which('curl')
    if not curl:
        raise RuntimeError('curl is required for downloads. Install curl and retry.')
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    print(f'Downloading {url}', flush=True)
    result = subprocess.run(
        [curl, '-fL', '--retry', '3', '--connect-timeout', '30', '--progress-bar',
         '-o', str(destination), url],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    if result.returncode != 0:
        destination.unlink(missing_ok=True)
        raise RuntimeError(f'Download failed: {url}: {result.stdout[-1000:]}')


def ensure_model_chain(destination, sources, *, free_bytes=None, downloader=None):
    """Return ``destination`` holding a usable model.

    An existing file with the bundled model's name must match its size; an
    explicitly named custom model (e.g. the 30B GGUF selected with
    ``--hymt3-model``) is trusted as-is. Downloading the bundled chain is only
    attempted when the bundled model itself is missing or incomplete.
    """
    destination = Path(destination)
    custom = destination.name != HYMT3_MODEL_NAME
    if destination.is_file():
        if custom or destination.stat().st_size == HYMT3_MODEL_SIZE:
            return destination
    elif custom:
        raise ModelDownloadError(f'指定的模型文件不存在：{destination}')
    if free_bytes is not None and free_bytes < MINIMUM_FREE_BYTES:
        raise ModelDownloadError(
            f'磁盘空间不足：需要至少 {MINIMUM_FREE_BYTES} 字节（2 × 模型 {HYMT3_MODEL_SIZE} 字节），'
            f'当前可用 {free_bytes} 字节。请清理磁盘后重试。')
    download = downloader or _curl_download
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + '.part')
    tried = []
    for url in sources:
        partial.unlink(missing_ok=True)
        try:
            download(url, partial)
        except Exception as error:  # noqa: BLE001 — any source failure falls through to the next one
            tried.append(f'{url} ({error})')
            partial.unlink(missing_ok=True)
            record_remediation(f'hymt3 model source failed, trying the next one: {url}: {error}')
            continue
        size = partial.stat().st_size if partial.is_file() else 0
        if size != HYMT3_MODEL_SIZE:
            tried.append(f'{url} ({size} 字节，期望 {HYMT3_MODEL_SIZE} 字节)')
            partial.unlink(missing_ok=True)
            record_remediation(
                f'hymt3 model source returned {size} bytes, expected {HYMT3_MODEL_SIZE}: {url}')
            continue
        os.replace(partial, destination)
        return destination
    partial.unlink(missing_ok=True)
    raise ModelDownloadError(
        f'无法获取 Hy-MT3 模型（期望 {HYMT3_MODEL_SIZE} 字节）。已试源：{tried}。'
        f'请检查网络，或在 {CONFIG_FILE_NAME} 配置 hymt3.model_url 后重试。')


def autotune_workers(probe, baseline, *, budget_s=60.0, clock=time.monotonic):
    """Measure ``baseline`` and ``baseline // 2`` workers, keep the faster one.

    ``probe(workers)`` returns rows per second. Ties go to the smaller worker
    count, an exhausted budget keeps the best result so far, and a probe that
    raises falls back to ``baseline`` so the pipeline keeps running.
    """
    baseline = int(baseline)
    started = clock()
    best, best_rate = baseline, None
    for workers in (baseline, max(1, baseline // 2)):
        if best_rate is not None and clock() - started >= budget_s:
            record_remediation(f'hymt3 auto-tune: workers={best} (budget {budget_s}s exhausted)')
            return best
        try:
            rate = probe(workers)
        except Exception as error:  # noqa: BLE001 — a broken probe must not stop the pipeline
            record_remediation(
                f'hymt3 auto-tune: probe failed at workers={workers} ({error}); using baseline {baseline}')
            return baseline
        if best_rate is None or rate > best_rate or (rate == best_rate and workers < best):
            best, best_rate = workers, rate
    record_remediation(f'hymt3 auto-tune: workers={best} ({best_rate} rows/s vs baseline {baseline})')
    return best
