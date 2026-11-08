# Starts the studio automatically when you log in to Windows (no console window),
# restarts it if it ever crashes, and keeps running on battery.
# Run once:       powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1
# Start now:      Start-ScheduledTask -TaskName RandomVideoStudio
# Remove later:   Unregister-ScheduledTask -TaskName RandomVideoStudio -Confirm:$false
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$runpy = Join-Path $root "run.py"
if (-not (Test-Path $pythonw)) { throw "Nao encontrei $pythonw (crie o .venv primeiro)" }

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$runpy`"" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName "RandomVideoStudio" -Action $action -Trigger $trigger -Settings $settings `
    -Principal $principal -Description "Random Video Studio: gera e posta videos (painel em http://studio.localhost)" -Force | Out-Null
Write-Host "Pronto: o estudio inicia sozinho a cada login. Para iniciar agora: Start-ScheduledTask -TaskName RandomVideoStudio"
