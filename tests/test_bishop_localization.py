"""09.1e：Bishop（BSXScript 3.3）只读文本抽取。

正锚：bishop_extract_reads_message_block_offsets（夹具合成，离线）；
负锚：bishop_extract_truncated_message_block_fails_by_name。
另加两条具名失败锚（偏移表与消息串数不符、偏移表项与服务串起点不符）与一条
0x1D 站点定位锚——操作码流只用来找站点，不解码任何记录/操作数语义。

夹具编码器（本文件内）独立于产品解析器，手工构造 `BSXScript 3.3` 头、14 组
描述符、消息偏移表（UTF-16 码元起点）与消息块；不提交任何游戏数据。真实目录
锚以 `PC2A_BISHOP_GAME` 门控：未设→具名 skip，设了→只读核对 37,086 串与
37,000 个 0x1D 站点 census，不符具名 fail（有门缺文件同样是 Fatal）。
"""
import hashlib
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
for entry in (ROOT, SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import bishop_localization  # noqa: E402
from tests.temp_sweep import sweep_stale_p2a  # noqa: E402

GAME_ENV = 'PC2A_BISHOP_GAME'
MESSAGE_COUNT = 37086
MESSAGE_SITES = 37000

SIGNATURE = b'BSXScript 3.3\x00\x00\x00'
DESCRIPTOR_BASE = 0x38
DESCRIPTOR_PAIRS = 14
MESSAGE_TABLE_PAIR = 12
MESSAGE_BLOCK_PAIR = 13
CODE_OFFSET = 0x100
TABLE_OFFSET = 0x480
BLOCK_OFFSET = 0x500


def build_bsxx(messages, code=b''):
    """Synthesize the bsxx.dat shape the extractor reads (header/table/block)."""
    blob = bytearray(BLOCK_OFFSET)
    blob[0:len(SIGNATURE)] = SIGNATURE
    struct.pack_into('<I', blob, 0x2C, CODE_OFFSET)
    struct.pack_into('<I', blob, 0x30, len(code))
    struct.pack_into('<I', blob, 0x34, len(messages))
    blob[CODE_OFFSET:CODE_OFFSET + len(code)] = code
    encoded = [text.encode('utf-16le') + b'\x00\x00' for text in messages]
    struct.pack_into('<II', blob, DESCRIPTOR_BASE + 8 * MESSAGE_TABLE_PAIR,
                     TABLE_OFFSET, 4 * len(messages))
    # The block descriptor's size overruns the file on the reference install;
    # the extractor must take the block as running to EOF.
    struct.pack_into('<II', blob, DESCRIPTOR_BASE + 8 * MESSAGE_BLOCK_PAIR,
                     BLOCK_OFFSET, 0x2E73E6)
    ends, start = [], 0
    for payload in encoded:
        struct.pack_into('<I', blob, TABLE_OFFSET + 4 * len(ends), start)
        ends.append(payload)
        start += len(payload) // 2
    return bytes(blob + b''.join(ends))


def message_site_code():
    """A code stream with two 0x1D sites (variant 0 and 2) plus a 0x3E skip."""
    first = b'\x0a'
    first += b'\x1d\x00' + struct.pack('<I', 0)
    first += b'\x03' + struct.pack('<I', 1)
    second = b'\x1d\x02' + struct.pack('<III', 2, 0, 0)
    third = b'\x3e' + struct.pack('<I', 1) + struct.pack('<I', 0)
    return first, second, third


class TestBishopExtraction(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-bishop-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write_game(self, payload):
        root = self.tmp / 'game'
        path = root / 'data' / 'bsxx.dat'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return root

    def test_bishop_extract_reads_message_block_offsets(self):
        messages = ['「……唔……」', 'おはよう、先生。', '那虚无的呢喃，随着风儿吹过消散而去……']
        root = self.write_game(build_bsxx(messages))
        before = hashlib.sha256((root / 'data' / 'bsxx.dat').read_bytes()).hexdigest()
        units = bishop_localization.extract_units(root)
        self.assertEqual(
            [('bishop:bsxx.dat#msg:0', messages[0]),
             ('bishop:bsxx.dat#msg:1', messages[1]),
             ('bishop:bsxx.dat#msg:2', messages[2])]
            + bishop_localization.ui_units(), units)
        self.assertEqual(units, bishop_localization.extract_units(root))
        after = hashlib.sha256((root / 'data' / 'bsxx.dat').read_bytes()).hexdigest()
        self.assertEqual(before, after, 'extraction must not rewrite the script program')

    def test_bishop_title_menu_surface_is_the_rewrite_submitted_rows(self):
        """`#ui:` rows are the exact whole-row texts the title submits.

        Sources come from the crate's own string table
        (``title_scene.rs`` ``MENU``/``CURSOR``/``NO_CURSOR``): the selected
        row carries the ``"▶ "`` prefix and every other row two spaces. The
        keys are ordinal positions so a face map can name one row per face.
        """
        units = bishop_localization.ui_units()
        self.assertEqual(
            [('bishop:#ui:0', '▶ 开始'),
             ('bishop:#ui:1', '  读取'),
             ('bishop:#ui:2', '  设置'),
             ('bishop:#ui:3', '  博物馆'),
             ('bishop:#ui:4', '  开场'),
             ('bishop:#ui:5', '  退出')], units)
        self.assertEqual(units, bishop_localization.ui_units(), 'the surface is stable')
        keys = [key for key, _ in units]
        sources = [source for _, source in units]
        self.assertEqual(len(keys), len(set(keys)), '#ui keys must be unique')
        self.assertEqual(len(sources), len(set(sources)), '#ui sources must be unique')
        self.assertEqual([], [source for source in sources
                              if not (source.startswith('▶ ') or source.startswith('  '))],
                         'every row carries exactly one of the two row prefixes')

    def test_bishop_extract_truncated_message_block_fails_by_name(self):
        payload = build_bsxx(['«最初の行»', '終わりのない言葉'])
        root = self.write_game(payload[:-8])
        with self.assertRaisesRegex(RuntimeError, 'message block is truncated'):
            bishop_localization.extract_units(root)

    def test_bishop_extract_message_count_drift_fails_by_name(self):
        payload = build_bsxx(['一行目', '二行目']) + '三行目'.encode('utf-16le') + b'\x00\x00'
        root = self.write_game(payload)
        with self.assertRaisesRegex(
                RuntimeError, 'holds 3 message strings but the offset table declares 2 entries'):
            bishop_localization.extract_units(root)

    def test_bishop_extract_offset_table_mismatch_fails_by_name(self):
        payload = bytearray(build_bsxx(['一行目', '二行目']))
        struct.pack_into('<I', payload, TABLE_OFFSET + 4, 0x999)
        root = self.write_game(bytes(payload))
        with self.assertRaisesRegex(RuntimeError, 'offset table entry 1 is 2457'):
            bishop_localization.extract_units(root)

    def test_bishop_message_sites_walk_opcode_lengths_only(self):
        first, second, third = message_site_code()
        code = first + second + third
        payload = build_bsxx(['一行目'], code)
        root = self.write_game(payload)
        self.assertEqual(
            (CODE_OFFSET + 1, CODE_OFFSET + len(first)),
            bishop_localization.message_site_offsets(payload))
        self.assertEqual([('bishop:bsxx.dat#msg:0', '一行目')]
                         + bishop_localization.ui_units(),
                         bishop_localization.extract_units(root))


class TestBishopRealGameCensus(unittest.TestCase):
    """真实目录 census：未设 `PC2A_BISHOP_GAME` 具名 skip，设了只读核对计数。

    面表多出六个 `#ui:` 行（重写标题菜单的可提交文本，见模块 doc）：计数按
    消息池 + 六行分别核对，消息池自身的索引/顺序断言保持逐条。
    """

    def test_bishop_real_game_census_matches_the_documented_messages(self):
        configured = os.environ.get(GAME_ENV)
        if not configured:
            self.skipTest(f'{GAME_ENV} 未设置：Bishop 真实目录 census 具名跳过')
        root = Path(configured)
        script = root / 'data' / 'bsxx.dat'
        if not script.is_file():
            self.fail(f'{GAME_ENV}={root} 但缺少 data/bsxx.dat：有门缺文件是 Fatal，不是 Skip')
        before = hashlib.sha256(script.read_bytes()).hexdigest()
        units = bishop_localization.extract_units(root)
        sites = bishop_localization.message_site_offsets(script.read_bytes())
        after = hashlib.sha256(script.read_bytes()).hexdigest()
        self.assertEqual(before, after, 'census must stay read-only')
        ui = bishop_localization.ui_units()
        self.assertEqual(MESSAGE_COUNT + len(ui), len(units))
        self.assertEqual(ui, units[MESSAGE_COUNT:], '标题菜单面排在消息池之后')
        messages = units[:MESSAGE_COUNT]
        self.assertEqual('bishop:bsxx.dat#msg:0', messages[0][0])
        self.assertEqual(f'bishop:bsxx.dat#msg:{MESSAGE_COUNT - 1}', messages[-1][0])
        self.assertTrue(all(key == f'bishop:bsxx.dat#msg:{index}'
                            for index, (key, _) in enumerate(messages)))
        self.assertTrue(all(text for _, text in messages))
        self.assertEqual(MESSAGE_SITES, len(sites))
        # 09.4 面表依赖的源键：开始/读取两行来自重写标题（适配器自有文案），
        # 场景首行是 `prologue -> main -> morning -> L07_001` 的首个事件行
        # （池 36939，crates/crysirror-bishop/tests/vm.rs 的零售 census 钉住该
        # 索引）；零售正文本身不入仓，只核对键在场与非空。
        by_key = dict(units)
        self.assertEqual('▶ 开始', by_key['bishop:#ui:0'])
        self.assertEqual('  读取', by_key['bishop:#ui:1'])
        self.assertTrue(by_key['bishop:bsxx.dat#msg:36939'],
                        'L07_001 首行的池索引必须可导出')


if __name__ == '__main__':
    unittest.main()


def setUpModule():
    # Reclaim p2a-* staging clones that killed runs left behind (temp_sweep).
    from tests.temp_sweep import sweep_stale_p2a
    sweep_stale_p2a()
