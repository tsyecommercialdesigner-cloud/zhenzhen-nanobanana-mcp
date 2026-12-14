# 任务

本文是异步功能实现与隔离验收的状态唯一来源；GitHub交付G06的分阶段授权及进度见002/tasks.md。

- [x] A01 阅读新API和既有代码，确认保留变体、SQLite三元组。
- [x] A02 新API支持矩阵、请求/响应映射及契约测试。
- [x] A03 SQLite持久队列、原子幂等、后台并发、重启/取消/不确定状态。
- [x] A04 FastMCP lifespan与异步提交/查询/取消工具、协议检查。
- [x] A05 版本/手册/契约/运行清单和CI一致性同步。
- [x] A06 必要行为/故障/并发/独立安装验收与证据收敛，无收费实测。见 verification.md。
- [x] A07 接入 gemini-nano-banana-3 四档型号，更新模型发现、分辨率路由、8k 输出恢复、接口契约及手册。离线结果见 [verification.md](verification.md)。
- [x] A08 同步出图、异步提交、设计和复刻默认使用 gemini-nano-banana-3。已验证默认选档、显式覆盖、旧身份防重和 stdio 发现。
