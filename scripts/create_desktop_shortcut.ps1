$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop 'Logicly Builder.lnk'
$targetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$launcher = Join-Path $projectRoot 'scripts\run_gui.ps1'
$arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $launcher + '"'
$workingDir = $projectRoot
$iconPath = (Join-Path $env:SystemRoot 'System32\SHELL32.dll') + ',220'
$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $targetPath
$shortcut.Arguments = $arguments
$shortcut.WorkingDirectory = $workingDir
$shortcut.IconLocation = $iconPath
$shortcut.Save()
Write-Output $shortcutPath
