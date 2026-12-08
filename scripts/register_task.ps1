# Windows 작업 스케줄러에 하루 2회(09:00, 21:00) 실행 작업을 등록합니다.
# 사용법 (프로젝트 루트에서):  powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1
param(
    [string]$TaskName = "SteamFreeGameClaimer",
    [string[]]$Times = @("09:00", "21:00")
)

$ProjectDir = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectDir ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    Write-Error ".venv 가 없습니다. 먼저 'python -m venv .venv; .venv\Scripts\pip install -e .' 를 실행하세요."
    exit 1
}

New-Item -ItemType Directory -Force (Join-Path $ProjectDir "logs") | Out-Null
$Cmd = "cd /d `"$ProjectDir`" && `"$Python`" -m steam_free_claimer run >> logs\claimer.log 2>&1"

$Action   = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c $Cmd"
$Triggers = $Times | ForEach-Object { New-ScheduledTaskTrigger -Daily -At $_ }
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Triggers -Settings $Settings -Force | Out-Null
Write-Host "등록 완료: $TaskName ($($Times -join ', '))"
Write-Host "삭제하려면: Unregister-ScheduledTask -TaskName $TaskName -Confirm:`$false"
