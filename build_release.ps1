$ErrorActionPreference = "Stop"
$project = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $project
python -B -m unittest -q
if (-not (Get-Command pyinstaller -ErrorAction SilentlyContinue)) { throw "PyInstaller is not installed. Run: python -m pip install pyinstaller" }
Remove-Item -Recurse -Force build,dist -ErrorAction SilentlyContinue
pyinstaller --noconfirm --clean --onefile --windowed --name "AI-Squad" --add-data "pypdf-7.4.2-py3-none-any.whl;." --add-data "websocket_client-1.9.2-py3-none-any.whl;." desktop.py
Write-Host "Release executable created at dist\AI-Squad.exe"
