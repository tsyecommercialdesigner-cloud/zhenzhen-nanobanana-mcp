# 方案

GH07 使用独立的 `scripts/upgrade-from-github.ps1`，从维护源码运行以兼容尚无此入口的旧标签。复用同目录安装器的发布核验，普通升级拒绝已跟踪改动。覆盖模式先检查私有路径，再用本地 stash 保存暂存区和工作区，按完整 ID 配对原提交。两种方式都使用受保护的分离 HEAD 切换，未跟踪文件不参加备份。覆盖冲突且未切换时，在干净的原提交上还原本次改动。切换后安装或协议失败由成员用输出参数显式回滚，复核原提交和运行环境，保留 stash。

保留Python3.12.14、FastMCP及stdio，不自动迁移SDK。关联既有origin/main，本地migration/github-distribution分支以远端初始提交为父，保留工作树。CI主要平台Windows；其他平台尚未声明支持，现有Windows目录联接测试不冒充跨平台验收。

GH02 分层运行 `scripts/check.py`，详见[发布规范](../../docs/RELEASE.md)。`tests/run_group.py` 按 unittest 发现结果分组，配置、路由及工作流规则归单元，真实进程及安装器归集成，队列压力和大图恢复留给发布前，其余默认归组件。Release 直接全量发现，不依赖分组。测试命令失败返回非零。

锁定安装验收以构建sdist在临时父目录解包，空专用cache执行uv sync --locked --no-dev、smoke，验证运行依赖未借用开发环境及测试.env/ACL保留。CI的源码来自clean checkout；未上传前本地构建验收不能称为GitHub目标发布clone验收。

PR/push工作流用只读token，Actions固定核对过的SHA，uv固定0.12.9，Python3.12.14。稳定quality检查包含真实检查，不使用跳过/continue-on-error。workflow_dispatch发布接收完整SHA，仅默认分支工作流可运行，API验证同SHA默认分支push CI全成功，再重新检查/安装；publish作业使用release环境并独占contents:write。该环境需维护者设置required reviewers/tag规则，否则不得声称审批门禁启用。

手册以Release页面和受控安装脚本获取真实tag/SHA，核对CI/发布记录后clone；没有Release即停止。升级使用精确SHA/tag、检测dirty/untracked冲突、--no-overwrite-ignore，保留.env/outputs。旧非Git安装保留原目录，clone到新的同名项目目录父路径，转移私有数据前核对目标不存在，不清空旧环境。可选ZIP只说明既有显式命令，不重新生成/发布ZIP。
