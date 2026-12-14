// Bridge native Windows CreateProcess to the same isolated Node fixtures.
package main

import (
	"os"
	"os/exec"
	"path/filepath"
)

func main() {
	exe, err := os.Executable()
	if err != nil {
		panic(err)
	}
	dir := filepath.Dir(exe)
	script := "fixture-cli.cjs"
	if filepath.Base(exe) == "ChatGPT.exe" {
		script = "fixture-desktop.cjs"
	}
	c := exec.Command("node.exe", append([]string{filepath.Join(dir, script)}, os.Args[1:]...)...)
	// The test can stop the bridge as soon as the RPC finishes. Keep the
	// child's Windows working-directory lock out of the disposable profile.
	c.Dir = filepath.Dir(c.Path)
	c.Stdin, c.Stdout, c.Stderr = os.Stdin, os.Stdout, os.Stderr
	if err := c.Run(); err != nil {
		os.Exit(2)
	}
}
