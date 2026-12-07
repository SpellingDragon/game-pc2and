// PC2Android Studio uninstaller.
//
// The installer copies this program to %LOCALAPPDATA%\PC2Android Studio and
// registers it in the per-user Add/Remove Programs list. It removes the app
// files, shortcuts and local history/logs. It deliberately does not touch the
// WSL distribution, game sources, the build cache under the Linux home, or
// exported APKs.
package main

import (
	"encoding/base64"
	"encoding/binary"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"
	"unicode/utf16"
	"unsafe"
)

var version = "dev"

func wide(s string) *uint16 {
	p, _ := syscall.UTF16PtrFromString(s)
	return p
}

func message(title, text string, flags uint32) int {
	user32 := syscall.NewLazyDLL("user32.dll")
	proc := user32.NewProc("MessageBoxW")
	r, _, _ := proc.Call(0, uintptr(unsafe.Pointer(wide(text))), uintptr(unsafe.Pointer(wide(title))), uintptr(flags))
	return int(r)
}

func info(text string) {
	message("PC2Android Studio", text, 0x40|0x10000)
}

func question(text string) bool {
	return message("PC2Android Studio 卸载程序", text, 0x24|0x10000) == 6
}

func powerShell() string {
	return filepath.Join(os.Getenv("SystemRoot"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
}

func encodePS(script string) string {
	u := utf16.Encode([]rune(script))
	raw := make([]byte, len(u)*2)
	for i, v := range u {
		binary.LittleEndian.PutUint16(raw[i*2:], v)
	}
	return base64.StdEncoding.EncodeToString(raw)
}

func psRun(script string) (string, error) {
	c := exec.Command(powerShell(), "-NoProfile", "-NonInteractive", "-EncodedCommand", encodePS(script))
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	out, err := c.CombinedOutput()
	return string(out), err
}

func quotePS(s string) string {
	return "'" + strings.ReplaceAll(s, "'", "''") + "'"
}

func processProbe(dir string) string {
	script := fmt.Sprintf(`$ErrorActionPreference='Stop'; $d=%s; $all=@(Get-CimInstance Win32_Process); $ours=@($all | Where-Object { $_.ProcessId -ne %d -and (($_.ExecutablePath -and $_.ExecutablePath.StartsWith($d,[StringComparison]::OrdinalIgnoreCase)) -or ($_.Name -eq 'powershell.exe' -and $_.CommandLine -and $_.CommandLine.IndexOf($d,[StringComparison]::OrdinalIgnoreCase) -ge 0)) }); if($ours.Count){'BUSY'}else{'CLEAR'}`,
		quotePS(dir), os.Getpid())
	out, err := psRun(script)
	if err != nil {
		return "ERROR: " + err.Error() + " " + out
	}
	return strings.TrimSpace(out)
}

func closeApp(dir string) bool {
	state := processProbe(dir)
	if strings.HasPrefix(state, "ERROR:") {
		info("无法检查正在运行的程序，卸载未继续。\n" + state)
		return false
	}
	if state == "CLEAR" {
		return true
	}
	if state != "BUSY" {
		info("无法确认程序状态，卸载未继续。\n" + state)
		return false
	}
	if !question("PC2Android Studio 仍在运行。关闭它并继续卸载吗？\n\n未保存的任务会被取消。") {
		return false
	}
	script := fmt.Sprintf(`$ErrorActionPreference='SilentlyContinue'; $d=%s; $all=@(Get-CimInstance Win32_Process); $ours=@($all | Where-Object { $_.ProcessId -ne %d -and (($_.ExecutablePath -and $_.ExecutablePath.StartsWith($d,[StringComparison]::OrdinalIgnoreCase)) -or ($_.Name -eq 'powershell.exe' -and $_.CommandLine -and $_.CommandLine.IndexOf($d,[StringComparison]::OrdinalIgnoreCase) -ge 0)) }); foreach($x in $ours){$p=Get-Process -Id $x.ProcessId -ErrorAction SilentlyContinue;if($p){[void]$p.CloseMainWindow()}}; Start-Sleep -Seconds 3; 'REQUESTED'`,
		quotePS(dir), os.Getpid())
	_, _ = psRun(script)
	for i := 0; i < 10; i++ {
		state = processProbe(dir)
		if state == "CLEAR" {
			return true
		}
		time.Sleep(time.Second)
	}
	info("程序尚未正常退出，卸载未继续。\n请手动关闭窗口后重试。没有强制结束进程。\n" + state)
	return false
}

func removeRegistration() error {
	script := `$ErrorActionPreference='Stop'; foreach($folder in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){Remove-Item -LiteralPath (Join-Path $folder 'PC2Android Studio.lnk') -Force -ErrorAction SilentlyContinue}; & reg.exe delete 'HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\PC2AndroidStudio' /f | Out-Null; if($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne 1){exit $LASTEXITCODE}; if(Test-Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\PC2AndroidStudio'){exit 1}`
	out, err := psRun(script)
	if err != nil {
		return fmt.Errorf("%v: %s", err, strings.TrimSpace(out))
	}
	return nil
}

func scheduleRemoval(dir string) error {
	// The uninstaller lives inside dir. A detached PowerShell waits for this
	// process (and therefore any open confirmation box) to exit before deleting
	// the directory, so a slow user cannot leave the program half-removed.
	script := fmt.Sprintf(`Wait-Process -Id %d -ErrorAction SilentlyContinue; Start-Sleep -Milliseconds 500; Remove-Item -LiteralPath %s -Recurse -Force -ErrorAction SilentlyContinue`, os.Getpid(), quotePS(dir))
	c := exec.Command(powerShell(), "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", encodePS(script))
	c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: 0x08000000}
	return c.Start()
}

func main() {
	if len(os.Args) >= 2 && os.Args[1] == "--version" {
		text := "PC2Android Studio " + version
		if len(os.Args) >= 3 {
			if err := os.WriteFile(os.Args[2], []byte(text+"\n"), 0644); err != nil {
				info(err.Error())
			}
		} else {
			info(text)
		}
		return
	}
	exe, err := os.Executable()
	if err != nil {
		info("无法定位卸载程序：\n" + err.Error())
		return
	}
	dir := filepath.Dir(exe)
	expected := filepath.Join(os.Getenv("LOCALAPPDATA"), "PC2Android Studio")
	if !strings.EqualFold(filepath.Clean(dir), filepath.Clean(expected)) {
		info("请通过“设置 → 应用 → 已安装的应用”卸载 PC2Android Studio，或运行安装目录中的 Uninstall.exe。")
		return
	}
	quiet := false
	for _, arg := range os.Args[1:] {
		if arg == "--yes" {
			quiet = true
		}
	}
	if !quiet && !question("确定要卸载 PC2Android Studio 吗？\n\n将删除程序文件、桌面和开始菜单快捷方式，以及本机的历史记录和日志。\n不会删除 WSL Ubuntu、游戏源文件、构建缓存或已导出的 APK。") {
		return
	}
	if !closeApp(dir) {
		return
	}
	if err := removeRegistration(); err != nil {
		info("无法删除卸载注册信息，卸载未完成：\n" + err.Error())
		return
	}
	if err := scheduleRemoval(dir); err != nil {
		info("无法启动目录清理，卸载未完成：\n" + err.Error() + "\n请手动删除：\n" + dir)
		return
	}
	if !quiet {
		info("PC2Android Studio 已卸载。\n\nWSL Ubuntu、游戏源文件、构建缓存和已导出的 APK 未被删除。")
	}
}
