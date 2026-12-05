import importlib.util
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

SPEC = importlib.util.spec_from_file_location('willplus_localization', SCRIPTS / 'willplus_localization.py')
willplus = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(willplus)


def sjis(text):
    return text.encode('cp932') + b'\x00'


def build_script():
    code = bytearray()
    message_at = 0
    code += b'\x14' + struct.pack('<i', 1) + sjis('voice.ogg') + sjis('こんにちは%K%P') + b'\x00'
    jump_field = len(code) + 1
    code += b'\x02' + struct.pack('<i', 0)
    name_at = len(code)
    code += b'\x15' + sjis('%LCハルカ') + b'\x00'
    code += b'\x0F' + b'\x01' + struct.pack('<h', 0) + sjis('手を出す') + b'\x00'
    code += struct.pack('<h', 0) + b'\x02' + struct.pack('<i', 0)
    code += b'\x13'
    struct.pack_into('<i', code, jump_field, message_at)
    code += b'\x00' * 8
    return bytes(code), name_at


def tunnel_table(root):
    raw = (Path(root) / 'sjis_ext.bin').read_bytes()
    characters = [raw[i] | (raw[i + 1] << 8) for i in range(0, len(raw), 2)]
    mapping = {}
    for index, character in enumerate(characters):
        mapping[willplus._tunnel_code(index)] = chr(character)
    return mapping


def decode_tunnel(mapping, data):
    out = []
    at = 0
    while at < len(data):
        lead = data[at]
        if 0x81 <= lead <= 0x9F or 0xE0 <= lead <= 0xFC:
            trail = data[at + 1]
            if trail < 0x40:
                out.append(mapping[(lead << 8) | trail])
                at += 2
                continue
            out.append(data[at:at + 2].decode('cp932'))
            at += 2
        else:
            out.append(bytes([lead]).decode('cp932'))
            at += 1
    return ''.join(out)


def walk(data):
    reader = willplus._Reader(data, 'test')
    opcodes = []
    while reader.at < len(data) - 8:
        opcode, operands = reader.instruction()
        opcodes.append(opcode)
        if opcode == 0x0F:
            for _ in range(operands[0]):
                reader.operands('hsbh')
                jump, _ = reader.instruction()
                opcodes.append(jump)
    return opcodes


class WillPlusLocalizationTests(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-willplus-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_game(self, script=None):
        game = self.tmp / 'game'
        game.mkdir()
        program, _ = build_script()
        script = program if script is None else script
        willplus.write_arc(game / 'Rio.arc', [
            willplus.ArcEntry('s1.ws2', willplus._rol2(script)),
            willplus.ArcEntry('data.bin', b'raw-entry'),
        ])
        (game / 'AdvHD.exe').write_bytes(b'MZ')
        return game

    def test_arc_roundtrip(self):
        game = self.make_game()
        entries = willplus.read_arc(game / 'Rio.arc')
        willplus.write_arc(game / 'copy.arc', entries)
        again = willplus.read_arc(game / 'copy.arc')
        self.assertEqual([(e.name, e.data) for e in entries],
                         [(e.name, e.data) for e in again])

    def test_extract_units_skips_trailing_control_codes(self):
        units = willplus.extract_units(self.make_game())
        self.assertEqual(['こんにちは', 'ハルカ', '手を出す'], [text for _, text in units])
        self.assertEqual('willplus:Rio.arc#s1.ws2#0', units[0][0])

    def test_apply_rewrites_text_and_keeps_jump_targets_valid(self):
        game = self.make_game()
        from types import SimpleNamespace
        entries = [
            SimpleNamespace(key='willplus:Rio.arc#s1.ws2#0', source='こんにちは',
                            target='你好，这是一个更长的测试译文'),
            SimpleNamespace(key='willplus:Rio.arc#s1.ws2#1', source='ハルカ', target='遥'),
            SimpleNamespace(key='willplus:Rio.arc#s1.ws2#2', source='手を出す', target='伸出手'),
        ]
        report = willplus.apply_table(game, SimpleNamespace(entries=entries))
        self.assertEqual(3, report['replaced'])
        self.assertGreater(report['tunnel_characters'], 0)

        archive = willplus.read_arc(game / 'Rio.arc')
        self.assertEqual(b'raw-entry', next(e.data for e in archive if e.name == 'data.bin'))
        script = next(e for e in archive if e.name == 's1.ws2')
        data = willplus._ror2(script.data)
        texts, _ = willplus.disassemble(data, 's1')
        mapping = tunnel_table(game)
        decoded = [willplus._display(decode_tunnel(mapping, data[start:end]), kind)
                   for kind, start, end in texts]
        self.assertEqual(['你好，这是一个更长的测试译文', '遥', '伸出手'], decoded)

        original, _ = build_script()
        self.assertEqual(walk(original), walk(data))

    def test_apply_rejects_source_drift(self):
        game = self.make_game()
        from types import SimpleNamespace
        table = SimpleNamespace(entries=[
            SimpleNamespace(key='willplus:Rio.arc#s1.ws2#0', source='wrong', target='译文'),
        ])
        with self.assertRaisesRegex(RuntimeError, 'source drift'):
            willplus.apply_table(game, table)

    def test_advhd_arc_layout_is_recognised(self):
        game = self.make_game()
        spec = importlib.util.spec_from_file_location('pc2android', SCRIPTS / 'pc2android.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual('crysirror', module.detect_engine(game))
        self.assertTrue(module.willplus_layout(game))

    def test_studio_offers_localization_for_advhd(self):
        spec = importlib.util.spec_from_file_location('studio_options', SCRIPTS / 'studio_options.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        ids = [option['id'] for option in module.build_options({'engine': 'crysirror', 'willplus': True})]
        self.assertIn('localization', ids)
        plain = [option['id'] for option in module.build_options({'engine': 'crysirror'})]
        self.assertNotIn('localization', plain)

    def test_tunnel_encoded_source_is_rejected(self):
        program, _ = build_script()
        code = bytearray(program)
        at = code.index('こんにちは'.encode('cp932'))
        code[at:at + 2] = willplus._tunnel_code(0).to_bytes(2, 'big')
        units_game = self.make_game(bytes(code))
        with self.assertRaisesRegex(RuntimeError, 'restore the original scripts'):
            willplus.extract_units(units_game)


if __name__ == '__main__':
    unittest.main()
