# 仓库门禁与草稿发布

目标仓库：https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp ，默认分支main，候选集成分支dev。执行范围与六步标准见 [DELIVERY-PLAN.md](DELIVERY-PLAN.md)，任务状态唯一来源为 [002/tasks.md](../specs/002-github-distribution/tasks.md)。Windows是当前唯一CI平台；本服务当前公开21工具、6 Prompts、9 Resources（初始迁移时为6/1/1）。初始迁移保留远端README/LICENSE；用户随后授权重写README，现提供快速入门，MANUAL维护详细步骤，LICENSE继续保留。

## dev、PR与Windows CI

1. 先从实际main基线在GitHub创建dev，然后把本地审查通过的项目文件提交并快进推送到dev。本次已获创建dev及提交推送授权；不强推main，不把私有.env、图片、数据库、依赖环境或日志提交。
2. 锁定初始化 `uv sync --locked`。Windows x64、Python 3.12.14、uv 0.12.9。使用 `uv run --no-sync python scripts/check.py --profile dev` 复现开发分支检查，换成 `--profile main` 复现主分支检查。
3. Windows 检查按以下范围执行。`quality` 名称、PR 必需状态、合入提交的发布资格验证和受保护发布环境保持不变。

   | 事件 | 实际检查 |
   |---|---|
   | 功能分支推送、目标为 dev 的 PR | 不触发。合入 dev 后检查 |
   | dev 推送（含合并） | 单元和组件测试 |
   | 目标为 main 的 PR、main 推送 | MCP 契约比对、集成测试及双协议 stdio |
   | Release 工作流的 verify | 仅发布前用 `--profile release` 运行全部 11 阶段，含全套测试、覆盖率、文档、依赖审计、凭据扫描、构建和空缓存安装 |

   `--base <完整提交>` 对比基线和 HEAD。仅 README、MANUAL、docs/specs 下 Markdown 和随附的流程状态文件可走文档检查。dev 验证路径选择与手册模板，main 验证文档契约与安装器集成。混合修改、无差异、基线缺失或不可读时执行对应分支常规检查。`test-reports/profile.json` 和 `checks.json` 记录分组与实际结果，CI 保留 14 天。发布阶段不按路径裁剪。
4. 当前 [dev→main PR #1](https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/pull/1) 使用 [main-pr-windows-quality规则集25471021](https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/rules/25471021)。规则仅匹配refs/heads/main、active、bypass_actors为空，要求PR、全部评审讨论解决、严格跟随最新main基线，并绑定GitHub Actions（integration_id=15368）的必需quality；禁止强推和删除。

   用户于2026-10-20明确说明只有本人维护，并授权本Agent审查通过后合并。因此采用单人维护流程：GitHub required_approving_review_count=0、require_last_push_approval=false；审查结论与受审SHA写入PR review/comment，由维护者的直接授权允许合入。此AI审查不冒充第二个GitHub账号的APPROVED，也不是GitHub可自动强制验证的人工审批。保持PR、Windows CI和其他规则，不用--admin或添加绕过身份。多人维护时可经授权恢复独立账号审批；Windows CI及代码审查仍不代替真实Host/收费验收。

5. Token默认只读，PR无业务密钥，第三方Actions固定完整SHA，不执行高权限pull_request_target。开发分支通过不能代替最终main合入SHA的发布资格。

## Release只创建草稿

2026-10-21用户明确授权：审查本地改动，提交推送dev、创建PR，Windows CI和审查通过后合并，复验main并创建Release草稿；不正式公开。已建立release环境（id24873880407），required reviewer为唯一维护者tsyecommercialdesigner-cloud，prevent_self_review=false，允许其按直接授权完成正常审批；不是独立第二账号审查，也不使用管理员绕过。deployment branch policy仅允许main。

已建立active标签规则集release-tags-immutable（id25518329），匹配refs/tags/v*，禁止更新/删除、bypass_actors为空；不禁止首次创建，CD获release审批后创建新tag。现有资格脚本读取环境reviewer规则，缺少保护即停止。已配置门禁不等于已经执行工作流，具体run、tag、草稿及最终SHA以GitHub实际记录为准。

1. PR经评审及明确合入授权后合并，等待同一完整SHA在main的push CI全部成功。不得借用dev或合并前PR的结果。
2. 在默认分支手动触发Release workflow_dispatch，输入已合入SHA。受信任默认分支代码先验证40位小写SHA、默认分支祖先关系、该SHA成功的main push CI、quality及所有job成功、X.Y.Z版本及不存在的vX.Y.Z，再checkout目标、锁定安装并重跑检查。
3. verify只读，publish等待release环境审批才取得contents:write。此job名称沿用publish，但行为只创建不可覆盖的新tag与 **draft Release**，`gh release create --draft --verify-tag` 不正式公开Release；不会调用自动转公开命令。
4. 草稿使用同一verify产物：wheel/sdist、SHA256SUMS、release-eligibility.json及说明中的完整SHA、CI URL。tag在此阶段已经创建并可见，草稿Release不作为成员正式发行版；安装器明确拒绝draft/prerelease，不因tag存在跳过Release资格检查。不发布PyPI或远程部署。
5. 保留草稿URL，由维护者核对版本、tag指向、完整SHA、main CI、Host/收费验收记录、SHA256SUMS所覆盖的包哈希与验收JSON，确认无秘密或业务资料。核对通过并另获正式公开授权后，才在GitHub编辑该草稿并选择Publish release；不能在生成草稿的同一自动步骤直接公开。
6. 正式公开后从实际远端tag在独立目录clone，核对SHA、锁定无开发依赖安装及smoke，并追加发布证据。现阶段这些远端发布行为尚未执行；本地sdist安装不是正式发行证据。

如果tag已创建而草稿创建失败，停止并保留日志/产物，不重指tag。是否恢复同一产物的草稿或发布新版本需明确决定。不得为重跑而覆盖已发布tag/Release，人工最终公开也不得替换已核对资产。

2026-10-21首次受控草稿运行 [39529304202](https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/actions/runs/39529304202) 在只读资格检查阶段失败：仓库根 REST URL 尾随斜杠导致 HTTP 404，publish 被跳过，没有创建标签或草稿。修复根 URL 构造，并增加实际 Request URL 的回归检查；后续仍须通过 dev→PR→Windows CI→合并及同 SHA main CI，再重新发起草稿流程，不跳过资格检查。

随后 [39530083752](https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/actions/runs/39530083752) 校验和环境审批成功，创建v0.2.0草稿及指向66555d72742cf54b98bd3dc4c57a94d3a98d7818的标签。草稿附件复核发现构建工具的dist/.gitignore被误列入SHA256SUMS；清单改为只计算当前版本的wheel/sdist，并以真实PowerShell步骤测试排除辅助文件、旧包和缺包失败。修复草稿时只允许根据原有两个包的下载哈希重新上传SHA256SUMS，保持标签、两个包和release-eligibility.json不变，并重新下载复核全部附件；不重跑已存在标签的创建流程，不正式公开。草稿说明及修复记录须同时保留，最终状态按GitHub记录核验。

## 回滚与旧安装

按MANUAL第5节保留.env/ACL、图片、tasks.sqlite3与batches.sqlite3，再切回已记录的SHA、安装该锁及复验协议。0.1不处理新任务队列，保留数据，勿用reset --hard、clean -fdx或删账本绕过问题。

main初始SHA ce7ce74a357782fcda820174c60a9c41090d7fa9只有README/LICENSE，不能当作可用MCP版本。上述草稿阶段的授权不包含最终公开；用户随后另行授权核对、公开及正式版本安装，现v0.2.0已公开，独立远端安装和无收费协议通过，见[正式发布验收](RELEASE-ACCEPTANCE.md)。安装器仍拒绝草稿/缺失Release，tag存在也不改变这一点。

2026-10-21本轮仅调整默认安装盘符为D盘，归档发布验收文档和任务状态，经dev→PR→Windows CI与审查后合入main。默认目录为D:\MCP\zhenzhen-nanobanana-mcp，层级不变；不搬迁现有安装、不修改用户Host、不新增收费调用、不运行发布工作流，也不修改或重复发布v0.2.0。旧版脚本安装到D盘须显式传入-InstallRoot 'D:\MCP'；本轮提交不声称已回写发行标签。

同日后续用户授权准备0.2.1，取代上段仅合并不运行CD的阶段范围：经dev→PR→Windows CI及审查合入、同SHA main CI成功后，使用现有release环境正常审批创建v0.2.1草稿；不正式公开、不新增收费调用。D盘默认安装路径和最新验收文档纳入新包；v0.2.0保持原样，见[0.2.1候选说明](RELEASE-0.2.1.md)。

同日后续授权准备v0.2.2，将已合入的同步出图与等待工具纳入新版，沿用dev→PR→Windows CI与审查→合并、同SHA main CI及受控CD草稿流程，见[0.2.2候选说明](RELEASE-0.2.2.md)。本阶段仅创建草稿，不正式公开、不更新现用D盘安装、不新增收费调用，也不修改已有v0.2.0/v0.2.1。

## v0.3.0 发布授权（2026-10-22）

用户已授权同步dev并在CI确认后进行Release，明确选择v0.3.0；该授权包括草稿核对后的正式公开。保留原始验收证据，不新增收费调用、不修改现用Host配置或D盘安装。先由现有受控CD生成新标签/草稿及附件，正常执行release环境审批，核对版本/精确SHA/main CI/哈希后公开，再在独立目录验证发布版本；不修改旧Release。新版范围和未验证项见[发布说明](RELEASE-0.3.0.md)。

## v0.3.1 修复发布授权（2026-10-22）

用户在 PR #26 修复及精确 main CI 通过后授权“按流程 Release 这次的修复”。按补丁版本 v0.3.1 经 dev→PR→Windows CI与审查→合并、同 SHA main CI、受控 CD 正常环境审批创建草稿，核对同一附件后正式公开并在独立目录安装/协议验收。本轮不修改现用 Host/D 盘安装、不新增收费调用或覆盖旧 Release，保留原始失败和业务证据；见 [发布说明](RELEASE-0.3.1.md)。
