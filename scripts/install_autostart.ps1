# Starts the studio automatically when you log in to Windows (no console window).
# Run it yourself, once:   powershell -ExecutionPolicy Bypass -File scripts\install_autostart.ps1
# Remove it later with:    schtasks /Delete /TN "RandomVideoStudio" /F
$root = Split-Path -Parent $PSScriptRoot
$pythonw = Join-Path $root ".venv\Scripts\pythonw.exe"
$runpy = Join-Path $root "run.py"
schtasks /Create /SC ONLOGON /TN "RandomVideoStudio" /TR "`"$pythonw`" `"$runpy`"" /RL LIMITED /F
Write-Host "Pronto. O estúdio vai iniciar sozinho no próximo login. Para iniciar agora: schtasks /Run /TN RandomVideoStudio"
