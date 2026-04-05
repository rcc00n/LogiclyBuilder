$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir
$VenvDir = Join-Path $RootDir ".venv-windows"
$Requirements = Join-Path $RootDir "requirements-windows.txt"

if (-not (Get-Command py.exe -ErrorAction SilentlyContinue) -and -not (Get-Command python.exe -ErrorAction SilentlyContinue)) {
  throw "Windows Python not found. Install Python 3.10+ first."
}

if (-not (Test-Path $VenvDir)) {
  if (Get-Command py.exe -ErrorAction SilentlyContinue) {
    py.exe -3 -m venv $VenvDir
  } else {
    python.exe -m venv $VenvDir
  }
}

$PythonExe = Join-Path $VenvDir "Scripts\python.exe"
& $PythonExe -m pip install --upgrade pip
& $PythonExe -m pip install -r $Requirements

Write-Host "Windows venv ready at $VenvDir"

