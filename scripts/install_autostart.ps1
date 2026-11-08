# Keeps the studio running in the background, with no window, whenever you are logged in.
#  - starts at logon
#  - watchdog: the task also fires every 2 minutes; if the studio is already running
#    Windows ignores it, if it died for any reason it starts again
#  - uses the BASE pythonw.exe (the .venv one spawns a console python.exe on 3.13,
#    and closing that console window kills the server); run.py loads the .venv itself
# Run once:       powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1
# Start now:      Start-ScheduledTask -TaskName RandomVideoStudio
# Stop:           Stop-ScheduledTask -TaskName RandomVideoStudio   (the watchdog restarts it within 2 min;
#                 to keep it off, also run: Disable-ScheduledTask -TaskName RandomVideoStudio)
# Remove:         Unregister-ScheduledTask -TaskName RandomVideoStudio -Confirm:$false
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$cfg = Get-Content (Join-Path $root ".venv\pyvenv.cfg") | Where-Object { $_ -match "^home\s*=" }
if (-not $cfg) { throw "Nao encontrei .venv\pyvenv.cfg (crie o .venv primeiro)" }
$home_dir = ($cfg -split "=", 2)[1].Trim()
$pythonw = Join-Path $home_dir "pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "Nao encontrei $pythonw" }
$runpy = Join-Path $root "run.py"
$me = "$env:USERDOMAIN\$env:USERNAME"

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "`"$runpy`"" -WorkingDirectory $root
$atLogon = New-ScheduledTaskTrigger -AtLogOn -User $me
$watchdog = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 2)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName "RandomVideoStudio" -Action $action -Trigger @($atLogon, $watchdog) `
    -Settings $settings -Principal $principal -Force `
    -Description "Random Video Studio: gera e posta videos (painel em http://studio.localhost)" | Out-Null
Write-Host "Pronto: roda sem janela sempre que voce estiver logado (vigia a cada 2 min)."
Write-Host "Interpretador: $pythonw"
