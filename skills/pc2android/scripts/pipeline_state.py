"""Stage-level checkpoints for packaging runs.

One run is an ordered list of stages. Completing a stage records a fingerprint
and its output artifacts; re-running the same command against the same game
(source tree) and options skips finished stages whose artifacts are still
present and unchanged. Completing an earlier stage truncates every later one,
so a checkpoint never stands on a half-rebuilt tree. ``--fresh`` discards the
record (and the caller discards the work directory).

The identity is (source tree, rebuild-relevant options); a changed game file or
option produces a different identity and therefore a cold run.
"""
import hashlib
import json
import os
from pathlib import Path

STATE_NAME = '.pc2android-state.json'
SCHEMA = 1
# Options that do not affect the built artifacts: where the output goes, how the
# run reports itself, and post-build checks.
VOLATILE_OPTIONS = frozenset({
    'out', 'source', 'dry_run', 'keep_work', 'fresh', 'export_workbook',
    'preflight', 'browser',
})


def _jsonable(value):
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return repr(value)


def options_fingerprint(args, extra=None):
    """Hash every rebuild-relevant option, ignoring check/report-only switches."""
    payload = {
        name: _jsonable(value)
        for name, value in vars(args).items()
        if name not in VOLATILE_OPTIONS
    }
    for name, value in (extra or {}).items():
        payload[name] = _jsonable(value)
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def tree_fingerprint(root, *, exclude=frozenset()):
    """Digest of a directory's files by relative path, size and mtime."""
    root = Path(root)
    digest = hashlib.sha256()
    for path in sorted(item for item in root.rglob('*') if item.is_file()):
        relative = path.relative_to(root)
        if any(part in exclude for part in relative.parts):
            continue
        stat = path.stat()
        digest.update(relative.as_posix().encode('utf-8'))
        digest.update(f'{stat.st_size}:{stat.st_mtime_ns}'.encode('ascii'))
    return digest.hexdigest()


class PipelineState:
    """Persisted stage record for one output directory."""

    def __init__(self, path, document):
        self.path = Path(path)
        self.document = document

    @property
    def resumed(self):
        return bool(self.document.get('stages'))

    @classmethod
    def open(cls, out_dir, source, options, *, fresh=False):
        """Load the record for (game tree, options) or start an empty one.

        The game tree is fingerprinted here, so editing any shipped file
        invalidates every stage even though the source path is unchanged.
        """
        path = Path(out_dir) / STATE_NAME
        source_text = str(Path(source).resolve())
        tree = tree_fingerprint(source)
        if fresh:
            path.unlink(missing_ok=True)
        document = None
        if not fresh:
            try:
                loaded = json.loads(path.read_text(encoding='utf-8'))
            except (OSError, ValueError):
                loaded = None
            if (isinstance(loaded, dict) and loaded.get('schema') == SCHEMA
                    and loaded.get('source') == source_text
                    and loaded.get('tree') == tree
                    and loaded.get('options') == options):
                document = loaded
        if document is None:
            document = {'schema': SCHEMA, 'source': source_text, 'tree': tree,
                        'options': options, 'stages': []}
        document.setdefault('stages', [])
        return cls(path, document)

    def stages(self):
        return {stage.get('name'): stage for stage in self.document.get('stages', [])}

    @staticmethod
    def _valid(stage):
        if not stage or not stage.get('done'):
            return False
        for artifact in stage.get('artifacts', []):
            path = Path(artifact.get('path', ''))
            if not path.exists():
                return False
            size = artifact.get('size')
            if size is not None and (not path.is_file() or path.stat().st_size != size):
                return False
        return True

    def can_skip(self, order, name, fingerprint, artifacts):
        """Return True when ``name`` and every predecessor are valid and current."""
        stages = self.stages()
        for earlier in order[:order.index(name)]:
            if not self._valid(stages.get(earlier)):
                return False
        stage = stages.get(name)
        if not self._valid(stage) or stage.get('fingerprint') != fingerprint:
            return False
        recorded = {artifact.get('path') for artifact in stage.get('artifacts', [])}
        return recorded == {str(Path(path).resolve()) for path in artifacts}

    def complete(self, order, name, fingerprint, artifacts):
        """Record a finished stage; everything after it is invalidated."""
        index = order.index(name)
        kept = [
            stage for stage in self.document.get('stages', [])
            if stage.get('name') in order[:index]
        ]
        entries = []
        for path in artifacts:
            item = Path(path).resolve()
            entries.append({
                'path': str(item),
                'size': item.stat().st_size if item.is_file() else None,
            })
        kept.append({'name': name, 'done': True,
                     'fingerprint': fingerprint, 'artifacts': entries})
        self.document['stages'] = kept
        self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_name(self.path.name + '.tmp')
        temporary.write_text(
            json.dumps(self.document, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(temporary, self.path)

    def discard(self):
        self.path.unlink(missing_ok=True)


__all__ = ['PipelineState', 'STATE_NAME', 'options_fingerprint', 'tree_fingerprint']
