# 列目录时明明看见了文件，为什么还会查不到大小？

[五个设计案例](../../../docs/technical-abstraction-assets/case-studies.md) · [完整源码](main.go) · [本次运行记录](result.txt)

在本目录执行以下命令。示例只用 Go 标准库，推荐 Go 1.16 及以上版本。文件操作限于程序新建的临时目录，程序退出时会清理该目录。

```sh
go run main.go
go vet main.go
```

## 三个值得对照的结果

1. 同一个 `render(fs.FS)` 分别从磁盘、内存、ZIP 读取模板。三次都渲染出“预计到账 718 元”。本次 ZIP 条目没有实现 `io.Seeker`，这个使用者仍然能正常工作。
2. 让两个包装器读同一份内容。只提供 `Open` 时，`fs.ReadFile` 调用它一次。额外提供 `ReadFile` 时，标准库直接使用扩展方法。计数只覆盖包装器入口，无法用来推算底层 I/O 次数或速度。
3. 程序列出 `notice.txt` 后立刻把它改名为 `moved.txt`。原条目的 `Name()` 仍能报告旧名字。本机随后调用 `Info()` 得到 `fs.ErrNotExist`。另一些实现可能在列目录时就取得了详情，返回缓存大小也符合 [DirEntry.Info 的约定](https://go.dev/src/io/fs/fs.go#L103)。

第三步可以用来评审接口。如果原本立即完成的操作改成稍后执行，失败的时机也跟着变了。返回 `Size() int64` 的方法无法告诉调用方“原路径已经不存在”。把可能失败的访问放到 `Info() (FileInfo, error)`，调用方就能决定跳过、重试或报告错误。
