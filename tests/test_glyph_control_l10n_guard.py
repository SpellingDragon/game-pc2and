import hashlib
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / 'skills' / 'pc2android' / 'scripts'
def _resolve_change_dir():
    active = REPO_ROOT / 'openspec' / 'changes' / 'zero-named-open-m1'
    if active.is_dir():
        return active
    archived = REPO_ROOT / 'openspec' / 'changes' / 'archive' / '2026-12-14-zero-named-open-m1'
    if archived.is_dir():
        return archived
    return active


CHANGE_DIR = _resolve_change_dir()
RUNTIME_EVIDENCE_PATH = CHANGE_DIR / 'acceptance' / 'runtime-evidence.tsv'
CANONICAL_RUNTIME_EVIDENCE_HEADER = (
    'engine',
    'source_sha',
    'artifact_sha',
    'installed_sha',
    'audio',
    'engine_gaps',
    'verdict',
    'notes',
)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import krkr_localization  # noqa: E402
import localization_table  # noqa: E402
import pc2android  # noqa: E402
import think_leak  # noqa: E402
from tests import test_zero_open_gate  # noqa: E402


def crysirror_root():
    env = os.environ.get('CRYSIRROR_SOURCE')
    if env:
        return Path(env)
    for candidate in (Path.home() / '.pc2android' / 'crysirror', REPO_ROOT.parent / 'crysirror'):
        if (candidate / 'crates' / 'crysirror-krkr').is_dir() and (candidate / 'crates' / 'crysirror-srpgstudio').is_dir():
            return candidate
    raise unittest.SkipTest('CRYSIRROR_SOURCE unavailable for glyph control guard audit')


def extract_rust_fn_body(source_text, fn_name):
    match = re.search(rf'\bfn\s+{re.escape(fn_name)}\b', source_text)
    if not match:
        return ''
    start = source_text.find('{', match.end())
    if start < 0:
        return ''
    depth = 0
    for index in range(start, len(source_text)):
        ch = source_text[index]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                return source_text[start:index + 1]
    return ''


def check_engine_glyph_control_guard(
    krkr_natives,
    willplus_vm,
    krkr_tests,
    willplus_tests,
    *,
    layer_draw_text='layer_draw_text',
):
    """Shared 09.3 gate verifying krkr/willplus control-glyph filtering and multiline contract."""
    errors = []
    krkr_body = extract_rust_fn_body(krkr_natives, layer_draw_text)
    if not krkr_body:
        errors.append('krkr:missing-layer_draw_text')
    else:
        if 'multiline Layer.drawText' not in krkr_body:
            errors.append('krkr:missing-multiline-rejection')
        if 'is_control' not in krkr_body:
            errors.append('krkr:missing-control-filter')

    willplus_layout_body = extract_rust_fn_body(willplus_vm, 'layout_glyphs')
    if not willplus_layout_body:
        errors.append('willplus:missing-layout_glyphs')
    elif 'is_control' not in willplus_layout_body:
        errors.append('willplus:layout_glyphs-missing-control-filter')

    willplus_ruby_body = extract_rust_fn_body(willplus_vm, 'with_ruby')
    if not willplus_ruby_body:
        errors.append('willplus:missing-with_ruby')
    elif 'is_control' not in willplus_ruby_body:
        errors.append('willplus:with_ruby-missing-control-filter')

    ctrl_test_re = re.compile(r'\\x08|\\u\{0*8\}')
    if not ctrl_test_re.search(krkr_tests):
        errors.append('krkr:missing-0x08-regression-test')
    if not ctrl_test_re.search(willplus_tests):
        errors.append('willplus:missing-0x08-regression-test')
    return errors


def evaluate_krkr_feedback_evidence(manifest_path):
    """Validate unified runtime-evidence.tsv binding for KiriKiri feedback sample."""
    path = Path(manifest_path)
    if not path.is_file():
        return ['missing-runtime-evidence-manifest']
    lines = [line for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
    if len(lines) < 2:
        return ['empty-runtime-evidence-manifest']
    header = lines[0].split('\t')
    errors = []
    if tuple(header[:len(CANONICAL_RUNTIME_EVIDENCE_HEADER)]) != CANONICAL_RUNTIME_EVIDENCE_HEADER:
        errors.append('invalid-runtime-evidence-header')

    base_errors = test_zero_open_gate.evaluate_runtime_evidence_bound(path, 'krkr')
    errors.extend(base_errors)

    found = None
    for line in lines[1:]:
        cols = line.split('\t')
        if cols[0] == 'krkr':
            found = cols
            break
    if found is None:
        errors.append('missing-krkr-runtime-evidence-row')
        return list(dict.fromkeys(errors))
    if len(found) < len(CANONICAL_RUNTIME_EVIDENCE_HEADER):
        errors.append('malformed-krkr-evidence-row')
        return list(dict.fromkeys(errors))

    row = dict(zip(CANONICAL_RUNTIME_EVIDENCE_HEADER, found))
    hex64 = re.compile(r'^[0-9a-f]{64}$')
    for field in ('source_sha', 'artifact_sha', 'installed_sha'):
        value = row.get(field, '').strip()
        if not hex64.match(value):
            errors.append(f'invalid-{field}')
    if row.get('artifact_sha', '').strip() != row.get('installed_sha', '').strip():
        errors.append('artifact-installed-sha-mismatch')
    if row.get('audio', '').strip() != 'non-silent':
        errors.append('audio-not-verified')
    if row.get('engine_gaps', '').strip() != '0':
        errors.append('nonzero-engine-gaps')
    verdict = row.get('verdict', '').strip().lower()
    notes = row.get('notes', '').strip()
    if verdict != 'pass':
        errors.append('invalid-verdict')
    if not notes:
        errors.append('missing-notes')
    detail = f'{notes} {verdict} {row.get("audio", "")}'.lower()
    if 'invalid positioned glyph' in detail or 'fail' in detail or 'crash' in detail:
        errors.append('crash-recorded-in-evidence')
    return list(dict.fromkeys(errors))


class TestGlyphControlL10nGuard(unittest.TestCase):
    # ---- 09.1: HY-MT3 control character & structured leak guard ----

    def test_hymt3_guard_accepts_clean_dialogue_with_newlines(self):
        cases = [
            ('「おはようございます、先生。」', '「早上好，老师。」', True),
            ('一行目の台詞です。\n二行目の台詞です。', '第一行台词。\n第二行台词。', True),
            ('「大丈夫ですか？\u3000立てますか？」', '「您没事吧？能站起来吗？」', False),
            ('注：これはゲーム内の張り紙だ。', '注：这是游戏里的告示。', False),
        ]
        for source, target, exact_nl in cases:
            cleaned, issues = pc2android.hymt3_validation_issues(
                source, target, 'zh-Hans', exact_newlines=exact_nl,
            )
            self.assertEqual([], issues, f'clean translation rejected: {target!r} -> {issues}')
            self.assertEqual(target, cleaned)
        _, ctrl_issues = pc2android.hymt3_validation_issues(
            '確認の台詞です。', '}  \x08oxed{', 'zh-Hans', exact_newlines=False,
        )
        self.assertIn(
            'control_char',
            [code for code, _ in ctrl_issues],
            'hymt3_validation_issues must report named control_char issue on 0x08',
        )

    def test_hymt3_guard_rejects_control_chars_boxed_and_json_leaks(self):
        bad_cases = [
            ('確認の台詞です。', '}  \x08oxed{'),
            ('確認の台詞です。', ']  确认台词。]  \x08oxed{'),
            ('確認の台詞です。', '正常译文\x00隐含空字节'),
            ('確認の台詞です。', '正常译文\x0c换页控制符'),
            ('確認の台詞です。', ']'),
            ('確認の台詞です。', '] 输出：['),
            ('確認の台詞です。', '] 提示：仅展示用户可见的文本内容，其余内容按原JSON结构保留。] 输出：['),
            ('確認の台詞です。', ']  （注：译文严格遵循日文原文结构，仅保留用户可见的对话内容）'),
            ('確認の台詞です。', ']  ✨ 翻译完成 ✨ （输出仍为原数组等长 JSON 字符串数组） ```json ['),
            ('確認の台詞です。', '第一句”， “第二句”， “第三句”， “第四句”，'),
        ]
        for source, bad_target in bad_cases:
            with self.subTest(bad_target=bad_target):
                _, issues = pc2android.hymt3_validation_issues(
                    source, bad_target, 'zh-Hans', exact_newlines=False,
                )
                self.assertTrue(
                    issues,
                    f'HY-MT3 validation failed to reject corrupted output: {bad_target!r}',
                )
        self.assertTrue(
            think_leak.detect(']  （注：译文严格遵循日文原文结构）', '確認の台詞です。').leaked,
            'think_leak.detect must catch inline parenthesized translator meta notes',
        )

    # ---- 09.2: localization_table & krkr_localization write-back control-char gate ----

    def test_l10n_adapters_pass_clean_workbook_and_override(self):
        self.assertTrue(
            hasattr(localization_table, 'has_forbidden_control_chars'),
            'localization_table must expose shared has_forbidden_control_chars guard',
        )
        self.assertFalse(localization_table.has_forbidden_control_chars('干净的中文台词。\n第二行'))
        self.assertTrue(localization_table.has_forbidden_control_chars('}  \x08oxed{'))
        self.assertEqual('干净的中文台词。', krkr_localization._sanitize('干净的中文台词。'))
        self.assertEqual('第一行[r]第二行', krkr_localization._sanitize('第一行\n第二行'))
        updated, changed = krkr_localization.apply_script(
            'scene.ks',
            'テスト原文[p]\n',
            {'krkr:scene.ks#0': ('テスト原文', '干净的中文台词。')},
        )
        self.assertEqual(1, changed)
        self.assertEqual('干净的中文台词。[p]\n', updated)

        saved_rem = list(localization_table.REMEDIATION)
        try:
            localization_table.REMEDIATION.clear()
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / 'game.bin').write_bytes(b'clean-game-bytes')
                build = f'aoi:{"a" * 64}'
                table = localization_table.LocalizationTable(
                    engine='aoi',
                    build=build,
                    entries=[
                        localization_table.TableEntry('aoi:line:1', 'テスト原文', '干净的中文台词。'),
                    ],
                )
                result = localization_table.write_override_artifact(root, table, engine='aoi')
                self.assertEqual(1, result['rows'])
                self.assertEqual([], localization_table.REMEDIATION)
                parsed = localization_table.read_override_artifact(root / localization_table.OVERRIDE_NAME)
                self.assertEqual('干净的中文台词。', parsed.entries[0].target)
        finally:
            localization_table.REMEDIATION[:] = saved_rem

    def test_l10n_adapters_block_control_chars_in_table_and_override(self):
        for bad in ('}  \x08oxed{', '正常文本\x08退格', '含空字符\x00文本', '含C1控制\x85文本'):
            with self.subTest(bad=bad):
                self.assertIsNone(
                    krkr_localization._sanitize(bad),
                    f'krkr_localization._sanitize leaked control char: {bad!r}',
                )
        updated, changed = krkr_localization.apply_script(
            'scene.ks',
            '壊れた原文[p]\n',
            {'krkr:scene.ks#0': ('壊れた原文', '}  \x08oxed{')},
        )
        self.assertEqual(0, changed, 'apply_script must reject control-char translation')
        self.assertEqual('壊れた原文[p]\n', updated, 'apply_script must preserve original KAG line on bad target')
        self.assertNotIn('\x08', updated)

        saved_rem = list(localization_table.REMEDIATION)
        try:
            localization_table.REMEDIATION.clear()
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / 'game.bin').write_bytes(b'clean-game-bytes')
                build = f'aoi:{"b" * 64}'
                table = localization_table.LocalizationTable(
                    engine='aoi',
                    build=build,
                    entries=[
                        localization_table.TableEntry('aoi:line:1', '壊れた原文', '}  \x08oxed{'),
                        localization_table.TableEntry('aoi:line:2', '正常な原文', '正常的中文台词。'),
                    ],
                )
                result = localization_table.write_override_artifact(root, table, engine='aoi')
                self.assertEqual(1, result['rows'], 'control-char target must be dropped from override artifact')
                raw = (root / localization_table.OVERRIDE_NAME).read_text(encoding='utf-8')
                self.assertNotIn('\x08', raw)
                self.assertNotIn('oxed{', raw)
                self.assertTrue(
                    any('control' in msg.lower() for msg in localization_table.REMEDIATION),
                    f'write_override_artifact must record named control-char remediation: {localization_table.REMEDIATION!r}',
                )
        finally:
            localization_table.REMEDIATION[:] = saved_rem

    # ---- 09.3: CrySirror engine-side GlyphRun control-char guard (zero shared crate diff) ----

    def test_krkr_and_willplus_filter_control_glyphs_without_crash(self):
        root = crysirror_root()
        krkr_natives = (root / 'crates' / 'crysirror-krkr' / 'src' / 'natives.rs').read_text(encoding='utf-8')
        willplus_vm = (root / 'crates' / 'crysirror-willplus' / 'src' / 'vm.rs').read_text(encoding='utf-8')
        krkr_tests = '\n'.join(
            p.read_text(encoding='utf-8')
            for p in sorted((root / 'crates' / 'crysirror-krkr' / 'tests').glob('*.rs'))
        )
        willplus_tests = '\n'.join(
            p.read_text(encoding='utf-8')
            for p in sorted((root / 'crates' / 'crysirror-willplus' / 'tests').glob('*.rs'))
        )
        errors = check_engine_glyph_control_guard(
            krkr_natives,
            willplus_vm,
            krkr_tests,
            willplus_tests,
            layer_draw_text='layer_draw_text',
        )
        self.assertEqual([], errors, f'engine glyph control guard failed: {errors}')

    def test_krkr_draw_text_still_rejects_multiline_error(self):
        clean_krkr = (
            'fn layer_draw_text() {\n'
            '    if text.contains(["\\n", "\\r"]) { return Err("multiline Layer.drawText"); }\n'
            '    let text: String = text.chars().filter(|c| !c.is_control() || *c == \'\\t\').collect();\n'
            '}\n'
        )
        clean_willplus = (
            'pub(crate) fn layout_glyphs() {\n'
            '    let clean: String = text.chars().filter(|c| !c.is_control()).collect();\n'
            '}\n'
            'pub(crate) fn with_ruby() {\n'
            '    let chars: Vec<char> = reading.chars().filter(|c| !c.is_control()).collect();\n'
            '}\n'
        )
        clean_krkr_test = 'fn test_backspace() { let s = "\\x08"; }'
        clean_willplus_test = 'fn test_backspace() { let s = "\\u{0008}"; }'
        self.assertEqual(
            [],
            check_engine_glyph_control_guard(clean_krkr, clean_willplus, clean_krkr_test, clean_willplus_test),
        )

        no_multiline = clean_krkr.replace('multiline Layer.drawText', 'other')
        self.assertIn(
            'krkr:missing-multiline-rejection',
            check_engine_glyph_control_guard(no_multiline, clean_willplus, clean_krkr_test, clean_willplus_test),
        )

        no_krkr_ctrl = clean_krkr.replace('is_control', 'is_ascii')
        self.assertIn(
            'krkr:missing-control-filter',
            check_engine_glyph_control_guard(no_krkr_ctrl, clean_willplus, clean_krkr_test, clean_willplus_test),
        )

        no_layout_ctrl = clean_willplus.replace('!c.is_control()', 'true', 1)
        self.assertIn(
            'willplus:layout_glyphs-missing-control-filter',
            check_engine_glyph_control_guard(clean_krkr, no_layout_ctrl, clean_krkr_test, clean_willplus_test),
        )

        no_ruby_ctrl = (
            'pub(crate) fn layout_glyphs() {\n'
            '    let clean: String = text.chars().filter(|c| !c.is_control()).collect();\n'
            '}\n'
            'pub(crate) fn with_ruby() {\n'
            '    let chars: Vec<char> = reading.chars().collect();\n'
            '}\n'
        )
        self.assertIn(
            'willplus:with_ruby-missing-control-filter',
            check_engine_glyph_control_guard(clean_krkr, no_ruby_ctrl, clean_krkr_test, clean_willplus_test),
        )

        self.assertIn(
            'krkr:missing-0x08-regression-test',
            check_engine_glyph_control_guard(clean_krkr, clean_willplus, 'fn empty() {}', clean_willplus_test),
        )
        self.assertIn(
            'willplus:missing-0x08-regression-test',
            check_engine_glyph_control_guard(clean_krkr, clean_willplus, clean_krkr_test, 'fn empty() {}'),
        )

    # ---- 09.4: KiriKiri feedback sample end-to-end runtime-evidence binding ----

    def test_krkr_feedback_runtime_evidence_bound(self):
        self.assertTrue(callable(pc2android.stage_crysirror_game))
        errors = evaluate_krkr_feedback_evidence(RUNTIME_EVIDENCE_PATH)
        self.assertEqual([], errors, f'KiriKiri feedback runtime evidence not bound: {errors}')

    def test_krkr_feedback_rejects_unbound_or_crashing_evidence(self):
        sha = hashlib.sha256(b'qualified-krkr').hexdigest()
        header = '\t'.join(CANONICAL_RUNTIME_EVIDENCE_HEADER)
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / 'good.tsv'
            good.write_text(
                f'{header}\n'
                f'krkr\t{sha}\t{sha}\t{sha}\tnon-silent\t0\tpass\tseal_094_10 ok\n',
                encoding='utf-8',
            )
            self.assertEqual([], evaluate_krkr_feedback_evidence(good))
            self.assertEqual([], test_zero_open_gate.evaluate_runtime_evidence_bound(good, 'krkr'))

            swapped_header = Path(tmp) / 'swapped-header.tsv'
            swapped_header.write_text(
                'engine\tsource_sha\tartifact_sha\tinstalled_sha\tengine_gaps\taudio\tverdict\tnotes\n'
                f'krkr\t{sha}\t{sha}\t{sha}\t0\tnon-silent\tpass\tok\n',
                encoding='utf-8',
            )
            self.assertIn('invalid-runtime-evidence-header', evaluate_krkr_feedback_evidence(swapped_header))

            short_header = Path(tmp) / 'short-header.tsv'
            short_header.write_text(
                'engine\tsource_sha\tartifact_sha\tinstalled_sha\taudio\tengine_gaps\n'
                f'krkr\t{sha}\t{sha}\t{sha}\tnon-silent\t0\n',
                encoding='utf-8',
            )
            self.assertIn('invalid-runtime-evidence-header', evaluate_krkr_feedback_evidence(short_header))

            bad_sha = Path(tmp) / 'bad-sha.tsv'
            bad_sha.write_text(
                f'{header}\n'
                f'krkr\t{"1" * 64}\t{"2" * 64}\t{"3" * 64}\tnon-silent\t0\tpass\tok\n',
                encoding='utf-8',
            )
            self.assertIn('artifact-installed-sha-mismatch', evaluate_krkr_feedback_evidence(bad_sha))

            silent_audio = Path(tmp) / 'silent-audio.tsv'
            silent_audio.write_text(
                f'{header}\n'
                f'krkr\t{sha}\t{sha}\t{sha}\tsilent\t0\tpass\tok\n',
                encoding='utf-8',
            )
            self.assertTrue(
                any('audio' in e for e in evaluate_krkr_feedback_evidence(silent_audio)),
                'silent audio must be rejected',
            )

            bad_crash = Path(tmp) / 'bad-crash.tsv'
            bad_crash.write_text(
                f'{header}\n'
                f'krkr\t{sha}\t{sha}\t{sha}\tnon-silent\t0\tfail\tI/O: invalid positioned glyph\n',
                encoding='utf-8',
            )
            crash_errors = evaluate_krkr_feedback_evidence(bad_crash)
            self.assertIn('crash-recorded-in-evidence', crash_errors)
            self.assertIn('invalid-verdict', crash_errors)


if __name__ == '__main__':
    unittest.main()
