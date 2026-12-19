param([string]$Python='python')
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
& $Python -m PyInstaller --noconfirm --clean --windowed --onefile --noupx --name AntigravitySync --icon desktop/planet.ico --version-file desktop/version.txt --add-data 'desktop;desktop' --add-data 'docs/index.html;docs' --add-data 'docs/orbit.js;docs' --collect-all clr_loader --collect-all pythonnet --hidden-import webview.platforms.edgechromium --hidden-import webview.platforms.winforms desktop_app.py
if ($LASTEXITCODE) {throw 'EXE build failed'}
Get-FileHash dist/AntigravitySync.exe
