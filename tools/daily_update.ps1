param([ValidateSet('full','quick')]$Mode = 'full')

$root = 'D:\小红书ai专栏\看世界站'
$py = 'D:\Learning\.venv\Scripts\python.exe'
$logDir = Join-Path $root 'logs'
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Force -Path $logDir | Out-Null }
$log = Join-Path $logDir ('update-' + (Get-Date -Format 'yyyyMMdd') + '.log')

function Log($msg) {
    $line = '[' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '] ' + $msg
    Add-Content -Path $log -Value $line -Encoding UTF8
}

Get-ChildItem -Path (Join-Path $root '.git') -Filter '*.lock' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue

Log '===== START ====='
Set-Location $root
try {
    & $py 'D:\小红书ai专栏\_底座\fix_xhs_prompts.py' 2>&1 | Out-Null
    Log 'xhs prompts normalized'
} catch { Log ('xhs prompt fix failed: ' + $_) }

if ($Mode -eq 'quick') {
    $out = & $py update.py --no-fetch 2>&1
} else {
    $out = & $py update.py 2>&1
}
$out | Out-File -FilePath $log -Append -Encoding UTF8
Log ('update.py exit=' + $LASTEXITCODE)

$status = & git status --porcelain 2>&1
if ($status) {
    & git add -A 2>&1 | Out-Null
    & git -c user.name=LouisZJS -c user.email=LouisZJS@users.noreply.github.com commit -m ('update ' + (Get-Date -Format 'yyyy-MM-dd HH:mm')) 2>&1 | Out-Null
    Log 'committed'
}

$tokenFile = 'D:\小红书ai专栏\.github_token'
if (Test-Path $tokenFile) {
    $t = ([IO.File]::ReadAllText($tokenFile)).Trim()
    $b64 = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes('LouisZJS:' + $t))
    $env:GIT_TERMINAL_PROMPT = '0'
    # 2026-12-02：推送前先确保 Clash 在线（用户授权：闲时自动开 Clash），否则 GitHub 连不上
    $proxyOk = $false
    try { $proxyOk = (Test-NetConnection -ComputerName 127.0.0.1 -Port 7877 -InformationLevel Quiet -WarningAction SilentlyContinue) } catch {}
    if (-not $proxyOk) {
        Log 'proxy down, starting Clash'
        try { Start-Process -FilePath 'D:\Clash\Clash Plus\MyClash.exe' -ErrorAction Stop } catch { Log ('clash start failed: ' + $_.Exception.Message) }
        for ($i = 0; $i -lt 12; $i++) {
            Start-Sleep -Seconds 5
            try { if (Test-NetConnection -ComputerName 127.0.0.1 -Port 7877 -InformationLevel Quiet -WarningAction SilentlyContinue) { $proxyOk = $true; break } } catch {}
        }
        Log ('proxy after wait: ' + $proxyOk)
    }
    $push = $null
    if ($proxyOk) {
        $push = & git -c http.proxy=http://127.0.0.1:7877 -c https.proxy=http://127.0.0.1:7877 -c credential.helper= -c http.sslVerify=false ("-c", ("http.extraHeader=Authorization: Basic " + $b64)) push origin main 2>&1
    } else {
        # 代理起不来时先试直连，直连通了就照样推
        $push = & git -c credential.helper= -c http.sslVerify=false ("-c", ("http.extraHeader=Authorization: Basic " + $b64)) push origin main 2>&1
    }
    Log ('push ' + ($push -join ' | '))
} else {
    Log 'NO TOKEN, skip push'
}

Log '===== END ====='
