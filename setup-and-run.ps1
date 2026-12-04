
$ErrorActionPreference = "Stop"

# Always run from the project root
Set-Location $PSScriptRoot

Write-Host "`n=========================================="
Write-Host "       VOXSENTINEL FRESH SETUP"
Write-Host "=========================================="

# --------------------------------------------------
# 1. Verify Python 3.11
# --------------------------------------------------

Write-Host "`n[1/6] Checking Python 3.11..."

$Launcher = Get-Command py -ErrorAction SilentlyContinue

if (-not $Launcher) {
    throw "Python launcher 'py' not found. Install Python 3.11 first."
}

& py -3.11 --version

if ($LASTEXITCODE -ne 0) {
    throw "Python 3.11 is required."
}

$SystemVersion = & py -3.11 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"

if ($LASTEXITCODE -ne 0 -or $SystemVersion.Trim() -ne "3.11") {
    throw "Python 3.11 is required. Found: $SystemVersion"
}

Write-Host "Python version verified: $SystemVersion"

# --------------------------------------------------
# 2. Create or validate virtual environment
# --------------------------------------------------

Write-Host "`n[2/6] Preparing virtual environment..."

$VenvPath = Join-Path $PSScriptRoot ".venv"
$Python = Join-Path $VenvPath "Scripts\python.exe"

if (-not (Test-Path $Python)) {

    Write-Host "Creating virtual environment..."

    & py -3.11 -m venv $VenvPath

    if ($LASTEXITCODE -ne 0) {
        throw "Virtual environment creation failed."
    }
}

if (-not (Test-Path $Python)) {
    throw "Virtual environment Python executable was not created."
}

$PythonVersion = & $Python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"

if ($LASTEXITCODE -ne 0 -or $PythonVersion.Trim() -ne "3.11") {
    throw "The existing .venv must use Python 3.11. Recreate .venv."
}

Write-Host "Using virtual environment Python $PythonVersion"

# --------------------------------------------------
# 3. Install exact locked dependencies
# --------------------------------------------------

Write-Host "`n[3/6] Installing locked dependencies..."

& $Python -m pip install --no-cache-dir -r requirements-lock.txt

if ($LASTEXITCODE -ne 0) {
    throw "Dependency installation failed."
}

Write-Host "`nChecking dependency consistency..."

& $Python -m pip check

if ($LASTEXITCODE -ne 0) {
    throw "Dependency consistency check failed."
}

# --------------------------------------------------
# 4. Run automated tests
# --------------------------------------------------

Write-Host "`n[4/6] Running automated tests..."

& $Python -m pytest -q

if ($LASTEXITCODE -ne 0) {
    throw "Automated tests failed."
}

Write-Host "Automated tests passed."

# --------------------------------------------------
# 5. Run both policy evaluation datasets
# --------------------------------------------------

Write-Host "`n[5/6] Running original policy evaluation..."

& $Python benchmarks/evaluate_policies.py

if ($LASTEXITCODE -ne 0) {
    throw "Original policy evaluation failed."
}

Write-Host "`nRunning held-out adversarial evaluation..."

& $Python benchmarks/evaluate_policies.py --dataset sample_data/heldout_adversarial.json

if ($LASTEXITCODE -ne 0) {
    throw "Held-out adversarial evaluation failed."
}

Write-Host "`nBoth policy evaluations passed."

# --------------------------------------------------
# 6. Start API
# --------------------------------------------------

Write-Host "`n[6/6] Starting VoxSentinel API..."

# Use a development key only when no key is supplied
if ([string]::IsNullOrWhiteSpace($env:VOXSENTINEL_API_KEY)) {

    $env:VOXSENTINEL_API_KEY = "voxsentinel-local-test-key"

    Write-Host "Using local development API key."
    Write-Host "Do not use this key in production."
}

# Find an available port, preferring 8000
$ApiPort = 8000

while ($true) {

    $Listener = $null

    try {

        $Listener = [System.Net.Sockets.TcpListener]::new(
            [System.Net.IPAddress]::Loopback,
            $ApiPort
        )

        $Listener.Start()

        break
    }
    catch {

        Write-Host "Port $ApiPort is occupied. Checking next port..."

        $ApiPort++

        if ($ApiPort -gt 8100) {
            throw "No available port found between 8000 and 8100."
        }
    }
    finally {

        if ($null -ne $Listener) {
            $Listener.Stop()
        }
    }
}

Write-Host "`n=========================================="
Write-Host "       VOXSENTINEL IS READY"
Write-Host "=========================================="

Write-Host "`nAPI URL:     http://127.0.0.1:$ApiPort"
Write-Host "Swagger UI:  http://127.0.0.1:$ApiPort/docs"
Write-Host "Health:      http://127.0.0.1:$ApiPort/health"

Write-Host "`nAPI Key:     $env:VOXSENTINEL_API_KEY"

Write-Host "`nPress Ctrl+C to stop the server."

# Start Uvicorn in the foreground
& $Python -m uvicorn src.voiceguard.main:app --host 127.0.0.1 --port $ApiPort

if ($LASTEXITCODE -ne 0) {
    throw "API server exited with an error."
}
