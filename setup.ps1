[CmdletBinding()]
param(
    [switch]$Elevated
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-IsAdministrator)) {
    Write-Host "Requesting administrator permission..." -ForegroundColor Yellow
    $arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Elevated"
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList $arguments
    exit
}

function Refresh-ProcessPath {
    $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$machinePath;$userPath"
}

function Install-WinGetPackage {
    param([Parameter(Mandatory)][string]$Id, [switch]$Interactive)
    Write-Host "`nChecking/installing $Id ..." -ForegroundColor Cyan
    $arguments = @("install", "--id", $Id, "--exact", "--source", "winget",
                   "--accept-source-agreements", "--accept-package-agreements")
    if ($Interactive) {
        $arguments += "--interactive"
    } else {
        $arguments += "--silent"
    }
    & winget @arguments
    if ($LASTEXITCODE -ne 0) {
        throw "WinGet failed to install $Id (exit code $LASTEXITCODE)."
    }
    Refresh-ProcessPath
}

function Convert-SecureStringToPlainText {
    param([Security.SecureString]$SecureValue)
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureValue)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
}

function Quote-DotEnvValue {
    param([AllowEmptyString()][string]$Value)
    $escaped = $Value.Replace("\", "\\").Replace('"', '\"').Replace("`r", "\r").Replace("`n", "\n")
    return '"' + $escaped + '"'
}

function Find-Executable {
    param([string]$Command, [string[]]$Candidates = @())
    $found = Get-Command $Command -ErrorAction SilentlyContinue
    if ($found) { return $found.Source }
    foreach ($candidate in $Candidates) {
        if (Test-Path $candidate) { return $candidate }
    }
    return $null
}

Write-Host "==============================================" -ForegroundColor Cyan
Write-Host " Website - Windows environment setup"
Write-Host "==============================================" -ForegroundColor Cyan

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "WinGet is missing. Attempting to install/repair Microsoft's WinGet client..." -ForegroundColor Yellow
    try {
        Install-PackageProvider -Name NuGet -Force -ErrorAction Stop | Out-Null
        Install-Module -Name Microsoft.WinGet.Client -Force -Repository PSGallery -ErrorAction Stop
        Import-Module Microsoft.WinGet.Client -Force
        Repair-WinGetPackageManager -AllUsers -ErrorAction Stop
        Refresh-ProcessPath
    }
    catch {
        throw "Could not bootstrap WinGet automatically. Install/repair Microsoft App Installer, then rerun setup.ps1: https://aka.ms/getwinget. Details: $($_.Exception.Message)"
    }
}
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw "WinGet is still unavailable after the repair attempt. Install/repair Microsoft App Installer: https://aka.ms/getwinget"
}

# Git is useful for future updates. It must already be installed to clone this repository,
# but this script installs it if the project was obtained as a ZIP archive.
if (-not (Get-Command git -ErrorAction SilentlyContinue) -and -not (Test-Path "C:\Program Files\Git\cmd\git.exe")) {
    Install-WinGetPackage -Id "Git.Git"
}

# Install Python 3.11 if the Python launcher cannot find it.
$pythonLauncher = Find-Executable -Command "py.exe" -Candidates @(
    "$env:WINDIR\py.exe",
    "$env:LOCALAPPDATA\Programs\Python\Launcher\py.exe"
)
$python311Available = $false
if ($pythonLauncher) {
    & $pythonLauncher -3.11 --version *> $null
    $python311Available = ($LASTEXITCODE -eq 0)
}
if (-not $python311Available) {
    Install-WinGetPackage -Id "Python.Python.3.11"
    Refresh-ProcessPath
    $pythonLauncher = Find-Executable -Command "py.exe" -Candidates @(
        "$env:WINDIR\py.exe",
        "$env:LOCALAPPDATA\Programs\Python\Launcher\py.exe"
    )
    if (-not $pythonLauncher) {
        throw "Python 3.11 was installed, but py.exe was not found. Open a new PowerShell window and rerun setup.ps1."
    }
    & $pythonLauncher -3.11 --version
    if ($LASTEXITCODE -ne 0) {
        throw "Python 3.11 is not available through the Python launcher."
    }
}

# Install PostgreSQL 18 if its server/service and command-line tools are not present.
$pgBin = "C:\Program Files\PostgreSQL\18\bin"
$pgRestore = Find-Executable -Command "pg_restore.exe" -Candidates @("$pgBin\pg_restore.exe")
$pgService = Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^postgresql-x64-18$" } | Select-Object -First 1
if (-not $pgRestore -or -not $pgService) {
    Write-Host "`nPostgreSQL 18 is missing or incomplete. The official installer will open." -ForegroundColor Yellow
    Write-Host "Set the postgres superuser password and keep port 5432. Complete the installer."
    Install-WinGetPackage -Id "PostgreSQL.PostgreSQL.18" -Interactive
    Refresh-ProcessPath
    $pgRestore = Find-Executable -Command "pg_restore.exe" -Candidates @("$pgBin\pg_restore.exe")
    $pgService = Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^postgresql-x64-18$" } | Select-Object -First 1
}
if (-not $pgRestore -or -not $pgService) {
    throw "PostgreSQL 18 was not detected after installation. Confirm the installer completed and rerun setup.ps1."
}

# Install MySQL 8.0 through Oracle's official MySQL Installer if no server/client is detected.
$mysqlBin = "C:\Program Files\MySQL\MySQL Server 8.0\bin"
$mysqlExe = Find-Executable -Command "mysql.exe" -Candidates @("$mysqlBin\mysql.exe")
$mysqlService = Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^MySQL" } | Select-Object -First 1
if (-not $mysqlExe -or -not $mysqlService) {
    Write-Host "`nMySQL Server 8.0 is missing or incomplete." -ForegroundColor Yellow
    Write-Host "Downloading Oracle MySQL Installer 8.0.46..."
    $installerPath = Join-Path $env:TEMP "mysql-installer-web-community-8.0.46.0.msi"
    $installerUrl = "https://dev.mysql.com/get/Downloads/MySQLInstaller/mysql-installer-web-community-8.0.46.0.msi"
    Invoke-WebRequest -Uri $installerUrl -OutFile $installerPath
    Start-Process -FilePath "msiexec.exe" -ArgumentList "/i `"$installerPath`"" -Wait
    $installerExe = Get-ChildItem "C:\Program Files (x86)\MySQL" -Filter "MySQLInstaller.exe" -File -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $installerExe) {
        throw "MySQL Installer was installed, but MySQLInstaller.exe could not be located. Open MySQL Installer from the Start menu, install MySQL Server 8.0, then rerun setup.ps1."
    }
    Write-Host "In MySQL Installer, choose Server Only, select MySQL Server 8.0.x, configure port 3306, and set the root password." -ForegroundColor Yellow
    Start-Process -FilePath $installerExe.FullName -Wait
    Refresh-ProcessPath
    $mysqlExe = Find-Executable -Command "mysql.exe" -Candidates @("$mysqlBin\mysql.exe")
    $mysqlService = Get-Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "^MySQL" } | Select-Object -First 1
}
if (-not $mysqlExe -or -not $mysqlService) {
    throw "MySQL Server 8.0 was not detected after installation. Confirm MySQL Server is installed and rerun setup.ps1."
}

# Start database services if they are installed but stopped.
foreach ($service in @($pgService, $mysqlService)) {
    $current = Get-Service -Name $service.Name
    if ($current.Status -ne "Running") {
        Write-Host "Starting service $($current.Name)..."
        Start-Service -Name $current.Name
        $current.WaitForStatus("Running", [TimeSpan]::FromSeconds(60))
    }
}

# Ensure required backup files exist before spending time configuring the environment.
$mysqlBackup = Join-Path $ProjectRoot "backups\formula1.sql"
$postgresBackup = Join-Path $ProjectRoot "backups\astronomy_db.dump"
if (-not (Test-Path $mysqlBackup)) { throw "Missing backup: $mysqlBackup" }
if (-not (Test-Path $postgresBackup)) { throw "Missing backup: $postgresBackup" }

# Create the project virtual environment and install Python dependencies.
$venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Write-Host "`nCreating Python virtual environment..."
    & $pythonLauncher -3.11 -m venv (Join-Path $ProjectRoot ".venv")
    if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment." }
}
Write-Host "`nInstalling Python dependencies..."
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Could not upgrade pip." }
& $venvPython -m pip install -r (Join-Path $ProjectRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Could not install requirements.txt." }

# Create .env only if it does not already exist; never overwrite an existing user's secrets.
$envPath = Join-Path $ProjectRoot ".env"
if (-not (Test-Path $envPath)) {
    Write-Host "`nCreating .env. Passwords are entered securely and are not displayed."
    $mysqlSecure = Read-Host "Enter the MySQL root password configured in the installer" -AsSecureString
    $postgresSecure = Read-Host "Enter the PostgreSQL postgres password configured in the installer" -AsSecureString
    $mysqlPassword = Convert-SecureStringToPlainText $mysqlSecure
    $postgresPassword = Convert-SecureStringToPlainText $postgresSecure
    $apiKeySecure = Read-Host "Astrometry.net API key (press Enter to skip)" -AsSecureString
    $apiKey = Convert-SecureStringToPlainText $apiKeySecure
    $secretKey = (& $venvPython -c "import secrets; print(secrets.token_hex(32))").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $secretKey) { throw "Could not generate the Flask secret key." }

    $envLines = @(
        "MYSQL_PASSWORD=$(Quote-DotEnvValue $mysqlPassword)"
        "POSTGRES_PASSWORD=$(Quote-DotEnvValue $postgresPassword)"
        "FLASK_SECRET_KEY=$(Quote-DotEnvValue $secretKey)"
        "ASTROMETRY_API_KEY=$(Quote-DotEnvValue $apiKey)"
    )
    [System.IO.File]::WriteAllLines(
        $envPath,
        [string[]]$envLines,
        [System.Text.UTF8Encoding]::new($false)
    )
    $mysqlPassword = $null
    $postgresPassword = $null
    $apiKey = $null
    Write-Host ".env created."
}
else {
    Write-Host "`nExisting .env found; leaving it unchanged." -ForegroundColor Yellow
}

# Add database client directories to this process PATH for the restore helper.
$env:Path = "$pgBin;$mysqlBin;$env:Path"

Write-Host "`nRestoring databases when they do not already contain tables..." -ForegroundColor Cyan
& $venvPython (Join-Path $ProjectRoot "scripts\setup_databases.py")
if ($LASTEXITCODE -ne 0) {
    throw "Database setup failed. Existing databases were not dropped. Review the error above before rerunning."
}

Write-Host "`nTesting Flask application imports and database reflection..."
Push-Location $ProjectRoot
try {
    & $venvPython -c "from app import app; print('Flask application and database connections loaded successfully.')"
    if ($LASTEXITCODE -ne 0) {
        throw "The Flask application could not initialize. Check database credentials, restored schemas, and .env."
    }
}
finally {
    Pop-Location
}

Write-Host "`nSetup completed successfully." -ForegroundColor Green
$startNow = Read-Host "Start the website now? (Y/N)"
if ($startNow -match "^(Y|YES)$") {
    & (Join-Path $ProjectRoot "start.ps1")
}
else {
    Write-Host "To start later, run: .\start.ps1"
}
