"""Studio option catalog (contract 1, additive field `options` on --studio-inspect).

The backend decides which conversion options apply to the game being inspected;
the desktop UI renders whatever arrives and the adapter maps the user's selection
back to CLI flags. Nothing here knows about the UI, and the UI knows nothing
about engines: conditions are resolved once, here.
"""
import re
from pathlib import Path

from localization_adapters import adapter_for

OPTION_IDS = ('dry_run', 'keep_work', 'cheat', 'localization', 'target_lang')
WEBVIEW_ENGINES = ('rmmv', 'rmmz', 'nwjs', 'electron')
RGSS_ENGINES = ('rgss1', 'rgss2', 'rgss3')
DEFAULT_LOCALIZATION = 'auto'
DEFAULT_TARGET_LANGUAGE = 'zh-Hans'

FLAGS = {
    'dry_run': '--dry-run',
    'keep_work': '--keep-work',
    'cheat': '--cheat',
    'localization': '--localization-source',
    'target_lang': '--target-language',
}


def flag_for(option_id):
    return FLAGS[option_id]


def translation_capable(info):
    adapter = adapter_for(
        info.get('engine'),
        qlie=bool(info.get('qlie')),
        willplus=bool(info.get('willplus')),
        krkr=bool(info.get('krkr')),
        localization_engine=info.get('localization_engine'),
    )
    return adapter is not None and adapter.can_extract


def build_options(info):
    engine = info.get('engine')
    if not isinstance(engine, str) or not engine:
        raise ValueError('studio options require an engine')
    options = [
        {
            'id': 'dry_run', 'flag': flag_for('dry_run'), 'type': 'bool', 'group': 'build',
            'label': '仅检测（不构建 APK）',
            'help': '只识别引擎与预处理资源，不签名不打包。',
            'default': False,
        },
        {
            'id': 'keep_work', 'flag': flag_for('keep_work'), 'type': 'bool', 'group': 'build',
            'label': '保留构建工程',
            'help': '保留生成的 Android 工程，便于排查构建问题。',
            'default': False,
        },
    ]
    if engine in WEBVIEW_ENGINES or engine in RGSS_ENGINES:
        options.append({
            'id': 'cheat', 'flag': flag_for('cheat'), 'type': 'bool', 'group': 'build',
            'label': '价格/经验作弊',
            'help': 'RPG Maker 物品价格取负、敌人经验提升；HTML5 GameData 的 price 字段取负。',
            'default': False,
        })
    workbook = info.get('workbook')
    if translation_capable(info):
        choices = [
            {'value': 'auto', 'label': '自动（识别到对照表即翻译）' if workbook else '自动（不翻译）'},
            {'value': 'none', 'label': '关闭'},
            {'value': 'hymt3', 'label': '本地模型翻译'},
        ]
        localization = {
            'id': 'localization', 'flag': flag_for('localization'), 'type': 'choice', 'group': 'localize',
            'label': '翻译',
            'help': '自动=有对照表用现成译文、无表不翻；本地模型翻译=用 Hy-MT3 翻译游戏文本（RPG Maker、RGSS、Godot、QLIE、WillPlus、KiriKiri 与 CrySirror 文本引擎均从游戏数据抽取原文），首次启用自动下载模型。',
            'default': DEFAULT_LOCALIZATION,
            'choices': choices,
        }
        if workbook:
            localization['workbook'] = {'path': workbook.get('path'), 'entries': workbook.get('entries')}
        options.append(localization)
        options.append({
            'id': 'target_lang', 'flag': flag_for('target_lang'), 'type': 'choice', 'group': 'localize',
            'label': '目标语言',
            'help': '本地模型翻译的目标语言。',
            'default': DEFAULT_TARGET_LANGUAGE,
            'choices': [{'value': 'zh-Hans', 'label': '简体中文'}],
            'requires': {'localization': 'hymt3'},
        })
    return options


def backend_version(scripts_dir):
    # 版本随发布 tag 维护在 CHANGELOG，SKILL 不单独编号。
    text = (Path(scripts_dir).resolve().parent / 'CHANGELOG.md').read_text(encoding='utf-8')
    match = re.search(r'^##\s+(\d+\.\d+\.\d+)', text, re.M)
    return match.group(1) if match else 'unknown'
