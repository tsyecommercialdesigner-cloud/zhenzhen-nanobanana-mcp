# v0.4.0 · Nano-Banana-3

## 模型变化

新增 `gemini-nano-banana-3`、`gemini-nano-banana-3-2k`、`gemini-nano-banana-3-4k` 和 `gemini-nano-banana-3-8k`，共 11 个型号。同步、异步、商品套图和竞品复刻默认使用 3 系列。支持 Gemini generateContent、Chat Completions 和 Images Generations。自动选择 Generations，带参考图时仍走 Generations，不支持 Edits。

不指定尺寸时保留所选型号。指定宽高后，3 系列按长边 ≤1024、1025–2048、2049–4096、>4096 px 依次选基础版、2k、4k、8k。选档不保证输出尺寸。仅 8k 档输出及其检查点恢复允许最多 8192 × 8192 像素，单图仍限 32 MiB。

## 队列与诊断

减少 Windows 混合并发任务反复打开 SQLite 连接的开销，保留事务隔离、完整落盘和并发上限。修复 Windows 控制台输出中文测试日志时遮蔽原始错误的问题。见[失败记录与定向验证](../specs/007-queue-reliability/verification.md)。

## 锁定依赖

FastMCP 与 fastmcp-slim 升级到 4.1.2。按发布前的依赖审计结果更新 authlib、dnspython、filelock、joserfc 和 opentelemetry-api。Python 仍为 3.12.14，升级后请重新执行 `uv sync --locked --no-dev`。

## 升级与回滚

按[手册](../MANUAL.md)核对正式标签、资格记录和 CI。停止服务后备份配置、权限、任务账本和图片，记录旧提交，切换标签并锁定安装。验证失败时切回记录的提交并按对应锁文件恢复。升级不会自动改动 Host 配置。

历史任务先按原身份查询。重放原先省略 `model` 的 v0.3.1 请求时，显式传入 `gemini-nano-banana-2.1`，其他参数保持不变。新默认值会造成同身份参数冲突，不要换编号重提。

## 验证范围

保留 21 个工具、9 个资源和 6 个提示模板。见[离线验收](../specs/003-async-image-tasks/verification.md)。模拟请求及隔离 stdio 检查未验证真实 3 系列权限、费用、输出尺寸或实际 Host 加载情况。发布提交与 Windows CI 以正式附件 `release-eligibility.json` 为准。
