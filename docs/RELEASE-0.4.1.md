# v0.4.1 · Windows 覆盖升级与回滚

## 使用方法

正式发布后，从 [v0.4.1 标签](https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/tree/v0.4.1/scripts) 取得同一版本的 `upgrade-from-github.ps1` 和 `install-from-github.ps1`。保存在现用安装目录以外的同一文件夹，停用相关 Host 的 MCP 进程并备份私有数据，然后在此文件夹用 PowerShell 7 执行。

```powershell
pwsh -NoProfile -File '.\upgrade-from-github.ps1' -Overwrite
```

默认升级 `D:\MCP\zhenzhen-nanobanana-mcp` 到 v0.4.1。省略 `-Overwrite` 时遇到已跟踪改动会停止。升级先核对发布资格、CI 与标签提交，允许通过 `-ExpectedCommit` 再指定完整 SHA。成功须同时看到退出码 0 和末行 `UPGRADE_OK v0.4.1` 加完整提交。

## 保留范围

覆盖模式把已跟踪改动保存在本地 Git stash 中，不自动应用到新版。保存终端输出的原提交与备份 ID，按[手册第 5 节](../MANUAL.md#已有git安装的升级与回滚)回滚。未跟踪文件及忽略文件发生冲突时停止。保留 .env、图片和账本，私有数据另行备份。

绘图工具、模型和协议与 v0.4.0 一致。升级检查不调用收费绘图。不会自动更新现用安装、重启 Host 或改变配置。
