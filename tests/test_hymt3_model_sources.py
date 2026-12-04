"""01-defaults 01.2：Hy-MT3 模型下载链——缓存命中、ModelScope → HuggingFace、全败 fail-closed。

`downloader(url, path)` 是 curl 层替身，大小校验对所有来源生效，所以产物必须是
恰好 `HYMT3_MODEL_SIZE` 字节；用稀疏文件避免真的写 1.3 GB。测试名按 closure.tsv
冻结，改名 = 重开叶。

01.7 的真实路径用例访问 ModelScope 直链，只在 `PC2A_NETWORK_TEST=1` 时运行。
"""
import os
import struct
import shutil
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'skills' / 'pc2android' / 'scripts'
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import hymt3_settings  # noqa: E402

SIZE = hymt3_settings.HYMT3_MODEL_SIZE


def make_file(path, size=SIZE):
    """稀疏文件：逻辑大小正确，实际不占磁盘。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'wb') as handle:
        handle.truncate(size)
    return path


class TestHymt3ModelSources(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='p2a-model-'))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.destination = self.tmp / 'models' / hymt3_settings.HYMT3_MODEL_NAME
        self.partial = self.destination.with_name(self.destination.name + '.part')
        hymt3_settings.REMEDIATION.clear()
        self.addCleanup(hymt3_settings.REMEDIATION.clear)

    def test_model_sources_prefer_modelscope(self):
        self.assertIn('modelscope.cn', hymt3_settings.MODEL_SOURCES[0])
        self.assertIn('huggingface.co', hymt3_settings.MODEL_SOURCES[1])
        self.assertEqual(1348432160, SIZE)

    def test_model_chain_falls_back_to_next_source(self):
        calls = []

        def downloader(url, path):
            calls.append(url)
            if url == hymt3_settings.MODEL_SOURCES[0]:
                raise RuntimeError('HTTP 403')
            make_file(path)

        result = hymt3_settings.ensure_model_chain(
            self.destination, hymt3_settings.MODEL_SOURCES, downloader=downloader)
        self.assertEqual(self.destination, result)
        self.assertEqual(list(hymt3_settings.MODEL_SOURCES), calls)
        self.assertEqual(SIZE, result.stat().st_size)
        self.assertIn('HTTP 403', ' | '.join(hymt3_settings.REMEDIATION))
        self.assertFalse(self.partial.exists())

    def test_model_chain_all_sources_failing_fails_closed(self):
        def downloader(url, path):
            make_file(path, SIZE // 2)
            raise RuntimeError('connection reset')

        with self.assertRaises(hymt3_settings.ModelDownloadError) as caught:
            hymt3_settings.ensure_model_chain(
                self.destination, hymt3_settings.MODEL_SOURCES, downloader=downloader)
        message = str(caught.exception)
        self.assertIn('hymt3.model_url', message)
        self.assertIn('检查网络', message)
        for url in hymt3_settings.MODEL_SOURCES:
            self.assertIn(url, message)
        self.assertFalse(self.destination.exists())
        self.assertFalse(self.partial.exists())

    def test_model_chain_reuses_cached_file(self):
        calls = []

        def downloader(url, path):
            calls.append(url)
            make_file(path)

        first = hymt3_settings.ensure_model_chain(
            self.destination, hymt3_settings.MODEL_SOURCES, downloader=downloader)
        second = hymt3_settings.ensure_model_chain(
            self.destination, hymt3_settings.MODEL_SOURCES, downloader=downloader)
        self.assertEqual(first, second)
        self.assertEqual(SIZE, second.stat().st_size)
        self.assertEqual([hymt3_settings.MODEL_SOURCES[0]], calls)

    def test_wrong_size_is_rejected_for_injected_downloader(self):
        calls = []

        def downloader(url, path):
            calls.append(url)
            make_file(path, SIZE - 1 if url == hymt3_settings.MODEL_SOURCES[0] else SIZE)

        result = hymt3_settings.ensure_model_chain(
            self.destination, hymt3_settings.MODEL_SOURCES, downloader=downloader)
        self.assertEqual(list(hymt3_settings.MODEL_SOURCES), calls)
        self.assertEqual(SIZE, result.stat().st_size)
        self.assertIn(str(SIZE - 1), ' | '.join(hymt3_settings.REMEDIATION))

    def test_all_sources_wrong_size_fails_closed(self):
        def downloader(url, path):
            make_file(path, 1024)

        with self.assertRaises(hymt3_settings.ModelDownloadError):
            hymt3_settings.ensure_model_chain(
                self.destination, hymt3_settings.MODEL_SOURCES, downloader=downloader)
        self.assertFalse(self.destination.exists())
        self.assertFalse(self.partial.exists())

    def test_insufficient_free_space_is_rejected_before_downloading(self):
        def downloader(url, path):
            raise AssertionError('no download may start without free space')

        with self.assertRaises(hymt3_settings.ModelDownloadError) as caught:
            hymt3_settings.ensure_model_chain(
                self.destination, hymt3_settings.MODEL_SOURCES,
                free_bytes=2 * SIZE - 1, downloader=downloader)
        self.assertIn(str(2 * SIZE), str(caught.exception))
        self.assertFalse(self.destination.exists())

    def test_cached_file_bypasses_the_free_space_check(self):
        make_file(self.destination)

        def downloader(url, path):
            raise AssertionError('a cached model must not be downloaded again')

        result = hymt3_settings.ensure_model_chain(
            self.destination, hymt3_settings.MODEL_SOURCES,
            free_bytes=1, downloader=downloader)
        self.assertEqual(self.destination, result)

    def test_configured_single_source_is_honoured(self):
        custom = 'https://example.invalid/hymt3.gguf'
        calls = []

        def downloader(url, path):
            calls.append(url)
            make_file(path)

        result = hymt3_settings.ensure_model_chain(
            self.destination, [custom], downloader=downloader)
        self.assertEqual([custom], calls)
        self.assertEqual(SIZE, result.stat().st_size)

    @unittest.skipUnless(os.environ.get('PC2A_NETWORK_TEST') == '1',
                         'set PC2A_NETWORK_TEST=1 to download from the real model source')
    def test_modelscope_direct_link_serves_gguf(self):
        # 01.7 真实路径：首源直链取前 1 MiB，校验 HTTP 200 与 GGUF 魔数；
        # 不带 Range，所以状态码就是 200 而不是 206。
        url = hymt3_settings.MODEL_SOURCES[0]
        self.assertIn('modelscope.cn', url)
        with urllib.request.urlopen(urllib.request.Request(url), timeout=60) as response:
            status = response.status
            declared = response.headers.get('Content-Length')
            head = response.read(1 << 20)
        self.assertEqual(200, status)
        self.assertEqual(1 << 20, len(head))
        self.assertEqual(b'GGUF', head[:4])
        # GGUF 头：4 字节魔数之后是小端 uint32 版本号，当前格式版本为 3。
        self.assertEqual(3, struct.unpack('<I', head[4:8])[0])
        # 下载链按 HYMT3_MODEL_SIZE 校验每个产物；直链声明的长度必须与之一致。
        # CDN 可能省略 Content-Length，此时不做长度判断。
        if declared is not None:
            self.assertEqual(SIZE, int(declared))


if __name__ == '__main__':
    unittest.main()
