$ErrorActionPreference='Stop'
try{[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)}catch{}
$OutputEncoding=[Text.UTF8Encoding]::new($false)
$env:WSL_UTF8='1'
$wsl=Join-Path $env:SystemRoot 'System32\wsl.exe'
function Quote-Win([string]$s){if($s.Length -gt 0 -and $s -notmatch '[\s"]'){return $s};return '"'+($s -replace '(\\*)"','$1$1\"' -replace '(\\+)$','$1$1')+'"'}
function Start-WSLHidden([string[]]$wslArguments){
 $psi=New-Object Diagnostics.ProcessStartInfo; $psi.FileName=$wsl; if(!$wslArguments -or !$wslArguments.Count){throw 'Internal error: empty WSL argument list'}; $psi.Arguments=($wslArguments | ForEach-Object {Quote-Win $_}) -join ' '; $psi.UseShellExecute=$false; $psi.CreateNoWindow=$true; $psi.RedirectStandardOutput=$true; $psi.RedirectStandardError=$true; $psi.StandardOutputEncoding=[Text.Encoding]::UTF8; $psi.StandardErrorEncoding=[Text.Encoding]::UTF8
 return [Diagnostics.Process]::Start($psi)
}
function Invoke-WSL([string[]]$wslArguments){
 $p=Start-WSLHidden -wslArguments $wslArguments; try{ $err=$p.StandardError.ReadToEndAsync(); while($true){$read=$p.StandardOutput.ReadLineAsync(); while(!$read.Wait(15000)){Write-Output ("["+(Get-Date -Format HH:mm:ss)+"] 安装进程仍在运行，等待下一条输出...")}; $line=$read.GetAwaiter().GetResult(); if($null -eq $line){break}; Write-Output ($line.Replace([string][char]0,''))}; $p.WaitForExit(); $errorText=$err.GetAwaiter().GetResult(); if($errorText){Write-Output ($errorText.Replace([string][char]0,''))}; if($p.ExitCode -ne 0){throw "WSL exit code $($p.ExitCode)"} }finally{$p.Dispose()}
}
function Decode-WSL([byte[]]$raw){
 if(!$raw.Length){return ''}; $zeros=0; for($i=1;$i -lt $raw.Length;$i+=2){if($raw[$i] -eq 0){$zeros++}}
 if(($raw.Length -ge 2 -and $raw[0] -eq 255 -and $raw[1] -eq 254) -or ($zeros -gt $raw.Length/8)){return [Text.Encoding]::Unicode.GetString($raw).TrimStart([char]0xFEFF)}
 return [Text.Encoding]::UTF8.GetString($raw).TrimStart([char]0xFEFF)
}
function Probe-WSL([string[]]$wslArguments){
 Write-Host ("WSL command: wsl.exe " + (($wslArguments | ForEach-Object {Quote-Win $_}) -join " ")); $p=Start-WSLHidden -wslArguments $wslArguments; $o=New-Object IO.MemoryStream; $e=New-Object IO.MemoryStream
 try{$ot=$p.StandardOutput.BaseStream.CopyToAsync($o);$et=$p.StandardError.BaseStream.CopyToAsync($e);$p.WaitForExit();$ot.GetAwaiter().GetResult();$et.GetAwaiter().GetResult();return @{Code=$p.ExitCode;Out=(Decode-WSL $o.ToArray());Err=(Decode-WSL $e.ToArray())}}finally{$p.Dispose();$o.Dispose();$e.Dispose()}
}
function Report-Probe($name,$r){Write-Output ("$name exit code: "+$r.Code);if($r.Out){Write-Output $r.Out};if($r.Err){Write-Output $r.Err}}
$restartMarker=Join-Path $PSScriptRoot 'wsl-restart-v3.txt'
$boot=(Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).LastBootUpTime.ToUniversalTime().ToString('o')
function Resume-AfterReboot {
 if((Test-Path -LiteralPath $restartMarker) -and ((Get-Content -LiteralPath $restartMarker -Raw).Trim() -ne $boot)){throw '重启后仍未就绪。已停止循环重启，请查看具体错误。'}
 Set-Content -LiteralPath $restartMarker -Value $boot -ErrorAction Stop
 $key='HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce'
 New-Item -Path $key -Force | Out-Null
 New-ItemProperty -Path $key -Name 'PC2AndroidStudioResume' -Value ('"'+(Join-Path $PSScriptRoot 'PC2Android-Studio.exe')+'" --resume') -PropertyType String -Force | Out-Null
 Write-Output 'Windows 安装器明确返回需要重启。登录后自动继续。'; exit 10
}
function Get-Ubuntu {
 $r=Probe-WSL -wslArguments @('--list','--quiet'); Report-Probe 'WSL distributions' $r | Out-Host
 $names=@($r.Out -split '[\r\n]+' | ForEach-Object {$_.Replace([string][char]0,'').Trim()})
 $names+=@(Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Lxss' -ErrorAction SilentlyContinue | ForEach-Object {(Get-ItemProperty -LiteralPath $_.PSPath -ErrorAction SilentlyContinue).DistributionName})
 foreach($name in @('PC2Android-Ubuntu','Ubuntu','Ubuntu-24.04','Ubuntu-22.04')){if($names -contains $name){return $name}}
 return $null
}
try {
 Write-Output '[1/5] 检查 WSL2 平台...'
 if(!(Test-Path $wsl)){throw 'Windows 缺少 wsl.exe；请通过 Windows Update 更新系统。'}
 $ver=Probe-WSL -wslArguments @('--version'); Report-Probe 'WSL version' $ver
 $st=Probe-WSL -wslArguments @('--status'); Report-Probe 'WSL status' $st
 $distro=Get-Ubuntu
 $wslPackage=@(Get-AppxPackage -Name MicrosoftCorporationII.WindowsSubsystemForLinux -ErrorAction SilentlyContinue)
 $wslService=Get-Service -Name WslService -ErrorAction SilentlyContinue
 $platformReady=($ver.Code -eq 0 -or $st.Code -eq 0 -or $wslPackage.Count -gt 0 -or $null -ne $wslService)
 if($platformReady){Write-Output '检测到 WSL 平台，跳过重复安装。'}
 if(!$platformReady -and !$distro){
  Write-Output '未检测到可用 WSL，正在申请管理员权限安装。'
  $r=Start-Process -FilePath $wsl -ArgumentList '--install --no-distribution --web-download' -Verb RunAs -WindowStyle Hidden -Wait -PassThru
  Write-Output ('WSL installer exit code: '+$r.ExitCode)
  if($r.ExitCode -eq 3010 -or $r.ExitCode -eq 1641){Resume-AfterReboot}
  if($r.ExitCode -ne 0){throw "WSL 安装失败，退出码 $($r.ExitCode)"}
  $ver=Probe-WSL -wslArguments @('--version');Report-Probe 'WSL version after installation' $ver
  $st=Probe-WSL -wslArguments @('--status');Report-Probe 'WSL status after installation' $st
  if($ver.Code -ne 0 -and $st.Code -ne 0 -and !(Get-Service -Name WslService -ErrorAction SilentlyContinue) -and !(Get-AppxPackage -Name MicrosoftCorporationII.WindowsSubsystemForLinux -ErrorAction SilentlyContinue)){throw 'WSL 安装后仍无法确认平台存在；请查看上述错误，不会自动反复重启。'}
 }
 $feature=Get-CimInstance Win32_OptionalFeature -Filter "Name='VirtualMachinePlatform'" -ErrorAction SilentlyContinue
 if($feature -and $feature.InstallState -eq 2){
  Write-Output '虚拟机平台未启用，正在申请管理员授权。'
  $r=Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\dism.exe') -ArgumentList '/Online /Enable-Feature /FeatureName:VirtualMachinePlatform /All /NoRestart' -Verb RunAs -WindowStyle Hidden -Wait -PassThru
  Write-Output ('VirtualMachinePlatform installer exit code: '+$r.ExitCode)
  if($r.ExitCode -eq 3010 -or $r.ExitCode -eq 1641){Resume-AfterReboot}
  if($r.ExitCode -ne 0){throw '启用虚拟机平台失败，请查看退出码。'}
 }
 Write-Output '[2/5] 检查并安装 Ubuntu...'
 if(!$distro){
  Write-Output '未安装 Ubuntu，正在使用 WSL 官方接口安装 Ubuntu 24.04 LTS。'
  $r=Probe-WSL -wslArguments @('--install','-d','Ubuntu-24.04','--web-download','--no-launch'); Report-Probe 'Ubuntu official installation' $r
  $distro=Get-Ubuntu
  if(!$distro -and ($r.Code -eq 3010 -or $r.Code -eq 1641)){Resume-AfterReboot}
  if(!$distro){
   if(($r.Out+' '+$r.Err) -match '0x80370102|HCS_E_HYPERV_NOT_INSTALLED|0x80370114|虚拟化|virtualization'){exit 20}
   throw ('Ubuntu 官方安装未完成，退出码 '+$r.Code+'。请检查上方错误和网络连接后重试。')
  }

 }
 $probe=Probe-WSL -wslArguments @('-d',$distro,'-u','root','--','/bin/true'); Report-Probe 'Ubuntu launch' $probe
 if($probe.Code -ne 0){
  $detail=$probe.Out+' '+$probe.Err
  if($detail -match '0x80370102|HCS_E_HYPERV_NOT_INSTALLED|0x80370114|虚拟化|virtualization'){
   Write-Output '需要硬件虚拟化或虚拟机平台。请在任务管理器 > 性能 > CPU 检查虚拟化；若禁用，在 BIOS/UEFI 开启 Intel VT-x 或 AMD SVM。'; exit 20
  }
  throw 'Ubuntu 已安装但启动失败。请查看上面的实际错误码。'
 }
 Set-Content -LiteralPath (Join-Path $PSScriptRoot 'distro.txt') -Value $distro -Encoding ASCII -ErrorAction Stop
 Remove-Item -LiteralPath $restartMarker -ErrorAction SilentlyContinue
 Write-Output '[3/5] Installing Ubuntu system dependencies...'
 $root='set -e; export DEBIAN_FRONTEND=noninteractive; apt-get update; apt-get install -y python3 python3-venv git curl ca-certificates build-essential pkg-config unzip zip libssl-dev libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 fonts-noto-cjk || apt-get install -y python3 python3-venv git curl ca-certificates build-essential pkg-config unzip zip libssl-dev libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2 fonts-noto-cjk; id pc2studio >/dev/null 2>&1 || useradd --create-home --shell /bin/bash pc2studio; if ! python3 -c "import PIL; assert 10 <= int(PIL.__version__.split(chr(46))[0]) < 13"; then echo "[3/5] Installing Pillow from Ubuntu repository..."; apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install -y python3-pil || echo "Ubuntu Pillow install failed; will try PyPI fallback"; fi'
 $b=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($root)); Invoke-WSL -wslArguments @('-d',$distro,'-u','root','--','bash','-lc',('echo '+$b+' | base64 -d | bash'))
 Write-Output '[3/5] Checking OpenJDK 17...'
 $jdk='set -e; export DEBIAN_FRONTEND=noninteractive; if ! /usr/lib/jvm/java-17-openjdk-amd64/bin/java -version || ! /usr/lib/jvm/java-17-openjdk-amd64/bin/javac -version; then apt-get -o Acquire::Retries=2 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 install -y openjdk-17-jdk-headless; fi; /usr/lib/jvm/java-17-openjdk-amd64/bin/java -version; /usr/lib/jvm/java-17-openjdk-amd64/bin/javac -version'
 $b=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($jdk)); Invoke-WSL -wslArguments @('-d',$distro,'-u','root','--','bash','-lc',('echo '+$b+' | base64 -d | bash 2>&1'))
 Write-Output '[4/5] Installing Rust and Python dependencies...'
 $wheelPath=Join-Path $PSScriptRoot 'websocket_client-1.9.0-py3-none-any.whl'
 $wheelPath64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($wheelPath))
 $user=@'
set -eu
export PATH="$HOME/.cargo/bin:$PATH" RUSTUP_INIT_SKIP_PATH_CHECK=yes PYTHONUNBUFFERED=1 PIP_NO_INPUT=1
export TERM=dumb
printf '[4/5.1] Checking Rust 1.95.0...\n'
if ! command -v rustup >/dev/null; then
  echo '[4/5.2] Downloading rustup installer (HTTPS)...'
  tmp=$(mktemp); trap 'rm -f "$tmp"' EXIT
  curl --proto '=https' --tlsv1.2 -fL --connect-timeout 20 --max-time 180 --retry 2 --retry-max-time 240 https://sh.rustup.rs -o "$tmp"
  echo '[4/5.3] Installing Rust toolchain (maximum 30 minutes)...'
  timeout -k 15s 30m sh "$tmp" -y --no-modify-path --profile minimal --default-toolchain none
fi
if ! rustup run 1.95.0 rustc --version; then
  echo '[4/5.3] Downloading Rust 1.95.0 (maximum 30 minutes)...'
  timeout -k 15s 30m rustup toolchain install 1.95.0 --profile minimal
fi
if [ "$(rustup default | cut -d ' ' -f 1)" != '1.95.0-x86_64-unknown-linux-gnu' ]; then rustup default 1.95.0; fi
export RUSTUP_TOOLCHAIN=1.95.0
for target in aarch64-linux-android x86_64-linux-android; do
  echo "[4/5.3] Checking Android Rust target $target..."
  if ! rustup target list --installed --toolchain 1.95.0 | grep -Fxq "$target"; then
    echo "[4/5.3] Downloading Android Rust standard library $target..."
    timeout -k 15s 15m rustup target add --toolchain 1.95.0 "$target"
  fi
  probe=$(mktemp -d)
  printf '#![no_std]\npub fn probe() {}\n' > "$probe/probe.rs"
  if ! rustup run 1.95.0 rustc --target "$target" --crate-type lib --emit=metadata -o "$probe/probe.rmeta" "$probe/probe.rs"; then rm -rf "$probe"; exit 1; fi
  rm -rf "$probe"
  echo "Android Rust target verified: $target"
done
rustc --version; python3 --version; git --version; curl --version
 echo '[4/5.4] Preparing Python virtual environment...'
mkdir -p "$HOME/.pc2android"
if [ ! -x "$HOME/.pc2android/venv/bin/python" ]; then timeout -k 10s 5m python3 -m venv "$HOME/.pc2android/venv"; fi
py="$HOME/.pc2android/venv/bin/python"
# Make Ubuntu's compatible Pillow accessible without reinstalling the venv.
if ! "$py" -c 'import PIL; assert 10 <= int(PIL.__version__.split(".")[0]) < 13' && python3 -c 'import PIL; assert 10 <= int(PIL.__version__.split(".")[0]) < 13'; then
  echo '[4/5.5] Reusing Pillow from Ubuntu package repository...'
  site=$("$py" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
  printf '%s\n' /usr/lib/python3/dist-packages > "$site/pc2studio-ubuntu.pth"
fi
if ! "$py" -c 'import websocket; from importlib.metadata import version; v=version("websocket-client"); assert int(v.split(".")[0])==1 and int(v.split(".")[1])>=8'; then
  echo '[4/5.5] Installing bundled websocket-client 1.9.0 (offline)...'
  wheel=$(wslpath -a "$(printf %s "$PC2_WHEEL_PATH64" | base64 -d)")
  "$py" -m pip --isolated install --no-index --no-deps --disable-pip-version-check --no-input --ignore-installed "$wheel"
fi
check_deps() {
 "$py" -c 'from importlib.metadata import version; import PIL, websocket; p=version("Pillow"); w=version("websocket-client"); assert 10 <= int(p.split(".")[0]) < 13 and int(w.split(".")[0]) == 1 and int(w.split(".")[1]) >= 8; print("Python dependencies OK: Pillow",p,"websocket-client",w)'
}
if ! check_deps; then
 echo '[4/5.5] Installing Python packages from official PyPI or HTTPS mirror...'
 # Ignore inherited pip configuration, including no-index and custom indexes.
 for key in $(env | cut -d= -f1 | grep '^PIP_' || true); do unset "$key"; done
 export PIP_CONFIG_FILE=/dev/null PIP_NO_INPUT=1
 ok=0
 for index in https://pypi.org/simple/ https://pypi.tuna.tsinghua.edu.cn/simple/ https://mirrors.aliyun.com/pypi/simple/; do
  echo "Trying Python package index: $index"
  if timeout -k 15s 3m "$py" -u -m pip --isolated install --index-url "$index" --disable-pip-version-check --no-input --timeout 15 --retries 1 --progress-bar on 'Pillow>=10,<13' 'websocket-client>=1.8,<2' && check_deps; then ok=1; break; fi
  echo "Package index failed: $index"
 done
 if [ "$ok" -ne 1 ]; then echo 'ERROR: All Python package indexes failed. Check WSL network/proxy/TLS connectivity. Existing environment preserved.' >&2; exit 1; fi
fi
check_deps
'@
 $user=('export PC2_WHEEL_PATH64='+$wheelPath64+"`n"+$user)
 $b=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($user)); Invoke-WSL -wslArguments @('-d',$distro,'-u','pc2studio','--','bash','-lc',('echo '+$b+' | base64 -d | bash 2>&1'))
 Write-Output '[5/5] System environment ready. Backend deployment follows in Studio.'
 exit 0
} catch { Write-Output ('ERROR: '+$_.Exception.Message); exit 1 }
