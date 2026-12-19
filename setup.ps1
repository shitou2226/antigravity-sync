[CmdletBinding()]
param(
    [ValidateSet('Install','Remove','Status','Preview')][string]$Action='Preview',
    [ValidateSet('agy-capsule','codex-supervisor','superpowers','plc-programming','agent-skills','scientific-agent-skills','egm','agy-fast')][string[]]$Plugins=@(),
    [switch]$NoZh
)
$ErrorActionPreference='Stop'
$name='AntigravitySync-Windows'
$dest=Join-Path $env:LOCALAPPDATA 'AntigravitySync'
if ($Action -eq 'Remove') {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    return
}
if ($Action -eq 'Status') {
    Get-ScheduledTaskInfo -TaskName $name
    if (Test-Path "$dest\sync.log") {Get-Content "$dest\sync.log" -Tail 12 -Encoding UTF8}
    return
}
if ($NoZh -and !$Plugins.Count) {throw 'Select a plugin or leave Chinese localization enabled.'}
$python=(Get-Command python.exe).Source
$pythonw=& $python -c "import pathlib,sys; assert sys.version_info >= (3,11); print(pathlib.Path(sys.executable).with_name('pythonw.exe'))"
if ($LASTEXITCODE -ne 0 -or !(Test-Path $pythonw)) {throw 'Install Python 3.11+ with pythonw.exe on PATH.'}
$options=@()
if ($NoZh) {$options+='--no-zh'}
if ($Plugins.Count) {$options+='--plugins';$options+=$Plugins}
if ($Action -eq 'Preview') {
    & $python -I "$PSScriptRoot\sync.py" check @options
    exit $LASTEXITCODE
}
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item "$PSScriptRoot\sync.py" "$dest\sync.py" -Force
$arg='-I "'+$dest+'\sync.py" watch '+($options -join ' ')
$actionDef=New-ScheduledTaskAction -Execute $pythonw -Argument $arg -WorkingDirectory $dest
$trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5)
$user=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName $name -Action $actionDef -Principal $user -Trigger $trigger -Settings $settings -Force
Start-ScheduledTask -TaskName $name
