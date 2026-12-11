#Requires -Version 5.1

param([switch]$SkipExitPrompt)

# ====================
# VARIABLES
# ====================

$script:PYTHON_VERSION = "3.12"
$script:PYTHON_INSTALL = "3.12.10"

$VENV_DIR = Join-Path $PSScriptRoot ".venv"
$VENV_PYTHON = Join-Path $VENV_DIR "Scripts\python.exe"
$LOCAL_PYTHON_DIR = Join-Path $PSScriptRoot ".python"
$LOCAL_PYTHON = Join-Path $LOCAL_PYTHON_DIR "python.exe"
$REQUIREMENTS_FILE = Join-Path $PSScriptRoot "requirements.txt"
$MAIN_SCRIPT = Join-Path $PSScriptRoot "main.py"

$InformationPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

# ====================
# FUNCTIONS
# ====================

# ----- GitHub updates -----

function Update-FromGit {
    # Pull the latest commits
    [CmdletBinding(SupportsShouldProcess = $true)]
    [OutputType([bool])]
    param()

    if (-not (Test-Path (Join-Path $PSScriptRoot ".git")) -or -not (Get-Command git -ErrorAction SilentlyContinue)) {
        return $false
    }

    if (-not $PSCmdlet.ShouldProcess($PSScriptRoot)) {
        return $false
    }

    Write-Information "Checking for updates..."
    $hashBefore = (Get-FileHash $PSCommandPath).Hash

    $env:GIT_TERMINAL_PROMPT = "0"
    git -C $PSScriptRoot pull --ff-only 2>&1 | ForEach-Object { Write-Information "`t$_" }
    if ($LASTEXITCODE -ne 0) {
        Write-Information "[WARNING] git pull failed; continuing with current local files"
    }

    return ((Get-FileHash $PSCommandPath).Hash -ne $hashBefore)
}

function Restart-AfterUpdate {
    # Run the updated bootstrap.ps1 script in a new process, then end this one
    [CmdletBinding(SupportsShouldProcess = $true)]
    param()

    if (-not $PSCmdlet.ShouldProcess($PSCommandPath)) {
        return
    }

    Write-Information "Bootstrap script updated; restarting...`n"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $PSCommandPath -SkipExitPrompt
    exit $LASTEXITCODE
}

# ----- Python installation -----

function Test-Python($exe) {
    # Test installed Python version
    if (-not $exe -or -not (Test-Path $exe)) { return $false }

    $version = & $exe --version 2>&1

    return ($LASTEXITCODE -eq 0 -and "$version" -like "Python $PYTHON_VERSION.*")
}

function Find-BasePython {
    # Return the project-local Python, or a system-wide 64-bit Python 3.12, or $null
    if (Test-Python $LOCAL_PYTHON) { return $LOCAL_PYTHON }

    if (Get-Command py -ErrorAction SilentlyContinue) {
        $exe = & py "-$PYTHON_VERSION-64" -c "import sys; print(sys.executable)" 2>$null
        if (Test-Python "$exe") { return "$exe" }
    }

    return $null
}

function Get-VerifiedPythonInstaller {
    # Download the official installer
    $installer = Join-Path $env:TEMP "python-$PYTHON_INSTALL-amd64.exe"

    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest "https://www.python.org/ftp/python/$PYTHON_INSTALL/python-$PYTHON_INSTALL-amd64.exe" -OutFile $installer -UseBasicParsing -ErrorAction Stop

    $signature = Get-AuthenticodeSignature $installer
    if ($signature.Status -ne "Valid" -or $signature.SignerCertificate.Subject -notmatch "Python Software Foundation") {
        Remove-Item $installer -Force
        throw "The downloaded Python installer failed its signature check"
    }

    return $installer
}

function Install-LocalPython {
    # Install Python into the project folder and return the path to its python.exe
    Write-Information "Python $PYTHON_VERSION not found; installing Python $PYTHON_INSTALL..."
    $installer = Get-VerifiedPythonInstaller

    $process = Start-Process $installer -Wait -PassThru -ArgumentList @(
        "/quiet", "InstallAllUsers=0", "TargetDir=`"$LOCAL_PYTHON_DIR`"",
        "Include_launcher=0", "Include_test=0", "PrependPath=0", "AssociateFiles=0", "Shortcuts=0")
    Remove-Item $installer -Force

    if (-not (Test-Python $LOCAL_PYTHON)) { throw "Python installation failed (exit code $($process.ExitCode))" }

    return $LOCAL_PYTHON
}

# ----- Virtual environment -----

function New-PythonVenv {
    # Create a new virtual environment
    [CmdletBinding(SupportsShouldProcess = $true)]
    param(
        [Parameter(Mandatory = $true)]
        [string]$basePython
    )

    if (-not $PSCmdlet.ShouldProcess($PSScriptRoot)) {
        return
    }

    Write-Information "Creating Python $PYTHON_VERSION virtual environment..."
    if (Test-Path $VENV_DIR) { Remove-Item $VENV_DIR -Recurse -Force }

    & $basePython -m venv $VENV_DIR
    if (-not (Test-Python $VENV_PYTHON)) { throw "Failed to create the virtual environment" }
}

function Initialize-PythonVenv {
    # Make sure .venv exists and runs Python 3.12
    if (Test-Python $VENV_PYTHON) { return }

    $basePython = Find-BasePython
    if (-not $basePython) { $basePython = Install-LocalPython }

    New-PythonVenv $basePython
}

function Confirm-Tkinter {
    # Confirm that Tkinter is importable for Python scripts
    & $VENV_PYTHON -c "import tkinter" 2>$null
    if ($LASTEXITCODE -ne 0) { throw "This Python installation has no tkinter, which the BCI display requires" }
}

function Install-PythonDependency {
    # Install requirements.txt into the virtual environment
    if (-not (Test-Path $REQUIREMENTS_FILE)) { return }

    $entries = Get-Content $REQUIREMENTS_FILE | Where-Object { $_.Trim() -and -not $_.Trim().StartsWith("#") }
    if (-not $entries) { return }

    Write-Information "Installing required packages..."
    & $VENV_PYTHON -m pip install -r $REQUIREMENTS_FILE -q --disable-pip-version-check
    if ($LASTEXITCODE -ne 0) { throw "Package installation failed" }
}

# ----- BCI program -----

function Start-BCI {
    # Run the main.py project script
    [CmdletBinding(SupportsShouldProcess = $true)]
    param()

    if (-not $PSCmdlet.ShouldProcess($PSScriptRoot)) {
        return
    }

    Write-Information "Starting BCI program...`n"
    & $VENV_PYTHON $MAIN_SCRIPT
    if ($LASTEXITCODE -ne 0) { Write-Information "`n[WARNING] Python exited with code $LASTEXITCODE" }
}

# ====================
# MAIN
# ====================

Set-Location $PSScriptRoot
$exitCode = 0

try {
    $bootstrapWasUpdated = Update-FromGit
    if ($bootstrapWasUpdated) { Restart-AfterUpdate }

    Initialize-PythonVenv
    Confirm-Tkinter
    Install-PythonDependency
    Start-BCI
}
catch {
    Write-Information "[FATAL] $($_.Exception.Message)"
    $exitCode = 1
}
finally {
    if (-not $SkipExitPrompt) { Read-Host "`nPress Enter to exit" | Out-Null }
}

exit $exitCode
