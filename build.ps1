#Requires -Version 5.1
# build.ps1 — Build AirPoint into a self-contained Windows folder
# Usage: .\build.ps1
# Output: dist\AirPoint\AirPoint.exe  (and supporting files)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

# ------------------------------------------------------------------ guards

if (-not (Get-Command pyinstaller -ErrorAction SilentlyContinue)) {
    Write-Error "pyinstaller not found. Install it with:  pip install pyinstaller"
    exit 1
}

if (-not (Test-Path "airpoint\models\hand_landmarker.task")) {
    Write-Error "Model file missing: airpoint\models\hand_landmarker.task"
    exit 1
}

# ------------------------------------------------------------------ build

Write-Host ""
Write-Host "==> Cleaning previous build..."
if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist\AirPoint") { Remove-Item "dist\AirPoint" -Recurse -Force }

Write-Host "==> Running PyInstaller..."
pyinstaller airpoint.spec --noconfirm --clean

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller failed (exit $LASTEXITCODE)"
    exit $LASTEXITCODE
}

# ------------------------------------------------------------------ verify

$exe = "dist\AirPoint\AirPoint.exe"
if (-not (Test-Path $exe)) {
    Write-Error "Expected output not found: $exe"
    exit 1
}

$sizeMB = [math]::Round((Get-Item $exe).Length / 1MB, 1)
$totalMB = [math]::Round((Get-ChildItem "dist\AirPoint" -Recurse | Measure-Object -Property Length -Sum).Sum / 1MB, 0)

Write-Host ""
Write-Host "==> Build complete!"
Write-Host "    Exe:   dist\AirPoint\AirPoint.exe  ($sizeMB MB)"
Write-Host "    Total: dist\AirPoint\              ($totalMB MB)"
Write-Host ""
Write-Host "To create an installer, compile installer.iss with Inno Setup."
