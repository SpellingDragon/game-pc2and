package main

import (
	_ "embed"
	"encoding/base64"
	"encoding/binary"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"
	"unicode/utf16"
	"unsafe"
)

//go:embed Studio.ps1
var studio []byte

//go:embed Prepare.ps1
var prepare []byte

//go:embed Launch.py
var launch []byte

//go:embed wheels/websocket_client-1.9.0-py3-none-any.whl
var wheel []byte

//go:embed backend.zip
var backend []byte

//go:embed PC2Android-Studio.exe
var launcher []byte

//go:embed Studio.ico
var ico []byte

//go:embed ShellIdentity.ps1
var identity []byte

//go:embed VERSION
var versionFile string

//go:embed backend.sha256
var backendSha string

//go:embed Uninstall.exe
var uninstaller []byte

var version = "dev"

func msg(s string) {
	u, _ := syscall.UTF16PtrFromString(s)
	t, _ := syscall.UTF16PtrFromString("PC2Android Studio Setup")
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(u)), uintptr(unsafe.Pointer(t)), 0)
}
func confirm(s string) bool {
	u, _ := syscall.UTF16PtrFromString(s)
	t, _ := syscall.UTF16PtrFromString("PC2Android Studio 安装程序")
	r, _, _ := syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(u)), uintptr(unsafe.Pointer(t)), 0x34)
	return r == 6
}
func psRun(script string) (string, error) {
	ps := filepath.Join(os.Getenv("SystemRoot"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
	u := utf16.Encode([]rune(script))
	raw := make([]byte, len(u)*2)
	for i, v := range u {
		binary.LittleEndian.PutUint16(raw[i*2:], v)
	}
	c := exec.Command(ps, "-NoProfile", "-NonInteractive", "-EncodedCommand", base64.StdEncoding.EncodeToString(raw))
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	out, e := c.CombinedOutput()
	return string(out), e
}
func closeOld(dir string) bool {
	// Never use taskkill /T: an installer can itself be a descendant of the old UI.
	prefix := fmt.Sprintf(`$ErrorActionPreference='Stop'; $installer=%d; $d=Join-Path $env:LOCALAPPDATA 'PC2Android Studio'; $exe=Join-Path $d 'PC2Android-Studio.exe'; $ui=Join-Path $d 'Studio.ps1'; $prep=Join-Path $d 'Prepare.ps1'; $all=@(Get-CimInstance Win32_Process); $old=@($all | Where-Object {$_.ProcessId -ne $installer -and $_.ProcessId -ne $PID -and $_.ExecutablePath -eq $exe}); $shell=@($all | Where-Object {$_.Name -eq 'powershell.exe' -and $_.ProcessId -ne $PID -and $_.CommandLine -and $_.CommandLine.IndexOf($ui,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -match '(?i)-File\s'}); $active=@($old | Where-Object {$_.CommandLine -match '(?i)\s--worker(?:\s|$)'}); $prepActive=@($all | Where-Object {$_.Name -eq 'powershell.exe' -and $_.CommandLine -and $_.CommandLine.IndexOf($prep,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -match '(?i)-File\s'}); `, os.Getpid())
	probe := prefix + `if($active.Count -or $prepActive.Count){'BUSY';exit 0}; if($old.Count -or $shell.Count){'OLD';exit 0}; 'CLEAR'`
	state, e := psRun(probe)
	if e != nil {
		msg("无法检查旧版进程，未修改任何文件。\n" + e.Error() + "\n" + state)
		return false
	}
	if strings.Contains(state, "BUSY") {
		msg("旧版仍有环境配置或转换任务正在运行。为避免损坏下载或构建，请等待任务结束，再重新运行安装程序。不会结束其他程序。")
		return false
	}
	if strings.Contains(state, "CLEAR") {
		return true
	}
	if !strings.Contains(state, "OLD") {
		msg("无法确认旧版状态，安装未继续。\n" + state)
		return false
	}
	if !confirm("检测到旧版界面正在运行。关闭旧版并继续升级？已有 Ubuntu、依赖和日志将保留。") {
		return false
	}
	action := prefix + `if($active.Count -or $prepActive.Count){'BUSY';exit 0}; foreach($x in $shell){$p=Get-Process -Id $x.ProcessId -ErrorAction SilentlyContinue;if($p){[void]$p.CloseMainWindow()}}; Start-Sleep -Seconds 3; 'REQUESTED'`
	out, e := psRun(action)
	if e != nil || strings.Contains(out, "BUSY") {
		msg("旧版关闭未完成，安装未继续。\n" + out)
		return false
	}
	for i := 0; i < 10; i++ {
		state, e = psRun(probe)
		if e == nil && strings.Contains(state, "CLEAR") {
			return true
		}
		if e != nil || strings.Contains(state, "BUSY") {
			break
		}
		time.Sleep(time.Second)
	}
	msg("旧版尚未正常退出。请关闭旧版窗口，确认任务已经结束后再运行安装程序。没有强制结束进程，也没有覆盖文件。\n" + state)
	return false
}
func parseVersion(v string) ([]int, string, bool) {
	v = strings.TrimSpace(strings.TrimPrefix(v, "v"))
	core, pre, _ := strings.Cut(v, "-")
	parts := strings.Split(core, ".")
	if len(parts) != 3 {
		return nil, "", false
	}
	nums := make([]int, 3)
	for i, p := range parts {
		n, err := strconv.Atoi(p)
		if err != nil || n < 0 {
			return nil, "", false
		}
		nums[i] = n
	}
	return nums, pre, true
}

func comparePrerelease(a, b string) int {
	if a == b {
		return 0
	}
	if a == "" {
		return 1
	}
	if b == "" {
		return -1
	}
	as, bs := strings.Split(a, "."), strings.Split(b, ".")
	for i := 0; i < len(as) && i < len(bs); i++ {
		an, aerr := strconv.Atoi(as[i])
		bn, berr := strconv.Atoi(bs[i])
		switch {
		case aerr == nil && berr == nil:
			if an != bn {
				if an < bn {
					return -1
				}
				return 1
			}
		case aerr == nil:
			return -1
		case berr == nil:
			return 1
		default:
			if c := strings.Compare(as[i], bs[i]); c != 0 {
				return c
			}
		}
	}
	if len(as) == len(bs) {
		return 0
	}
	if len(as) < len(bs) {
		return -1
	}
	return 1
}

func compareVersions(a, b string) int {
	an, ap, aok := parseVersion(a)
	bn, bp, bok := parseVersion(b)
	if !aok || !bok {
		return 0
	}
	for i := 0; i < 3; i++ {
		if an[i] != bn[i] {
			if an[i] < bn[i] {
				return -1
			}
			return 1
		}
	}
	return comparePrerelease(ap, bp)
}

func installedVersion(dir string) string {
	b, err := os.ReadFile(filepath.Join(dir, "VERSION"))
	if err != nil {
		return ""
	}
	return strings.TrimSpace(string(b))
}

func registerUninstall(dir string) error {
	key := `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\PC2AndroidStudio`
	exe := filepath.Join(dir, "PC2Android-Studio.exe")
	un := filepath.Join(dir, "Uninstall.exe")
	values := []struct{ name, typ, value string }{
		{"DisplayName", "REG_SZ", "PC2Android Studio"},
		{"DisplayVersion", "REG_SZ", version},
		{"Publisher", "REG_SZ", "PC2Android Studio contributors"},
		{"InstallLocation", "REG_SZ", dir},
		{"DisplayIcon", "REG_SZ", exe + ",0"},
		{"UninstallString", "REG_SZ", `"` + un + `"`},
		{"QuietUninstallString", "REG_SZ", `"` + un + `" --yes`},
		{"InstallDate", "REG_SZ", time.Now().Format("20060102")},
		{"URLInfoAbout", "REG_SZ", "https://github.com/SpellingDragon/game-pc2and"},
		{"NoModify", "REG_DWORD", "1"},
		{"NoRepair", "REG_DWORD", "1"},
	}
	reg := filepath.Join(os.Getenv("SystemRoot"), "System32", "reg.exe")
	for _, v := range values {
		c := exec.Command(reg, "add", key, "/v", v.name, "/t", v.typ, "/d", v.value, "/f")
		c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
		if out, err := c.CombinedOutput(); err != nil {
			return fmt.Errorf("reg add %s: %v: %s", v.name, err, strings.TrimSpace(string(out)))
		}
	}
	return nil
}

func main() {
	if len(os.Args) >= 2 && os.Args[1] == "--version" {
		text := "PC2Android Studio " + version
		if len(os.Args) >= 3 {
			if e := os.WriteFile(os.Args[2], []byte(text+"\n"), 0644); e != nil {
				msg(e.Error())
			}
		} else {
			msg(text)
		}
		return
	}
	if strings.TrimSpace(versionFile) != version {
		msg("版本信息不一致，请重新构建安装程序。")
		return
	}
	if len(strings.TrimSpace(backendSha)) != 64 {
		msg("内置后端校验文件损坏，请重新构建安装程序。")
		return
	}
	if len(uninstaller) == 0 {
		msg("内置卸载程序损坏，请重新构建安装程序。")
		return
	}
	force := false
	for _, arg := range os.Args[1:] {
		if arg == "--force" {
			force = true
		}
	}
	defer func() {
		if r := recover(); r != nil {
			msg(fmt.Sprint("安装异常：", r))
		}
	}()
	dir := filepath.Join(os.Getenv("LOCALAPPDATA"), "PC2Android Studio")
	if old := installedVersion(dir); old != "" && !force {
		if compareVersions(old, version) > 0 {
			msg("已安装较新版本 " + old + "，不能降级到 " + version + "。\n如需降级，请先卸载旧版，或使用 --force。")
			return
		}
	}
	if e := os.MkdirAll(dir, 0755); e != nil {
		msg(e.Error())
		return
	}
	if !closeOld(dir) {
		return
	}
	for _, f := range []struct {
		name string
		b    []byte
	}{{"PC2Android-Studio.exe", launcher}, {"Uninstall.exe", uninstaller}, {"Studio.ico", ico}, {"Studio.ps1", studio}, {"Prepare.ps1", prepare}, {"Launch.py", launch}, {"websocket_client-1.9.0-py3-none-any.whl", wheel}, {"game-pc2and-2.4.0.zip", backend}, {"ShellIdentity.ps1", identity}, {"VERSION", []byte(strings.TrimSpace(versionFile) + "\n")}, {"backend.sha256", []byte(strings.TrimSpace(backendSha) + "\n")}} {
		if e := os.WriteFile(filepath.Join(dir, f.name), f.b, 0644); e != nil {
			msg("无法覆盖文件，请确认旧版已退出后重试。\n" + e.Error())
			return
		}
	}
	if e := registerUninstall(dir); e != nil {
		msg("程序文件已安装，但无法注册卸载入口。请重新运行安装程序。\n" + e.Error())
		return
	}
	script := `$ErrorActionPreference='Stop'; $d=Join-Path $env:LOCALAPPDATA 'PC2Android Studio'; $w=New-Object -ComObject WScript.Shell; $p=Join-Path $d 'PC2Android-Studio.exe'; try{. (Join-Path $d 'ShellIdentity.ps1')}catch{}; foreach($folder in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){$path=Join-Path $folder 'PC2Android Studio.lnk';$s=$w.CreateShortcut($path);$s.TargetPath=$p;$s.Arguments='';$s.IconLocation=$p+',0';$s.WorkingDirectory=$d;$s.Description='PC2Android Studio';$s.Save();try{[StudioShell]::Shortcut($path)}catch{}}`
	ps := filepath.Join(os.Getenv("SystemRoot"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
	c := exec.Command(ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script)
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	if out, e := c.CombinedOutput(); e != nil {
		msg(e.Error() + "\n" + string(out))
		return
	}
	app := exec.Command(filepath.Join(dir, "PC2Android-Studio.exe"))
	app.Dir = dir
	if e := app.Start(); e != nil {
		msg("安装完成，但启动失败：\n" + e.Error())
		return
	}
	done := make(chan error, 1)
	go func() { done <- app.Wait() }()
	select {
	case e := <-done:
		if e != nil {
			msg("安装完成，但应用启动后退出：\n" + e.Error() + "\n请查看 launcher.log")
		} else {
			msg("安装完成，应用已退出。可通过桌面快捷方式重新打开。")
		}
	case <-time.After(3 * time.Second):
	}
}
