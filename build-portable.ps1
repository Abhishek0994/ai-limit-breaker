$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = Join-Path $PSScriptRoot "src"

# Always regenerate the app icon so it matches the current logo design.
python tools\make_icon.py
if ($LASTEXITCODE -ne 0) { throw "Icon generation failed." }

python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name "AI Limit Breaker" `
    --icon assets\ailimitbreaker.ico `
    --paths src `
    --collect-submodules pynput `
    src\clickpilot\main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }
if (-not (Test-Path "dist\AI Limit Breaker\AI Limit Breaker.exe")) { throw "Build finished but the exe is missing." }

# Ship the docs inside the portable folder (unzipped by product rule).
Copy-Item README.md "dist\AI Limit Breaker\" -Force
if (Test-Path PROJECT_BIBLE.md) { Copy-Item PROJECT_BIBLE.md "dist\AI Limit Breaker\" -Force }

# Desktop shortcut with the app icon.
$exePath = Join-Path $PSScriptRoot "dist\AI Limit Breaker\AI Limit Breaker.exe"
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $desktop "AI Limit Breaker.lnk"))
$shortcut.TargetPath = $exePath
$shortcut.WorkingDirectory = Split-Path $exePath
$shortcut.IconLocation = "$exePath,0"
$shortcut.Description = "AI Limit Breaker - desktop automation"
$shortcut.Save()

Write-Host ""
Write-Host "Portable build ready: dist\AI Limit Breaker\AI Limit Breaker.exe"
Write-Host "Desktop shortcut created: $desktop\AI Limit Breaker.lnk"
Write-Host "Deliver the 'dist\AI Limit Breaker' folder as-is (do not zip)."
