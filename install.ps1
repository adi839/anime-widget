# Anime Widget - installer
# Builds AnimeWidget.exe and copies it to %LOCALAPPDATA%\Programs\AnimeWidget
# (no admin rights needed). Run it through install.bat.

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

function Stop-WithMessage($msg) {
    Write-Host ""
    Write-Host $msg -ForegroundColor Red
    exit 1
}

function Find-Python {
    $candidates = @()
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        try {
            $p = & py.exe -3 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $p) { $candidates += $p.Trim() }
        } catch {}
    }
    $candidates += Get-Command python.exe -All -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -notlike "*WindowsApps*" } | ForEach-Object { $_.Source }
    $candidates += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    $candidates += Get-ChildItem "$env:ProgramFiles\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    foreach ($c in $candidates) {
        if (-not $c -or -not (Test-Path $c)) { continue }
        & $c -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 9) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return $c }
    }
    return $null
}

Write-Host "=== Anime Widget - installer ===" -ForegroundColor Cyan

# 1) Python
$python = Find-Python
if (-not $python) {
    Write-Host "Python 3 is not installed." -ForegroundColor Yellow
    $ans = Read-Host "Install it now with winget (Python 3.12 from python.org, ~27 MB)? [Y/n]"
    if ($ans -match '^(n|no)$') { Stop-WithMessage "Install Python from https://www.python.org/downloads/ and run install.bat again." }
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    $python = Find-Python
    if (-not $python) { Stop-WithMessage "Can't find Python after installing it. Close this window and run install.bat again." }
}
Write-Host "Python: $python" -ForegroundColor Green

# 2) virtual environment + packages (Pillow for covers, PyInstaller for the .exe)
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating the virtual environment (.venv)..."
    & $python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage "Could not create the virtual environment." }
}
$vpy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Write-Host "Installing packages (Pillow, PyInstaller)..."
& $vpy -m pip install --disable-pip-version-check --quiet -r requirements.txt
if ($LASTEXITCODE -ne 0) { Stop-WithMessage "pip install failed (check your internet connection)." }

# 3) icon + build
& $vpy make_icon.py
if ($LASTEXITCODE -ne 0) { Stop-WithMessage "Could not generate the icon." }
Write-Host "Building AnimeWidget.exe (takes about a minute)..."
& $vpy -m PyInstaller --noconfirm --clean --log-level WARN --windowed --name AnimeWidget `
    --icon icon.ico --add-data "icon.png;." --add-data "icon.ico;." anime_widget.py
if ($LASTEXITCODE -ne 0) { Stop-WithMessage "PyInstaller failed." }

# 4) copy to %LOCALAPPDATA%\Programs\AnimeWidget
$dest = Join-Path $env:LOCALAPPDATA "Programs\AnimeWidget"
Get-Process AnimeWidget -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
Copy-Item "dist\AnimeWidget" $dest -Recurse
$exe = Join-Path $dest "AnimeWidget.exe"

# 5) Start menu shortcut
$lnk = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Anime Widget.lnk"
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($lnk)
$s.TargetPath = $exe
$s.WorkingDirectory = $dest
$s.IconLocation = $exe
$s.Description = "Anime Widget"
$s.Save()

# if start-with-Windows was already on, point it at the new exe
$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
if (Get-ItemProperty -Path $run -Name "AnimeWidget" -ErrorAction SilentlyContinue) {
    Set-ItemProperty -Path $run -Name "AnimeWidget" -Value "`"$exe`""
}

Write-Host ""
Write-Host "Done! Installed to: $dest" -ForegroundColor Green
Write-Host "Starting the widget... On first launch, enter your MyAnimeList username."
Start-Process $exe
