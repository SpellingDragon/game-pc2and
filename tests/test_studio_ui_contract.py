"""00-catalog UI 文本契约测试（叶 00.4 / 00.6 / 00.8）。

本机无 Windows / pwsh：WPF 行为不可执行，凭据为 `desktop/Studio.ps1` 的文本结构 +
CI `windows-smoke` 的 PowerShell 解析 + 真机清单（acceptance/device-checklist.md）。
下面的假 inspect 载荷自造，键面与后端真目录分家（⊘ import `studio_options`，⊘ 改 W1 产物）。
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / 'desktop' / 'Studio.ps1'
TEXT = STUDIO.read_text(encoding='utf-8')

# 假 inspect 载荷：字段名是界面必须消费的面，取值与后端无关。
FAKE_OPTIONS = [
    {
        'id': 'dry_run', 'flag': '--dry-run', 'type': 'bool', 'group': 'build',
        'label': '仅检测（不构建 APK）', 'help': '只识别引擎与预处理资源。', 'default': False,
    },
    {
        'id': 'localization', 'flag': '--localization-source', 'type': 'choice', 'group': 'localize',
        'label': '翻译', 'help': '自动=有表即翻。', 'default': 'auto',
        'choices': [
            {'value': 'auto', 'label': '自动'},
            {'value': 'none', 'label': '关闭'},
            {'value': 'hymt3', 'label': '本地模型翻译'},
        ],
    },
    {
        'id': 'target_lang', 'flag': '--target-language', 'type': 'choice', 'group': 'localize',
        'label': '目标语言', 'help': '本地模型翻译的目标语言。', 'default': 'zh-Hans',
        'choices': [{'value': 'zh-Hans', 'label': '简体中文'}],
        'requires': {'localization': 'hymt3'},
    },
]
FAKE_PAYLOAD = {'contract': 1, 'engine': 'rmmv', 'options': FAKE_OPTIONS, 'backend_version': '9.9.9'}


def function_body(name):
    """取出 PowerShell 函数的全文（本文件的函数体以行首 `}` 收尾）。"""
    start = TEXT.index('function ' + name)
    return TEXT[start:TEXT.index('\n}', start)]


class TestStudioUiContract(unittest.TestCase):

    def test_studio_renders_options_from_inspect(self):
        render = function_body('Render-Options')
        control = function_body('New-OptionControl')
        visibility = function_body('Update-OptionVisibility')
        catalog = function_body('Update-StudioCatalog')
        inspect = function_body('Invoke-StudioInspect')

        # 控件来自 inspect 载荷的 options，而不是写死的开关。
        self.assertIn("--studio-inspect", inspect)
        self.assertIn("Render-Options $payload", catalog)
        self.assertIn("$payload.PSObject.Properties['options']", render)
        self.assertIn('New-OptionControl $option', render)

        # 目录字段全部被消费（键面取自假载荷）。
        for field in ('id', 'type', 'choices', 'requires', 'default', 'flag', 'label', 'help'):
            self.assertRegex(render + control, r'\$option\.' + field + r'\b')
        # 界面不实现业务判断：条件选项的 id 不写进渲染路径（出现条件留在后端）。
        for option in FAKE_OPTIONS:
            if option['id'] in ('localization', 'target_lang'):
                self.assertNotIn("'%s'" % option['id'], render + control + visibility + catalog)

        # bool → CheckBox；choice → ComboBox；控件名统一 Opt_<id>。
        self.assertIn('Windows.Controls.CheckBox', control)
        self.assertIn('Windows.Controls.ComboBox', control)
        self.assertIn("'Opt_'+$id", control)

        # requires 变更时显隐：按被依赖选项的当前值判定。
        self.assertIn('Update-OptionVisibility', render)
        self.assertIn('Get-OptionValue $property.Name', visibility)
        self.assertIn("'Collapsed'", visibility)
        self.assertIn('Add_SelectionChanged', control)
        self.assertIn('Add_Click', control)

        # 硬编码开关不复存在；Studio 自有的“独立子目录”保留。
        for name in ('Keep', 'Dry', 'Cheat'):
            self.assertNotIn('Name="%s"' % name, TEXT)
        self.assertRegex(TEXT, r'<WrapPanel Name="OptionsPanel"[^>]*/>')
        self.assertIn('Name="SeparateOutput" Content="为每次转换创建独立子目录"', TEXT)

    def test_studio_submits_selection_as_studio_options(self):
        self.assertIn('--studio-options', TEXT)
        self.assertIn('LinuxQuote (ConvertTo-Json -InputObject $selection -Compress)', TEXT)
        self.assertIn('$selection=Get-OptionsSelection', TEXT)
        # 后端未给目录时退回原始旗标，旧后端路径不被打断。
        self.assertIn("$flags+=' '+[string]$def.flag", TEXT)
        self.assertIn("$script:catalogFromBackend", TEXT)
        for flag in ("flag='--keep-work'", "flag='--dry-run'", "flag='--cheat'"):
            self.assertIn(flag, function_body('Render-Options'))

    def test_studio_history_stores_generic_option_map(self):
        self.assertIn('options=$script:taskOptions', TEXT)
        self.assertIn('ConvertTo-Json -Depth 5 -Compress', TEXT)
        for field in ('keep=$script:taskKeep', 'dry=$script:taskDry', 'cheat=$script:taskCheat'):
            self.assertNotIn(field, TEXT)
        entry = function_body('Get-EntryOptions')
        self.assertIn("$entry.PSObject.Properties['options']", entry)
        # 无 options 键的旧条目按 keep/dry/cheat 回放，且不抛错。
        for legacy, option_id in (('keep', 'keep_work'), ('dry', 'dry_run'), ('cheat', 'cheat')):
            self.assertIn("$entry.PSObject.Properties['%s']" % legacy, entry)
            self.assertIn("'%s'" % option_id, entry)

    def test_studio_version_labels_come_from_backend_version(self):
        labels = function_body('Set-VersionLabels')
        catalog = function_body('Update-StudioCatalog')
        self.assertIn("payload.PSObject.Properties['backend_version']", catalog)
        self.assertIn('$script:backendVersion=[string]$payload.backend_version', catalog)
        self.assertIn('$script:backendVersion', labels)
        self.assertIn("'转换核心 '+$v", labels)
        self.assertIn("'内置后端：game-pc2and '+$v+' · 原始压缩包'", labels)
        self.assertIn("'Studio '+$script:version+' · Windows 图形界面 · Core '+$v", labels)

        # 三处运行时标签的 XAML 默认值不得带版本号（避免启动瞬间的第二真相）。
        for name in ('CoreVersion', 'EnvBackendVersion', 'VersionLine'):
            match = re.search(r'<TextBlock Name="%s" Text="([^"]*)"' % name, TEXT)
            self.assertIsNotNone(match, name)
            self.assertNotRegex(match.group(1), r'\d+\.\d+')

        # 环境检查日志删去版本字面量。
        self.assertIn('echo "Bundled backend present"', TEXT)
        self.assertNotIn('Bundled backend 2.4.0', TEXT)

        # 上游原版发行号的归档名与后端目录名保持不动，且是仅存的两处。
        self.assertIn("'game-pc2and-2.4.0.zip'", TEXT)
        self.assertIn('backend-2.4.0-', TEXT)
        self.assertEqual(2, TEXT.count('2.4.0'))

    def test_env_center_opens_config_file(self):
        self.assertIn('<Button Name="OpenConfig" Content="打开配置文件"/>', TEXT)
        self.assertIn('$OpenConfig.Add_Click', TEXT)
        opener = function_body('Open-ConfigFile')
        self.assertIn(r"$dir='\\wsl$\'+$distro+'\home\'+$user+'\.pc2android'", opener)
        self.assertIn("Join-Path $dir 'config.json'", opener)
        self.assertIn('[IO.File]::WriteAllText($file,$script:configTemplate', opener)
        self.assertIn('Start-Process notepad.exe', opener)
        # 发行版与用户名来自 wsl 探测。
        self.assertIn('--list --quiet', function_body('Get-ConfigDistro'))
        self.assertIn('-- whoami', function_body('Get-StudioUser'))

        # 文件不存在时写入的空模板：合法 JSON、两节、值为空、带分节注释。
        template = re.search(r"\$script:configTemplate=@'\n(.*?)\n'@", TEXT, re.S)
        self.assertIsNotNone(template)
        data = json.loads(template.group(1))
        for section in ('hymt3', 'toolchain'):
            self.assertIn(section, data)
            self.assertTrue(data[section])
            for key, value in data[section].items():
                self.assertIsNone(value, '%s.%s' % (section, key))
            self.assertIn(section, data['//'])


if __name__ == '__main__':
    unittest.main()
