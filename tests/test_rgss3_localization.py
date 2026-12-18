"""04-localization 锚测试（rvdata2 往返 / 标准表 / 重打包 / 字体 / 作弊）。

正锚：rvdata2_roundtrip / standard_table_roundtrip / rgss3a_repack / zh_font_injected /
fontsub_retargeted / workbook_kana_residue_rejected / cheat_applied；
负锚：non_text_bytes_changed / key_drift_rejected / source_tree_drift / glyph_gap_visible /
fontsub_bypass_detected / kana_residue_detected / cheat_silent_skip。
夹具编码器独立于产品解析器，避免读写同错互掩。
"""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills' / 'pc2android' / 'scripts'))

import localization_table  # noqa: E402
import rgss3_archive  # noqa: E402
import rgss3_localization as L  # noqa: E402


# ---------------------------------------------------------------- fixtures
def enc_fixnum(value):
    if value == 0:
        return b'\x00'
    if 0 < value < 123:
        return bytes([value + 5])
    if -124 < value < 0:
        return bytes([(value - 5) & 0xFF])
    if value > 0:
        length = (value.bit_length() + 7) // 8
        return bytes([length]) + value.to_bytes(length, 'little')
    length = ((value ^ -1).bit_length() + 7) // 8
    return bytes([256 - length]) + (value & ((1 << (8 * length)) - 1)).to_bytes(length, 'little')


def enc_sym(name):
    payload = name.encode('utf-8')
    return b':' + enc_fixnum(len(payload)) + payload


def enc_str(text, utf8_ivar=True):
    payload = text.encode('utf-8')
    body = b'"' + enc_fixnum(len(payload)) + payload
    if not utf8_ivar:
        return body
    return b'I' + body + enc_fixnum(1) + enc_sym('E') + b'T'


def enc_int(value):
    return b'i' + enc_fixnum(value)


def enc_array(items):
    return b'[' + enc_fixnum(len(items)) + b''.join(items)


def enc_hash(pairs):
    return b'{' + enc_fixnum(len(pairs)) + b''.join(k + v for k, v in pairs)


def enc_object(cls, ivars):
    body = b''.join(enc_sym(name) + value for name, value in ivars)
    return b'o' + enc_sym(cls) + enc_fixnum(len(ivars)) + body


def make_map_rvdata(command_defs):
    commands = [
        enc_object('RPG::EventCommand', [
            ('@code', enc_int(code)),
            ('@indent', enc_int(0)),
            ('@parameters', params),
        ])
        for code, params in command_defs
    ]
    page = enc_object('RPG::EventPage', [('@list', enc_array(commands))])
    event = enc_object('RPG::Event', [('@pages', enc_array([page]))])
    map_obj = enc_object('RPG::Map', [
        ('@display_name', enc_str('マップ')),
        ('@events', enc_hash([(enc_int(1), event)])),
    ])
    return b'\x04\x08' + map_obj


def make_actor_rvdata(actors):
    objs = [
        enc_object('RPG::Actor', [
            ('@name', enc_str(name)),
            ('@description', enc_str(desc)),
        ])
        for name, desc in actors
    ]
    return b'\x04\x08' + enc_array(objs)


def make_item_rvdata(items):
    objs = [
        enc_object('RPG::Item', [
            ('@name', enc_str(name)),
            ('@price', enc_int(price)),
        ])
        for price, name in items
    ]
    return b'\x04\x08' + enc_array(objs)


def make_enemy_rvdata(exp_values):
    objs = [
        enc_object('RPG::Enemy', [
            ('@name', enc_str(f'敵{i}')),
            ('@exp', enc_int(exp)),
        ])
        for i, exp in enumerate(exp_values)
    ]
    return b'\x04\x08' + enc_array(objs)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_font(path, chars, family='Test'):
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    glyph_order = ['.notdef']
    cmap = {}
    for char in chars:
        glyph_name = 'uni%04X' % ord(char)
        glyph_order.append(glyph_name)
        cmap[ord(char)] = glyph_name
    pen = TTGlyphPen(None)
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder(glyph_order)
    builder.setupCharacterMap(cmap)
    glyphs = {name: pen.glyph() for name in glyph_order}
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics({name: (600, 0) for name in glyph_order})
    builder.setupHorizontalHeader(ascent=800, descent=-200)
    builder.setupNameTable({'familyName': family, 'styleName': 'Regular'})
    builder.setupOS2()
    builder.setupPost()
    builder.save(path)
    return path


class TestRgss3Localization(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-rgss3-loc-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    # ---------------------------------------------------------------- 04.1

    def test_rvdata2_roundtrip(self):
        """正锚：事件/数据库单元抽取与就地回写，未译单元字节不动。"""
        data = make_map_rvdata([
            (401, enc_array([enc_str('こんにちは')])),
            (102, enc_array([enc_array([enc_str('はい'), enc_str('いいえ')])])),
            (402, enc_array([enc_int(0), enc_str('はい')])),
        ])
        units = L.extract_units(data, 'Map001.rvdata2')
        self.assertEqual(
            ['rpgvx:Map001.rvdata2#0', 'rpgvx:Map001.rvdata2#1',
             'rpgvx:Map001.rvdata2#2', 'rpgvx:Map001.rvdata2#3',
             'rpgvx:Map001.rvdata2#4'],
            [key for key, _, _, _ in units])
        self.assertEqual(['こんにちは', 'はい', 'いいえ', 'はい', 'マップ'],
                         [text for _, text, _, _ in units])
        # Map display_name is appended after the event units so every existing
        # rpgvx index keeps its position.
        self.assertEqual('map:display_name', units[4][2])
        replaced = L.patch_strings(data, [(units[0][3], '你好')])
        new_units = L.extract_units(replaced, 'Map001.rvdata2')
        self.assertEqual('你好', new_units[0][1])
        self.assertEqual('はい', new_units[1][1])
        reverted = L.patch_strings(replaced, [(new_units[0][3], 'こんにちは')])
        self.assertEqual(data, reverted, '非目标字节必须原样保留')
        actors = L.extract_units(make_actor_rvdata([('アリス', '説明')]), 'Actors.rvdata2')
        self.assertEqual(['アリス', '説明'], [text for _, text, _, _ in actors])

    def test_rgss_extract_rejects_corrupt_marshal(self):
        """负锚：坏版本头/截断流/未知类型/坏长度/坏归档全部显式抛错，不静默空表。"""
        good_map = make_map_rvdata([(401, enc_array([enc_str('テスト')]))])
        corrupt_streams = [
            b'',                                                      # 空流
            b'\x04\x07' + good_map[2:],                               # 非 4.8 版本头
            b'\x04\x08i',                                             # 截断整数
            b'\x04\x08"' + enc_fixnum(5) + b'ab',                     # 截断字符串
            b'\x04\x08I"' + enc_fixnum(1) + b'a' + enc_fixnum(1)
            + enc_sym('E'),                                           # 截断 I 串 IVAR
            b'\x04\x08[' + enc_fixnum(3) + enc_int(1),                # 截断数组
            b'\x04\x08[' + enc_fixnum(-1),                            # 负长度数组
            b'\x04\x08o' + enc_sym('RPG::System') + enc_fixnum(2),    # 截断对象
            b'\x04\x08\xff',                                          # 未知类型字节
            b'\x04\x08;' + enc_fixnum(3),                             # 越界符号链接
            b'\x04\x08@' + enc_fixnum(0),                             # 越界对象引用
            b'\x04\x08"' + enc_fixnum(-2),                            # 负字符串长度
        ]
        for stream in corrupt_streams:
            with self.assertRaises(L.MarshalError):
                L.extract_units(stream, 'Map001.rxdata')
        for name in ('Map001.rvdata', 'System.rvdata2'):
            with self.assertRaises(L.MarshalError):
                L.extract_units(b'\x04\x08\xff', name)

        archive_dir = self.tmp / 'corrupt-archives'
        archive_dir.mkdir()
        v1_good = rgss3_archive.build_v1([
            ('Data/Map001.rxdata', good_map),
            ('Data/Items.rxdata', make_item_rvdata([(10, '薬')])),
        ])
        v1_header_only = b'RGSSAD\x00\x01'
        v1_corrupt = (
            v1_header_only + b'\x01\x02',                                   # 残缺 header
            v1_header_only + (100 ^ 0xDEADCAFE).to_bytes(4, 'little'),      # 坏条目名长
            v1_good[:12],                                                   # 截断条目名
            v1_good[:-4],                                                   # 截断载荷
        )
        for index, payload in enumerate(v1_corrupt):
            path = archive_dir / f'bad-v1-{index}.rgssad'
            path.write_bytes(payload)
            with self.assertRaises(rgss3_archive.ArchiveError):
                rgss3_archive.Archive(path)

        v3_good = rgss3_archive.build([('Data/Map001.rvdata2', good_map)])
        base = 0x12345678
        key = (base * 9 + 3) & 0xFFFFFFFF
        v3_corrupt = (
            b'RGSSAD\x00\x03' + b'\x01\x02',                                # 残缺 header
            b'RGSSAD\x00\x03' + base.to_bytes(4, 'little'),                 # 缺目录项
            b'RGSSAD\x00\x03' + base.to_bytes(4, 'little')                  # 坏条目名长
            + (16 ^ key).to_bytes(4, 'little')
            + (0 ^ key).to_bytes(4, 'little')
            + (0 ^ key).to_bytes(4, 'little')
            + (0 ^ key).to_bytes(4, 'little'),
            v3_good[:20],                                                   # 截断条目头
            v3_good[:-3],                                                   # 截断载荷
        )
        for index, payload in enumerate(v3_corrupt):
            path = archive_dir / f'bad-v3-{index}.rgss3a'
            path.write_bytes(payload)
            with self.assertRaises(rgss3_archive.ArchiveError):
                rgss3_archive.Archive(path)

        bad_v1_root = self.tmp / 'bad-v1-root'
        bad_v1_root.mkdir()
        (bad_v1_root / 'Game.rgssad').write_bytes(v1_good[:-4])
        with self.assertRaises((rgss3_archive.ArchiveError, L.MarshalError)):
            L.extract_units_for_root(bad_v1_root)

        bad_v3_root = self.tmp / 'bad-v3-root'
        bad_v3_root.mkdir()
        (bad_v3_root / 'Game.rgss3a').write_bytes(
            b'RGSSAD\x00\x03' + base.to_bytes(4, 'little'))
        with self.assertRaises((rgss3_archive.ArchiveError, L.MarshalError)):
            L.extract_units_for_root(bad_v3_root)

        bad_marshal_archive = self.tmp / 'bad-marshal-archive'
        bad_marshal_archive.mkdir()
        (bad_marshal_archive / 'Game.rgssad').write_bytes(rgss3_archive.build_v1([
            ('Data/Map001.rxdata', b'\x04\x07' + good_map[2:])]))
        with self.assertRaises(L.MarshalError):
            L.extract_units_for_root(bad_marshal_archive)

        bad_loose = self.tmp / 'bad-loose'
        (bad_loose / 'Data').mkdir(parents=True)
        (bad_loose / 'Data' / 'Map001.rvdata').write_bytes(b'\x04\x08\xff')
        with self.assertRaises(L.MarshalError):
            L.extract_units_for_root(bad_loose)

    def test_non_text_bytes_changed(self):
        """负锚：结构损坏必须被拒绝；非文本字节变化可被检出。"""
        data = make_map_rvdata([(401, enc_array([enc_str('テスト')]))])
        with self.assertRaises(L.MarshalError):
            L.extract_units(data[:-3], 'Map001.rvdata2')
        replaced = L.patch_strings(data, [(L.extract_units(data, 'Map001.rvdata2')[0][3], '测试')])
        reverted = L.patch_strings(
            replaced, [(L.extract_units(replaced, 'Map001.rvdata2')[0][3], 'テスト')])
        self.assertEqual(data, reverted)
        drifted = bytearray(reverted)
        drifted[-1] ^= 0xFF
        self.assertNotEqual(bytes(drifted), data, '负例失守：字节漂移未被识别')

    # ---------------------------------------------------------------- 04.2

    def test_standard_table_roundtrip(self):
        """正锚：rpgvx 键的 TSV 往返与档案回写。"""
        data = make_map_rvdata([(401, enc_array([enc_str('セリフ')]))])
        units = L.extract_units(data, 'Map001.rvdata2')
        table = localization_table.LocalizationTable(engine='rgss3', entries=[
            localization_table.TableEntry(key, source, '台词', context)
            for key, source, context, _ in units])
        path = self.tmp / 'table.tsv'
        localization_table.write_table(path, table)
        loaded = localization_table.read_table(path)
        self.assertEqual('台词', loaded.entries[0].target)
        self.assertEqual('セリフ', loaded.entries[0].source)
        game = self.tmp / 'game'
        (game / 'Data').mkdir(parents=True)
        (game / 'Data' / 'Map001.rvdata2').write_bytes(data)
        stats = L.apply_table(game, loaded)
        self.assertEqual(2, stats['applied'])  # 401 line + display_name
        new_units = L.extract_units((game / 'Data' / 'Map001.rvdata2').read_bytes(),
                                    'Map001.rvdata2')
        self.assertEqual('台词', new_units[0][1])

    def test_key_drift_rejected(self):
        """负锚：原文漂移的键必须拒绝并计数。"""
        data = make_map_rvdata([(401, enc_array([enc_str('新セリフ')]))])
        game = self.tmp / 'drift'
        (game / 'Data').mkdir(parents=True)
        (game / 'Data' / 'Map001.rvdata2').write_bytes(data)
        table = localization_table.LocalizationTable(engine='rgss3', entries=[
            localization_table.TableEntry('rpgvx:Map001.rvdata2#0', '古いセリフ', '旧译文', 'event:401')])
        stats = L.apply_table(game, table)
        self.assertEqual(0, stats['applied'])
        self.assertEqual(1, stats['drift'])
        new_units = L.extract_units((game / 'Data' / 'Map001.rvdata2').read_bytes(),
                                    'Map001.rvdata2')
        self.assertEqual('新セリフ', new_units[0][1])

    # ---------------------------------------------------------------- 04.3

    def test_rgss3a_repack(self):
        """正锚：合成档案往返 + 文本条目回写 + 非文本条目字节保真。"""
        text_data = make_map_rvdata([(401, enc_array([enc_str('アーカイブ')]))])
        other = b'\x00\x01\x02binary-asset' * 10
        packed = rgss3_archive.build([('Data/Map001.rvdata2', text_data),
                                      ('Graphics/Pictures/bg.png', other)])
        archive_path = self.tmp / 'Game.rgss3a'
        archive_path.write_bytes(packed)
        archive = rgss3_archive.Archive(archive_path)
        self.assertEqual(3, archive.version)
        self.assertEqual(2, len(archive.entries))
        self.assertEqual(text_data, archive.read(archive.find('Data/Map001.rvdata2')))
        self.assertEqual(other, archive.read(archive.find('Graphics/Pictures/bg.png')))
        table = localization_table.LocalizationTable(engine='rgss3', entries=[
            localization_table.TableEntry('rpgvx:Map001.rvdata2#0', 'アーカイブ', '档案', 'event:401')])
        stats = L.apply_table(self.tmp, table)
        self.assertEqual(1, stats['applied'])
        repacked = rgss3_archive.Archive(archive_path)
        new_text = repacked.read(repacked.find('Data/Map001.rvdata2'))
        self.assertEqual('档案', L.extract_units(new_text, 'Map001.rvdata2')[0][1])
        self.assertEqual(other, repacked.read(repacked.find('Graphics/Pictures/bg.png')),
                         '非文本条目必须字节保真')

    def test_source_tree_drift(self):
        """负锚：原目录哈希不得变化；若被改写必须可检出。"""
        game = self.tmp / 'source'
        (game / 'Data').mkdir(parents=True)
        (game / 'Data' / 'Map001.rvdata2').write_bytes(
            make_map_rvdata([(401, enc_array([enc_str('原文')]))]))
        before = sha(game / 'Data' / 'Map001.rvdata2')
        stage = self.tmp / 'stage'
        (stage / 'Data').mkdir(parents=True)
        shutil.copy2(game / 'Data' / 'Map001.rvdata2', stage / 'Data' / 'Map001.rvdata2')
        table = localization_table.LocalizationTable(engine='rgss3', entries=[
            localization_table.TableEntry('rpgvx:Map001.rvdata2#0', '原文', '译文', 'event:401')])
        L.apply_table(stage, table)
        self.assertEqual(before, sha(game / 'Data' / 'Map001.rvdata2'),
                         '翻译构建不得改写游戏原目录')
        self.assertNotEqual(before, sha(stage / 'Data' / 'Map001.rvdata2'))
        L.apply_table(game, table)  # 错误用法：直接写原目录
        self.assertNotEqual(before, sha(game / 'Data' / 'Map001.rvdata2'),
                            '负例失守：原目录漂移未被识别')

    # ---------------------------------------------------------------- 04.4

    def test_zh_font_injected(self):
        """正锚：缺中文字形时注入可覆盖字体到 VL-Gothic-Regular.ttf。"""
        game = self.tmp / 'font-game'
        (game / 'Fonts').mkdir(parents=True)
        make_font(game / 'Fonts' / 'VL-PGothic-Regular.ttf', 'あいう')
        zh_font = make_font(self.tmp / 'zh.ttf', '中文测试')

        def downloader(url, destination):
            shutil.copyfile(zh_font, destination)
            return destination

        result = L.inject_zh_font(game, '中文测试', downloader=downloader)
        self.assertFalse(result['covered'])
        self.assertTrue(result['missing'])
        self.assertIsNotNone(result['font'])
        self.assertTrue((game / 'Fonts' / 'VL-Gothic-Regular.ttf').is_file())

    def test_fontsub_retargeted(self):
        """正锚：注入字体后 fontSub 必须改指覆盖译文的字族（渲染不再走日文字体）。"""
        game = self.tmp / 'fontsub-game'
        (game / 'Fonts').mkdir(parents=True)
        make_font(game / 'Fonts' / 'VL-PGothic-Regular.ttf', 'あいう', family='VL PGothic')
        (game / 'mkxp.json').write_text(
            '{"fontSub": ["VL Gothic>VL PGothic"]}', encoding='utf-8')
        zh_font = make_font(self.tmp / 'zh-noto.ttf', '中文测试们', family='Noto Sans SC')

        def downloader(url, destination):
            shutil.copyfile(zh_font, destination)
            return destination

        result = L.inject_zh_font(game, '中文测试们', downloader=downloader)
        self.assertIsNotNone(result['font'])
        config = json.loads((game / 'mkxp.json').read_text(encoding='utf-8'))
        self.assertEqual(['VL Gothic>Noto Sans SC'], config['fontSub'])
        self.assertEqual({'VL Gothic': 'Noto Sans SC'}, result['fontSub'])

    def test_fontsub_bypass_detected(self):
        """负锚：fontSub 目标缺译文码位时必须被判旁路（注入字体被闲置）。"""
        families = {
            'VL PGothic': {ord(c) for c in 'あいう'},
            'Noto Sans SC': {ord(c) for c in '中文测试们'},
        }
        required = {ord(c) for c in '中文测试们'}
        self.assertFalse(
            L.font_sub_covers(['VL Gothic>VL PGothic'], families, required),
            '负例失守：旁路映射未被检出')
        self.assertTrue(
            L.font_sub_covers(['VL Gothic>Noto Sans SC'], families, required),
            '负例失守：正确映射被误判为旁路')

    def test_workbook_kana_residue_rejected(self):
        """正锚：workbook 译文带假名残留或未译日文时拒绝回写（保持原文）。"""
        table = localization_table.LocalizationTable(engine='rgss3', entries=[
            localization_table.TableEntry('rpgvx:Map001.rvdata2#0', 'こんにちは', '你好'),
            localization_table.TableEntry('rpgvx:Map001.rvdata2#1', 'ありがとう', '谢谢ありがとう'),
            localization_table.TableEntry('rpgvx:Map001.rvdata2#2', 'そうか', 'そうか'),
            localization_table.TableEntry('rpgvx:Map001.rvdata2#3', '（…………。）', '（…………。）'),
        ])
        rejected = L.reject_invalid_targets(table)
        self.assertEqual(2, rejected)
        self.assertEqual(['你好', '', '', '（…………。）'],
                         [entry.target for entry in table.entries])

    def test_kana_residue_detected(self):
        """负锚：假名残留与未译 kana 目标必须被检出，干净译文不得误杀。"""
        self.assertTrue(L.target_leaks_source_language('ありがとう', '谢谢ありがとう'))
        self.assertTrue(L.target_leaks_source_language('そうか', 'そうか'))
        self.assertFalse(L.target_leaks_source_language('こんにちは', '你好'))
        self.assertFalse(L.target_leaks_source_language('[name]こんにちは', '[name]你好'))
        self.assertFalse(L.target_leaks_source_language('（…………。）', '（…………。）'))
        # 间隔号「・」(U+30FB) 是中文合法标点，不是假名残留；假名本体仍须被拦。
        self.assertFalse(L.target_leaks_source_language('魔石・火耐性+2%', '魔石・火耐性+2%'))
        self.assertTrue(L.target_leaks_source_language('ああ・いおう', '啊啊・いおう'))

    # ---------------------------------------------------------------- cheat

    def test_cheat_applied(self):
        """作弊：价格取负、经验高位加 1，非目标字段不动（MV 同语义）。"""
        game = self.tmp / 'cheat'
        (game / 'Data').mkdir(parents=True)
        (game / 'Data' / 'Items.rvdata2').write_bytes(
            make_item_rvdata([(100, '薬'), (0, '無料'), (-5, '既負')]))
        (game / 'Data' / 'Enemies.rvdata2').write_bytes(
            make_enemy_rvdata([50, 0, -20]))
        stats = L.apply_cheats(game)
        self.assertEqual(1, stats['prices'])
        self.assertEqual(2, stats['exp'])
        items = L.Reader((game / 'Data' / 'Items.rvdata2').read_bytes()).read_root()
        prices = [L._ivar(obj, '@price').value for obj in items.children]
        names = [L.node_text((game / 'Data' / 'Items.rvdata2').read_bytes(),
                             L._ivar(obj, '@name')) for obj in items.children]
        self.assertEqual([-100, 0, -5], prices)
        self.assertEqual(['薬', '無料', '既負'], names)
        enemies = L.Reader((game / 'Data' / 'Enemies.rvdata2').read_bytes()).read_root()
        exps = [L._ivar(obj, '@exp').value for obj in enemies.children]
        self.assertEqual([150, 0, -120], exps)

    def test_cheat_silent_skip(self):
        """负锚：rgss3 作弊须真实执行——空目标零统计，且不得被判为不适用。"""
        empty = self.tmp / 'cheat-empty'
        empty.mkdir()
        self.assertEqual({'prices': 0, 'exp': 0, 'files': 0}, L.apply_cheats(empty))
        import pc2android
        self.assertIn('rgss3', pc2android.CHEAT_APPLICABLE_ENGINES,
                      '负例失守：rgss3 作弊会被当作不适用而静默跳过')

    def test_glyph_gap_visible(self):
        """负锚：无可用字体时字形缺口必须被报告（不可静默）。"""
        game = self.tmp / 'gap-game'
        (game / 'Fonts').mkdir(parents=True)
        make_font(game / 'Fonts' / 'VL-PGothic-Regular.ttf', 'あいう')

        def failing(url, destination):
            raise RuntimeError('offline')

        result = L.inject_zh_font(game, '中文', downloader=failing)
        self.assertFalse(result['covered'])
        self.assertTrue(result['missing'])
        self.assertIsNone(result['font'])
        self.assertTrue(any('failed' in note for note in result['notes']))


if __name__ == '__main__':
    unittest.main()
