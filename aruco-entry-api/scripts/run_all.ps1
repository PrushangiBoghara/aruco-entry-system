$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$apiRoot = Resolve-Path (Join-Path $scriptDir "..")
$venvDir = Join-Path $apiRoot ".venv"
$activatePs1 = Join-Path $venvDir "Scripts\Activate.ps1"
$pythonExe = Join-Path $venvDir "Scripts\python.exe"
$runPy = Join-Path $apiRoot "run.py"
$detectorPy = Join-Path $apiRoot "scripts\run_detector.py"
$requirementsTxt = Join-Path $apiRoot "requirements.txt"

if (-not (Test-Path $pythonExe)) {
    Write-Host "No .venv found. Creating virtual environment..."
    Set-Location $apiRoot
    py -m venv .venv
}

if (-not (Test-Path $activatePs1)) {
    throw "Activate script not found at: $activatePs1"
}

if (-not (Test-Path $pythonExe)) {
    throw "Virtual env python not found at: $pythonExe"
}

if (Test-Path $requirementsTxt) {
    Write-Host "Installing/updating dependencies..."
    & $pythonExe -m pip install -r $requirementsTxt
}

if (-not (Test-Path $runPy)) {
    throw "run.py not found at: $runPy"
}

if (-not (Test-Path $detectorPy)) {
    throw "run_detector.py not found at: $detectorPy"
}

# Start detector in a separate interactive terminal window.
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$apiRoot'; . '$activatePs1'; & '$pythonExe' '$detectorPy'"
)

# Keep API server attached to current terminal so Ctrl+C stops it.
Set-Location $apiRoot
. $activatePs1
& $pythonExe $runPy
