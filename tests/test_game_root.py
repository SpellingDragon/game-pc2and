"""game_root 对嵌套下载目录的下探。

用户拖进来的常是解压后的多层目录（游戏本体在 ``下载/编号/解压/游戏/``），
game_root 必须找到能被引擎特征认出的那一层；引擎特征是唯一判据，不另造
"找 exe" 的启发式——安装器和卸载程序也带 exe。
"""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'skills' / 'pc2android' / 'scripts' / 'pc2android.py'
SPEC = importlib.util.spec_from_file_location('pc2android_game_root', SCRIPT)
pc2android = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pc2android)


def touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'')
    return path


class GameRootTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-root-')).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_wrapped_willplus_root_is_found(self):
        # SampleCN/Data/{AdvHD.exe, *.arc}
        root = self.tmp / 'SampleCN' / 'Data'
        touch(root / 'AdvHD.exe')
        touch(root / 'Bgm.arc')
        self.assertEqual(root, pc2android.game_root(self.tmp / 'SampleCN'))
        self.assertEqual('crysirror', pc2android.detect_engine(self.tmp / 'SampleCN'))

    def test_wrapped_kirikiri_root_is_found(self):
        # 膣内の異物-解压/app/data.xp3
        root = self.tmp / '游戏-解压' / 'app'
        touch(root / 'data.xp3')
        self.assertEqual(root, pc2android.game_root(self.tmp / '游戏-解压'))
        self.assertEqual('crysirror', pc2android.detect_engine(self.tmp / '游戏-解压'))

    def test_deeply_nested_root_is_found(self):
        # 天狗之廊 七层嵌套
        root = self.tmp / 'M3182' / '游戏本体' / '解压' / 'jpg解压' / 'M3182' / '游戏' / '游戏'
        touch(root / 'Gameexe.dat')
        self.assertEqual(root, pc2android.game_root(self.tmp))

    def test_wrapped_electron_root_is_found(self):
        # 苦甜终末式布局：游戏根特征是 app.asar，不在 CrySirror 表里
        root = self.tmp / 'AA7120' / 'AA7120' / '游戏' / 'ビタースイートエンドロール'
        touch(root / 'app.asar')
        self.assertEqual(root, pc2android.game_root(self.tmp))
        self.assertEqual('electron', pc2android.detect_engine(self.tmp))

    def test_installer_executables_are_not_a_root(self):
        # 黑教室式布局：外层只有 setup/UnInstall，特征在内层
        inner = self.tmp / '解压' / '游戏'
        touch(self.tmp / 'setup.exe')
        touch(self.tmp / 'UnInstall.exe')
        touch(inner / 'Gameexe.dat')
        self.assertEqual(inner, pc2android.game_root(self.tmp))

    def test_flat_supported_root_is_unchanged(self):
        # 不嵌套的已支持游戏：原样返回，不做任何下探
        touch(self.tmp / 'data.xp3')
        self.assertEqual(self.tmp, pc2android.game_root(self.tmp))

    def test_rmmv_legacy_layouts_keep_priority(self):
        # data_Win / www 两条既有规则优先于特征下探
        (self.tmp / 'data_Win').mkdir()
        self.assertEqual(self.tmp / 'data_Win', pc2android.game_root(self.tmp))
        (self.tmp / 'data_Win').rmdir()
        (self.tmp / 'www').mkdir()
        self.assertEqual(self.tmp / 'www', pc2android.game_root(self.tmp))

    def test_unknown_tree_returns_the_input(self):
        # 无任何引擎特征：不猜，原样返回
        touch(self.tmp / 'readme.txt')
        self.assertEqual(self.tmp, pc2android.game_root(self.tmp))

    def test_ambiguous_tree_reports_every_candidate(self):
        # 两个子目录各自是完整游戏：不能静默挑一个
        touch(self.tmp / '碟A' / 'data.xp3')
        touch(self.tmp / '碟B' / 'data.xp3')
        with self.assertRaises(RuntimeError) as caught:
            pc2android.game_root(self.tmp)
        message = str(caught.exception)
        self.assertIn('碟A', message)
        self.assertIn('碟B', message)


if __name__ == '__main__':
    unittest.main()
