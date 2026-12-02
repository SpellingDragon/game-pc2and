package main

import (
	"encoding/base64"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

const noWindow = 0x08000000
const alreadyExists = 183

var version = "dev"
var mutex uintptr

func msg(s string) {
	u, _ := syscall.UTF16PtrFromString(s)
	t, _ := syscall.UTF16PtrFromString("PC2Android Studio")
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(u)), uintptr(unsafe.Pointer(t)), 0x10)
}

func decode(s string) string {
	b, e := base64.StdEncoding.DecodeString(s)
	if e != nil {
		panic(e)
	}
	return string(b)
}

func worker() {
	if len(os.Args) != 6 {
		os.Exit(2)
	}
	out, e := os.Create(os.Args[4])
	if e != nil {
		os.Exit(2)
	}
	defer out.Close()
	errFile, e := os.Create(os.Args[5])
	if e != nil {
		fmt.Fprintln(out, e)
		os.Exit(2)
	}
	defer errFile.Close()
	target := decode(os.Args[2])
	args := decode(os.Args[3])
	command := exec.Command(target)
	command.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: noWindow, CmdLine: syscall.EscapeArg(target) + " " + args}
	command.Stdout = out
	command.Stderr = errFile
	if e = command.Run(); e != nil {
		if exit, ok := e.(*exec.ExitError); ok {
			os.Exit(exit.ExitCode())
		}
		fmt.Fprintln(errFile, e)
		os.Exit(1)
	}
}

func singleInstance() bool {
	name, _ := syscall.UTF16PtrFromString(`Local\PC2AndroidStudio.Launcher`)
	handle, _, err := syscall.NewLazyDLL("kernel32.dll").NewProc("CreateMutexW").Call(0, 0, uintptr(unsafe.Pointer(name)))
	if handle == 0 {
		return true
	}
	mutex = handle
	if errno, ok := err.(syscall.Errno); ok && errno == alreadyExists {
		return false
	}
	return true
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
	if len(os.Args) > 1 && os.Args[1] == "--worker" {
		worker()
		return
	}
	if !singleInstance() {
		msg("PC2Android Studio 已在运行。请切换到已打开的窗口。")
		return
	}
	self, e := os.Executable()
	if e != nil {
		msg(e.Error())
		return
	}
	dir := filepath.Dir(self)
	ps := filepath.Join(os.Getenv("SystemRoot"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
	args := []string{"-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File", filepath.Join(dir, "Studio.ps1")}
	if len(os.Args) > 1 && strings.EqualFold(os.Args[1], "--resume") {
		args = append(args, "-ResumeSetup")
	}
	command := exec.Command(ps, args...)
	command.Dir = dir
	command.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: noWindow}
	log, e := os.Create(filepath.Join(dir, "launcher.log"))
	if e == nil {
		defer log.Close()
		command.Stdout = log
		command.Stderr = log
	}
	if e = command.Run(); e != nil {
		msg("PC2Android Studio could not start. See launcher.log.\n" + e.Error())
	}
}
