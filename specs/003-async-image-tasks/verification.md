# 2026-10-20 本地验收：新 API 与异步任务

环境：Windows x64、PowerShell 7、uv0.12.9、Python3.12.14、FastMCP4.1.0、MCP2.3.0。版本0.2.0，分支 feature/async-image-tasks，继承尚未提交的 GitHub 分发迁移。无提交、推送、合并、发布、真实绘图或运行副本更新。

## 验收证据

| ID | 已验证行为与证据 |
|---|---|
| AT01 | tests/test_service.py：七模型所有适用格式与有/无参考图的28种组合；非法模型/格式与Edits组合在请求前拒绝。tests/test_tasks.py：不支持组合整组无新增。四变体继承用户确认的基础限制，分辨率1024/2048边界与Flash-lite保持验证。 |
| AT02 | MockTransport检查URL、Bearer头、Generations image字符串数组、Edits重复image字段（无image[]）、无参考图仍multipart、response_format=url、Chat最小字符串与Gemini省略generationConfig；图片字段解析、纯文本/业务/内容/下载错误及无下载凭据泄露验证。 |
| AT03 | 10任务gate验证工具先返回再放行渲染；多实例/线程验证唯一抢占与共享并发。两个独立stdio子进程共享同一SQLite目录，两个协议模式各验证10任务、跨进程复用、并发2时gate前恰好2个请求标记、gate后恰好10个排他标记和成功结果，无重复派发。 |
| AT04 | 同三元组同内容复用、不同命名空间/线程隔离、内容冲突整组回滚、跨线程同时提交只新增一条；重启复用结果不重新加载参考图。未以供应商端exactly-once作承诺。 |
| AT05 | 模拟queued/preparing恢复、running转unknown且不重发；正常关闭inflight、过期owner发送前失权、缺少参考图无POST、网络超时unknown、结果落账失败由heartbeat修复unknown而不重发。原上游地址与新配置不同时queued不向新地址派发。 |
| AT06 | 任务schema、scope、筛选、分页/next_cursor、成功图片文件与元数据；混合失败/unknown/cancelled为MCP isError，queued/running查询成功，历史批次只读保留。 |
| AT07 | 每轮1–12、容量12–1000、并发1–10及默认4/200；容量满/冲突原子拒绝；preparing取消阻止POST，running取消unknown，其他Host取消后原等待退出前保留并发槽。 |
| AT08 | 真实SDK stdio：2026-07-28元数据模式与2025-11-25握手模式，6工具/1Prompt/1Resource、免费计划、输入/输出/错误；fake provider跨进程生命周期不联网。smoke验证空.env拒绝启动/不回退/不泄露。 |
| AT09 | MANUAL十节与四模板、README、当前契约、0.2.0元数据/锁、运行清单tasks.py、tasks.sqlite3忽略规则同步；docs/API-ENDPOINT.md的Git路径大小写已与实际文件一致，用户文档内容未改写。001契约保留历史并标明取代关系。 |

本地统一入口：`uv --cache-dir .cache/uv run --no-sync python scripts/check.py`。11阶段为格式、lint、mypy、unittest、覆盖率、文档、导出契约、秘密/依赖审计、sdist/wheel构建、真实stdio协议、独立成员安装。67项unittest通过；覆盖率仅记录，不新增降低门槛或用覆盖率代替行为验收。队列16项专项包含上述双进程测试。原始证据为本机忽略的 test-reports/checks.json、unit.log、coverage.xml、dependency-audit.json、protocol.log、member-install.log。

独立安装从0.2.0 sdist解包到临时目录，空专用缓存执行 `uv sync --locked --no-dev`，确认依赖来自新.venv且无mypy；异cwd读取项目私有测试.env覆盖进程假值。重复锁定安装保留测试.env字节及NTFS SDDL，然后运行两个协议版本smoke，业务请求0。开发环境和真实配置保留。契约导出也使用空临时输出目录，避免lifespan触碰业务队列。

## 未验证与交付边界

- 所有绘图与编辑使用替身，本次收费调用0。新API文档引用的 docs/validation/2026-10-20 原始报告未在仓库提供；不把文档历史描述当作本次现场验证或账单核验。四变体、Chat/Gemini多模态与Generations参考图编码保留为待收费验证的兼容映射。
- 本次未做四Host GUI、真实上游、Linux/macOS、网络文件系统或不同机器共享SQLite验证。不保证精确输出尺寸、费用、退款或供应商网络侧exactly-once。
- SQLite只在同一实际输出目录共享本地队列；多个Host需配置相同并发。MCP关闭期间不执行，心跳租约30秒，重启仅恢复明确未发出任务。命名空间不是多用户认证。
- C:\MCP运行副本、用户.env/ACL、Host配置、现有业务账本未修改；无新成员ZIP。GitHub迁移G06仍待授权和实际远端CI/评审/发布，本地通过不等于GitHub Release已发布。

## 2026-10-21后续：首张真实收费验收

用户另行授权1张主图及相同身份重放，不授权批量或发布。main728172c的独立stdio实例实测gemini-nano-banana-2.1基础版/DALL·E Generations：约0.328秒返回queued，约24.390秒查询到succeeded，1张1024×1024 PNG保存并核对哈希。相同三元组/请求重放reused=true，任务行及图片不变，HTTP观察共1次POST且第二次请求保护未触发。完整证据与边界见[单张验收记录](../../docs/SINGLE-IMAGE-ACCEPTANCE.md)；不能扩展为其余模型、接口、编辑、批量或账单金额实测通过。上述原有记录仍表示各自实施时点的验证范围。

## 同日后续：三张并发生成与一次编辑

用户新增授权后，一次提交3项gemini-nano-banana-2.1详情页，约0.438秒返回queued，查询同时3项running，真实HTTP重叠峰值3，约32.531秒三项全部succeeded。随后使用先前主图的绝对路径，提交一次nano-banana-pro multipart Edits，约0.375秒返回queued、40.469秒查询到succeeded。四张1024×1024 PNG均验证格式/像素/字节/hash并目视检查；原图未改动。整批及编辑分别按原身份重放，均reused=true、任务行不变，真实POST计数3→3及4→4，预算保护未触发。完整记录见[小批量与编辑验收](../../docs/BATCH-EDIT-ACCEPTANCE.md)；未做10项、故障恢复、其它模型/接口或发布。

## 同日后续：十项详情页真实验收

按用户后续授权，一次登记10项基础gemini-nano-banana-2.1 Generations，0.406秒返回queued；默认并发4，查询running和真实HTTP重叠峰值均为4，80.625秒观察到全部成功。9张1024×1024 PNG及1张2048×2048 JPEG均校验通过；整批原身份重放10项reused=true，账本不变、真实POST仍为10、预算保护未触发。见[10项验收](../../docs/TEN-IMAGE-ACCEPTANCE.md)。未做故障恢复或发布。

## 2026-10-22：v0.3.0当前会话补充验收

正式v0.3.0/c6121a7的当前Codex会话实测：主图1项、详情3项、原图编辑1项、详情10项。异步登记分别92/63/67/93ms返回queued；查询running后全部succeeded，15张1024×1024图片落盘、解析/字节/SHA256通过。3项及10项批次分别观察并发3/5，证据是MCP查询和100ms只读SQLite采样，不是HTTP抓包。S/B/E/T的完整三元组及逐图摘要见[当前版本真实验收](../../docs/LIVE-V0.3.0-ACCEPTANCE.md)，与上方旧main728172c/并发4记录分开。

原身份、完整参数重放均reused=true；POST计数1→1、3→3、1→1、10→10，完整任务行、供应商幂等键和图片不变；编辑原图哈希保持一致。不能将正常checkpoint时recovery_attempts=1解读为发生过故障恢复。未核对账单或供应商端exactly-once，未扩展全模型/变体、同步入口及真实故障恢复验收；原始材料仅留本机，本次文档归档无新增收费请求、Host改动或Release。

## 2026-12-14 · gemini-nano-banana-3 离线验收

- Windows、Python 3.12.14，173 项单元和集成测试通过。首次运行时，测试恢复环境变量后丢失空值，Git 子进程退出 128，两项分发测试失败。用最小环境恢复操作复现后，仅在复验进程设置 `GIT_CONFIG_COUNT=0` 隔离外部注入的配置，未更改 Git 设置、跳过测试或放宽阈值。
- `MockTransport` 覆盖 4 个新增型号 × 3 个端点 × 有无参考图，共 24 种请求。检查 Gemini 路径、Chat 和 Generations 请求体、显式尺寸选档与省略尺寸保留型号。混合批次包含不支持的 Edits 时整批拒绝。
- 同步生成后用相同身份异步提交，返回 `reused=true`，模拟绘图请求总数为 1。另一项测试使用本地构造的 8192 × 8192 PNG，确认 8k 输出落盘，移除该测试输出后从检查点恢复，字节一致，未再次发起绘图。普通解码仍拒绝该尺寸。
- stdio 隔离检查覆盖 auto 和 legacy，均发现 21 个工具、9 个资源、6 个提示模板。`list_models` 提供 4 个家族共 11 个型号，默认仍为 `gemini-nano-banana-2.1`。MCP 契约快照、文档检查和四段 OpenAPI 的新增枚举核对通过。
- 未调用真实绘图服务。以上结果不验证供应商的模型权限、实际输出尺寸、费用或现用 Host 的加载状态。

## 2026-12-14 · 默认绘图模型切换

在上述接入验收后，将开发源码的默认型号从 `gemini-nano-banana-2.1` 切换为 `gemini-nano-banana-3`。Windows 隔离环境原有 173 项测试通过，另新增并单独运行 1 项旧型号重放回归测试，通过。Ruff、mypy、契约和文档检查通过。

- 两种 stdio 模式验证了 `list_models`、能力资源及同步、异步、设计、商品套图和复刻输入契约的默认值一致。业务联网调用为 0。
- 模拟请求验证省略型号后按长边选择 3 系列基础版、2k、4k、8k，显式选择 2.1 仍有效。同步默认 8k 任务以显式 3 系列基础型号及相同分辨率异步重放，只发出 1 次模拟绘图请求。
- 以显式 2.1 和 2048px 长边模拟旧默认任务。原身份省略型号重放会因新旧参数冲突被拒绝，显式恢复 2.1 后复用原记录，模拟绘图请求总数仍为 1。未访问真实账本，未更新现用安装。

## 2026-12-14 · spec-superflow 首次接入

A07、A08 的实现和前述验收早于插件接入。本次用 spec-superflow 2.1.0 的 Direct 流程复验现有工作区，变更名为 `nano-banana-3-default`。三份项目约定与[工程指南](../../docs/ENGINEERING-GUIDE.md)已同步。插件生成的[变更状态](../../changes/nano-banana-3-default/.spec-superflow.yaml)和[范围回执](../../changes/nano-banana-3-default/.superpowers/sdd/workflow-selection.json)保留在仓库内。

项目约定正文与本地链接、文档示例和 MCP 契约快照检查通过。沿用前述测试子进程的 Git 配置隔离，插件通过 `workflow complete` 运行全部 174 项离线测试，105.005 秒，结果为 `verified`。其中包含旧型号重放回归测试。本次未执行提交、远端 CI 或真实上游验收。

插件的 `workflow show` 与 `resume` 均确认流程已结束。2.1.0 写入的 `test_result` 含未加引号的冒号和空格，PyYAML 无法直接解析该文件。读取状态请使用插件的 JSON 输出。原始状态文件保留不变。
