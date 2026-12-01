param([ValidateSet('full','quick')]$Mode = 'full')
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'Continue'
$root = 'D:\小红书ai专栏\看世界站'
$py = 'D:\Learning\.venv\Scripts\python.exe'
$logDir = Join-Path $root 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir ("update-{0}.log" -f (Get-Date -Format 'yyyyMMdd'))

function Log($msg) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $msg
    Add-Content -Path $log -Value $line -Encoding UTF8
}

# 上次失败留下的锁（git 索引锁、残留进程）先清掉
Get-ChildItem -Path (Join-Path $root '.git') -Filter '*.lock' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue

Log "===== 开始 ====="
Set-Location $root

if ($Mode -eq 'quick') {
    $out = & $py update.py --no-fetch 2>&1
} else {
    $out = & $py update.py 2>&1
}
$out | Out-File -FilePath $log -Append -Encoding UTF8
Log "update.py exit=$LASTEXITCODE"

# 有变化就提交并推送（无变化时 commit 会失败，这是正常的）
$status = & git status --porcelain 2>&1
if ($status) {
    & git add -A 2>&1 | Out-Null
    & git -c user.name=LouisZJS -c user.email=LouisZJS@users.noreply.github.com commit -m ("update: {0:yyyy-MM-dd HH:mm}" -f (Get-Date)) 2>&1 | Out-Null
    Log "committed"
}

$tokenFile = 'D:\小红书ai专栏\.github_token'
if (Test-Path $tokenFile) {
    $t = ([IO.File]::ReadAllText($tokenFile)).Trim()
    $b64 = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("LouisZJS:$t"))
    $env:GIT_TERMINAL_PROMPT = '0'
    # GitHub 直连偶尔被重置，走本机 Clash 代理（7877）；代理没开会失败，日志里能看到
    $push = & git -c http.proxy=http://127.0.0.1:7877 -c https.proxy=http://127.0.0.1:7877 `
        -c credential.helper= -c http.sslVerify=false -c http.extraHeader="Authorization: Basic $b64" `
        push origin main 2>&1
    Log ("push: " + ($push -join ' | '))
} else {
    Log "!! 没有 .github_token，跳过推送"
}

Log "===== 结束 ====="
