// 单文件运行，只操作本次创建的临时目录和内存中的 ZIP。
package main

import (
	"archive/zip"
	"bytes"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"runtime"
	"testing/fstest"
	"text/template"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func render(src fs.FS) string {
	tpl, err := template.ParseFS(src, "notice.txt")
	check(err)
	var out bytes.Buffer
	check(tpl.Execute(&out, "718"))
	return out.String()
}

// 只暴露 Open，隐藏底层可能支持的 ReadFile 快速路径。
type basic struct {
	source fs.FS
	opens  int
}

func (b *basic) Open(path string) (fs.File, error) {
	b.opens++
	return b.source.Open(path)
}

// 在基本能力不变时，再提供可选的整文件读取。
type extended struct {
	*basic
	reads int
}

func (e *extended) ReadFile(path string) ([]byte, error) {
	e.reads++
	return fs.ReadFile(e.source, path)
}

func main() {
	root, err := os.MkdirTemp("", "abstraction-")
	check(err)
	defer os.RemoveAll(root)
	fmt.Println(runtime.Version(), runtime.GOOS, runtime.GOARCH)
	const name = "notice.txt"
	content := []byte("预计到账 {{.}} 元")
	check(os.WriteFile(filepath.Join(root, name), content, 0600))
	mem := fstest.MapFS{name: &fstest.MapFile{Data: content}}
	var data bytes.Buffer
	w := zip.NewWriter(&data)
	f, err := w.Create(name)
	check(err)
	_, err = f.Write(content)
	check(err)
	check(w.Close())
	z, err := zip.NewReader(bytes.NewReader(data.Bytes()), int64(data.Len()))
	check(err)
	for _, tc := range []struct {
		name string
		src  fs.FS
	}{
		{"磁盘", os.DirFS(root)}, {"内存", mem}, {"ZIP", z},
	} {
		got := render(tc.src)
		if got != "预计到账 718 元" {
			panic(got)
		}
		fmt.Println(tc.name, got)
	}
	opened, err := z.Open(name)
	check(err)
	_, seekable := opened.(io.Seeker)
	check(opened.Close())
	fmt.Println("该 ZIP 条目支持 io.Seeker =", seekable)

	a := &basic{source: mem}
	b := &extended{basic: &basic{source: mem}}
	x, err := fs.ReadFile(a, name)
	check(err)
	y, err := fs.ReadFile(b, name)
	check(err)
	if !bytes.Equal(x, content) || !bytes.Equal(x, y) || a.opens != 1 || b.opens != 0 || b.reads != 1 {
		panic("读取分派结果与预期不符")
	}
	fmt.Printf("fs.ReadFile 读取相同内容。基本包装器 Open=%d，扩展包装器 Open=%d、ReadFile=%d\n", a.opens, b.opens, b.reads)

	// 文件改名之后，Info 允许返回已取得的详情，也允许报告路径不存在。
	entries, err := os.ReadDir(root)
	check(err)
	if len(entries) != 1 || entries[0].Name() != name {
		panic("临时目录内容与预期不符")
	}
	entry := entries[0]
	check(os.Rename(filepath.Join(root, name), filepath.Join(root, "moved.txt")))
	fmt.Println("列目录后改名，条目保留原名", entry.Name())
	info, err := entry.Info()
	switch {
	case errors.Is(err, fs.ErrNotExist):
		fmt.Println("查询原条目详情：fs.ErrNotExist")
	case err == nil:
		if info.Size() != int64(len(content)) {
			panic("缓存的大小不正确")
		}
		fmt.Printf("查询原条目详情：已缓存，大小 %d 字节\n", info.Size())
	default:
		panic(err)
	}
}
