"""05.2 fork integration contract: five adapter branches share one launch surface.

Read-only over the integration checkout (`CRYSIRROR_SOURCE`, default
`/tmp/wt-integration`): no game runs, no cargo build. The frozen anchors in
`openspec/changes/unsupported-engines/changes/05-integration/acceptance/closure.tsv`
name these two cases: an explicit `CRYSIRROR_SOURCE` that is missing fails, and
an unset variable with the default tree absent is a named skip recorded as a
gap (the quality contract's "显式 fail 或具名 skip" rule).

Symbols and paths below were read from the integration tree at 691147fe on
2026-12-06; none are guessed. The merge target is the fork's
`fork-main-integration` line, falling back to `upstream/main` when that ref is
absent from the checkout; the resolved ref appears in every assertion message.
"""
import os
import re
import subprocess
import unittest
from pathlib import Path

SOURCE_ENV = 'CRYSIRROR_SOURCE'
DEFAULT_SOURCE = Path('/tmp/wt-integration')

# (detector module / crate suffix, Rust crate path in the launch registry)
ADAPTERS = (
    ('bishop', 'crysirror_bishop'),
    ('aoi', 'crysirror_aoi'),
    ('srpgstudio', 'crysirror_srpgstudio'),
    ('artemis', 'crysirror_artemis'),
    ('pasture', 'crysirror_pasture'),
)

# Shared crates the fork integration must not touch (same list as the adapter
# leaf guards, e.g. 06.1's zero-diff gate).
SHARED_CRATES = (
    'crates/crysirror-core',
    'crates/crysirror-runtime',
    'crates/crysirror-text',
    'crates/crysirror-lua',
    'crates/crysirror-resource',
    'crates/crysirror-image',
    'crates/crysirror-audio',
    'crates/crysirror-video',
    'crates/crysirror-formats-arc',
)

# M2 ADR-3 pre-approves the shared non-layout control-character filter and its
# contract test; every other shared-crate diff against the baseline stays red.
APPROVED_SHARED_CHANGES = frozenset({
    'crates/crysirror-text/src/lib.rs',
    'crates/crysirror-text/tests/glyph_control.rs',
})

BASE_CANDIDATES = ('fork-main-integration', 'upstream/main')

# Engines whose client config the launch loader validates itself. Three of the
# five branches exist in the merged tree: srpgstudio parses its Config inside
# its adapter (crates/crysirror-srpgstudio/src/adapter.rs:138) and pasture at
# adapter.rs:552, so launch never sees theirs. Assert the three that exist
# rather than inventing two branches the tree does not have.
LAUNCH_CONFIG_BRANCHES = (
    'crysirror_aoi::adapter::Config',
    'crysirror_artemis::adapter::Config',
    'crysirror_bishop::adapter::Config',
)


def source_tree(case):
    override = os.environ.get(SOURCE_ENV)
    tree = Path(override) if override else DEFAULT_SOURCE
    if not tree.is_dir():
        if override:
            case.fail(f'{SOURCE_ENV}={tree} is not a directory')
        # The quality contract allows a named skip when the fixture is absent
        # (documented gap), while an explicit override must fail if broken.
        case.skipTest(
            f'{SOURCE_ENV} unset and default {tree} missing: '
            'fork integration contract unverified (named gap)')
    return tree


def read(case, tree, relative):
    path = tree / relative
    if not path.is_file():
        case.fail(f'{relative} missing under {tree}')
    return path.read_text(encoding='utf-8')


def git(case, tree, *args):
    result = subprocess.run(
        ['git', '-C', str(tree), *args], capture_output=True, text=True)
    if result.returncode != 0:
        case.fail(
            f'git {" ".join(args)} failed in {tree} '
            f'({result.returncode}): {result.stderr.strip()}')
    return result.stdout


class TestForkIntegration(unittest.TestCase):
    def test_fork_integration_registers_all_adapters(self):
        tree = source_tree(self)
        core = read(self, tree, 'crates/crysirror-launch/src/core.rs')
        detect = read(self, tree, 'crates/crysirror-launch/src/detect.rs')
        cargo = read(self, tree, 'Cargo.toml')

        adapter_registry = re.search(
            r'pub fn adapter_registry\(\) -> Result<AdapterRegistry> \{.*?\n\}',
            core, re.DOTALL)
        self.assertIsNotNone(
            adapter_registry, 'adapter_registry() not declared in launch core.rs')
        registry_body = adapter_registry.group(0)

        for engine, krate in ADAPTERS:
            with self.subTest(adapter=engine):
                register = f'{krate}::adapter::register(&mut registry)?;'
                self.assertTrue(
                    register in registry_body,
                    f'{engine} registry line missing from adapter_registry(): {register}')
                self.assertIsNotNone(
                    re.search(rf'(?m)^mod {engine};$', detect),
                    f'{engine} detector module not declared in detect.rs')
                self.assertIsNotNone(
                    re.search(rf'\b{engine}::detect\(\s*dir\b', detect),
                    f'{engine} detector never dispatched on the game dir')
                directory = f'crates/crysirror-{engine}'
                self.assertTrue(
                    f'"{directory}",' in cargo,
                    f'{engine} crate missing from [workspace] members: {directory}')
                dependency = f'crysirror-{engine} = {{ path = "{directory}" }}'
                self.assertTrue(
                    dependency in cargo,
                    f'{engine} crate missing from [workspace.dependencies]: {dependency}')

        for branch in LAUNCH_CONFIG_BRANCHES:
            with self.subTest(config=branch):
                line = (f'serde_json::from_value::<{branch}>'
                        '(c.config.clone())?.validate()?;')
                self.assertTrue(
                    line in core,
                    f'{branch} validation branch missing from load_project')

    def test_shared_crates_untouched(self):
        tree = source_tree(self)
        if git(self, tree, 'rev-parse', '--is-inside-work-tree').strip() != 'true':
            self.fail(f'{tree} is not a git working tree')

        base_ref = None
        base_sha = None
        for candidate in BASE_CANDIDATES:
            probe = subprocess.run(
                ['git', '-C', str(tree), 'rev-parse', '--verify', '--quiet',
                 f'{candidate}^{{commit}}'],
                capture_output=True, text=True)
            if probe.returncode == 0:
                base_ref, base_sha = candidate, probe.stdout.strip()
                break
        if base_ref is None:
            self.fail(
                f'no baseline ref in {tree} '
                f'(tried {", ".join(BASE_CANDIDATES)})')

        # A pathspec that names no directory yields an empty diff no matter
        # what changed; require the shared crates to exist before trusting it.
        for crate in SHARED_CRATES:
            with self.subTest(crate=crate):
                self.assertTrue(
                    (tree / crate).is_dir(),
                    f'{crate} missing under {tree}; '
                    'the zero-diff pathspec would be vacuous')

        head_sha = git(self, tree, 'rev-parse', 'HEAD').strip()
        changed = git(
            self, tree, 'diff', '--name-only', f'{base_ref}...HEAD', '--',
            *SHARED_CRATES)
        unexpected = [
            path for path in changed.splitlines()
            if path.strip() and path.strip() not in APPROVED_SHARED_CHANGES
        ]
        self.assertEqual(
            [], unexpected,
            f'shared crates changed in {tree} against {base_ref} '
            f'({base_sha[:12]}...{head_sha[:12]}) beyond the M2 ADR-3 approved '
            f'set:\n' + '\n'.join(unexpected) + f'\nfull diff:\n{changed}')


if __name__ == '__main__':
    unittest.main()
