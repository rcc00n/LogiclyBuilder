param()

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir

function Resolve-WindowsPython {
  $venvPython = Join-Path $RootDir ".venv-windows\Scripts\python.exe"
  if (Test-Path $venvPython) {
    return $venvPython
  }
  $py = Get-Command py.exe -ErrorAction SilentlyContinue
  if ($py) {
    return "py.exe"
  }
  $python = Get-Command python.exe -ErrorAction SilentlyContinue
  if ($python) {
    return "python.exe"
  }
  throw "No Windows Python interpreter found. Run scripts/setup_windows_venv.ps1 first."
}

$pythonExe = Resolve-WindowsPython

Push-Location $RootDir
try {
  if ($pythonExe -eq "py.exe") {
    & py.exe -m windows_runner.gui
  } else {
    & $pythonExe -m windows_runner.gui
  }
  exit $LASTEXITCODE
} finally {
  Pop-Location
}
