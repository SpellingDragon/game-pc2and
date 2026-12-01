import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'skills/pc2android/scripts/localization.py'
SPEC = importlib.util.spec_from_file_location('localization', MODULE)
localization = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(localization)


class LocalizationCatalogTests(unittest.TestCase):
    def test_catalog_preserves_exact_map_and_order(self):
        catalog = localization.LocalizationCatalog.from_exact_map(
            {'日本語': '中文', '別の文': '另一句'},
            'qlie',
            source_name='text.xlsx',
        )
        self.assertEqual(list(catalog.exact_map().items()), [('日本語', '中文'), ('別の文', '另一句')])
        self.assertEqual(catalog.schema_version, 1)
        self.assertEqual(catalog.locale, 'zh-Hans')

    def test_manifest_describes_adapter_and_source(self):
        catalog = localization.LocalizationCatalog.from_exact_map(
            {'source': 'target'}, 'qlie', source_name='text.xlsx',
        )
        self.assertEqual(
            catalog.manifest(),
            {
                'schema_version': 1,
                'adapter': 'qlie',
                'locale': 'zh-Hans',
                'entries': 1,
                'source': 'text.xlsx',
            },
        )

    def test_empty_catalog_is_valid(self):
        catalog = localization.LocalizationCatalog.from_exact_map({}, 'qlie')
        self.assertEqual(catalog.exact_map(), {})
        self.assertEqual(catalog.manifest()['entries'], 0)


if __name__ == '__main__':
    unittest.main()
