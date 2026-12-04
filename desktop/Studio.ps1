param([switch]$ResumeSetup)
$env:WSL_UTF8='1'
try{[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)}catch{}
try{. (Join-Path $PSScriptRoot 'ShellIdentity.ps1');[StudioShell]::Init()}catch{}
Add-Type -AssemblyName PresentationFramework,PresentationCore,WindowsBase,System.Windows.Forms
[xml]$xaml=@'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" Title="PC2Android Studio" Width="1240" Height="860" MinWidth="880" MinHeight="650" Background="#111318" Foreground="#E9EDF4" FontFamily="Microsoft YaHei UI" WindowStartupLocation="CenterScreen">
<Window.Resources>
<Style TargetType="Button"><Setter Property="Padding" Value="16,11"/><Setter Property="Margin" Value="0,0,8,0"/><Setter Property="Background" Value="#303744"/><Setter Property="Foreground" Value="#E9EDF4"/><Setter Property="Cursor" Value="Hand"/><Setter Property="Template"><Setter.Value><ControlTemplate TargetType="Button"><Border Name="Surface" Background="{TemplateBinding Background}" CornerRadius="7" Padding="{TemplateBinding Padding}"><ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/></Border><ControlTemplate.Triggers><Trigger Property="IsMouseOver" Value="True"><Setter TargetName="Surface" Property="Opacity" Value="0.82"/></Trigger><Trigger Property="IsEnabled" Value="False"><Setter TargetName="Surface" Property="Opacity" Value="0.35"/></Trigger></ControlTemplate.Triggers></ControlTemplate></Setter.Value></Setter></Style>
<Style TargetType="TextBox"><Setter Property="Background" Value="#141820"/><Setter Property="Foreground" Value="#E9EDF4"/><Setter Property="BorderBrush" Value="#353D4B"/><Setter Property="Padding" Value="10"/><Setter Property="CaretBrush" Value="#FFFFFF"/></Style>
<Style TargetType="CheckBox"><Setter Property="Foreground" Value="#E9EDF4"/><Setter Property="Margin" Value="0,9,20,9"/></Style>
<Style TargetType="ComboBox"><Setter Property="Background" Value="#141820"/><Setter Property="Foreground" Value="#E9EDF4"/><Setter Property="BorderBrush" Value="#353D4B"/><Setter Property="Padding" Value="8,6"/><Setter Property="MinWidth" Value="220"/></Style>
<Style x:Key="Nav" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}"><Setter Property="Margin" Value="0,3,0,3"/><Setter Property="Padding" Value="12,14"/><Setter Property="Background" Value="#1C222C"/></Style>
</Window.Resources>
<Grid><Grid.ColumnDefinitions><ColumnDefinition Width="226"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
<Border Background="#191D25" BorderBrush="#2B303A" BorderThickness="0,0,1,0" Padding="20"><DockPanel>
<StackPanel DockPanel.Dock="Bottom"><Border Background="#232A35" CornerRadius="8" Padding="12"><StackPanel><TextBlock Text="●  本地运行" Foreground="#91E2B2" FontWeight="SemiBold"/><TextBlock Name="CoreVersion" Text="转换核心" Foreground="#A0AAB9" Margin="0,7,0,0"/></StackPanel></Border><TextBlock Text="SpellingDragon / game-pc2and" TextWrapping="Wrap" FontSize="11" Foreground="#8692A3" Margin="0,15,0,0"/></StackPanel>
<StackPanel><Border Background="#91E2B2" Width="40" Height="40" CornerRadius="10" HorizontalAlignment="Left"><TextBlock Text="P2A" Foreground="#14291F" FontWeight="Bold" HorizontalAlignment="Center" VerticalAlignment="Center"/></Border><TextBlock Text="PC2Android" FontSize="23" FontWeight="Bold" Margin="0,12,0,0"/><TextBlock Text="S T U D I O" Foreground="#A0AAB9" Margin="0,3,0,30"/><TextBlock Text="工作空间" Foreground="#8692A3" FontSize="12" Margin="8,0,0,8"/><Button Name="NavBuild" Style="{StaticResource Nav}" Content="▣   转换工作台" Background="#294239"/><Button Name="NavEnv" Style="{StaticResource Nav}" Content="⚙   环境中心"/><Button Name="NavLog" Style="{StaticResource Nav}" Content="▤   任务与进度"/><Button Name="NavHistory" Style="{StaticResource Nav}" Content="◷   转换记录"/><TextBlock Text="工具" Foreground="#8692A3" FontSize="12" Margin="8,25,0,8"/><Button Name="NavAbout" Style="{StaticResource Nav}" Content="ⓘ   关于应用"/><Button Name="ExitApp" Style="{StaticResource Nav}" Content="⏻   退出应用"/></StackPanel></DockPanel></Border>
<Grid Grid.Column="1" Margin="30,24,30,18"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions>
<DockPanel Margin="0,0,0,20"><Border DockPanel.Dock="Right" Background="#252D37" CornerRadius="16" Padding="13,7"><TextBlock Name="Status" Text="等待检测" Foreground="#91E2B2"/></Border><TextBlock Text="PC2Android Studio   /   工作空间" Foreground="#9BA7B7" VerticalAlignment="Center"/></DockPanel>
<Grid Grid.Row="1">
<ScrollViewer Name="PageBuild" VerticalScrollBarVisibility="Auto"><StackPanel><TextBlock Text="转换工作台" FontSize="31" FontWeight="Bold"/><TextBlock Text="将支持的 PC 游戏转换为 Android APK。" Foreground="#9BA7B7" Margin="0,7,0,22"/><Border Background="#1D232D" CornerRadius="12" Padding="24"><StackPanel><TextBlock Text="01   导入游戏" FontWeight="Bold" FontSize="17"/><Border Name="ImportZone" AllowDrop="True" Background="#171D25" BorderBrush="#45564F" BorderThickness="1" CornerRadius="9" Padding="18" Margin="0,16,0,12"><StackPanel><TextBlock Text="＋" FontSize="30" Foreground="#91E2B2" HorizontalAlignment="Center"/><TextBlock Text="将游戏文件夹或文件拖入此区域，或点击下方按钮" HorizontalAlignment="Center" TextWrapping="Wrap" Margin="0,5,0,14"/><DockPanel><Button DockPanel.Dock="Right" Name="PickFile" Content="文件"/><Button DockPanel.Dock="Right" Name="Pick" Content="目录"/><TextBox Name="Source" AllowDrop="True"/></DockPanel></StackPanel></Border><TextBlock Text="支持 RPG Maker、KRKR、Godot 等；由后端自动识别。" Foreground="#9BA7B7" TextWrapping="Wrap"/></StackPanel></Border><Border Background="#1D232D" CornerRadius="12" Padding="24" Margin="0,14,0,0"><StackPanel><TextBlock Text="02   转换选项" FontWeight="Bold" FontSize="17"/><WrapPanel Name="OptionsPanel" Margin="0,12,0,0"/><TextBlock Text="APK 导出位置" FontWeight="SemiBold" Margin="0,13,0,6"/><DockPanel><Button DockPanel.Dock="Right" Name="PickOutput" Content="浏览…"/><TextBox Name="Output"/></DockPanel><WrapPanel><CheckBox Name="SeparateOutput" Content="为每次转换创建独立子目录" IsChecked="False"/><Button Name="OpenOutput" Content="打开导出目录" Padding="10,6"/></WrapPanel><TextBlock Name="OutputHint" Text="导出位置自动保存。构建在 WSL Linux 磁盘完成，仅导出 APK 和报告；保留工程或失败时，Linux 工作路径见日志。" TextWrapping="Wrap" Foreground="#9BA7B7" Margin="0,6,0,0"/></StackPanel></Border><WrapPanel Margin="0,20,0,0"><Button Name="Start" Content="开始转换  →" Background="#91E2B2" Foreground="#14291F" FontWeight="Bold"/><Button Name="Open" Content="打开本次结果" IsEnabled="False"/></WrapPanel></StackPanel></ScrollViewer>
<ScrollViewer Name="PageEnv" Visibility="Collapsed" VerticalScrollBarVisibility="Auto"><StackPanel><TextBlock Text="环境中心" FontSize="31" FontWeight="Bold"/><TextBlock Text="自动准备运行原版转换核心所需的 Linux 环境。" Foreground="#9BA7B7" Margin="0,7,0,22"/><Border Background="#1D232D" CornerRadius="12" Padding="24"><StackPanel><TextBlock Text="运行环境" FontSize="18" FontWeight="Bold"/><TextBlock Text="Windows / WSL2 / Ubuntu" Foreground="#91E2B2" Margin="0,14,0,8"/><TextBlock Text="Python、Rust、Git 及转换依赖将通过自动配置安装。Android 工具链由原版后端按需准备。" TextWrapping="Wrap" Foreground="#A0AAB9"/><ProgressBar Name="Busy" Height="5" Margin="0,20,0,10" IsIndeterminate="False" Foreground="#91E2B2" Background="#303744"/><WrapPanel Margin="0,12,0,0"><Button Name="Setup" Content="一键配置 / 修复" Background="#91E2B2" Foreground="#14291F"/><Button Name="Check" Content="检查环境"/><Button Name="OpenConfig" Content="打开配置文件"/></WrapPanel></StackPanel></Border><Border Background="#1D232D" CornerRadius="12" Padding="24" Margin="0,14,0,0"><StackPanel><TextBlock Text="内置后端" FontSize="18" FontWeight="Bold"/><TextBlock Name="EnvBackendVersion" Text="内置后端：game-pc2and · 原始压缩包" Margin="0,12,0,5"/><TextBlock Text="保留原版引擎逻辑；仅新增 Studio 公开契约。首次配置需要联网，可能需要管理员授权和重启。硬件虚拟化未启用时，将提供操作指引。" TextWrapping="Wrap" Foreground="#A0AAB9"/></StackPanel></Border></StackPanel></ScrollViewer>
<Grid Name="PageLog" Visibility="Collapsed"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/></Grid.RowDefinitions><StackPanel Margin="0,0,0,16"><TextBlock Text="任务与进度" FontSize="31" FontWeight="Bold"/><TextBlock Text="阶段状态、真实下载进度和构建日志" Foreground="#9BA7B7" Margin="0,7,0,12"/><Border Background="#1D232D" CornerRadius="10" Padding="16" Margin="0,0,0,12"><StackPanel><DockPanel><TextBlock Name="Elapsed" DockPanel.Dock="Right" Foreground="#A0AAB9" Text="00:00:00"/><TextBlock Name="TaskTitle" Text="尚无任务" FontWeight="Bold" FontSize="16"/></DockPanel><TextBlock Name="Phase" Text="等待启动" Foreground="#91E2B2" Margin="0,12,0,5" TextWrapping="Wrap"/><ProgressBar Name="OverallProgress" Height="8" Foreground="#91E2B2" Background="#303744" Maximum="5"/><TextBlock Name="PhaseDetail" Text="整体百分比仅在有确定总量时显示" Foreground="#A0AAB9" TextWrapping="Wrap" Margin="0,5,0,9"/><DockPanel><TextBlock Name="TransferValue" DockPanel.Dock="Right" Text="—" Foreground="#91E2B2"/><TextBlock Name="TransferLabel" Text="当前操作" Foreground="#A0AAB9" TextWrapping="Wrap"/></DockPanel><ProgressBar Name="TransferProgress" Height="6" Foreground="#82B7F0" Background="#303744" Margin="0,6,0,0"/><TextBlock Name="TaskResult" Text="" Foreground="#A0AAB9" TextWrapping="Wrap" Margin="0,9,0,0"/></StackPanel></Border><WrapPanel><Button Name="CopyLog" Content="复制日志"/><Button Name="OpenLogs" Content="打开日志目录"/><Button Name="TaskOpen" Content="打开本次导出" IsEnabled="False"/><Button Name="Retry" Content="返回工作台"/><Button Name="CancelTask" Content="取消任务" IsEnabled="False"/><CheckBox Name="FollowLog" Content="自动滚动" IsChecked="True"/></WrapPanel></StackPanel><TextBox Grid.Row="1" Name="Log" FontFamily="Consolas" FontSize="13" IsReadOnly="True" AcceptsReturn="True" TextWrapping="Wrap" VerticalScrollBarVisibility="Auto"/></Grid>
<Grid Name="PageHistory" Visibility="Collapsed"><Grid.RowDefinitions><RowDefinition Height="Auto"/><RowDefinition Height="*"/><RowDefinition Height="Auto"/></Grid.RowDefinitions><StackPanel Margin="0,0,0,16"><TextBlock Text="转换记录" FontSize="31" FontWeight="Bold"/><TextBlock Text="在本机保留任务状态、导出目录和完整日志。" Foreground="#9BA7B7" Margin="0,7,0,12"/></StackPanel><ListBox Grid.Row="1" Name="HistoryList" DisplayMemberPath="title" Background="#1D232D" Foreground="#E9EDF4" BorderBrush="#353D4B" Padding="8"/><StackPanel Grid.Row="2" Margin="0,12,0,0"><TextBlock Name="HistoryDetail" Text="选择记录查看详情" Foreground="#A0AAB9" TextWrapping="Wrap" Margin="0,0,0,12"/><WrapPanel><Button Name="HistoryOpen" Content="打开导出目录" IsEnabled="False"/><Button Name="HistoryLog" Content="查看原始日志" IsEnabled="False"/><Button Name="HistoryReuse" Content="重新使用导入配置" IsEnabled="False"/><Button Name="ClearHistory" Content="清空记录"/></WrapPanel></StackPanel></Grid><StackPanel Name="PageAbout" Visibility="Collapsed"><TextBlock Text="关于应用" FontSize="31" FontWeight="Bold"/><Border Background="#1D232D" CornerRadius="12" Padding="24" Margin="0,22,0,0"><StackPanel><TextBlock Text="PC2Android Studio" FontSize="23" FontWeight="Bold"/><TextBlock Name="VersionLine" Text="" Foreground="#91E2B2" Margin="0,10,0,15"/><TextBlock Text="转换核心：SpellingDragon / game-pc2and。引擎逻辑不变；仅新增 Studio 公开契约。" TextWrapping="Wrap"/><Button Name="Repo" Content="查看原项目" HorizontalAlignment="Left" Margin="0,18,0,0"/></StackPanel></Border></StackPanel>
</Grid><TextBlock Grid.Row="2" Text="本地工作模式  ·  APK 构建通过不代表实机可玩" Foreground="#8692A3" FontSize="11" Margin="0,14,0,0"/></Grid></Grid></Window>
'@
$win=[Windows.Markup.XamlReader]::Load((New-Object System.Xml.XmlNodeReader $xaml))
$launcher=Join-Path $PSScriptRoot 'PC2Android-Studio.exe'
try{$win.Icon=[Windows.Media.Imaging.BitmapFrame]::Create([Uri]::new((Join-Path $PSScriptRoot 'Studio.ico')))}catch{}
$win.TaskbarItemInfo=New-Object Windows.Shell.TaskbarItemInfo
$win.Add_SourceInitialized({try{[StudioShell]::Window((New-Object Windows.Interop.WindowInteropHelper($win)).Handle,$launcher)}catch{}})
function Start-HiddenTask([string]$exe,[string]$arguments,[string]$stdout,[string]$stderr){
 $psi=New-Object Diagnostics.ProcessStartInfo
 $psi.FileName=$launcher; $psi.UseShellExecute=$false; $psi.CreateNoWindow=$true
 $a=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($exe));$b=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($arguments))
 $psi.Arguments='--worker '+$a+' '+$b+' '+(ArgQuote $stdout)+' '+(ArgQuote $stderr)
 return [Diagnostics.Process]::Start($psi)
}
foreach($n in 'Setup','Check','OpenConfig','PickFile','Pick','Source','ImportZone','OptionsPanel','Start','Open','Status','Log','NavBuild','NavEnv','NavLog','NavAbout','PageBuild','PageEnv','PageLog','PageAbout','Busy','CopyLog','OpenLogs','Repo','Output','PickOutput','SeparateOutput','OpenOutput','OutputHint','Elapsed','TaskTitle','Phase','OverallProgress','PhaseDetail','TransferValue','TransferLabel','TransferProgress','TaskResult','TaskOpen','Retry','FollowLog','NavHistory','PageHistory','HistoryList','HistoryDetail','HistoryOpen','HistoryLog','HistoryReuse','ExitApp','CancelTask','ClearHistory','VersionLine','CoreVersion','EnvBackendVersion'){Set-Variable -Name $n -Value $win.FindName($n)}
function Show-Page([string]$name){foreach($n in 'Build','Env','Log','History','About'){ $win.FindName('Page'+$n).Visibility=if($n -eq $name){'Visible'}else{'Collapsed'}; $win.FindName('Nav'+$n).Background=if($n -eq $name){'#294239'}else{'#1C222C'} }}
$NavBuild.Add_Click({Show-Page 'Build'});$NavEnv.Add_Click({Show-Page 'Env'});$NavLog.Add_Click({Show-Page 'Log'});$NavAbout.Add_Click({Show-Page 'About'});$NavHistory.Add_Click({Reload-History;Show-Page 'History'})
$CopyLog.Add_Click({if($Log.Text){[Windows.Clipboard]::SetText($Log.Text)}})
$OpenLogs.Add_Click({Start-Process explorer.exe -ArgumentList ('"'+$PSScriptRoot+'"')})
$Repo.Add_Click({Start-Process 'https://github.com/SpellingDragon/game-pc2and'})
$Output.Text=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'PC2Android Output'
$prefFile=Join-Path $PSScriptRoot 'studio-preferences.json'
try{if(Test-Path -LiteralPath $prefFile){$pref=Get-Content -LiteralPath $prefFile -Raw -Encoding UTF8 | ConvertFrom-Json;if($pref.output){$Output.Text=[string]$pref.output};if($null -ne $pref.separate){$SeparateOutput.IsChecked=[bool]$pref.separate}}}catch{}
$versionFile=Join-Path $PSScriptRoot 'VERSION'
$script:version=if(Test-Path -LiteralPath $versionFile){(Get-Content -LiteralPath $versionFile -Raw -Encoding UTF8).Trim()}else{'dev'}
function Save-Preferences {try{[pscustomobject]@{output=$Output.Text;separate=[bool]$SeparateOutput.IsChecked}|ConvertTo-Json|Set-Content -LiteralPath $prefFile -Encoding UTF8}catch{}}
$PickOutput.Add_Click({$d=New-Object Windows.Forms.FolderBrowserDialog;if([IO.Directory]::Exists($Output.Text)){$d.SelectedPath=$Output.Text};if($d.ShowDialog() -eq 'OK'){$Output.Text=$d.SelectedPath;Save-Preferences};$d.Dispose()})
$SeparateOutput.Add_Click({Save-Preferences});$Output.Add_LostFocus({Save-Preferences});$Source.Add_LostFocus({Update-StudioCatalog})
$OpenOutput.Add_Click({if([IO.Directory]::Exists($Output.Text)){Start-Process explorer.exe -ArgumentList (ArgQuote $Output.Text)}else{[Windows.MessageBox]::Show('导出目录尚不存在，开始任务后将自动创建。')|Out-Null}})
$Retry.Add_Click({if($script:mode -in @('prepare','setup','check')){Show-Page 'Env'}else{Show-Page 'Build'}})
$TaskOpen.Add_Click({if($script:taskOutput -and [IO.Directory]::Exists($script:taskOutput)){Start-Process explorer.exe -ArgumentList (ArgQuote $script:taskOutput)}})
$CancelTask.Add_Click({Request-Cancel})
$ExitApp.Add_Click({$win.Close()})
$historyFile=Join-Path $PSScriptRoot 'studio-history.jsonl'
function Reload-History {
 $HistoryList.Items.Clear();$HistoryDetail.Text='选择记录查看详情';$HistoryOpen.IsEnabled=$false;$HistoryLog.IsEnabled=$false;$HistoryReuse.IsEnabled=$false
 if(Test-Path -LiteralPath $historyFile){$rows=@(Get-Content -LiteralPath $historyFile -Encoding UTF8 -Tail 200);[array]::Reverse($rows);foreach($row in $rows){try{$entry=$row|ConvertFrom-Json;$HistoryList.Items.Add($entry)|Out-Null}catch{}}}
}
$ClearHistory.Add_Click({if([Windows.MessageBox]::Show('清空展示的历史记录？不会删除日志或 APK。','清空记录','YesNo','Question') -eq 'Yes'){Remove-Item -LiteralPath $historyFile -ErrorAction SilentlyContinue;Reload-History}})
$HistoryList.Add_SelectionChanged({$entry=$HistoryList.SelectedItem;if(!$entry){return};$HistoryDetail.Text=('来源: '+$entry.source+"`n导出: "+$entry.output+"`n日志: "+$entry.log+"`n耗时: "+$entry.elapsed);$HistoryOpen.IsEnabled=[IO.Directory]::Exists([string]$entry.output);$HistoryLog.IsEnabled=[IO.File]::Exists([string]$entry.log);$HistoryReuse.IsEnabled=(!$script:proc -or $script:proc.HasExited) -and (Test-Path -LiteralPath ([string]$entry.source))})
$HistoryOpen.Add_Click({$entry=$HistoryList.SelectedItem;if($entry -and [IO.Directory]::Exists([string]$entry.output)){Start-Process explorer.exe -ArgumentList (ArgQuote ([string]$entry.output))}})
$HistoryLog.Add_Click({$entry=$HistoryList.SelectedItem;if($entry -and [IO.File]::Exists([string]$entry.log)){Start-Process notepad.exe -ArgumentList (ArgQuote ([string]$entry.log))}})
$HistoryReuse.Add_Click({$entry=$HistoryList.SelectedItem;if(!$entry -or ($script:proc -and !$script:proc.HasExited)){return};$Source.Text=[string]$entry.source;$Output.Text=[string]$entry.base;$SeparateOutput.IsChecked=[bool]$entry.separate;Update-StudioCatalog;Set-OptionsSelection (Get-EntryOptions $entry);Save-Preferences;Show-Page 'Build'})
function Save-TaskHistory([int]$rc){
 if($script:mode -ne 'build' -or $script:historySaved){return};try{$state=if($script:cancelRequested){'已取消'}elseif($rc -ne 0){'失败'}elseif($script:taskDry){'检测完成'}elseif($script:result){'构建完成'}else{'退出成功，未找到 APK 标记'};$entry=[pscustomobject]@{title=((Get-Date -Format 'MM-dd HH:mm')+'  ·  '+$state+'  ·  '+[IO.Path]::GetFileName($script:taskSource.TrimEnd('\')));source=$script:taskSource;output=$script:taskOutput;base=$script:taskBase;separate=$script:taskSeparate;options=$script:taskOptions;log=$script:logfile;errorLog=$script:errfile;elapsed=$Elapsed.Text;exitCode=$rc;apk=$script:result};$entry|ConvertTo-Json -Depth 5 -Compress|Add-Content -LiteralPath $historyFile -Encoding UTF8;$script:historySaved=$true}catch{AddLog ('保存历史记录失败: '+$_.Exception.Message)}
}
function Read-SharedLog([string]$path){
 if(!(Test-Path -LiteralPath $path)){return ''}
 $fs=$null;$reader=$null
 try{$fs=[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete));$reader=[IO.StreamReader]::new($fs,[Text.Encoding]::UTF8,$true);return $reader.ReadToEnd()}finally{if($reader){$reader.Dispose()}elseif($fs){$fs.Dispose()}}
}
$script:ready=$false;$script:result=$null;$script:taskOutput=$null;$script:downloadLog=$null;$script:proc=$null;$script:mode='';$script:logfile=$null;$script:errfile=$null;$script:historySaved=$false
$script:optionDefs=@();$script:optionControls=@{};$script:catalogFromBackend=$false;$script:backendVersion='';$script:taskOptions=$null;$script:closing=$false
$script:configTemplate=@'
{
  "//": {
    "hymt3": "本地模型翻译：localization_source（auto/none/workbook/hymt3）、target_language、model、server、cache、workers、limit、model_url；留空（null）即自动",
    "toolchain": "工具链路径：sdk、java_home、gradle；留空（null）即自动"
  },
  "hymt3": {
    "model": null,
    "server": null,
    "cache": null,
    "workers": null,
    "limit": null,
    "model_url": null,
    "target_language": null,
    "localization_source": null
  },
  "toolchain": {
    "sdk": null,
    "java_home": null,
    "gradle": null
  }
}
'@
function New-OptionControl($option){
 $id=[string]$option.id
 $name='Opt_'+$id
 $container=New-Object Windows.Controls.StackPanel
 $container.Orientation='Horizontal'
 $container.Margin='0,6,20,6'
 $kind='bool'
 if([string]$option.type -eq 'choice'){$kind='choice'}
 if($kind -eq 'choice'){
  $label=New-Object Windows.Controls.TextBlock
  $label.Text=[string]$option.label
  $label.Foreground='#A0AAB9'
  $label.VerticalAlignment='Center'
  $label.Margin='0,0,10,0'
  $container.Children.Add($label)|Out-Null
  $control=New-Object Windows.Controls.ComboBox
  $control.Name=$name
  foreach($choice in @($option.choices)){
   if($null -eq $choice){continue}
   $item=New-Object Windows.Controls.ComboBoxItem
   $item.Content=[string]$choice.label
   $item.Tag=[string]$choice.value
   $control.Items.Add($item)|Out-Null
  }
  $default=[string]$option.default
  foreach($item in $control.Items){if([string]$item.Tag -eq $default){$control.SelectedItem=$item}}
  $control.Add_SelectionChanged({Update-OptionVisibility})
 }else{
  $control=New-Object Windows.Controls.CheckBox
  $control.Name=$name
  $control.Content=[string]$option.label
  $control.IsChecked=[bool]$option.default
  $control.Add_Click({Update-OptionVisibility})
 }
 if($option.help){$control.ToolTip=[string]$option.help}
 $container.Children.Add($control)|Out-Null
 return @{kind=$kind;control=$control;container=$container}
}
function Render-Options($payload){
 $panel=$win.FindName('OptionsPanel')
 if(!$panel){return}
 $panel.Children.Clear()
 $script:optionControls=@{}
 $script:optionDefs=@()
 $script:catalogFromBackend=$false
 $options=$null
 if($payload -and $payload.PSObject.Properties['options'] -and $payload.options){$options=@($payload.options)}
 if($options -and $options.Count){
  $script:catalogFromBackend=$true
 }else{
  $options=@(
   [pscustomobject]@{id='keep_work';flag='--keep-work';type='bool';label='保留构建工程';help='';default=$false},
   [pscustomobject]@{id='dry_run';flag='--dry-run';type='bool';label='仅检测 (Dry-run)';help='';default=$false},
   [pscustomobject]@{id='cheat';flag='--cheat';type='bool';label='价格/经验作弊';help='';default=$false})
 }
 foreach($option in $options){
  if($null -eq $option){continue}
  $id=[string]$option.id
  if(!$id){continue}
  $entry=New-OptionControl $option
  $panel.Children.Add($entry.container)|Out-Null
  $script:optionControls[$id]=$entry
  $requires=$null
  if($option.PSObject.Properties['requires']){$requires=$option.requires}
  $flag=''
  if($option.PSObject.Properties['flag']){$flag=[string]$option.flag}
  $script:optionDefs+=[pscustomobject]@{id=$id;flag=$flag;kind=$entry.kind;requires=$requires}
 }
 Update-OptionVisibility
}
function Get-OptionValue([string]$id){
 $entry=$script:optionControls[$id]
 if(!$entry){return $null}
 if($entry.kind -eq 'bool'){return [bool]$entry.control.IsChecked}
 $item=$entry.control.SelectedItem
 if(!$item){return $null}
 return [string]$item.Tag
}
function Update-OptionVisibility {
 foreach($def in $script:optionDefs){
  $entry=$script:optionControls[$def.id]
  if(!$entry){continue}
  $visible=$true
  if($def.requires){
   foreach($property in $def.requires.PSObject.Properties){
    if((Get-OptionValue $property.Name) -ne [string]$property.Value){$visible=$false}
   }
  }
  if($visible){$entry.container.Visibility='Visible'}else{$entry.container.Visibility='Collapsed'}
 }
}
function Get-OptionsSelection {
 $selection=@{}
 foreach($def in $script:optionDefs){
  $value=Get-OptionValue $def.id
  if($null -eq $value){continue}
  $selection[$def.id]=$value
 }
 return $selection
}
function Set-OptionsSelection($map){
 if(!$map){return}
 foreach($def in $script:optionDefs){
  if(!$map.ContainsKey($def.id)){continue}
  $entry=$script:optionControls[$def.id]
  if(!$entry){continue}
  $value=$map[$def.id]
  if($entry.kind -eq 'bool'){$entry.control.IsChecked=[bool]$value;continue}
  foreach($item in $entry.control.Items){if([string]$item.Tag -eq [string]$value){$entry.control.SelectedItem=$item}}
 }
 Update-OptionVisibility
}
function Get-EntryOptions($entry){
 $map=@{}
 if(!$entry){return $map}
 if($entry.PSObject.Properties['options'] -and $entry.options){
  foreach($property in $entry.options.PSObject.Properties){$map[[string]$property.Name]=$property.Value}
  return $map
 }
 if($entry.PSObject.Properties['keep']){$map['keep_work']=[bool]$entry.keep}
 if($entry.PSObject.Properties['dry']){$map['dry_run']=[bool]$entry.dry}
 if($entry.PSObject.Properties['cheat']){$map['cheat']=[bool]$entry.cheat}
 return $map
}
function Set-VersionLabels {
 $v=[string]$script:backendVersion
 if($v){$CoreVersion.Text='转换核心 '+$v}else{$CoreVersion.Text='转换核心'}
 if($v){$EnvBackendVersion.Text='内置后端：game-pc2and '+$v+' · 原始压缩包'}else{$EnvBackendVersion.Text='内置后端：game-pc2and · 原始压缩包'}
 if($v){$VersionLine.Text='Studio '+$script:version+' · Windows 图形界面 · Core '+$v}else{$VersionLine.Text='Studio '+$script:version+' · Windows 图形界面'}
}
function Invoke-StudioInspect([string]$source){
 if([string]::IsNullOrWhiteSpace($source)){return $null}
 if(!(Test-Path -LiteralPath $source)){return $null}
 if(!$script:ready){return $null}
 if($script:closing){return $null}
 if($script:proc -and !$script:proc.HasExited){return $null}
 $stamp=Get-Date -Format 'yyyyMMdd-HHmmss-fff'
 $outFile=Join-Path $PSScriptRoot ('inspect-output-'+$stamp+'.log')
 $errFile=Join-Path $PSScriptRoot ('inspect-error-'+$stamp+'.log')
 $payload=$null
 try{
  $full=(Get-Item -LiteralPath $source -ErrorAction Stop).FullName
  $cmd=(BackendPrefix)+'p=$(wslpath -a '+(LinuxQuote $full)+'); "$HOME/.pc2android/venv/bin/python" -u skills/pc2android/scripts/pc2android.py --studio-inspect "$p"'
  $arguments='-d '+(ArgQuote (Get-StudioDistro))+' -u pc2studio -- bash -lc '+(ArgQuote ('echo '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($cmd))+' | base64 -d | bash 2>&1'))
  $process=Start-HiddenTask (Join-Path $env:SystemRoot 'System32\wsl.exe') $arguments $outFile $errFile
  if(!$process.WaitForExit(120000)){try{& taskkill.exe /PID $process.Id /T /F | Out-Null}catch{}}
  else{
   $lines=@((Read-SharedLog $outFile) -split '[\r\n]+' | Where-Object {$_ -match '^\s*\{' -and $_ -match '"contract"'} | Select-Object -Last 1)
   if($lines.Count){$payload=$lines[0]|ConvertFrom-Json}
  }
 }catch{}
 finally{
  foreach($file in @($outFile,$errFile)){if(Test-Path -LiteralPath $file){Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue}}
 }
 if($payload -and $payload.PSObject.Properties['contract'] -and $payload.contract -eq 1){return $payload}
 return $null
}
function Update-StudioCatalog {
 try{
  $payload=Invoke-StudioInspect $Source.Text
  Render-Options $payload
  if($payload -and $payload.PSObject.Properties['backend_version'] -and $payload.backend_version){
   $script:backendVersion=[string]$payload.backend_version
   Set-VersionLabels
  }
  if(!$payload){AddLog '未能读取转换选项，已回退为默认选项。'}
 }catch{AddLog ('读取转换选项失败: '+$_.Exception.Message)}
}
function Get-ConfigDistro {
 $names=@()
 try{
  $info=New-Object Diagnostics.ProcessStartInfo
  $info.FileName=Join-Path $env:SystemRoot 'System32\wsl.exe'
  $info.Arguments='--list --quiet'
  $info.UseShellExecute=$false;$info.CreateNoWindow=$true
  $info.RedirectStandardOutput=$true;$info.RedirectStandardError=$true
  $process=[Diagnostics.Process]::Start($info)
  $text=$process.StandardOutput.ReadToEnd()
  $process.WaitForExit(15000)|Out-Null
  $process.Dispose()
  $names=@($text -split '[\r\n]+' | ForEach-Object {($_.Replace([string][char]0,'')).Trim()} | Where-Object {$_})
 }catch{}
 foreach($name in @('PC2Android-Ubuntu','Ubuntu','Ubuntu-24.04','Ubuntu-22.04')){if($names -contains $name){return $name}}
 return (Get-StudioDistro)
}
function Get-StudioUser([string]$distro){
 foreach($account in @('pc2studio','')){
  try{
   $info=New-Object Diagnostics.ProcessStartInfo
   $info.FileName=Join-Path $env:SystemRoot 'System32\wsl.exe'
   $arguments='-d '+(ArgQuote $distro)
   if($account){$arguments+=' -u '+(ArgQuote $account)}
   $arguments+=' -- whoami'
   $info.Arguments=$arguments
   $info.UseShellExecute=$false;$info.CreateNoWindow=$true
   $info.RedirectStandardOutput=$true;$info.RedirectStandardError=$true
   $process=[Diagnostics.Process]::Start($info)
   $text=$process.StandardOutput.ReadToEnd()
   $process.WaitForExit(15000)|Out-Null
   $process.Dispose()
   $name=($text.Replace([string][char]0,'')).Trim()
   if($name -match '^[A-Za-z_][A-Za-z0-9_.-]*$'){return $name}
  }catch{}
 }
 return $null
}
function Open-ConfigFile {
 $distro=Get-ConfigDistro
 $user=Get-StudioUser $distro
 if(!$user){throw '未能确认 WSL 用户名，请先完成一键配置。'}
 $dir='\\wsl$\'+$distro+'\home\'+$user+'\.pc2android'
 $file=Join-Path $dir 'config.json'
 if(!(Test-Path -LiteralPath $file)){
  if(!(Test-Path -LiteralPath $dir)){New-Item -ItemType Directory -Path $dir -Force|Out-Null}
  [IO.File]::WriteAllText($file,$script:configTemplate,(New-Object Text.UTF8Encoding($false)))
 }
 Start-Process notepad.exe -ArgumentList (ArgQuote $file)
}
Render-Options $null
Set-VersionLabels
function Begin-TaskProgress([string]$mode){
 $script:progressWarning=$false;$script:historySaved=$false;$script:startedAt=Get-Date;$script:phaseSeen='';$Elapsed.Text='00:00:00';$TaskTitle.Text=switch($mode){'prepare'{'环境自动配置'} 'setup'{'部署原版后端'} 'check'{'环境检查'} default{'APK 转换任务'}}
 $Phase.Text='正在启动';$OverallProgress.Value=0;$OverallProgress.IsIndeterminate=($mode -notin @('prepare','setup'));$PhaseDetail.Text='等待实际运行输出';$TransferProgress.Value=0;$TransferProgress.IsIndeterminate=$true;$TransferLabel.Text='当前操作';$TransferValue.Text='运行中';$TaskResult.Text='';$TaskOpen.IsEnabled=$false
 if($mode -eq 'build' -and $script:taskOutput){$TaskResult.Text='导出至 '+$script:taskOutput;$TaskOpen.IsEnabled=[IO.Directory]::Exists($script:taskOutput)}
 $Retry.Content='返回配置页面';if($mode -eq 'build'){$Retry.Content='返回工作台'}
}
function Update-TaskProgress([string]$out,[string]$err){
 $Elapsed.Text=((Get-Date)-$script:startedAt).ToString('hh\:mm\:ss');$phaseText='';$detail='';$count=-1
 if($script:mode -eq 'prepare'){
  $m=[regex]::Matches($out,'(?m)^\[([1-5])/5(?:\.([1-5]))?\]\s*([^\r\n]+)');if($m.Count){$last=$m[$m.Count-1];$n=[int]$last.Groups[1].Value;$count=$n-1;$phaseText=@('','检查 WSL2','准备 Ubuntu','安装系统依赖 / JDK','安装 Rust 与 Python','部署后端')[$n];$detail=$last.Groups[3].Value;if($last.Groups[2].Success){$phaseText+=' · '+$last.Groups[2].Value+'/5'}}
 }elseif($script:mode -eq 'setup'){$phaseText='部署并检查原版后端';$count=4;$detail='检查 Python 模块和原版 CLI'}elseif($script:mode -eq 'check'){$phaseText='检查基础环境';$detail='等待实际命令结果'}else{
  $lines=@($out -split '[\r\n]+' | Where-Object {$_ -match '^(Downloading |\s*saved |\s*retry |JDK ready:|STUDIO_PHASE:|STUDIO_ENGINE:|\+ .*?(cargo|rustup|gradle|apksigner|zipalign|gdre|godot)|> Task |\s*Compiling |\s*Updating |\s*Downloading |Preflight report:|APK=|SHA256=|Dry run complete)'});if($lines.Count){$detail=$lines[-1];$phaseText=switch -Regex ($detail){'^STUDIO_PHASE:'{$detail.Substring(13).Trim();break} '^STUDIO_ENGINE:'{'已识别游戏引擎';break} '^APK=|^SHA256=|^STUDIO_EXPORTED_APK=' {'输出 APK / 计算校验值';break} '^Dry run complete'{'检测与资源预处理';break} 'Preflight report:|apksigner|zipalign'{'签名及完整性验证';break} 'gradle|^> Task'{'Gradle 构建';break} 'cargo|rustup|Compiling|Updating'{'Rust / 原生组件构建';break} 'Downloading|saved|retry'{'获取工具链或依赖';break} 'gdre|godot'{'Godot 恢复与构建';break} default{'准备构建环境'}}}
 }
 if($phaseText){$script:Phase.Text=$phaseText;$PhaseDetail.Text=$detail}
 $eventLine=@($out -split '[\r\n]+' | Where-Object {$_ -match '^STUDIO_EVENT '} | Select-Object -Last 1)
 if($eventLine.Count){try{$evt=$eventLine[0].Substring(13)|ConvertFrom-Json;$label=switch([string]$evt.phase){'inspect'{'识别游戏引擎'} 'build'{'构建 APK'} 'verify'{'签名及完整性验证'} 'export'{'导出 APK'} 'dry-run'{'检测与资源预处理'} 'cancelled'{'已取消'} default{[string]$evt.phase}};if($label){$Phase.Text=$label};$d=@();if($evt.engine){$d+='引擎 '+$evt.engine};if($evt.name){$d+=[string]$evt.name};if($evt.message){$d+=[string]$evt.message};if($d.Count){$PhaseDetail.Text=$d -join ' · '};if($null -ne $evt.percent){$OverallProgress.IsIndeterminate=$false;$OverallProgress.Value=[double]$evt.percent/20;$win.TaskbarItemInfo.ProgressState='Normal';$win.TaskbarItemInfo.ProgressValue=[double]$evt.percent/100}}catch{}}if($count -ge 0){$OverallProgress.IsIndeterminate=$false;$OverallProgress.Value=$count;$win.TaskbarItemInfo.ProgressState='Normal';$win.TaskbarItemInfo.ProgressValue=$count/5.0;$Busy.IsIndeterminate=$false;$Busy.Value=$count*20;$PhaseDetail.Text="已完成 $count/5 个配置阶段 · $detail"}
 # The sidecar contains only measurements actually reported by curl. Expire stale measurements.
 $TransferProgress.IsIndeterminate=$true;$TransferValue.Text='总量未知';$TransferLabel.Text='当前操作 · 等待工具输出'
 $tail=@($out -split '[\r\n]+' | Where-Object {$_ -and $_ -notmatch '安装进程仍在运行'} | Select-Object -Last 1)
 if($tail.Count -and $tail[0] -match 'Building\s+\[[^\]]+\]\s+(\d+)\s*/\s*(\d+)'){$done=[double]$Matches[1];$total=[double]$Matches[2];if($total -gt 0 -and $done -le $total){$TransferLabel.Text='Cargo 编译任务';$TransferProgress.IsIndeterminate=$false;$TransferProgress.Value=100*$done/$total;$TransferValue.Text=('{0}/{1}' -f $done,$total)}}
 elseif($tail.Count -and $tail[0] -match '(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)\s*(kB|MB|GB)\b'){$done=[double]$Matches[1];$total=[double]$Matches[2];$unit=$Matches[3];if($total -gt 0 -and $done -le $total){$TransferLabel.Text='工具报告的下载量';$TransferProgress.IsIndeterminate=$false;$TransferProgress.Value=100*$done/$total;$TransferValue.Text=('{0}/{1} {2}' -f $done,$total,$unit)}}
 if($script:downloadLog -and (Test-Path -LiteralPath $script:downloadLog)){
  try{$events=Read-SharedLog $script:downloadLog;$rows=@($events -split '\r?\n'|Where-Object {$_ -match '^\{'});if($rows.Count){$evt=$rows[-1]|ConvertFrom-Json;$age=([DateTimeOffset]::UtcNow.ToUnixTimeSeconds()-[long]$evt.time);if($age -le 15 -and $evt.state -eq 'active'){$TransferLabel.Text='下载 · '+$evt.label;if($null -ne $evt.percent){$TransferProgress.IsIndeterminate=$false;$TransferProgress.Value=[double]$evt.percent;$TransferValue.Text=('{0:N1}%' -f [double]$evt.percent)}}}}catch{}
 }
}
function Finish-TaskProgress([int]$rc){
 $OverallProgress.IsIndeterminate=$false;$TransferProgress.IsIndeterminate=$false;$TransferProgress.Value=0;$TransferValue.Text='—';$TransferLabel.Text='当前操作已结束';$Elapsed.Text=((Get-Date)-$script:startedAt).ToString('hh\:mm\:ss')
 if($rc -eq 0){$OverallProgress.Value=5;$Phase.Text='任务已完成';$PhaseDetail.Text=if($script:mode -eq 'build'){'进程正常结束；APK 仍需实机验证'}else{'进程正常结束'}}elseif($rc -eq 10){$Phase.Text='等待系统重启';$PhaseDetail.Text='登录后继续配置'}else{$Phase.Text='任务未完成';$PhaseDetail.Text="退出码 $rc · 请查看下方日志"}
 if($script:cancelRequested){$Phase.Text='任务已取消';$PhaseDetail.Text='后台任务已停止；Linux 工作目录按保留策略留存';$TaskResult.Text='已取消，未导出 APK';$TaskOpen.IsEnabled=$false}
 elseif($script:mode -eq 'build' -and $script:taskOutput){$TaskOpen.IsEnabled=[IO.Directory]::Exists($script:taskOutput);$TaskResult.Text='导出至 '+$script:taskOutput}
}
function AddLog($s){$Log.AppendText("$s`r`n");$Log.ScrollToEnd()}
function LinuxQuote([string]$s){return "'"+$s.Replace("'","'\''")+"'"}
function ArgQuote([string]$s){if($s.Length -gt 0 -and $s -notmatch '[\s"]'){return $s};return '"'+($s -replace '(\\*)"','$1$1\"' -replace '(\\+)$','$1$1')+'"'}
function Get-StudioDistro { $f=Join-Path $PSScriptRoot 'distro.txt'; if(Test-Path -LiteralPath $f){$d=(Get-Content -LiteralPath $f -Raw).Trim();if($d -in @('PC2Android-Ubuntu','Ubuntu','Ubuntu-24.04','Ubuntu-22.04')){return $d}};return 'Ubuntu' }
function Run([string]$cmd,[string]$mode){
 if($script:proc -and !$script:proc.HasExited){return}
 $script:mode=$mode;$script:cancelRequested=$false;$script:cancelAt=$null;$CancelTask.IsEnabled=($mode -eq 'build');Show-Page 'Log';Begin-TaskProgress $mode;$Busy.IsIndeterminate=$true;$win.TaskbarItemInfo.ProgressState='Indeterminate';$script:result=$null;$Open.IsEnabled=$false;$Log.Clear();$Status.Text='运行中';$Start.IsEnabled=$false;$Setup.IsEnabled=$false;$Check.IsEnabled=$false
 $stamp=Get-Date -Format 'yyyyMMdd-HHmmss-fff';$script:logfile=Join-Path $PSScriptRoot ($mode+'-output-'+$stamp+'.log');$script:errfile=Join-Path $PSScriptRoot ($mode+'-error-'+$stamp+'.log');if($mode -eq 'build'){$script:downloadLog=Join-Path $PSScriptRoot ('download-'+$stamp+'.jsonl');$script:cancelFile=Join-Path $PSScriptRoot ('cancel-'+$stamp+'.flag');Remove-Item -LiteralPath $script:cancelFile -ErrorAction SilentlyContinue;$cmd=('export PC2_PROGRESS_FILE=$(wslpath -a '+(LinuxQuote $script:downloadLog)+'); export STUDIO_CANCEL_FILE=$(wslpath -a '+(LinuxQuote $script:cancelFile)+'); export CARGO_TERM_COLOR=never CARGO_TERM_PROGRESS_WHEN=always CARGO_TERM_PROGRESS_WIDTH=100; '+$cmd)}else{$script:downloadLog=$null;$script:cancelFile=$null}
 try{$script:proc=Start-HiddenTask (Join-Path $env:SystemRoot 'System32\wsl.exe') ('-d '+(ArgQuote (Get-StudioDistro))+' -u pc2studio -- bash -lc '+(ArgQuote ('echo '+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($cmd))+' | base64 -d | bash 2>&1'))) $script:logfile $script:errfile;$timer.Start()}catch{$Busy.IsIndeterminate=$false;$win.TaskbarItemInfo.ProgressState='None';AddLog $_;Finish-TaskProgress 1;$Status.Text='启动失败';$Start.IsEnabled=$script:ready;$Setup.IsEnabled=$true;$Check.IsEnabled=$true}
}
function Request-Cancel {
 if(!$script:proc -or $script:proc.HasExited -or $script:cancelRequested){return}
 $script:cancelRequested=$true;$script:cancelAt=Get-Date
 if($script:cancelFile){try{Set-Content -LiteralPath $script:cancelFile -Value 'cancel' -Encoding ASCII}catch{AddLog ('无法写入取消标记: '+$_.Exception.Message)}}
 $CancelTask.IsEnabled=$false;$Status.Text='正在取消…';$Phase.Text='正在取消';$PhaseDetail.Text='等待后台进程安全退出；超时后将终止进程树'
 AddLog '已请求取消任务。Linux 工作目录会在退出后保留。'
}
$timer=New-Object Windows.Threading.DispatcherTimer;$timer.Interval=[TimeSpan]::FromMilliseconds(700)
$timer.Add_Tick({
 if($script:cancelRequested -and $script:proc -and !$script:proc.HasExited -and $script:cancelAt -and ((Get-Date)-$script:cancelAt).TotalSeconds -ge 20){AddLog '取消失败超时，终止后台进程树';try{& taskkill.exe /PID $script:proc.Id /T /F | Out-Null}catch{};$script:cancelAt=$null}
 try{$out=(Read-SharedLog $script:logfile);$err=(Read-SharedLog $script:errfile);$all=$out+"`r`n"+$err;if($all.Length -gt 250000){$all="[仅显示最新日志；完整文件可在日志目录查看]`r`n"+$all.Substring($all.Length-250000)};if($Log.Text -ne $all){$Log.Text=$all;if($FollowLog.IsChecked){$Log.ScrollToEnd()}};try{Update-TaskProgress $out $err}catch{if(!$script:progressWarning){$script:progressWarning=$true;AddLog ('进度显示异常（后台任务继续）: '+$_.Exception.Message+' · '+$_.InvocationInfo.PositionMessage)}}
 if($script:proc.HasExited){$timer.Stop();$Busy.IsIndeterminate=$false;$win.TaskbarItemInfo.ProgressState='None';$script:proc.WaitForExit();$rc=$script:proc.ExitCode;$CancelTask.IsEnabled=$false;if($script:cancelFile){Remove-Item -LiteralPath $script:cancelFile -ErrorAction SilentlyContinue};Finish-TaskProgress $rc;$Status.Text=if($script:cancelRequested){'已取消'}else{"退出码 $rc"};if($rc -ne 0 -and $script:mode -in @('prepare','setup','check')){$script:ready=$false};if($rc -ne 0 -and $rc -ne 10){$win.TaskbarItemInfo.ProgressState='Error';$win.TaskbarItemInfo.ProgressValue=1};$Start.IsEnabled=$script:ready;$Setup.IsEnabled=$true;$Check.IsEnabled=$true
 if($script:mode -eq 'prepare'){if($rc -eq 10){$Status.Text='请重启 Windows，登录后自动继续';[Windows.MessageBox]::Show('请保存工作并重启 Windows。下次登录将自动继续配置。','需要重启')|Out-Null}elseif($rc -eq 20){$Status.Text='需要检查硬件虚拟化';Show-Page 'Env';[Windows.MessageBox]::Show('请打开任务管理器 > 性能 > CPU，检查虚拟化是否启用。若未启用，请在 BIOS/UEFI 开启 Intel VT-x 或 AMD SVM；若已启用，请查看任务日志中的 WSL 错误。返回软件点击一键配置即可继续。','虚拟化检查')|Out-Null}elseif($rc -eq 0){Run ((BackendPrefix)+'python3 skills/pc2android/scripts/pc2android.py --help; echo BACKEND_READY') 'setup';return}else{$Status.Text='配置失败，请查看日志并重试'}}
 if($rc -eq 0 -and $script:mode -in @('setup','check')){$script:ready=$true;$Start.IsEnabled=$true;$Status.Text='环境就绪';if($script:mode -eq 'setup'){Set-Content -LiteralPath (Join-Path $PSScriptRoot 'setup-ready-v3.txt') -Value 'ready'};Update-StudioCatalog}
 if($rc -eq 0 -and $script:mode -eq 'build' -and !$script:taskDry -and $out -match '(?m)^STUDIO_EXPORTED_APK=([^\r\n]+)' ){$p=$Matches[1].Trim();if($p.StartsWith('/')){$script:result=$p;$Open.IsEnabled=$true;$Status.Text='构建返回成功 · 待实机验证';$TaskResult.Text='APK: '+$p}}
 if($script:mode -eq 'build' -and $rc -eq 0){if($script:taskDry){$Status.Text='检测完成（未生成 APK）';$PhaseDetail.Text='Dry-run 已结束，不代表 APK 已构建'}elseif(!$script:result){$Status.Text='进程退出成功 · 未发现 APK 标记';$PhaseDetail.Text='请检查导出目录与日志，未确认 APK 生成'}}
 Save-TaskHistory $rc; if($PageHistory.Visibility -eq 'Visible'){Reload-History}
 # Keep logs for troubleshooting.
 }}catch [IO.IOException]{return}catch{AddLog $_;$timer.Stop();$Busy.IsIndeterminate=$false;$win.TaskbarItemInfo.ProgressState='None';$Setup.IsEnabled=$true;$Check.IsEnabled=$true}
})
$Pick.Add_Click({$d=New-Object Windows.Forms.FolderBrowserDialog;if($d.ShowDialog() -eq 'OK'){$Source.Text=$d.SelectedPath;Update-StudioCatalog};$d.Dispose()})
$PickFile.Add_Click({$d=New-Object Microsoft.Win32.OpenFileDialog;$d.Filter='Game files|*.exe;*.pck|All files|*.*';if($d.ShowDialog()){$Source.Text=$d.FileName;Update-StudioCatalog}})
# Handle tunneling events on the entire import card before TextBox class handlers.
function Get-ImportDropPath($eventArgs){
 if(!$eventArgs.Data.GetDataPresent([Windows.DataFormats]::FileDrop)){return $null}
 $paths=@($eventArgs.Data.GetData([Windows.DataFormats]::FileDrop))
 if($paths.Count -ne 1 -or [string]::IsNullOrWhiteSpace([string]$paths[0])){return $null}
 if([IO.Directory]::Exists([string]$paths[0]) -or [IO.File]::Exists([string]$paths[0])){return [string]$paths[0]}
 return $null
}
function Reset-ImportZone {$ImportZone.Background='#171D25';$ImportZone.BorderBrush='#45564F'}
$dragHandler=[Windows.DragEventHandler]{param($sender,$e)
 $p=Get-ImportDropPath $e
 if($p -and (($e.AllowedEffects -band [Windows.DragDropEffects]::Copy) -ne 0)){$e.Effects=[Windows.DragDropEffects]::Copy;$ImportZone.Background='#233A31';$ImportZone.BorderBrush='#91E2B2'}else{$e.Effects=[Windows.DragDropEffects]::None;Reset-ImportZone}
 $e.Handled=$true
}
$ImportZone.AddHandler([Windows.DragDrop]::PreviewDragEnterEvent,$dragHandler,$true)
$ImportZone.AddHandler([Windows.DragDrop]::PreviewDragOverEvent,$dragHandler,$true)
$ImportZone.AddHandler([Windows.DragDrop]::PreviewDragLeaveEvent,[Windows.DragEventHandler]{param($sender,$e) Reset-ImportZone},$true)
$ImportZone.AddHandler([Windows.DragDrop]::PreviewDropEvent,[Windows.DragEventHandler]{param($sender,$e)
 try{$p=Get-ImportDropPath $e;if($p){$Source.Text=$p;$e.Effects=[Windows.DragDropEffects]::Copy}else{$e.Effects=[Windows.DragDropEffects]::None}}finally{Reset-ImportZone;$e.Handled=$true}
 if($p){Update-StudioCatalog}
},$true)
$archive=Join-Path $PSScriptRoot 'game-pc2and-2.4.0.zip'
$shaFile=Join-Path $PSScriptRoot 'backend.sha256'
function Get-BackendSha {
 if(!(Test-Path -LiteralPath $shaFile)){throw '内置后端校验文件缺失，请重新安装。'}
 $value=(Get-Content -LiteralPath $shaFile -Raw -ErrorAction Stop).Trim().ToLowerInvariant()
 if($value -notmatch '^[0-9a-f]{64}$'){throw '内置后端校验文件损坏，请重新安装。'}
 return $value
}
function BackendPrefix {
 if(!(Test-Path -LiteralPath $archive)){throw '内置后端压缩包缺失，请重新安装。'}
 $sha=Get-BackendSha;$sha12=$sha.Substring(0,12);$a=LinuxQuote $archive
 return ('set -e; export PATH="$HOME/.cargo/bin:$PATH"; command -v python3; command -v git; command -v curl; command -v rustup; test -x "$HOME/.pc2android/venv/bin/python"; "$HOME/.pc2android/venv/bin/python" -c "import PIL, websocket"; root="$HOME/.local/share/pc2android-studio"; backend="$root/backend-2.4.0-'+$sha12+'"; mkdir -p "$root"; if [ ! -f "$backend/skills/pc2android/scripts/pc2android.py" ]; then a=$(wslpath -a '+$a+'); printf "%s  %s\n" '+$sha+' "$a" | sha256sum -c -; tmp=$(mktemp -d "$root/backend-XXXXXX"); python3 -m zipfile -e "$a" "$tmp"; test -f "$tmp/skills/pc2android/scripts/pc2android.py"; if [ -e "$backend" ]; then echo "Backend directory incomplete; remove or rename it before retrying"; exit 1; fi; mv "$tmp" "$backend"; fi; cd "$backend"; ')
}
function Start-Prepare {
 if($script:proc -and !$script:proc.HasExited){return}
 $script:ready=$false;$script:mode='prepare';$script:downloadLog=$null;Show-Page 'Log';Begin-TaskProgress 'prepare';$Busy.IsIndeterminate=$true;$win.TaskbarItemInfo.ProgressState='Indeterminate';$Log.Clear();$Status.Text='自动配置中';$Start.IsEnabled=$false;$Setup.IsEnabled=$false;$Check.IsEnabled=$false
 $stamp=Get-Date -Format 'yyyyMMdd-HHmmss-fff';$script:logfile=Join-Path $PSScriptRoot ('setup-output-'+$stamp+'.log');$script:errfile=Join-Path $PSScriptRoot ('setup-error-'+$stamp+'.log')
 try{$script:proc=Start-HiddenTask (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe') ('-NoProfile -ExecutionPolicy Bypass -File '+(ArgQuote (Join-Path $PSScriptRoot 'Prepare.ps1'))) $script:logfile $script:errfile;$timer.Start()}catch{$Busy.IsIndeterminate=$false;$win.TaskbarItemInfo.ProgressState='None';AddLog $_;Finish-TaskProgress 1;$Status.Text='配置启动失败';$Setup.IsEnabled=$true;$Check.IsEnabled=$true}
}
$Setup.Add_Click({if([Windows.MessageBox]::Show('自动安装专用 Ubuntu 或复用已有 Ubuntu WSL，安装系统依赖并创建专用 Linux 用户 pc2studio，安装 Rust，部署内置后端。需要联网，可能需要管理员授权和重启。是否继续？','自动配置','YesNo','Question') -eq 'Yes'){Start-Prepare}})
$Check.Add_Click({try{Run ((BackendPrefix)+'python3 --version; git --version; curl --version; echo "Bundled backend present"') 'check'}catch{AddLog $_}})
$OpenConfig.Add_Click({try{Open-ConfigFile}catch{[Windows.MessageBox]::Show($_.Exception.Message,'无法打开配置文件')|Out-Null}})
$Start.Add_Click({
 try{
  if(!(Test-Path -LiteralPath $Source.Text)){throw '请选择有效游戏路径。'}
  $p=(Get-Item -LiteralPath $Source.Text -ErrorAction Stop).FullName
  $srcDir=if([IO.Directory]::Exists($p)){$p}else{[IO.Path]::GetDirectoryName($p)}
  if([string]::IsNullOrWhiteSpace($Output.Text) -or $Output.Text -notmatch '^[A-Za-z]:\\'){throw '请选择 Windows 本地磁盘的绝对导出路径，例如 D:\APK。'}
  $base=[IO.Path]::GetFullPath($Output.Text.Trim());$srcFull=[IO.Path]::GetFullPath($srcDir).TrimEnd('\')+'\';$outFull=$base.TrimEnd('\')+'\'
  if($outFull.StartsWith($srcFull,[StringComparison]::OrdinalIgnoreCase)){throw '导出目录不能位于原始游戏目录内，以免递归复制游戏资源。'}
  [IO.Directory]::CreateDirectory($base)|Out-Null
  $dest=$base
  if($SeparateOutput.IsChecked){$leaf=[IO.Path]::GetFileName($p.TrimEnd('\'));if(!$leaf){$leaf='Game'};$dest=Join-Path $base ($leaf+'-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff'));[IO.Directory]::CreateDirectory($dest)|Out-Null}
  elseif(@(Get-ChildItem -LiteralPath $base -Filter '*.apk' -File -ErrorAction Stop).Count -gt 0 -or (Test-Path -LiteralPath (Join-Path $base '.android-port-work')) -or (Test-Path -LiteralPath (Join-Path $base '.crysirror-work'))){if([Windows.MessageBox]::Show('该目录已有 APK 或构建工程。同名 APK 可能被覆盖；旧构建工程不会被删除。是否继续？','确认导出位置','YesNo','Warning') -ne 'Yes'){return}}
  $probe=Join-Path $dest ('.pc2studio-write-'+[Guid]::NewGuid().ToString('N'));try{[IO.File]::WriteAllText($probe,'')}finally{if(Test-Path -LiteralPath $probe){Remove-Item -LiteralPath $probe -ErrorAction Stop}}
  $Output.Text=$base;Save-Preferences;$script:taskOutput=$dest;$script:taskSource=$p;$script:taskBase=$base;$script:taskSeparate=[bool]$SeparateOutput.IsChecked
  $selection=Get-OptionsSelection;$script:taskOptions=$selection;$script:taskDry=[bool]$selection['dry_run']
  if($script:catalogFromBackend){$flags=' --studio-options '+(LinuxQuote (ConvertTo-Json -InputObject $selection -Compress))}
  else{$flags='';foreach($def in $script:optionDefs){if(Get-OptionValue $def.id){$flags+=' '+[string]$def.flag}}}
  $launch=LinuxQuote (Join-Path $PSScriptRoot 'Launch.py');$out=LinuxQuote $dest
  $cmd=(BackendPrefix)+'p=$(wslpath -a '+(LinuxQuote $p)+'); launcher=$(wslpath -a '+$launch+'); out=$(wslpath -a '+$out+'); "$HOME/.pc2android/venv/bin/python" -u "$launcher" "$PWD/skills/pc2android/scripts/pc2android.py" "$p" "$out"'+$flags
  Run $cmd 'build'
 }catch{[Windows.MessageBox]::Show($_.Exception.Message,'无法开始任务')|Out-Null}
})
$Open.Add_Click({if($script:result){$p=$script:result.Substring(0,$script:result.LastIndexOf('/'));$unc=('\\wsl.localhost\'+(Get-StudioDistro))+$p.Replace('/','\');if($p -match '^/mnt/([a-zA-Z])(/.*)?$'){$unc=$Matches[1]+':'+$Matches[2].Replace('/','\')};if(Test-Path -LiteralPath $unc){Start-Process explorer.exe -ArgumentList (ArgQuote $unc)}else{[Windows.MessageBox]::Show($script:result)|Out-Null}}})
$win.Add_Closing({param($s,$e)$script:closing=$true;Save-Preferences;if($script:proc -and !$script:proc.HasExited){$r=[Windows.MessageBox]::Show('任务正在运行。取消任务并退出？Linux 工作目录会保留。','关闭 PC2Android Studio','YesNo','Warning');if($r -ne 'Yes'){$e.Cancel=$true;return};Request-Cancel;if(!$script:proc.WaitForExit(12000)){try{& taskkill.exe /PID $script:proc.Id /T /F | Out-Null}catch{};$script:proc.WaitForExit(3000)|Out-Null};$timer.Stop()};if($script:proc -and $script:proc.HasExited){try{Finish-TaskProgress $script:proc.ExitCode;Save-TaskHistory $script:proc.ExitCode}catch{}}})
$Start.IsEnabled=$false
$win.Add_ContentRendered({
 if($script:initialized){return};$script:initialized=$true
 if($ResumeSetup){Start-Prepare;return}
 if(Test-Path -LiteralPath (Join-Path $PSScriptRoot 'setup-ready-v3.txt')){try{Run ((BackendPrefix)+'python3 --version; rustc --version; echo BACKEND_READY') 'check'}catch{AddLog $_};return}
 if([Windows.MessageBox]::Show('首次使用需要自动准备运行环境。现在开始？','PC2Android Studio','YesNo','Question') -eq 'Yes'){Start-Prepare}else{try{Run ((BackendPrefix)+'command -v rustup; python3 --version; echo BACKEND_READY') 'check'}catch{AddLog $_}}
})
$win.ShowDialog()|Out-Null
