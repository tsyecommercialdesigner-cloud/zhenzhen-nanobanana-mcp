# 可靠性与容量验证

2026-10-21，Linux x64、Python3.12.14、uv0.12.23、PowerShell7.4.13。继续使用feat/ecommerce-design-workflow，保留005/006未提交工作。未提交、推送、发布或修改私人Host/成员安装。

最终 `uv run --no-sync python scripts/check.py`退出0，11阶段全部通过：format/lint/types/unit/coverage/docs/contracts/security/build/protocol/member-install。输出test-reports/reliability-full-gate.log、checks.json和各阶段日志均属于本次实际运行。

实际执行128项测试，127通过、1项Windows注册表测试在Linux按平台跳过。新增14项可靠性专项和1项三模型适配测试。最初协议检查发现批量上限替换误改等待时限断言，已恢复1200秒；最终完整检查重新执行并通过，未改变等待上限或降低断言。

| 要求 | 实际验证 |
|---|---|
| QR01 | 复刻覆盖三个真实模型家族的执行名称、接口及端点；已有2k/4k路由继续通过；Prompt/Resource/当前文档去掉旧模型导向。prompt_target与实际分档模型一致 |
| QR02 | 5个同时进行的同步MCP调用都进入受控Provider后才放行；同时登记20项异步任务立即返回，最后25项均完成且并发峰值恰好5。21项输入拒绝；15屏详情可单次提交，分批重放不重复出图 |
| QR03 | 旧字段指纹/旧SQLite schema构造后原任务复用成功；新增字段原地迁移；连接失败后重试保留Idempotency-Key；参考摘要不符时post_attempts=0，修正后原键继续；连接失败后原图变化仍用冻结副本 |
| QR04 | 2次连接失败后第3次成功、键不变；ReadTimeout和HTTP503均不盲目重发。GET失败9次后可显式按原响应恢复且POST仍1次；响应后关闭进程再启动仅下载；暂时输出写失败从检查点恢复且render仍1次 |
| QR05 | 文件篡改/缺失通过查询发现；修复需要repair_files；损坏字节保留在.corrupt备份，恢复后SHA与原输出一致。图片URL变为其他内容时连续重试均拒绝替换原摘要，恢复原内容后才完成；响应检查点篡改拒绝且不重新出图 |
| QR06 | 仅安全阶段重排，混入未知POST的批次整体拒绝；尝试数、恢复能力和文件状态公开；等待与取消回归及recovering重启通过 |
| QR07 | 3个独立进程、200任务按20项批量登记，共用一个WAL账本；渲染峰值5，200个唯一派发标记、200个校验成功输出、无丢失/重复，SQLite integrity_check=ok |
| QR08 | 两协议实际stdio执行20项同步生成与原任务文件修复，派发数仍20；17 Tools/2 Resources/2 Prompts发现、schema生成检查、空缓存源码包无开发依赖重复安装、假.env内容/权限保留及安全审计通过 |

SQLite本次负载报告test-reports/sqlite-load.json：jobs=200、processes=3、peak_concurrency=5、elapsed_seconds=1.381、duplicate_dispatches=0、verified_outputs=200、sqlite_integrity=ok。耗时包含本次本机进程启动和小图替身执行，不是供应商吞吐或大图片性能基准。元数据采用短事务，图像/大响应保存为本地文件，故当前本机目标继续使用SQLite；没有依据引入额外数据库。跨机器/网络盘、持续高写入和真实大图负载未验证，未来如需要再评估开源免费的PostgreSQL。

队列/Provider/文件完整性模块父进程语句覆盖率约94%，跨进程/stdio断言另以实际文件、任务状态和唯一派发标记确认，未合并子进程覆盖率。记录中不包含未执行的真实业务成功：供应商全部使用受控替身，真实收费请求0，未证明上游支持Idempotency-Key去重，亦未运行Windows CI或实际Host界面验收。

当前运行环境未显式设置NANOBANANA_CONCURRENCY/MAX_PENDING_TASKS/SAFE_ATTEMPTS，使用代码默认5/200/3。已有成员安装仍须在后续发布升级后使用新功能；本次未替用户改写旧环境配置或重启私人服务。

复现：按005验证记录初始化本环境缓存/PowerShell路径，运行 `uv run --no-sync python scripts/check.py`。独立专项：`uv run --no-sync python -m unittest discover -s tests -p test_reliability.py`；基准会生成本次新的sqlite-load.json，数值随机器而变。测试不需要真实密钥且禁止添加收费探针。

## 2026-10-22：正式v0.3.0真实业务补充

先前受控替身/200项负载与故障注入结论保持原范围。后续另获用户授权，在正式v0.3.0/c6121a7的当前Codex会话执行15项真实生成/编辑；详见[逐任务与逐图验收](../../docs/LIVE-V0.3.0-ACCEPTANCE.md)。3项和10项批次分别观察3/5项同时running，落盘及同身份重放无新增POST；十项计数保持10→10，15项图片解析、大小、SHA256和路径校验通过。该并发证据是MCP/本地账本状态，不是供应商内部调度量测。

补充QR03/QR05的真实文件摘要与幂等复用证据，不将其扩展为QR04真实故障、重启恢复或供应商账单验收。checkpoint()正常保存响应也递增recovery_attempts，因此值1不是一次故障或重复POST的证据。原始私有请求/日志、账本、图片和来源检查点保留本机，公共文档仅列测试身份、相对路径、摘要与边界。本次归档无新增收费请求，不修改Host、D盘安装、依赖或Release。

## 2026-10-22：Windows 队列/stdio CI 修复

保留 main CI39726182926 与 dev CI39724803722 attempt 1 的失败日志；修复重复结构事务及 WAL 连接生命周期，Windows 测试等待实际子进程释放数据库。新增 4 项回归后本地 169 测试/11 阶段通过，审查补充后 20 项定向测试和类型检查通过；原截止时间、防重、全局并发及 FULL 不变。详见[修复证据与边界](../../docs/QUEUE-CI-REPAIR.md)。无真实收费、Host/安装变更或发布；远端结果以对应 PR 及精确合入 SHA 的 CI 为准。

补充修复后的最终本地检查：170 项测试和 11 阶段全部通过，3 进程/200 项并发峰值 5、重复派发 0、200 输出验证、SQLite integrity_check=ok；隔离成员安装通过、无开发依赖且业务调用 0。先前所有失败记录保留。远端流程由 PR #26 记录，不预写未来结果。

## v0.4.0 发布准备 · 混合队列回归

[main CI 49235068210](https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/actions/runs/49235068210) 在 `f1abc9bc8de4afc9cf8a4b35ce0a2aa0c6dab515` 上运行 174 项测试，`test_five_simultaneous_sync_calls_and_twenty_async_items` 第 120 行的完成状态断言失败。控制台打印失败日志时又出现 UnicodeEncodeError。保留原始 unit.log（SHA256 `46b174a7d0f8332cde17fb983a0f0df648cb8ee6fe1b646ea00c1eb88cfe1a99`）和 checks.json，不重跑该提交。

本地对同一测试的 SQLite 建连注入 40 ms 延迟，观察到 255 次打开，5 秒返回时 15 项成功、4 项恢复中、1 项运行中。原始远端日志没有逐项状态或 I/O 计时，无法确定远端唯一诱因。修改后同一注入下仅打开 4 次，20 项均在原截止前成功。仅队列所属线程复用独立的只读与写入连接，事务不跨 await，嵌套访问另开连接。保留 FULL、路径和物理文件检查、关闭释放、租约、并发与幂等规则。失败时打印逐项状态，控制台无法编码时输出 UTF-8 字节并保留原始错误退出码。

本地 38 项定向测试通过，覆盖队列、stdio、多进程负载、事务隔离、关闭释放及 Windows 控制台。具体远端结果见后续 PR 和对应合入提交。

## v0.4.0 发布准备 · stdio 等待

[dev CI 49236503519](https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/actions/runs/49236503519) 在 `48cd93b` 的 20 项 stdio 测试中返回 `wait_timed_out=true`，14 项成功、2 项运行中、4 项排队。原始 unit.log 的 SHA256 为 `b561801df1656bc20f4da04516eafa084b0b22fa011adac8c8fe8a86be1885ae`。同提交 PR 检查通过，未用其替代失败记录。

两项任务的受控等待原先反复构造 6 次结果，现在只在返回时构造 2 次。等待期间按同一查询读取任务状态，完成或超时后仍校验成功图片。无参考图时跳过空列表更新，成功时在同一事务释放 owner，取消与异常仍执行清理。没有远端 I/O 细分数据，无法断定唯一耗时来源。保留 10 秒 stdio 等待、5 秒恢复及原派发断言。本地队列、同步工具、可靠性及编码 49 项定向检查通过，契约快照不变。
