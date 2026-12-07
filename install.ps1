# Anime Widget - instalare
# Construieste AnimeWidget.exe si il copiaza in %LOCALAPPDATA%\Programs\AnimeWidget
# (fara drepturi de administrator). Ruleaza-l prin install.bat.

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

Write-Host "=== Anime Widget - instalare ===" -ForegroundColor Cyan

# 1) Python
$python = Find-Python
if (-not $python) {
    Write-Host "Python 3 nu este instalat." -ForegroundColor Yellow
    $ans = Read-Host "Il instalez acum cu winget (Python 3.12 de pe python.org, ~27 MB)? [D/n]"
    if ($ans -match '^(n|nu)$') { Stop-WithMessage "Instaleaza Python de pe https://www.python.org/downloads/ si ruleaza din nou install.bat." }
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    $python = Find-Python
    if (-not $python) { Stop-WithMessage "Nu gasesc Python dupa instalare. Inchide fereastra si ruleaza din nou install.bat." }
}
Write-Host "Python: $python" -ForegroundColor Green

# 2) mediu virtual + pachete (Pillow pentru coperti, PyInstaller pentru .exe)
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creez mediul virtual (.venv)..."
    & $python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Stop-WithMessage "Nu am putut crea mediul virtual." }
}
$vpy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
Write-Host "Instalez pachetele (Pillow, PyInstaller)..."
& $vpy -m pip install --disable-pip-version-check --quiet -r requirements.txt
if ($LASTEXITCODE -ne 0) { Stop-WithMessage "pip install a esuat (verifica conexiunea la internet)." }

# 3) iconita + build
& $vpy make_icon.py
if ($LASTEXITCODE -ne 0) { Stop-WithMessage "Nu am putut genera iconita." }
Write-Host "Construiesc AnimeWidget.exe (dureaza ~1 minut)..."
& $vpy -m PyInstaller --noconfirm --clean --log-level WARN --windowed --name AnimeWidget `
    --icon icon.ico --add-data "icon.png;." --add-data "icon.ico;." anime_widget.py
if ($LASTEXITCODE -ne 0) { Stop-WithMessage "PyInstaller a esuat." }

# 4) copiere in %LOCALAPPDATA%\Programs\AnimeWidget
$dest = Join-Path $env:LOCALAPPDATA "Programs\AnimeWidget"
Get-Process AnimeWidget -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
Copy-Item "dist\AnimeWidget" $dest -Recurse
$exe = Join-Path $dest "AnimeWidget.exe"

# 5) scurtatura in Start Menu
$lnk = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Anime Widget.lnk"
$shell = New-Object -ComObject WScript.Shell
$s = $shell.CreateShortcut($lnk)
$s.TargetPath = $exe
$s.WorkingDirectory = $dest
$s.IconLocation = $exe
$s.Description = "Anime Widget"
$s.Save()

# daca pornirea automata era deja activa, o actualizam spre noul exe
$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
if (Get-ItemProperty -Path $run -Name "AnimeWidget" -ErrorAction SilentlyContinue) {
    Set-ItemProperty -Path $run -Name "AnimeWidget" -Value "`"$exe`""
}

Write-Host ""
Write-Host "Gata! Instalat in: $dest" -ForegroundColor Green
Write-Host "Pornesc widgetul... La prima pornire scrie username-ul tau de MyAnimeList."
Start-Process $exe
