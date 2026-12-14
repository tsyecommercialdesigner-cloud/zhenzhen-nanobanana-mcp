#requires -Version 7.0
[CmdletBinding(DefaultParameterSetName = 'Upgrade')]
param(
  [string]$ProjectDir = 'D:\MCP\zhenzhen-nanobanana-mcp',
  [Parameter(ParameterSetName = 'Upgrade')]
  [ValidatePattern('^v[0-9]+\.[0-9]+\.[0-9]+$')]
  [string]$Tag = 'v0.4.1',
  [Parameter(ParameterSetName = 'Upgrade')]
  [ValidatePattern('^[0-9a-f]{40}$')]
  [string]$ExpectedCommit,
  [Parameter(ParameterSetName = 'Upgrade')]
  [switch]$Overwrite,
  [Parameter(ParameterSetName = 'Rollback', Mandatory)]
  [ValidatePattern('^[0-9a-f]{40}$')]
  [string]$RollbackCommit,
  [Parameter(ParameterSetName = 'Rollback')]
  [ValidatePattern('^[0-9a-f]{40}$')]
  [string]$Backup
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$ProjectDir = (Resolve-Path -LiteralPath $ProjectDir).ProviderPath
if ($env:UV_PROJECT_ENVIRONMENT -and $env:UV_PROJECT_ENVIRONMENT -ne '.venv' -and
    $env:UV_PROJECT_ENVIRONMENT -ne (Join-Path $ProjectDir '.venv')) {
  throw 'UV_PROJECT_ENVIRONMENT 指向其他环境，请在未设置该变量的 PowerShell 中运行。'
}

function Invoke-ProjectGit {
  $result = git -C $ProjectDir @args
  if ($LASTEXITCODE -ne 0) { throw "Git 操作失败 ($($args[0]))，停止执行。" }
  return $result
}

function Assert-ProjectCommit([string]$Commit) {
  if ((Invoke-ProjectGit rev-parse HEAD) -cne $Commit) { throw '当前提交不符，停止执行。' }
}

function Get-TrackedChanges {
  Invoke-ProjectGit status --porcelain --untracked-files=no
}

$root = Invoke-ProjectGit rev-parse --show-toplevel
if ([IO.Path]::GetFullPath($root) -ne [IO.Path]::TrimEndingDirectorySeparator($ProjectDir)) {
  throw '必须指定现有 Git 安装的根目录。'
}
if ((Invoke-ProjectGit remote get-url origin) -cne 'https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp.git') {
  throw '安装仓库 origin 不匹配。'
}
$previous = Invoke-ProjectGit rev-parse HEAD
$changes = Get-TrackedChanges
if ($changes -and !$Overwrite) { throw '存在已跟踪文件改动。升级可显式指定 -Overwrite，回滚前请先保留并处理改动。' }
if ((Invoke-ProjectGit ls-files --unmerged) -or (Invoke-ProjectGit ls-files --killed)) {
  throw '存在未解决的合并或文件与目录冲突，请先处理。'
}
if ($RollbackCommit) {
  $target = $RollbackCommit
  if ((Invoke-ProjectGit rev-parse --verify "$target^{commit}") -cne $target) { throw '回滚提交不存在。' }
  if ($Backup -and ((Invoke-ProjectGit rev-parse --verify "$Backup^1") -cne $target -or
      (Invoke-ProjectGit stash list --format=%H) -notcontains $Backup)) {
    throw '指定备份与回滚提交不匹配。'
  }
} else {
  $evidence = & (Join-Path $PSScriptRoot 'install-from-github.ps1') -Tag $Tag -VerifyOnly
  if ($evidence.Tag -cne $Tag -or $evidence.Commit -cnotmatch '^[0-9a-f]{40}$' -or
      ($ExpectedCommit -and $evidence.Commit -cne $ExpectedCommit)) {
    throw '发布资格与目标标签或提交不符。'
  }
  Invoke-ProjectGit fetch origin tag $Tag
  $target = Invoke-ProjectGit rev-parse "refs/tags/$Tag^{commit}"
  if ($target -cne $evidence.Commit) { throw '标签提交与发布记录不匹配。' }
}

# Neither release nor index may turn local secrets or task data into managed files.
$privatePaths = '^(\.env(?:\.(?!example$)[^/]*)?|outputs|\.venv)(/|$)'
if (((Invoke-ProjectGit ls-files) -match $privatePaths) -or
    ((Invoke-ProjectGit ls-tree --name-only $previous) -match $privatePaths) -or
    ((Invoke-ProjectGit ls-tree --name-only $target) -match $privatePaths)) {
  throw '检测到 Git 跟踪的私有路径，停止切换。'
}

Write-Host "切换前提交 $previous"
$saved = $null
if ($changes) {
  $before = Invoke-ProjectGit stash list -1 --format=%H
  Invoke-ProjectGit -c user.name=Upgrade -c user.email=upgrade@localhost stash push -m "nanobanana before $Tag from $previous"
  $saved = Invoke-ProjectGit rev-parse --verify refs/stash
  Write-Host "本地改动备份 $saved"
  if ($before -eq $saved -or (Invoke-ProjectGit rev-parse "$saved^1") -cne $previous) {
    throw '无法核对本次备份，停止切换。'
  }
}
if (!$RollbackCommit) {
  $restore = "-RollbackCommit $previous"
  if ($saved) { $restore += " -Backup $saved" }
  Write-Host "请保存回滚参数 $restore"
}
Assert-ProjectCommit $previous
if (Get-TrackedChanges) { throw '仍有未备份的改动，停止切换。' }
try {
  Invoke-ProjectGit switch --detach --no-overwrite-ignore $target
} catch {
  if ($saved -and (Invoke-ProjectGit rev-parse HEAD) -ceq $previous -and !(Get-TrackedChanges)) {
    Invoke-ProjectGit stash apply --index $saved
  }
  throw
}
Assert-ProjectCommit $target
if (Get-TrackedChanges) { throw '切换后仍存在已跟踪改动，停止安装。' }
if ($Backup) { Invoke-ProjectGit stash apply --index $Backup }

uv --directory $ProjectDir sync --locked --no-dev
if ($LASTEXITCODE -ne 0) { throw '依赖安装失败，保持 Host 停用。' }
pwsh -NoProfile -File (Join-Path $ProjectDir 'scripts/smoke-test.ps1')
if ($LASTEXITCODE -ne 0) { throw '协议复验失败，保持 Host 停用。' }
Assert-ProjectCommit $target
if ($RollbackCommit) {
  Write-Host "ROLLBACK_OK $target"
} else {
  if (Get-TrackedChanges) { throw '检查期间出现源码改动，无法确认已完整升级。' }
  Write-Host "UPGRADE_OK $Tag $target"
}
