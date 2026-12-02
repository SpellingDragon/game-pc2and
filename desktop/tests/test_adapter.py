import importlib.util, pathlib, tempfile, unittest, hashlib
spec=importlib.util.spec_from_file_location('adapter',pathlib.Path(__file__).resolve().parents[1]/'Launch.py'); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class AdapterTests(unittest.TestCase):
    def test_missing_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);(root/'data.xp3').touch();(root/'uninstall.exe').touch()
            with self.assertRaisesRegex(RuntimeError,'KiriKiri'):mod.check_game_executable(root,'crysirror')
            (root/'Game.EXE').touch();mod.check_game_executable(root,'crysirror')
    def test_other_engines(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);(root/'data.xp3').touch();mod.check_game_executable(root,'rmmv');(root/'data.xp3').unlink();mod.check_game_executable(root,'crysirror')
    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp);work=root/'work';dest=root/'中文 output';work.mkdir();dest.mkdir();(work/'test.apk').write_bytes(b'fake apk')
            target,sha,ok=mod.export_results(work,dest);self.assertTrue(ok);self.assertEqual(target.read_bytes(),b'fake apk');self.assertEqual(sha,hashlib.sha256(b'fake apk').hexdigest())
    def test_no_apk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=pathlib.Path(tmp)
            with self.assertRaises(RuntimeError):mod.export_results(root,root)
if __name__=='__main__':unittest.main()
