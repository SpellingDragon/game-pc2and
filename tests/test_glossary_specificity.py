"""Day-1 red symptom and contract tests for local term discovery specificity.

All fixtures below are synthetic game-style lines; no external game text or
evaluation gold tables are referenced or committed.
"""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import glossary  # noqa: E402


def _synthetic_corpus():
    """Build a deterministic 208-row synthetic VN/RPG corpus.

    Contains:
    - Uniform everyday chatter cycling across 40 distinct everyday sentences so
      naive 6-gram DF enumeration saturates MAX_CANDIDATES (150)
    - Five focused proper nouns (7-14 char kanji compound, katakana with middle
      dot, の-connected place name, 3-char artifact, and a Latin proper noun),
      each appearing with varied left AND right contexts (character-level for
      CJK/kana runs and token/punctuation-level skipping spaces for Latin runs)
    - Fixed repeated system lines with locked boundaries
    """
    everyday_lines = [
        '本当に時間がないけれど大丈夫だよね。普通の状態を確認する。',
        '自分の気持ちは本当にもう大丈夫だった。最後の言葉を探す。',
        '時間が過ぎても本当に大丈夫だと思う。今日の内容を整理する。',
        '普通に自分の言葉で時間を測っていた。全体の予定を調整する。',
        '同じ時間に本当の気持ちを確かめた。最初の理由を説明する。',
        '今日も本当に大丈夫だと自分で頷いた。必要な準備を進める。',
        '大丈夫な状態だから本当に心配はいらない。可能なら今夜話す。',
        '自分の名前や理由を普通の言葉で伝えた。無理のない範囲で動く。',
        '最高の瞬間でも時間だけは普通に流れる。全部の記録を見直す。',
        '彼女の気持ちと同じ意味を本当に理解した。一番大事な話だった。',
        '完全に自分の身体を休める時間が必要だ。次の場面へ切り替える。',
        '最初と最後で同じ気持ちを抱くのは普通だ。明確な答えを待つ。',
        '本当の意味で大丈夫と言える状態は少ない。静かな部屋で考える。',
        '時間の感覚が普通と違う理由を自分で見つけた。別の資料を開く。',
        '全部の言葉が本当に同じ重みを持つわけじゃない。細かい点を見る。',
        '今日も大丈夫かと自分の気持ちに問いかけた。簡単な手順を踏む。',
        '普通の会話でも本当に大切な瞬間が隠れている。短い返事を返す。',
        '身体の状態を見ながら必要な時間を確保する。新しい計画を立てる。',
        '同じ理由で自分の言葉を何度も繰り返した。古い記憶を辿る。',
        '本当に無理がないか最後にもう一度確かめる。詳しい経緯を聞く。',
        '普通の会話や日常の風景を静かに眺める。気持ちの穏やかな午後だった。',
        '全体の状況や個別の事情を順番に確認する。正確な判断を急ぐ。',
        '重要な資料や過去の記録を机の上に並べる。気持ちを整えて検討が続く。',
        '身近な話題や最近の出来事を軽く振り返る。自然な笑顔が戻る。',
        '簡単な方法や確実な手段を冷静に比較する。落ち着いた気持ちで選択を行う。',
        '具体的な手順や細かい条件を丁寧にまとめる。明快な方針を示す。',
        '一般的な意見や標準的な基準を参考に読む。素直な気持ちで結論へ至る。',
        '直接的な表現や率直な感想を素直に伝える。誠実な態度を保つ。',
        '基本的な知識や実用的な技術を日頃磨く。前向きな気持ちで進歩を感じる。',
        '全体的な流れや大まかな構成を素早く掴む。円滑な進行を願う。',
        '現実的な目標や長期的な計画を地道に追う。堅実な気持ちで努力を積む。',
        '日常的な習慣や規則的な生活を大切に守る。健康な毎日を送る。',
        '客観的な視点や多角的な分析を常に心がける。冷静な気持ちで観察を続ける。',
        '積極的な姿勢や前向きな意識を周囲へ広げる。良好な関係を築く。',
        '具体的な事例や明確な根拠を順に提示する。安心な気持ちで理解を得る。',
        '柔軟な対応や迅速な処理で課題を乗り切る。安定した結果を残す。',
        '穏健な提案や穏当な解決を互いに模索する。穏やかな気持ちで合意を目指す。',
        '丁寧な説明や親切な案内で不安を和らげる。安心な環境を整える。',
        '綿密な調査や綿密な確認で誤りを未然に防ぐ。確かな気持ちで成果を出す。',
        '簡潔な報告や明瞭な連絡を欠かさず共有する。円滑な連携を保つ。',
    ]
    # Interleave the first and second halves so uniform everyday words stay
    # genuinely uniform across all sequential blocks instead of pulsing every 20 rows.
    everyday_lines = [
        everyday_lines[idx // 2 if idx % 2 == 0 else 20 + idx // 2]
        for idx in range(len(everyday_lines))
    ]
    left_kanji = (
        '昨日、', '朝に', '皆と', '急ぎ', '実は',
        '昔は', '今は', '次は', '噂の', '遂に',
    )
    right_kanji = (
        'へ向かう', 'の門前で待つ', 'は静かだ', 'を調査する', 'から連絡が来た',
        'に集合する', 'で発見した', 'が封鎖された', 'の地下室', 'を通り抜ける',
    )
    left_kata = (
        '夕暮れ、', '突如', '静かに', '再び', '噂では',
        '遠くに', '間近で', '夜更けに', '広場へ', '壇上に',
    )
    right_kata = (
        'が微笑んだ', 'を呼んだ', 'に相談する', 'と約束した', 'の剣が光る',
        'は立ち止まる', 'から手紙が届く', 'が合図した', 'と再会した', 'を見送った',
    )
    left_conn = (
        '霧の中、', '森から', '地図で', '昔に', '奥には', '遂に', '北側の', '夜道で',
    )
    right_conn = (
        'の奥へ進む', 'を抜けた', 'で迷った', 'に伝わる話', 'の扉を開く', 'が崩れた', 'を照らす', 'から戻った',
    )
    left_item = (
        '解析室で', '祭壇に', '書庫から', '鞄の中に', '光る', '古い', '謎の', '秘蔵の',
    )
    right_item = (
        'の研究記録', 'が起動した', 'を停止させる', 'に鍵がある', 'は古い装置だ', 'の欠片を拾う', 'へ転送する', 'と共鳴した',
    )
    latin_lines = (
        'Silver Crown entered the hall.',
        'Soon Silver Crown, quiet as ever, spoke softly.',
        '"Silver Crown" opened the gate!',
        'Before dawn they met Silver Crown.',
        'Inside: Silver Crown found the crest.',
        'Quietly, (Silver Crown) left the tower.',
        'Suddenly Silver Crown signed the pact?',
        'At dusk they praised Silver Crown!',
    )

    rows = []
    for idx in range(200):
        line = everyday_lines[idx % len(everyday_lines)]
        if idx in (6, 28, 52, 76, 102, 128, 154, 180):
            rows.append('「了解です。確認しました。」')
        if 10 <= idx < 20:
            k = idx - 10
            rows.append(f'{left_kanji[k]}私立星見学園高等部{right_kanji[k]}。{line}')
        elif 40 <= idx < 50:
            k = idx - 40
            rows.append(f'{left_kata[k]}ヴァルプルギス・ナイト{right_kata[k]}。{line}')
        elif 80 <= idx < 88:
            k = idx - 80
            rows.append(f'{left_conn[k]}天狗の回廊跡{right_conn[k]}。{line}')
        elif 120 <= idx < 128:
            k = idx - 120
            rows.append(f'{left_item[k]}星辰盤{right_item[k]}。{line}')
        elif 160 <= idx < 168:
            rows.append(latin_lines[idx - 160])
        else:
            rows.append(line)
    return rows


class TestUnigramBaseline(unittest.TestCase):

    def test_unigram_baseline_separates_common_and_rare_chars(self):
        rows = _synthetic_corpus()
        profile = glossary.unigram_baseline(rows)
        for key in ('total_chars', 'char_tf', 'char_df', 'char_prob', 'char_self_info', 'char_uniformity'):
            self.assertIn(key, profile)
        self.assertGreater(profile['char_self_info']['星'], profile['char_self_info']['本'])
        self.assertGreater(profile['char_self_info']['辰'], profile['char_self_info']['時'])
        self.assertGreater(profile['char_uniformity']['本'], profile['char_uniformity']['辰'])
        # Small corpus (< 40 rows) degrades uniformity smoothly to neutral 0.5
        small_profile = glossary.unigram_baseline(['星辰盤が光る', '星辰盤を拾う'])
        self.assertAlmostEqual(0.5, small_profile['char_uniformity']['星'], places=6)
        # Single-source constants are frozen in 00.1 for downstream leaves
        self.assertEqual(14, glossary.MAX_NGRAM)
        self.assertEqual(14, glossary.HINT_MAX_KANJI_LEN)
        self.assertEqual(150, glossary.MAX_CANDIDATES)
        self.assertEqual(glossary.MAX_CANDIDATES, glossary.TOP_K)
        self.assertEqual('glossary=hybrid-v5', glossary.CACHE_IDENTITY)
        candidates = glossary.frequency_candidates(rows)
        self.assertTrue(all(len(term) >= 2 for term, _ in candidates))

    def test_unigram_baseline_empty_and_whitespace_safe(self):
        for empty in ([], ['', '   ', '「」！？。、']):
            profile = glossary.unigram_baseline(empty)
            self.assertEqual(0, profile['total_chars'])
            self.assertEqual({}, profile['char_tf'])
            self.assertEqual({}, profile['char_uniformity'])
            self.assertEqual([], glossary.frequency_candidates(empty))

    def test_unigram_baseline_rerun_deterministic(self):
        rows = _synthetic_corpus()
        first = glossary.unigram_baseline(rows)
        second = glossary.unigram_baseline(rows)
        self.assertEqual(first, second)


class TestCandidateGeneration(unittest.TestCase):

    def test_long_terms_and_internal_connectors_preserved(self):
        rows = _synthetic_corpus()
        first = glossary.frequency_candidates(rows)
        second = glossary.frequency_candidates(rows)
        self.assertEqual(first, second)
        candidates = dict(first)
        self.assertIn('私立星見学園高等部', candidates)
        self.assertIn('ヴァルプルギス・ナイト', candidates)
        self.assertIn('天狗の回廊跡', candidates)
        self.assertIn('Silver Crown', candidates)

        # >= 40 rows: single-token, inner-stopword, and short-token Latin proper nouns survive cohesion
        latin_rows = ['本当に時間がないけれど大丈夫だよね。普通の状態を確認する。' for _ in range(100)]
        l_ctx = ('At dusk, ', 'Soon ', 'Yesterday ', 'Quietly ', 'Suddenly ',
                 'Inside: ', 'Before dawn ', 'Later, ', 'Finally ', 'Once ')
        r_ctx = (' appeared.', ' echoed!', ' shone brightly.', ' stood firm.', ' arrived.',
                 ' spoke softly.', ' opened the gate.', ' crossed the hall.', ' faded away.', ' remained.')
        for idx in range(10):
            latin_rows[10 + idx] = f'{l_ctx[idx]}Excalibur{r_ctx[idx]}'
            latin_rows[30 + idx] = f'{l_ctx[idx]}Sword of Light{r_ctx[idx]}'
            latin_rows[50 + idx] = f'{l_ctx[idx]}Dr House{r_ctx[idx]}'
        latin_terms = {term for term, _ in glossary.frequency_candidates(latin_rows)}
        for expected_latin in ('Excalibur', 'Sword of Light', 'Dr House'):
            self.assertIn(expected_latin, latin_terms)

        # Large 5000-row script: sublinear long-term floor preserves 7..14 char proper nouns at df=20
        big_rows = [
            '本当に時間がないけれど大丈夫だよね。普通の状態を確認する。' if i % 2 == 0
            else '自分の気持ちは本当にもう大丈夫だった。最後の言葉を探す。'
            for i in range(5000)
        ]
        lk = ('昨日、', '朝に', '皆と', '急ぎ', '実は', '昔は', '今は', '次は', '噂の', '遂に')
        rk = ('へ向かう', 'の門前で待つ', 'は静かだ', 'を調査する', 'から連絡が来た',
              'に集合する', 'で発見した', 'が封鎖された', 'の地下室', 'を通り抜ける')
        for j in range(20):
            big_rows[200 + j] = f'{lk[j % 10]}私立星見学園高等部{rk[(j * 3) % 10]}。'
            big_rows[1500 + j] = f'{lk[(j + 2) % 10]}ヴァルプルギス・ナイト{rk[(j * 7) % 10]}。'
            big_rows[3000 + j] = f'{lk[(j + 4) % 10]}天狗の回廊遺跡{rk[(j * 5) % 10]}。'
        big_terms = {term for term, _ in glossary.frequency_candidates(big_rows)}
        for expected_long in ('私立星見学園高等部', 'ヴァルプルギス・ナイト', '天狗の回廊遺跡'):
            self.assertIn(expected_long, big_terms)

    def test_boundary_particles_and_overlong_runs_bounded(self):
        overlong = '蒼穹聖域幻想魔導書庫管理機構本部'  # 16 chars (> 14)
        rows = [
            f'昨日、{overlong}へ向かった。星辰盤が光る。',
            f'朝に{overlong}を調べた。星辰盤を拾う。',
            '夕方に・星辰・という文字とー星辰の印を見た。',
            '夜に・星辰・という記号とー星辰の紋を見た。',
        ]
        candidates = glossary.frequency_candidates(rows)
        terms = [term for term, _ in candidates]
        # Non-empty precondition prevents trivial empty-return false green
        self.assertGreater(len(terms), 0)
        self.assertIn('星辰盤', terms)
        for term in terms:
            self.assertLessEqual(len(term), glossary.MAX_NGRAM)
            self.assertGreaterEqual(len(term), 2)
            self.assertNotIn(term[0], ('・', 'ー'))
            self.assertNotIn(term[-1], ('・',))
        for forbidden_phrase in ('・星辰', '星辰・', 'ー星辰'):
            self.assertNotIn(forbidden_phrase, terms)
        # Large corpus (>= BLOCK_MIN_ROWS): high-coverage uniform edge chars/tokens are suppressed data-driven
        large_rows = _synthetic_corpus()
        large_terms = [term for term, _ in glossary.frequency_candidates(large_rows)]
        for term in large_terms:
            self.assertLessEqual(len(term), glossary.MAX_NGRAM)
            self.assertGreaterEqual(len(term), 2)
            self.assertNotIn(term[0], ('の', 'は', 'が', 'を', 'に', '・', 'ー'))
            self.assertNotIn(term[-1], ('の', 'は', 'が', 'を', 'に', '・'))


class TestSymptomLocalSpecificity(unittest.TestCase):

    def test_symptom_long_terms_kept_fragments_and_common_words_filtered(self):
        rows = _synthetic_corpus()
        candidates = glossary.frequency_candidates(rows)
        terms = [term for term, _ in candidates]
        # Full 7-14 char proper nouns and focused nouns survive intact
        for expected in ('私立星見学園高等部', 'ヴァルプルギス・ナイト', '天狗の回廊跡', '星辰盤', 'Silver Crown'):
            self.assertIn(expected, terms)
        # Parasitic truncation fragments of the long proper nouns are pruned
        for fragment in ('私立星見学園', '立星見学園高等', '星見学園高等', 'ヴァルプルギス', 'ルギス・ナイト'):
            self.assertNotIn(fragment, terms)
        # Uniform everyday high-frequency words do not crowd out true terms
        top_ten = terms[:10]
        for everyday in ('本当', '時間', '大丈夫', '自分', '気持ち', '普通', '状態', '言葉'):
            self.assertNotIn(everyday, top_ten)
        # Dynamic specificity filtering does not pad out to MAX_CANDIDATES on noisy corpus
        self.assertLess(len(terms), glossary.MAX_CANDIDATES)

    def test_specificity_rejects_fragments_and_uniform_noise(self):
        rows = _synthetic_corpus()
        terms = {term for term, _ in glossary.frequency_candidates(rows)}
        # Uniform everyday words and locked repeated filler sentences are filtered out
        for noise in ('本当', '時間', '大丈夫', '自分', '気持ち', '了解', '確認', '了解です', '確認しました', '星見学園高等', '私立星見学園'):
            self.assertNotIn(noise, terms)
        # Boundary-locked repeated sentence does not kill an independent shorter term inside it (r4 O2)
        o2_rows = ['本当に時間がないけれど大丈夫だよね。' for _ in range(60)]
        for idx in range(4):
            o2_rows[5 + idx] = '「星辰盤起動確認完了」'
        l_s = ('解析室で', '祭壇に', '書庫から', '鞄の中に', '光る', '古い')
        r_s = ('が起動した', 'を拾う', 'は古い', 'に鍵がある', 'と共鳴した', 'の研究')
        for idx in range(6):
            o2_rows[20 + idx] = f'{l_s[idx]}星辰盤{r_s[idx]}。'
        o2_terms = {term for term, _ in glossary.frequency_candidates(o2_rows)}
        self.assertIn('星辰盤', o2_terms)
        self.assertNotIn('星辰盤起動確認完了', o2_terms)

    def test_small_corpus_and_rerun_deterministic(self):
        small_rows = [
            'ハルカ「おはよう」',
            'ハルカ「行くよ」',
            '天狗の廊下で会った',
            '天狗の廊下は長い',
            '天狗が山に現れた',
            '天狗の伝説とは別に天狗を調べた',
        ]
        first = glossary.frequency_candidates(small_rows)
        second = glossary.frequency_candidates(small_rows)
        self.assertEqual(first, second)
        small_terms = dict(first)
        self.assertIn('ハルカ', small_terms)
        self.assertIn('天狗の廊下', small_terms)
        # Independently occurring shorter term coexists with its longer compound
        self.assertIn('天狗', small_terms)
        big = _synthetic_corpus()
        self.assertEqual(glossary.frequency_candidates(big), glossary.frequency_candidates(big))

    def test_no_external_lexicon_imports(self):
        source_path = SCRIPTS / 'glossary.py'
        tree = ast.parse(source_path.read_text(encoding='utf-8'))
        forbidden = {'wordfreq', 'jieba', 'janome', 'fugashi', 'sudachipy', 'spacy', 'nltk'}
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split('.')[0])
        self.assertEqual(set(), imported & forbidden)


class TestHintAndBuild(unittest.TestCase):

    def test_hint_terms_accept_long_and_connected_proper_nouns(self):
        terms = [
            ('私立星見学園高等部', '私立星见学园高等部'),
            ('ヴァルプルギス・ナイト', '瓦尔普吉斯之夜'),
            ('天狗の回廊跡', '天狗回廊遗迹'),
            ('Silver Crown', '银冠'),
        ]
        for source, _ in terms:
            self.assertTrue(glossary.is_hint_term(source), source)
        self.assertEqual(terms, glossary.hint_terms(terms))
        # End-to-end build -> hint_terms preserves discovered long proper nouns
        rows = _synthetic_corpus()
        built, _ = glossary.build(
            rows,
            'hybrid',
            lambda label, contexts: label,
            lambda prompt, max_tokens, schema: (
                '[{"source":"私立星見学園高等部","target":"私立星见学园高等部","keep":true},'
                '{"source":"ヴァルプルギス・ナイト","target":"瓦尔普吉斯之夜","keep":true},'
                '{"source":"天狗の回廊跡","target":"天狗回廊遗迹","keep":true},'
                '{"source":"Silver Crown","target":"银冠","keep":true}]'
            ),
            '简体中文',
        )
        hints = {src for src, _ in glossary.hint_terms(built)}
        for source, _ in terms:
            self.assertIn(source, hints)

    def test_hint_terms_reject_common_stoplist_and_build_fallback_safe(self):
        self.assertFalse(hasattr(glossary, 'PROPER_NOUN_STOPLIST'))
        self.assertFalse(glossary.is_hint_term('星'))
        self.assertFalse(glossary.is_hint_term('hello'))
        self.assertFalse(glossary.is_hint_term('привет'))
        self.assertFalse(glossary.is_hint_term('【】'))
        self.assertFalse(glossary.is_hint_term('蒼穹聖域幻想魔導書庫管理機構本部'))
        for bad_connector in ('・・・', 'ーーー', 'ー・ー', '・アイ', 'アイ・', 'ー星辰', 'Silver  Crown'):
            self.assertFalse(glossary.is_hint_term(bad_connector), bad_connector)

        def failing_label(label, contexts):
            raise RuntimeError('offline')

        def failing_cleaner(prompt, max_tokens, schema):
            raise RuntimeError('cleaner unavailable')

        built, meta = glossary.build(
            ['【ハルカ】おはよう', 'ハルカ「行くよ」', 'ハルカ「待つよ」'],
            'hybrid',
            failing_label,
            failing_cleaner,
            '简体中文',
        )
        sources = {src for src, _ in built}
        # Cleaning failure is caught inside build() and preserves rules terms
        self.assertIn('【ハルカ】', sources)
        self.assertTrue(meta.get('cleaning_failed'))
        self.assertEqual('hybrid', meta['strategy'])

        built_unknown, _ = glossary.build(
            ['【ハルカ】おはよう', 'ハルカ「行くよ」', 'ハルカ「待つよ」'],
            'hybrid',
            lambda label, contexts: label,
            lambda prompt, max_tokens, schema: '[{"source":"不存在","target":"无","keep":true}]',
            '简体中文',
        )
        self.assertNotIn('不存在', {src for src, _ in built_unknown})

    def test_constants_exported_and_build_meta_recorded(self):
        self.assertEqual(14, glossary.MAX_NGRAM)
        self.assertEqual(14, glossary.HINT_MAX_KANJI_LEN)
        self.assertEqual(150, glossary.MAX_CANDIDATES)
        self.assertEqual(glossary.MAX_CANDIDATES, glossary.TOP_K)
        self.assertEqual('glossary=hybrid-v5', glossary.CACHE_IDENTITY)
        rows = _synthetic_corpus()
        _, meta = glossary.build(
            rows,
            'hybrid',
            lambda label, contexts: label,
            lambda prompt, max_tokens, schema: '[]',
            '简体中文',
        )
        self.assertEqual(glossary.MAX_NGRAM, meta['max_ngram'])
        self.assertGreater(meta['unigram_vocab'], 0)
        self.assertIn('raw_candidates', meta)
        self.assertIn('filtered_candidates', meta)

    def test_degenerate_repetitions_same_script_lock_and_self_extending_slices_filtered(self):
        rows = list(_synthetic_corpus())
        # Inject elongated onomatopoeia, self-extending repetition slices, and a
        # same-script truncated fragment whose trailing char is a uniform edge unit
        # alongside a CJK name locked across a script boundary (must survive).
        l_ctx = ('昨日、', '朝に', '皆と', '急ぎ', '実は', '昔は', '今は', '次は', '噂の', '遂に', '夜に', '昼に')
        r_ctx = ('と話す', 'が笑う', 'に聞く', 'を呼ぶ', 'へ行く', 'も来る', 'から届く', 'で待つ', 'の部屋', 'は静か', 'を見る', 'と歩く')
        for idx in range(12):
            rows.append(f'{l_ctx[idx]}星見へるるるるる{r_ctx[idx]}。ぱぽぺぺぺぺ！ぬぬぬ！')
            # Both '碧霄' and '星ぐら' have identical 11/12 (91.7%) right-neighbor ratio
            # and identical right entropy (0.41 > ENTROPY_FLOOR), isolating script-boundary
            # preservation vs same-script truncated-fragment rejection.
            rows.append(f'{l_ctx[idx]}碧霄{"が" if idx == 0 else "さん"}{r_ctx[idx]}。')
            rows.append(f'{l_ctx[idx]}星ぐら{"し" if idx == 0 else "ん"}{r_ctx[idx]}。')
        # Make 'ん' a high-uniformity edge character across the corpus so '星ぐらん'
        # drops at edge filtering while '星ぐら' would otherwise leak as a fragment.
        rows = [row + ('ん' if idx % 3 == 0 else '') for idx, row in enumerate(rows)]
        terms = {term for term, _ in glossary.frequency_candidates(rows)}
        for noise in ('ぬぬ', 'ぬぬぬ', 'るる', 'るるる', 'ぺぺぺ', 'ぽぺ', 'ぽぺぺ', 'ぽぺぺぺ',
                      '星見へるるるる', '星見へるるるるる', '星ぐら'):
            self.assertNotIn(noise, terms, f'noisy repetition or locked fragment leaked: {noise}')
        # Script-boundary lock (CJK '碧霄' followed by Kana 'さ') must remain intact.
        self.assertIn('碧霄', terms)


if __name__ == '__main__':
    unittest.main()
